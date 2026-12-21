from __future__ import annotations

import re

import numpy as np
import pandas as pd

ID_SIS = re.compile(r"^[0-9a-fA-F]{24}$")
FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SIM1 = r"^\s*simulaci[oó]n\s*1\b"
SIM2 = r"^\s*simulaci[oó]n\s*2\b"
ENTREGADO = "Archivo entregado"
POR_VERIFICAR = "Archivo por verificar"
COMPLETO = "Completo"

COLUMNAS = ["id_sis", "curso_id", "curso", "programa", "seccion", "grupo_curso", "capitulo", "leccion", "tipo_fila",
            "actividad", "tipo_recurso", "estado", "avance_registrado", "nota_simulacion", "fecha_completado",
            "segundos", "id_intento_entregable", "fecha_intento_entregable", "estado_intento_entregable",
            "estado_calificacion_entregable", "fuente_padron"]

_FUNCIONES = r"""
CREATE TEMP FUNCTION normalizar_aux(valor STRING) AS (
  TRIM(REGEXP_REPLACE(REGEXP_REPLACE(NORMALIZE_AND_CASEFOLD(COALESCE(valor, ''), NFD), r'\p{M}', ''),
                      r'[^a-z0-9]+', ' '))
);
CREATE TEMP FUNCTION es_certificacion_auxiliar(programa STRING, curso STRING) AS (
  REGEXP_CONTAINS(normalizar_aux(programa), r'\bauxiliar\b.*\bservicios?\b.*\bcliente\b')
  AND REGEXP_CONTAINS(normalizar_aux(curso), r'\bcertificacion(?:es)?\b')
  AND REGEXP_CONTAINS(normalizar_aux(curso), r'\bindustria\b')
  AND REGEXP_CONTAINS(normalizar_aux(curso), r'\bbasico\b')
  AND NOT REGEXP_CONTAINS(normalizar_aux(curso), r'\bmarketing\b')
);
-- Todos los cursos de Certificación Industria, de cualquier nivel y programa (dic-2026), más el de Marketing por su ID.
CREATE TEMP FUNCTION es_certificacion(course_id STRING, programa STRING, curso STRING, id_marketing STRING) AS (
  course_id = id_marketing OR es_certificacion_auxiliar(programa, curso)
  OR REGEXP_CONTAINS(normalizar_aux(curso), r'\bcertificacion(?:es)?\b.*\bindustria\b')
);
"""

_PADRON = """
CREATE OR REPLACE TEMP TABLE _SESSION.ci_detalle AS
SELECT course_id, course_name, user_id, SAFE_CAST(incremental AS INT64) AS incremental,
       program_id, program_name, section_name, group_id, group_name,
       chapter_id, chapter_name, lesson_id, lesson_name, resource_id, resource_name, resource_category,
       statistic_id, is_completed, completed_status, completed_date, last_updated_statistics,
       SAFE_CAST(pedagogical_time AS FLOAT64) AS segundos
FROM `{vistas}.VTD10_student_progress_detail`
WHERE course_id IS NOT NULL AND es_certificacion(course_id, program_name, course_name, v_curso_marketing)
  AND SAFE_CAST(incremental AS INT64) NOT IN ({excl}){sin_eliminados};

CREATE OR REPLACE TEMP TABLE _SESSION.ci_padron AS
SELECT DISTINCT course_id, course_name, user_id, incremental, program_id, program_name, section_name, group_id,
       group_name, 2 AS prioridad
FROM _SESSION.ci_detalle WHERE user_id IS NOT NULL;

BEGIN
  INSERT INTO _SESSION.ci_padron
  SELECT DISTINCT course_id, course_name, user_id, SAFE_CAST(incremental AS INT64), program_id, program_name,
         section_name, group_id, group_name, 1
  FROM `{vistas}.VTD10_student_progress_per_course_summary`
  WHERE user_id IS NOT NULL AND course_id IS NOT NULL
    AND es_certificacion(course_id, program_name, course_name, v_curso_marketing)
    AND SAFE_CAST(incremental AS INT64) NOT IN ({excl}){sin_eliminados};
EXCEPTION WHEN ERROR THEN
  SET v_fuente_padron = 'Detalle del curso';
END;
"""

