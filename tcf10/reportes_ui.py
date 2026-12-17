from __future__ import annotations

import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tcf10 import analisis as A
from tcf10 import config as C
from tcf10 import data, metrics, ui
from tcf10 import reportes as R

COLOR_NIVEL = {C.NIVEL_ALTO: ui.ROJO, C.NIVEL_MEDIO: ui.NARANJA_CLARO, C.NIVEL_BAJO: ui.AZUL}
FILTROS_INTERNOS = ("cohorte", "perfil", "nivel", "grupo", "franja", "gestor", "docente")
SIN_FUENTE = ("Sin fuente todavía: se completa cuando exista la base de contactos, tickets y tutorías "
              "(ver matriz de cumplimiento).")


def contexto(atenea: bool, clave: str) -> tuple[pd.DataFrame, pd.Timestamp]:
    if atenea:
        from vista_atenea import comun
        return comun.filtrado(comun.todos()), comun.hoy()
    df = ui.datos()
    return ui.barra_filtros(df, clave, FILTROS_INTERNOS), ui.fecha_corte()


def abandonos() -> pd.DataFrame:
    seg, _ = data.seguimiento_actual()
    return R.abandonos_seguimiento(seg)


def _clave(df: pd.DataFrame) -> str:
    return "huella" if "huella" in df and df["huella"].notna().any() else "id_sis"


def base(fecha, poblacion: pd.DataFrame | None = None) -> pd.DataFrame:
    f = pd.Timestamp(fecha).normalize()
    hoy = ui.hoy_real()
    df, _ = ui._preparado(min(f, hoy), getattr(metrics, "VERSION", ""), f < hoy)
    if poblacion is not None and len(poblacion):
        k = _clave(df)
        df = df[df[k].isin(set(poblacion[k].dropna()))]
    return R.marcar(df, abandonos(), f, es_hoy=f >= hoy)


def domingos(df: pd.DataFrame, hoy) -> list[pd.Timestamp]:
    ini = R.inicio_cohortes(df)
    if not ini:
        return []
    primero = R.domingo_semana(min(ini.values()), 1)
    ultimo = pd.Timestamp(hoy).normalize() - pd.Timedelta(days=(pd.Timestamp(hoy).weekday() + 1) % 7)
    return list(pd.date_range(primero, ultimo, freq="7D")) if ultimo >= primero else []


def kpi(col, titulo: str, valor: str, nota: str = "", atenea: bool = False, tono: str = "noche",
        color: str = ui.AZUL) -> None:
    with col:
        if atenea:
            from vista_atenea import estilo
            estilo.kpi(titulo, valor, nota, tono)
        else:
            ui.tarjeta(titulo, valor, nota, color)


def seccion(titulo: str, atenea: bool) -> None:
    if atenea:
        from vista_atenea import estilo
        estilo.seccion(titulo)
    else:
        st.subheader(titulo)


def grafica(fig, atenea: bool, alto: int = 340, descripcion: str = "") -> None:
    if atenea:
        ui.grafica_atenea(fig, alto, descripcion)
    else:
        if descripcion:
            st.caption(descripcion)
        ui.mostrar(fig, alto)


def tabla(t: pd.DataFrame, cfg: dict | None = None, alto: int | None = None) -> None:
    st.dataframe(t, hide_index=True, width="stretch", column_config=cfg or {},
                 height=alto or min(520, 38 + 35 * max(1, len(t))))


def pct(x) -> str:
    return ui.pct(x) if x is not None and x == x else "–"


def delta(a, b, es_pct: bool = False) -> str:
    if a is None or b is None or a != a or b != b:
        return ""
    d = a - b
    if es_pct:
        return f"{'+' if d >= 0 else '−'}{abs(d) * 100:.1f} pp vs. anterior".replace(".", ",")
    return f"{'+' if d >= 0 else '−'}{ui.num(abs(d))} vs. anterior"


