SELECT
  COUNT(DISTINCT incremental)                                         AS estudiantes,
  APPROX_QUANTILES(t, 4)                                              AS cuartiles_time_view_crudo,
  ROUND(AVG(t) / 3600, 1)                                             AS horas_si_segundos,
  ROUND(AVG(t) / 60, 1)                                               AS horas_si_minutos,
  ROUND(MAX(t) / 3600, 1)                                             AS max_horas_si_segundos
FROM (
  SELECT incremental, SUM(COALESCE(course_time_view, 0)) AS t
  FROM `{dataset}.VTD10_student_progress_per_course_summary`
  GROUP BY incremental
);

SELECT
  ROUND(DATETIME_DIFF(session_end_date, session_start_date, MINUTE) / 60, 2) AS horas_sesion,
  COUNT(DISTINCT session_id) AS sesiones
FROM `{dataset}.VTD10_student_attendance_detail`
GROUP BY horas_sesion
ORDER BY sesiones DESC
LIMIT 10;

SELECT
  COUNTIF(SAFE_CAST(incremental AS INT64) IS NULL) AS incrementales_no_numericos,
  COUNT(*) AS filas
FROM `{dataset}.VTD10_student_attendance_per_group_summary`;
