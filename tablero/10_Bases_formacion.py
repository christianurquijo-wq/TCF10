import streamlit as st

import pandas as pd

from tcf10 import ajustes, cortes, db_formacion, ui, validacion

ui.inicio("Bases de formación", "Grupo, fechas, horas por modalidad y % de avance en la DB Formación de cada cohorte")

banner = st.container()


@st.cache_data(ttl=120, show_spinner=False)
def _registro() -> dict:
    return validacion.leer()


def _fecha_entrada(e: dict) -> str:
    partes = str(e.get("corte", "")).split("_")
    try:
        if len(partes) == 2:
            return f"{pd.Timestamp(partes[0]):%d/%m/%Y} 00:00 – {pd.Timestamp(partes[1]):%d/%m/%Y} 23:59"
        return f"{pd.Timestamp(partes[0]):%d/%m/%Y}"
    except (ValueError, TypeError):
        return str(e.get("corte", ""))


def _pintar_banner() -> None:
    with banner:
        try:
            reg = _registro()
        except Exception as e:
            st.warning(f"No pude leer la validación de los reportes: {type(e).__name__}: {str(e)[:200]}",
                       icon=":material/warning:")
            return
        hechos_ = globals().get("hechos")
        estados = {k: validacion.vigente(e, hechos_) for k, e in reg.items()}
        viejos = [e for k, e in reg.items() if e.get("total") and estados[k] == "version_anterior"]
        malos = sorted((e for k, e in reg.items() if e.get("total") and estados[k] == "vigente"),
                       key=lambda e: (e.get("corte") or "9999", e.get("generado", "")), reverse=True)
        if viejos:
            st.info(f"{len(viejos)} corte(s) con alertas son copias de una versión anterior del cálculo: se rehacen "
                    "en la próxima corrida (o con «Generar cortes faltantes») y se validan de nuevo.",
                    icon=":material/update:")
        if not malos:
            vig = [e for k, e in reg.items() if estados[k] == "vigente"]
            if vig:
                ultima = max(e.get("revisado") or e.get("generado", "") for e in vig)
                st.success(f"Validación ATENEA al día: los {len(vig)} reportes vigentes tienen estados autorizados y "
                           f"campos completos (última revisión {ultima}).", icon=":material/verified:")
            return
        personas = {p.get("documento") for e in malos for p in e.get("problemas", [])}
        st.error(f"**{len(malos)} reporte(s) con datos que ATENEA no acepta · {len(personas)} persona(s) a revisar.** "
                 "Ya se generaron: corrige la causa y vuelve a generarlos (*Actualizar bases de formación* o "
                 "*Rehacer este corte*). Al regenerarlos bien, salen de esta alerta.", icon=":material/report:")
        lineas = []
        for e in malos[:20]:
            fecha = f" {_fecha_entrada(e)}" if e.get("corte") else ""
            extra = f" · {' '.join(e['generales'])}" if e.get("generales") else ""
            cuando = f" · revisado {e['revisado']}" if e.get("revisado") else f" · generado {e.get('generado', '')}"
            lineas.append(f"- **{e['tipo']}{fecha}** · [{e['archivo']}]({e['url']}) — {e['resumen']}{extra}{cuando}")
        if len(malos) > 20:
            lineas.append(f"- … y {len(malos) - 20} reporte(s) más (ver el detalle).")
        st.markdown("\n".join(lineas))
        filas = [{"Reporte": e["tipo"], "Corte": _fecha_entrada(e) if e.get("corte") else "Base viva", "Archivo": e["archivo"],
                  "Documento": p.get("documento"), "ID SIS": p.get("id_sis"), "Fila": p.get("fila"),
                  "Estado escrito": p.get("estado"), "Inicio escrito": p.get("inicio", ""),
                  "Fin escrito": p.get("fin", ""), "Qué revisar": p.get("problemas"), "Abrir": e["url"]}
                 for e in malos for p in e.get("problemas", [])]
        if filas:
            with st.expander(f"Detalle por persona ({len(filas)} filas)", icon=":material/person_search:"):
                st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
                             column_config={"ID SIS": st.column_config.NumberColumn(format="%d"),
                                            "Abrir": st.column_config.LinkColumn(display_text="Abrir archivo")})
        if st.button("Revisar otra vez los archivos marcados", icon=":material/fact_check:", key="val_revisar",
                     help="Abre cada archivo marcado y vuelve a validar lo que tiene escrito (estado, ICP, grupo, "
                          "fechas, horas). Si ya está bien, sale de la alerta."):
            with st.status("Revisando los archivos…", expanded=True):
                validacion.revalidar(malos, log=st.write)
            _registro.clear()
            st.rerun()


