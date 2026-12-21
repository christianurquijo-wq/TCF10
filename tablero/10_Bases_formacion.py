import streamlit as st

import pandas as pd

from tcf10 import ajustes, cortes, db_formacion, ui, validacion

ui.inicio("Bases de formación", "Grupo, fechas, horas por modalidad y % de avance en la DB Formación de cada cohorte")

banner = st.container()


@st.cache_data(ttl=120, show_spinner=False)
def _registro() -> dict:
    return validacion.leer()


def _pintar_banner() -> None:
    with banner:
        try:
            reg = _registro()
        except Exception as e:
            st.warning(f"No pude leer la validación de los reportes: {type(e).__name__}: {str(e)[:200]}",
                       icon=":material/warning:")
            return
        malos = sorted((e for e in reg.values() if e.get("total")),
                       key=lambda e: (e.get("corte") or "9999", e.get("generado", "")), reverse=True)
        if not malos:
            if reg:
                ultima = max(e.get("generado", "") for e in reg.values())
                st.success(f"Validación ATENEA al día: los {len(reg)} reportes revisados tienen estados autorizados y "
                           f"campos completos (última revisión {ultima}).", icon=":material/verified:")
            return
        personas = {p.get("documento") for e in malos for p in e.get("problemas", [])}
        st.error(f"**{len(malos)} reporte(s) con datos que ATENEA no acepta · {len(personas)} persona(s) a revisar.** "
                 "Ya se generaron: corrige la causa y vuelve a generarlos (*Actualizar bases de formación* o "
                 "*Rehacer este corte*). Al regenerarlos bien, salen de esta alerta.", icon=":material/report:")
        lineas = []
        for e in malos[:20]:
            fecha = f" {pd.Timestamp(e['corte']):%d/%m/%Y}" if e.get("corte") else ""
            extra = f" · {' '.join(e['generales'])}" if e.get("generales") else ""
            lineas.append(f"- **{e['tipo']}{fecha}** · [{e['archivo']}]({e['url']}) — {e['resumen']}{extra}")
        if len(malos) > 20:
            lineas.append(f"- … y {len(malos) - 20} reporte(s) más (ver el detalle).")
        st.markdown("\n".join(lineas))
        filas = [{"Reporte": e["tipo"], "Corte": e.get("corte") or "Base viva", "Archivo": e["archivo"],
                  "Documento": p.get("documento"), "ID SIS": p.get("id_sis"), "Fila": p.get("fila"),
                  "Estado escrito": p.get("estado"), "Qué revisar": p.get("problemas"), "Abrir": e["url"]}
                 for e in malos for p in e.get("problemas", [])]
        if filas:
            with st.expander(f"Detalle por persona ({len(filas)} filas)", icon=":material/person_search:"):
                st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                             column_config={"ID SIS": st.column_config.NumberColumn(format="%d"),
                                            "Abrir": st.column_config.LinkColumn(display_text="Abrir archivo")})

st.markdown(f"""
Escribe en la pestaña **Seg.Formación** de cada archivo, por documento:
**GRUPO DE FORMACIÓN**, **FECHA_INICIO_FORMACIÓN**, **FECHA_FIN_FORMACIÓN**, **SÍNCRONO (35%)** y
**ASÍNCRONO (65%)** en horas completadas, **PORCENTAJE_AVANCE_FORMACIÓN** (horas completadas ÷ 90 h),
**ICP** y **ESTADO_ESTUDIANTE** (los del tablero: horas ÷ línea base del curso y nivel a la fecha, y los estados
del «Esquema TCF10»), la **semana** de la cohorte en N3 y, para quien está en **Abandono** o **Retiro** en el
seguimiento interno,
**FECHA ABANDONO FORMACIÓN**, **RAZÓN DEL ABANDONO** y **LINK REPOSITORIO EVIDENCIA** (con hipervínculo, desde
«Fecha deserción», «Motivo desercion» y «Coherencia del motivo»). En los cortes solo aparecen los abandonos con fecha
en o antes del día del corte; sin abandono a esa fecha queda «N.A.». Quien no cruza con el SIS queda en blanco
con 0 h y aparece en la pestaña «{db_formacion.PESTANA_CONTROL}».

Se actualiza solo de lunes a sábado a las 7:05 a. m. y el domingo a las 11:59 p. m.; usa este botón si necesitas los datos de este momento.
""")
try:
    ids = db_formacion.ids_archivos()