_COMUN = """
estudiantes AS (
  SELECT * EXCEPT (prioridad) FROM _SESSION.ci_padron
  QUALIFY ROW_NUMBER() OVER (PARTITION BY course_id, user_id, COALESCE(program_id, ''), COALESCE(group_id, '')
                             ORDER BY prioridad, incremental) = 1
),
elementos AS (
  SELECT course_id, chapter_id, chapter_name, lesson_id, lesson_name, resource_id, resource_name, resource_category,
         CASE WHEN course_id = v_curso_marketing THEN COALESCE(resource_id, '') = v_recurso_entregable_marketing
              ELSE REGEXP_CONTAINS(normalizar_aux(COALESCE(resource_name, lesson_name)), r'^(?:tarea\\s+)?entregable\\b')
         END AS es_entregable
  FROM _SESSION.ci_detalle WHERE lesson_id IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (PARTITION BY course_id, COALESCE(chapter_id, ''), lesson_id, COALESCE(resource_id, '')
                             ORDER BY last_updated_statistics DESC, resource_name, lesson_name) = 1
),
entregable_auxiliar AS (
  SELECT * FROM elementos WHERE course_id <> v_curso_marketing AND es_entregable
  QUALIFY ROW_NUMBER() OVER (PARTITION BY course_id ORDER BY IF(resource_id IS NULL, 1, 0), lesson_id, resource_id) = 1
),
catalogo AS (
  SELECT course_id, chapter_id, chapter_name, lesson_id, lesson_name, resource_id, resource_name, resource_category,
         IF(resource_id IS NULL, 'Lección', 'Recurso') AS tipo_fila
  FROM elementos WHERE NOT es_entregable
  UNION ALL
  SELECT p.course_id, t.chapter_id, t.chapter_name, t.lesson_id, t.lesson_name,
         IF(p.course_id = v_curso_marketing, v_recurso_entregable_marketing, t.resource_id),
         CASE WHEN p.course_id = v_curso_marketing THEN 'Entregable: nivel básico - Marketing'
              ELSE COALESCE(t.resource_name, t.lesson_name,
                            'Entregable: nivel básico - Auxiliar de información y servicio al cliente') END,
         'entregable', 'Entregable'
  FROM (SELECT DISTINCT course_id FROM _SESSION.ci_padron) AS p
  LEFT JOIN entregable_auxiliar AS t ON t.course_id = p.course_id
),
avance_reciente AS (
  SELECT * FROM _SESSION.ci_detalle WHERE lesson_id IS NOT NULL AND user_id IS NOT NULL
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY course_id, user_id, COALESCE(program_id, ''), COALESCE(group_id, ''), COALESCE(chapter_id, ''),
                 lesson_id, COALESCE(resource_id, '')
    ORDER BY last_updated_statistics DESC, completed_date DESC, statistic_id DESC) = 1
)"""