try:
    ids = db_formacion.ids_archivos()
except ajustes.FaltaAjuste:
    st.error("Falta **DB_FORMACION_IDS** (IDs de la DB Formación Cohorte 1 y 2, separados por coma). En Streamlit Cloud "
             "agrégala en *Settings › Secrets* como clave raíz, **arriba de cualquier `[sección]`**: "
             "`DB_FORMACION_IDS = \"<id C1>,<id C2>\"`. En local, en el archivo `.env`.", icon=":material/key_off:")
    _pintar_banner()
    st.stop()
st.caption("Archivos: " + " · ".join(f"[{i[:8]}…](https://docs.google.com/spreadsheets/d/{i}/edit)" for i in ids))

@st.cache_data(ttl=300, show_spinner=False)
def _decimales_guardados() -> int:
    return db_formacion.decimales_icp()


def _guardar_decimales() -> None:
    try:
        validacion.guardar_config({"icp_decimales": int(st.session_state["icp_decimales"])})
        _decimales_guardados.clear()
        st.session_state["icp_dec_msg"] = ("ok", "Guardado: las corridas automáticas también lo usarán.")
    except Exception as e:
        st.session_state["icp_dec_msg"] = ("error", f"Se usará solo en esta sesión; no se pudo guardar: "
                                                    f"{type(e).__name__}: {str(e)[:150]}")


def _ejemplo_icp(n: int) -> str:
    return f"{0.81234567 * 100:.{n}f} %".replace(".", ",")


if "icp_decimales" not in st.session_state:
    st.session_state["icp_decimales"] = _decimales_guardados()
c_dec, c_ej = st.columns([1, 2])
with c_dec:
    st.selectbox("Decimales del ICP (%) en los reportes", db_formacion.OPCIONES_DECIMALES, key="icp_decimales",
                 format_func=lambda n: f"{n} decimal{'es' if n != 1 else ''} · {_ejemplo_icp(n)}",
                 on_change=_guardar_decimales,
                 help="Se aplica al actualizar las bases y al generar o rehacer cortes. Queda guardado en la "
                      "carpeta de cortes, así que también lo usan las corridas automáticas (7:05 a. m. y 11:59 p. m.).")
DECIMALES = int(st.session_state["icp_decimales"])
with c_ej:
    st.caption(f"Así sale el ICP en la columna **ICP** de Seg.Formación: **{_ejemplo_icp(DECIMALES)}**. Los cortes ya "
               "generados no cambian solos: usa *Rehacer este corte* para los que necesites con el nuevo formato.")
    msg = st.session_state.pop("icp_dec_msg", None)
    if msg:
        (st.success if msg[0] == "ok" else st.warning)(msg[1], icon=":material/save:" if msg[0] == "ok"
                                                       else ":material/warning:")

if st.button("Actualizar bases de formación ahora", type="primary", icon=":material/sync:"):
    mensajes = []
    with st.status("Actualizando…", expanded=True) as estado:
        try:
            resultados = db_formacion.actualizar_todo(log=lambda m: (mensajes.append(m), st.write(m)),
                                                      decimales=DECIMALES)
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
                res = cortes.generar(log=st.write, tipos=tipo_gen, maximo=int(tope), decimales=DECIMALES)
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
                    res = cortes.generar(fecha=f, forzar=True, solo=[sid], tipos=per, log=st.write,
                                         decimales=DECIMALES)
                except Exception as e:
                    res = [{"archivo": elegido, "corte": "", "error": f"{type(e).__name__}: {e}"}]
            _mostrar(res)

st.divider()
st.subheader("Reporte por rango de fechas")
st.markdown("Herramienta **adicional** para los reportes que ATENEA pide entre dos fechas: no reemplaza los cortes "
            "diarios, semanales ni mensuales. Genera **un archivo por cohorte** con el mismo formato y el mismo cálculo "
            "de un corte, pero solo con la asistencia y los recursos completados **dentro del rango**; estado, ICP, "
            "abandonos y semana se toman al día final. Queda en la subcarpeta **Por rango** de la carpeta de cortes, "
            "pasa por la validación de ATENEA y se puede descargar en Excel.")