CFG_PCT = {c: st.column_config.NumberColumn(format="percent") for c in
           ("retencion", "en_ritmo_pct", "culminacion", "desercion", "icp_promedio", "pct", "pct_enrolados",
            "pct_abandonos")}
ETIQUETAS = {"cohorte": "Cohorte", "perfil": "Programa", "nivel": "Nivel", "franja": "Franja", "grupo": "Grupo",
             "gestor": "Gestor", "docente": "Docente", "enrolados": "Enrolados", "activos": "Activos",
             "en_ritmo": "En ritmo", "aprobados": "≥ 70 %", "abandonos": "Abandonos", "inactivos": "Inactivos",
             "retencion": "Retención", "en_ritmo_pct": "% en ritmo", "culminacion": "Culminación",
             "desercion": "Deserción", "icp_promedio": "ICP promedio (activos)", "estado": "Estado", "personas":
             "Personas", "pct": "%", "nivel_r": "Nivel", "accion": "Acción del protocolo", "condicion": "Condición",
             "total": "Total", "causa": "Causa (8.5)", "pct_enrolados": "% de enrolados",
             "pct_abandonos": "% de abandonos", "paso": "Paso", "tipo": "Tipo de discapacidad",
             "nivel_alto": "Nivel alto", "nivel_medio": "Nivel medio", "horas_promedio": "Horas promedio"}


def legible(t: pd.DataFrame) -> pd.DataFrame:
    return t.rename(columns={c: ETIQUETAS.get(c, c) for c in t.columns})


def cfg_legible(t: pd.DataFrame) -> dict:
    return {ETIQUETAS.get(c, c): v for c, v in CFG_PCT.items() if c in t}


def mostrar_tabla(t: pd.DataFrame, alto: int | None = None) -> None:
    tabla(legible(t), cfg_legible(t), alto)


def grafica_estados(t: pd.DataFrame, atenea: bool, titulo: str = "") -> None:
    if t.empty:
        return
    fig = go.Figure(go.Bar(x=t["personas"], y=t["estado"], orientation="h", text=t["personas"],
                           marker_color=[ui.COLOR_RIESGO.get(e, ui.GRIS) for e in t["estado"]],
                           hovertemplate="%{y}: %{x}<extra></extra>"))
    fig.update_layout(yaxis=dict(autorange="reversed", title=None), xaxis_title="Personas", showlegend=False,
                      separators=",.")
    grafica(fig, atenea, ui.alto_barras(len(t)), titulo)


def grafica_niveles(t: pd.DataFrame, atenea: bool, titulo: str = "") -> None:
    fig = go.Figure(go.Bar(x=t["nivel"], y=t["personas"], text=t["personas"],
                           marker_color=[COLOR_NIVEL[n] for n in t["nivel"]],
                           hovertemplate="Nivel %{x}: %{y}<extra></extra>"))
    fig.update_layout(xaxis_title=None, yaxis_title="Personas", showlegend=False, separators=",.")
    grafica(fig, atenea, 280, titulo)


def grafica_embudo(e: pd.DataFrame, atenea: bool, titulo: str = "") -> None:
    e = e.dropna(subset=["personas"])
    fig = go.Figure(go.Funnel(y=e["paso"], x=e["personas"], textinfo="value+percent initial",
                              marker_color=[ui.NOCHE, ui.AZUL_PROFUNDO, ui.AZUL, ui.NARANJA][:len(e)]))
    fig.update_layout(separators=",.")
    grafica(fig, atenea, 300, titulo)