except ajustes.FaltaAjuste:
    st.error("Falta **DB_FORMACION_IDS** (IDs de la DB Formación Cohorte 1 y 2, separados por coma). En Streamlit Cloud "
             "agrégala en *Settings › Secrets* como clave raíz, **arriba de cualquier `[sección]`**: "
             "`DB_FORMACION_IDS = \"<id C1>,<id C2>\"`. En local, en el archivo `.env`.", icon=":material/key_off:")
    _pintar_banner()
    st.stop()
st.caption("Archivos: " + " · ".join(f"[{i[:8]}…](https://docs.google.com/spreadsheets/d/{i}/edit)" for i in ids))

if st.button("Actualizar bases de formación ahora", type="primary", icon=":material/sync:"):
    mensajes = []
    with st.status("Actualizando…", expanded=True) as estado:
        try:
            resultados = db_formacion.actualizar_todo(log=lambda m: (mensajes.append(m), st.write(m)))
        except Exception as e:
            resultados = [{"archivo": "Datos del tablero", "error": f"{type(e).__name__}: {e}"}]
        errores = [r for r in resultados if "error" in r]
        estado.update(label="Listo" if not errores else f"Terminó con {len(errores)} error(es)",
                      state="complete" if not errores else "error")
    _registro.clear()
    for r in resultados:
        if "error" in r:
            st.error(f"{r['archivo']}: {r['error']}", icon=":material/error:")
        else:
            st.success(f"{r['archivo']}: {r['personas']} personas · {r['sin_cruce']} sin cruce · "
                       f"{r.get('abandonos', 0)} abandonos · semana {r['semana']}", icon=":material/check_circle:")
            for a in r.get("avisos", []):
                st.warning(a, icon=":material/warning:")
            if r.get("revisar"):
                st.error(f"{r['archivo']}: {r['revisar']} registro(s) que ATENEA no acepta — "
                         f"{r.get('resumen_validacion', '')}. Mira la alerta de arriba.", icon=":material/report:")


with st.expander("Abandonos del seguimiento interno que van a las bases (V, W, X)", icon=":material/person_remove:"):
    from tcf10 import data as _data
    _s, _aviso = _data._seguimiento() if _data.modo() == "completo" else (pd.DataFrame(), "")
    if _aviso:
        st.warning(_aviso, icon=":material/warning:")
    _ab = _s[_s["abandono_confirmado"]] if len(_s) else _s
    if _ab.empty:
        st.info("No hay personas en Abandono o Retiro en el seguimiento interno.", icon=":material/info:")
    else:
        _t = pd.DataFrame({
            "ID SIS": _ab["id_sis"], "Documento": _ab.get("seg_documento"), "Estado": _ab["seg_estado"],
            "Fecha deserción": pd.to_datetime(_ab["seg_fecha"]).dt.date, "Motivo": _ab["seg_motivo"],
            "Enlaces": _ab["seg_enlaces"].map(len),
            "Sale en": ["todos los reportes desde el " + f"{f:%d/%m/%Y}" if pd.notna(f) else
                        "solo la pestaña viva (falta la fecha)" for f in pd.to_datetime(_ab["seg_fecha"])]})
        st.caption(f"{len(_t)} abandonos. Cada uno aparece en todo reporte (diario, semanal, mensual) con fecha en o "
                   "después de su fecha de deserción; se cruzan por documento.")
        st.dataframe(_t.sort_values("Fecha deserción"), hide_index=True, width="stretch",
                     column_config={"Fecha deserción": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                    "ID SIS": st.column_config.NumberColumn(format="%d")})

