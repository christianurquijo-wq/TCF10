import html
import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tcf10 import certificacion as CI
from tcf10 import config as C
from tcf10 import data, ui
from vista_atenea import comun

PAG = "ci"
COLOR_ETAPA = {"Sin avance": ui.GRIS, "En curso": ui.CELESTE, "Falta cierre": "#F5C04A",
               "Falta entregable": ui.NARANJA, "Certificado": ui.VERDE}
COLOR_ENTREGABLE = {"Entregado": ui.VERDE, "Pendiente": ui.NARANJA, "No aplica": ui.GRIS}
COLOR_ESTADO = {"Completo": ui.VERDE, CI.ENTREGADO: ui.VERDE, "En progreso": ui.CELESTE,
                "Sin completar": ui.NARANJA_CLARO, CI.POR_VERIFICAR: ui.NARANJA, "Sin registro de avance": ui.GRIS,
                "Sin estado reportado": "#C9CCD6"}
META = C.PAGOS["exito"]["indice_ofertado"]

ui.inicio("Certificación industria",
          "Cursos de Google Skills que se miden aparte: no suman horas ni ICP ni aprobación de TCF10")
df = ui.datos()
corte = ui.fecha_corte()
ids = tuple(int(i) for i in pd.to_numeric(df.get("id_sis"), errors="coerce").dropna() if i > 0)
t, rep, aviso = data.certificacion(corte, ids)
if aviso:
    st.info(aviso, icon=":material/database:")
    st.stop()
if t.empty:
    st.info("Todavía nadie tiene cursos de Certificación Industria en el SIS.", icon=":material/info:")
    st.stop()
completa = data.modo_demo() or data.certificacion_completa()
if not completa:
    st.warning("Faltan los IDs `TCF10_CI_*` en los Secrets: el entregable se toma de la plataforma (no del intento de "
               "carga), no hay notas de simulación y el Pago 3 no se alimenta desde aquí.", icon=":material/key:")

base = df[["id_sis"] + [c for c in ("huella", "cohorte", "grupo", "culmino") if c in df]].copy()
base["id_sis"] = pd.to_numeric(base["id_sis"], errors="coerce")
t["id_sis"] = pd.to_numeric(t["id_sis"], errors="coerce")
t = t.merge(base.drop_duplicates("id_sis"), on="id_sis", how="left")
t["cohorte"] = t.get("cohorte", pd.Series(index=t.index, dtype=object)).map(
    lambda c: f"Cohorte {int(c)}" if pd.notna(c) and str(c).replace(".0", "").isdigit()
    else (c if pd.notna(c) else "Fuera de la base"))
t["grupo"] = t.get("grupo", pd.Series(index=t.index, dtype=object)).fillna("Sin grupo").astype(str)
t["aprobado_tcf10"] = t.get("culmino", pd.Series(False, index=t.index)).fillna(False).astype(bool)
t["segmento"] = t["aprobado_tcf10"].map({True: "Aprobados TCF10", False: "Aún no aprueban TCF10"})

with st.expander("Qué se mide y cómo", icon=":material/help:"):
    st.markdown(
        "- **Certificado de industria (100 %)**: completó la lección «Certificación oficial (cierre de lección 4)» "
        "**y** cargó el entregable. Es lo que cuenta para el **Pago 3** (culminados certificados ÷ culminados, "
        f"meta {ui.pct(META)}).\n"
        "- **Simulación 1 / 2 completada**: el recurso «Simulación N» quedó completo; la nota sale del SIS.\n"
        "- **Falta adjuntar entregable**: completó la Simulación 2 y todavía no carga el entregable.\n"
        "- **Avance del 0 %**: no ha completado ninguna actividad del curso. El Sheet manual contaba aquí filas de "
        "«Simulación 2» sin completar (hay dos por persona), por eso daba más que los inscritos.\n"
        "- **Entregable**: «Entregado» si hay intento de carga en el SIS; «Pendiente» si no.\n"
        "- Las cifras son personas únicas y respetan la fecha de corte de la banda.")

