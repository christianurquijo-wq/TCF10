import io

import pandas as pd
import streamlit as st

from tcf10 import config as C
from tcf10 import data, icp, metrics, ui

ui.inicio("Revisión del ICP", "Índice de Cumplimiento del Plan: cálculo detallado por participante, cohorte y semana")
df = ui.datos()
hoy = ui.fecha_corte()
tablas, inicios, origenes, avisos = data.lineas_base()

st.markdown(
    "**ICP = % de avance real ÷ % de avance esperado.** "
    "% real = horas válidas (sincrónicas por asistencia + asincrónicas por consumo, cada una hasta su tope) ÷ 90 h. "
    "% esperado = horas base **acumuladas** de las semanas exigidas según «Líneas Base - Detalle» de la cohorte "
    "(columna *Horas Decimal*, por curso y nivel) ÷ 90 h. Las 8 semanas se cuentan desde el inicio fijo de la cohorte "
    "y **cierran el domingo a las 11:59 p. m.**; se exigen las semanas 1 a la semana en curso, **incluida** "
    "(en la semana 4, las semanas 1 a 4).")
for a in avisos:
    st.warning(a, icon=":material/warning:")

COLS = {"id_sis": "ID SIS", "nombre_completo": "Nombre", "documento": "Documento", "cohorte": "Cohorte",
        "perfil": "Programa", "nivel": "Nivel", "grupo": "Grupo", "inicio_plan": "Inicio del plan",
        "semana_plan": "Semana del plan", "semana_exigida": "Se exigen semanas 1 a", "horas_base_acum":
        "Horas base acumuladas", "linea_base": "% esperado", "horas_sinc_val": "Horas sincrónicas",
        "horas_asinc_val": "Horas asincrónicas", "horas_validas": "Horas válidas", "pct_real": "% real", "icp": "ICP",
        "riesgo": "Estado", "origen_linea": "Línea base"}
CFG = {"% esperado": st.column_config.NumberColumn(format="percent"),
       "% real": st.column_config.NumberColumn(format="percent"),
       "ICP": st.column_config.NumberColumn(format="percent"),
       "ID SIS": st.column_config.NumberColumn(format="%d"),
       "Inicio del plan": st.column_config.DateColumn(format="DD/MM/YYYY"),
       "Horas base acumuladas": st.column_config.NumberColumn(format="%.2f"),
       "Horas sincrónicas": st.column_config.NumberColumn(format="%.2f"),
       "Horas asincrónicas": st.column_config.NumberColumn(format="%.2f"),
       "Horas válidas": st.column_config.NumberColumn(format="%.2f")}


def _tabla_personas(d: pd.DataFrame) -> pd.DataFrame:
    from vista_atenea import comun
    t = comun.con_identidad(d.reset_index(drop=True))
    t["id_sis"] = pd.to_numeric(t["id_sis"], errors="coerce").where(lambda s: s > 0)
    return t[[c for c in COLS if c in t]].rename(columns=COLS)


def _linea_base_cohorte(n: int) -> pd.DataFrame:
    t = tablas.get(n)
    return t if t is not None and not t.empty else icp.tabla_fija()


def _pivote(t: pd.DataFrame, exigida: int) -> pd.DataFrame:
    p = t.pivot_table(index=["curso", "nivel"], columns="semana", values="horas_acum", aggfunc="sum").reset_index()
    p.columns = ["Curso", "Nivel"] + [f"S{int(s)}{' ◀' if int(s) == exigida else ''}" for s in p.columns[2:]]
    return p


pest_personas, pest_linea, pest_reporte, pest_conc = ui.pestanas(["Por participante", "Línea base por cohorte",
                                                                  "Reporte por cohorte y semana",
                                                                  "Aprobados vs. SIS"], "icp")

