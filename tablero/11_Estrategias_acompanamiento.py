import html
import io

import pandas as pd
import streamlit as st

from tcf10 import config as C
from tcf10 import contacto_ui as CU
from tcf10 import estrategia_ui as E
from tcf10 import ui

ui.inicio("Estrategias de acompañamiento",
          "Nivel de riesgo de cada estudiante en formación según el protocolo de la Estrategia (numeral 7.9) "
          "y la acción que le corresponde")
df = ui.datos()
todos = df
df = ui.barra_filtros(df, "estr", ("cohorte", "perfil", "nivel", "grupo", "franja", "gestor", "docente"))
df, aviso_inc, hay_inc = E.con_incentivos(df)
sub = E.en_estrategia(df)
total = len(sub)

cols = st.columns(4)
for col, nivel in zip(cols, C.NIVELES_ESTRATEGIA):
    n = int(sub["nivel_estrategia"].eq(nivel).sum())
    with col:
        ui.tarjeta(f"Nivel {nivel.lower()}", ui.num(n),
                   f"{ui.pct(n / total if total else None)} de {ui.num(total)} en formación",
                   E.COLOR_NIVEL[nivel],
                   f"<div class='sub' style='margin-top:6px'>{html.escape(C.ACCION_ESTRATEGIA[nivel])}</div>")
with cols[3]:
    if hay_inc:
        eleg = df[df["incentivo_elegible"]]
        ui.tarjeta("Elegibles a incentivo", ui.num(len(eleg)),
                   f"{ui.num(int(eleg['incentivo_entregado'].sum()))} con entrega completa", ui.AZUL_PROFUNDO)
    else:
        ui.tarjeta("Incentivos", "–", "pestaña INCENTIVOS sin datos", ui.GRIS)
if aviso_inc:
    st.caption(f":material/info: {aviso_inc}")
nota = " · ".join(x for x in (E.fuera(df), E.discapacidad(df)) if x)
if nota:
    st.caption("Sin nivel (no están en formación con el grupo en curso) · " + nota)

t_graf, t_lista, t_cont, t_regla = ui.pestanas(["Gráficas", "Estudiantes", "Contacto y bitácora", "Cómo se calcula"],
                                               "estr")
with t_graf:
    izq, der = st.columns([1.2, 1], gap="large")
    with izq:
        st.markdown("**Nivel de riesgo por grupo** · más casos de nivel alto arriba")
        E.grafica_grupos(df, "estr")
        st.caption("Toca un grupo para filtrar toda la página.")
    with der:
        st.markdown("**Condiciones que activan el nivel medio o alto**")
        E.grafica_condiciones(df)
        st.caption("Una persona puede cumplir varias condiciones.")

with t_lista:
    if ui.sensible_activo():
        ui.aviso_sensible()
    else:
        lista = E.filtrar_lista(df, "estr", hay_inc)
        lista = lista.assign(persona=ui.nombres(lista),
                             id_sis=lista["id_sis"].where(lista["id_sis"] > 0))
        for c in ("seg_estado", "seg_motivo", "gestor", "docente", "franja", "incentivo_evidencia"):
            if c not in lista:
                lista[c] = None
        columnas = ["nivel_estrategia", "id_sis", "persona", "criterio_estrategia", "riesgo", "icp_pct",
                    "horas_sinc_val", "horas_asinc_val", "horas_validas", "dias_sin_conexion", "dias_sin_consumo",
                    "sesiones_sin_asistencia", "accion_estrategia", "cohorte", "grupo", "franja", "perfil", "nivel",
                    "gestor", "docente", "seg_estado", "seg_motivo", "incentivos", "incentivo_evidencia"]
        vista = lista[columnas]
        st.caption(f"{ui.num(len(vista))} estudiantes · primero nivel alto y más días sin conexión o consumo.")
        st.dataframe(vista, hide_index=True, width="stretch", height=520, column_config=E.COLUMNAS_TABLA)
        hoy = ui.fecha_corte()
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            vista.rename(columns=E.etiquetas(columnas)).round(1).to_excel(xw, sheet_name="Estudiantes", index=False)
        st.download_button("Descargar Excel", buf.getvalue(), f"tcf10_estrategias_{hoy:%Y%m%d}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           icon=":material/download:", key="estr_dl")

with t_cont:
    CU.resumen(df, todos, ui.fecha_corte(), atenea=False, clave="int")
    st.divider()
    st.markdown("#### Bitácora por participante")
    if ui.sensible_activo():
        ui.aviso_sensible()
    else:
        CU.bitacora(df, todos, ui.fecha_corte(), "estr")

with t_regla:
    st.markdown(f"""
Cada estudiante **en formación con el grupo en curso** tiene un único nivel, que se recalcula cada día con la fecha de
corte elegida (Estrategia v1.3.1, numeral 7.9):

| Nivel | Criterio | Acción |
|---|---|---|
| **Alto** | {C.ESTRATEGIA_DIAS_ALTO} días o más sin conexión o sin consumo de contenido, {C.ESTRATEGIA_SESIONES_ALTO} o más sesiones sin asistencia, avance que ya no permite llegar al 70 % o manifestación de retiro | {C.ACCION_ESTRATEGIA[C.NIVEL_ALTO]} |
| **Medio** | {C.ESTRATEGIA_DIAS_BAJO + 1} a {C.ESTRATEGIA_DIAS_ALTO - 1} días sin conexión o sin consumo, o {C.ESTRATEGIA_SESIONES_MEDIO} sesión sin asistencia | {C.ACCION_ESTRATEGIA[C.NIVEL_MEDIO]} |
| **Bajo** | Se conectó y consumió contenido en los últimos {C.ESTRATEGIA_DIAS_BAJO} días | {C.ACCION_ESTRATEGIA[C.NIVEL_BAJO]} |

**Fuentes**
- **Conexión:** último ingreso a la plataforma (registro de ingresos del SIS).
- **Consumo:** último recurso completado en la plataforma.
- Si nunca se conectó o consumió, los días se cuentan desde el día anterior al inicio de su grupo.
- **Sesiones sin asistencia:** sesiones del grupo ya dictadas menos las asistidas (acumulado de la cohorte).
- **Avance que no permite el 70 %:** le faltan más clases de las que quedan en su grupo (la misma marca de «No alcanza»
  de Grupos y casos críticos).
- **Manifestación de retiro:** Estado «Retiro» o «Abandono» en el seguimiento general interno.
- **Incentivos:** pestaña «INCENTIVOS» del seguimiento interno (la diligencia el equipo; la app solo la lee).
- **Contacto:** llamadas de la central telefónica (SIS y CRM; las del CRM se asocian por documento, correo o
  teléfono de Formalización) y mensajes del SIS enviados o recibidos por el participante, todo el historial hasta la
  fecha de corte. Exitosa = 10 s o más de conversación. Mensajes: entrante o saliente según WhatsApp (DATA_TYPE);
  las plantillas automáticas se cuentan aparte y las notas del bot no cuentan. Contactado = al menos una llamada
  exitosa o un mensaje que no sea plantilla. La central escribe varios registros por llamada (mismo BRIDGE): se
  cuenta una, con su duración mayor.

Los umbrales son parámetros (`tcf10/config.py`, `ESTRATEGIA_*`) y se pueden ajustar con ATENEA.
""")