_INTENTOS = """,
ids_simulacion AS (
  SELECT DISTINCT statistic_id FROM avance_reciente
  WHERE resource_category = 'simulacrum' AND statistic_id IS NOT NULL
),
notas_simulacion AS (
  SELECT sim.statistic_id, STRING_AGG(DISTINCT NULLIF(TRIM(s.NOTE_SCORE), ''), ' | ') AS nota_simulacion
  FROM ids_simulacion AS sim JOIN `{crudo}.ETD100201_statistics` AS s ON s._ID = sim.statistic_id
  GROUP BY sim.statistic_id
),
notas_intento_simulacion AS (
  SELECT av.statistic_id, REGEXP_REPLACE(CAST(a.RESULTS_SCORE AS STRING), r'\\.0$', '') AS nota_intento
  FROM avance_reciente AS av
  JOIN `{crudo}.ETD100175_academic_resource_attempt` AS a ON a.USER = av.user_id
  LEFT JOIN `{crudo}.ETD100181_academic_resource_config` AS cfg ON cfg._ID = a.ACADEMIC_RESOURCE_CONFIG
  WHERE av.resource_category = 'simulacrum' AND av.statistic_id IS NOT NULL AND a.DELETED IS NOT TRUE
    AND a.RESULTS_STATUS = 'ended' AND a.RESULTS_SCORE IS NOT NULL
    AND (av.resource_id IN (cfg._ID, cfg.ACADEMIC_RESOURCE)
         OR (av.completed_date IS NOT NULL
             AND ABS(TIMESTAMP_DIFF(COALESCE(a.UPDATED_AT, a.CREATED_AT), av.completed_date, SECOND)) <= 10))
  QUALIFY ROW_NUMBER() OVER (
    PARTITION BY av.statistic_id
    ORDER BY IF(av.resource_id IN (cfg._ID, cfg.ACADEMIC_RESOURCE), 0, 1),
             IF(av.completed_date IS NOT NULL,
                ABS(TIMESTAMP_DIFF(COALESCE(a.UPDATED_AT, a.CREATED_AT), av.completed_date, SECOND)), 999999),
             COALESCE(a.UPDATED_AT, a.CREATED_AT) DESC, a._ID DESC) = 1
),
configs_ronda_entregable AS (
  SELECT DISTINCT e.course_id, c._ID AS id_config
  FROM estudiantes AS e
  JOIN `{crudo}.ETD100175_academic_resource_attempt` AS a ON a.USER = e.user_id
  JOIN `{crudo}.ETD100181_academic_resource_config` AS c ON c._ID = a.ACADEMIC_RESOURCE_CONFIG
  WHERE a.DELETED IS NOT TRUE AND c.DELETED IS NOT TRUE
    AND c.SOURCE_CONFIG_CATEGORY = v_categoria_config_entregable
    AND c.CREATED_AT >= TIMESTAMP(v_configs_desde, 'America/Bogota')
    AND a.CREATED_AT >= TIMESTAMP(v_entregables_desde, 'America/Bogota')
),
configuraciones_entregable AS (
  SELECT v_curso_marketing AS course_id, v_config_entregable_marketing AS id_config
  UNION DISTINCT
  SELECT DISTINCT e.course_id, c._ID
  FROM `{crudo}.ETD100181_academic_resource_config` AS c
  CROSS JOIN UNNEST([c._ID, c.ACADEMIC_RESOURCE]) AS id_recurso
  JOIN entregable_auxiliar AS e ON e.resource_id = id_recurso
  WHERE c.DELETED IS NOT TRUE
  UNION DISTINCT
  SELECT course_id, id_config FROM configs_ronda_entregable
),
intentos_referencia AS (
  SELECT c.course_id, a.USER AS user_id, a._ID AS id_intento, a.CREATED_AT AS creado_en,
         a.RESULTS_STATUS AS estado_intento, a.RESULTS_QUALIFICATION_STATUS AS estado_calificacion
  FROM configuraciones_entregable AS c
  JOIN `{crudo}.ETD100175_academic_resource_attempt` AS a ON a.ACADEMIC_RESOURCE_CONFIG = c.id_config
  WHERE a.DELETED IS NOT TRUE AND a.CREATED_AT >= TIMESTAMP(v_entregables_desde, 'America/Bogota')
  QUALIFY ROW_NUMBER() OVER (PARTITION BY c.course_id, a.USER
                             ORDER BY COALESCE(a.UPDATED_AT, a.CREATED_AT) DESC, a._ID DESC) = 1
)"""

