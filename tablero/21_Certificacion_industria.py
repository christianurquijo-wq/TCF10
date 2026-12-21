import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tcf10 import config as C
from tcf10 import data, ui
from vista_atenea import comun

PAG = "ci"
ETAPAS = ["Sin actividad", "Con actividad", "En la certificación", "Certificado"]
COLOR_ETAPA = {"Sin actividad": ui.GRIS, "Con actividad": ui.CELESTE, "En la certificación": ui.NARANJA_CLARO,
               "Certificado": ui.VERDE}
COLOR_ENTREGABLE = {"Entregado": ui.VERDE, "Pendiente": ui.NARANJA, "No aplica": ui.GRIS}
META = C.PAGOS["exito"]["indice_ofertado"]

ui.inicio("Certificación industria",
          "Cursos de Google Skills que se miden aparte: no suman horas ni ICP ni aprobación de TCF10")
df = ui.datos()
corte = ui.fecha_corte()
ids = tuple(int(i) for i in pd.to_numeric(df.get("id_sis"), errors="coerce").dropna() if i > 0)
t, det, aviso = data.certificacion(corte, ids)
if aviso:
    st.info(aviso, icon=":material/database:")
    st.stop()
if t.empty:
    st.info("Todavía nadie tiene cursos de Certificación Industria en el SIS.", icon=":material/info:")
    st.stop()

base = df[["id_sis"] + [c for c in ("cohorte", "grupo", "perfil", "culmino") if c in df]].copy()
base["id_sis"] = pd.to_numeric(base["id_sis"], errors="coerce")
t = t.merge(base.drop_duplicates("id_sis"), on="id_sis", how="left")
t["en_base"] = t["cohorte"].notna() if "cohorte" in t else False
t["cohorte"] = t.get("cohorte", pd.Series(index=t.index, dtype=object)).map(
    lambda c: f"Cohorte {int(c)}" if pd.notna(c) and str(c).replace(".0", "").isdigit() else (c if pd.notna(c) else "Fuera de la base"))
t["grupo"] = t.get("grupo", pd.Series(index=t.index, dtype=object)).fillna("Sin grupo").astype(str)
t["aprobado_tcf10"] = t.get("culmino", pd.Series(False, index=t.index)).fillna(False).astype(bool)
t["segmento"] = t["aprobado_tcf10"].map({True: "Aprobados TCF10", False: "Aún no aprueban TCF10"})

st.markdown(
    "**Qué se mide.** *Inscrito*: tiene el curso en el SIS. *Con actividad*: completó al menos un recurso. "
    "*En la certificación*: abrió la lección «Certificación oficial (cierre de lección 4)». *Certificado*: la "
    "completó (acceso al examen de Google Skills); es lo que cuenta para el **Pago 3** (certificados ÷ culminados, "
    f"meta {ui.pct(META)}). *Entregable*: solo los cursos que tienen una lección «Entregable…»; en los demás, "
    "«No aplica».")

f = ui.barra_filtros(t, PAG, columnas=("curso_corto", "cohorte", "grupo", "segmento"), documento=False)
f = ui.aplicar_clic(f, PAG)
ui.chips_clic(PAG)
if f.empty:
    st.info("Nadie cumple esos filtros.", icon=":material/filter_alt_off:")
    st.stop()


def _personas(d: pd.DataFrame, cond=None) -> int:
    d = d if cond is None else d[cond]
    return int(d["id_sis"].nunique())


