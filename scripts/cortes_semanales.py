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
    from tcf10 import cortes

    p = argparse.ArgumentParser()
    p.add_argument("--corte", default=os.getenv("CORTES_FECHA", "").strip() or None,
                   help="Solo el corte de ese domingo (AAAA-MM-DD). Por defecto, todos los que falten.")
    p.add_argument("--forzar", action="store_true",
                   default=os.getenv("CORTES_FORZAR", "").strip().lower() in {"1", "true", "si", "sí", "yes"},
                   help="Rehace el corte aunque ya exista (el anterior va a la papelera de la unidad compartida).")
    p.add_argument("--tipo", default=os.getenv("CORTES_TIPO", "").strip() or "todos",
                   choices=["todos", "diario", "semanal", "mensual"], help="Periodicidad (por defecto, las tres).")
    p.add_argument("--max", type=int, default=int(os.getenv("CORTES_MAX", "").strip() or 45),
                   help="Tope aproximado de copias por corrida (cada una ~1 min). 0 = sin tope.")
    p.add_argument("--listar", action="store_true", help="Solo lista los domingos de cada cohorte y cuáles faltan.")
    a = p.parse_args()

    if a.listar:
        lista, hechos, _ = cortes.estado(log=print)
        for c in lista:
            for per in cortes._tipos(a.tipo):
                for f in c.fechas.get(per, []):
                    ok = (c.sheet_id, per, f"{f:%Y-%m-%d}") in hechos
                    print(f"  {'✔' if ok else '·'} {c.titulo} · {per} · semana {c.semana(f)} · {f:%d/%m/%Y}")
        return 0

    resultados = cortes.generar(fecha=a.corte, forzar=a.forzar, tipos=a.tipo, maximo=a.max or None)
    cuenta: dict[str, int] = {}
    for r in resultados:
        cuenta["error" if "error" in r else r["estado"]] = cuenta.get("error" if "error" in r else r["estado"], 0) + 1
    print("Cortes: " + (", ".join(f"{k} {v}" for k, v in cuenta.items()) or "nada que generar"))
    return 1 if cuenta.get("error") else 0


if __name__ == "__main__":
    sys.exit(main())