_SELECT = """
SELECT e.incremental AS id_sis, e.course_id AS curso_id, e.course_name AS curso, e.program_name AS programa,
       e.section_name AS seccion, e.group_name AS grupo_curso, c.chapter_name AS capitulo, c.lesson_name AS leccion,
       c.tipo_fila, COALESCE(c.resource_name, c.lesson_name) AS actividad, c.resource_category AS tipo_recurso,
       CASE
         WHEN c.tipo_fila = 'Entregable' AND {entregado} THEN 'Archivo entregado'
         WHEN c.tipo_fila = 'Entregable' THEN 'Archivo por verificar'
         WHEN a.user_id IS NULL THEN 'Sin registro de avance'
         WHEN a.is_completed IS TRUE THEN 'Completo'
         WHEN a.completed_status > 0 THEN 'En progreso'
         WHEN a.is_completed IS FALSE OR a.completed_status = 0 THEN 'Sin completar'
         ELSE 'Sin estado reportado'
       END AS estado,
       a.completed_status AS avance_registrado,
       {nota} AS nota_simulacion,
       DATETIME(a.completed_date, 'America/Bogota') AS fecha_completado,
       a.segundos,
       {intento} AS id_intento_entregable,
       {fecha_intento} AS fecha_intento_entregable,
       {estado_intento} AS estado_intento_entregable,
       {calif} AS estado_calificacion_entregable,
       v_fuente_padron AS fuente_padron
FROM estudiantes AS e
JOIN catalogo AS c ON c.course_id = e.course_id
LEFT JOIN avance_reciente AS a
  ON a.course_id = e.course_id AND a.user_id = e.user_id
  AND COALESCE(a.program_id, '') = COALESCE(e.program_id, '') AND COALESCE(a.group_id, '') = COALESCE(e.group_id, '')
  AND COALESCE(a.chapter_id, '') = COALESCE(c.chapter_id, '') AND a.lesson_id = c.lesson_id
  AND COALESCE(a.resource_id, '') = COALESCE(c.resource_id, '')
{joins}
ORDER BY programa, seccion, grupo_curso, id_sis, IF(c.tipo_fila = 'Entregable', 1, 0), capitulo, leccion,
         IF(c.tipo_fila = 'Lección', 0, 1), actividad
"""

_JOINS_INTENTOS = """LEFT JOIN notas_simulacion AS n ON n.statistic_id = a.statistic_id AND c.resource_category = 'simulacrum'
LEFT JOIN notas_intento_simulacion AS nis ON nis.statistic_id = a.statistic_id AND c.resource_category = 'simulacrum'
LEFT JOIN intentos_referencia AS i ON i.course_id = e.course_id AND i.user_id = e.user_id AND c.tipo_fila = 'Entregable'"""


def _texto(v: str) -> str:
    return "'" + str(v).replace("\\", "").replace("'", "") + "'"


