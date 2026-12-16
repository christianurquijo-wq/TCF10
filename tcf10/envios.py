from __future__ import annotations

import pandas as pd

PESTANA = "ENVÍOS ATENEA"
ENCABEZADOS = ["Fecha de envío", "ID SIS", "Documento", "Estudiante", "Curso ID", "Curso", "Archivo",
               "Tipo de descarga", "Usuario"]
COL_FECHA = "Fecha de envío a ATENEA"
COL_N = "Envíos a ATENEA"
COLS_INFO = ["Documento", "Programa", "Nivel", "Grupo"]
FORMATO = "%d/%m/%Y %H:%M"


def _plano(t) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


def leer(valores: list[list[str]]) -> pd.DataFrame:
    vacio = pd.DataFrame(columns=["fecha", "id_sis", "curso_id"])
    if not valores:
        return vacio
    cab = [_plano(c) for c in valores[0]]
    try:
        i_f, i_id, i_c = cab.index(_plano("Fecha de envío")), cab.index(_plano("ID SIS")), cab.index(_plano("Curso ID"))
    except ValueError:
        return vacio
    filas = [f + [""] * (len(cab) - len(f)) for f in valores[1:]]
    df = pd.DataFrame({"fecha": [f[i_f] for f in filas], "id_sis": [f[i_id] for f in filas],
                       "curso_id": [str(f[i_c]).strip() for f in filas]})
    df["fecha"] = pd.to_datetime(df["fecha"], dayfirst=True, errors="coerce", format="mixed")
    df["id_sis"] = pd.to_numeric(df["id_sis"], errors="coerce").astype("Int64")
    return df.dropna(subset=["fecha", "id_sis"]).query("curso_id != ''").reset_index(drop=True)


def resumen(envios: pd.DataFrame) -> pd.DataFrame:
    if envios is None or envios.empty:
        return pd.DataFrame(columns=["id_sis", "curso_id", "primera", "n"])
    return (envios.groupby(["id_sis", "curso_id"]).agg(primera=("fecha", "min"), n=("fecha", "size"))
            .reset_index())


def completar(tabla: pd.DataFrame, info: pd.DataFrame, envios_res: pd.DataFrame, curso_id: str) -> pd.DataFrame:
    t = tabla.copy()
    ids = pd.to_numeric(t["ID"], errors="coerce").astype("Int64")
    inf = info.drop_duplicates("id_sis").set_index("id_sis") if len(info) else pd.DataFrame(columns=COLS_INFO)
    pos = list(t.columns).index("Estudiantes") + 1
    for k, col in enumerate(COLS_INFO):
        valores = ids.map(inf[col]) if col in inf else pd.Series("", index=t.index)
        t.insert(pos + k, col, valores.astype("string").fillna("").values)
    r = envios_res[envios_res["curso_id"].astype(str) == str(curso_id)] if len(envios_res) else envios_res
    r = r.set_index("id_sis") if len(r) else pd.DataFrame(columns=["primera", "n"])
    primera = ids.map(r["primera"]) if len(r) else pd.Series(pd.NaT, index=t.index)
    n = ids.map(r["n"]) if len(r) else pd.Series(0, index=t.index)
    t[COL_FECHA] = pd.to_datetime(primera, errors="coerce").dt.strftime("%d/%m/%Y").fillna("").values
    t[COL_N] = pd.to_numeric(n, errors="coerce").fillna(0).astype(int).values
    return t


def filtrar_presentacion(tabla: pd.DataFrame, opcion: str) -> pd.DataFrame:
    if opcion == "No presentados":
        return tabla[tabla[COL_N] == 0]
    if opcion == "Presentados":
        return tabla[tabla[COL_N] > 0]
    return tabla


def para_atenea(tabla: pd.DataFrame, aprobados: set[int], ahora: pd.Timestamp) -> tuple[pd.DataFrame, int]:
    ids = pd.to_numeric(tabla["ID"], errors="coerce")
    ok = ids.isin({int(i) for i in aprobados})
    t = tabla[ok].copy()
    t[COL_FECHA] = t[COL_FECHA].where(t[COL_FECHA].astype(str).str.strip() != "", f"{ahora:%d/%m/%Y}")
    t[COL_N] = t[COL_N].astype(int) + 1
    return t, int((~ok).sum())


def filas_registro(tabla: pd.DataFrame, curso_id: str, curso: str, archivo: str, tipo: str, usuario: str,
                   ahora: pd.Timestamp) -> list[list[str]]:
    return [[f"{ahora:{FORMATO}}", str(r["ID"]), str(r.get("Documento", "")), str(r["Estudiantes"]), str(curso_id),
             str(curso), archivo, tipo, usuario] for _, r in tabla.iterrows()]
