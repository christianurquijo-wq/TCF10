from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd
import streamlit as st

from tcf10 import ajustes

RAIZ = Path(__file__).resolve().parent.parent
DEMO = RAIZ / "data" / "demo"
SQL_AVANCE = RAIZ / "queries" / "avance_sis.sql"

COLUMNAS_BENEF = {
    "id_sis": ["id_sis", "id sis", "codigo sis"],
    "documento": ["documento", "numero documento", "no. documento", "cedula"],
    "nombre": ["nombre", "nombre completo", "nombres y apellidos"],
    "cohorte": ["cohorte"],
    "poblacion": ["poblacion", "tipo poblacion", "convocatoria"],
    "perfil": ["perfil"],
    "nivel": ["nivel"],
    "grupo": ["grupo"],
    "docente": ["docente"],
    "gestor": ["gestor", "gestor de acompanamiento"],
    "franja": ["franja", "franja horaria"],
    "enrolado": ["enrolado", "enrolamiento", "matriculado"],
    "estado": ["estado", "estado formacion"],
    "lab_inicio": ["situacion laboral inicio", "lab_inicio", "estado laboral inicial"],
    "certificado": ["certificado industria", "certificado", "certificacion de industria"],
    "formal_t3": ["formal t3", "formal_t3", "formal en pila t3"],
}
COLUMNAS_COHORTES = {"cohorte": ["cohorte"], "fecha_inicio": ["fecha inicio", "inicio"],
                     "fecha_fin": ["fecha fin", "fin"]}
OBLIGATORIAS = ["id_sis", "cohorte", "poblacion", "perfil", "nivel", "grupo", "docente", "enrolado", "estado"]


def _plano(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("_", " ").split())


def _normalizar(df: pd.DataFrame, mapa: dict) -> pd.DataFrame:
    por_plano = {_plano(c): c for c in df.columns}
    salida = {}
    for interno, alias in mapa.items():
        origen = next((por_plano[_plano(a)] for a in alias if _plano(a) in por_plano), None)
        salida[interno] = df[origen] if origen is not None else pd.Series([None] * len(df), index=df.index)
    return pd.DataFrame(salida)


def _si(serie: pd.Series) -> pd.Series:
    si = {"SI", "SÍ", "TRUE", "1", "X", "VERDADERO"}
    valores = [None if v is None or (not isinstance(v, str) and pd.isna(v)) or str(v).strip() == ""
               else str(v).strip().upper() in si for v in serie.tolist()]
    return pd.Series(valores, index=serie.index, dtype=object)