st.divider()
st.subheader("Cortes de formación · 11:59 p. m.")
st.markdown("""
Se guarda una **copia completa** del archivo de cada cohorte, con las cifras reconstruidas **hasta ese día** y todas las
pestañas **congeladas en valores** (ICP y estado incluidos). Las copias no cambian después.

| Tipo | Cuándo | Hasta |
|---|---|---|
| **Diario** | todos los días, 11:59 p. m. | último FECHA_FIN de la cohorte |
| **Semanal** | domingo, 11:59 p. m. | domingo de cierre (primer domingo en o después del último FECHA_FIN) |
| **Mensual** | día 25, 11:59 p. m. | primer 25 en o después del último FECHA_FIN |

Quedan en las subcarpetas **Diario**, **Semanal** y **Mensual** de la carpeta de cortes. Un día cuenta como cumplido a
partir de las 11:00 p. m.
""")
carpeta = cortes.carpeta_cortes()
if not carpeta:
    st.warning("Falta la carpeta de cortes: agrega `DB_FORMACION_CARPETA_CORTES` en el .env o los Secrets. Debe estar "
               "en una unidad compartida, con la cuenta de servicio como «Administrador de contenido».",
               icon=":material/folder_off:")
    _pintar_banner()
    st.stop()


@st.cache_resource(ttl=300, show_spinner="Revisando cortes…")
def _estado():
    return cortes.estado()


try:
    lista, hechos, subs = _estado()
except Exception as e:
    st.error(f"No pude leer las cohortes o la carpeta de cortes: {type(e).__name__}: {e}", icon=":material/error:")
    _pintar_banner()
    st.stop()

enlaces = [f"[Carpeta de cortes](https://drive.google.com/drive/folders/{carpeta})"] + [
    f"[{cortes.SUBCARPETA[p]}](https://drive.google.com/drive/folders/{i})" for p, i in subs.items()]
st.caption(" · ".join(enlaces) + ("" if subs else " · las subcarpetas se crean en el primer corte"))

ETIQUETA = {"diario": "Diario", "semanal": "Semanal", "mensual": "Mensual (25)"}
filas, opciones = [], {}
for c in lista:
    for per in cortes.PERIODICIDADES:
        for f in c.fechas.get(per, []):
            previo = hechos.get((c.sheet_id, per, f"{f:%Y-%m-%d}"))
            filas.append({"Tipo": ETIQUETA[per], "Cohorte": c.titulo, "Semana": c.semana(f), "Fecha": f.date(),
                          "Día": cortes.DIAS[f.weekday()],
                          "Estado": ("✔ Generado" if cortes.al_dia(previo) else "↻ Por actualizar") if previo
                          else "Falta",
                          "Abrir": (previo or {}).get("webViewLink")})
            opciones[f"{ETIQUETA[per]} · {c.titulo} · semana {c.semana(f)} · {f:%d/%m/%Y}"] = (c.sheet_id, per, f)
tabla = pd.DataFrame(filas)
if tabla.empty:
    st.info("Todavía no hay días cumplidos en ninguna cohorte.", icon=":material/event_upcoming:")
else:
    resumen = (tabla.assign(Generados=tabla["Estado"].eq("✔ Generado"))
               .groupby("Tipo", sort=False).agg(Total=("Estado", "size"), Generados=("Generados", "sum")))
    cols = st.columns(len(resumen))
    for col, (tipo, r) in zip(cols, resumen.iterrows()):
        col.metric(tipo, f"{int(r['Generados'])} / {int(r['Total'])}", help="Generados / días de corte cumplidos")
    tipo_ver = st.segmented_control("Ver", list(ETIQUETA.values()), default="Semanal", key="cortes_tipo_ver")
    ver = tabla[tabla["Tipo"] == tipo_ver] if tipo_ver else tabla
    st.dataframe(ver.sort_values(["Fecha", "Cohorte"], ascending=[False, True]), hide_index=True,
                 width="stretch",
                 column_config={"Fecha": st.column_config.DateColumn(format="DD/MM/YYYY"),
                                "Abrir": st.column_config.LinkColumn(display_text="Abrir copia")})

