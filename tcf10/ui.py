from __future__ import annotations

import html
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from tcf10 import ajustes
from tcf10 import config as C
from tcf10 import data, metrics

NOCHE, AZUL_PROFUNDO, AZUL, CELESTE, NARANJA_CLARO, NARANJA = (
    "#141439", "#05247D", "#2051A0", "#B7D9E6", "#EF6F18", "#E55B0E")
VERDE, AMARILLO, ROJO, GRIS = "#2E8B57", "#EF6F18", "#C8102E", "#8A8FA8"
COLOR_RIESGO = {
    C.EN_FORMACION: AZUL, C.EN_SEGUIMIENTO: "#6FA6C6", C.RIESGO_BAJO: NARANJA_CLARO, C.RIESGO_ALTO: ROJO,
    C.INACTIVO: "#5B5F7A", C.APROBADO: NOCHE, C.NO_APROBADO: "#B5460A", C.ABANDONO: GRIS,
    C.POR_INICIAR: CELESTE, C.NO_FORMALIZADO: "#DCE3EA"}
ORDEN_RIESGO = C.ORDEN_ESTADOS


def texto_sobre(fondo: str) -> str:
    try:
        r, g, b = (int(fondo.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return "#FFFFFF"
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#141439" if (lum + 0.05) / (0.0080 + 0.05) > 1.05 / (lum + 0.05) else "#FFFFFF"
COLOR_ESTADO = {"Cumplido": VERDE, "En curso": AZUL, "No cumplido": ROJO, "Sin datos": GRIS}
TZ = timezone(timedelta(hours=-5))
HOY_DEMO = pd.Timestamp("2026-11-13")

CSS = """
<style>
.block-container {padding-top: 1.6rem;}
/* Vista interna: tarjetas y pestañas que se adaptan a pantallas pequeñas */
@media (max-width: 760px) {
  .block-container {padding-left: .8rem; padding-right: .8rem;}
  .cabecera {flex-direction: column; align-items: flex-start;}
  .cabecera h1 {font-size: 1.6rem;}
  .cabecera img {height: 38px;}
  .valor {font-size: 1.6rem !important;}
  .tarjeta {padding: 10px 12px;}
  .tarjeta h4 {font-size: .7rem;}
  .sub {font-size: .78rem;}
  /* tarjetas y filtros de dos en dos en el celular (Streamlit los apila de a uno) */
  div[data-testid="stHorizontalBlock"]:has(.tarjeta), .st-key-barra_filtros div[data-testid="stHorizontalBlock"] {
    flex-wrap: wrap !important; gap: .5rem !important;}
  div[data-testid="stHorizontalBlock"]:has(.tarjeta) > div[data-testid="stColumn"],
  .st-key-barra_filtros div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
    flex: 1 1 calc(50% - .5rem) !important; min-width: calc(50% - .5rem) !important; width: calc(50% - .5rem) !important;}
  .st-key-barra_filtros [data-testid="stCaptionContainer"] {display: none;}
}
[data-testid="stTabs"] button p {font-size: 1rem; font-weight: 600;}
.tarjeta {margin-bottom: 8px;}
h1, h2, h3 {font-family: 'Barlow Semi Condensed', sans-serif; color: #141439; letter-spacing: -.01em;}
h1 {font-weight: 700;}
h2, h3 {font-weight: 600;}
.cabecera {display:flex; align-items:center; justify-content:space-between; gap:16px;
           border-bottom: 2px solid #B7D9E6; padding-bottom: 10px; margin-bottom: 6px;}
.cabecera.compacta {border-bottom: 1px solid #D3E7EF; padding-bottom: 6px;}
.cabecera.compacta h1 {font-size: 1.7rem;}
.cabecera .eyebrow {font-size:.8rem; font-weight:600; letter-spacing:.12em; text-transform:uppercase; color:#B5460A;}
.cabecera h1 {margin:0; padding:0; font-size:2.1rem; line-height:1.1;}
.cabecera .bajada {color:#3C4170; font-size:.95rem; margin-top:4px;}
.cabecera img {height:52px;}
.cabecera .marcas {display:flex; align-items:center; gap:14px; flex-wrap:wrap; justify-content:flex-end;}
.cabecera .marcas .sep {width:1px; height:40px; background:#B7D9E6;}
.cabecera .marcas img.kuepa {height:34px;}
.tarjeta {background:#FFFFFF; border:1px solid #D3E7EF; border-radius:12px; padding:14px 16px; height:100%;
          box-shadow: 0 1px 3px rgba(20,20,57,.06);}
.tarjeta h4 {margin:0 0 4px 0; font-size:.8rem; font-weight:600; letter-spacing:.06em; text-transform:uppercase;
             color:#3C4170;}
.valor {font-family:'Barlow Semi Condensed', sans-serif; font-size:2.1rem; font-weight:700; line-height:1.1;}
.sub {font-size:.85rem; color:#4A4F78;}
.pill {display:inline-block; padding:2px 10px; border-radius:10px; font-size:.72rem; font-weight:700; color:#fff;}
.barra {height:8px; border-radius:4px; background:#EEF6F9; margin:8px 0 4px 0; position:relative;}
.barra > span {display:block; height:8px; border-radius:4px;}
.barra > i {position:absolute; top:-3px; width:2px; height:14px; background:#141439;}
[data-testid="stCaptionContainer"] {color:#4A4F78;}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"], [data-testid="stSidebar"] small {color:#B7D9E6 !important;}
</style>
"""
CSS_INTERNA = """
<style>
[data-testid="stAppViewContainer"] {background: linear-gradient(180deg, #E6EFF6 0, #F4F8FB 260px, #F7FAFC 100%);}
/* barra superior fija (menús «Seguimiento» y «Reportes del contrato»): opaca, con la marca y sombra al hacer scroll */
[data-testid="stHeader"] {background: linear-gradient(100deg, #141439 0%, #05247D 70%, #2051A0 100%);
  box-shadow: 0 4px 14px rgba(20,20,57,.28); border-bottom: 3px solid #E55B0E; height: 3.6rem;}
[data-testid="stHeader"] [data-testid="stToolbar"] {height: 100%; align-items: center;}
[data-testid="stTopNavSection"] {background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.22);
  border-radius: 999px; padding: 6px 16px; margin: 0 4px; transition: background .15s ease, border-color .15s ease;}
[data-testid="stTopNavSection"]:hover, [data-testid="stTopNavSection"][aria-expanded="true"] {
  background: #E55B0E; border-color: #E55B0E;}
[data-testid="stTopNavSection"] p, [data-testid="stTopNavSection"] svg, [data-testid="stTopNav"] a p {
  color: #FFFFFF !important; fill: #FFFFFF; font-weight: 600 !important;}
[data-testid="stToolbarActions"] button, [data-testid="stToolbarActions"] a, [data-testid="stMainMenuButton"] {
  color: #FFFFFF !important;}
[data-testid="stToolbarActions"] svg, [data-testid="stMainMenuButton"] svg {fill: #FFFFFF; color: #FFFFFF;}
[data-testid="stToolbarActions"] span, [data-testid="stToolbarActions"] p {color: #FFFFFF !important;}
.block-container {padding-top: 1.2rem;}
/* encabezado de la página */
.cabecera.compacta {background: linear-gradient(120deg, #141439 0%, #05247D 62%, #2051A0 100%); border: 0;
  border-radius: 16px; padding: 18px 22px; margin-bottom: 14px; box-shadow: 0 6px 18px rgba(5,36,125,.18);
  position: relative; overflow: hidden;}
.cabecera.compacta::after {content: ""; position: absolute; right: -60px; top: -70px; width: 220px; height: 220px;
  border-radius: 50%; background: radial-gradient(circle, rgba(239,111,24,.55) 0%, rgba(239,111,24,0) 70%);}
.cabecera.compacta h1 {color: #FFFFFF; font-size: 1.85rem;}
.cabecera.compacta .bajada {color: #D7E6F3; font-size: .98rem;}
/* títulos de sección con acento */
[data-testid="stMain"] h2, [data-testid="stMain"] h3 {border-left: 5px solid #E55B0E; padding-left: .55rem;}
[data-testid="stMain"] .cabecera h1 {border-left: 0; padding-left: 0;}
/* tarjetas: rellenas, mismo alto en la fila, título completo */
div[data-testid="stHorizontalBlock"]:has(.tarjeta) {align-items: stretch; margin-bottom: 8px;}
div[data-testid="stHorizontalBlock"]:has(.tarjeta) > div[data-testid="stColumn"] > div,
div[data-testid="stHorizontalBlock"]:has(.tarjeta) > div[data-testid="stColumn"] [data-testid="stVerticalBlock"],
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stElementContainer"]:has(.tarjeta),
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdown"]:has(.tarjeta),
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdownContainer"]:has(.tarjeta),
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdown"]:has(.tarjeta) > div {height: 100%;}
div[data-testid="stHorizontalBlock"]:has(.tarjeta) > div[data-testid="stColumn"] [data-testid="stElementContainer"]:has(.tarjeta) {
  flex: 1 1 auto;}
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdown"]:has(.tarjeta),
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdown"]:has(.tarjeta) > div,
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdownContainer"]:has(.tarjeta) {
  display: flex; flex-direction: column;}
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdown"]:has(.tarjeta) > div,
div[data-testid="stHorizontalBlock"]:has(.tarjeta) [data-testid="stMarkdownContainer"]:has(.tarjeta),
div[data-testid="stHorizontalBlock"]:has(.tarjeta) .tarjeta.llena {flex: 1 1 auto;}
.tarjeta.llena {border: 0; border-radius: 16px; padding: 16px 18px 14px; min-height: 148px; margin: 0;
  display: flex; flex-direction: column; gap: 6px; box-shadow: 0 6px 16px rgba(20,20,57,.16);
  transition: transform .15s ease, box-shadow .15s ease; position: relative; overflow: hidden;}
.tarjeta.llena:hover {transform: translateY(-2px); box-shadow: 0 10px 22px rgba(20,20,57,.22);}
.tarjeta.llena::after {content: ""; position: absolute; right: -28px; bottom: -36px; width: 110px; height: 110px;
  border-radius: 50%; background: rgba(255,255,255,.10);}
.tarjeta.llena .t {font-size: .78rem; font-weight: 700; letter-spacing: .05em; text-transform: uppercase;
  line-height: 1.2; min-height: 2.4em; margin: 0; opacity: .95; white-space: normal; overflow-wrap: anywhere;}
.tarjeta.llena .valor {color: inherit !important; font-size: clamp(1.45rem, 2.1vw, 2.15rem); white-space: nowrap;}
.tarjeta.llena .sub {color: inherit; opacity: .92; font-size: .82rem; line-height: 1.3;}
.tarjeta.llena .valor.larga {font-size: clamp(1.15rem, 1.6vw, 1.6rem); white-space: normal;}
.tarjeta.llena .barra {background: rgba(255,255,255,.28);}
.tarjeta.llena .barra > i {background: #FFFFFF;}
/* pestañas tipo píldora (Streamlit 1.5x: div[role=tab][data-testid=stTab]) */
[data-testid="stTabs"] [role="tablist"] {gap: 8px; background: #FFFFFF; padding: 7px; border-radius: 14px;
  box-shadow: 0 2px 10px rgba(20,20,57,.10); flex-wrap: wrap; border: 0;}
[data-testid="stTabs"] .react-aria-SelectionIndicator, [data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] {display: none !important;}
[data-testid="stTab"], [data-testid="stTabs"] button[role="tab"] {background: #EAF2F9; border-radius: 10px;
  padding: 9px 18px !important; height: auto; border: 1px solid #CFE0EE; cursor: pointer;
  transition: background .15s ease, transform .15s ease;}
[data-testid="stTab"] p, [data-testid="stTabs"] button[role="tab"] p {color: #05247D !important; font-weight: 700 !important;
  font-size: .98rem !important; margin: 0;}
[data-testid="stTab"]:hover {background: #D6E6F4; transform: translateY(-1px);}
[data-testid="stTab"][aria-selected="true"], [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
  background: linear-gradient(120deg, #E55B0E, #EF6F18); border-color: #E55B0E;
  box-shadow: 0 3px 10px rgba(229,91,14,.35);}
[data-testid="stTab"][aria-selected="true"] p, [data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {
  color: #FFFFFF !important;}
/* botones */
[data-testid="stBaseButton-primary"] {background: linear-gradient(120deg, #E55B0E, #EF6F18); border: 0;
  box-shadow: 0 3px 10px rgba(229,91,14,.30);}
[data-testid="stBaseButton-primary"]:hover {filter: brightness(1.06);}
[data-testid="stBaseButton-secondary"], [data-testid="stDownloadButton"] button {border: 1.5px solid #2051A0;
  color: #05247D; background: #FFFFFF; font-weight: 600;}
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stDownloadButton"] button:hover {background: #2051A0;
  color: #FFFFFF; border-color: #2051A0;}
[data-testid="stBaseButton-secondary"]:hover p, [data-testid="stDownloadButton"] button:hover p {color: #FFFFFF;}
/* píldoras y controles segmentados */
[data-testid="stBaseButton-pills"], [data-testid="stBaseButton-segmented_control"] {background: #FFFFFF;
  border-color: #C9DAEA; color: #05247D;}
[data-testid="stBaseButton-pillsActive"], [data-testid="stBaseButton-segmented_controlActive"] {background: #05247D;
  border-color: #05247D; color: #FFFFFF;}
[data-testid="stBaseButton-pillsActive"] p, [data-testid="stBaseButton-segmented_controlActive"] p {color: #FFFFFF;}
/* bloques con borde, filtros y tablas */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {background: #FFFFFF;}
.st-key-barra_filtros {background: #FFFFFF; border-radius: 14px; border-top: 4px solid #2051A0 !important;
  box-shadow: 0 2px 8px rgba(20,20,57,.07);}
[data-testid="stDataFrame"] {border-radius: 12px; overflow: hidden; box-shadow: 0 2px 8px rgba(20,20,57,.07);
  background: #FFFFFF;}
[data-testid="stExpander"] details {background: #FFFFFF; border-radius: 12px;}
[data-testid="stAlert"] {border-radius: 12px;}
</style>
"""


def _logo(blanco: bool = False) -> str:
    import base64
    from pathlib import Path
    ruta = Path(__file__).resolve().parent.parent / "assets" / (
        "atenea_horizontal_blanco.png" if blanco else "atenea_horizontal.png")
    return "data:image/png;base64," + base64.b64encode(ruta.read_bytes()).decode() if ruta.exists() else ""


KUEPA_URL = "https://storage.googleapis.com/ket-bucket/bucket/U0378MDRBDW/HE/36b6f0e6d0418eb184abea7bef55a989.png"


def logo_kuepa() -> str:
    import base64
    from pathlib import Path
    ruta = Path(__file__).resolve().parent.parent / "assets" / "kuepa.png"
    return "data:image/png;base64," + base64.b64encode(ruta.read_bytes()).decode() if ruta.exists() else KUEPA_URL


def chip_kuepa(texto: str = "Operado por") -> str:
    return ("<span style='display:inline-flex;align-items:center;gap:8px;background:#FFFFFF;border-radius:10px;"
            "padding:6px 12px;font-size:.68rem;font-weight:600;letter-spacing:.1em;text-transform:uppercase;"
            f"color:#3C4170;white-space:nowrap'>{html.escape(texto)}"
            f"<img src='{logo_kuepa()}' alt='Kuepa EduTech' style='height:22px;display:block'></span>")


def inicio(titulo: str, subtitulo: str = "") -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if st.session_state.get("vista") == "interna":
        st.markdown(CSS_INTERNA, unsafe_allow_html=True)
        st.markdown(f"<div class='cabecera compacta'><div><h1>{html.escape(titulo)}</h1>"
                    + (f"<div class='bajada'>{html.escape(subtitulo)}</div>" if subtitulo else "") + "</div></div>",
                    unsafe_allow_html=True)
        return
    logo = _logo()
    st.markdown(
        f"<div class='cabecera'><div><div class='eyebrow'>Talento Capital · Formación 10</div>"
        f"<h1>{html.escape(titulo)}</h1>"
        + (f"<div class='bajada'>{html.escape(subtitulo)}</div>" if subtitulo else "")
        + "</div><div class='marcas'>" + (f"<img src='{logo}' alt='Agencia Atenea'><span class='sep'></span>" if logo else "")
        + f"<img class='kuepa' src='{logo_kuepa()}' alt='Kuepa EduTech'></div></div>",
        unsafe_allow_html=True)


def acceso_restringido(seccion: str = "tcf10", dominios_def=("kuepa.com",)) -> str:
    if data.modo_demo():
        return ""
    if st.session_state.get("vista") == "interna" and st.session_state.get("interno_ok"):
        return st.session_state.get("interno_correo", "")
    sec = ajustes.seccion(seccion)
    if str(sec.get("sin_login", "")).lower() in ("true", "1", "si", "sí"):
        st.warning("**Modo pruebas:** inicio de sesión desactivado. Quita `sin_login` de los Secrets antes de "
                   "compartir el enlace.", icon=":material/lock_open:")
        return ""
    try:
        hay_auth = "auth" in st.secrets
    except Exception:
        hay_auth = False
    if not hay_auth:
        st.warning("Esta consulta muestra el estado de cada participante y solo funciona con inicio de sesión. "
                   "Falta configurar `[auth]` en los Secrets.", icon=":material/lock:")
        st.stop()
    if not st.user.is_logged_in:
        st.info("Inicia sesión con tu cuenta de Google autorizada para consultar participantes.",
                icon=":material/lock:")
        auth = st.secrets["auth"]
        proveedor = next((k for k in auth.keys() if isinstance(auth[k], dict) or hasattr(auth[k], "keys")), None)
        st.button("Iniciar sesión con Google", on_click=st.login, args=(proveedor,) if proveedor else (),
                  type="primary")
        st.stop()
    correo = str(st.user.get("email", "")).lower()
    cfg = data._cfg()
    if seccion != "tcf10":
        cfg = ajustes.seccion(seccion)
    correos = {c.strip().lower() for c in cfg.get("consulta_correos", cfg.get("correos", []))}
    dominios = {d.strip().lower().lstrip("@")
                for d in cfg.get("consulta_dominios", cfg.get("dominios", list(dominios_def)))}
    if correo not in correos and correo.split("@")[-1] not in dominios:
        st.error(f"La cuenta {correo} no está autorizada para esta consulta. Solicita acceso al equipo de Kuepa.",
                 icon=":material/block:")
        st.button("Cerrar sesión", on_click=st.logout)
        st.stop()
    return correo


def num(x, dec: int = 0) -> str:
    if x is None or pd.isna(x):
        return "–"
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pct(x, dec: int = 0) -> str:
    return "–" if x is None or pd.isna(x) else num(x * 100, dec) + " %"


def plata(x) -> str:
    return "–" if x is None or pd.isna(x) else "$" + num(x / 1e6, 0) + " M"


def pill(texto: str, color: str) -> str:
    return f"<span class='pill' style='background:{color}'>{html.escape(texto)}</span>"


def _luminancia(color: str) -> float:
    try:
        r, g, b = (int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return 0.0
    return .2126 * r + .7152 * g + .0722 * b


def _oscurecer(color: str, f: float = .72) -> str:
    try:
        r, g, b = (int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return color
    return "#{:02X}{:02X}{:02X}".format(int(r * f), int(g * f), int(b * f))


def tarjeta(titulo: str, valor: str, sub: str = "", color: str = AZUL, extra: str = "") -> None:
    if st.session_state.get("vista") == "interna":
        texto = "#FFFFFF" if _luminancia(color) < .62 else NOCHE
        st.markdown(f"<div class='tarjeta llena' style='background:linear-gradient(135deg,{color} 0%,"
                    f"{_oscurecer(color)} 100%);color:{texto}'><div class='t'>{html.escape(titulo)}</div>"
                    f"<div class='valor{' larga' if len(re.sub(r'<[^>]+>', '', str(valor))) > 8 else ''}'>{valor}"
                    f"</div><div class='sub'>{sub}</div>{extra}</div>",
                    unsafe_allow_html=True)
        return
    st.markdown(f"<div class='tarjeta'><h4>{html.escape(titulo)}</h4>"
                f"<div class='valor' style='color:{color}'>{valor}</div>"
                f"<div class='sub'>{sub}</div>{extra}</div>", unsafe_allow_html=True)


def barra(avance: float | None, meta: float | None, color: str) -> str:
    ancho = 0 if avance is None or pd.isna(avance) else max(0, min(1, avance)) * 100
    marca = f"<i style='left:{meta * 100:.1f}%'></i>" if meta else ""
    return f"<div class='barra'><span style='width:{ancho:.1f}%;background:{color}'></span>{marca}</div>"


def curso_corto(nombre: str) -> str:
    import re as _re
    t = _re.sub(r"\s*con enfoque en Inteligencia Artificial", "", str(nombre or ""), flags=_re.I)
    t = t.replace("Auxiliar de información y Servicio al cliente", "Auxiliar y servicio al cliente")
    t = t.replace("Marketing digital y finanzas", "Marketing y finanzas")
    return _re.sub(r"^Nivel\s+", "", t).replace(" - ", " · ")


def iniciales(nombre: str) -> str:
    partes = re.findall(r"[^\W\d_]+", str(nombre or ""))
    return "".join(p[0].upper() + "." for p in partes[:4]) or "–"


def nombres(df: pd.DataFrame) -> pd.Series:
    respaldo = df["nombre"] if "nombre" in df else pd.Series("", index=df.index)
    try:
        ident = data.identidades()
    except Exception:
        return respaldo
    if "huella" in df and "huella" in ident:
        m = ident.dropna(subset=["huella"]).drop_duplicates("huella").set_index("huella")["nombre_completo"]
        s = df["huella"].map(m)
    elif "id_sis" in ident and "id_sis" in df:
        m = ident.dropna(subset=["id_sis"]).drop_duplicates("id_sis").set_index("id_sis")["nombre_completo"]
        s = pd.to_numeric(df["id_sis"], errors="coerce").map(m)
    else:
        return respaldo
    s = s.where(s.astype("string").str.strip().fillna("").ne(""), respaldo)
    return s.fillna(respaldo)


def hoy_real() -> pd.Timestamp:
    return HOY_DEMO if data.modo_demo() else pd.Timestamp(datetime.now(TZ).date())


def fecha_corte() -> pd.Timestamp:
    hoy = hoy_real()
    elegido = st.session_state.get("corte")
    if elegido is None:
        return hoy
    corte = pd.Timestamp(elegido).normalize()
    return min(corte, hoy)


def selector_corte(contenedor=None) -> None:
    import datetime as _dt
    hoy = hoy_real().date()
    destino = contenedor or st
    if "corte" not in st.session_state or st.session_state["corte"] is None or st.session_state["corte"] > hoy:
        st.session_state["corte"] = hoy
    destino.date_input("Fecha de corte", key="corte", min_value=_dt.date(2026, 10, 1), max_value=hoy,
                       format="DD/MM/YYYY", help="Muestra todos los datos construidos hasta ese día (incluido).")


@st.cache_data(ttl=data.TTL, show_spinner="Cargando datos…")
def _preparado(hoy: pd.Timestamp, version: str = "", es_corte: bool = False) -> tuple[pd.DataFrame, bool]:
    benef, avance, cohortes, demo = data.cargar(hoy if es_corte else None)
    df = metrics.preparar(benef, avance, cohortes, hoy)
    try:
        ids = tuple(sorted(int(x) for x in df["id_sis"].dropna().unique() if int(x) > 0))
        asis, _ = data.agregados(ids, hoy if es_corte else None)
        fb = data.feedbacks()
        if es_corte and len(fb) and "fecha" in fb:
            fb = fb[fb["fecha"].isna() | (pd.to_datetime(fb["fecha"]).dt.normalize() <= hoy)]
        df = metrics.feedback(df, fb, asis, hoy)
    except Exception as e:
        df.attrs["feedback_error"] = f"{type(e).__name__}: {e}"
    return df, demo


def datos() -> pd.DataFrame:
    hoy = fecha_corte()
    try:
        df, demo = _preparado(hoy, getattr(metrics, "VERSION", ""), hoy < hoy_real())
    except data.ErrorConfiguracion as e:
        st.error(str(e), icon=":material/error:")
        st.stop()
    if demo:
        st.info("**Datos de demostración** (sintéticos). Configura `[tcf10]` y `[gcp_service_account]` en los "
                "Secrets para ver los datos reales.", icon=":material/science:")
    elif data.modo() == "sis":
        st.info("**Datos del SIS.** Mientras no esté la base de Atenea, las cohortes se arman con las fechas de "
                "inicio de los grupos y no se muestran docente, gestor, franja, población, certificación ni PILA.",
                icon=":material/database:")
    sis = pd.to_datetime(df.get("actualizado_sis"), errors="coerce").max() if "actualizado_sis" in df else pd.NaT
    st.caption(f"Corte: {hoy:%d/%m/%Y}" + ("" if pd.isna(sis) else f" · SIS actualizado: {sis:%d/%m/%Y %H:%M}"))
    return df


def refrescar() -> None:
    data.refrescar()
    _preparado.clear()
    try:
        from vista_atenea import comun
        comun._todos.clear()
    except Exception:
        pass


def filtros(df: pd.DataFrame, clave: str, columnas=("cohorte", "perfil", "nivel")) -> pd.DataFrame:
    cols = st.columns(len(columnas))
    etiquetas = {"cohorte": "Cohorte", "perfil": "Perfil", "nivel": "Nivel", "docente": "Docente",
                 "grupo": "Grupo", "riesgo": "Estado", "poblacion": "Población", "franja": "Franja"}
    for col, c in zip(cols, columnas):
        opciones = sorted(df[c].dropna().astype(str).unique())
        elegido = col.multiselect(etiquetas.get(c, c), opciones, key=f"{clave}_{c}", placeholder="Todos")
        if elegido:
            df = df[df[c].astype(str).isin(elegido)]
    return df


def dark_layout(fig, height: int = 340):
    fig.update_layout(height=height, margin=dict(t=40, b=10, l=10, r=10), legend_title_text="",
                      template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Barlow Semi Condensed, Arial, sans-serif", size=13, color=NOCHE),
                      hoverlabel=dict(font_family="Barlow Semi Condensed, Arial, sans-serif"))
    fig.update_xaxes(gridcolor="#E3EEF3", linecolor="#B7D9E6", zerolinecolor="#B7D9E6")
    fig.update_yaxes(gridcolor="#E3EEF3", linecolor="#B7D9E6", zerolinecolor="#B7D9E6")
    return fig


def datos_grafica(fig) -> pd.DataFrame:
    filas = []
    for t in fig.data:
        tipo = getattr(t, "type", "")
        if tipo in ("bar", "scatter", "histogram"):
            horizontal = getattr(t, "orientation", None) == "h"
            cat = t.y if horizontal else t.x
            val = t.x if horizontal else t.y
            if cat is None or val is None:
                continue
            nombre = t.name or ""
            if nombre and getattr(t, "showlegend", None) is False and len(list(cat)) <= 1:
                continue
            for c, v in zip(list(cat), list(val)):
                filas.append({"Serie": nombre, "Categoría": c, "Valor": v})
        elif tipo == "pie":
            for c, v in zip(list(t.labels or []), list(t.values or [])):
                filas.append({"Serie": t.name or "", "Categoría": c, "Valor": v})
    out = pd.DataFrame(filas, columns=["Serie", "Categoría", "Valor"])
    if not out.empty and out["Serie"].nunique() <= 1:
        out = out.drop(columns="Serie")
    return out


def grafica_atenea(fig, height: int = 340, descripcion: str = "", alto_max: int | None = None,
                   tabla: pd.DataFrame | None = None, estilo_base: bool = True) -> None:
    if estilo_base:
        fig = dark_layout(fig, height)
    fig.update_traces(selector=dict(type="bar"), marker_line_color=NOCHE, marker_line_width=0.6)
    if descripcion:
        st.caption(descripcion)
    caja = st.container(height=alto_max, border=False) if alto_max and height > alto_max else st.container()
    with caja:
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False, "responsive": True})
    tabla = datos_grafica(fig) if tabla is None else tabla
    if not tabla.empty:
        with st.expander("Ver datos de la gráfica", icon=":material/table:"):
            st.dataframe(tabla, hide_index=True, width="stretch", height=min(400, 38 + 35 * len(tabla)))


CONFIG_GRAFICA = {"displayModeBar": False, "responsive": True}


def estilo(fig, height: int = 340, leyenda: bool | None = None):
    dark_layout(fig, height)
    con_leyenda = (sum(1 for t in fig.data if t.showlegend is not False and t.name) > 1) if leyenda is None \
        else leyenda
    fig.update_layout(
        margin=dict(t=46 if con_leyenda else 16, b=8, l=8, r=16), font=dict(size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0, font=dict(size=12),
                    bgcolor="rgba(0,0,0,0)", entrywidth=0, itemwidth=30, tracegroupgap=0),
        showlegend=con_leyenda, uniformtext=dict(minsize=10, mode="hide"), hovermode="closest")
    fig.update_xaxes(automargin=True, fixedrange=True, title_standoff=8)
    fig.update_yaxes(automargin=True, fixedrange=True, title_standoff=8)
    fig.update_traces(selector=dict(type="bar"), cliponaxis=False)
    return fig


def mostrar(fig, height: int = 340, leyenda: bool | None = None, alto_max: int | None = 520) -> None:
    fig = estilo(fig, height, leyenda)
    caja = st.container(height=alto_max) if alto_max and height > alto_max else st.container()
    with caja:
        st.plotly_chart(fig, width="stretch", config=CONFIG_GRAFICA, theme=None)


def linea_meta(fig, valor: float, texto: str, eje: str = "x", color: str = NOCHE) -> None:
    if valor is None or pd.isna(valor):
        return
    if eje == "x":
        fig.add_vline(x=valor, line_dash="dash", line_color=color, line_width=2)
    else:
        fig.add_hline(y=valor, line_dash="dash", line_color=color, line_width=2)
    def primero(eje_ref: str):
        for t in fig.data:
            v = getattr(t, eje_ref)
            if v is not None and len(v):
                return [list(v)[0]]
        return [0]
    x0, y0 = ([valor], primero("y")) if eje == "x" else (primero("x"), [valor])
    fig.add_scatter(x=x0, y=y0, mode="lines", name=texto, line=dict(color=color, dash="dash", width=2),
                    hoverinfo="skip")


def rango_categorias(categorias) -> list[float]:
    return [-.6, pd.Series(list(categorias)).nunique() - .4]


def alto_barras(n: int, por_barra: int = 26, minimo: int = 220) -> int:
    return max(minimo, 70 + por_barra * int(n))


def pestanas(nombres: list[str], clave: str):
    ir = st.session_state.pop(f"ir_tab_{clave}", None)
    if ir in nombres:
        st.session_state[f"tab_{clave}"] = ir
    try:
        return st.tabs(nombres, key=f"tab_{clave}", on_change="rerun")
    except TypeError:
        return st.tabs(nombres)


ETIQUETAS_BARRA = {"cohorte": "Cohorte", "grupo": "Grupo", "franja": "Jornada", "docente": "Docente",
                   "perfil": "Programa", "nivel": "Nivel", "curso_corto": "Curso", "grupo_curso": "Grupo del curso",
                   "segmento": "Aprobó TCF10", **C.CARACTERIZACION}


def opciones_caract(serie: pd.Series) -> list[str]:
    vals = sorted(serie.dropna().astype(str).unique())
    finales = [v for v in ("No aplica", C.SIN_INFO) if v in vals]
    return [v for v in vals if v not in finales] + finales


def sensible_activo() -> bool:
    return any(st.session_state.get(f"{p}v_{c}") or st.session_state.get(f"{p}_{c}")
               for p in ("at", "bf") for c in C.CARACT_SENSIBLES)


def aviso_sensible() -> None:
    st.info("Con un filtro de discapacidad activo no se muestran listas de personas: es un dato sensible (art. 5, "
            "Ley 1581) y solo se usa en conteos agregados. Quita ese filtro para ver el detalle por persona.",
            icon=":material/shield_person:")


def filtros_caracterizacion(df: pd.DataFrame, prefijo: str) -> pd.DataFrame:
    cols_c = [c for c in C.CARACTERIZACION if c in df]
    if not cols_c:
        return df
    activos = sum(1 for c in cols_c if st.session_state.get(f"{prefijo}v_{c}"))
    with st.expander("Caracterización: sexo, estrato, nivel educativo y discapacidad"
                     + (f" · {activos} filtro(s) activo(s)" if activos else ""), icon=":material/diversity_3:"):
        cols = st.columns(len(cols_c))
        for col, c in zip(cols, cols_c):
            opciones = opciones_caract(df[c])
            k = f"{prefijo}_{c}"
            guardado = st.session_state.get(k, st.session_state.get(f"{prefijo}v_{c}", []))
            st.session_state[k] = [v for v in (guardado or []) if v in opciones]
            elegido = col.multiselect(C.CARACTERIZACION[c], opciones, key=k, placeholder="Todos")
            st.session_state[f"{prefijo}v_{c}"] = elegido
            if elegido:
                df = df[df[c].astype(str).isin(elegido)]
        st.caption("Discapacidad es un dato sensible: solo se usa para filtrar y en conteos agregados.")
    return df


def _limpiar_todo(pagina: str, columnas: tuple) -> None:
    for c in columnas:
        st.session_state[f"bf_{c}"] = []
        st.session_state[f"bfv_{c}"] = []
    st.session_state["bf_doc"] = ""
    st.session_state["bfv_doc"] = ""
    st.session_state[_clave_filtros(pagina)] = {}


def _por_documento(df: pd.DataFrame, texto: str) -> pd.DataFrame:
    import re
    digitos = re.sub(r"\D", "", texto)
    if not digitos:
        return df
    from vista_atenea import comun
    llaves = [c for c in ("id_sis", "huella") if c in df]
    ident = comun.con_identidad(df[llaves].reset_index(drop=True))
    docs = ident["documento"].astype("string").fillna("").str.replace(r"\D", "", regex=True)
    return df[docs.str.contains(digitos, regex=False).to_numpy()]


def barra_filtros(df: pd.DataFrame, pagina: str, columnas=("cohorte", "perfil", "nivel", "grupo", "franja"),
                  documento: bool = True) -> pd.DataFrame:
    columnas = tuple(c for c in columnas if c in df)
    with st.container(border=True, key="barra_filtros"):
        cols = st.columns(len(columnas) + (1 if documento else 0))
        for col, c in zip(cols, columnas):
            opciones = sorted(df[c].dropna().astype(str).unique(), key=C.orden_franja if c == "franja" else
                              (lambda n: ((["Básico", "Intermedio", "Avanzado"] + [n]).index(n), n)) if c == "nivel" else None)
            k = f"bf_{c}"
            guardado = st.session_state.get(k, st.session_state.get(f"bfv_{c}", []))
            st.session_state[k] = [v for v in (guardado or []) if v in opciones]
            elegido = col.multiselect(ETIQUETAS_BARRA.get(c, c), opciones, key=k, placeholder="Todos")
            st.session_state[f"bfv_{c}"] = elegido
            if elegido:
                df = df[df[c].astype(str).isin(elegido)]
        df = filtros_caracterizacion(df, "bf")
        columnas = columnas + tuple(c for c in C.CARACTERIZACION if c in df)
        if documento:
            st.session_state["bf_doc"] = st.session_state.get("bf_doc", st.session_state.get("bfv_doc", ""))
            texto = cols[-1].text_input("Documento", key="bf_doc", placeholder="Buscar por número",
                                        icon=":material/search:")
            st.session_state["bfv_doc"] = texto
            df = _por_documento(df, texto)
        clics = st.session_state.get(_clave_filtros(pagina), {})
        activos = any(st.session_state.get(f"bfv_{c}") for c in columnas) or bool(st.session_state.get("bfv_doc"))
        if clics or activos:
            a, b = st.columns([4, 1], vertical_alignment="center")
            if clics:
                a.markdown(":material/touch_app: **Desde las gráficas:** " + " · ".join(
                    f"{ETIQUETAS_FILTRO.get(c, c)}: {', '.join(v)}" for c, v in clics.items()))
            else:
                a.caption(f"{num(len(df))} estudiantes con estos filtros.")
            b.button("Limpiar filtros", icon=":material/filter_alt_off:", on_click=_limpiar_todo,
                     args=(pagina, columnas), key=f"bf_limpiar_{pagina}", width="stretch")
        else:
            st.caption(":material/touch_app: Toca una barra o un punto de cualquier gráfica para filtrar; "
                       "tócalo de nuevo para quitar ese filtro.")
    return aplicar_clic(df, pagina)


ETIQUETAS_FILTRO = {"grupo": "Grupo", "riesgo": "Estado", "cohorte": "Cohorte", "tipo_ruta": "Ruta al 70 %",
                    "curso": "Curso", "periodo": "Fecha", "docente": "Docente", "franja": "Franja",
                    "feedbacks_hechos": "Feedbacks completados", "estado_feedback": "Estado de Feedbacks",
                    "curso_corto": "Curso", "grupo_curso": "Grupo del curso", "segmento": "Aprobó TCF10",
                    "etapa": "Etapa", "entregable": "Entregable"}


def _clave_filtros(pagina: str) -> str:
    return f"xf_{pagina}"


def aplicar_clic(df: pd.DataFrame, pagina: str) -> pd.DataFrame:
    for col, valores in st.session_state.get(_clave_filtros(pagina), {}).items():
        if col in df:
            df = df[df[col].astype(str).isin(valores)]
    return df


def _quitar_filtros(pagina: str) -> None:
    st.session_state[_clave_filtros(pagina)] = {}


def chips_clic(pagina: str) -> None:
    f = st.session_state.get(_clave_filtros(pagina), {})
    if not f:
        st.caption(":material/touch_app: Haz clic en una barra o punto de las gráficas para filtrar la página; "
                   "clic de nuevo en el mismo elemento para quitar el filtro.")
        return
    texto = " · ".join(f"**{ETIQUETAS_FILTRO.get(c, c)}:** {', '.join(v)}" for c, v in f.items())
    a, b = st.columns([5, 1], vertical_alignment="center")
    a.info(f"Filtro por clic — {texto}", icon=":material/filter_alt:")
    b.button("Quitar filtro", icon=":material/filter_alt_off:", on_click=_quitar_filtros, args=(pagina,),
             key=f"xf_quitar_{pagina}", width="stretch")


def grafica(fig, pagina: str, clave: str, campos: dict, height: int = 340, alto_max: int | None = 520,
            leyenda: bool | None = None) -> None:
    ver_k = f"xfv_{pagina}_{clave}"
    ver = st.session_state.get(ver_k, 0)
    fig = estilo(fig, height, leyenda)
    caja = st.container(height=alto_max) if alto_max and height > alto_max else st.container()
    with caja:
        evento = st.plotly_chart(fig, width="stretch", on_select="rerun", selection_mode="points",
                                 key=f"xf_{pagina}_{clave}_{ver}", config=CONFIG_GRAFICA, theme=None)
    try:
        puntos = evento.selection.points or []
    except AttributeError:
        puntos = (evento or {}).get("selection", {}).get("points", []) if isinstance(evento, dict) else []
    if not puntos:
        return
    nuevo: dict[str, set] = {}
    for p in puntos:
        for fuente, col in campos.items():
            if fuente == "trace":
                n = p.get("curve_number")
                v = fig.data[n].name if n is not None and n < len(fig.data) else None
            else:
                v = p.get(fuente)
            if v is not None and str(v) != "":
                nuevo.setdefault(col, set()).add(str(v))
    if not nuevo:
        return
    actuales = dict(st.session_state.get(_clave_filtros(pagina), {}))
    mismo = all(sorted(v) == actuales.get(c) for c, v in nuevo.items())
    for c, v in nuevo.items():
        if mismo:
            actuales.pop(c, None)
        else:
            actuales[c] = sorted(v)
    st.session_state[_clave_filtros(pagina)] = actuales
    st.session_state[ver_k] = ver + 1
    st.rerun()


DIAS_ES = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def etiqueta_dia(d) -> str:
    d = pd.Timestamp(d)
    return f"{DIAS_ES[d.weekday()]} {d:%d/%m}"


def fecha_corta(d) -> str:
    return "–" if d is None or pd.isna(d) else pd.Timestamp(d).strftime("%d/%m/%Y")


__all__ = ["C"]


def tabla_programa_nivel(t: pd.DataFrame) -> str:
    css = (
        "<style>.tpn{width:100%;border-collapse:separate;border-spacing:0;font-size:.95rem;border-radius:14px;"
        "overflow:hidden;box-shadow:0 1px 3px rgba(20,20,57,.08);border:1px solid #D3E7EF}"
        ".tpn th{background:#141439;color:#fff;text-align:left;padding:10px 14px;font-weight:600;"
        "font-family:'Barlow Semi Condensed',sans-serif;letter-spacing:.04em}"
        ".tpn th.n,.tpn td.n{text-align:right;width:120px}"
        ".tpn td{padding:8px 14px;border-top:1px solid #E3EEF3;color:#141439}"
        ".tpn tr.sub td{background:#EEF6F9;font-weight:700}"
        ".tpn tr.det td:first-child{padding-left:30px;color:#3C4170}"
        ".tpn tr.tot td{background:#05247D;color:#fff;font-weight:700}"
        "@media (max-width:640px){.tpn{font-size:.85rem}.tpn th.n,.tpn td.n{width:80px}}</style>")
    filas = []
    for _, r in t.iterrows():
        g, p_ = num(r["grupos"]), num(r["participantes"])
        if r["tipo"] == "subtotal":
            filas.append(f"<tr class='sub'><td>{html.escape(str(r['programa']))}</td><td class='n'>{g}</td>"
                         f"<td class='n'>{p_}</td></tr>")
        elif r["tipo"] == "total":
            filas.append(f"<tr class='tot'><td>Total</td><td class='n'>{g}</td><td class='n'>{p_}</td></tr>")
    salida = []
    for prog in t.loc[t["tipo"].eq("subtotal"), "programa"]:
        sub = t[(t["programa"] == prog) & t["tipo"].eq("subtotal")].iloc[0]
        salida.append(f"<tr class='sub'><td>{html.escape(str(prog))}</td><td class='n'>{num(sub['grupos'])}</td>"
                      f"<td class='n'>{num(sub['participantes'])}</td></tr>")
        for _, d in t[(t["programa"] == prog) & t["tipo"].eq("detalle")].iterrows():
            salida.append(f"<tr class='det'><td>{html.escape(str(d['nivel']))}</td><td class='n'>{num(d['grupos'])}"
                          f"</td><td class='n'>{num(d['participantes'])}</td></tr>")
    salida += [f for f in filas if "class='tot'" in f]
    return (css + "<table class='tpn'><thead><tr><th>Programa / nivel</th><th class='n'>Grupos</th>"
            "<th class='n'>Participantes</th></tr></thead><tbody>" + "".join(salida) + "</tbody></table>")


def tablas_parametros() -> None:
    a, b, c = st.columns([1, 1.15, 1.15], gap="medium")
    a.markdown("**Modalidad de formación**")
    a.dataframe(pd.DataFrame({
        "Modalidad": [C.ETQ_SINC, C.ETQ_ASINC, "Total"],
        "Horas": [num(C.HORAS_SINCRONICAS, 1), num(C.HORAS_ASINCRONICAS, 1), num(C.HORAS_TOTALES)],
        "Peso": [pct(C.HORAS_SINCRONICAS / C.HORAS_TOTALES), pct(C.HORAS_ASINCRONICAS / C.HORAS_TOTALES), "100 %"]}),
        hide_index=True, width="stretch")
    b.markdown("**Estado de formación** (grupo en curso, según el ICP)")
    filas = []
    for i, (e, minimo) in enumerate(C.ESTADOS_FORMACION):
        maximo = C.ESTADOS_FORMACION[i - 1][1] if i else 1.0
        filas.append({"Estado": e, "Mínimo (>=)": pct(minimo), "Máximo (<)": pct(maximo)})
    b.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
    c.markdown("**Estado final**")
    c.dataframe(pd.DataFrame({"Estado": C.ESTADOS_FINALES,
                              "Concepto": [C.CONCEPTO_FINAL[e] for e in C.ESTADOS_FINALES]}),
                hide_index=True, width="stretch")