with pest_personas:
    f = ui.barra_filtros(df, "icp", ("cohorte", "perfil", "nivel", "grupo"))
    form = f[f["enrolado"] & f["cohorte_iniciada"]] if "cohorte_iniciada" in f else f[f["enrolado"]]
    cols = st.columns(4)
    with cols[0]:
        ui.tarjeta("Participantes", ui.num(len(form)), "formalizados con la cohorte iniciada", ui.NOCHE)
    with cols[1]:
        ui.tarjeta("ICP promedio", ui.pct(pd.to_numeric(form["icp"], errors="coerce").mean()), "con ICP calculado",
                   ui.AZUL)
    with cols[2]:
        sem = form.groupby("cohorte")["semana_plan"].max() if len(form) else pd.Series(dtype=int)
        ui.tarjeta("Semana del plan", " · ".join(f"{k}: S{int(v)}" for k, v in sem.items()) or "–",
                   f"corte {hoy:%d/%m/%Y} 11:59 p. m.", ui.AZUL_PROFUNDO)
    with cols[3]:
        fijas = int(form["origen_linea"].eq(icp.ORIGEN_FIJO).sum()) if "origen_linea" in form else 0
        ui.tarjeta("Con curva de respaldo", ui.num(fijas), "sin «Líneas Base - Detalle» leído", ui.NARANJA)
    tabla = _tabla_personas(form)
    buscar = st.text_input("Buscar participante (nombre, documento o ID SIS)", key="icp_buscar",
                           icon=":material/search:")
    if buscar.strip():
        b = buscar.strip().lower()
        tabla = tabla[tabla.astype(str).apply(lambda s: s.str.lower().str.contains(b, regex=False)).any(axis=1)]
    st.caption(f"{ui.num(len(tabla))} participantes. Ordena por cualquier columna; «% esperado» y «Horas base "
               "acumuladas» son las del curso y nivel de cada persona en las semanas exigidas.")
    st.dataframe(tabla, hide_index=True, width="stretch", height=460, column_config=CFG)
    if len(tabla):
        opciones = {int(i): f"{n or 'Sin nombre'} · ID {int(i)}" for i, n in zip(tabla["ID SIS"].dropna(),
                                                                                 tabla.loc[tabla["ID SIS"].notna(),
                                                                                           "Nombre"])}
        elegido = st.selectbox("Ver el cálculo paso a paso de…", list(opciones), format_func=opciones.get, index=None,
                               placeholder="Elige un participante", key="icp_uno")
        if elegido is not None:
            r = tabla[tabla["ID SIS"] == elegido].iloc[0]
            esp = r["% esperado"]
            st.markdown(
                f"1. **Semana del plan:** {int(r['Semana del plan'])} (inicio {pd.Timestamp(r['Inicio del plan']):%d/%m/%Y}; "
                f"cierre los domingos) → se exigen las semanas **1 a {int(r['Se exigen semanas 1 a'])}**.\n"
                f"2. **Horas base acumuladas** ({r['Programa']} · {r['Nivel']}): **{r['Horas base acumuladas']:.2f} h** "
                f"→ % esperado = {r['Horas base acumuladas']:.2f} ÷ 90 = **{ui.pct(esp)}**.\n"
                f"3. **Horas válidas:** {r['Horas sincrónicas']:.2f} h sincrónicas + {r['Horas asincrónicas']:.2f} h "
                f"asincrónicas = **{r['Horas válidas']:.2f} h** → % real = {r['Horas válidas']:.2f} ÷ 90 = "
                f"**{ui.pct(r['% real'])}**.\n"
                f"4. **ICP** = {ui.pct(r['% real'])} ÷ {ui.pct(esp)} = **{ui.pct(r['ICP'])}** → estado "
                f"**{r['Estado']}**.\n\n"
                f"Línea base: {r['Línea base']}.")
    st.download_button("Descargar CSV (detalle del ICP)", tabla.to_csv(index=False).encode("utf-8-sig"),
                       f"tcf10_revision_icp_{hoy:%Y%m%d}.csv", "text/csv", icon=":material/download:", key="icp_csv")

