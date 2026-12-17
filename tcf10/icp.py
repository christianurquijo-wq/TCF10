from __future__ import annotations

import re
import unicodedata

import pandas as pd

from tcf10 import config as C

HOJA_DETALLE = "Líneas Base - Detalle"
SEMANAS = C.SEMANAS_PLAN
ORIGEN_DETALLE, ORIGEN_FIJO = "Líneas Base - Detalle", "Curva fija de respaldo (config.LINEA_BASE)"
COLS_TABLA = ["curso", "nivel", "semana", "horas_semana", "horas_acum", "pct_acum"]


def _plano(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def _num(v) -> float:
    t = str(v or "").strip().replace(" ", "")
    if not t:
        return float("nan")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return float("nan")


def leer_detalle(valores: list[list]) -> pd.DataFrame:
    fila = next((i for i, r in enumerate(valores[:10])
                 if {"curso", "nivel", "semana", "horas decimal"} <= {_plano(c) for c in r}), None)
    if fila is None:
        raise ValueError(f"«{HOJA_DETALLE}» no tiene las columnas Curso, Nivel, Semana y Horas Decimal.")
    enc = [_plano(c) for c in valores[fila]]
    j = {k: enc.index(k) for k in ("curso", "nivel", "semana", "horas decimal")}
    j_mod = enc.index("modalidad") if "modalidad" in enc else None
    filas = []
    for r in valores[fila + 1:]:
        celda = lambda k: r[j[k]] if j[k] < len(r) else ""
        sem = _num(celda("semana"))
        horas = _num(celda("horas decimal"))
        if sem != sem or horas != horas:
            continue
        filas.append({"curso": C._curso_plan(celda("curso")), "nivel": C._nivel_plan(celda("nivel")),
                      "semana": int(sem), "modalidad": (r[j_mod] if j_mod is not None and j_mod < len(r) else ""),
                      "horas": horas, "curso_texto": str(celda("curso")).strip()})
    return pd.DataFrame(filas, columns=["curso", "nivel", "semana", "modalidad", "horas", "curso_texto"])


def tabla_lineas(detalle: pd.DataFrame) -> pd.DataFrame:
    d = detalle.dropna(subset=["curso", "nivel"])
    d = d[(d["semana"] >= 1) & (d["semana"] <= SEMANAS)]
    if d.empty:
        return pd.DataFrame(columns=COLS_TABLA)
    g = d.groupby(["curso", "nivel", "semana"])["horas"].sum()
    filas = []
    for (curso, nivel), sub in g.groupby(level=[0, 1]):
        por_sem = sub.droplevel([0, 1]).reindex(range(1, SEMANAS + 1), fill_value=0.0)
        acum = por_sem.cumsum()
        for s in range(1, SEMANAS + 1):
            filas.append({"curso": curso, "nivel": nivel, "semana": s, "horas_semana": round(float(por_sem[s]), 4),
                          "horas_acum": round(float(acum[s]), 4), "pct_acum": float(acum[s]) / C.HORAS_TOTALES})
    return pd.DataFrame(filas, columns=COLS_TABLA)


def tabla_fija() -> pd.DataFrame:
    filas = []
    for (curso, nivel), curva in C.LINEA_BASE.items():
        previo = 0.0
        for s, pct in enumerate(curva, start=1):
            filas.append({"curso": curso, "nivel": nivel, "semana": s,
                          "horas_semana": round((pct - previo) * C.HORAS_TOTALES, 4),
                          "horas_acum": round(pct * C.HORAS_TOTALES, 4), "pct_acum": pct})
            previo = pct
    return pd.DataFrame(filas, columns=COLS_TABLA)


def numero_cohorte(cohorte) -> int | None:
    m = re.search(r"(\d+)", str(cohorte or ""))
    return int(m.group(1)) if m else None


def inicios_desde_texto(texto: str) -> dict[int, pd.Timestamp]:
    out = {}
    for i, t in enumerate([x.strip() for x in str(texto or "").split(",") if x.strip()], start=1):
        f = pd.to_datetime(t, errors="coerce", dayfirst=not re.match(r"\d{4}-", t))
        if pd.notna(f):
            out[i] = pd.Timestamp(f).normalize()
    return out


def semana_plan(inicio, corte) -> int:
    if inicio is None or pd.isna(inicio) or corte is None or pd.isna(corte):
        return 0
    inicio, corte = pd.Timestamp(inicio).normalize(), pd.Timestamp(corte).normalize()
    if corte < inicio:
        return 0
    primer_domingo = inicio + pd.Timedelta(days=6 - inicio.weekday())
    if corte <= primer_domingo:
        return 1
    return int(min(SEMANAS, 1 + ((corte - primer_domingo).days + 6) // 7))


def fin_semana(inicio, semana: int) -> pd.Timestamp:
    inicio = pd.Timestamp(inicio).normalize()
    return inicio + pd.Timedelta(days=6 - inicio.weekday()) + pd.Timedelta(weeks=int(semana) - 1)


def semana_exigida(semana: int) -> int:
    return 0 if semana <= 0 else (1 if semana == 1 else min(semana - 1, SEMANAS))


def esperado(tabla: pd.DataFrame, curso: str | None, nivel: str | None, semana_exig: int) -> tuple[float, float]:
    if semana_exig <= 0 or tabla is None or tabla.empty:
        return 0.0, 0.0
    t = tabla[tabla["semana"] == semana_exig]
    fila = t[(t["curso"] == curso) & (t["nivel"] == nivel)]
    sel = fila if len(fila) else t
    if sel.empty:
        return 0.0, 0.0
    h = float(sel["horas_acum"].mean())
    return h, h / C.HORAS_TOTALES


def columnas(df: pd.DataFrame, hoy, tablas: dict[int, pd.DataFrame], inicios: dict[int, pd.Timestamp],
             origenes: dict[int, str] | None = None) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    n = df.get("cohorte", pd.Series("", index=df.index)).map(numero_cohorte)
    propio = pd.to_datetime(df.get("fecha_inicio"), errors="coerce")
    ini = pd.Series([inicios.get(k) if k in inicios else p for k, p in zip(n, propio)], index=df.index)
    out["cohorte_n"] = n
    out["inicio_plan"] = pd.to_datetime(ini, errors="coerce")
    out["semana_plan"] = [semana_plan(i, hoy) for i in out["inicio_plan"]]
    out["semana_exigida"] = out["semana_plan"].map(semana_exigida)
    fija = tabla_fija()
    origenes = origenes or {}
    hb, pct, org = [], [], []
    cursos = df.get("perfil", pd.Series("", index=df.index)).map(C._curso_plan)
    niveles = df.get("nivel", pd.Series("", index=df.index)).map(C._nivel_plan)
    for k, cu, nv, se in zip(n, cursos, niveles, out["semana_exigida"]):
        t = tablas.get(k)
        if t is None or t.empty:
            t, o = fija, ORIGEN_FIJO
        else:
            o = origenes.get(k, ORIGEN_DETALLE)
        h, p = esperado(t, cu, nv, int(se))
        hb.append(h)
        pct.append(p)
        org.append(o)
    out["horas_base_acum"] = hb
    out["linea_base"] = pct
    out["origen_linea"] = org
    out["pct_real"] = pd.to_numeric(df.get("horas_validas"), errors="coerce") / C.HORAS_TOTALES
    return out


def cambios(anterior: pd.Series, nuevo: pd.Series, umbral: float = 0.005) -> pd.DataFrame:
    a = pd.to_numeric(anterior, errors="coerce")
    b = pd.to_numeric(nuevo, errors="coerce")
    t = pd.DataFrame({"icp_anterior": a, "icp_nuevo": b, "diferencia": b - a})
    t = t[(t["diferencia"].abs() >= umbral) | (a.isna() != b.isna())]
    return t.sort_values("diferencia", key=lambda s: s.abs(), ascending=False)