f = ui.barra_filtros(t, PAG, columnas=("curso_corto", "cohorte", "grupo_curso", "segmento"), documento=False)
f = ui.aplicar_clic(f, PAG)
ui.chips_clic(PAG)
if f.empty:
    st.info("Nadie cumple esos filtros.", icon=":material/filter_alt_off:")
    st.stop()


def _franja(d: pd.DataFrame, titulo: str) -> None:
    r = CI.resumen(d)
    ins = r["inscritos"] or 1
    st.markdown(f"<div style='display:inline-block;background:{ui.NOCHE};color:#fff;border-radius:14px;"
                f"padding:.35rem 1.2rem;font-weight:700;margin:.4rem 0 .6rem'>{html.escape(titulo)} · "
                f"{ui.num(r['inscritos'])} inscritos</div>", unsafe_allow_html=True)
    c = st.columns(5)
    with c[0]:
        ui.tarjeta("Certificado de industria (100 %)", ui.num(r["certificados"]),
                   f"{ui.pct(r['certificados'] / ins)} de los inscritos", ui.NARANJA)
    with c[1]:
        ui.tarjeta("Simulación 1 completada", ui.num(r["simulacion_1"]), f"{ui.pct(r['simulacion_1'] / ins)}",
                   ui.AZUL)
    with c[2]:
        ui.tarjeta("Simulación 2 completada", ui.num(r["simulacion_2"]), f"{ui.pct(r['simulacion_2'] / ins)}",
                   ui.AZUL_PROFUNDO)
    with c[3]:
        ui.tarjeta("Falta adjuntar entregable", ui.num(r["falta_entregable"]), "con Simulación 2 completa",
                   ui.AMARILLO)
    with c[4]:
        ui.tarjeta("Avance del 0 %", ui.num(r["avance_cero"]), "sin ninguna actividad completa", ui.GRIS)


st.markdown(f"**Fecha de corte: {corte:%d/%m/%Y}**")
for niv in sorted(f["nivel_ci"].dropna().unique(), key=CI.orden_nivel):
    n = CI.orden_nivel(niv)[0]
    _franja(f[f["nivel_ci"].eq(niv)], f"{str(n) + '. ' if n < 9 else ''}{niv[0].upper()}{niv[1:]}")

culminados = int(df["culmino"].sum()) if "culmino" in df else 0
cert_aprob = int(t.loc[t["certificado"] & t["aprobado_tcf10"], "id_sis"].nunique())
st.markdown(
    f"**Índice de éxito (Pago 3) a la fecha:** {ui.num(cert_aprob)} culminados certificados ÷ {ui.num(culminados)} "
    f"culminados = **{ui.pct(cert_aprob / culminados if culminados else None, 1)}** (meta {ui.pct(META)}). Se "
    "calcula sobre toda la base, sin los filtros de esta página.")

filas = []
for nombre, d in (("Todos los inscritos", f), ("Aprobados TCF10", f[f["aprobado_tcf10"]]),
                  ("Aún no aprueban TCF10", f[~f["aprobado_tcf10"]])):
    r = CI.resumen(d)
    filas.append({"Grupo": nombre, "Inscritos": r["inscritos"], "Con actividad": r["con_actividad"],
                  "Simulación 1": r["simulacion_1"], "Simulación 2": r["simulacion_2"],
                  "Entregaron": r["entregaron"], "Certificados": r["certificados"],
                  "% certificados": r["certificados"] / r["inscritos"] if r["inscritos"] else 0.0})
st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch",
             column_config={"% certificados": st.column_config.NumberColumn(format="percent")})

tab_av, tab_sim, tab_act, tab_det = ui.pestanas(["Embudo y avance", "Simulaciones", "Actividades y recursos",
                                                 "Detalle por participante"], "ci")