def limpiar_beneficiarios(crudo: pd.DataFrame) -> pd.DataFrame:
    planos = {_plano(c) for c in crudo.columns}
    faltan = [c for c in OBLIGATORIAS if not any(_plano(a) in planos for a in COLUMNAS_BENEF[c])]
    if faltan:
        raise ErrorConfiguracion(
            "A la pestaña de beneficiarios le faltan columnas obligatorias: "
            + ", ".join(f"«{COLUMNAS_BENEF[c][0]}»" for c in faltan)
            + f". Columnas encontradas: {', '.join(map(str, crudo.columns)) or '(ninguna)'}.")
    df = _normalizar(crudo, COLUMNAS_BENEF)
    df["id_sis"] = pd.to_numeric(df["id_sis"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["id_sis"]).drop_duplicates("id_sis")
    df["enrolado"] = _si(df["enrolado"]).fillna(False).astype(bool)
    df["estado"] = df["estado"].fillna("").astype(str).str.strip().str.capitalize().replace("", "Enrolado")
    df["poblacion"] = df["poblacion"].fillna("").astype(str).str.strip().str.capitalize()
    for c in ("certificado", "formal_t3"):
        df[c] = _si(df[c])
    df["lab_inicio"] = df["lab_inicio"].fillna("").astype(str).str.strip().str.capitalize().replace(
        {"No Formal": "No formal", "Desempleada": "Desempleado"})
    for c in ("cohorte", "perfil", "nivel", "grupo", "docente", "gestor", "franja"):
        df[c] = df[c].fillna("Sin dato").astype(str).str.strip().replace("", "Sin dato")
    from tcf10 import config as C
    df["franja"] = df["franja"].map(C.etiqueta_franja)
    return df.reset_index(drop=True)


def limpiar_cohortes(crudo: pd.DataFrame) -> pd.DataFrame:
    df = _normalizar(crudo, COLUMNAS_COHORTES)
    for c in ("fecha_inicio", "fecha_fin"):
        iso = pd.to_datetime(df[c], format="%Y-%m-%d", errors="coerce")
        df[c] = iso.fillna(pd.to_datetime(df[c], dayfirst=True, errors="coerce", format="mixed"))
    return df.dropna(subset=["cohorte"])


def limpiar_avance(crudo: pd.DataFrame) -> pd.DataFrame:
    df = crudo.copy()
    df["id_sis"] = pd.to_numeric(df["id_sis"], errors="coerce").astype("Int64")
    df["ultima_actividad"] = pd.to_datetime(df["ultima_actividad"], errors="coerce")
    df["ultima_plataforma"] = pd.to_datetime(df["ultima_plataforma"], errors="coerce") if "ultima_plataforma" in df \
        else pd.Series(pd.NaT, index=df.index)
    df.loc[df["ultima_actividad"].dt.year < 2000, "ultima_actividad"] = pd.NaT
    base = df["ultima_plataforma"] if "ultima_plataforma" in crudo else df["ultima_actividad"]
    for c in ("ultimo_ingreso", "ultimo_completado"):
        df[c] = pd.to_datetime(df[c], errors="coerce") if c in df else base
    for c in ("horas_sinc", "horas_asinc"):
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    for c in ("grupo_sis", "actualizado_sis"):
        if c not in df:
            df[c] = None
    if "sesiones_registradas" not in df and "sesiones_sin_registro" in df:
        df["sesiones_registradas"] = (pd.to_numeric(df["sesiones_a_la_fecha"], errors="coerce")
                                      - pd.to_numeric(df["sesiones_sin_registro"], errors="coerce"))
    for c in ("sesiones_asistidas", "sesiones_registradas", "sesiones_a_la_fecha", "sesiones_totales"):
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else float("nan")
    return df[["id_sis", "horas_sinc", "horas_asinc", "ultima_actividad", "grupo_sis", "actualizado_sis",
               "sesiones_asistidas", "sesiones_registradas", "sesiones_a_la_fecha", "sesiones_totales",
               "ultima_plataforma", "ultimo_ingreso", "ultimo_completado"]]


def _ttl_cache() -> int:
    try:
        return int(float(ajustes.seccion("tcf10").get("cache_minutos", 360) or 360) * 60)
    except Exception:
        return 360 * 60


TTL = _ttl_cache()


class ErrorConfiguracion(Exception):
    pass


def _cfg() -> dict:
    return ajustes.seccion("tcf10")


def _hay_sa() -> bool:
    try:
        return "gcp_service_account" in st.secrets or "gcp_service_account_bq" in st.secrets
    except Exception:
        return False


def modo() -> str:
    cfg = _cfg()
    if not (_hay_sa() and (cfg.get("sis_sheet_id") or cfg.get("sis_dataset"))):
        return "demo"
    return "completo" if cfg.get("sheet_id") else "sis"


def _hay_secrets() -> bool:
    try:
        return len(st.secrets) > 0
    except Exception:
        return False


def demo_permitido() -> bool:
    pedido = ajustes.valor("TCF10_DEMO").lower()
    if pedido in ("true", "1", "si", "sí"):
        return True
    if pedido in ("false", "0", "no"):
        return False
    return not _hay_secrets() and not any(ajustes.valor(v) for v in ("TCF10_SHEET_ID", "TCF10_SIS_DATASET",
                                                                       "TCF10_SIS_SHEET_ID"))


def _exigir_demo_permitido() -> None:
    if demo_permitido():
        return
    faltan = []
    if not _hay_sa():
        faltan.append("la cuenta de servicio [gcp_service_account] en los Secrets")
    cfg = _cfg()
    if not (cfg.get("sis_dataset") or cfg.get("sis_sheet_id")):
        faltan.append("TCF10_SIS_DATASET (SIS en BigQuery, p. ej. proyecto.DVTD_SIS)")
    raise ErrorConfiguracion(
        "No hay datos reales: falta " + " y ".join(faltan) + ". El tablero NO muestra datos de demostración en "
        "lugar de los reales. Revisa con `python scripts/revisar_fuentes.py` (ver .streamlit/secrets.toml.ejemplo).")


def _horas_por_sesion() -> float:
    from tcf10 import config as C
    return float(C.HORAS_POR_SESION)


def fuente_sis() -> str:
    return "bq" if _cfg().get("sis_dataset") else "sheet"


def origen_horas() -> str:
    from tcf10 import config as C
    sinc = f"Con docente: {str(C.HORAS_POR_SESION).replace('.0', '')} h por sesión asistida"
    if modo() == "demo":
        return sinc
    from tcf10 import sis_sheet
    try:
        t = _sis_sheet(_esquema_sis())
        fuente = sis_sheet.fuente_plataforma(t)
        m = t["meta"].iloc[0].to_dict()
    except Exception:
        return sinc
    plat = {"consulta_por_estudiante": f"hoja «{m.get('est_pestana', 'Consulta por estudiante')}» "
                                       f"(horas_plataforma_acreditadas, {m.get('est_ids', 0)} estudiantes)",
            "pedagogical_time": "pedagogical_time del detalle (recursos completados)",
            "pedagogical_time_sin_filtro": "pedagogical_time del detalle (sin filtro)",
            }.get(fuente, "course_time_view (respaldo)")
    return f"{sinc} · Plataforma: {plat}"


def aviso_plataforma() -> str:
    if modo() == "demo":
        return ""
    from tcf10 import sis_sheet
    try:
        fuente = sis_sheet.fuente_plataforma(_sis_sheet(_esquema_sis()))
    except Exception:
        return ""
    meta = _sis_sheet(_esquema_sis()).get("meta")
    m = meta.iloc[0].to_dict() if meta is not None and len(meta) else {}
    if fuente == "consulta_por_estudiante":
        if m.get("est_tipo") == "DATA_SOURCE" and m.get("est_filas", 0) <= 500:
            return (f"La pestaña «{m.get('est_pestana')}» es una hoja conectada a BigQuery y por API solo entrega "
                    f"una vista previa ({m.get('est_filas')} filas). Usa «Extraer» del conector para copiar el "
                    "resultado a una pestaña normal y dale ese nombre.")
        return ""
    if m.get("est_pestana"):
        motivo = (m.get("est_error") or
                  (f"es una hoja conectada a BigQuery ({m.get('est_tipo')}) y no entregó filas por API"
                   if m.get("est_tipo") == "DATA_SOURCE" else
                   f"se leyeron {m.get('est_filas', 0)} filas pero faltan las columnas incremental u "
                   "horas_plataforma_acreditadas"))
        return (f"No se pudieron usar las horas de «{m.get('est_pestana')}»: {motivo}. Si es una hoja conectada, "
                "usa «Extraer» del conector para copiar el resultado a una pestaña normal.")
    if fuente == "pedagogical_time":
        return ("No encontré la pestaña «Consulta por estudiante» en el Sheet del SIS; las horas en plataforma se "
                f"calculan con el detalle exportado (puede estar incompleto). Pestañas: {m.get('pestanas', '')}.")
    if fuente == "pedagogical_time_sin_filtro":
        return ("Las horas en plataforma suman todo el pedagogical_time: la pestaña «VTD10_student_progress_detail» "
                "no trae component_category o is_completed, así que no se puede limitar a recursos completados "
                "(regla de Looker Studio). Agrega esas dos columnas al Sheet.")
    return ("Las horas en plataforma se están calculando con course_time_view porque la pestaña "
            "«VTD10_student_progress_detail» del Sheet del SIS no trae la columna pedagogical_time. Agrégala para "
            "usar Horas_Plataforma_Acreditadas.")


def _esquema_sis() -> str:
    import hashlib
    from tcf10 import sis_sheet
    return hashlib.md5(repr((sis_sheet.COLUMNAS, sis_sheet.COL_PEDAGOGICO, sis_sheet.VERSION, fuente_sis(),
                             _cfg().get("sis_dataset"))).encode()).hexdigest()[:8]


@st.cache_data(ttl=TTL, show_spinner="Cargando datos…")
def _sis_sheet(esquema: str = "") -> dict[str, pd.DataFrame]:
    if fuente_sis() == "bq":
        return _sis_bigquery()
    import gspread
    from gspread.utils import DateTimeOption, ValueRenderOption
    from tcf10 import sis_sheet
    gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    try:
        libro = gc.open_by_key(_cfg()["sis_sheet_id"])
    except gspread.exceptions.APIError as e:
        raise ErrorConfiguracion(
            f"No se pudo abrir el Sheet del SIS ({e.response.status_code}). Compártelo como Lector con "
            f"{st.secrets['gcp_service_account'].get('client_email', 'la cuenta de servicio')}.") from e
    por_plano = {_plano(w.title): w for w in libro.worksheets()}
    crudas = {}
    titulos = dict(sis_sheet.PESTANAS)
    titulos["prog_est"] = next((t for t in sis_sheet.PESTANA_EST if _plano(t) in por_plano), sis_sheet.PESTANA_EST[0])
    diag = {"est_pestana": "", "est_tipo": "", "est_filas": 0, "est_error": "",
            "pestanas": " · ".join(w.title for w in libro.worksheets())}
    for clave, titulo in titulos.items():
        ws = por_plano.get(_plano(titulo))
        if ws is None:
            continue
        if clave == "prog_est":
            diag["est_pestana"] = ws.title
            diag["est_tipo"] = str(getattr(ws, "_properties", {}).get("sheetType", ""))
        try:
            v = ws.get_all_values(value_render_option=ValueRenderOption.unformatted,
                                  date_time_render_option=DateTimeOption.formatted_string)
        except Exception as e:
            if clave != "prog_est":
                raise
            diag["est_error"] = f"{type(e).__name__}: {str(e)[:200]}"
            continue
        if clave == "prog_est":
            diag["est_filas"] = max(0, len(v) - 1)
        if v:
            ancho = len(v[0])
            crudas[clave] = pd.DataFrame([(f + [""] * ancho)[:ancho] for f in v[1:]],
                                         columns=[str(c).strip() for c in v[0]])
    try:
        t = sis_sheet.preparar(crudas)
        for k, val in diag.items():
            t["meta"][k] = val
        t["meta"]["est_ids"] = int(t["prog_est"]["id_sis"].nunique()) if len(t["prog_est"]) else 0
        return t
    except sis_sheet.FaltaEstructura as e:
        raise ErrorConfiguracion(f"{e} Pestañas encontradas: {', '.join(w.title for w in libro.worksheets())}.") from e


def modo_demo() -> bool:
    return modo() == "demo"


def _credenciales(scopes: list[str], seccion: str = "gcp_service_account"):
    from google.oauth2.service_account import Credentials
    return Credentials.from_service_account_info(dict(st.secrets[seccion]), scopes=scopes)


def _seccion_bq() -> str:
    try:
        return "gcp_service_account_bq" if "gcp_service_account_bq" in st.secrets else "gcp_service_account"
    except Exception:
        return "gcp_service_account"


@st.cache_data(ttl=TTL, show_spinner="Cargando datos…")
def _leer_sheet(pestana: str) -> pd.DataFrame:
    import gspread
    gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    libro = gc.open_by_key(_cfg()["sheet_id"])
    disponibles = [w.title for w in libro.worksheets()]
    hoja = next((t for t in disponibles if _plano(t) == _plano(pestana)), None)
    if hoja is None:
        raise ErrorConfiguracion(
            f"El Google Sheet no tiene la pestaña «{pestana}». Pestañas encontradas: "
            f"{', '.join(disponibles) or '(ninguna)'}. Renombra la pestaña o define "
            f"`pestana_beneficiarios` / `pestana_cohortes` en `[tcf10]` de los Secrets. "
            f"Si el Sheet aún no está listo, quita `sheet_id` y la app usa la base del SIS.")
    valores = libro.worksheet(hoja).get_all_values()
    return pd.DataFrame(valores[1:], columns=valores[0]) if valores else pd.DataFrame()


@st.cache_data(ttl=TTL, show_spinner="Cargando datos…")
def _formalizacion_cruda() -> pd.DataFrame:
    import gspread
    from tcf10 import base_atenea
    cfg = _cfg()
    gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    try:
        libro = gc.open_by_key(cfg["sheet_id"])
    except gspread.exceptions.APIError as e:
        raise ErrorConfiguracion(
            f"No se pudo abrir la base de Formalización ({e.response.status_code}). Compártela como Lector con "
            f"{st.secrets['gcp_service_account'].get('client_email', 'la cuenta de servicio')}.") from e
    hojas = libro.worksheets()
    pedida = cfg.get("pestana_beneficiarios")
    ws = (next((w for w in hojas if _plano(w.title) == _plano(pedida)), None) if pedida else
          next((w for w in hojas if "formalizacion" in _plano(w.title)), None))
    if ws is None:
        raise ErrorConfiguracion(f"No encontré la pestaña de la base ({pedida or 'Formalización TCF10'}). "
                                 f"Pestañas: {', '.join(w.title for w in hojas)}.")
    valores = ws.get_all_values()
    if not base_atenea.es_formalizacion(valores):
        raise ErrorConfiguracion(f"La pestaña «{ws.title}» no tiene la columna NUMERO_DOCUMENTO.")
    return base_atenea.a_dataframe(valores)


@st.cache_data(ttl=TTL, show_spinner="Cargando datos…")
def _base_formalizacion(version: str = "") -> pd.DataFrame:
    from tcf10 import base_atenea
    crudo = _formalizacion_cruda()
    t = _sis_sheet(_esquema_sis())
    mapa = dict(zip(t["docs"]["huella"], t["docs"]["id_sis"].astype(int)))
    try:
        return base_atenea.limpiar(crudo, mapa)
    except ValueError as e:
        raise ErrorConfiguracion(str(e)) from e


@st.cache_data(ttl=TTL, show_spinner="Cargando asignación docente…")
def _asignacion() -> tuple[pd.DataFrame, str]:
    import gspread
    from tcf10 import base_atenea
    cfg = _cfg()
    pestana = cfg.get("asignacion_pestana", "Base de estudiantes")
    try:
        sid = ajustes.valor("TCF10_ASIGNACION_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
        ws = next(w for w in gc.open_by_key(sid).worksheets() if _plano(w.title) == _plano(pestana))
        return base_atenea.asignacion(ws.get_all_values()), ""
    except ajustes.FaltaAjuste as e:
        return pd.DataFrame(), f"{e} Mientras tanto, programa y nivel salen de Formalización y el grupo del SIS."
    except StopIteration:
        return pd.DataFrame(), f"No encontré la pestaña «{pestana}» en Asignación docente."
    except Exception as e:
        correo = dict(st.secrets.get("gcp_service_account", {})).get("client_email", "la cuenta de servicio")
        return pd.DataFrame(), (f"No se pudo leer Asignación docente ({type(e).__name__}). Compártela como Lector "
                                f"con {correo}. Mientras tanto, programa y nivel salen de Formalización y el grupo "
                                "del SIS.")


@st.cache_data(ttl=TTL, show_spinner="Cargando seguimiento interno…")
def _seguimiento() -> tuple[pd.DataFrame, str]:
    import gspread
    from tcf10 import seguimiento
    cfg = _cfg()
    pestana = cfg.get("seguimiento_pestana", seguimiento.PESTANA)
    try:
        sid = ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
        libro = gc.open_by_key(sid)
        ws = next(w for w in libro.worksheets() if _plano(w.title) == _plano(pestana))
        valores = ws.get_all_values()
        _fechas_sin_formato(ws, valores, seguimiento.columna(valores, "seg_fecha"))
        return seguimiento.leer(valores, enlaces_columna(libro, ws, seguimiento.fila_encabezado(valores),
                                                         seguimiento.columna(valores, "seg_coherencia"))), ""
    except ajustes.FaltaAjuste as e:
        return pd.DataFrame(), (f"{e} Mientras tanto, «Abandono de Formación» usa la regla anterior (Desistido en "
                                "Formalización o grupo cerrado sin horas).")
    except StopIteration:
        return pd.DataFrame(), f"No encontré la pestaña «{pestana}» en el seguimiento general interno."
    except seguimiento.FaltaEstructura as e:
        return pd.DataFrame(), str(e)
    except Exception as e:
        correo = dict(st.secrets.get("gcp_service_account", {})).get("client_email", "la cuenta de servicio")
        return pd.DataFrame(), (f"No se pudo leer el seguimiento general interno ({type(e).__name__}). Compártelo como "
                                f"Lector con {correo}. Mientras tanto, «Abandono de Formación» usa la regla anterior "
                                "(Desistido en Formalización o grupo cerrado sin horas).")


@st.cache_data(ttl=TTL, show_spinner="Cargando incentivos…")
def _incentivos() -> tuple[pd.DataFrame, str]:
    import gspread
    from tcf10 import incentivos, seguimiento
    pestana = _cfg().get("incentivos_pestana") or incentivos.PESTANA
    try:
        sid = ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
        ws = next(w for w in gc.open_by_key(sid).worksheets() if _plano(w.title) == _plano(pestana))
        return incentivos.leer(ws.get_all_values()), ""
    except ajustes.FaltaAjuste as e:
        return pd.DataFrame(), str(e)
    except StopIteration:
        return pd.DataFrame(), (f"Aún no existe la pestaña «{pestana}» en el seguimiento general interno. Créala con "
                                "los encabezados: " + " | ".join(incentivos.ENCABEZADOS_SUGERIDOS) + ".")
    except seguimiento.FaltaEstructura as e:
        return pd.DataFrame(), str(e)
    except Exception as e:
        return pd.DataFrame(), f"No se pudo leer la pestaña de incentivos ({type(e).__name__}: {e})."


@st.cache_data(ttl=TTL, show_spinner="Cargando análisis de los reportes…")
def _analisis() -> tuple[pd.DataFrame, str]:
    import gspread
    from tcf10 import analisis, seguimiento
    pestana = _cfg().get("analisis_pestana") or analisis.PESTANA
    try:
        sid = ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
        ws = next(w for w in gc.open_by_key(sid).worksheets() if _plano(w.title) == _plano(pestana))
        return analisis.leer(ws.get_all_values()), ""
    except ajustes.FaltaAjuste as e:
        return pd.DataFrame(), str(e)
    except StopIteration:
        return pd.DataFrame(), (f"Aún no existe la pestaña «{pestana}» en el seguimiento interno. Créala con los "
                                "encabezados: " + " | ".join(analisis.ENCABEZADOS) + ".")
    except seguimiento.FaltaEstructura as e:
        return pd.DataFrame(), str(e)
    except Exception as e:
        return pd.DataFrame(), f"No se pudo leer la pestaña de análisis ({type(e).__name__})."


def _pestana_envios():
    import gspread
    from tcf10 import envios
    pestana = ajustes.valor("TCF10_ENVIOS_PESTANA") or envios.PESTANA
    sid = ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
    libro = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets"])).open_by_key(sid)
    try:
        return next(w for w in libro.worksheets() if _plano(w.title) == _plano(pestana))
    except StopIteration:
        ws = libro.add_worksheet(pestana, rows=1000, cols=len(envios.ENCABEZADOS))
        ws.update(range_name="A1", values=[envios.ENCABEZADOS])
        return ws


@st.cache_data(ttl=120, show_spinner="Leyendo envíos a ATENEA…")
def _envios() -> tuple[pd.DataFrame, str]:
    import gspread
    from tcf10 import envios
    pestana = ajustes.valor("TCF10_ENVIOS_PESTANA") or envios.PESTANA
    try:
        sid = ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
        ws = next(w for w in gc.open_by_key(sid).worksheets() if _plano(w.title) == _plano(pestana))
        return envios.leer(ws.get_all_values()), ""
    except StopIteration:
        return envios.leer([]), ""
    except ajustes.FaltaAjuste as e:
        return envios.leer([]), str(e)
    except Exception as e:
        return envios.leer([]), f"No se pudo leer la pestaña «{pestana}» ({type(e).__name__})."


def envios_atenea() -> tuple[pd.DataFrame, str]:
    from tcf10 import envios
    if modo_demo():
        return envios.leer([]), ""
    return _envios()


def registrar_envios(filas: list[list[str]]) -> None:
    if not filas:
        return
    try:
        _pestana_envios().append_rows(filas, value_input_option="RAW", table_range="A1")
    except ajustes.FaltaAjuste:
        raise
    except Exception as e:
        correo = dict(st.secrets.get("gcp_service_account", {})).get("client_email", "la cuenta de servicio")
        raise ErrorConfiguracion(f"No se pudo registrar el envío en el seguimiento interno ({type(e).__name__}). "
                                 f"La cuenta {correo} necesita permiso de Editor en ese archivo.") from e
    finally:
        _envios.clear()


def analisis_reportes() -> tuple[pd.DataFrame, str]:
    if modo() != "completo":
        return pd.DataFrame(), ""
    try:
        return _analisis()
    except Exception as e:
        return pd.DataFrame(), f"No se pudo leer la pestaña de análisis ({type(e).__name__})."


def seguimiento_actual() -> tuple[pd.DataFrame, str]:
    if modo() != "completo":
        return pd.DataFrame(), ""
    try:
        return _seguimiento()
    except Exception as e:
        return pd.DataFrame(), f"No se pudo leer el seguimiento interno ({type(e).__name__})."


@st.cache_data(ttl=TTL, show_spinner="Reconstruyendo fechas de aprobación…")
def fechas_aprobacion(ids: tuple[int, ...]) -> pd.DataFrame:
    if modo_demo():
        return pd.DataFrame(columns=["id_sis", "fecha"])
    from tcf10 import sis_sheet
    from tcf10 import config as C
    return sis_sheet.fechas_aprobacion(_sis_sheet(_esquema_sis()), ids, _horas_por_sesion(), C.HORAS_SINCRONICAS,
                                       C.HORAS_ASINCRONICAS, C.HORAS_CULMINACION)


def actividad(ids: tuple[int, ...]) -> pd.DataFrame:
    if modo_demo():
        return pd.DataFrame(columns=["fecha", "id_sis", "tipo"])
    t = _sis_sheet(_esquema_sis())
    ids_s = set(int(i) for i in ids)
    partes = []
    if "login" in t and len(t["login"]):
        lg = t["login"][t["login"]["id_sis"].isin(ids_s)]
        partes.append(pd.DataFrame({"fecha": lg["log_date"], "id_sis": lg["id_sis"], "tipo": "ingreso"}))
    if "prog_det" in t and len(t["prog_det"]):
        pd_ = t["prog_det"][t["prog_det"]["id_sis"].isin(ids_s)]
        partes.append(pd.DataFrame({"fecha": pd_["completed_date"], "id_sis": pd_["id_sis"], "tipo": "consumo"}))
    if "asis_det" in t and len(t["asis_det"]):
        ad = t["asis_det"][t["asis_det"]["id_sis"].isin(ids_s) & (t["asis_det"]["attended"] > 0)]
        partes.append(pd.DataFrame({"fecha": ad["session_date"], "id_sis": ad["id_sis"], "tipo": "asistencia"}))
    if not partes:
        return pd.DataFrame(columns=["fecha", "id_sis", "tipo"])
    out = pd.concat(partes, ignore_index=True)
    out["fecha"] = pd.to_datetime(out["fecha"], errors="coerce").dt.normalize()
    return out.dropna(subset=["fecha"]).drop_duplicates()


def incentivos() -> tuple[pd.DataFrame, str]:
    if modo() != "completo":
        return pd.DataFrame(), ""
    try:
        return _incentivos()
    except Exception as e:
        return pd.DataFrame(), f"No se pudo leer la pestaña de incentivos ({type(e).__name__})."


def _fechas_sin_formato(ws, valores: list[list], col: int | None) -> None:
    if col is None:
        return
    from gspread.utils import ValueRenderOption
    try:
        crudos = ws.col_values(col + 1, value_render_option=ValueRenderOption.unformatted)
    except Exception:
        return
    for i, v in enumerate(crudos):
        if i < len(valores) and isinstance(v, (int, float)) and col < len(valores[i]):
            valores[i][col] = str(v)


def enlaces_columna(libro, ws, fila_encabezado: int | None, col: int | None) -> dict[int, list[str]]:
    if fila_encabezado is None or col is None:
        return {}
    from gspread.utils import rowcol_to_a1
    letra = "".join(ch for ch in rowcol_to_a1(1, col + 1) if ch.isalpha())
    rango = f"'{ws.title}'!{letra}{fila_encabezado + 2}:{letra}"
    meta = libro.fetch_sheet_metadata(params={
        "includeGridData": "true", "ranges": rango,
        "fields": "sheets(data(startRow,rowData(values(hyperlink,formattedValue,"
                  "textFormatRuns(format(link(uri))),chipRuns(chip(richLinkProperties(uri)))))))"})
    from tcf10.seguimiento import urls
    out: dict[int, list[str]] = {}
    for hoja in meta.get("sheets", []):
        for bloque in hoja.get("data", []):
            inicio = int(bloque.get("startRow", fila_encabezado + 1))
            for k, fila in enumerate(bloque.get("rowData", [])):
                celda = (fila.get("values") or [{}])[0]
                lista = [celda.get("hyperlink")]
                lista += [r.get("format", {}).get("link", {}).get("uri") for r in celda.get("textFormatRuns", [])]
                lista += [r.get("chip", {}).get("richLinkProperties", {}).get("uri") for r in celda.get("chipRuns", [])]
                lista += urls(celda.get("formattedValue"))
                lista = list(dict.fromkeys(u for u in lista if u))
                if lista:
                    out[inicio + k] = lista
    return out


def aviso_seguimiento() -> str:
    if modo() != "completo":
        return ""
    try:
        return _seguimiento()[1]
    except Exception:
        return ""


def aviso_asignacion() -> str:
    if modo() != "completo":
        return ""
    try:
        return _asignacion()[1]
    except Exception:
        return ""


def _cliente_bq():
    from google.cloud import bigquery
    creds = _credenciales(["https://www.googleapis.com/auth/bigquery"], _seccion_bq())
    return bigquery.Client(credentials=creds, project=_cfg().get("bq_project") or creds.project_id)


VISTAS_CRUDAS = [
    "VTD10_student_attendance_detail",
    "VTD10_student_attendance_per_group_summary",
    "VTD10_student_basic_info",
    "VTD10_student_login_activity",
    "VTD10_student_progress_course",
    "VTD10_student_progress_detail",
    "VTD10_student_progress_per_course_summary",
]


def dataset_crudo() -> str:
    return ajustes.valor("TCF10_SIS_DATASET_VISTAS", obligatorio=True)


def zip_vistas_crudas(leeme: str = "", avance=None) -> tuple[bytes, dict[str, int]]:
    import csv
    import io
    import zipfile
    dataset = _cfg().get("sis_dataset") or dataset_crudo()
    cliente = _cliente_bq()
    filas: dict[str, int] = {}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if leeme:
            zf.writestr("LEEME.txt", leeme)
        for i, vista in enumerate(VISTAS_CRUDAS, start=1):
            if avance:
                avance(i, vista)
            try:
                resultado = cliente.query(f"SELECT * FROM `{dataset}.{vista}`").result(page_size=50_000)
            except Exception as e:
                raise ErrorConfiguracion(f"No se pudo leer {dataset}.{vista}: {getattr(e, 'message', None) or e}") from e
            n = 0
            with zf.open(f"{vista}.csv", "w") as destino:
                texto = io.TextIOWrapper(destino, encoding="utf-8-sig", newline="")
                w = csv.writer(texto)
                w.writerow([c.name for c in resultado.schema])
                for fila in resultado:
                    w.writerow(["" if v is None else v for v in fila.values()])
                    n += 1
                texto.flush()
                texto.detach()
            filas[vista] = n
    return buf.getvalue(), filas


def _consulta(cliente, sql: str, nombre: str) -> pd.DataFrame:
    try:
        return cliente.query(sql).to_dataframe(create_bqstorage_client=False)
    except Exception as e:
        codigo = getattr(e, "code", None)
        ds = _cfg().get("sis_dataset", "")
        pista = {
            403: f"La cuenta de servicio de [{_seccion_bq()}] no tiene permiso. Necesita «BigQuery Job User» en el proyecto "
                 f"«{cliente.project}» y «BigQuery Data Viewer» sobre el dataset «{ds}».",
            404: f"No se encontró la vista o el dataset. Revisa `sis_dataset` en los Secrets (hoy: «{ds}»).",
            400: "La consulta tiene un error (columna o tipo de dato distinto al esperado en la vista).",
        }.get(codigo, "Error al consultar BigQuery.")
        detalle = getattr(e, "message", None) or str(e)
        raise ErrorConfiguracion(f"{pista}\n\nConsulta: {nombre} · Código: {codigo}\n\n"
                                 f"Detalle de BigQuery: {detalle[:600]}") from e


def _como_texto(df: pd.DataFrame) -> pd.DataFrame:
    out = {}
    for c in df.columns:
        col = df[c]
        vacio = col.isna()
        out[c] = col.astype(object).where(vacio, col.astype(str)).where(~vacio, "")
    return pd.DataFrame(out, index=df.index)


EXTRAS_BQ = {"asis_det": ["student_doc", "session_start_date"], "asis_res": ["student_doc"],
             "prog_cur": ["student_doc"],
             "prog_det": ["student_doc", "component_name", "component_category", "is_completed", "pedagogical_time"]}

SQL_POR_ESTUDIANTE = """
SELECT
  incremental,
  ROUND(SUM(IF(LOWER(TRIM(CAST(component_category AS STRING))) = 'resource'
               AND LOWER(CAST(is_completed AS STRING)) IN ('true', '1'),
               SAFE_CAST(pedagogical_time AS FLOAT64), 0)) / 3600, 4)            AS horas_plataforma_acreditadas,
  MAX(completed_date)                                                           AS ultima_fecha_completada,
  ARRAY_AGG(IF(completed_date IS NULL, NULL, STRUCT(lesson_name, course_name))
            IGNORE NULLS ORDER BY completed_date DESC LIMIT 1)[SAFE_OFFSET(0)].lesson_name AS ultima_leccion,
  ARRAY_AGG(IF(completed_date IS NULL, NULL, STRUCT(lesson_name, course_name))
            IGNORE NULLS ORDER BY completed_date DESC LIMIT 1)[SAFE_OFFSET(0)].course_name AS ultimo_curso,
  MAX(last_updated_statistics)                                                  AS last_updated_statistics
FROM `{ds}.VTD10_student_progress_detail`
WHERE SAFE_CAST(incremental AS INT64) NOT IN ({excl})
  AND {medible}
GROUP BY incremental
"""


SQL_FEEDBACK = """
SELECT
  incremental,
  TRIM(component_name)                                                          AS feedback,
  LOGICAL_OR(LOWER(CAST(is_completed AS STRING)) IN ('true', '1'))              AS completado,
  MIN(IF(LOWER(CAST(is_completed AS STRING)) IN ('true', '1'), completed_date, NULL)) AS fecha
FROM `{ds}.VTD10_student_progress_detail`
WHERE SAFE_CAST(incremental AS INT64) NOT IN ({excl})
  AND {medible}
  AND TRIM(component_name) IN ({nombres})
GROUP BY incremental, feedback
"""


GRUPO_ASIGNACION = ("group_name", "group_start_date", "group_end_date")


def sql_vista(clave: str, vista: str, cols: list[str], disponibles: set, ds: str, excl: str,
              eliminados: str | None) -> str:
    from tcf10 import config as C
    idc = "user_incremental" if clave == "basica" else "incremental"
    filtro = [f"SAFE_CAST(v.{idc} AS INT64) NOT IN ({excl})"]
    if clave in ("prog_det", "prog_cur") and "course_name" in disponibles:
        filtro.append(C.sql_curso_medible("v.course_name"))
    if clave == "prog_det":
        filtro.append("(v.completed_date IS NOT NULL OR LOWER(CAST(v.is_completed AS STRING)) IN ('true', '1'))"
                      if "is_completed" in disponibles else "v.completed_date IS NOT NULL")
    usa_eliminados = bool(eliminados) and "group_id" in disponibles and clave in ("asis_det", "asis_res", "prog_cur")
    if clave in ("asis_det", "asis_res"):
        if "group_name" in disponibles:
            filtro.append(f"NOT REGEXP_CONTAINS(COALESCE(CAST(v.group_name AS STRING), ''), "
                          f"r'(?i){C.patron_grupos_excluidos().replace(chr(39), '')}')")
        if usa_eliminados:
            filtro.append("e.id IS NULL")
    sel = []
    for c in dict.fromkeys(cols):
        if usa_eliminados and clave == "prog_cur" and c in GRUPO_ASIGNACION:
            sel.append(f"IF(e.id IS NULL, v.`{c}`, NULL) AS `{c}`")
            if c != "group_name":
                sel.append(f"IF(e.id IS NOT NULL, v.`{c}`, NULL) AS `{c}_eliminado`")
        else:
            sel.append(f"v.`{c}`")
    union = (f" LEFT JOIN {eliminados} AS e ON CAST(v.group_id AS STRING) = e.id" if usa_eliminados else "")
    return f"SELECT {', '.join(sel)} FROM `{ds}.{vista}` AS v{union} WHERE {' AND '.join(filtro)}"


def fechas_grupo_eliminado() -> pd.DataFrame:
    from tcf10 import sis_sheet
    if modo_demo():
        return pd.DataFrame(columns=["id_sis", "inicio", "fin"])
    return sis_sheet.fechas_grupo_eliminado(_sis_sheet(_esquema_sis()))


def _grupos_eliminados(cliente) -> str | None:
    try:
        from tcf10 import contacto
        crudo = contacto.datasets()["ds_sis"]
        cliente.query(f"SELECT 1 FROM `{crudo}.ETD100100_structure` LIMIT 1").result()
    except Exception:
        return None
    return (f"(SELECT DISTINCT CAST(_ID AS STRING) AS id FROM `{crudo}.ETD100100_structure` "
            "WHERE DELETED IS NOT FALSE AND _ID IS NOT NULL)")


def _sis_bigquery() -> dict[str, pd.DataFrame]:
    from tcf10 import config as C
    from tcf10 import sis_sheet
    ds = _cfg()["sis_dataset"].strip().strip("`")
    excl = ", ".join(str(int(x)) for x in C.USUARIOS_PRUEBA) or "-1"
    cliente = _cliente_bq()
    vistas = list(sis_sheet.PESTANAS.values())
    proyecto, dataset = ds.split(".", 1) if "." in ds else (cliente.project, ds)
    info = _consulta(cliente, f"SELECT table_name, column_name FROM `{proyecto}.{dataset}`.INFORMATION_SCHEMA.COLUMNS "
                              f"WHERE table_name IN ({', '.join(repr(v) for v in vistas)})", "columnas de las vistas")
    disponibles = info.groupby("table_name")["column_name"].apply(set).to_dict()
    consultas = {}
    eliminados = _grupos_eliminados(cliente)
    for clave, vista in sis_sheet.PESTANAS.items():
        if vista not in disponibles:
            continue
        cols = [c for c in sis_sheet.COLUMNAS[clave] + EXTRAS_BQ.get(clave, []) if c in disponibles[vista]]
        consultas[clave] = (sql_vista(clave, vista, cols, disponibles[vista], ds, excl, eliminados), vista)
    if "VTD10_student_progress_detail" in disponibles:
        consultas["prog_est"] = (SQL_POR_ESTUDIANTE.format(ds=ds, excl=excl, medible=C.sql_curso_medible()),
                                 "horas de plataforma por estudiante")
        if {"component_name", "is_completed"} <= disponibles["VTD10_student_progress_detail"]:
            nombres = ", ".join(f"'Feedback {i}'" for i in range(1, C.FEEDBACKS_TOTAL + 1))
            consultas["feedback"] = (SQL_FEEDBACK.format(ds=ds, excl=excl, nombres=nombres,
                                                         medible=C.sql_curso_medible()), "feedbacks por estudiante")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=len(consultas) or 1) as ex:
        futuros = {clave: ex.submit(_consulta, cliente, sql, nombre) for clave, (sql, nombre) in consultas.items()}
        crudas = {clave: _como_texto(f.result()) for clave, f in futuros.items()}
    try:
        t = sis_sheet.preparar(crudas)
    except sis_sheet.FaltaEstructura as e:
        raise ErrorConfiguracion(f"{e} Vistas encontradas en {ds}: {', '.join(sorted(disponibles)) or '(ninguna)'}.") from e
    t["feedback"] = sis_sheet.feedbacks(crudas.get("feedback"))
    t["meta"]["est_pestana"] = "BigQuery"
    t["meta"]["est_ids"] = int(t["prog_est"]["id_sis"].nunique()) if len(t["prog_est"]) else 0
    t["meta"]["grupos_eliminados"] = "filtrados" if eliminados else "sin acceso a DSTD_SIS (no se filtran)"
    return t


def agrupar_cohortes(inicios: pd.Series) -> pd.Series:
    from tcf10 import config as C
    meses = "ene feb mar abr may jun jul ago sep oct nov dic".split()
    fechas = sorted(pd.to_datetime(inicios.dropna().unique()))
    bloques, actual = [], []
    for f in fechas:
        if actual and (f - actual[-1]).days > C.COHORTE_SEPARACION_DIAS:
            bloques.append(actual); actual = []
        actual.append(f)
    if actual:
        bloques.append(actual)
    nombre = {}
    for i, b in enumerate(bloques, start=1):
        a, z = b[0], b[-1]
        if a == z:
            rango = f"{a.day} {meses[a.month - 1]} {a.year}"
        elif a.month == z.month:
            rango = f"{a.day}–{z.day} {meses[a.month - 1]} {a.year}"
        else:
            rango = f"{a.day} {meses[a.month - 1]} – {z.day} {meses[z.month - 1]} {z.year}"
        for f in b:
            nombre[f] = f"Cohorte {i} · {rango}"
    return pd.to_datetime(inicios).map(nombre).fillna("Sin grupo con fecha")


def base_desde_sis(crudo: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = crudo.copy()
    df["id_sis"] = pd.to_numeric(df["id_sis"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["id_sis"]).drop_duplicates("id_sis")
    for c in ("fecha_inicio", "fecha_fin"):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    df["cohorte"] = agrupar_cohortes(df["fecha_inicio"])
    cohortes = (df.groupby("cohorte", as_index=False)
                  .agg(fecha_inicio=("fecha_inicio", "min"), fecha_fin=("fecha_fin", "max"))
                  .sort_values("fecha_inicio", na_position="last"))
    benef = pd.DataFrame({
        "id_sis": df["id_sis"], "documento": None, "nombre": df["iniciales"].fillna(""),
        "cohorte": df["cohorte"], "poblacion": "Sin dato",
        "perfil": df["perfil"].fillna("Sin dato"), "nivel": df["nivel"].fillna("Sin dato"),
        "grupo": df["grupo"].fillna("Sin dato"), "docente": "Sin dato", "gestor": "Sin dato",
        "franja": "Sin dato", "enrolado": True, "estado": "Activo", "lab_inicio": "",
        "certificado": None, "formal_t3": None, "fuente": "sis",
        "fi_grupo": df["fecha_inicio"], "ff_grupo": df["fecha_fin"],
    })
    benef["certificado"] = pd.Series([None] * len(benef), index=benef.index, dtype=object)
    benef["formal_t3"] = pd.Series([None] * len(benef), index=benef.index, dtype=object)
    return benef.reset_index(drop=True), cohortes.reset_index(drop=True)


def _con_caracterizacion(benef: pd.DataFrame, demo: bool = False) -> pd.DataFrame:
    from tcf10 import config as C
    import numpy as np
    b = benef.copy()
    rng = np.random.default_rng(10)
    sinteticos = {
        "sexo": (["Mujer", "Hombre"], [.67, .33]),
        "estrato": (["Estrato 1", "Estrato 2", "Estrato 3", "Estrato 4", "Sin estrato", C.SIN_INFO],
                    [.23, .51, .125, .005, .08, .05]),
        "nivel_educativo": (["Basica secundaria y media", "Tecnico", "Tecnologico", "Universitaria completa",
                             "Universitario incompleto", "Basica primaria", "Ninguno"],
                            [.87, .07, .03, .013, .008, .005, .004]),
        "discapacidad": (["No", "Sí"], [.953, .047]),
    }
    for c in C.CARACTERIZACION:
        if c in b:
            b[c] = b[c].fillna(C.SIN_INFO)
            continue
        if demo and c in sinteticos:
            valores, p = sinteticos[c]
            b[c] = rng.choice(valores, size=len(b), p=p)
        elif demo and c == "tipo_discapacidad":
            b[c] = np.where(b["discapacidad"].eq("Sí"), rng.choice(
                ["Multiple", "Intelectual", "Fisica", "Psicosocial", "Auditiva", "Visual"], size=len(b)), "No aplica")
        else:
            b[c] = C.SIN_INFO
    return b


def cargar(corte: pd.Timestamp | None = None,
           desde: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, bool]:
    m = modo()
    if m == "demo":
        _exigir_demo_permitido()
        benef = limpiar_beneficiarios(pd.read_csv(DEMO / "beneficiarios.csv", dtype=str))
        avance = limpiar_avance(pd.read_csv(DEMO / "avance.csv"))
        cohortes = limpiar_cohortes(pd.read_csv(DEMO / "cohortes.csv", dtype=str))
        return _con_caracterizacion(benef, demo=True), avance, cohortes, True
    cfg = _cfg()
    from tcf10 import sis_sheet
    if m == "sis":
        benef, cohortes = base_desde_sis(sis_sheet.base(_sis_sheet(_esquema_sis())))
    elif cfg.get("sheet_id"):
        from tcf10 import base_atenea
        benef, cohortes = base_atenea.calendario(_base_formalizacion(getattr(base_atenea, "VERSION_BASE", "")), sis_sheet.base(_sis_sheet(_esquema_sis())))
        franjas = _sis_sheet(_esquema_sis()).get("franjas")
        if franjas is not None and len(franjas):
            mapa = franjas.set_index("grupo")["franja"]
            benef["franja"] = benef["grupo"].map(mapa).fillna(benef["franja"])
        from tcf10 import config as C
        benef = base_atenea.aplicar_asignacion(benef, _asignacion()[0], C.etiqueta_franja)
    else:
        benef = limpiar_beneficiarios(_leer_sheet(cfg.get("pestana_beneficiarios", "BENEFICIARIOS")))
        cohortes = limpiar_cohortes(_leer_sheet(cfg.get("pestana_cohortes", "COHORTES")))
    ids = tuple(int(x) for x in benef["id_sis"].dropna().unique() if int(x) > 0)
    avance = limpiar_avance(sis_sheet.avance(_sis_sheet(_esquema_sis()), ids, _horas_por_sesion(),
                                             float(cfg.get("divisor_time_view", 3600)), corte=corte,
                                             desde=desde))
    benef = _completar_grupo(benef, avance)
    if m == "completo":
        seg = _seguimiento()[0]
        if len(seg):
            from tcf10 import seguimiento
            benef = seguimiento.unir(benef, seguimiento.a_la_fecha(seg, corte) if corte is not None else seg)
    if corte is not None and "fecha_desistimiento" in benef:
        despues = benef["estado"].eq("Retirado") & (benef["fecha_desistimiento"] > pd.Timestamp(corte))
        benef.loc[despues, "estado"] = "Enrolado"
    if fuente_sis() == "bq":
        benef = _con_certificacion(benef, corte)
    return _con_caracterizacion(benef), avance, cohortes, False


@st.cache_data(ttl=TTL, show_spinner="Leyendo llamadas y mensajes del SIS…")
def _contacto_bq(corte: pd.Timestamp, ids: tuple[int, ...], version: str = "") -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    from tcf10 import contacto as K
    ll = K.leer_llamadas(corte)
    ms = K.leer_mensajes(ids, corte)
    return ll, ms, {"columnas_lead": ll.attrs.get("columnas_lead", {})}


def _contacto_demo(ids: tuple[int, ...], corte: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    import numpy as np
    rng = np.random.default_rng(7)
    ids = list(ids)[:800]
    n = len(ids) * 2
    fechas = pd.Timestamp(corte) - pd.to_timedelta(rng.integers(0, 40 * 24 * 60, n), unit="min")
    dur = np.where(rng.random(n) < .55, rng.integers(20, 900, n), 0)
    ll = pd.DataFrame({"id": [f"c{i}" for i in range(n)], "fecha": fechas, "sistema": rng.choice(["sis", "crm"], n, p=[.8, .2]),
                       "direccion": "Saliente (el equipo llamó)", "estado": "ended", "extension": "8132",
                       "duracion_s": dur, "agente": rng.choice(["Gestor Demo 1", "Gestor Demo 2"], n),
                       "id_sis": rng.choice(ids, n) if ids else [], "lead_doc": None, "lead_correo": None, "lead_tel": None,
                       "tel_marcado": None, "tel_origen": None, "lead_nombre": None, "lead_estado": None, "modulo": "demo"})
    m = len(ids) * 3
    emisor = rng.choice(ids, m) if ids else []
    ms = pd.DataFrame({"id": [f"m{i}" for i in range(m)],
                       "fecha": pd.Timestamp(corte) - pd.to_timedelta(rng.integers(0, 40 * 24 * 60, m), unit="min"),
                       "tipo": "whatsapp", "sentido_dato": rng.choice(["inbound", "outbound", "outbound"], m),
                       "respuesta_twilio": None, "twilio_id": "SMdemo", "contenido": "Mensaje de demostración", "id_sis_emisor": emisor,
                       "id_sis_receptor": None, "emisor": "Participante", "receptor": "Gestor Demo 1",
                       "rol_emisor": "student", "rol_receptor": "gestor"})
    ms.loc[ms.index % 4 == 0, "respuesta_twilio"] = '"accepted"'
    ms.loc[ms.index % 4 == 0, "sentido_dato"] = "outbound"
    return ll, ms


def contacto(base: pd.DataFrame, corte: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    from tcf10 import contacto as K
    ids = tuple(sorted(int(x) for x in pd.to_numeric(base["id_sis"], errors="coerce").dropna().unique() if x > 0))
    corte = pd.Timestamp(corte).normalize()
    if modo_demo():
        ll, ms = _contacto_demo(ids, corte)
        aviso = "Llamadas y mensajes de demostración (sintéticos)."
    else:
        try:
            ll, ms, info = _contacto_bq(corte, ids, K.VERSION)
        except ajustes.FaltaAjuste as e:
            raise ErrorConfiguracion(str(e)) from e
        faltan = [k for k in ("doc", "correo", "tel") if k not in info["columnas_lead"]]
        aviso = ("Llamadas del CRM: no encontré en el lead la columna de " + ", ".join(
            {"doc": "documento", "correo": "correo", "tel": "teléfono"}[k] for k in faltan) + "; se asocian con las "
                 "demás.") if faltan else ""
    personas = base[["id_sis"] + [c for c in ("huella",) if c in base]].copy()
    try:
        c = contactos()
        llave = "huella" if "huella" in personas and "huella" in c else "id_sis"
        personas = personas.merge(c[[llave, "telefono", "correo"]].drop_duplicates(llave), on=llave, how="left")
    except Exception:
        pass
    ll = K.asociar_llamadas(K.preparar_llamadas(ll), personas)
    ll = ll[ll["id_sis"].isin(ids)]
    return ll.reset_index(drop=True), K.preparar_mensajes(ms, ids), aviso


@st.cache_data(ttl=TTL, show_spinner="Leyendo las líneas base de las cohortes…")
def _detalle_lineas(sheet_id: str) -> tuple[str, list[list]]:
    import gspread
    from tcf10 import icp
    gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    libro = gc.open_by_key(sheet_id)
    ws = next((w for w in libro.worksheets() if _plano(w.title) == _plano(icp.HOJA_DETALLE)), None)
    if ws is None:
        raise ErrorConfiguracion(f"«{libro.title}» no tiene la hoja «{icp.HOJA_DETALLE}».")
    return libro.title, ws.get_all_values()


def lineas_base() -> tuple[dict, dict, dict, list[str]]:
    from tcf10 import icp
    inicios = icp.inicios_desde_texto(ajustes.valor("TCF10_ICP_INICIOS"))
    tablas, origenes, avisos = {}, {}, []
    if modo_demo():
        return tablas, inicios, origenes, avisos
    try:
        ids = ajustes.lista("DB_FORMACION_IDS")
    except Exception:
        ids = []
    for n, sid in enumerate(ids, start=1):
        try:
            titulo, valores = _detalle_lineas(sid)
            t = icp.tabla_lineas(icp.leer_detalle(valores))
            if t.empty:
                raise ValueError("la hoja no trae filas válidas")
            tablas[n], origenes[n] = t, f"{icp.ORIGEN_DETALLE} · {titulo}"
        except Exception as e:
            avisos.append(f"Cohorte {n}: no pude leer «{icp.HOJA_DETALLE}» ({type(e).__name__}: {str(e)[:120]}); "
                          f"se usa la curva fija.")
    return tablas, inicios, origenes, avisos


@st.cache_data(ttl=min(TTL, 3600), show_spinner="Leyendo el registro de correos…")
def _correos_crudos(sheet_id: str, pestana: str) -> pd.DataFrame:
    import gspread
    from gspread.utils import ValueRenderOption
    from tcf10 import contacto as K
    gc = gspread.authorize(_credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly"]))
    libro = gc.open_by_key(sheet_id)
    ws = next((w for w in libro.worksheets() if _plano(w.title) == _plano(pestana)), None)
    if ws is None:
        raise ErrorConfiguracion(f"El registro de correos no tiene la pestaña «{pestana}».")
    return K.leer_correos(ws.get_all_values(value_render_option=ValueRenderOption.unformatted))


def _correos_demo(ids: tuple[int, ...], corte: pd.Timestamp) -> pd.DataFrame:
    import numpy as np
    from tcf10 import contacto as K
    rng = np.random.default_rng(11)
    ids = list(ids)[:600]
    n = len(ids)
    if not n:
        return pd.DataFrame(columns=K.COLS_CORREOS)
    clases = rng.choice([K.C_ENVIO, K.C_PARTICIPANTE, K.C_RESPUESTA, K.C_REBOTE], n, p=[.55, .2, .18, .07])
    return pd.DataFrame({"id_sis": pd.array(rng.choice(ids, n), dtype="Int64"),
                         "fecha": pd.Timestamp(corte) - pd.to_timedelta(rng.integers(0, 40 * 24 * 60, n), unit="min"),
                         "clase": clases, "asunto": "Correo de demostración", "quien": "Buzón del proyecto",
                         "message_id": [f"<demo{i}@correo>" for i in range(n)]})


def correos(base: pd.DataFrame, corte: pd.Timestamp) -> tuple[pd.DataFrame, str]:
    from tcf10 import contacto as K
    corte = pd.Timestamp(corte).normalize()
    ids = tuple(sorted(int(x) for x in pd.to_numeric(base["id_sis"], errors="coerce").dropna().unique() if x > 0))
    vacio = pd.DataFrame(columns=K.COLS_CORREOS)
    if modo_demo():
        co = _correos_demo(ids, corte)
        return co[co["fecha"].dt.normalize() <= corte].reset_index(drop=True), ""
    sid = ajustes.valor("TCF10_CORREOS_SHEET_ID")
    if not sid:
        return vacio, "Correos: sin configurar (TCF10_CORREOS_SHEET_ID)."
    try:
        crudo = _correos_crudos(sid, ajustes.valor("TCF10_CORREOS_PESTANA") or "CORREOS")
        personas = base[["id_sis"] + [c for c in ("huella",) if c in base]].copy()
        c = contactos()
        llave = "huella" if "huella" in personas and "huella" in c else "id_sis"
        personas = personas.merge(c[[llave, "correo"]].drop_duplicates(llave), on=llave, how="left")
    except Exception as e:
        return vacio, f"No se pudo leer el registro de correos ({type(e).__name__}: {str(e)[:120]})."
    co = K.correos_por_participante(crudo, personas)
    co = co[co["id_sis"].isin(ids) & (co["fecha"].dt.normalize() <= corte)].reset_index(drop=True)
    return co, ""


SQL_APROBADOS_SIS = """
WITH sincronico AS (
  SELECT SAFE_CAST(incremental AS INT64) AS id_sis, ANY_VALUE(CAST(student_doc AS STRING)) AS documento,
         SUM(attended_sessions) AS sesiones_asistidas
  FROM `{ds}.VTD10_student_attendance_per_group_summary` AS v{union} WHERE {grupos_ok} GROUP BY id_sis
),
asincronico AS (
  SELECT SAFE_CAST(incremental AS INT64) AS id_sis,
         SUM(IF(LOWER(TRIM(CAST(component_category AS STRING))) = 'resource'
                AND LOWER(CAST(is_completed AS STRING)) IN ('true', '1'),
                SAFE_CAST(pedagogical_time AS FLOAT64), 0)) / 3600 AS horas_asinc
  FROM `{ds}.VTD10_student_progress_detail` WHERE {medible} GROUP BY id_sis
)
SELECT COALESCE(s.id_sis, a.id_sis) AS id_sis, s.documento,
       LEAST(COALESCE(s.sesiones_asistidas, 0) * {horas_sesion}, {tope_sinc}) AS horas_sinc,
       LEAST(COALESCE(a.horas_asinc, 0), {tope_asinc}) AS horas_asinc
FROM sincronico s FULL OUTER JOIN asincronico a USING (id_sis)
WHERE COALESCE(s.id_sis, a.id_sis) IS NOT NULL
  AND LEAST(COALESCE(s.sesiones_asistidas, 0) * {horas_sesion}, {tope_sinc})
      + LEAST(COALESCE(a.horas_asinc, 0), {tope_asinc}) >= {meta}
"""


@st.cache_data(ttl=TTL, show_spinner="Consultando los aprobados en el SIS…")
def aprobados_sis() -> pd.DataFrame:
    from tcf10 import config as C
    if modo_demo():
        return pd.DataFrame(columns=["id_sis", "documento", "horas_sinc", "horas_asinc"])
    ds = _cfg().get("sis_dataset") or dataset_crudo()
    cliente = _cliente_bq()
    eliminados = _grupos_eliminados(cliente)
    grupos_ok = (f"NOT REGEXP_CONTAINS(COALESCE(CAST(v.group_name AS STRING), ''), "
                 f"r'(?i){C.patron_grupos_excluidos().replace(chr(39), '')}')" + (" AND e.id IS NULL" if eliminados else ""))
    union = f" LEFT JOIN {eliminados} AS e ON CAST(v.group_id AS STRING) = e.id" if eliminados else ""
    sql = SQL_APROBADOS_SIS.format(ds=ds, union=union, grupos_ok=grupos_ok,
                                   medible=C.sql_curso_medible(), horas_sesion=float(C.HORAS_POR_SESION),
                                   tope_sinc=C.HORAS_SINCRONICAS,
                                   tope_asinc=C.HORAS_ASINCRONICAS, meta=C.HORAS_CULMINACION)
    return cliente.query(sql).to_dataframe(create_bqstorage_client=False)


@st.cache_data(ttl=TTL, show_spinner="Cargando datos…")
def identidades() -> pd.DataFrame:
    from tcf10 import base_atenea as B
    if modo_demo():
        demo = pd.read_csv(DEMO / "beneficiarios.csv", dtype=str)
        return pd.DataFrame({"id_sis": pd.to_numeric(demo["ID SIS"]).astype("Int64"),
                             "nombre_completo": demo["Nombre"], "tipo_documento": "CC",
                             "documento": demo["Documento"]})
    crudo = _formalizacion_cruda()
    por_plano = {B._plano(c): c for c in crudo.columns}
    col = lambda *n: next((crudo[por_plano[B._plano(x)]] for x in n if B._plano(x) in por_plano),
                          pd.Series([""] * len(crudo), index=crudo.index)).astype("string").fillna("").str.strip()
    nombre = (col("PRIMER_NOMBRE") + " " + col("SEGUNDO_NOMBRE") + " " + col("PRIMER_APELLIDO") + " "
              + col("SEGUNDO_APELLIDO")).str.replace(r"\s+", " ", regex=True).str.strip().str.title()
    out = pd.DataFrame({"huella": B.huella(col("NUMERO_DOCUMENTO")), "nombre_completo": nombre,
                        "tipo_documento": col("TIPO_DOCUMENTO").str.title(),
                        "documento": B.doc_normalizado(col("NUMERO_DOCUMENTO"))})
    return out.dropna(subset=["huella"]).drop_duplicates("huella")


def detalle_persona(id_sis: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    if modo_demo() or id_sis is None or int(id_sis) <= 0:
        return pd.DataFrame(), pd.DataFrame()
    t = _sis_sheet(_esquema_sis())
    s = t["asis_det"][t["asis_det"]["id_sis"] == int(id_sis)].copy()
    s["Asistencia"] = s.apply(lambda r: "Asistió" if r["attended"] else ("No asistió" if r["not_attended"] else
                              ("Sin registro" if r["is_past_session"] else "Programada")), axis=1)
    ses = (s.sort_values("session_date")[["session_date", "session_number", "group_name", "Asistencia"]]
            .rename(columns={"session_date": "Fecha", "session_number": "Sesión", "group_name": "Grupo"}))
    c = t["prog_cur"][t["prog_cur"]["id_sis"] == int(id_sis)].copy()
    cur = pd.DataFrame({"Curso": c["course_name"], "Avance": c["course_completed_status"] / 100,
                        "Recursos": c["lessons_completed"].fillna(0).astype(int).astype(str) + " de "
                                     + c["lessons_active"].fillna(0).astype(int).astype(str),
                        "Estado": c["progress_status"].map({"completado": "Completado", "en_progreso": "En progreso",
                                                            "sin_iniciar": "Sin iniciar"})})
    return ses.reset_index(drop=True), cur.reset_index(drop=True)


TEL_PREFERIDAS = ["CELULAR", "NUMERO_CELULAR", "TELEFONO_CELULAR", "TELEFONO_MOVIL", "TELEFONO", "TELEFONO_CONTACTO",
                  "NUMERO_TELEFONO", "TELEFONO 1"]
CORREO_PREFERIDAS = ["CORREO_ELECTRONICO", "CORREO", "EMAIL", "E_MAIL", "CORREO ELECTRONICO"]


def contactos() -> pd.DataFrame:
    from tcf10 import base_atenea as B
    if modo_demo():
        demo = pd.read_csv(DEMO / "beneficiarios.csv", dtype=str)
        out = pd.DataFrame({"id_sis": pd.to_numeric(demo["ID SIS"]).astype("Int64"),
                            "telefono": "300" + demo["ID SIS"].str[-7:].str.zfill(7),
                            "correo": "beneficiario" + demo["ID SIS"] + "@correo.demo"})
        out.attrs["origen"] = "datos de demostración"
        return out
    crudo = _formalizacion_cruda()
    planos = {B._plano(c): c for c in crudo.columns}

    def buscar(preferidas: list[str], contiene: tuple[str, ...]) -> tuple[pd.Series, str]:
        for p in preferidas:
            if B._plano(p) in planos:
                return crudo[planos[B._plano(p)]], planos[B._plano(p)]
        for k, c in planos.items():
            if any(x in k for x in contiene) and not any(x in k for x in ("acudiente", "referencia", "contacto emergencia")):
                return crudo[c], c
        return pd.Series([""] * len(crudo), index=crudo.index), ""

    tel, col_tel = buscar(TEL_PREFERIDAS, ("celular", "telefono", "movil"))
    cor, col_cor = buscar(CORREO_PREFERIDAS, ("correo", "email"))
    out = pd.DataFrame({
        "huella": B.huella(crudo[planos[B._plano("NUMERO_DOCUMENTO")]]),
        "telefono": tel.astype("string").fillna("").str.strip().str.replace(r"\.0$", "", regex=True),
        "correo": cor.astype("string").fillna("").str.strip().str.lower(),
    }).dropna(subset=["huella"]).drop_duplicates("huella")
    out.attrs["origen"] = f"teléfono: {col_tel or 'no encontrado'} · correo: {col_cor or 'no encontrado'}"
    return out


def asistencia_detalle(corte: pd.Timestamp | None = None) -> pd.DataFrame:
    import numpy as np
    if modo_demo():
        d = _asistencia_detalle_demo()
    else:
        t = _sis_sheet(_esquema_sis())["asis_det"]
        estado = np.select([t["attended"] > 0, t["not_attended"] > 0, t["is_past_session"].astype(bool)],
                           ["Asistió", "No asistió", "Sin registro"], "Programada")
        d = pd.DataFrame({"id_sis": t["id_sis"], "grupo": t["group_name"], "sesion": t["session_number"],
                          "fecha": pd.to_datetime(t["session_date"], errors="coerce"), "estado_asistencia": estado})
    if corte is not None:
        d = d[d["fecha"].dt.normalize() <= pd.Timestamp(corte).normalize()]
    return d.reset_index(drop=True)


def _asistencia_detalle_demo() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(12)
    benef = limpiar_beneficiarios(pd.read_csv(DEMO / "beneficiarios.csv", dtype=str))
    benef = benef[benef["enrolado"]]
    asis, _ = _agregados_demo(tuple(int(i) for i in benef["id_sis"].dropna()))
    filas = []
    for grupo, ses in asis.groupby("grupo"):
        for i in benef.loc[benef["grupo"].eq(grupo), "id_sis"].dropna():
            constancia = rng.uniform(.4, .95)
            for _, s in ses.iterrows():
                r = rng.random()
                estado = "Asistió" if r < constancia else ("No asistió" if r < .97 else "Sin registro")
                filas.append({"id_sis": int(i), "grupo": grupo, "sesion": int(s["sesion"]), "fecha": s["fecha"],
                              "estado_asistencia": estado})
    return pd.DataFrame(filas, columns=["id_sis", "grupo", "sesion", "fecha", "estado_asistencia"])


def agregados(ids: tuple[int, ...], corte: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    if modo_demo():
        asis, prog = _agregados_demo(ids)
        if corte is not None:
            asis = asis[pd.to_datetime(asis["fecha"]).dt.normalize() <= pd.Timestamp(corte)]
        return asis, prog
    from tcf10 import sis_sheet
    asis, prog = sis_sheet.agregados(_sis_sheet(_esquema_sis()), ids, corte)
    asis["fecha"] = pd.to_datetime(asis["fecha"], errors="coerce")
    return asis, prog


def _agregados_demo(ids: tuple[int, ...]) -> tuple[pd.DataFrame, pd.DataFrame]:
    import numpy as np
    rng = np.random.default_rng(10)
    benef = limpiar_beneficiarios(pd.read_csv(DEMO / "beneficiarios.csv", dtype=str))
    benef = benef[benef["enrolado"]]
    cohortes = limpiar_cohortes(pd.read_csv(DEMO / "cohortes.csv", dtype=str)).set_index("cohorte")
    filas_a, filas_p = [], []
    for (coh, grupo), g in benef.groupby(["cohorte", "grupo"]):
        inicio = cohortes.loc[coh, "fecha_inicio"]
        n, calidad = len(g), rng.uniform(.55, .9)
        registro = rng.uniform(.75, 1)
        for k in range(1, 22):
            fecha = inicio + pd.Timedelta(days=int((k - 1) * 3.4))
            if fecha >= pd.Timestamp("2026-11-13"):
                break
            reg = int(n * (registro if rng.random() > .08 else 0))
            asis = int(reg * max(.2, calidad - k * .012 + rng.normal(0, .05)))
            filas_a.append({"grupo": grupo, "session_id": f"{grupo}-{k}", "sesion": k, "fecha": fecha,
                            "convocados": n, "asistieron": asis, "no_asistieron": reg - asis,
                            "sin_registro": n - reg, "actualizado": None})
        for c, curso in enumerate(["Inducción", "Módulo 1", "Módulo 2", "Módulo 3"]):
            comp = int(n * max(0, calidad - c * .25)); prog = int((n - comp) * .6)
            filas_p.append({"grupo": grupo, "curso": curso, "estudiantes": n, "completado": comp,
                            "en_progreso": prog, "sin_iniciar": n - comp - prog,
                            "avance_promedio": (comp + prog * .4) / n, "pct_lecciones": (comp + prog * .4) / n})
    return pd.DataFrame(filas_a), pd.DataFrame(filas_p)


def feedbacks() -> pd.DataFrame:
    from tcf10 import sis_sheet
    if modo_demo():
        return _feedbacks_demo()
    t = _sis_sheet(_esquema_sis())
    return t.get("feedback", sis_sheet.feedbacks(None))


def _feedbacks_demo() -> pd.DataFrame:
    import numpy as np
    rng = np.random.default_rng(8)
    benef = limpiar_beneficiarios(pd.read_csv(DEMO / "beneficiarios.csv", dtype=str))
    filas = []
    for i in benef.loc[benef["enrolado"], "id_sis"].dropna():
        constancia = rng.choice([.15, .5, .8, .95], p=[.15, .25, .3, .3])
        for n in range(1, 9):
            if rng.random() < constancia - n * .03:
                filas.append({"id_sis": int(i), "n": n, "fecha": pd.Timestamp("2026-10-01") + pd.Timedelta(days=4 * n)})
    out = pd.DataFrame(filas, columns=["id_sis", "n", "fecha"])
    out["id_sis"] = out["id_sis"].astype("Int64")
    return out


def _completar_grupo(benef: pd.DataFrame, avance: pd.DataFrame) -> pd.DataFrame:
    grupos = avance.dropna(subset=["grupo_sis"]).set_index("id_sis")["grupo_sis"].astype(str)
    grupos = grupos[~grupos.index.duplicated()].to_dict()
    vacio = benef["grupo"].eq("Sin dato")
    benef.loc[vacio, "grupo"] = [grupos.get(int(i), "Sin dato") if pd.notna(i) else "Sin dato"
                                 for i in benef.loc[vacio, "id_sis"]]
    return benef


def _ids_certificacion() -> dict:
    return {k: ajustes.valor(v) for k, v in (
        ("curso_marketing", "TCF10_CI_CURSO_MARKETING"),
        ("recurso_entregable_marketing", "TCF10_CI_RECURSO_ENTREGABLE_MARKETING"),
        ("config_entregable_marketing", "TCF10_CI_CONFIG_ENTREGABLE_MARKETING"),
        ("categoria_config_entregable", "TCF10_CI_CATEGORIA_CONFIG_ENTREGABLE"),
        ("entregables_desde", "TCF10_CI_ENTREGABLES_DESDE"), ("configs_desde", "TCF10_CI_CONFIGS_DESDE"))}


def certificacion_completa() -> bool:
    from tcf10 import certificacion as CI
    i = _ids_certificacion()
    return all(CI.ID_SIS.match(i[k] or "") for k in ("curso_marketing", "recurso_entregable_marketing",
                                                     "config_entregable_marketing", "categoria_config_entregable"))


@st.cache_data(ttl=TTL, show_spinner="Leyendo el reporte de Certificación Industria…")
def _certificacion_reporte(llave: str) -> pd.DataFrame:
    from tcf10 import certificacion as CI
    from tcf10 import config as C
    from tcf10 import contacto
    vistas = (_cfg().get("sis_dataset") or dataset_crudo()).strip().strip("`")
    crudo = None
    if certificacion_completa():
        crudo = contacto.datasets()["ds_sis"]
    excl = ", ".join(str(int(x)) for x in C.USUARIOS_PRUEBA) or "-1"
    return _consulta(_cliente_bq(), CI.sql_reporte(vistas, crudo, _ids_certificacion(), excl),
                     "reporte de Certificación Industria")


def certificacion(corte: pd.Timestamp | None = None, ids_demo: tuple[int, ...] = ()) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    from tcf10 import certificacion as CI
    from tcf10 import config as C
    if modo_demo():
        rep = CI.demo(list(ids_demo), hasta=corte)
    elif fuente_sis() != "bq":
        return pd.DataFrame(), pd.DataFrame(), ("Certificación Industria se lee directo de BigQuery (sis_dataset); con "
                                                "la fuente Sheet del SIS no está disponible.")
    else:
        try:
            rep = _certificacion_reporte("|".join(f"{k}={v}" for k, v in sorted(_ids_certificacion().items())))
        except (ErrorConfiguracion, ajustes.FaltaAjuste) as e:
            return pd.DataFrame(), pd.DataFrame(), str(e)
    return CI.por_persona(rep, C.LECCION_CERTIFICADO, corte), rep, ""


def _con_certificacion(benef: pd.DataFrame, corte: pd.Timestamp | None) -> pd.DataFrame:
    from tcf10 import certificacion as CI
    if not certificacion_completa():
        return benef
    try:
        t, _, aviso = certificacion(corte)
    except Exception:
        return benef
    if aviso or t.empty or "id_sis" not in benef:
        return benef
    mapa = CI.certificados_por_id(t)
    sis = benef["id_sis"].map(lambda i: bool(mapa.get(int(i), False)) if pd.notna(i) else False)
    actual = benef["certificado"] if "certificado" in benef else pd.Series([None] * len(benef), index=benef.index)
    benef["certificado"] = actual.where(actual.notna(), sis).astype(object)
    return benef


def refrescar() -> None:
    for f in (_leer_sheet, _sis_sheet, _formalizacion_cruda, _base_formalizacion, identidades, _asignacion,
              _seguimiento, _incentivos, _analisis, _correos_crudos, _detalle_lineas, _certificacion_reporte):
        f.clear()