culminados = int(df["culmino"].sum()) if "culmino" in df else 0
cert_aprob = _personas(t, t["certificado"] & t["aprobado_tcf10"])
for titulo, d in (("Todos los inscritos", f), ("Solo quienes ya aprobaron TCF10", f[f["aprobado_tcf10"]])):
    st.markdown(f"##### {titulo}")
    ins = _personas(d)
    act = _personas(d, d["con_actividad"])
    aplica = d[d["entregable"].ne("No aplica")]
    ent = _personas(aplica, aplica["entregable"].eq("Entregado"))
    cert = _personas(d, d["certificado"])
    c = st.columns(5)
    with c[0]:
        ui.tarjeta("Inscritos", ui.num(ins), f"{ui.num(len(d))} inscripciones a cursos", ui.AZUL)
    with c[1]:
        ui.tarjeta("Con actividad", ui.num(act), f"{ui.pct(act / ins if ins else None)} de los inscritos", ui.CELESTE)
    with c[2]:
        ui.tarjeta("Prom. de avance", ui.pct(d["progreso"].mean()), "% del curso según el SIS", ui.AZUL_PROFUNDO)
    with c[3]:
        ui.tarjeta("Entregable", f"{ui.num(ent)} / {ui.num(_personas(aplica))}",
                   "entregaron / les aplica" if len(aplica) else "ningún curso filtrado lo pide", ui.NARANJA)
    with c[4]:
        ui.tarjeta("Certificados", ui.num(cert), f"{ui.pct(cert / ins if ins else None)} de los inscritos", ui.VERDE)

exito = cert_aprob / culminados if culminados else None
st.markdown(
    f"**Índice de éxito (Pago 3) a la fecha:** {ui.num(cert_aprob)} culminados certificados ÷ "
    f"{ui.num(culminados)} culminados = **{ui.pct(exito, 1)}** (meta {ui.pct(META)}). "
    "Se calcula sobre toda la base, sin los filtros de esta página.")

tab_av, tab_rec, tab_det = ui.pestanas(["Embudo y avance", "Recursos consumidos", "Detalle por participante"], "ci")

with tab_av:
    pasos = [("Inscritos", _personas(f)), ("Con actividad", _personas(f, f["con_actividad"])),
             ("Llegaron a la certificación", _personas(f, f["llego_certificacion"] | f["certificado"])),
             ("Certificados", _personas(f, f["certificado"]))]
    fig = go.Figure(go.Funnel(y=[p[0] for p in pasos], x=[p[1] for p in pasos], textinfo="value+percent initial",
                              marker={"color": [ui.AZUL, ui.CELESTE, ui.NARANJA_CLARO, ui.VERDE]}))
    st.plotly_chart(ui.estilo(fig, 300, False), width="stretch", config=ui.CONFIG_GRAFICA, theme=None)

    def _apiladas(col: str, titulo: str, clave: str, colores: dict, valor: str) -> None:
        g = f.groupby([col, valor])["id_sis"].nunique().unstack(fill_value=0)
        fig = go.Figure()
        for e in [x for x in colores if x in g]:
            fig.add_bar(x=g.index.astype(str), y=g[e], name=e, marker_color=colores[e])
        fig.update_layout(barmode="stack", title=titulo, yaxis_title="Personas")
        ui.grafica(fig, PAG, clave, {"x": col, "trace": valor}, height=360)

    c1, c2 = st.columns(2)
    with c1:
        _apiladas("curso_corto", "Etapa por curso", "etapa_curso", COLOR_ETAPA, "etapa")
    with c2:
        _apiladas("cohorte", "Etapa por cohorte de TCF10", "etapa_cohorte", COLOR_ETAPA, "etapa")
    c1, c2 = st.columns(2)
    with c1:
        _apiladas("grupo", "Etapa por grupo de TCF10", "etapa_grupo", COLOR_ETAPA, "etapa")
    with c2:
        _apiladas("curso_corto", "Entregable por curso", "entregable_curso", COLOR_ENTREGABLE, "entregable")
    if f["grupo_curso"].notna().any():
        g = f.groupby("grupo_curso").agg(personas=("id_sis", "nunique"), avance=("progreso", "mean"),
                                         certificados=("certificado", "sum")).reset_index()
        st.caption("Grupos del curso en el SIS")
        st.dataframe(g.rename(columns={"grupo_curso": "Grupo del curso", "personas": "Personas",
                                       "avance": "Avance promedio", "certificados": "Certificados"}),
                     hide_index=True, width="stretch",
                     column_config={"Avance promedio": st.column_config.NumberColumn(format="percent")})

