from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tcf10 import config as C
from tcf10 import incentivos as I
from tcf10 import ui

COLOR_NIVEL = {C.NIVEL_ALTO: ui.ROJO, C.NIVEL_MEDIO: ui.NARANJA_CLARO, C.NIVEL_BAJO: ui.AZUL}
CONDICIONES = {
    "Días sin conexión o consumo": "días sin",
    "Sesiones sin asistencia": "sin asistencia",
    "Avance que no permite el 70 %": "70 %",
    "Manifestó retiro": "manifestó retiro",
}
MINIMO_PUBLICABLE = C.MINIMO_CONTEO_SENSIBLE


def con_incentivos(df: pd.DataFrame) -> tuple[pd.DataFrame, str, bool]:
    from tcf10 import data
    inc, aviso = data.incentivos()
    return I.unir(df, inc), aviso, bool(len(inc))


def en_estrategia(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["nivel_estrategia"].notna()] if "nivel_estrategia" in df else df.iloc[0:0]


def conteo_seguro(n: int) -> str:
    return f"< {MINIMO_PUBLICABLE}" if 0 < n < MINIMO_PUBLICABLE else ui.num(n)


def fuera(df: pd.DataFrame) -> str:
    if "situacion_estrategia" not in df:
        return ""
    s = df.loc[df["nivel_estrategia"].isna(), "situacion_estrategia"].value_counts()
    return " · ".join(f"**{k}:** {ui.num(int(s[k]))}" for k in C.FUERA_ESTRATEGIA if s.get(k, 0))


def discapacidad(df: pd.DataFrame) -> str:
    if "discapacidad" not in df:
        return ""
    sub = en_estrategia(df)
    n = int(sub["discapacidad"].astype(str).eq("Sí").sum())
    return (f"**Personas con discapacidad en formación:** {conteo_seguro(n)} · tienen seguimiento personalizado sin "
            "importar su nivel (numeral 7.14).") if n else ""


def grafica_grupos(df: pd.DataFrame, pagina: str | None = None) -> None:
    sub = en_estrategia(df)
    if sub.empty:
        st.info("No hay estudiantes en formación con el grupo en curso para este filtro.", icon=":material/info:")
        return
    g = (sub.groupby(["grupo", "nivel_estrategia"]).size().unstack(fill_value=0)
         .reindex(columns=C.NIVELES_ESTRATEGIA, fill_value=0))
    g = g.assign(_o=g[C.NIVEL_ALTO] * 1000 + g[C.NIVEL_MEDIO]).sort_values("_o", ascending=False).drop(columns="_o")
    orden = g.iloc[::-1]
    fig = go.Figure()
    for nivel in reversed(C.NIVELES_ESTRATEGIA):
        fig.add_bar(y=orden.index, x=orden[nivel], name=nivel, orientation="h", marker_color=COLOR_NIVEL[nivel],
                    hovertemplate=f"%{{y}} · nivel {nivel.lower()}: %{{x}}<extra></extra>")
    fig.update_layout(barmode="stack", yaxis=dict(title=None, range=ui.rango_categorias(orden.index)),
                      xaxis_title="Estudiantes", separators=",.", legend_traceorder="reversed")
    alto = ui.alto_barras(len(orden))
    if pagina:
        ui.grafica(fig, pagina, "estr_grupos", {"y": "grupo"}, alto, alto_max=460)
    else:
        ui.grafica_atenea(fig, alto, "Estudiantes por nivel de riesgo y grupo", alto_max=460)


def grafica_condiciones(df: pd.DataFrame, atenea: bool = False) -> None:
    sub = en_estrategia(df)
    if sub.empty:
        return
    crit = sub["criterio_estrategia"].fillna("")
    filas = [(k, int(crit.str.contains(v, regex=False).sum())) for k, v in CONDICIONES.items()]
    t = pd.DataFrame(filas, columns=["condicion", "personas"]).iloc[::-1]
    fig = go.Figure(go.Bar(y=t["condicion"], x=t["personas"], orientation="h", marker_color=ui.AZUL_PROFUNDO,
                           text=t["personas"], textposition="outside",
                           hovertemplate="%{y}: %{x} estudiantes<extra></extra>"))
    fig.update_layout(xaxis_title="Estudiantes", yaxis_title=None, separators=",.", showlegend=False)
    if atenea:
        ui.grafica_atenea(fig, 260, "Condiciones que activan el nivel medio o alto")
    else:
        ui.mostrar(fig, 260)