ayer = (ui.hoy_real() - pd.Timedelta(days=1)).normalize()
inicios_coh = [c.inicio for c in lista if c.inicio is not None]
minimo = min(inicios_coh) if inicios_coh else ayer - pd.Timedelta(days=120)
if ayer < minimo:
    st.info("Todavía no hay días completos para reportar.", icon=":material/event_upcoming:")
else:
    r1, r2 = st.columns([1, 1])
    with r1:
        rango = st.date_input("Fechas (inicio y fin)", value=(max(minimo, ayer - pd.Timedelta(days=6)).date(), ayer.date()),
                              min_value=minimo.date(), max_value=ayer.date(), format="DD/MM/YYYY", key="rango_fechas",
                              help="La fecha de fin puede ser máximo ayer: el día de hoy todavía no termina.")
    with r2:
        opciones_coh = {c.titulo: c.sheet_id for c in lista}
        elegidas = st.multiselect("Cohortes", list(opciones_coh), default=list(opciones_coh), key="rango_cohortes",
                                  help="Se genera un archivo por cada cohorte elegida.")
    desde_r = pd.Timestamp(rango[0]) if isinstance(rango, (list, tuple)) and len(rango) >= 1 else None
    hasta_r = pd.Timestamp(rango[1]) if isinstance(rango, (list, tuple)) and len(rango) == 2 else None
    errores_r = cortes.validar_rango(desde_r, hasta_r) if desde_r is not None and hasta_r is not None else \
        ["Elige la fecha de inicio y la de fin (dos clics en el calendario)."]
    if not elegidas:
        errores_r.append("Elige al menos una cohorte.")
    if errores_r:
        for e_ in errores_r:
            st.warning(e_, icon=":material/event_busy:")
    else:
        dias_r = (hasta_r - desde_r).days + 1
        st.info(f"**Intervalo exacto:** {cortes.intervalo_texto(desde_r, hasta_r)} · {dias_r} día(s) completo(s). "
                f"Se generarán **{len(elegidas)}** archivo(s): "
                + ", ".join(f"*{cortes.nombre_rango(next(c for c in lista if c.titulo == t_), desde_r, hasta_r)}*"
                            for t_ in elegidas), icon=":material/schedule:")
        if st.button("Generar reporte por rango", type="primary", icon=":material/date_range:", key="rango_generar"):
            with st.status("Generando reportes por rango…", expanded=True) as estado_r:
                try:
                    res_r = cortes.generar_rango(desde_r, hasta_r, solo=[opciones_coh[t_] for t_ in elegidas],
                                                 log=st.write, decimales=DECIMALES)
                except Exception as e:
                    res_r = [{"archivo": "Reporte por rango", "error": f"{type(e).__name__}: {e}"}]
                err_r = [r for r in res_r if "error" in r]
                estado_r.update(label="Listo" if not err_r else f"Terminó con {len(err_r)} error(es)",
                                state="complete" if not err_r else "error")
            st.session_state["rango_resultados"] = res_r
            _registro.clear()
    for i_, r in enumerate(st.session_state.get("rango_resultados", [])):
        if "error" in r:
            st.error(f"{r['archivo']}: {r['error']}", icon=":material/error:")
            continue
        st.success(f"**{r['archivo']}** · {r['intervalo']} · {r['personas']} personas · "
                   f"[Abrir en Drive]({r['url']})", icon=":material/check_circle:")
        if r.get("xlsx"):
            st.download_button(f"Descargar Excel · {r['nombre']}", r["xlsx"], f"{r['nombre']}.xlsx", cortes.XLSX,
                               icon=":material/download:", key=f"rango_xlsx_{i_}")
        for a in r.get("avisos", []):
            st.warning(a, icon=":material/warning:")
        if r.get("revisar"):
            st.error(f"{r['revisar']} registro(s) que ATENEA no acepta — {r.get('resumen_validacion', '')}. "
                     "Mira la alerta de arriba.", icon=":material/report:")

_pintar_banner()
