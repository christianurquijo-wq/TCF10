from __future__ import annotations

import argparse
import os
import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
sys.path.insert(0, str(RAIZ))
warnings.filterwarnings("ignore")


def main() -> int:
    import logging
    logging.getLogger("streamlit").setLevel(logging.ERROR)
    import pandas as pd
    from tcf10 import db_formacion

    p = argparse.ArgumentParser()
    p.add_argument("--corte", help="Fecha para la semana de la cohorte (AAAA-MM-DD). Por defecto, hoy.")
    p.add_argument("--solo-looker", action="store_true", help="solo las tablas del Looker de Atenea")
    p.add_argument("--sin-looker", action="store_true", help="solo la DB Formación")
    a = p.parse_args()
    hoy = pd.Timestamp(a.corte) if a.corte else None
    fallas = 0
    if not a.solo_looker:
        resultados = db_formacion.actualizar_todo(hoy)
        errores = [r for r in resultados if "error" in r]
        print(f"DB Formación: {len(resultados) - len(errores)} archivo(s) actualizados, {len(errores)} con error.")
        fallas += 1 if errores or not resultados else 0
    if not a.sin_looker:
        from tcf10 import looker
        try:
            r = looker.actualizar(hoy)
            print(f"Looker Atenea: {r.pop('archivo')} · " + ", ".join(f"{k} {v}" for k, v in r.items()))
        except Exception as e:
            print(f"ERROR Looker Atenea: {type(e).__name__}: {str(e)[:300]}")
            fallas += 1
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
