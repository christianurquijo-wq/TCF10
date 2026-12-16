from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
sys.path.insert(0, str(RAIZ))
warnings.filterwarnings("ignore")


def _corto(v: str) -> str:
    return f"{v[:6]}…{v[-4:]}" if len(v) > 14 else v


def _plano(t: str) -> str:
    from tcf10.seguimiento import _plano as p
    return p(t)


def _probar_bq(ds: str) -> bool:
    from tcf10 import data
    from tcf10 import sis_sheet
    ds = ds.strip().strip("`")
    try:
        cliente = data._cliente_bq()
        proyecto, dataset = ds.split(".", 1)
        t = cliente.query(f"SELECT table_name FROM `{proyecto}.{dataset}`.INFORMATION_SCHEMA.TABLES").to_dataframe(
            create_bqstorage_client=False)
        vistas = set(t["table_name"])
        faltan = [v for v in sis_sheet.PESTANAS.values() if v not in vistas]
        print(f"    ✔ BigQuery responde · {len(vistas)} tablas/vistas · consultas en «{cliente.project}»"
              + (f" · sin: {', '.join(faltan)}" if faltan else " · están todas las vistas VTD10 que usa la app"))
        return True
    except Exception as e:
        print(f"    ✘ BigQuery no responde: {type(e).__name__}: {str(e)[:220]}")
        print("      La cuenta de servicio necesita «BigQuery Data Viewer» en el dataset y «BigQuery Job User» en "
              "TCF10_BQ_PROJECT.")
        return False


def main() -> int:
    import logging
    logging.getLogger("streamlit").setLevel(logging.ERROR)
    from tcf10 import ajustes
    sin_red = "--sin-red" in sys.argv
    gc = sesion = None
    if not sin_red:
        try:
            import gspread
            from google.auth.transport.requests import AuthorizedSession
            from tcf10 import data
            cred = data._credenciales(["https://www.googleapis.com/auth/spreadsheets.readonly",
                                       "https://www.googleapis.com/auth/drive.readonly"])
            gc, sesion = gspread.authorize(cred), AuthorizedSession(cred)
        except Exception as e:
            print(f"(sin conexión a Google: {type(e).__name__}: {e}) · se revisa solo de dónde sale cada valor\n")
    problemas = 0
    grupo = None
    for v in ajustes.REGISTRO:
        nombre, tipo, uso, vista, pestanas, obligatoria = (v.nombre, v.tipo, v.descripcion, v.vista, v.pestanas,
                                                            v.obligatoria)
        if v.grupo != grupo:
            grupo = v.grupo
            print(f"\n== {grupo}")
        valor = ajustes.valor(nombre)
        origen = ajustes.origen(nombre)
        marca = "✔" if valor else ("✘" if obligatoria else "·")
        mostrar = "••••" if v.secreta else _corto(valor)
        print(f"{marca} {nombre}  [{vista} · {tipo}]  {origen}" + (f" · {mostrar}" if valor else
                                                                    f" · por defecto: {v.defecto}" if v.defecto else ""))
        print(f"    {uso}")
        if not valor:
            problemas += bool(obligatoria)
            continue
        if "(histórico)" in origen:
            print("    → muévelo a clave raíz (arriba de las [secciones]) con este nombre")
        if tipo == "bigquery" and gc is not None and nombre in ("TCF10_SIS_DATASET", "TCF10_SIS_DATASET_VISTAS"):
            problemas += not _probar_bq(valor)
            continue
        if gc is None or tipo not in ("sheet_lectura", "sheet_escritura", "carpeta"):
            continue
        for i in [x.strip() for x in valor.split(",") if x.strip()]:
            try:
                if tipo == "carpeta":
                    r = sesion.get(f"https://www.googleapis.com/drive/v3/files/{i}",
                                   params={"fields": "name,driveId", "supportsAllDrives": "true"}, timeout=30)
                    r.raise_for_status()
                    j = r.json()
                    print(f"    ✔ carpeta «{j['name']}»" + ("" if j.get("driveId") else
                                                            " · ✘ NO está en una unidad compartida"))
                    continue
                libro = gc.open_by_key(i)
                hojas = [w.title for w in libro.worksheets()]
                planas = [_plano(h) for h in hojas]
                faltan = [p for p in pestanas if not any(h.startswith(_plano(p)) for h in planas)]
                print(f"    ✔ «{libro.title}» · {len(hojas)} pestañas" +
                      (f" · ✘ faltan: {', '.join(faltan)}" if faltan else ""))
                problemas += bool(faltan) and nombre != "TCF10_SEGUIMIENTO_SHEET_ID"
            except Exception as e:
                problemas += 1
                print(f"    ✘ no abre {_corto(i)}: {type(e).__name__} · compártelo con la cuenta de servicio")
    try:
        from tcf10 import data
        m, fuente = data.modo(), data.fuente_sis()
        texto = {"completo": "COMPLETO (DB Formalización + SIS)", "sis": "solo SIS (sin DB Formalización)",
                 "demo": "DEMO (datos sintéticos)"}[m]
        print(f"\nModo de la app con esta configuración: {texto}"
              + ("" if m == "demo" else f" · SIS desde {'BigQuery' if fuente == 'bq' else 'Google Sheets'}"))
        if m == "demo":
            problemas += 1
    except Exception as e:
        print(f"\nNo pude calcular el modo de la app: {type(e).__name__}: {e}")
    print(f"\n{'Todo en orden.' if not problemas else f'{problemas} problema(s) por resolver.'}")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
