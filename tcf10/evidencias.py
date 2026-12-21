from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

SIN_DATO = "N.A."
TIEMPO_CERO = "0h 0m 0s"
COLS_BASE = ["ID", "Estudiantes", "Última conexión"]

SQL_CURSOS = """
SELECT CAST(component_id AS STRING) AS curso_id, ANY_VALUE(component_name) AS curso,
       COUNT(DISTINCT SAFE_CAST(incremental AS INT64)) AS personas
FROM `{ds}.VTD10_student_progress_course`
WHERE SAFE_CAST(incremental AS INT64) NOT IN ({excl})
  AND {medible}
GROUP BY curso_id
ORDER BY curso
"""

SQL_LECCIONES = """
SELECT CAST(lesson_id AS STRING)  AS leccion_id,
       ANY_VALUE(lesson_name)     AS leccion,
       MIN(CAST(chapter_id AS STRING)) AS capitulo_id,
       APPROX_QUANTILES(UNIX_SECONDS(SAFE_CAST(completed_date AS TIMESTAMP)), 2)[SAFE_OFFSET(1)] AS mediana_completado
FROM `{ds}.VTD10_student_progress_detail`
WHERE CAST(course_id AS STRING) = @curso
GROUP BY leccion_id
"""

SQL_AVANCE = """
WITH d AS (
  SELECT SAFE_CAST(incremental AS INT64)                               AS id_sis,
         CAST(lesson_id AS STRING)                                     AS leccion_id,
         NULLIF(CAST(resource_id AS STRING), '') IS NULL               AS es_leccion,
         LOWER(CAST(is_completed AS STRING)) IN ('true', '1')          AS completo,
         SAFE_CAST(completed_status AS FLOAT64)                        AS estado,
         SAFE_CAST(pedagogical_time AS FLOAT64)                        AS tiempo
  FROM `{ds}.VTD10_student_progress_detail`
  WHERE CAST(course_id AS STRING) = @curso
    AND SAFE_CAST(incremental AS INT64) IN UNNEST(@ids)
)
SELECT id_sis, leccion_id,
       MAX(IF(es_leccion, estado, NULL))                    AS progreso_leccion,
       MAX(IF(es_leccion, tiempo, NULL))                    AS tiempo_leccion,
       COUNTIF(NOT es_leccion)                              AS recursos,
       COUNTIF(NOT es_leccion AND completo)                 AS recursos_completados,
       SUM(IF(NOT es_leccion AND completo, tiempo, 0))      AS tiempo_recursos
FROM d
GROUP BY id_sis, leccion_id
"""

SQL_RESUMEN = """
SELECT SAFE_CAST(incremental AS INT64)                         AS id_sis,
       ANY_VALUE(student_name)                                  AS nombre_sis,
       MAX(SAFE_CAST(course_completed_status AS FLOAT64))       AS progreso_curso,
       MAX(SAFE_CAST(pedagogical_time AS FLOAT64))              AS tiempo_curso
FROM `{ds}.VTD10_student_progress_course`
WHERE CAST(component_id AS STRING) = @curso
  AND SAFE_CAST(incremental AS INT64) IN UNNEST(@ids)
GROUP BY id_sis
"""

SQL_CONEXION = """
SELECT SAFE_CAST(incremental AS INT64) AS id_sis, MAX(SAFE_CAST(login_dates AS DATETIME)) AS ultima_conexion
FROM `{ds}.VTD10_student_login_activity`
WHERE SAFE_CAST(incremental AS INT64) IN UNNEST(@ids)
GROUP BY id_sis
"""


def tiempo(segundos) -> str:
    if segundos is None or pd.isna(segundos):
        return TIEMPO_CERO
    s = int(round(max(float(segundos), 0)))
    return f"{s // 3600}h {s % 3600 // 60}m {s % 60}s"


def porcentaje(valor) -> str:
    if valor is None or pd.isna(valor):
        return SIN_DATO
    return f"{int(float(valor) + 0.5)}%"