def bloque_analisis(tipo: str, fecha, cohorte: str = "Todas") -> pd.DataFrame:
    an, aviso = data.analisis_reportes()
    sel = A.buscar(an, tipo, fecha, cohorte)
    if len(sel):
        for _, r in sel.iterrows():
            st.markdown(f"> {r['texto']}" + (f"\n>\n> — {r['responsable']}" if r["responsable"] else ""))
    else:
        st.caption(f"Sin análisis escrito para «{tipo}» del {pd.Timestamp(fecha):%d/%m/%Y}. Se escribe en la pestaña "
                   f"«{A.PESTANA}» del seguimiento interno (Tipo · Cohorte · Fecha de corte · Análisis · Responsable)."
                   + (f" {aviso}" if aviso else ""))
    return sel


def excel(hojas: dict[str, pd.DataFrame], titulo: str) -> bytes:
    from openpyxl.styles import Font, PatternFill
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for nombre, t in hojas.items():
            t = legible(t) if isinstance(t, pd.DataFrame) else pd.DataFrame({"": [str(t)]})
            hoja = nombre[:31]
            t.to_excel(xw, sheet_name=hoja, index=False, startrow=2)
            ws = xw.sheets[hoja]
            ws["A1"] = f"{titulo} · {nombre} · CONFIDENCIAL: uso exclusivo del contrato (Ley 1581 de 2012)"
            ws["A1"].font = Font(bold=True, color="FFFFFF")
            ws["A1"].fill = PatternFill("solid", fgColor="141439")
            for celda in ws[3]:
                celda.font = Font(bold=True)
            for j, c in enumerate(t.columns, start=1):
                ws.column_dimensions[ws.cell(row=3, column=j).column_letter].width = min(60, max(12, len(str(c)) + 4))
    return buf.getvalue()


