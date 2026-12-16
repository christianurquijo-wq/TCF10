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
    from tcf10 import analisis as A
    from tcf10 import data, metrics
    from tcf10 import reportes as R
    from tcf10.ui import hoy_real

    hoy = hoy_real()
    seg, aviso = data.seguimiento_actual()
    if aviso:
        print("AVISO", aviso)
    ab = R.abandonos_seguimiento(seg)
    cache: dict = {}

    def base(f):
        f = pd.Timestamp(f).normalize()
        if f not in cache:
            b, a, c, _ = data.cargar(f if f < hoy else None)
            cache[f] = R.marcar(metrics.preparar(b, a, c, f), ab, f, es_hoy=f >= hoy)
            print(f"  datos al {f:%d/%m/%Y} listos")
        return cache[f]

    vivo = base(hoy)
    ini = R.inicio_cohortes(vivo)
    filas = []
    primero = R.domingo_semana(min(ini.values()), 1)
    ultimo = hoy - pd.Timedelta(days=(hoy.weekday() + 1) % 7)
    for d in pd.date_range(primero, ultimo, freq="7D"):
        prev = d - pd.Timedelta(days=7)
        filas.append(("Semanal", "Todas", d, R.redactar("Semanal", base(d), base(prev) if prev >= primero else None)))
    for coh, i0 in sorted(ini.items()):
        previo = None
        for n, d in R.cortes_cumplidos(i0, hoy).items():
            b = base(d)
            b = b[b["cohorte"].astype(str).eq(coh)]
            filas.append((f"Corte S{n}", coh, d, R.redactar(f"Corte S{n}", b, previo, n)))
            previo = b
    desde = min(ini.values())
    for d in [x + pd.Timedelta(days=24) for x in pd.date_range(desde, hoy, freq="MS")]:
        if desde <= d <= hoy:
            filas.append(("Mensual", "Todas", d, R.redactar("Mensual", base(d), base(d - pd.DateOffset(months=1)))))
    out = pd.DataFrame(filas, columns=["Tipo", "Cohorte", "Fecha de corte", "Análisis"])
    out["Responsable"] = "Borrador del tablero (revisar)"
    out["Fecha de corte"] = pd.to_datetime(out["Fecha de corte"]).dt.strftime("%d/%m/%Y")
    destino = RAIZ / "data" / "analisis_sugerido.xlsx"
    destino.parent.mkdir(exist_ok=True)
    out.to_excel(destino, index=False)
    print(f"OK {len(out)} análisis → {destino}")
    if "--escribir" in sys.argv:
        import gspread
        sid = data.ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID", obligatorio=True)
        gc = gspread.authorize(data._credenciales(["https://www.googleapis.com/auth/spreadsheets"]))
        libro = gc.open_by_key(sid)
        pestana = data._cfg().get("analisis_pestana") or A.PESTANA
        try:
            ws = next(w for w in libro.worksheets() if data._plano(w.title) == data._plano(pestana))
        except StopIteration:
            ws = libro.add_worksheet(pestana, rows=200, cols=5)
            ws.update(range_name="A1", values=[A.ENCABEZADOS])
        hay = A.leer(ws.get_all_values()) if len(ws.get_all_values()) > 1 else pd.DataFrame(columns=["tipo"])
        claves = {(r.tipo, r.cohorte, pd.Timestamp(r.fecha).normalize()) for r in hay.itertuples()} if len(hay) else set()
        nuevas = [list(r) for r in out.itertuples(index=False)
                  if (r[0], r[1], pd.to_datetime(r[2], dayfirst=True)) not in claves]
        if nuevas:
            ws.append_rows(nuevas, value_input_option="USER_ENTERED")
        print(f"OK {len(nuevas)} fila(s) nuevas en «{pestana}» (las que ya existían no se tocaron)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
