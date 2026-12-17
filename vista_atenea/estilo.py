from __future__ import annotations

import html

import streamlit as st

from tcf10 import ui

NOCHE, AZUL_PROFUNDO, AZUL, CELESTE, NARANJA = "#141439", "#05247D", "#2051A0", "#B7D9E6", "#E55B0E"
TONOS = {
    "noche": (NOCHE, "#FFFFFF", "#B7D9E6"),
    "azul": (AZUL, "#FFFFFF", "#DCEBF3"),
    "profundo": (AZUL_PROFUNDO, "#FFFFFF", "#B7D9E6"),
    "naranja": (NARANJA, NOCHE, NOCHE),
    "celeste": (CELESTE, NOCHE, "#2A2F5E"),
    "gris": ("#E9EDF3", NOCHE, "#4A4F78"),
}

CSS = """
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {display:none;}
/* Accesibilidad (WCAG 2.1 AA, nov-2026) */
:focus-visible {outline: 3px solid #EF6F18 !important; outline-offset: 2px !important;}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {color:#141439 !important;}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {color:#141439 !important;
    font-weight:600;}
/* Las tablas no se descargan desde su barra: la única descarga es el Excel con marca de agua y registro */
button[aria-label^="Download as CSV"], [data-testid="stElementToolbarButton"]:has(button[aria-label^="Download"]) {
    display:none !important;}
.sello-enlace {display:inline-block; border-radius:10px; text-decoration:none !important; transition:box-shadow .15s;}
.sello-enlace:hover, .sello-enlace:focus-visible {box-shadow:0 0 0 3px #EF6F18;}
.st-key-banda [data-testid="stExpander"] details {border-color:#2051A0; background:transparent;}
.st-key-banda [data-testid="stExpander"] summary, .st-key-banda [data-testid="stExpander"] summary * {color:#FFFFFF !important;}
.st-key-banda [data-testid="stExpander"] summary:hover {background:#05247D;}
.pie-legal {border-top:1px solid #D3E7EF; margin-top:28px; padding-top:10px; color:#4A4F78; font-size:.85rem;}
.pie-legal a {color:#2051A0;}
.block-container {padding-top: 3.2rem; max-width: 1320px;}
h1, h2, h3 {font-family:'Barlow Semi Condensed', sans-serif; color:#141439;}
/* banda institucional (contenedor con key="banda") */
.st-key-banda {background:#141439; border-radius:18px; padding:22px 28px 10px 28px; margin-bottom:8px;}
.st-key-banda label, .st-key-banda p {color:#B7D9E6 !important;}
.st-key-banda button p {color:#141439 !important; font-weight:600;}
.st-key-banda [data-baseweb="select"] > div {background:#05247D; border-color:#2051A0; color:#fff;}
.st-key-banda [data-baseweb="select"] span {color:#fff;}
.banda-eyebrow {font-size:.78rem; font-weight:600; letter-spacing:.14em; text-transform:uppercase; color:#EF6F18;}
.banda-titulo {font-family:'Barlow Semi Condensed', sans-serif; font-size:2.3rem; font-weight:700; color:#fff;
               line-height:1.05; margin:2px 0 4px 0;}
.banda-bajada {color:#B7D9E6; font-size:.95rem;}
.banda-interna {background:#E55B0E; color:#141439; border-radius:6px; padding:2px 8px; margin-right:6px;
                letter-spacing:.08em;}
.banda-lado {display:flex; flex-direction:column; align-items:flex-end; gap:10px; flex-shrink:0;}
@media (max-width: 640px) {.banda-lado {flex-direction:row; align-items:center; flex-wrap:wrap;}}
.banda-fecha {display:inline-block; background:#05247D; color:#fff; border-radius:20px; padding:4px 12px;
              font-size:.8rem; font-weight:600;}
.pagina-titulo {font-family:'Barlow Semi Condensed', sans-serif; font-size:1.9rem; font-weight:700; color:#141439;
                margin:16px 0 2px 0;}
.pagina-bajada {color:#4A4F78; margin-bottom:10px;}
/* Tarjetas (dic-2026, como la vista interna): rellenas con degradado, MISMO ALTO en cada fila (crecen con la más
   alta), título y cifra completos (nada de «…»); las cifras largas se achican. */
.kpi {border-radius:16px; padding:16px 18px 14px 18px; min-height:150px; height:100%; display:flex;
      flex-direction:column; gap:4px; box-sizing:border-box; position:relative; overflow:hidden;
      box-shadow:0 6px 16px rgba(20,20,57,.16); transition:transform .15s ease, box-shadow .15s ease;}
.kpi:hover {transform:translateY(-2px); box-shadow:0 10px 22px rgba(20,20,57,.22);}
.kpi::after {content:""; position:absolute; right:-28px; bottom:-36px; width:110px; height:110px; border-radius:50%;
             background:rgba(255,255,255,.10);}
.kpi .k-et {font-size:.78rem; font-weight:700; letter-spacing:.05em; text-transform:uppercase; line-height:1.2;
            min-height:2.4em; white-space:normal; overflow-wrap:anywhere;}
.kpi .k-val {font-family:'Barlow Semi Condensed', sans-serif; font-size:clamp(1.6rem, 2.2vw, 2.4rem); font-weight:700;
             line-height:1.1; white-space:nowrap;}
.kpi .k-val.larga {font-size:clamp(1.2rem, 1.6vw, 1.65rem); white-space:normal;}
.kpi .k-nota, .meta .m-nota {font-size:.84rem; line-height:1.3; margin-top:2px;}
.meta {background:#FFFFFF; border-radius:16px; padding:16px 18px; min-height:212px; height:100%; display:flex;
       flex-direction:column; box-sizing:border-box; border-top:5px solid #2051A0;
       box-shadow:0 6px 16px rgba(20,20,57,.10);}
/* filas de tarjetas: todas las columnas estiran a la más alta */
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) {align-items:stretch; margin-bottom:8px;}
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) > div[data-testid="stColumn"] > div,
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) > div[data-testid="stColumn"] [data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) [data-testid="stElementContainer"]:has(.kpi, .meta),
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) [data-testid="stMarkdown"]:has(.kpi, .meta),
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) [data-testid="stMarkdown"]:has(.kpi, .meta) > div,
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) [data-testid="stMarkdownContainer"]:has(.kpi, .meta) {
  height:100%; display:flex; flex-direction:column; flex:1 1 auto;}
div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) .kpi, div[data-testid="stHorizontalBlock"]:has(.kpi, .meta) .meta {
  flex:1 1 auto;}
.pagina-titulo {border-left:6px solid #E55B0E; padding-left:.6rem;}
[data-testid="stMain"] h3 {font-size:1.3rem; line-height:1.25; padding-top:.1rem; padding-bottom:.1rem;}
.meta .m-pie {margin-top:auto;}
.meta .m-et {font-size:.8rem; font-weight:700; letter-spacing:.06em; text-transform:uppercase; color:#05247D;}
.meta .m-val {font-family:'Barlow Semi Condensed', sans-serif; font-size:2rem; font-weight:700; color:#141439;}
.meta .m-nota {color:#4A4F78;}
.meta .m-barra {height:10px; border-radius:6px; background:#FFFFFF; margin-top:10px; position:relative;}
.meta .m-barra span {display:block; height:10px; border-radius:6px; background:#2051A0;}
.meta .m-barra i {position:absolute; top:-3px; width:3px; height:16px; background:#E55B0E; border-radius:2px;}
.estado {display:inline-block; margin-top:8px; padding:2px 10px; border-radius:12px; font-size:.75rem;
         font-weight:700; background:#141439; color:#fff;}
.ficha-cab {background:#EEF6F9; border-radius:16px; padding:18px 22px; margin:6px 0 12px 0;}
.ficha-nombre {font-family:'Barlow Semi Condensed', sans-serif; font-size:1.9rem; font-weight:700; color:#141439;
               line-height:1.1;}
.ficha-datos {color:#4A4F78; margin-top:4px;}
.chip {display:inline-block; padding:3px 12px; border-radius:14px; font-size:.8rem; font-weight:700; color:#fff;
       margin:8px 6px 0 0;}
/* Responsive: filas de tarjetas y filtros se reacomodan (escritorio 4-5, tablet 2, celular 1 por fila) */
[class*="st-key-fila"] [data-testid="stHorizontalBlock"], .st-key-banda [data-testid="stHorizontalBlock"] {
    flex-wrap: wrap; row-gap: 1rem;}
[class*="st-key-fila"] [data-testid="stColumn"] {flex: 1 1 180px; min-width: 180px;}
.st-key-banda [data-testid="stColumn"] {flex: 1 1 200px; min-width: 200px;}
@media (max-width: 1100px) {
  .st-key-banda [data-testid="stColumn"] {flex: 1 1 calc(50% - 1rem); min-width: calc(50% - 1rem);}
}
@media (max-width: 900px) {
  .block-container {padding-left: 1rem; padding-right: 1rem;}
  .st-key-banda {padding: 18px 16px 8px 16px;}
  .banda-titulo {font-size: 1.7rem;}
  .banda-bajada {display: none;}
  .pagina-titulo {font-size: 1.4rem;}
}
@media (max-width: 640px) {
  [class*="st-key-fila"] [data-testid="stColumn"], .st-key-banda [data-testid="stColumn"] {flex: 1 1 100%; min-width: 100%;}
  .kpi {min-height: 128px;} .meta {min-height: 196px;}
  .ficha-nombre {font-size: 1.5rem;}
}
</style>
"""