def filtrar_lista(df: pd.DataFrame, clave: str, hay_incentivos: bool) -> pd.DataFrame:
    a, b, c = st.columns([1.2, 1.6, 1])
    niveles = a.pills("Nivel de riesgo", C.NIVELES_ESTRATEGIA, selection_mode="multi", key=f"{clave}_niv",
                      default=[C.NIVEL_ALTO, C.NIVEL_MEDIO])
    cond = b.multiselect("Condición", list(CONDICIONES), key=f"{clave}_cond", placeholder="Todas")
    solo_inc = c.toggle("Solo elegibles a incentivo", key=f"{clave}_inc", disabled=not hay_incentivos,
                        help=None if hay_incentivos else "La pestaña INCENTIVOS aún no tiene datos.")
    lista = en_estrategia(df)
    lista = lista[lista["nivel_estrategia"].isin(niveles or C.NIVELES_ESTRATEGIA)]
    for k in cond:
        lista = lista[lista["criterio_estrategia"].fillna("").str.contains(CONDICIONES[k], regex=False)]
    if solo_inc:
        lista = lista[lista["incentivo_elegible"]]
    orden = {n: i for i, n in enumerate(C.NIVELES_ESTRATEGIA)}
    return lista.assign(_o=lista["nivel_estrategia"].map(orden), icp_pct=lista["pct_esperado"] * 100,
                        dias_max=lista[["dias_sin_conexion", "dias_sin_consumo"]].max(axis=1)) \
        .sort_values(["_o", "dias_max", "icp_pct"], ascending=[True, False, True]).drop(columns="_o")


COLUMNAS_TABLA = {
    "nivel_estrategia": st.column_config.TextColumn("Nivel", pinned=True),
    "criterio_estrategia": st.column_config.TextColumn("Por qué", width="medium"),
    "riesgo": "Estado de formación",
    "icp_pct": st.column_config.NumberColumn("ICP", format="%.0f %%",
                                             help="Índice de Cumplimiento del Plan: avance ÷ línea base a la fecha"),
    "horas_sinc_val": st.column_config.NumberColumn("Horas sincrónicas", format="%.1f"),
    "horas_asinc_val": st.column_config.NumberColumn("Horas asincrónicas", format="%.1f"),
    "horas_validas": st.column_config.NumberColumn("Horas completadas", format="%.1f"),
    "dias_sin_conexion": st.column_config.NumberColumn("Días sin conexión", format="%d"),
    "dias_sin_consumo": st.column_config.NumberColumn("Días sin consumo", format="%d"),
    "sesiones_sin_asistencia": st.column_config.NumberColumn("Sesiones sin asistencia", format="%d"),
    "accion_estrategia": st.column_config.TextColumn("Acción del protocolo", width="medium"),
    "incentivos": "Incentivos", "cohorte": "Cohorte", "grupo": "Grupo", "franja": "Franja", "perfil": "Programa",
    "nivel": "Nivel del curso", "gestor": "Gestor", "docente": "Docente", "id_sis": st.column_config.NumberColumn(
        "ID SIS", format="%d"), "persona": "Estudiante", "nombre_completo": "Nombre", "documento": "Documento",
    "tipo_documento": "Tipo doc.", "seg_estado": "Estado (seguimiento)", "seg_motivo": "Motivo (seguimiento)",
    "incentivo_evidencia": "Evidencia incentivo",
}


def etiquetas(cols) -> dict[str, str]:
    out = {}
    for c in cols:
        v = COLUMNAS_TABLA.get(c, c)
        out[c] = v if isinstance(v, str) else (v.get("label") if isinstance(v, dict) else c) or c
    return out
