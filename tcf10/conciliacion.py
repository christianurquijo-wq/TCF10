from __future__ import annotations

import pandas as pd

from tcf10 import config as C

EN_AMBOS = "Aprobado en el tablero y en el SIS"
PRUEBA = "Cuenta de prueba del SIS (el tablero la excluye)"
SIN_BASE = "No está en la base de Formalización (ni por ID SIS ni por documento)"
NO_FORMALIZADO = "Está en la base pero no está formalizado (enrolado = No)"
OTRO_ID = "En la base con otro ID SIS (cruza por documento)"
OTRO_ESTADO = "En el tablero tiene otro estado"
SOLO_TABLERO = "Aprobado en el tablero pero no en el SIS (horas distintas o «Culminado» en la base)"


def conciliar(sis: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    from tcf10.base_atenea import huella
    s = sis.copy()
    s["id_sis"] = pd.to_numeric(s["id_sis"], errors="coerce").astype("Int64")
    s["horas_sis"] = pd.to_numeric(s["horas_sinc"], errors="coerce").fillna(0) + \
        pd.to_numeric(s["horas_asinc"], errors="coerce").fillna(0)
    s["huella"] = huella(s["documento"].astype("string").fillna("")) if "documento" in s else None
    b = base.copy()
    b["id_sis"] = pd.to_numeric(b["id_sis"], errors="coerce").astype("Int64")
    por_id = b.dropna(subset=["id_sis"]).drop_duplicates("id_sis").set_index("id_sis")
    por_doc = b.dropna(subset=["huella"]).drop_duplicates("huella").set_index("huella") if "huella" in b else None
    filas = []
    for r in s.itertuples(index=False):
        i = r.id_sis
        fila = {"id_sis": i, "documento_sis": r.documento, "horas_sis": round(float(r.horas_sis), 2),
                "id_sis_tablero": None, "estado_tablero": None, "horas_tablero": None}
        f = por_id.loc[i] if pd.notna(i) and i in por_id.index else None
        if f is None and por_doc is not None and isinstance(r.huella, str) and r.huella in por_doc.index:
            f = por_doc.loc[r.huella]
            fila["id_sis_tablero"] = f["id_sis"]
            otro = True
        else:
            otro = False
            fila["id_sis_tablero"] = i if f is not None else None
        if f is not None:
            fila["estado_tablero"] = f.get("riesgo")
            fila["horas_tablero"] = round(float(f.get("horas_validas") or 0), 2)
        if pd.notna(i) and int(i) in C.USUARIOS_PRUEBA:
            motivo = PRUEBA
        elif f is None:
            motivo = SIN_BASE
        elif not bool(f.get("enrolado")):
            motivo = NO_FORMALIZADO
        elif f.get("riesgo") == C.APROBADO:
            motivo = OTRO_ID if otro else EN_AMBOS
        else:
            motivo = OTRO_ESTADO + (" · cruza por documento con otro ID SIS" if otro else "")
        fila["motivo"] = motivo
        filas.append(fila)
    out = pd.DataFrame(filas, columns=["id_sis", "documento_sis", "horas_sis", "id_sis_tablero", "estado_tablero",
                                       "horas_tablero", "motivo"])
    ap = b[b["riesgo"].eq(C.APROBADO)]
    vistos = set(out["id_sis_tablero"].dropna().astype(int)) | set(out["id_sis"].dropna().astype(int))
    extra = ap[~ap["id_sis"].isin(vistos)]
    if len(extra):
        out = pd.concat([out, pd.DataFrame({
            "id_sis": extra["id_sis"].values, "documento_sis": None, "horas_sis": None,
            "id_sis_tablero": extra["id_sis"].values, "estado_tablero": C.APROBADO,
            "horas_tablero": extra["horas_validas"].round(2).values, "motivo": SOLO_TABLERO})], ignore_index=True)
    return out


def resumen(c: pd.DataFrame, base: pd.DataFrame) -> dict:
    return {"sis": int((c["horas_sis"].notna()).sum()),
            "tablero": int(base["riesgo"].eq(C.APROBADO).sum()),
            "diferencias": int((c["motivo"] != EN_AMBOS).sum())}