def css() -> None:
    st.markdown(ui.CSS_INTERNA, unsafe_allow_html=True)
    st.markdown(CSS, unsafe_allow_html=True)


def banda_html(fecha: str, interna: bool = False, enlace: str | None = None) -> str:
    sello = ui.chip_kuepa()
    if enlace:
        destino = "la vista Atenea" if interna else "la vista interna de Kuepa"
        sello = (f"<a class='sello-enlace' href='{html.escape(enlace)}' target='_self' title='Ir a {destino}' "
                 f"aria-label='Operado por Kuepa: ir a {destino}'>{sello}</a>")
    ceja = ("<span class='banda-interna'>Vista interna</span> Gestión del contrato · Kuepa EduTech" if interna
            else "Informe de seguimiento · Operador Kuepa EduTech")
    return (f"<div style='display:flex;justify-content:space-between;align-items:flex-start;gap:16px;flex-wrap:wrap'>"
            f"<div><div class='banda-eyebrow'>{ceja}</div>"
            f"<div class='banda-titulo'>Talento Capital · Formación 10</div>"
            f"<div class='banda-bajada'>Contrato ATENEA-497-2026 · Formación en Marketing digital y finanzas, y "
            f"Auxiliar de información y servicio al cliente, con enfoque en Inteligencia Artificial</div></div>"
            f"<div class='banda-lado'>{sello}<div class='banda-fecha'>Datos al {html.escape(fecha)}</div>"
            f"</div></div>")


