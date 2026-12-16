from __future__ import annotations

import sys
import warnings
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
warnings.filterwarnings("ignore")


def main(ruta: str) -> None:
    import pandas as pd
    from tcf10 import evidencias as E

    muestra = pd.read_excel(ruta, dtype=str).fillna("")
    curso = muestra.columns[3].removesuffix(" Progreso").strip()
    ids = tuple(int(i) for i in muestra["ID"] if str(i).strip().isdigit())
    cursos = E.cursos()
    fila = cursos[cursos["curso"].str.strip().str.lower() == curso.lower()]
    if fila.empty:
        print(f"No encontré el curso «{curso}» en el SIS. Cursos: {cursos['curso'].tolist()}")
        return
    piezas = E.consultar(fila.iloc[0]["curso_id"], ids)
    print(f"Curso: {curso} · {len(ids)} ID en la muestra · {len(piezas['lecciones'])} lecciones en el SIS")

    lec_muestra = [c.removesuffix(" Progreso").strip() for c in muestra.columns[5::2]]
    for criterio in ("id", "fecha"):
        t = E.armar_tabla(curso, criterio=criterio, **piezas)
        lec = [c.removesuffix(" Progreso").strip() for c in t.columns[5::2]]
        iguales = sum(a == b for a, b in zip(lec, lec_muestra))
        print(f"\nOrden «{criterio}»: {iguales}/{len(lec_muestra)} lecciones en la misma posición "
              f"({len(lec)} en el tablero)")
        faltan = [x for x in lec_muestra if x not in lec]
        if faltan:
            print("  En la muestra y no en el tablero:", faltan[:10])

    t = E.armar_tabla(curso, **piezas).set_index("ID")
    m = muestra.set_index("ID")
    comunes = [c for c in m.columns if c.strip() in {x.strip() for x in t.columns}]
    t.columns = [c.strip() for c in t.columns]
    print(f"\nColumnas comparables: {len(comunes)} de {len(m.columns)}")
    for tipo in ("Última conexión", "Progreso", "Tiempo académico"):
        cols = [c for c in comunes if c.endswith(tipo)]
        total = ok = 0
        ejemplos = []
        for c in cols:
            for i in m.index.intersection(t.index):
                a, b = str(m.at[i, c]).strip(), str(t.at[i, c.strip()]).strip()
                if a == "undefined%":
                    a = E.SIN_DATO
                total += 1
                ok += a == b
                if a != b and len(ejemplos) < 5:
                    ejemplos.append(f"ID {i} · {c[:50]}: plataforma «{a}» / tablero «{b}»")
        print(f"  {tipo}: {ok}/{total} celdas iguales")
        for e in ejemplos:
            print("    ", e)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])