faltan = int(tabla["Estado"].ne("✔ Generado").sum()) if not tabla.empty else 0


def _mostrar(resultados):
    _estado.clear()
    _registro.clear()
    for r in resultados:
        etiqueta = f"{r['archivo']} · {r.get('periodicidad', '')} · {r['corte']}"
        if "error" in r:
            st.error(f"{etiqueta}: {r['error']}", icon=":material/error:")
        elif r["estado"] in ("generado", "reemplazado"):
            st.success(f"{etiqueta}: {r['estado']} · semana {r['semana']} · {r['sin_cruce']} sin cruce · "
                       f"{r.get('abandonos', 0)} abandonos",
                       icon=":material/check_circle:")
            for a in r.get("avisos", []):
                st.warning(a, icon=":material/warning:")
            if r.get("revisar"):
                st.error(f"{etiqueta}: {r['revisar']} registro(s) que ATENEA no acepta — "
                         f"{r.get('resumen_validacion', '')}. Mira la alerta de arriba.", icon=":material/report:")
    pend = sum(1 for r in resultados if r.get("estado") == "pendiente")
    if pend:
        st.info(f"Quedan {pend} corte(s) para la siguiente corrida (tope por corrida).", icon=":material/schedule:")


izq, der = st.columns(2)
with izq:
    st.markdown("**Generar los que falten**")
    tipo_gen = st.selectbox("Tipo", ["todos", *cortes.PERIODICIDADES], key="cortes_tipo_gen",
                            format_func=lambda t: "Todos" if t == "todos" else ETIQUETA[t])
    tope = st.number_input("Tope de copias en esta corrida", 1, 200, 15, key="cortes_tope",
                           help="Cada copia tarda cerca de un minuto. Se hacen primero las más recientes.")
    st.caption(f"{faltan} corte(s) pendiente(s) en total, incluidos los «↻ Por actualizar» (copias anteriores a las "
               "columnas de abandono: se rehacen y la vieja va a la papelera).")
    if st.button("Generar cortes faltantes", type="primary", icon=":material/history:", disabled=not faltan):
        with st.status("Generando cortes…", expanded=True) as estado_ui:
            try:
                res = cortes.generar(log=st.write, tipos=tipo_gen, maximo=int(tope))
            except Exception as e:
                res = [{"archivo": "Cortes", "corte": "", "error": f"{type(e).__name__}: {e}"}]
            err = [r for r in res if "error" in r]
            estado_ui.update(label="Listo" if not err else f"Terminó con {len(err)} error(es)",
                             state="complete" if not err else "error")
        _mostrar(res)
with der:
    st.markdown("**Rehacer un corte**")
    if opciones:
        elegido = st.selectbox("Corte", sorted(opciones, key=lambda k: opciones[k][2]), index=len(opciones) - 1,
                               label_visibility="collapsed")
        st.caption("Crea la copia otra vez con los datos de hoy del SIS y manda la anterior a la papelera.")
        if st.button("Rehacer este corte", icon=":material/restart_alt:"):
            sid, per, f = opciones[elegido]
            with st.status("Rehaciendo…", expanded=True):
                try:
                    res = cortes.generar(fecha=f, forzar=True, solo=[sid], tipos=per, log=st.write)
                except Exception as e:
                    res = [{"archivo": elegido, "corte": "", "error": f"{type(e).__name__}: {e}"}]
            _mostrar(res)

_pintar_banner()
