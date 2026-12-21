from __future__ import annotations

import numpy as np
import pandas as pd

SQL_DETALLE = """
SELECT SAFE_CAST(incremental AS INT64)                                AS id_sis,
       CAST(course_name AS STRING)                                    AS curso,
       CAST(group_name AS STRING)                                     AS grupo_curso,
       LOWER(TRIM(CAST(component_category AS STRING)))                AS categoria,
       CAST(lesson_name AS STRING)                                    AS leccion,
       CAST(component_name AS STRING)                                 AS componente,
       CAST(component_id AS STRING)                                   AS componente_id,
       LOWER(CAST(is_completed AS STRING)) IN ('true', '1')           AS completo,
       SAFE_CAST(completed_date AS TIMESTAMP)                         AS fecha,
       SAFE_CAST(pedagogical_time AS FLOAT64)                         AS segundos
FROM `{ds}.VTD10_student_progress_detail`
WHERE {excluido} AND SAFE_CAST(incremental AS INT64) NOT IN ({excl})
"""

SQL_INSCRITOS = """
SELECT SAFE_CAST(incremental AS INT64)                 AS id_sis,
       CAST(course_name AS STRING)                     AS curso,
       ANY_VALUE(CAST(group_name AS STRING))           AS grupo_curso,
       MAX(SAFE_CAST(course_completed_status AS FLOAT64)) / 100 AS progreso,
       ANY_VALUE(CAST(progress_status AS STRING))      AS estado_sis
FROM `{ds}.VTD10_student_progress_per_course_summary`
WHERE {excluido} AND SAFE_CAST(incremental AS INT64) NOT IN ({excl})
GROUP BY id_sis, curso
"""


def curso_corto(nombre: str) -> str:
    t = str(nombre or "")
    return t.split(" - ", 1)[1].strip() if " - " in t else t


def por_persona(detalle: pd.DataFrame, inscritos: pd.DataFrame, cert: str, entregable: str,
                corte: pd.Timestamp | None = None) -> pd.DataFrame:
    d = detalle.copy()
    if len(d):
        d["fecha"] = pd.to_datetime(d["fecha"], utc=True, errors="coerce").dt.tz_convert("America/Bogota").dt.tz_localize(None)
        if corte is not None:
            d.loc[d["fecha"] >= pd.Timestamp(corte).normalize() + pd.Timedelta(days=1), "completo"] = False
        d["es_cert"] = d["leccion"].fillna("").str.contains(cert, case=False, regex=True)
        d["es_entregable"] = d["leccion"].fillna("").str.contains(entregable, case=False, regex=True)
    else:
        d = d.reindex(columns=list(d.columns) + ["es_cert", "es_entregable"])
    rec = d[d["categoria"].eq("resource")]
    total_rec = rec.groupby("curso")["componente_id"].nunique()
    con_entregable = set(d.loc[d["es_entregable"].astype(bool), "curso"])
    lec = d[d["categoria"].eq("lesson")]
    g = d.groupby(["id_sis", "curso"])
    p = pd.DataFrame({
        "grupo_curso": g["grupo_curso"].first(),
        "recursos_completados": rec[rec["completo"]].groupby(["id_sis", "curso"])["componente_id"].nunique(),
        "horas": rec[rec["completo"]].groupby(["id_sis", "curso"])["segundos"].sum() / 3600,
        "lecciones_completadas": lec[lec["completo"]].groupby(["id_sis", "curso"])["componente_id"].nunique(),
        "certificado": lec[lec["es_cert"] & lec["completo"]].groupby(["id_sis", "curso"])["completo"].any(),
        "fecha_certificado": lec[lec["es_cert"] & lec["completo"]].groupby(["id_sis", "curso"])["fecha"].min(),
        "llego_certificacion": d[d["es_cert"]].groupby(["id_sis", "curso"])["es_cert"].any(),
        "entregable_hecho": lec[lec["es_entregable"] & lec["completo"]].groupby(["id_sis", "curso"])["completo"].any(),
        "ultima_actividad": d[d["completo"]].groupby(["id_sis", "curso"])["fecha"].max(),
    }).reset_index() if len(d) else pd.DataFrame(columns=["id_sis", "curso"])
    ins = inscritos.copy() if inscritos is not None else pd.DataFrame(columns=["id_sis", "curso"])
    t = ins.merge(p, on=["id_sis", "curso"], how="outer", suffixes=("", "_det"))
    if "grupo_curso_det" in t:
        t["grupo_curso"] = t["grupo_curso"].fillna(t.pop("grupo_curso_det"))
    for c in ("recursos_completados", "lecciones_completadas"):
        t[c] = pd.to_numeric(t.get(c), errors="coerce").fillna(0).astype(int)
    t["horas"] = pd.to_numeric(t.get("horas"), errors="coerce").fillna(0.0).round(2)
    for c in ("certificado", "llego_certificacion", "entregable_hecho"):
        t[c] = t[c].astype(object).where(t[c].notna(), False).astype(bool) if c in t else False
    t["recursos_curso"] = t["curso"].map(total_rec).fillna(0).astype(int)
    t["pct_recursos"] = np.where(t["recursos_curso"] > 0, t["recursos_completados"] / t["recursos_curso"].clip(lower=1), np.nan)
    if "progreso" not in t:
        t["progreso"] = np.nan
    t["progreso"] = pd.to_numeric(t["progreso"], errors="coerce")
    t["con_actividad"] = t["recursos_completados"] > 0
    t["entregable"] = np.where(~t["curso"].isin(con_entregable), "No aplica",
                               np.where(t["entregable_hecho"], "Entregado", "Pendiente"))
    t["curso_corto"] = t["curso"].map(curso_corto)
    t["etapa"] = np.select([t["certificado"], t["llego_certificacion"], t["con_actividad"]],
                           ["Certificado", "En la certificación", "Con actividad"], "Sin actividad")
    return t.sort_values(["curso", "id_sis"]).reset_index(drop=True)