with tab_rec:
    from tcf10 import certificacion as CI
    r = CI.recursos(det, set(f["id_sis"]))
    if r.empty:
        st.info("Nadie de este filtro ha abierto recursos todavía.", icon=":material/info:")
    else:
        r["pct_completaron"] = r["completaron"] / max(_personas(f), 1)
        c1, c2, c3 = st.columns(3)
        with c1:
            ui.tarjeta("Recursos completados", ui.num(int(f["recursos_completados"].sum())), "en total", ui.AZUL)
        with c2:
            ui.tarjeta("Prom. de recursos consumidos", ui.pct(f["pct_recursos"].mean()),
                       "por persona, del total del curso", ui.CELESTE)
        with c3:
            ui.tarjeta("Horas en recursos", ui.num(f["horas"].sum(), 1), "no suman a las 90 h de TCF10",
                       ui.NARANJA)
        top = r.sort_values("completaron").tail(25)
        fig = go.Figure(go.Bar(y=top["curso"] + " · " + top["recurso"], x=top["completaron"], orientation="h",
                               marker_color=ui.AZUL, name="Completaron"))
        fig.add_bar(y=top["curso"] + " · " + top["recurso"], x=top["abrieron"] - top["completaron"], orientation="h",
                    marker_color=ui.CELESTE, name="Abrieron sin completar")
        fig.update_layout(barmode="stack", title="Personas por recurso (los 25 más usados)", xaxis_title="Personas")
        st.plotly_chart(ui.estilo(fig, max(360, 22 * len(top) + 120)), width="stretch", config=ui.CONFIG_GRAFICA,
                        theme=None)
        st.dataframe(r.rename(columns={"curso": "Curso", "leccion": "Lección", "recurso": "Recurso",
                                       "abrieron": "Abrieron", "completaron": "Completaron", "horas": "Horas",
                                       "pct_completaron": "% de los inscritos"}),
                     hide_index=True, width="stretch",
                     column_config={"% de los inscritos": st.column_config.NumberColumn(format="percent")})

COLS = {"id_sis": "ID SIS", "nombre_completo": "Nombre", "documento": "Documento", "cohorte": "Cohorte TCF10",
        "grupo": "Grupo TCF10", "aprobado_tcf10": "Aprobó TCF10", "curso_corto": "Curso", "grupo_curso":
        "Grupo del curso", "progreso": "Avance del curso", "recursos_completados": "Recursos completados",
        "recursos_curso": "Recursos del curso", "pct_recursos": "% recursos", "horas": "Horas en recursos",
        "entregable": "Entregable", "certificado": "Certificado", "fecha_certificado": "Fecha del certificado",
        "etapa": "Etapa", "ultima_actividad": "Última actividad"}

with tab_det:
    d = comun.con_identidad(f.reset_index(drop=True))
    d = d[[c for c in COLS if c in d]].rename(columns=COLS).sort_values(["Curso", "Etapa", "ID SIS"])
    st.dataframe(d, hide_index=True, width="stretch", height=520, column_config={
        "ID SIS": st.column_config.NumberColumn(format="%d"),
        "Avance del curso": st.column_config.NumberColumn(format="percent"),
        "% recursos": st.column_config.NumberColumn(format="percent"),
        "Horas en recursos": st.column_config.NumberColumn(format="%.2f"),
        "Fecha del certificado": st.column_config.DatetimeColumn(format="DD/MM/YYYY"),
        "Última actividad": st.column_config.DatetimeColumn(format="DD/MM/YYYY")})
    buf = io.BytesIO()
    d.to_excel(buf, index=False, sheet_name="Certificacion industria")
    st.download_button("Descargar detalle (Excel)", buf.getvalue(), f"certificacion_industria_{corte:%Y%m%d}.xlsx",
                       icon=":material/download:")
