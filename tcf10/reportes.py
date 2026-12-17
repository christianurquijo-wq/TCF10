from __future__ import annotations

import pandas as pd

from tcf10 import config as C

CAUSAS = ["Laboral", "Económica", "Cuidado", "Conectividad", "Académica", "Motivacional", "Cambio de residencia",
          "Otra"]
NO_TIPIFICADA = "Sin tipificar"
SIN_CAUSA = "Sin motivo registrado"
RITMO_MINIMO = 0.60
CORTES_SEGUIMIENTO = (2, 4, 6, 8)
REFERENCIAS = {
    "retencion": (0.65, "≥ 65 % por corte"),
    "culminacion": (0.65, "≥ 65 % de los enrolados"),
    "desercion": (0.35, "< 35 % del total"),
}
DECISIONES_CORTE = {
    2: "Acciones de puesta al día para los casos de riesgo alto; invitación a refuerzos para el riesgo medio.",
    4: "Acciones de puesta al día para los riesgos alto y medio; balance de las horas sincrónicas por recuperar.",
    6: "Comunicaciones de puesta al día y prioridad en la cola para quienes están por debajo del 70 % proyectado.",
    8: "Cierre de culminación, consolidación de evidencias e insumos para la Etapa 4.",
}
ESTADOS_EN_RITMO = (C.EN_FORMACION, C.EN_SEGUIMIENTO)


def _plano(t) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(t.split())


_CAUSA_PLANA = {_plano(c): c for c in CAUSAS}


def causa(motivo) -> str:
    if motivo is None or (isinstance(motivo, float) and pd.isna(motivo)) or not str(motivo).strip():
        return SIN_CAUSA
    return _CAUSA_PLANA.get(_plano(motivo), NO_TIPIFICADA)


def inicio_cohortes(df: pd.DataFrame) -> dict[str, pd.Timestamp]:
    ini = pd.to_datetime(df.get("fi_grupo", df.get("fecha_inicio")), errors="coerce")
    out = {}
    for coh, s in ini.groupby(df["cohorte"]):
        s = s.dropna().dt.normalize()
        if len(s):
            out[str(coh)] = s.mode().iloc[0]
    return out


def domingo_semana(inicio, n: int) -> pd.Timestamp:
    d = pd.Timestamp(inicio).normalize()
    return d + pd.Timedelta(days=(6 - d.weekday()) % 7) + pd.Timedelta(weeks=n - 1)


def semana_de(inicio, fecha) -> int:
    import math
    primero = domingo_semana(inicio, 1)
    f = pd.Timestamp(fecha).normalize()
    k = 1 if f <= primero else math.ceil((f - primero).days / 7) + 1
    return int(min(C.SEMANAS_PLAN, max(1, k)))


def cortes_cumplidos(inicio, hoy) -> dict[int, pd.Timestamp]:
    return {n: domingo_semana(inicio, n) for n in CORTES_SEGUIMIENTO if domingo_semana(inicio, n) <= pd.Timestamp(hoy)}


def abandonos_seguimiento(seg: pd.DataFrame) -> pd.DataFrame:
    cols = ["id_sis", "documento", "fecha", "motivo", "causa", "enlaces", "estado_seg"]
    if seg is None or seg.empty or "abandono_confirmado" not in seg:
        return pd.DataFrame(columns=cols)
    a = seg[seg["abandono_confirmado"]]
    return pd.DataFrame({"id_sis": a["id_sis"], "documento": a.get("seg_documento", ""),
                         "fecha": pd.to_datetime(a["seg_fecha"], errors="coerce"), "motivo": a["seg_motivo"],
                         "causa": a["seg_motivo"].map(causa), "enlaces": a["seg_enlaces"],
                         "estado_seg": a["seg_estado"]})[cols].reset_index(drop=True)