def sql_reporte(vistas: str, crudo: str | None, ids: dict, excl: str) -> str:
    completo = bool(crudo) and all(ID_SIS.match(ids.get(k) or "") for k in
                                   ("curso_marketing", "recurso_entregable_marketing", "config_entregable_marketing",
                                    "categoria_config_entregable"))
    for k in ("curso_marketing", "recurso_entregable_marketing"):
        if ids.get(k) and not ID_SIS.match(ids[k]):
            raise ValueError(f"El ID {k} no tiene el formato del SIS (24 caracteres hexadecimales).")
    desde = {k: (ids.get(k) if FECHA.match(ids.get(k) or "") else d)
             for k, d in (("entregables_desde", "2026-12-07"), ("configs_desde", "2026-12-01"))}
    dec = "\n".join([
        f"DECLARE v_curso_marketing STRING DEFAULT {_texto(ids.get('curso_marketing') or '')};",
        f"DECLARE v_recurso_entregable_marketing STRING DEFAULT {_texto(ids.get('recurso_entregable_marketing') or '')};",
        f"DECLARE v_config_entregable_marketing STRING DEFAULT {_texto(ids.get('config_entregable_marketing') or '')};",
        f"DECLARE v_categoria_config_entregable STRING DEFAULT {_texto(ids.get('categoria_config_entregable') or '')};",
        f"DECLARE v_entregables_desde DATE DEFAULT DATE {_texto(desde['entregables_desde'])};",
        f"DECLARE v_configs_desde DATE DEFAULT DATE {_texto(desde['configs_desde'])};",
        "DECLARE v_fuente_padron STRING DEFAULT 'Resumen y detalle del curso';"])
    sin_eliminados = (f"\n  AND COALESCE(CAST(group_id AS STRING), '') NOT IN (SELECT CAST(_ID AS STRING) FROM "
                      f"`{crudo}.ETD100100_structure` WHERE DELETED IS NOT FALSE AND _ID IS NOT NULL)" if crudo else "")
    cuerpo = _PADRON.format(vistas=vistas, excl=excl, sin_eliminados=sin_eliminados)
    if completo:
        with_ = "WITH" + _COMUN + _INTENTOS.format(crudo=crudo)
        sel = _SELECT.format(entregado="i.id_intento IS NOT NULL", nota="COALESCE(n.nota_simulacion, nis.nota_intento)",
                             intento="i.id_intento", fecha_intento="DATETIME(i.creado_en, 'America/Bogota')",
                             estado_intento="i.estado_intento", calif="i.estado_calificacion", joins=_JOINS_INTENTOS)
    else:
        with_ = "WITH" + _COMUN
        sel = _SELECT.format(entregado="a.is_completed IS TRUE", nota="CAST(NULL AS STRING)",
                             intento="CAST(NULL AS STRING)", fecha_intento="CAST(NULL AS DATETIME)",
                             estado_intento="CAST(NULL AS STRING)", calif="CAST(NULL AS STRING)", joins="")
    return dec + "\n" + _FUNCIONES + cuerpo + "\n" + with_ + sel + ";"


def curso_corto(nombre: str) -> str:
    t = str(nombre or "")
    prog = t.split(" - ", 1)[1].strip() if " - " in t else t
    m = re.search(r"nivel\s+([a-záéíóúñ]+)", t, re.I)
    return f"{prog} ({m.group(1).lower()})" if m else prog


ORDEN_NIVELES = {"básico": 1, "basico": 1, "intermedio": 2, "avanzado": 3}


def orden_nivel(nivel_ci: str) -> tuple[int, str]:
    n = str(nivel_ci or "").lower().replace("nivel ", "").strip()
    return (ORDEN_NIVELES.get(n, 9), n)


def nivel(nombre: str) -> str:
    m = re.search(r"nivel\s+([a-záéíóúñ]+)", str(nombre or ""), re.I)
    return f"Nivel {m.group(1).lower()}" if m else "Sin nivel"


def _nota(v) -> float:
    nums = [float(x) for x in re.findall(r"\d+(?:[.,]\d+)?", str(v or "").replace(",", "."))
            if not re.search(r"\d{4}-\d{2}-\d{2}", str(v))]
    nums = [x for x in nums if 0 <= x <= 100]
    return max(nums) if nums else np.nan


def preparar(rep: pd.DataFrame, corte: pd.Timestamp | None = None) -> pd.DataFrame:
    r = rep.reindex(columns=COLUMNAS).copy()
    r["id_sis"] = pd.to_numeric(r["id_sis"], errors="coerce").astype("Int64")
    for c in ("fecha_completado", "fecha_intento_entregable"):
        r[c] = pd.to_datetime(r[c], errors="coerce")
        if getattr(r[c].dt, "tz", None) is not None:
            r[c] = r[c].dt.tz_localize(None)
    r["segundos"] = pd.to_numeric(r["segundos"], errors="coerce").fillna(0.0)
    r["nota"] = r["nota_simulacion"].map(_nota)
    if corte is not None:
        limite = pd.Timestamp(corte).normalize() + pd.Timedelta(days=1)
        tarde = r["fecha_completado"] >= limite
        r.loc[tarde & r["estado"].eq(COMPLETO), "estado"] = "Sin completar"
        r.loc[tarde, "nota"] = np.nan
        tarde_e = r["tipo_fila"].eq("Entregable") & (r["fecha_intento_entregable"] >= limite)
        r.loc[tarde_e, "estado"] = POR_VERIFICAR
    r["completo"] = r["estado"].eq(COMPLETO)
    r["curso_corto"] = r["curso"].map(curso_corto)
    r["nivel_ci"] = r["curso"].map(nivel)
    return r