def descarga(hojas: dict[str, pd.DataFrame], titulo: str, archivo: str, atenea: bool, clave: str) -> None:
    datos = excel(hojas, titulo)
    kw = {}
    if atenea:
        from vista_atenea import seguridad
        kw = dict(on_click=seguridad.registrar, args=("descarga", seguridad.usuario_actual(),
                                                      st.session_state.get("seg_via", ""), archivo))
    st.download_button("Descargar Excel", datos, archivo,
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:", key=clave, **kw)


def lista_abandonos(df: pd.DataFrame, atenea: bool) -> pd.DataFrame:
    ab = df[df["abandono"]].copy()
    if ab.empty:
        return pd.DataFrame()
    if atenea:
        ident = data.identidades()
        k = "huella" if "huella" in ab and "huella" in ident else "id_sis"
        ab = ab.drop(columns=[c for c in ("nombre_completo", "documento") if c in ab]).merge(
            ident[[k, "nombre_completo", "documento"]].drop_duplicates(k), on=k, how="left")
        out = pd.DataFrame({"Nombre": ab["nombre_completo"], "Documento": ab["documento"]})
    else:
        out = pd.DataFrame({"ID SIS": ab["id_sis"].where(ab["id_sis"] > 0),
                            "Estudiante": ui.nombres(ab)})
    out["Cohorte"], out["Grupo"], out["Programa"] = ab["cohorte"].values, ab["grupo"].values, ab["perfil"].values
    out["Fecha de abandono"] = pd.to_datetime(ab["fecha_abandono"]).dt.date.values
    out["Causa (8.5)"] = ab["causa_abandono"].values
    out["Horas completadas"] = ab["horas_validas"].round(1).values
    return out.sort_values("Fecha de abandono")


def aviso_causas(df: pd.DataFrame, atenea: bool) -> None:
    if atenea:
        return
    malas = df[df["abandono"] & df["causa_abandono"].isin([R.NO_TIPIFICADA, R.SIN_CAUSA])]
    if len(malas):
        st.warning(f"{len(malas)} abandono(s) sin causa tipificada. En el seguimiento interno, «Motivo desercion» debe "
                   "ser una de: " + ", ".join(R.CAUSAS) + " (lista desplegable).", icon=":material/rule:")


def bloque_indicadores(i: dict, previo: dict | None, atenea: bool, clave: str) -> None:
    cols = st.columns(5)
    ref = R.REFERENCIAS
    kpi(cols[0], "Enrolados", ui.num(i["enrolados"]), "", atenea, "noche", ui.NOCHE)
    kpi(cols[1], "Retención", pct(i["retencion"]),
        f"{ui.num(i['activos'])} activos · ref. {ref['retencion'][1]}" +
        (f" · {delta(i['retencion'], previo['retencion'], True)}" if previo else ""), atenea, "azul", ui.AZUL)
    kpi(cols[2], "En ritmo (ICP ≥ 60 %)", pct(i["en_ritmo_pct"]),
        f"{ui.num(i['en_ritmo'])} personas" + (f" · {delta(i['en_ritmo_pct'], previo['en_ritmo_pct'], True)}"
                                               if previo else ""), atenea, "profundo", ui.AZUL_PROFUNDO)
    kpi(cols[3], "≥ 70 % (63 h)", ui.num(i["aprobados"]),
        f"culminación {pct(i['culminacion'])} · ref. {ref['culminacion'][1]}", atenea, "celeste", ui.NOCHE)
    kpi(cols[4], "Abandonos", ui.num(i["abandonos"]),
        f"deserción {pct(i['desercion'])} · ref. {ref['desercion'][1]}" +
        (f" · {delta(i['abandonos'], previo['abandonos'])}" if previo else ""), atenea, "naranja", ui.NARANJA)


def enfoque_agregado(df: pd.DataFrame, atenea: bool, poblacion: str = R.POBLACION_DISCAPACIDAD) -> pd.DataFrame:
    t = R.enfoque(df, poblacion)
    if t.empty:
        st.caption("Sin personas con discapacidad registrada en este filtro." if poblacion == R.POBLACION_DISCAPACIDAD
                   else "Sin casos especiales SDIS en este filtro.")
        return t
    t = R.enmascarar(t, ["personas", "activos", "en_ritmo", "aprobados", "abandonos", "nivel_alto", "nivel_medio"])
    vista = t.assign(
        horas_promedio=[f"{v:.1f}".replace(".", ",") if pd.notna(v) else "–" for v in t["horas_promedio"]],
        icp_promedio=[f"{v * 100:.1f} %".replace(".", ",") if pd.notna(v) else "–" for v in t["icp_promedio"]])
    tabla(legible(vista))
    return vista


COLOR_ESTADO_ENFOQUE = dict(zip(R.ESTADOS_ENFOQUE, [ui.NOCHE, ui.AZUL, ui.NARANJA, "#5B5F7A", ui.GRIS, "#C9D2DC"]))


def barra_estados(d: pd.DataFrame, atenea: bool, por: str | None = None, titulo: str = "") -> pd.DataFrame:
    est = R.estado_enfoque(d)
    filas = d[por] if por else pd.Series("Total", index=d.index)
    t = pd.crosstab(filas, est).reindex(columns=R.ESTADOS_ENFOQUE, fill_value=0)
    t = t.loc[:, t.sum() > 0]
    if t.empty:
        return t
    t = t.loc[t.sum(axis=1).sort_values(ascending=True).index]
    tot = t.sum(axis=1)
    fig = go.Figure()
    for c in t.columns:
        pct_ = t[c] / tot
        fig.add_bar(y=t.index, x=pct_, name=c, orientation="h", marker_color=COLOR_ESTADO_ENFOQUE[c],
                    customdata=t[c], text=[f"{v}" if v else "" for v in t[c]], textposition="inside",
                    hovertemplate="%{y} · " + c + ": %{customdata} (%{x:.0%})<extra></extra>")
    fig.update_layout(barmode="stack", xaxis=dict(tickformat=".0%", range=[0, 1], title=None),
                      yaxis=dict(title=None), separators=",.", margin=dict(t=60),
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None, traceorder="normal"))
    grafica(fig, atenea, max(200, 110 + 42 * len(t)), titulo)
    return t.assign(Total=tot).reset_index().rename(columns={"row_0": "Grupo"})