def _apiladas(d: pd.DataFrame, col: str, titulo: str, clave: str, colores: dict, valor: str) -> None:
    g = d.groupby([col, valor])["id_sis"].nunique().unstack(fill_value=0)
    fig = go.Figure()
    for e in [x for x in colores if x in g]:
        fig.add_bar(x=g.index.astype(str), y=g[e], name=e, marker_color=colores[e])
    fig.update_layout(barmode="stack", yaxis_title="Personas")
    st.markdown(f"**{titulo}**")
    ui.grafica(fig, PAG, clave, {"x": col, "trace": valor}, height=360)


with tab_av:
    r = CI.resumen(f)
    pasos = [("Inscritos", r["inscritos"]), ("Con actividad", r["con_actividad"]),
             ("Simulación 1", r["simulacion_1"]), ("Simulación 2", r["simulacion_2"]),
             ("Entregable cargado", r["entregaron"]), ("Certificados", r["certificados"])]
    fig = go.Figure(go.Funnel(y=[p[0] for p in pasos], x=[p[1] for p in pasos], textinfo="value+percent initial",
                              marker={"color": [ui.AZUL_PROFUNDO, ui.AZUL, ui.CELESTE, ui.NARANJA_CLARO, ui.NARANJA,
                                                ui.VERDE]}))
    st.markdown("**Embudo de la certificación**")
    ui.mostrar(fig, 340, False)
    c1, c2 = st.columns(2)
    with c1:
        _apiladas(f, "curso_corto", "Etapa por curso", "etapa_curso", COLOR_ETAPA, "etapa")
    with c2:
        _apiladas(f, "cohorte", "Etapa por cohorte de TCF10", "etapa_cohorte", COLOR_ETAPA, "etapa")
    _apiladas(f, "grupo_curso", "Etapa por grupo del curso", "etapa_grupo", COLOR_ETAPA, "etapa")
    _apiladas(f, "curso_corto", "Entregable por curso", "entregable_curso", COLOR_ENTREGABLE, "entregable")

with tab_sim:
    if f[["nota_simulacion_1", "nota_simulacion_2"]].notna().sum().sum() == 0:
        st.info("No hay notas de simulación (requieren los IDs `TCF10_CI_*` y acceso a DSTD_SIS).",
                icon=":material/info:")
    else:
        c = st.columns(4)
        for i, (n, col) in enumerate((("Simulación 1", "nota_simulacion_1"), ("Simulación 2", "nota_simulacion_2"))):
            with c[2 * i]:
                ui.tarjeta(f"Nota promedio {n}", ui.num(f[col].mean(), 1), f"{ui.num(f[col].notna().sum())} con nota",
                           ui.AZUL if i == 0 else ui.AZUL_PROFUNDO)
            with c[2 * i + 1]:
                ui.tarjeta(f"{n}: nota 100", ui.num(int((f[col] >= 100).sum())),
                           f"{ui.pct((f[col] >= 100).mean() if f[col].notna().any() else None)} de los inscritos",
                           ui.VERDE)
        notas = pd.concat([f[["nota_simulacion_1"]].rename(columns={"nota_simulacion_1": "nota"}).assign(sim="Simulación 1"),
                           f[["nota_simulacion_2"]].rename(columns={"nota_simulacion_2": "nota"}).assign(sim="Simulación 2")])
        notas = notas.dropna()
        notas["rango"] = notas["nota"].map(lambda x: f"{x:g}")
        g = notas.groupby(["rango", "sim"]).size().unstack(fill_value=0)
        g = g.loc[sorted(g.index, key=float)]
        fig = go.Figure()
        for s, colr in (("Simulación 1", ui.AZUL), ("Simulación 2", ui.NARANJA)):
            if s in g:
                fig.add_bar(x=g.index, y=g[s], name=s, marker_color=colr)
        fig.update_layout(barmode="group", xaxis_title="Nota", yaxis_title="Personas", xaxis_type="category")
        st.markdown("**Distribución de notas**")
        ui.mostrar(fig, 340)
        pg = f.groupby("grupo_curso").agg(personas=("id_sis", "nunique"), s1=("nota_simulacion_1", "mean"),
                                          s2=("nota_simulacion_2", "mean")).reset_index()
        fig = go.Figure()
        fig.add_bar(x=pg["grupo_curso"], y=pg["s1"], name="Simulación 1", marker_color=ui.AZUL)
        fig.add_bar(x=pg["grupo_curso"], y=pg["s2"], name="Simulación 2", marker_color=ui.NARANJA)
        fig.update_layout(barmode="group", yaxis_title="Nota (0–100)")
        st.markdown("**Nota promedio por grupo del curso**")
        ui.grafica(fig, PAG, "notas_grupo", {"x": "grupo_curso"}, height=360)