def recursos(detalle: pd.DataFrame, ids: set | None = None) -> pd.DataFrame:
    d = detalle[detalle["categoria"].eq("resource")]
    if ids is not None:
        d = d[d["id_sis"].isin(ids)]
    if d.empty:
        return pd.DataFrame(columns=["curso", "leccion", "recurso", "abrieron", "completaron", "horas"])
    r = d.groupby(["curso", "leccion", "componente"]).agg(
        abrieron=("id_sis", "nunique"),
        completaron=("id_sis", lambda s: s[d.loc[s.index, "completo"]].nunique()),
        horas=("segundos", lambda s: s[d.loc[s.index, "completo"]].sum() / 3600)).reset_index()
    r = r.rename(columns={"componente": "recurso"})
    r["curso"] = r["curso"].map(curso_corto)
    r["horas"] = r["horas"].round(1)
    return r.sort_values(["curso", "leccion", "recurso"]).reset_index(drop=True)


def certificados_por_id(t: pd.DataFrame) -> pd.Series:
    if t.empty:
        return pd.Series(dtype=bool)
    return t.groupby("id_sis")["certificado"].any()


def demo(ids: list[int], semilla: int = 5, hasta: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(semilla)
    cursos = {"Certificación Industria, nivel básico - Marketing": True,
              "Certificación Industria, nivel básico - Auxiliar de información y Servicio al cliente": False}
    lecciones = ["1. Consulta e integra fuentes de información", "2. Selecciona herramientas de IA",
                 "3. Consulta información de forma segura", "4. Prepárate y presenta tu certificación"]
    elegidos = list(rng.choice(ids, size=min(len(ids), 160), replace=False)) if ids else []
    det, ins = [], []
    for i, pid in enumerate(elegidos):
        curso = list(cursos)[i % 2]
        avance = rng.uniform(0, 1)
        ins.append({"id_sis": int(pid), "curso": curso, "grupo_curso": f"CI-{i % 4 + 1}", "progreso": round(avance, 2),
                    "estado_sis": "completado" if avance > .95 else "en_progreso"})
        base = (pd.Timestamp(hasta) if hasta is not None else pd.Timestamp("2026-12-21")).normalize() - pd.Timedelta(days=20)
        for j, lec in enumerate(lecciones):
            if avance < j / 5:
                break
            det.append({"id_sis": int(pid), "curso": curso, "grupo_curso": f"CI-{i % 4 + 1}", "categoria": "lesson",
                        "leccion": lec, "componente": lec, "componente_id": f"L{j}", "completo": avance > (j + 1) / 5,
                        "fecha": base + pd.Timedelta(days=j * 3), "segundos": 0})
            for k in range(3):
                det.append({"id_sis": int(pid), "curso": curso, "grupo_curso": f"CI-{i % 4 + 1}",
                            "categoria": "resource", "leccion": lec, "componente": f"Recurso {j + 1}.{k + 1}",
                            "componente_id": f"R{j}{k}", "completo": rng.uniform() < avance,
                            "fecha": base + pd.Timedelta(days=j * 3 + k), "segundos": rng.integers(600, 3600)})
        if avance > .85:
            det.append({"id_sis": int(pid), "curso": curso, "grupo_curso": f"CI-{i % 4 + 1}", "categoria": "lesson",
                        "leccion": "Certificación oficial (cierre de lección 4)",
                        "componente": "Certificación oficial (cierre de lección 4)", "componente_id": "LC",
                        "completo": avance > .9, "fecha": base + pd.Timedelta(days=14), "segundos": 0})
        if cursos[curso] and avance > .7:
            det.append({"id_sis": int(pid), "curso": curso, "grupo_curso": f"CI-{i % 4 + 1}", "categoria": "lesson",
                        "leccion": "Entregable: nivel básico - Marketing",
                        "componente": "Entregable: nivel básico - Marketing", "componente_id": "LE",
                        "completo": avance > .92, "fecha": base + pd.Timedelta(days=16), "segundos": 0})
    return pd.DataFrame(det), pd.DataFrame(ins)