def marcar(df: pd.DataFrame, ab: pd.DataFrame, fecha, es_hoy: bool = False) -> pd.DataFrame:
    from tcf10.base_atenea import huella
    df = df.copy()
    f = pd.Timestamp(fecha).normalize()
    vale = ab["fecha"].notna() & (ab["fecha"].dt.normalize() <= f) if len(ab) else pd.Series(dtype=bool)
    if es_hoy and len(ab):
        vale = vale | ab["fecha"].isna()
    a = ab[vale] if len(ab) else ab
    por_id, por_h = {}, {}
    for _, r in a.iterrows():
        if pd.notna(r["id_sis"]):
            por_id[int(r["id_sis"])] = r
        doc = str(r["documento"] or "").strip()
        if doc:
            h = huella(pd.Series([doc])).iloc[0]
            if isinstance(h, str):
                por_h[h] = r
    filas = []
    ids = pd.to_numeric(df.get("id_sis"), errors="coerce") if "id_sis" in df else pd.Series(index=df.index)
    hs = df["huella"] if "huella" in df else pd.Series(None, index=df.index)
    for i, h in zip(ids, hs):
        r = por_h.get(h) if isinstance(h, str) else None
        if r is None and pd.notna(i) and int(i) > 0:
            r = por_id.get(int(i))
        filas.append(r)
    df["abandono"] = [r is not None for r in filas]
    df["fecha_abandono"] = pd.to_datetime([r["fecha"] if r is not None else pd.NaT for r in filas])
    df["causa_abandono"] = [r["causa"] if r is not None else None for r in filas]
    culmino = df["culmino"].astype(bool) if "culmino" in df else pd.Series(False, index=df.index)
    df["abandono"] = df["abandono"] & ~culmino
    enrolado = df["enrolado"].astype(bool)
    estado = df["riesgo"].astype(object).where(~df["abandono"], C.ABANDONO)
    df["estado_reporte"] = estado
    df["aprobado"] = enrolado & culmino
    df["activo"] = enrolado & ~df["abandono"] & ~estado.isin([C.INACTIVO, C.ABANDONO]) & \
        ~df.get("retirado", pd.Series(False, index=df.index)).astype(bool)
    df["en_ritmo"] = df["activo"] & (estado.isin(ESTADOS_EN_RITMO) | df["aprobado"])
    return df


def _base(df: pd.DataFrame) -> pd.DataFrame:
    m = df["enrolado"].astype(bool)
    if "cohorte_iniciada" in df:
        m &= df["cohorte_iniciada"].astype(bool)
    return df[m]


def _pct(n, d):
    return float(n) / float(d) if d else None


def embudo(df: pd.DataFrame) -> pd.DataFrame:
    base = _base(df)
    n = len(base)
    pasos = [("Enrolados", n), ("Activos", int(base["activo"].sum())), ("En ritmo (ICP ≥ 60 %)",
                                                                       int(base["en_ritmo"].sum())),
             ("≥ 70 % (63 h)", int(base["aprobado"].sum())), ("Certificación", None)]
    return pd.DataFrame({"paso": [p for p, _ in pasos], "personas": [v for _, v in pasos],
                         "pct_enrolados": [_pct(v, n) if v is not None else None for _, v in pasos]})


def indicadores(df: pd.DataFrame) -> dict:
    base = _base(df)
    n = len(base)
    return {"enrolados": n, "activos": int(base["activo"].sum()), "en_ritmo": int(base["en_ritmo"].sum()),
            "aprobados": int(base["aprobado"].sum()), "abandonos": int(base["abandono"].sum()),
            "inactivos": int(base["estado_reporte"].eq(C.INACTIVO).sum()),
            "retencion": _pct(base["activo"].sum(), n), "culminacion": _pct(base["aprobado"].sum(), n),
            "desercion": _pct(base["abandono"].sum(), n), "en_ritmo_pct": _pct(base["en_ritmo"].sum(), n),
            "icp_promedio": float(pd.to_numeric(base.loc[base["activo"], "icp"], errors="coerce").mean())
            if base["activo"].any() else None}


def por_dimension(df: pd.DataFrame, dim: str) -> pd.DataFrame:
    filas = []
    for v, g in _base(df).groupby(dim, dropna=False):
        i = indicadores(g)
        filas.append({dim: v if pd.notna(v) else "Sin dato", **i})
    cols = [dim, "enrolados", "activos", "en_ritmo", "aprobados", "abandonos", "inactivos", "retencion",
            "en_ritmo_pct", "culminacion", "desercion", "icp_promedio"]
    return pd.DataFrame(filas, columns=cols)


