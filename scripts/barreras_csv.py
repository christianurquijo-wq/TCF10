from __future__ import annotations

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
    from tcf10 import barreras
    df = barreras.base()
    carpeta = RAIZ / "data" / "barreras"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"TCF10_barreras_{pd.Timestamp.now(tz='America/Bogota'):%Y%m%d}.csv"
    df.to_csv(ruta, sep=";", index=False, encoding="utf-8-sig", decimal=",")
    print(f"Listo: {len(df)} personas formalizadas → {ruta.relative_to(RAIZ)}")
    print("Barrera:", df["Barrera"].value_counts().reindex(barreras.PRIORIDAD, fill_value=0).to_dict())
    print("Nivel de riesgo:", df["Nivel de riesgo"].value_counts().to_dict())
    sin_doc = int(df["Número de documento"].isna().sum())
    if sin_doc:
        print(f"OJO: {sin_doc} personas sin número de documento (no cruzaron con la base de Formalización)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
