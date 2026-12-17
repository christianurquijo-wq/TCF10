import streamlit as st

from tcf10 import config as C
from tcf10 import contacto_ui as CU
from tcf10 import data
from tcf10 import estrategia_ui as E
from tcf10 import ui
from vista_atenea import comun, estilo, seguridad

estilo.pagina("Estrategias de acompañamiento",
              "Nivel de riesgo de cada participante en formación y la acción del protocolo que le corresponde "
              "(Estrategia, numeral 7.9). Se recalcula cada día.")
df = comun.filtrado(comun.todos())
comun.nota_filtros()
df, _aviso, hay_inc = E.con_incentivos(df)
sub = E.en_estrategia(df)
total = len(sub)

TONO = {C.NIVEL_ALTO: "naranja", C.NIVEL_MEDIO: "celeste", C.NIVEL_BAJO: "azul"}
c = estilo.fila(4, "estr")
for col, nivel in zip(c, C.NIVELES_ESTRATEGIA):
    n = int(sub["nivel_estrategia"].eq(nivel).sum())
    with col:
        estilo.kpi(f"Riesgo {nivel.lower()}", ui.num(n),
                   f"{ui.pct(n / total if total else None)} de {ui.num(total)} en formación", TONO[nivel])
with c[3]:
    if hay_inc:
        eleg = df[df["incentivo_elegible"]]
        estilo.kpi("Elegibles a incentivo", ui.num(len(eleg)),
                   f"{ui.num(int(eleg['incentivo_entregado'].sum()))} con entrega completa", "noche")
    else:
        estilo.kpi("Elegibles a incentivo", "–", "en consolidación", "gris")
nota = " · ".join(x for x in (E.fuera(df), E.discapacidad(df)) if x)
if nota:
    st.caption("Sin nivel (no están en formación con el grupo en curso) · " + nota)

pestanas = ui.pestanas(["Niveles por grupo", "Contacto", "Participantes", "Cómo se calcula"], "at_estr")
with pestanas[0]:
    estilo.seccion("Niveles por grupo")
    izq, der = st.columns([1.2, 1], gap="large")
    with izq:
        E.grafica_grupos(df)
    with der:
        E.grafica_condiciones(df, atenea=True)
with pestanas[1]:
    estilo.seccion("Contacto con los participantes · llamadas y mensajes")
    CU.resumen(df, comun.todos(), comun.hoy(), atenea=True, clave="at")
with pestanas[3]:
    st.markdown(f"""
- **Alto:** {C.ESTRATEGIA_DIAS_ALTO} días o más sin conexión o sin consumo de contenido, {C.ESTRATEGIA_SESIONES_ALTO} o
  más sesiones sincrónicas sin asistencia, avance que ya no permite llegar al 70 % o manifestación de retiro.
- **Medio:** de {C.ESTRATEGIA_DIAS_BAJO + 1} a {C.ESTRATEGIA_DIAS_ALTO - 1} días sin conexión o sin consumo, o
  {C.ESTRATEGIA_SESIONES_MEDIO} sesión sin asistencia.
- **Bajo:** se conectó y consumió contenido en los últimos {C.ESTRATEGIA_DIAS_BAJO} días.

Conexión = último ingreso a la plataforma; consumo = último recurso completado. Sesiones sin asistencia = sesiones de
su grupo ya dictadas menos las asistidas. Solo tienen nivel quienes están en formación con el grupo en curso.
""")
with pestanas[2]:
    estilo.seccion("Participantes")
    if ui.sensible_activo():
        ui.aviso_sensible()
        st.stop()

    lista = E.filtrar_lista(df, "at_estr", hay_inc)
    ident = data.identidades()
    lista = lista.drop(columns=[c for c in ("nombre_completo", "tipo_documento", "documento") if c in lista])
    if "huella" in lista and "huella" in ident:
        lista = lista.merge(ident.drop(columns=[c for c in ("id_sis",) if c in ident]), on="huella", how="left")
    else:
        lista = lista.merge(ident, on="id_sis", how="left")
    for col in ("nombre_completo", "documento", "tipo_documento", "franja"):
        if col not in lista:
            lista[col] = None
    columnas = ["nivel_estrategia", "nombre_completo", "tipo_documento", "documento", "criterio_estrategia", "riesgo",
                "icp_pct", "horas_sinc_val", "horas_asinc_val", "horas_validas", "dias_sin_conexion", "dias_sin_consumo",
                "sesiones_sin_asistencia", "accion_estrategia", "cohorte", "grupo", "franja", "perfil", "nivel",
                "incentivos"]
    vista = lista[columnas].reset_index(drop=True)
    st.caption(f"{ui.num(len(vista))} participantes · primero nivel alto y más días sin conexión o consumo.")
    st.dataframe(vista, hide_index=True, width="stretch", height=480, column_config=E.COLUMNAS_TABLA)
    exportar = vista.rename(columns=E.etiquetas(columnas))
    exportar = exportar.round({col: 1 for col in exportar.select_dtypes("number").columns})
    seguridad.boton_descarga("Descargar Excel", exportar, "TCF10_estrategias_acompanamiento.xlsx", "Estrategias",
                             titulo="TCF10 · Estrategias de acompañamiento", clave="at_dl_estrategias")
