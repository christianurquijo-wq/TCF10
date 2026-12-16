from __future__ import annotations

import pandas as pd

from tcf10.seguimiento import FaltaEstructura, _fecha, _plano, _vacio

PESTANA = "ANÁLISIS REPORTES"
TIPOS = ["Semanal", "Corte S2", "Corte S4", "Corte S6", "Corte S8", "Mensual"]
ENCABEZADOS = ["Tipo", "Cohorte", "Fecha de corte", "Análisis", "Responsable"]
_COL = {"tipo": ["Tipo"], "cohorte": ["Cohorte"], "fecha": ["Fecha de corte", "Fecha"],
        "texto": ["Análisis", "Analisis"], "responsable": ["Responsable"]}


def leer(valores: list[list]) -> pd.DataFrame:
    fila = next((i for i, r in enumerate(valores[:10]) if any(_plano(c) == "tipo" for c in r)), None)
    if fila is None:
        raise FaltaEstructura(f"No encontré la fila de encabezados (columna «Tipo») en «{PESTANA}».")
    enc = [_plano(c) for c in valores[fila]]
    pos = {k: next((enc.index(_plano(a)) for a in al if _plano(a) in enc), None) for k, al in _COL.items()}
    falta = [_COL[k][0] for k in ("tipo", "fecha", "texto") if pos[k] is None]
    if falta:
        raise FaltaEstructura(f"Faltan columnas en «{PESTANA}»: {', '.join(falta)}.")
    out = []
    for r in valores[fila + 1:]:
        def c(k):
            i = pos.get(k)
            return r[i] if i is not None and i < len(r) else ""
        if _vacio(c("texto")) or _vacio(c("tipo")):
            continue
        tipo = next((t for t in TIPOS if _plano(t) == _plano(c("tipo"))), str(c("tipo")).strip())
        out.append({"tipo": tipo, "cohorte": "Todas" if _vacio(c("cohorte")) else str(c("cohorte")).strip(),
                    "fecha": _fecha(c("fecha")), "texto": str(c("texto")).strip(),
                    "responsable": "" if _vacio(c("responsable")) else str(c("responsable")).strip()})
    return pd.DataFrame(out, columns=["tipo", "cohorte", "fecha", "texto", "responsable"])


def buscar(an: pd.DataFrame, tipo: str, fecha, cohorte: str = "Todas") -> pd.DataFrame:
    if an is None or an.empty:
        return pd.DataFrame(columns=["tipo", "cohorte", "fecha", "texto", "responsable"])
    f = pd.Timestamp(fecha).normalize()
    m = an["tipo"].eq(tipo) & (pd.to_datetime(an["fecha"]).dt.normalize() == f)
    coh = an["cohorte"].map(_plano)
    m &= coh.isin([_plano(cohorte), "todas"]) if cohorte != "Todas" else True
    return an[m]
