from __future__ import annotations

import re
import unicodedata

import pandas as pd

PESTANA = "SEGUIMIENTO GENERAL"

ACTIVO, MATRICULA_NO_EXITOSA, RETIRO, ABANDONO = "Activo", "Matrícula no exitosa", "Retiro", "Abandono"
ESTADOS_ABANDONO = (ABANDONO, RETIRO)
_CANONICO = {"activo": ACTIVO, "matricula no exitosa": MATRICULA_NO_EXITOSA, "retiro": RETIRO, "abandono": ABANDONO}

COLUMNAS = {"id_sis": ["ID SIS"], "seg_estado": ["Estado"], "seg_motivo": ["Motivo desercion", "Motivo deserción"],
            "seg_coherencia": ["Coherencia del motivo"], "seg_gestor": ["Gestor a cargo"],
            "seg_fecha": ["Fecha deserción", "Fecha desercion", "Fecha de deserción", "Fecha de abandono"],
            "seg_documento": ["Numero de documento", "Número de documento", "NUMERO_DOCUMENTO", "Documento"],
            "caso_sdis": ["Caso especial SDIS", "Casos especiales SDIS", "Caso especial", "Casos especiales"]}
OPCIONALES = ("seg_gestor", "seg_fecha", "seg_documento", "caso_sdis")
COLUMNA_SDIS = 51


def es_sdis(v) -> bool:
    return "sdis" in _plano(v) if not _vacio(v) else False
_MESES = {"ene": 1, "feb": 2, "mar": 3, "abr": 4, "may": 5, "jun": 6, "jul": 7, "ago": 8, "sep": 9, "set": 9,
          "oct": 10, "nov": 11, "dic": 12}
_URL = re.compile(r"https?://[^\s,;)\]]+")


class FaltaEstructura(ValueError):
    pass


def _plano(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _vacio(v) -> bool:
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() in ("", "-", "#N/A", "#REF!")


def fila_encabezado(valores: list[list]) -> int | None:
    return next((i for i, r in enumerate(valores[:10]) if any(_plano(c) == "id sis" for c in r)), None)


def columna(valores: list[list], interno: str) -> int | None:
    fila = fila_encabezado(valores)
    if fila is None:
        return None
    enc = [_plano(c) for c in valores[fila]]
    return next((enc.index(_plano(a)) for a in COLUMNAS[interno] if _plano(a) in enc), None)


def urls(texto) -> list[str]:
    return _URL.findall(str(texto or ""))


def leer(valores: list[list], enlaces: dict[int, list[str]] | None = None) -> pd.DataFrame:
    fila = fila_encabezado(valores)
    if fila is None:
        raise FaltaEstructura("No encontré la fila de encabezados (columna «ID SIS») en «SEGUIMIENTO GENERAL».")
    enc = [_plano(c) for c in valores[fila]]
    pos = {}
    for interno, alias in COLUMNAS.items():
        idx = next((enc.index(_plano(a)) for a in alias if _plano(a) in enc), None)
        if idx is None and interno not in OPCIONALES:
            raise FaltaEstructura(f"Falta la columna «{alias[0]}» en «SEGUIMIENTO GENERAL».")
        pos[interno] = idx
    if pos.get("caso_sdis") is None and any(len(r) > COLUMNA_SDIS for r in valores[fila + 1:]):
        pos["caso_sdis"] = COLUMNA_SDIS
    filas = []
    enlaces = enlaces or {}
    for n, r in enumerate(valores[fila + 1:], start=fila + 1):
        def celda(k):
            i = pos.get(k)
            return r[i] if i is not None and i < len(r) else ""
        ident = pd.to_numeric(str(celda("id_sis")).strip().replace(",", "."), errors="coerce")
        documento = "".join(ch for ch in str(celda("seg_documento")).split(".")[0] if ch.isdigit())
        if (pd.isna(ident) or ident <= 0) and not documento:
            continue
        estado = str(celda("seg_estado")).strip()
        filas.append({"id_sis": int(ident) if pd.notna(ident) and ident > 0 else None, "seg_documento": documento,
                      "seg_estado": _CANONICO.get(_plano(estado), estado or None),
                      "seg_motivo": None if _vacio(celda("seg_motivo")) else str(celda("seg_motivo")).strip(),
                      "seg_coherencia": None if _vacio(celda("seg_coherencia")) else str(celda("seg_coherencia")).strip(),
                      "seg_gestor": None if _vacio(celda("seg_gestor")) else str(celda("seg_gestor")).strip(),
                      "seg_fecha": _fecha(celda("seg_fecha")),
                      "seg_enlaces": list(dict.fromkeys(enlaces.get(n) or urls(celda("seg_coherencia")))),
                      "caso_sdis": es_sdis(celda("caso_sdis"))})
    cols = ["id_sis", "seg_documento", "seg_estado", "seg_motivo", "seg_coherencia", "seg_gestor", "seg_fecha",
            "seg_enlaces", "caso_sdis"]
    df = pd.DataFrame(filas, columns=cols)
    df["id_sis"] = df["id_sis"].astype("Int64")
    df["_clave"] = [f"id{int(i)}" if pd.notna(i) else f"doc{d}" for i, d in zip(df["id_sis"], df["seg_documento"])]
    df["caso_sdis"] = df.groupby("_clave")["caso_sdis"].transform("any").astype(bool)
    df["_con_estado"] = df["seg_estado"].notna()
    df = (df.reset_index().sort_values(["_clave", "_con_estado", "index"])
          .drop_duplicates("_clave", keep="last").drop(columns=["index", "_con_estado", "_clave"])
          .sort_values("id_sis").reset_index(drop=True))
    df["abandono_confirmado"] = df["seg_estado"].isin(ESTADOS_ABANDONO)
    falta = []
    hay_fecha = pos.get("seg_fecha") is not None
    for m, c, f, ab, en in zip(df["seg_motivo"], df["seg_coherencia"], df["seg_fecha"], df["abandono_confirmado"],
                               df["seg_enlaces"]):
        if not ab:
            falta.append("")
            continue
        c = c or (en[0] if en else None)
        partes = [n for n, v in (("fecha", f if hay_fecha else 0), ("motivo", m), ("coherencia del motivo", c))
                  if v is None or (n == "fecha" and pd.isna(v))]
        falta.append(" y ".join(partes))
    df["seg_faltante"] = falta
    return df


def _fecha(v):
    if _vacio(v):
        return pd.NaT
    t = str(v).strip()
    try:
        n = float(t.replace(",", "."))
        if 20000 < n < 80000:
            return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(n))
    except ValueError:
        pass
    iso = pd.to_datetime(t.split(" ")[0] if re.match(r"\d{4}-\d{2}-\d{2}", t) else t, format="%Y-%m-%d",
                         errors="coerce")
    if pd.notna(iso):
        return iso
    p = _plano(t)
    m = re.search(r"(\d{1,2})\D+?(ene|feb|mar|abr|may|jun|jul|ago|sep|set|oct|nov|dic)[a-z]*\.?\D*(\d{4})?", p)
    if m:
        anio = int(m.group(3)) if m.group(3) else pd.Timestamp.now().year
        try:
            return pd.Timestamp(anio, _MESES[m.group(2)], int(m.group(1)))
        except ValueError:
            return pd.NaT
    return pd.to_datetime(t, dayfirst=True, errors="coerce")