with pest_linea:
    cohortes = sorted({int(n) for n in df["cohorte"].map(icp.numero_cohorte).dropna()} | set(tablas))
    if not cohortes:
        st.info("No hay cohortes en la base.", icon=":material/info:")
    else:
        n = st.selectbox("Cohorte", cohortes, format_func=lambda k: f"Cohorte {k}", key="icp_lb_coh")
        t = _linea_base_cohorte(n)
        ini = inicios.get(n)
        s = icp.semana_plan(ini, hoy) if ini is not None else 0
        st.caption(f"Origen: {origenes.get(n, icp.ORIGEN_FIJO) if n in tablas else icp.ORIGEN_FIJO} · inicio del plan "
                   + (f"{ini:%d/%m/%Y}" if ini is not None else "sin fecha fija (TCF10_ICP_INICIOS)")
                   + f" · semana del plan al {hoy:%d/%m/%Y}: {s} · se exigen las semanas 1 a {icp.semana_exigida(s)} (◀)")
        st.markdown("**Horas base acumuladas por semana**")
        st.dataframe(_pivote(t, icp.semana_exigida(s)), hide_index=True, width="stretch")
        det = t.rename(columns={"curso": "Curso", "nivel": "Nivel", "semana": "Semana",
                                "horas_semana": "Horas de la semana", "horas_acum": "Horas acumuladas",
                                "pct_acum": "% esperado acumulado"})
        st.markdown("**Detalle (curso × nivel × semana)**")
        st.dataframe(det, hide_index=True, width="stretch", height=360,
                     column_config={"% esperado acumulado": st.column_config.NumberColumn(format="percent")})
        tot = t[t["semana"] == icp.SEMANAS]
        for r in tot[(tot["horas_acum"] - C.HORAS_TOTALES).abs() > 0.5].itertuples():
            st.warning(f"{r.curso} {r.nivel}: el Detalle suma {r.horas_acum:.2f} h en las 8 semanas (se esperan "
                       f"{C.HORAS_TOTALES:g} h).", icon=":material/rule:")

with pest_reporte:
    cohortes = sorted({int(n) for n in df["cohorte"].map(icp.numero_cohorte).dropna()})
    if not cohortes:
        st.info("No hay cohortes en la base.", icon=":material/info:")
    else:
        c1, c2 = st.columns(2)
        n = c1.selectbox("Cohorte", cohortes, format_func=lambda k: f"Cohorte {k}", key="icp_rep_coh")
        ini = inicios.get(n)
        if ini is None:
            fi = pd.to_datetime(df.loc[df["cohorte"].map(icp.numero_cohorte) == n, "fecha_inicio"], errors="coerce")
            ini = fi.min() if fi.notna().any() else None
        if ini is None:
            st.warning("La cohorte no tiene fecha de inicio (TCF10_ICP_INICIOS).", icon=":material/event_busy:")
        else:
            actual = max(1, icp.semana_plan(ini, ui.hoy_real()))
            semana = c2.selectbox("Semana del plan", list(range(1, actual + 1)), index=actual - 1,
                                  format_func=lambda k: f"Semana {k} · cierra {icp.fin_semana(ini, k):%d/%m/%Y}",
                                  key="icp_rep_sem")
            cierre = min(icp.fin_semana(ini, semana), ui.hoy_real())
            st.caption(f"El reporte se reconstruye con corte al {cierre:%d/%m/%Y} a las 11:59 p. m."
                       + (" (semana en curso: corte a hoy)." if cierre < icp.fin_semana(ini, semana) else "."))

            @st.dialog("¿Generar el reporte del ICP?")
            def _confirmar(n: int, semana: int, cierre: pd.Timestamp) -> None:
                st.markdown(f"Se generará el reporte de **Cohorte {n} · semana {semana}** con corte al "
                            f"**{cierre:%d/%m/%Y} 11:59 p. m.**: detalle del ICP por participante, resumen por "
                            "programa y nivel, y la línea base usada. Puede tardar un poco si es una fecha pasada.")
                a, b = st.columns(2)
                if b.button("Cancelar", width="stretch", key="icp_rep_no"):
                    st.rerun()
                if a.button("Sí, generar", type="primary", width="stretch", key="icp_rep_si"):
                    with st.spinner("Reconstruyendo el corte…"):
                        base, _ = ui._preparado(cierre, getattr(metrics, "VERSION", ""), cierre < ui.hoy_real())
                        d = base[base["enrolado"] & base["cohorte"].map(icp.numero_cohorte).eq(n)]
                        personas = _tabla_personas(d)
                        resumen = (d.groupby(["perfil", "nivel"]).agg(
                            participantes=("id_sis", "size"), horas_base=("horas_base_acum", "mean"),
                            pct_esperado=("linea_base", "mean"), horas_validas=("horas_validas", "mean"),
                            icp_promedio=("icp", "mean")).reset_index()
                            .rename(columns={"perfil": "Programa", "nivel": "Nivel", "participantes": "Participantes",
                                             "horas_base": "Horas base acumuladas", "pct_esperado": "% esperado",
                                             "horas_validas": "Horas válidas (promedio)",
                                             "icp_promedio": "ICP promedio"}))
                        buf = io.BytesIO()
                        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
                            pd.DataFrame({"Campo": ["Cohorte", "Semana del plan", "Corte", "Se exigen semanas 1 a",
                                                    "Regla"],
                                          "Valor": [f"Cohorte {n}", semana, f"{cierre:%d/%m/%Y} 11:59 p. m.",
                                                    icp.semana_exigida(semana),
                                                    "ICP = (horas válidas ÷ 90) ÷ (horas base acumuladas de las "
                                                    "semanas exigidas ÷ 90)"]}).to_excel(
                                xw, sheet_name="Resumen", index=False)
                            resumen.to_excel(xw, sheet_name="Por programa y nivel", index=False)
                            personas.to_excel(xw, sheet_name="Participantes", index=False)
                            _linea_base_cohorte(n).to_excel(xw, sheet_name="Línea base", index=False)
                        st.session_state["icp_rep_archivo"] = (
                            buf.getvalue(), f"TCF10_ICP_C{n}_S{semana}_{cierre:%Y%m%d}.xlsx", len(personas))
                archivo = st.session_state.get("icp_rep_archivo")
                if archivo:
                    st.success(f"Reporte listo: {ui.num(archivo[2])} participantes.", icon=":material/check_circle:")
                    st.download_button("Descargar Excel", archivo[0], archivo[1],
                                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                       icon=":material/download:", type="primary", key="icp_rep_dl")

            if st.button("Generar reporte de cohorte y semana", icon=":material/summarize:", key="icp_rep_btn"):
                st.session_state.pop("icp_rep_archivo", None)
                _confirmar(n, semana, cierre)

