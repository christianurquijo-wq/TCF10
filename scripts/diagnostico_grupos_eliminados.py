import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.cloud import bigquery
from google.oauth2.service_account import Credentials

from tcf10 import config as C
from tcf10 import sis_sheet as S


def _guardar(salida: list[str]) -> None:
    destino = Path(__file__).resolve().parent.parent / "data" / "diagnostico_grupos_eliminados.txt"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text("\n".join(salida), encoding="utf-8")


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    creds = Credentials.from_service_account_file(sys.argv[1], scopes=["https://www.googleapis.com/auth/bigquery"])
    ds = sys.argv[2].strip("`")
    proyecto, _ = ds.split(".", 1)
    crudo = os.environ.get("TCF10_DS_SIS_CRUDO") or f"{proyecto}.DSTD_SIS"
    cli = bigquery.Client(credentials=creds, project=sys.argv[3] if len(sys.argv) > 3 else creds.project_id)
    excl = ", ".join(str(x) for x in C.USUARIOS_PRUEBA) or "-1"
    salida: list[str] = []
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_colwidth", 70,
                  "display.max_rows", 400)

    def q(sql: str) -> pd.DataFrame:
        return cli.query(sql).to_dataframe(create_bqstorage_client=False)

    def ver(titulo: str, df) -> None:
        texto = df if isinstance(df, str) else (df.to_string(index=False) if len(df) else "(sin filas)")
        bloque = f"\n=== {titulo}\n{texto}"
        print(bloque)
        salida.append(bloque)

    eliminados = f"(SELECT DISTINCT CAST(_ID AS STRING) AS id FROM `{crudo}.ETD100100_structure` WHERE DELETED IS NOT FALSE)"

    ver("1a. Columnas de ETD100100_structure",
        q(f"SELECT column_name, data_type FROM `{crudo}`.INFORMATION_SCHEMA.COLUMNS "
          "WHERE table_name = 'ETD100100_structure' ORDER BY ordinal_position"))
    ver("1b. Estructuras por DELETED",
        q(f"SELECT CAST(DELETED AS STRING) AS deleted, COUNT(*) AS estructuras FROM `{crudo}.ETD100100_structure` "
          "GROUP BY 1 ORDER BY 1"))
    vistas = list(S.PESTANAS.values())
    cols = q(f"SELECT table_name, column_name FROM `{ds.split('.')[0]}.{ds.split('.')[1]}`.INFORMATION_SCHEMA.COLUMNS "
             f"WHERE table_name IN ({', '.join(repr(v) for v in vistas)})")
    por_vista = cols.groupby("table_name")["column_name"].apply(set).to_dict()
    con_grupo = [v for v in vistas if {"group_id", "incremental"} <= por_vista.get(v, set())]
    ver("1c. Vistas VTD10 y si traen group_id / group_name",
        pd.DataFrame([{"vista": v, "group_id": "group_id" in por_vista.get(v, set()),
                       "group_name": "group_name" in por_vista.get(v, set())} for v in vistas]))
    if not con_grupo:
        ver("FIN", "Ninguna vista trae group_id: hay que cruzar por group_name (avísale a Claude).")
        _guardar(salida)
        return

    filas = []
    for v in con_grupo:
        r = q(f"SELECT COUNTIF(e.id IS NOT NULL) AS filas_eliminado, COUNT(*) AS filas, "
              f"COUNT(DISTINCT IF(e.id IS NOT NULL, v.incremental, NULL)) AS personas_eliminado "
              f"FROM `{ds}.{v}` AS v LEFT JOIN {eliminados} AS e ON CAST(v.group_id AS STRING) = e.id "
              f"WHERE SAFE_CAST(v.incremental AS INT64) NOT IN ({excl})")
        filas.append({"vista": v, **r.iloc[0].to_dict()})
    ver("2. Filas y personas en grupos eliminados", pd.DataFrame(filas))

    partes = []
    for v in con_grupo:
        cv = por_vista[v]
        nombre = "ANY_VALUE(CAST(group_name AS STRING))" if "group_name" in cv else "CAST(NULL AS STRING)"
        asist = ("COUNTIF(LOWER(CAST(attended AS STRING)) IN ('true','1'))"
                 if "attended" in cv else "CAST(NULL AS INT64)")
        horas = ("SUM(IF(LOWER(CAST(is_completed AS STRING)) IN ('true','1') AND "
                 "LOWER(TRIM(CAST(component_category AS STRING))) = 'resource', "
                 "SAFE_CAST(pedagogical_time AS FLOAT64), 0)) / 3600"
                 if {"is_completed", "component_category", "pedagogical_time"} <= cv else "CAST(NULL AS FLOAT64)")
        partes.append(f"SELECT SAFE_CAST(incremental AS INT64) AS id_sis, CAST(group_id AS STRING) AS group_id, "
                      f"{nombre} AS grupo, '{v.replace('VTD10_student_', '')}' AS vista, {asist} AS sesiones_asistidas, "
                      f"{horas} AS horas_plataforma FROM `{ds}.{v}` "
                      f"WHERE SAFE_CAST(incremental AS INT64) NOT IN ({excl})"
                      + (f" AND {C.sql_curso_medible()}" if "course_name" in cv else "") + " GROUP BY 1, 2, 4")
    sql = (f"WITH el AS {eliminados}, g0 AS ({' UNION ALL '.join(partes)}), "
           "g AS (SELECT g0.*, el.id IS NOT NULL AS eliminado FROM g0 LEFT JOIN el ON g0.group_id = el.id), "
           "afectados AS (SELECT DISTINCT id_sis FROM g WHERE eliminado) "
           "SELECT g.id_sis, IF(LOGICAL_OR(g.eliminado), 'ELIMINADO', 'activo') AS estado_grupo, "
           "ANY_VALUE(g.grupo) AS grupo, g.group_id, STRING_AGG(DISTINCT g.vista, ', ') AS vistas, "
           "SUM(g.sesiones_asistidas) AS sesiones_asistidas, ROUND(SUM(g.horas_plataforma), 2) AS horas_plataforma "
           "FROM g JOIN afectados USING (id_sis) GROUP BY g.id_sis, g.group_id ORDER BY 1, 2 DESC")
    det = q(sql)
    ver("3. Personas con grupo eliminado: detalle por grupo", det)

    if len(det):
        res = det.groupby("id_sis").agg(
            grupos_activos=("estado_grupo", lambda s: int((s == "activo").sum())),
            grupos_eliminados=("estado_grupo", lambda s: int((s == "ELIMINADO").sum())))
        el = det[det["estado_grupo"].eq("ELIMINADO")].groupby("id_sis")[["sesiones_asistidas", "horas_plataforma"]].sum()
        res = res.join(el.add_suffix("_en_eliminado")).reset_index()
        ver("4. Resumen por persona", res)
        ver("4b. Totales", f"Personas con algún grupo eliminado: {len(res)}\n"
                           f"Con al menos un grupo activo: {int((res['grupos_activos'] > 0).sum())}\n"
                           f"SIN ningún grupo activo: {int((res['grupos_activos'] == 0).sum())}\n"
                           f"Con sesiones asistidas en el grupo eliminado: "
                           f"{int((res['sesiones_asistidas_en_eliminado'].fillna(0) > 0).sum())}\n"
                           f"Con horas de plataforma en el grupo eliminado: "
                           f"{int((res['horas_plataforma_en_eliminado'].fillna(0) > 0).sum())}")
    _guardar(salida)
    print("\nGuardado en data/diagnostico_grupos_eliminados.txt (data/ no se sube a GitHub).")


if __name__ == "__main__":
    main()