def abandonos(seg: pd.DataFrame, corte: pd.Timestamp | None = None) -> pd.DataFrame:
    cols = ["id_sis", "documento", "ab_fecha", "ab_razon", "ab_enlaces"]
    if seg is None or seg.empty or "abandono_confirmado" not in seg:
        return pd.DataFrame(columns=cols)
    a = seg[seg["abandono_confirmado"]].copy()
    if corte is not None:
        f = pd.to_datetime(a["seg_fecha"], errors="coerce")
        a = a[f.notna() & (f.dt.normalize() <= pd.Timestamp(corte).normalize())]
    return pd.DataFrame({"id_sis": a["id_sis"], "documento": a.get("seg_documento", ""),
                         "ab_fecha": pd.to_datetime(a["seg_fecha"]),
                         "ab_razon": a["seg_motivo"], "ab_enlaces": a["seg_enlaces"]}, columns=cols)


def a_la_fecha(seg: pd.DataFrame, corte) -> pd.DataFrame:
    s = seg.copy()
    fecha = pd.to_datetime(s["seg_fecha"], errors="coerce").dt.normalize() if "seg_fecha" in s else pd.NaT
    s["abandono_confirmado"] = s["abandono_confirmado"].astype(bool) & fecha.notna() & (
        fecha <= pd.Timestamp(corte).normalize())
    s.loc[~s["abandono_confirmado"], "seg_faltante"] = ""
    return s


def _con_id_por_documento(benef: pd.DataFrame, seg: pd.DataFrame) -> pd.DataFrame:
    if "huella" not in benef or "seg_documento" not in seg:
        return seg
    from tcf10.base_atenea import huella
    sin = seg["id_sis"].isna() & seg["seg_documento"].astype(str).str.strip().ne("")
    if not sin.any():
        return seg
    mapa = benef.dropna(subset=["huella", "id_sis"]).drop_duplicates("huella").set_index("huella")["id_sis"]
    s = seg.copy()
    h = huella(s.loc[sin, "seg_documento"].astype(str))
    s.loc[sin, "id_sis"] = pd.to_numeric(h.map(mapa), errors="coerce").astype("Int64")
    con = s[s["id_sis"].notna()]
    return con[~(con["id_sis"].duplicated(keep=False) & sin.reindex(con.index, fill_value=False))]


def unir(benef: pd.DataFrame, seg: pd.DataFrame) -> pd.DataFrame:
    seg = _con_id_por_documento(benef, seg)
    seg = seg[seg["id_sis"].notna()]
    b = benef.drop(columns=[c for c in seg.columns if c != "id_sis" and c in benef], errors="ignore")
    ids = pd.to_numeric(b["id_sis"], errors="coerce")
    s = seg.set_index("id_sis")
    for c in seg.columns:
        if c == "id_sis":
            continue
        b[c] = [s.at[int(i), c] if pd.notna(i) and int(i) in s.index else None for i in ids]
    b["abandono_confirmado"] = [v is True or (hasattr(v, "dtype") and bool(v)) for v in b["abandono_confirmado"]]
    b["seg_faltante"] = b["seg_faltante"].fillna("")
    if "caso_sdis" in b:
        b["caso_sdis"] = b["caso_sdis"].fillna(False).astype(bool)
    b["seg_en_hoja"] = [pd.notna(i) and int(i) in s.index for i in ids]
    b["seg_disponible"] = True
    return b