with tab_act:
    a = CI.actividades(rep, set(f["id_sis"].dropna().astype(int)), corte)
    if a.empty:
        st.info("Sin actividades para este filtro.", icon=":material/info:")
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            ui.tarjeta("Recursos completados", ui.num(int(f["recursos_completados"].sum())), "en total", ui.AZUL)
        with c2:
            ui.tarjeta("Prom. de recursos consumidos", ui.pct(f["pct_recursos"].mean()),
                       "por persona, del total del curso", ui.CELESTE)
        with c3:
            ui.tarjeta("Avance promedio", ui.pct(f["avance"].mean()), "actividades completas ÷ actividades",
                       ui.NARANJA)
        for curso, d in a.groupby("curso"):
            d = d.reset_index(drop=True)
            marca = d["tipo_fila"].map({"Lección": "▸ ", "Entregable": "★ "}).fillna("    ")
            etiqueta = marca + d["actividad"].fillna("").str.slice(0, 60) + d.index.map(lambda i: "\u200b" * i)
            fig = go.Figure()
            for e in [x for x in COLOR_ESTADO if x in d]:
                fig.add_bar(y=etiqueta, x=d[e], name=e, orientation="h", marker_color=COLOR_ESTADO[e])
            fig.update_layout(barmode="stack", xaxis_title="Personas", yaxis={"autorange": "reversed"})
            st.markdown(f"**{curso}: estado de cada actividad** (▸ lección · ★ entregable)")
            alto = max(400, 26 * len(d) + 170)
            fig = ui.estilo(fig, alto)
            fig.update_layout(legend={"yanchor": "top", "y": -70 / (alto - 110), "traceorder": "normal"},
                              margin={"t": 10, "b": 100})
            st.plotly_chart(fig, width="stretch", config=ui.CONFIG_GRAFICA, theme=None)
        estados = [e for e in COLOR_ESTADO if e in a]
        ver = a[["curso", "capitulo", "leccion", "tipo_fila", "actividad", "tipo_recurso", "personas"] + estados
                + ["pct_completo", "horas", "nota_promedio"]]
        st.dataframe(ver.rename(columns={"curso": "Curso", "capitulo": "Capítulo", "leccion": "Lección",
                                         "tipo_fila": "Tipo", "actividad": "Actividad", "tipo_recurso": "Recurso",
                                         "personas": "Personas", "pct_completo": "% completo", "horas": "Horas",
                                         "nota_promedio": "Nota promedio"}),
                     hide_index=True, width="stretch", column_config={
                         "% completo": st.column_config.NumberColumn(format="percent"),
                         "Nota promedio": st.column_config.NumberColumn(format="%.1f")})