def por_persona(rep: pd.DataFrame, cert: str, corte: pd.Timestamp | None = None) -> pd.DataFrame:
    r = preparar(rep, corte)
    if r.empty:
        return pd.DataFrame(columns=["id_sis", "curso", "certificado"])
    act = r[r["tipo_fila"].ne("Entregable")]
    es_cert = act["tipo_fila"].eq("Lección") & act["actividad"].fillna("").str.contains(cert, case=False, regex=True)
    s1 = act["actividad"].fillna("").str.contains(SIM1, case=False, regex=True)
    s2 = act["actividad"].fillna("").str.contains(SIM2, case=False, regex=True)
    rec = act["tipo_fila"].eq("Recurso")
    ent = r[r["tipo_fila"].eq("Entregable")]
    k = ["id_sis", "curso"]
    g = act.groupby(k)
    p = pd.DataFrame({
        "curso_id": g["curso_id"].first(), "programa": g["programa"].first(), "seccion": g["seccion"].first(),
        "grupo_curso": g["grupo_curso"].first(), "curso_corto": g["curso_corto"].first(),
        "nivel_ci": g["nivel_ci"].first(),
        "actividades": g.size(), "actividades_completas": g["completo"].sum(),
        "recursos_curso": act[rec].groupby(k).size(),
        "recursos_completados": act[rec & act["completo"]].groupby(k).size(),
        "horas": act[act["completo"]].groupby(k)["segundos"].sum() / 3600,
        "leccion_certificacion": act[es_cert & act["completo"]].groupby(k)["completo"].any(),
        "fecha_leccion_cert": act[es_cert & act["completo"]].groupby(k)["fecha_completado"].max(),
        "simulacion_1": act[s1 & act["completo"]].groupby(k)["completo"].any(),
        "simulacion_2": act[s2 & act["completo"]].groupby(k)["completo"].any(),
        "nota_simulacion_1": act[s1].groupby(k)["nota"].max(),
        "nota_simulacion_2": act[s2].groupby(k)["nota"].max(),
        "ultima_actividad": act[act["completo"]].groupby(k)["fecha_completado"].max(),
    })
    if not ent.empty:
        ge = ent.groupby(k)
        p = p.join(pd.DataFrame({"entregable_hecho": ge["estado"].apply(lambda e: e.eq(ENTREGADO).any()),
                                 "fecha_entregable": ge["fecha_intento_entregable"].max(),
                                 "estado_calificacion": ge["estado_calificacion_entregable"].first()}), how="outer")
    p = p.reset_index()
    for c in ("actividades", "actividades_completas", "recursos_curso", "recursos_completados"):
        p[c] = pd.to_numeric(p.get(c), errors="coerce").fillna(0).astype(int)
    p["horas"] = pd.to_numeric(p.get("horas"), errors="coerce").fillna(0.0).round(2)
    for c in ("leccion_certificacion", "simulacion_1", "simulacion_2", "entregable_hecho"):
        p[c] = p[c].astype(object).where(p[c].notna(), False).astype(bool) if c in p else False
    for c in ("fecha_entregable", "estado_calificacion"):
        if c not in p:
            p[c] = pd.NaT if c.startswith("fecha") else None
    cursos_con_entregable = set(ent["curso"])
    p["aplica_entregable"] = p["curso"].isin(cursos_con_entregable)
    p["entregable"] = np.where(~p["aplica_entregable"], "No aplica",
                               np.where(p["entregable_hecho"], "Entregado", "Pendiente"))
    p["avance"] = np.where(p["actividades"] > 0, p["actividades_completas"] / p["actividades"].clip(lower=1), 0.0)
    p["pct_recursos"] = np.where(p["recursos_curso"] > 0, p["recursos_completados"] / p["recursos_curso"].clip(lower=1),
                                 np.nan)
    p["con_actividad"] = p["actividades_completas"] > 0
    p["avance_cero"] = ~p["con_actividad"]
    p["certificado"] = p["leccion_certificacion"] & (p["entregable_hecho"] | ~p["aplica_entregable"])
    p["fecha_certificado"] = p[["fecha_leccion_cert", "fecha_entregable"]].max(axis=1).where(p["certificado"])
    p["falta_entregable"] = p["simulacion_2"] & p["aplica_entregable"] & ~p["entregable_hecho"]
    p["etapa"] = np.select(
        [p["certificado"], p["falta_entregable"], p["simulacion_2"] | p["leccion_certificacion"], p["con_actividad"]],
        ["Certificado", "Falta entregable", "Falta cierre", "En curso"], "Sin avance")
    return p.sort_values(["curso", "id_sis"]).reset_index(drop=True)