def estados(df: pd.DataFrame) -> pd.DataFrame:
    orden = C.EN_CURSO + C.ESTADOS_FINALES + [C.POR_INICIAR, C.NO_FORMALIZADO]
    base = _base(df)
    t = base["estado_reporte"].value_counts().reindex(orden, fill_value=0)
    t = t[t > 0] if t.sum() else t
    return pd.DataFrame({"estado": t.index, "personas": t.values, "pct": t.values / max(1, len(base))})


def niveles(df: pd.DataFrame) -> pd.DataFrame:
    sub = df[df["nivel_estrategia"].notna() & ~df["abandono"]] if "nivel_estrategia" in df else df.iloc[0:0]
    t = sub["nivel_estrategia"].value_counts().reindex(C.NIVELES_ESTRATEGIA, fill_value=0)
    return pd.DataFrame({"nivel": t.index, "personas": t.values, "pct": t.values / max(1, len(sub)),
                         "accion": [C.ACCION_ESTRATEGIA[n] for n in t.index]})


CONDICIONES = {"Días sin conexión o consumo": "días sin", "Sesiones sin asistencia": "sin asistencia",
               "Avance que no permite el 70 %": "70 %", "Manifestó retiro": "manifestó retiro"}


def alertas(df: pd.DataFrame) -> pd.DataFrame:
    sub = df[df["nivel_estrategia"].notna() & ~df["abandono"]] if "nivel_estrategia" in df else df.iloc[0:0]
    filas = []
    for k, v in CONDICIONES.items():
        m = sub["criterio_estrategia"].fillna("").str.contains(v, regex=False)
        fila = {"condicion": k}
        for n in C.NIVELES_ESTRATEGIA:
            fila[n] = int((m & sub["nivel_estrategia"].eq(n)).sum())
        fila["total"] = int(m.sum())
        filas.append(fila)
    return pd.DataFrame(filas, columns=["condicion", *C.NIVELES_ESTRATEGIA, "total"])


def causas(df: pd.DataFrame) -> pd.DataFrame:
    base = _base(df)
    ab = base[base["abandono"]]
    t = ab["causa_abandono"].fillna(SIN_CAUSA).value_counts()
    orden = [c for c in CAUSAS + [NO_TIPIFICADA, SIN_CAUSA] if t.get(c, 0)] or CAUSAS
    t = t.reindex(orden, fill_value=0)
    return pd.DataFrame({"causa": t.index, "abandonos": t.values, "pct_enrolados": t.values / max(1, len(base)),
                         "pct_abandonos": t.values / max(1, len(ab))})


def cambios_nivel(antes: pd.DataFrame, ahora: pd.DataFrame, clave: str = "id_sis") -> pd.DataFrame:
    a = antes.set_index(clave)["estado_reporte"].rename("antes")
    b = ahora.set_index(clave)["estado_reporte"].rename("ahora")
    j = pd.concat([a, b], axis=1, join="inner").dropna()
    if j.empty:
        return pd.DataFrame()
    orden = [e for e in C.EN_CURSO + C.ESTADOS_FINALES + [C.POR_INICIAR] if e in set(j["antes"]) | set(j["ahora"])]
    return pd.crosstab(j["antes"], j["ahora"]).reindex(index=orden, columns=orden, fill_value=0)


def movimientos(antes: pd.DataFrame, ahora: pd.DataFrame, d0, d1) -> dict[str, pd.DataFrame]:
    d0, d1 = pd.Timestamp(d0).normalize(), pd.Timestamp(d1).normalize()
    ab = ahora[ahora["abandono"] & ahora["fecha_abandono"].between(d0 + pd.Timedelta(days=1), d1)]
    prev = set(antes.loc[antes["aprobado"], "id_sis"].dropna().astype(int)) if len(antes) else set()
    aprob = ahora[ahora["aprobado"] & ~ahora["id_sis"].fillna(-1).astype(int).isin(prev)]
    return {"abandonos": ab, "aprobados": aprob, "cambios": cambios_nivel(antes, ahora)}


_TIPOS = {"multiple": "Múltiple", "fisica": "Física", "intelectual": "Intelectual", "auditiva": "Auditiva",
          "visual": "Visual", "psicosocial": "Psicosocial", "alteracion desarrollo": "Alteración del desarrollo",
          "alteracion del desarrollo": "Alteración del desarrollo", "sordoceguera": "Sordoceguera",
          "talla baja": "Talla baja", "sin dato": "Sin dato", "": "Sin dato", "no aplica": "Sin dato",
          "sin informacion": "Sin dato"}