COLS = {"id_sis": "ID SIS", "nombre_completo": "Nombre", "documento": "Documento", "cohorte": "Cohorte TCF10",
        "grupo": "Grupo TCF10", "aprobado_tcf10": "Aprobó TCF10", "curso_corto": "Curso", "seccion": "Sección",
        "grupo_curso": "Grupo del curso", "avance": "Avance", "simulacion_1": "Simulación 1",
        "nota_simulacion_1": "Nota Sim. 1", "simulacion_2": "Simulación 2", "nota_simulacion_2": "Nota Sim. 2",
        "leccion_certificacion": "Certificación oficial", "entregable": "Entregable",
        "fecha_entregable": "Fecha del entregable", "certificado": "Certificado (100 %)",
        "fecha_certificado": "Fecha del certificado", "etapa": "Etapa", "recursos_completados": "Recursos completados",
        "recursos_curso": "Recursos del curso", "horas": "Horas en recursos", "ultima_actividad": "Última actividad"}
COLS_REPORTE = {"id_sis": "id_estudiante", "nombre_completo": "estudiante", "documento": "documento",
                "programa": "programa", "seccion": "seccion", "grupo_curso": "grupo", "capitulo": "capitulo",
                "leccion": "leccion", "tipo_fila": "tipo_fila", "actividad": "actividad",
                "tipo_recurso": "tipo_recurso", "estado": "estado", "avance_registrado": "avance_registrado",
                "nota_simulacion": "nota_simulacion", "fecha_completado": "fecha_completado_bogota",
                "id_intento_entregable": "id_intento_entregable_referencia",
                "fecha_intento_entregable": "fecha_intento_entregable_bogota",
                "estado_intento_entregable": "estado_intento_entregable",
                "estado_calificacion_entregable": "estado_calificacion_entregable", "fuente_padron": "fuente_padron"}


def _excel(d: pd.DataFrame, hoja: str) -> bytes:
    buf = io.BytesIO()
    d.to_excel(buf, index=False, sheet_name=hoja[:31])
    return buf.getvalue()


with tab_det:
    d = comun.con_identidad(f.reset_index(drop=True))
    d = d[[c for c in COLS if c in d]].rename(columns=COLS).sort_values(["Curso", "Etapa", "ID SIS"])
    st.dataframe(d, hide_index=True, width="stretch", height=520, column_config={
        "ID SIS": st.column_config.NumberColumn(format="%d"),
        "Avance": st.column_config.NumberColumn(format="percent"),
        "Nota Sim. 1": st.column_config.NumberColumn(format="%.1f"),
        "Nota Sim. 2": st.column_config.NumberColumn(format="%.1f"),
        "Horas en recursos": st.column_config.NumberColumn(format="%.2f"),
        "Fecha del entregable": st.column_config.DatetimeColumn(format="DD/MM/YYYY"),
        "Fecha del certificado": st.column_config.DatetimeColumn(format="DD/MM/YYYY"),
        "Última actividad": st.column_config.DatetimeColumn(format="DD/MM/YYYY")})
    c1, c2 = st.columns(2)
    with c1:
        st.download_button("Por participante (Excel)", _excel(d, "Por participante"),
                           f"certificacion_industria_participantes_{corte:%Y%m%d}.xlsx", icon=":material/download:")
    with c2:
        if st.button("Preparar reporte por actividad (como el Sheet)", icon=":material/table_view:", key="ci_rep"):
            r = CI.preparar(rep, corte)
            r = r[r["id_sis"].isin(set(f["id_sis"].dropna().astype(int)))].copy()
            r["id_sis"] = r["id_sis"].astype(float)
            if "huella" in t:
                r["huella"] = r["id_sis"].map(t.drop_duplicates("id_sis").set_index("id_sis")["huella"])
            r = comun.con_identidad(r.reset_index(drop=True))
            r = r[[c for c in COLS_REPORTE if c in r]].rename(columns=COLS_REPORTE)
            st.session_state["ci_rep_xlsx"] = _excel(r, "Reporte_TCF10")
        if st.session_state.get("ci_rep_xlsx"):
            st.download_button("Descargar reporte por actividad (Excel)", st.session_state["ci_rep_xlsx"],
                               f"TCF10_Certificacion_Industria_reporte_{corte:%Y%m%d}.xlsx",
                               icon=":material/download:", key="ci_rep_dl")