def resumen(p: pd.DataFrame) -> dict:
    u = lambda m: int(p.loc[m, "id_sis"].nunique()) if len(p) else 0
    return {"inscritos": u(p["id_sis"].notna()), "con_actividad": u(p["con_actividad"]),
            "certificados": u(p["certificado"]), "simulacion_1": u(p["simulacion_1"]),
            "simulacion_2": u(p["simulacion_2"]), "falta_entregable": u(p["falta_entregable"]),
            "avance_cero": u(p["avance_cero"]), "entregaron": u(p["entregable"].eq("Entregado")),
            "aplica_entregable": u(p["aplica_entregable"])}


def actividades(rep: pd.DataFrame, ids: set | None = None, corte: pd.Timestamp | None = None) -> pd.DataFrame:
    r = preparar(rep, corte)
    if ids is not None:
        r = r[r["id_sis"].isin(ids)]
    if r.empty:
        return pd.DataFrame(columns=["curso", "capitulo", "leccion", "tipo_fila", "actividad", "tipo_recurso"])
    k = ["curso_corto", "capitulo", "leccion", "tipo_fila", "actividad", "tipo_recurso"]
    t = r.pivot_table(index=k, columns="estado", values="id_sis", aggfunc="nunique", fill_value=0, dropna=False)
    t = t.loc[t.sum(axis=1) > 0]
    extra = r.groupby(k, dropna=False).agg(personas=("id_sis", "nunique"),
                                           horas=("segundos", lambda s: s[r.loc[s.index, "completo"]].sum() / 3600),
                                           nota_promedio=("nota", "mean"))
    t = t.join(extra).reset_index().rename(columns={"curso_corto": "curso"})
    t["horas"] = t["horas"].round(1)
    completos = t[COMPLETO] if COMPLETO in t else t.get(ENTREGADO, 0)
    t["pct_completo"] = (completos if not isinstance(completos, int) else 0) / t["personas"].clip(lower=1)
    if ENTREGADO in t:
        e = t["tipo_fila"].eq("Entregable")
        t.loc[e, "pct_completo"] = t.loc[e, ENTREGADO] / t.loc[e, "personas"].clip(lower=1)
    return t


def certificados_por_id(p: pd.DataFrame) -> pd.Series:
    if p.empty:
        return pd.Series(dtype=bool)
    return p.groupby("id_sis")["certificado"].any()