def pagina(titulo: str, bajada: str = "") -> None:
    st.markdown(f"<div class='pagina-titulo'>{html.escape(titulo)}</div>"
                + (f"<div class='pagina-bajada'>{html.escape(bajada)}</div>" if bajada else ""),
                unsafe_allow_html=True)


def kpi(etiqueta: str, valor: str, nota: str = "", tono: str = "noche") -> None:
    import re
    fondo, texto, sec = TONOS.get(tono, TONOS["noche"])
    larga = " larga" if len(re.sub(r"<[^>]+>", "", str(valor))) > 8 else ""
    st.markdown(f"<div class='kpi' style='background:linear-gradient(135deg,{fondo} 0%,{ui._oscurecer(fondo, .84)} 100%);"
                f"color:{texto}'><div class='k-et' style='color:{sec}'>{html.escape(etiqueta)}</div>"
                f"<div class='k-val{larga}'>{valor}</div><div class='k-nota' style='color:{sec}'>{nota}</div></div>",
                unsafe_allow_html=True)


def meta(etiqueta: str, valor: str, nota: str, estado: str, avance: float | None, objetivo: float | None) -> None:
    ancho = 0 if avance is None else max(0, min(1, avance)) * 100
    marca = f"<i style='left:{objetivo * 100:.1f}%'></i>" if objetivo else ""
    st.markdown(f"<div class='meta'><div class='m-et'>{html.escape(etiqueta)}</div>"
                f"<div class='m-val'>{valor}</div><div class='m-nota'>{nota}</div>"
                f"<div class='m-pie'><div class='m-barra'><span style='width:{ancho:.1f}%'></span>{marca}</div>"
                f"<div class='estado'>{html.escape(estado)}</div></div></div>", unsafe_allow_html=True)


def seccion(titulo: str) -> None:
    st.markdown(f"<h3 style='margin:18px 0 6px 0'>{html.escape(titulo)}</h3>", unsafe_allow_html=True)


def fila(n: int, clave: str):
    return st.container(key=f"fila_{clave}").columns(n)