def a_escala_100(s: pd.Series) -> pd.Series:
    s = pd.to_numeric(s, errors="coerce")
    return s * 100 if s.notna().any() and s.max() <= 1.0 else s


def ordenar_lecciones(lecciones: pd.DataFrame, criterio: str = "id") -> pd.DataFrame:
    l = lecciones.copy()
    if criterio == "fecha":
        return l.sort_values(["mediana_completado", "capitulo_id", "leccion_id"], na_position="last")
    return l.sort_values(["capitulo_id", "leccion_id"])


def _titulos_unicos(nombres: list[str]) -> list[str]:
    vistos: dict[str, int] = {}
    out = []
    for n in nombres:
        n = str(n) if isinstance(n, str) and n.strip() else "Lección sin nombre"
        vistos[n] = vistos.get(n, 0) + 1
        out.append(n if vistos[n] == 1 else f"{n} ({vistos[n]})")
    return out


def armar_tabla(curso: str, lecciones: pd.DataFrame, resumen: pd.DataFrame, avance: pd.DataFrame,
                conexion: pd.DataFrame, nombres: dict | None = None, criterio: str = "id") -> pd.DataFrame:
    nombres = nombres or {}
    lec = ordenar_lecciones(lecciones, criterio).reset_index(drop=True)
    lec["titulo"] = _titulos_unicos(lec["leccion"].tolist())
    r = resumen.drop_duplicates("id_sis").copy()
    r["id_sis"] = pd.to_numeric(r["id_sis"], errors="coerce").astype("Int64")
    r = r.dropna(subset=["id_sis"])
    con = conexion.drop_duplicates("id_sis").set_index("id_sis")["ultima_conexion"] if len(conexion) else pd.Series(
        dtype="datetime64[ns]")
    ult = pd.to_datetime(r["id_sis"].map(con), errors="coerce")
    out = pd.DataFrame({
        "ID": r["id_sis"].astype(int).astype(str),
        "Estudiantes": [nombres.get(int(i)) or (str(n).strip().title() if isinstance(n, str) else "")
                        for i, n in zip(r["id_sis"], r.get("nombre_sis", pd.Series("", index=r.index)))],
        "Última conexión": ult.dt.strftime("%d/%m/%Y %H:%M").fillna(""),
        f"{curso} Progreso": a_escala_100(r["progreso_curso"]).map(porcentaje),
        f"{curso} Tiempo académico": r["tiempo_curso"].map(tiempo),
    }, index=r.index)

    a = avance.copy()
    if len(a):
        a["id_sis"] = pd.to_numeric(a["id_sis"], errors="coerce").astype("Int64")
        prog = a_escala_100(a["progreso_leccion"])
        respaldo = (pd.to_numeric(a["recursos_completados"], errors="coerce")
                    / pd.to_numeric(a["recursos"], errors="coerce").where(lambda x: x > 0)) * 100
        a["progreso"] = prog.where(prog.notna(), respaldo)
        t = pd.to_numeric(a["tiempo_leccion"], errors="coerce")
        a["tiempo"] = t.where(t.notna(), pd.to_numeric(a["tiempo_recursos"], errors="coerce"))
        p_ancho = a.pivot_table(index="id_sis", columns="leccion_id", values="progreso", aggfunc="max")
        t_ancho = a.pivot_table(index="id_sis", columns="leccion_id", values="tiempo", aggfunc="max")
    else:
        p_ancho = t_ancho = pd.DataFrame()
    columnas = {}
    for lid, titulo in zip(lec["leccion_id"], lec["titulo"]):
        p = r["id_sis"].map(p_ancho[lid]) if lid in p_ancho else pd.Series(index=r.index, dtype=float)
        t = r["id_sis"].map(t_ancho[lid]) if lid in t_ancho else pd.Series(index=r.index, dtype=float)
        columnas[f"{titulo} Progreso"] = pd.Series(p.values, index=r.index).map(porcentaje)
        columnas[f"{titulo} Tiempo académico"] = pd.Series(t.values, index=r.index).map(tiempo)
    out = pd.concat([out, pd.DataFrame(columnas, index=r.index)], axis=1)
    return out.sort_values("Estudiantes", key=lambda s: s.str.lower()).reset_index(drop=True)