def demo(ids: list[int], semilla: int = 5, hasta: pd.Timestamp | None = None) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    base = (pd.Timestamp(hasta) if hasta is not None else pd.Timestamp("2026-12-21")).normalize() - pd.Timedelta(days=20)
    cursos = [("Certificación Industria, nivel básico - Marketing", "Marketing digital y finanzas con enfoque en IA", "M"),
              ("Certificación Industria, nivel básico - Auxiliar de información y servicio al cliente",
               "Auxiliar de información y servicio al cliente con enfoque en IA", "A")]
    plan = [("1. Fundamentos", "1. Consulta e integra fuentes de información",
             [("Bienvenida y fuentes", "video"), ("Tu ruta de acceso a Google Skills", "document")]),
            ("1. Fundamentos", "2. Selecciona herramientas de IA",
             [("Explora Gemini Enterprise en Google Skills", "document"), ("Simulación 1", "simulacrum")]),
            ("1. Fundamentos", "3. Consulta información de forma segura",
             [("Consulta segura de información", "video"), ("Simulación 2", "simulacrum")]),
            ("1. Fundamentos", "4. Prepárate y presenta tu certificación",
             [("Pon a prueba tu preparación final", "exercise")]),
            ("1. Fundamentos", "Certificación oficial (cierre de lección 4)", [])]
    filas = []
    elegidos = list(rng.choice(ids, size=min(len(ids), 165), replace=False)) if ids else []
    for i, pid in enumerate(elegidos):
        curso, programa, letra = cursos[0] if i % 5 < 3 else cursos[1]
        if i % 7 == 0:
            curso, letra = curso.replace("nivel básico", "nivel intermedio"), letra + "I"
        grupo = f"{letra}01{i % 6 + 1:02d}-CI"
        avance = rng.uniform(0, 1.1)
        paso = 0
        for cap, lec, recursos in plan:
            for nombre, tipo in [(lec, None)] + recursos:
                paso += 1
                umbral = paso / 12
                hecho = avance > umbral
                registro = avance > umbral - .15
                estado = COMPLETO if hecho else ("En progreso" if registro else "Sin registro de avance")
                filas.append({"id_sis": int(pid), "curso_id": f"c{letra}", "curso": curso, "programa": programa,
                              "seccion": f"Certificación {grupo[:5]}", "grupo_curso": grupo, "capitulo": cap,
                              "leccion": lec, "tipo_fila": "Lección" if tipo is None else "Recurso",
                              "actividad": nombre, "tipo_recurso": tipo, "estado": estado,
                              "avance_registrado": 100.0 if hecho else (50.0 if registro else None),
                              "nota_simulacion": (str(float(rng.choice([50, 62.5, 75, 87.5, 100])))
                                                  if hecho and tipo == "simulacrum" else None),
                              "fecha_completado": base + pd.Timedelta(days=paso) if hecho else None,
                              "segundos": float(rng.integers(600, 3600)) if hecho and tipo else 0.0,
                              "fuente_padron": "Demostración"})
        entregado = avance > .95 and rng.uniform() < .6
        filas.append({"id_sis": int(pid), "curso_id": f"c{letra}", "curso": curso, "programa": programa,
                      "seccion": f"Certificación {grupo[:5]}", "grupo_curso": grupo, "capitulo": "1. Fundamentos",
                      "leccion": "Entregable", "tipo_fila": "Entregable",
                      "actividad": f"Entregable: nivel básico - {curso_corto(curso)}", "tipo_recurso": "entregable",
                      "estado": ENTREGADO if entregado else POR_VERIFICAR,
                      "id_intento_entregable": f"demo{i}" if entregado else None,
                      "fecha_intento_entregable": base + pd.Timedelta(days=14) if entregado else None,
                      "estado_intento_entregable": "started" if entregado else None,
                      "estado_calificacion_entregable": "pending" if entregado else None,
                      "fuente_padron": "Demostración"})
    return pd.DataFrame(filas).reindex(columns=COLUMNAS)