def tipo_limpio(v) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "Sin dato"
    p = _plano(v)
    if "," in p or ";" in p or " y " in f" {p} ":
        return "Múltiple"
    return _TIPOS.get(p, str(v).strip().capitalize())


ESTADOS_ENFOQUE = ["Aprobadas (≥ 70 %)", "Activas en ritmo", "Activas con rezago", "Matriculado inactivo",
                   "Abandono", "Otro estado"]


def rezago(df: pd.DataFrame) -> pd.Series:
    niv = df.get("nivel_estrategia", pd.Series(None, index=df.index))
    return df["activo"] & (niv.isin([C.NIVEL_ALTO, C.NIVEL_MEDIO]) |
                           (pd.to_numeric(df["icp"], errors="coerce") < RITMO_MINIMO))


def estado_enfoque(df: pd.DataFrame) -> pd.Series:
    import numpy as np
    r = rezago(df)
    return pd.Series(np.select(
        [df["aprobado"], df["activo"] & r, df["activo"] & df["en_ritmo"], df["abandono"] |
         df["estado_reporte"].eq(C.ABANDONO), df["estado_reporte"].eq(C.INACTIVO)],
        [ESTADOS_ENFOQUE[0], ESTADOS_ENFOQUE[2], ESTADOS_ENFOQUE[1], ESTADOS_ENFOQUE[4], ESTADOS_ENFOQUE[3]],
        default=ESTADOS_ENFOQUE[5]), index=df.index)


SIN_DISCAPACIDAD = "Sin discapacidad registrada"
POBLACION_DISCAPACIDAD, POBLACION_SDIS = "Personas con discapacidad", "Casos especiales SDIS"


def tipo_enfoque(df: pd.DataFrame) -> pd.Series:
    tipo = df.get("tipo_discapacidad", pd.Series("Sin dato", index=df.index)).map(tipo_limpio)
    disc = df.get("discapacidad", pd.Series("", index=df.index)).astype(str).eq("Sí")
    return tipo.where(disc, SIN_DISCAPACIDAD)


def poblacion_enfoque(df: pd.DataFrame, poblacion: str = POBLACION_DISCAPACIDAD) -> pd.DataFrame:
    sub = _base(df)
    if poblacion == POBLACION_SDIS:
        return sub[sub["caso_sdis"].fillna(False).astype(bool)] if "caso_sdis" in sub else sub.iloc[0:0]
    if "discapacidad" not in sub:
        return sub.iloc[0:0]
    return sub[sub["discapacidad"].astype(str).eq("Sí")]


def enfoque(df: pd.DataFrame, poblacion: str = POBLACION_DISCAPACIDAD) -> pd.DataFrame:
    if "discapacidad" not in df and poblacion == POBLACION_DISCAPACIDAD:
        return pd.DataFrame()
    sub = poblacion_enfoque(df, poblacion)
    if sub.empty:
        return pd.DataFrame()
    tipo = tipo_enfoque(sub)
    filas = []
    for t, g in sub.groupby(tipo):
        filas.append({"tipo": t, "personas": len(g), "activos": int(g["activo"].sum()),
                      "en_ritmo": int(g["en_ritmo"].sum()), "aprobados": int(g["aprobado"].sum()),
                      "abandonos": int(g["abandono"].sum()),
                      "nivel_alto": int(g.get("nivel_estrategia", pd.Series(dtype=object)).eq(C.NIVEL_ALTO).sum()),
                      "nivel_medio": int(g.get("nivel_estrategia", pd.Series(dtype=object)).eq(C.NIVEL_MEDIO).sum()),
                      "horas_promedio": float(g["horas_validas"].mean()),
                      "icp_promedio": float(pd.to_numeric(g.loc[g["activo"], "icp"], errors="coerce").mean())})
    return pd.DataFrame(filas).sort_values("personas", ascending=False)