def csv_bytes(tabla: pd.DataFrame) -> bytes:
    return tabla.to_csv(index=False).encode("utf-8-sig")


def nombre_archivo(curso: str, filtro: str, fecha: pd.Timestamp) -> str:
    base = re.sub(r"[^\w\-]+", "_", f"reporte_por_leccion_{curso}_{filtro}", flags=re.UNICODE).strip("_")
    return f"{base[:120]}_{fecha:%Y-%m-%d}.csv"


def zip_cursos(tablas: dict[str, pd.DataFrame], filtro: str, fecha: pd.Timestamp) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for curso, t in tablas.items():
            zf.writestr(nombre_archivo(curso, filtro, fecha), csv_bytes(t))
    return buf.getvalue()


def _ds_excl() -> tuple[str, str]:
    from tcf10 import config as C
    from tcf10 import data
    ds = data._cfg().get("sis_dataset") or data.dataset_crudo()
    excl = ", ".join(str(int(x)) for x in C.USUARIOS_PRUEBA) or "-1"
    return ds, excl


def _config_consulta(params: list):
    from google.cloud import bigquery
    from tcf10 import ajustes
    gb = float(ajustes.valor("TCF10_EVIDENCIAS_MAX_GB") or 5)
    return bigquery.QueryJobConfig(query_parameters=params, maximum_bytes_billed=int(gb * 1024 ** 3))


def _correr(sql: str, params: list, nombre: str) -> pd.DataFrame:
    from tcf10 import data
    cliente = data._cliente_bq()
    try:
        return cliente.query(sql, job_config=_config_consulta(params)).to_dataframe(create_bqstorage_client=False)
    except Exception as e:
        detalle = getattr(e, "message", None) or str(e)
        if "bytesbilledlimitexceeded" in detalle.lower().replace(" ", ""):
            pista = "La consulta pasaría el tope de bytes (TCF10_EVIDENCIAS_MAX_GB); súbelo si el volumen lo justifica."
        else:
            pista = {403: "La cuenta de servicio de BigQuery no tiene permiso sobre las vistas VTD10.",
                     404: "No se encontró la vista o el dataset (TCF10_SIS_DATASET_VISTAS / TCF10_SIS_DATASET).",
                     400: "La consulta tiene un error (columna o tipo distinto al esperado en la vista)."}.get(
                getattr(e, "code", None), "Error al consultar BigQuery.")
        raise data.ErrorConfiguracion(f"{pista}\n\nConsulta: {nombre}\n\nDetalle: {detalle[:600]}") from e


def cursos() -> pd.DataFrame:
    ds, excl = _ds_excl()
    from tcf10 import config as C
    return _correr(SQL_CURSOS.format(ds=ds, excl=excl, medible=C.sql_curso_medible("component_name")), [],
                   "cursos del SIS")


def consultar(curso_id: str, ids: tuple[int, ...]) -> dict[str, pd.DataFrame]:
    from google.cloud import bigquery
    ds, _ = _ds_excl()
    p_curso = bigquery.ScalarQueryParameter("curso", "STRING", str(curso_id))
    p_ids = bigquery.ArrayQueryParameter("ids", "INT64", [int(i) for i in ids])
    return {
        "lecciones": _correr(SQL_LECCIONES.format(ds=ds), [p_curso], "lecciones del curso"),
        "resumen": _correr(SQL_RESUMEN.format(ds=ds), [p_curso, p_ids], "progreso por curso"),
        "avance": _correr(SQL_AVANCE.format(ds=ds), [p_curso, p_ids], "progreso por lección"),
        "conexion": _correr(SQL_CONEXION.format(ds=ds), [p_ids], "última conexión"),
    }
