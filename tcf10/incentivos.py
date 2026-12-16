from __future__ import annotations

import pandas as pd

from tcf10.seguimiento import FaltaEstructura, _plano, _vacio

PESTANA = "INCENTIVOS"
COLUMNAS = {"id_sis": ["ID SIS"], "incentivo": ["Incentivo", "Tipo de incentivo"],
            "elegible": ["Elegible", "Elegibilidad", "Es elegible"], "entregado": ["Entregado", "Entrega"],
            "fecha_entrega": ["Fecha de entrega", "Fecha entrega"], "evidencia": ["Evidencia", "Soporte"]}
OBLIGATORIAS = ("id_sis", "elegible")
ENCABEZADOS_SUGERIDOS = ["ID SIS", "Incentivo", "Elegible", "Entregado", "Fecha de entrega", "Evidencia"]
_SI = {"si", "s", "x", "true", "verdadero", "1", "elegible", "entregado"}


def _si(v) -> bool:
    return _plano(v) in _SI


def leer(valores: list[list]) -> pd.DataFrame:
    fila = next((i for i, r in enumerate(valores[:10]) if any(_plano(c) == "id sis" for c in r)), None)
    if fila is None:
        raise FaltaEstructura(f"No encontré la fila de encabezados (columna «ID SIS») en «{PESTANA}».")
    enc = [_plano(c) for c in valores[fila]]
    pos = {}
    for interno, alias in COLUMNAS.items():
        idx = next((enc.index(_plano(a)) for a in alias if _plano(a) in enc), None)
        if idx is None and interno in OBLIGATORIAS:
            raise FaltaEstructura(f"Falta la columna «{alias[0]}» en «{PESTANA}».")
        pos[interno] = idx
    filas = []
    for r in valores[fila + 1:]:
        def celda(k):
            i = pos.get(k)
            return r[i] if i is not None and i < len(r) else ""
        ident = pd.to_numeric(str(celda("id_sis")).strip().replace(",", "."), errors="coerce")
        if pd.isna(ident) or ident <= 0:
            continue
        fecha = pd.to_datetime(celda("fecha_entrega"), dayfirst=True, errors="coerce", format="mixed") \
            if not _vacio(celda("fecha_entrega")) else pd.NaT
        entregado = _si(celda("entregado")) or (pos.get("entregado") is None and pd.notna(fecha))
        filas.append({"id_sis": int(ident),
                      "incentivo": None if _vacio(celda("incentivo")) else str(celda("incentivo")).strip(),
                      "elegible": _si(celda("elegible")), "entregado": entregado, "fecha_entrega": fecha,
                      "evidencia": None if _vacio(celda("evidencia")) else str(celda("evidencia")).strip()})
    return pd.DataFrame(filas, columns=["id_sis", "incentivo", "elegible", "entregado", "fecha_entrega", "evidencia"])


def por_persona(inc: pd.DataFrame) -> pd.DataFrame:
    cols = ["id_sis", "incentivo_elegible", "incentivo_entregado", "incentivos", "incentivo_evidencia"]
    if inc is None or inc.empty:
        return pd.DataFrame(columns=cols)

    def texto(g: pd.DataFrame) -> str:
        partes = []
        for _, f in g[g["elegible"]].iterrows():
            nombre = f["incentivo"] or "Incentivo"
            partes.append(f"{nombre} (entregado {f['fecha_entrega']:%d/%m/%Y})" if f["entregado"] and
                          pd.notna(f["fecha_entrega"]) else f"{nombre} (entregado)" if f["entregado"]
                          else f"{nombre} (pendiente)")
        return " · ".join(partes)

    out = []
    for i, g in inc.groupby("id_sis", sort=True):
        eleg = g[g["elegible"]]
        out.append({"id_sis": int(i), "incentivo_elegible": bool(len(eleg)),
                    "incentivo_entregado": bool(len(eleg)) and bool(eleg["entregado"].all()),
                    "incentivos": texto(g),
                    "incentivo_evidencia": " · ".join(e for e in g["evidencia"].dropna())})
    return pd.DataFrame(out, columns=cols)


def unir(df: pd.DataFrame, inc: pd.DataFrame) -> pd.DataFrame:
    p = por_persona(inc).set_index("id_sis")
    df = df.drop(columns=[c for c in p.columns if c in df], errors="ignore").copy()
    ids = pd.to_numeric(df["id_sis"], errors="coerce")
    for c in p.columns:
        defecto = False if c in ("incentivo_elegible", "incentivo_entregado") else ""
        df[c] = [p.at[int(i), c] if pd.notna(i) and int(i) in p.index else defecto for i in ids]
    return df