def alertas_discapacidad(df: pd.DataFrame) -> pd.DataFrame:
    if "discapacidad" not in df:
        return df.iloc[0:0]
    sub = df[df["discapacidad"].astype(str).eq("Sí") & df["activo"]]
    return sub[rezago(sub)]


def enmascarar(t: pd.DataFrame, columnas, minimo: int | None = None) -> pd.DataFrame:
    minimo = C.MINIMO_CONTEO_SENSIBLE if minimo is None else minimo
    if minimo <= 1:
        return t
    t = t.copy()
    for c in columnas:
        if c in t:
            t[c] = [f"< {minimo}" if isinstance(v, (int, float)) and 0 < v < minimo else str(v) for v in t[c]]
    return t


def activos_por_periodo(act: pd.DataFrame, ids, periodo: str = "D") -> pd.DataFrame:
    if act is None or act.empty:
        return pd.DataFrame(columns=["periodo", "activos", "ingreso", "consumo", "asistencia"])
    a = act[act["id_sis"].isin(set(int(i) for i in ids))].copy()
    a["fecha"] = pd.to_datetime(a["fecha"]).dt.normalize()
    clave = {"D": a["fecha"], "W": a["fecha"] + pd.to_timedelta((6 - a["fecha"].dt.weekday) % 7, unit="D"),
             "M": a["fecha"].dt.to_period("M").dt.to_timestamp()}[periodo]
    a["periodo"] = clave
    t = a.groupby("periodo")["id_sis"].nunique().rename("activos").to_frame()
    for tipo in ("ingreso", "consumo", "asistencia"):
        t[tipo] = a[a["tipo"].eq(tipo)].groupby("periodo")["id_sis"].nunique()
    return t.fillna(0).astype(int).reset_index()


def _p(x) -> str:
    return "–" if x is None or x != x else f"{x * 100:.1f} %".replace(".", ",")


def _n(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def redactar(tipo: str, m: pd.DataFrame, previo: pd.DataFrame | None = None, semana: int | None = None) -> str:
    i = indicadores(m)
    if not i["enrolados"]:
        return ""
    est = _base(m)["estado_reporte"].value_counts()
    alto, inact = int(est.get(C.RIESGO_ALTO, 0)), int(est.get(C.INACTIVO, 0))
    ref = REFERENCIAS["retencion"][0]
    partes = [f"La retención es {_p(i['retencion'])} de {_n(i['enrolados'])} enrolados "
              f"({'por encima' if i['retencion'] >= ref else 'por debajo'} de la referencia de 65 %) y "
              f"{_p(i['en_ritmo_pct'])} avanza en ritmo frente a la línea base (ICP ≥ 60 %)"]
    if previo is not None and len(previo):
        ip = indicadores(previo)
        if ip["retencion"] is not None:
            d = (i["retencion"] - ip["retencion"]) * 100
            partes[-1] += f", {abs(d):.1f} pp {'más' if d >= 0 else 'menos'} que en el periodo anterior".replace(".", ",")
    partes[-1] += "."
    partes.append(f"Hay {_n(alto)} personas en Riesgo Deserción Alto y {_n(inact)} como Matriculado Inactivo "
                  f"({_p(inact / i['enrolados'])}), que son la prioridad de contacto de la cola de gestión.")
    b = _base(m)
    if "perfil" in b and "nivel" in b and len(b):
        t = b.groupby(["perfil", "nivel"]).agg(n=("en_ritmo", "size"), r=("en_ritmo", "mean"))
        t = t[t["n"] >= 20]
        if len(t) > 1:
            (p, nv), peor = t["r"].idxmin(), t["r"].min()
            partes.append(f"El mayor rezago está en {p} {nv} ({_p(peor)} en ritmo).")
    if i["abandonos"]:
        sin = int(b["abandono"].sum() - b.loc[b["abandono"], "causa_abandono"].isin(CAUSAS).sum())
        partes.append(f"Se registran {_n(i['abandonos'])} abandonos ({_p(i['desercion'])} de deserción)"
                      + (f", {_n(sin)} sin causa tipificada según la Estrategia 8.5." if sin else "."))
    if semana in DECISIONES_CORTE:
        partes.append(f"Decisión del corte S{semana}: {DECISIONES_CORTE[semana][0].lower()}"
                      f"{DECISIONES_CORTE[semana][1:]}")
    return " ".join(partes)