with pest_conc:
    from tcf10 import conciliacion as K
    st.markdown("Compara **«Aprobado Operador» del tablero** con las personas que tienen **63 h válidas o más en el "
                "SIS** (misma regla: sesiones × 4 h hasta 31,5 h + recursos completados hasta 58,5 h). El tablero solo "
                "cuenta a los formalizados de la base de Formalización y excluye las cuentas de prueba.")
    if data.modo_demo():
        st.info("Disponible con los datos reales (BigQuery).", icon=":material/info:")
    elif st.button("Consultar el SIS y conciliar", icon=":material/compare_arrows:", key="icp_conc_btn"):
        st.session_state["icp_conc"] = True
    if st.session_state.get("icp_conc") and not data.modo_demo():
        try:
            sis = data.aprobados_sis()
        except Exception as e:
            st.error(f"No se pudo consultar el SIS: {type(e).__name__}: {str(e)[:300]}", icon=":material/error:")
            sis = None
        if sis is not None:
            c = K.conciliar(sis, df)
            r = K.resumen(c, df)
            k1, k2, k3 = st.columns(3)
            with k1:
                ui.tarjeta("Aprobados en el SIS", ui.num(r["sis"]), "63 h válidas o más (vistas VTD10)", ui.NOCHE)
            with k2:
                ui.tarjeta("Aprobados en el tablero", ui.num(r["tablero"]), "formalizados, sin cuentas de prueba",
                           ui.AZUL)
            with k3:
                ui.tarjeta("Diferencias", ui.num(r["diferencias"]), "personas que explican la brecha", ui.NARANJA)
            dif = c[c["motivo"] != K.EN_AMBOS].copy()
            if dif.empty:
                st.success("Las dos cifras coinciden persona por persona.", icon=":material/check_circle:")
            else:
                st.markdown("**Personas que explican la diferencia**")
                st.dataframe(dif.rename(columns={
                    "id_sis": "ID SIS (SIS)", "documento_sis": "Documento (SIS)", "horas_sis": "Horas en el SIS",
                    "id_sis_tablero": "ID SIS en el tablero", "estado_tablero": "Estado en el tablero",
                    "horas_tablero": "Horas en el tablero", "motivo": "Motivo"}), hide_index=True, width="stretch",
                    column_config={"ID SIS (SIS)": st.column_config.NumberColumn(format="%d"),
                                   "ID SIS en el tablero": st.column_config.NumberColumn(format="%d")})
            st.download_button("Descargar conciliación (CSV)", c.to_csv(index=False).encode("utf-8-sig"),
                               f"tcf10_conciliacion_aprobados_{hoy:%Y%m%d}.csv", "text/csv",
                               icon=":material/download:", key="icp_conc_dl")
