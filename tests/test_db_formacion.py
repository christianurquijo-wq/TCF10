import pandas as pd

from tcf10 import db_formacion as D
from tcf10.base_atenea import huella


class Hoja:
    title = "Seg.Formación TCF10 C2"

    def __init__(self):
        enc = ["No.", "ID_PERSONA", "NUMERO_DOCUMENTO", "CONVOCATORIA", "OPERADOR_FORMACIÓN", "COHORTE",
               "PRIMER_NOMBRE", "SEGUNDO_NOMBRE", "PRIMER_APELLIDO", "SEGUNDO_APELLIDO", "ID_CURSO\n(CURSO DEFINITIVO)",
               "NOMBRE_CURSO\n(CURSO DEFINITIVO)", "NIVEL CURSO\n(CURSO DEFINITIVO)", "GRUPO DE FORMACIÓN",
               "FECHA_INICIO_FORMACIÓN", "FECHA_FIN_FORMACIÓN", "SÍNCRONO\n(35%)", "ASÍNCRONO\n(65%)",
               "PORCENTAJE_AVANCE_FORMACIÓN", "ICP", "ESTADO_ESTUDIANTE"]
        vacia = [""] * len(enc)
        self.valores = [list(vacia) for _ in range(6)] + [enc]
        for i, doc in enumerate(["1000000003", "1000000004", "999"]):
            f = list(vacia); f[0] = str(i + 1); f[2] = doc; f[18] = "0"; f[19] = "=S8/..."
            self.valores.append(f)
        self.escrito = {}

    def get_all_values(self):
        return [list(f) for f in self.valores]

    def update(self, range_name, values, value_input_option=None):
        self.escrito[range_name] = values


class Libro:
    title = "02. DB Formación TCF10 - Cohorte2"

    def __init__(self):
        self.ws = Hoja()
        self.control = None
        self.pestanas = {}

    def worksheets(self):
        return [self.ws]

    def worksheet(self, nombre):
        import gspread
        raise gspread.exceptions.WorksheetNotFound(nombre)

    def add_worksheet(self, nombre, rows, cols):
        libro = self

        class Control:
            def clear(self):
                pass

            def update(self, range_name, values, value_input_option=None):
                libro.pestanas[nombre] = values
                if nombre == "Control actualización":
                    libro.control = values
        return Control()


def test_actualiza_columnas_n_a_s_y_semana():
    libro = Libro()
    gc = type("GC", (), {"open_by_key": lambda self, _id: libro})()
    app = pd.DataFrame({
        "huella": huella(pd.Series(["1000000003", "1000000004"])),
        "grupo": ["M0136", None], "inicio": [pd.Timestamp("2026-11-10"), pd.NaT],
        "fin": [pd.Timestamp("2026-12-29"), pd.NaT], "sinc": [12.0, 0.0], "asinc": [33.0, 0.0],
        "en_sis": [True, False]}).set_index("huella")
    app["pct"] = (app["sinc"] + app["asinc"]) / 90
    r = D.actualizar_libro(gc, "x", app, pd.Timestamp("2026-11-25"), log=lambda *_: None)
    bloque = libro.ws.escrito["N8"]
    assert bloque[0] == ["M0136", "2026-11-10", "2026-12-29", 12.0, 33.0, 0.5]
    assert bloque[1] == ["", "", "", 0, 0, 0]
    assert bloque[2] == ["", "", "", 0, 0, 0]
    assert libro.ws.escrito["N3"] == [[3]]
    assert r["sin_cruce"] == 2 and len(libro.control) == 4
    assert "ICP" not in str(libro.ws.escrito)


class HojaAbandono(Hoja):
    id = 99

    def __init__(self):
        super().__init__()
        extra = ["FECHA ABANDONO FORMACIÓN\n(CUANDO APLIQUE)", "RAZÓN DEL ABANDONO (CUANDO APLIQUE)",
                 "LINK REPOSITORIO EVIDENCIA ABANDONO FORMACIÓN\n(CUANDO APLIQUE)"]
        self.valores = [f + (extra if i == 6 else ["", "", ""]) for i, f in enumerate(self.valores)]
        self.lotes, self.pedidos = [], []
        hoja = self
        self.spreadsheet = type("S", (), {"title": "x", "batch_update": lambda s, body: hoja.pedidos.extend(
            body["requests"])})()

    def batch_update(self, datos, value_input_option=None):
        self.lotes += datos


def _app_abandono():
    app = pd.DataFrame({
        "huella": huella(pd.Series(["1000000003", "1000000004"])),
        "grupo": ["M0136", "M0137"], "inicio": [pd.Timestamp("2026-11-10")] * 2,
        "fin": [pd.Timestamp("2026-12-29")] * 2, "sinc": [12.0, 4.0], "asinc": [33.0, 2.0],
        "en_sis": [True, True], "ab_fecha": [pd.NaT, pd.Timestamp("2026-12-02")],
        "ab_razon": [None, "Consiguió empleo"],
        "ab_enlaces": [[], ["https://drive.google.com/a", "https://drive.google.com/b"]]}).set_index("huella")
    app["pct"] = (app["sinc"] + app["asinc"]) / 90
    return app


def test_escribe_abandono_en_v_w_x_con_enlaces():
    ws = HojaAbandono()
    r = D.escribir_seguimiento(ws, _app_abandono(), pd.Timestamp("2026-12-14"))
    escrito = {d["range"]: d["values"][0][0] for d in ws.lotes}
    assert escrito["V9"] == "2026-12-02" and escrito["W9"] == "Consiguió empleo"
    assert escrito["X9"] == "https://drive.google.com/a\nhttps://drive.google.com/b"
    assert escrito["V8"] == "N.A." and escrito["W8"] == "N.A." and escrito["X8"] == "N.A."
    assert escrito["V10"] == "N.A."
    assert r["abandonos"] == 1 and r["avisos"] == []
    assert r["_enlaces"] == [(9, 23, ["https://drive.google.com/a", "https://drive.google.com/b"])]
    D.enlazar(ws, r["_enlaces"])
    celda = ws.pedidos[0]["updateCells"]
    assert celda["range"]["startRowIndex"] == 8 and celda["range"]["startColumnIndex"] == 23
    runs = celda["rows"][0]["values"][0]["textFormatRuns"]
    assert runs[0]["format"]["link"]["uri"].endswith("/a") and runs[2]["startIndex"] == len("https://drive.google.com/a") + 1


def test_sin_columnas_de_abandono_avisa_y_sigue():
    r = D.escribir_seguimiento(Hoja(), _app_abandono(), pd.Timestamp("2026-12-14"))
    assert r["abandonos"] == 0 and "columnas de abandono" in r["avisos"][0]


def test_nunca_envia_nan_a_sheets():
    import json
    import numpy as np
    app = _app_abandono()
    app["grupo"] = [np.nan, "M0137"]
    app["ab_razon"] = [np.nan, np.nan]
    app["ab_enlaces"] = [np.nan, ["https://drive.google.com/a"]]
    app["sinc"] = [np.nan, 4.0]
    ws = HojaAbandono()
    D.escribir_seguimiento(ws, app, pd.Timestamp("2026-12-14"))
    json.dumps([ws.escrito, ws.lotes], allow_nan=False, default=str)
    escrito = {d["range"]: d["values"][0][0] for d in ws.lotes}
    assert escrito["W8"] == "N.A." and escrito["W9"] == "N.A." and escrito["X9"] == "https://drive.google.com/a"


def test_corte_no_muestra_retiros_posteriores_y_escribe_icp_y_estado():
    ws = HojaAbandono()
    ws.valores[7][21:24] = ["24/11/2026", "retiro voluntario", "N.A."]
    ws.valores[8][21:24] = ["20/11/2026", "salud", "N.A."]
    app = _app_abandono()
    app["ab_fecha"], app["ab_razon"], app["ab_enlaces"] = [pd.NaT, pd.NaT], [None, None], [[], []]
    app["icp"] = [0.8123, 0.05]
    app["estado_db"] = ["En Formación", "Riesgo Deserción Alto"]
    assert D.ESTADO_DB["Riesgo Deserción Alto"] == "En Riesgo Deserción Alto"
    r = D.escribir_seguimiento(ws, app, pd.Timestamp("2026-11-22"))
    escrito = {d["range"]: d["values"][0][0] for d in ws.lotes}
    assert escrito["V8"] == "N.A." and escrito["W8"] == "N.A."
    assert "V9" not in escrito
    assert r["abandonos"] == 1 and "no están en el seguimiento" in r["avisos"][0]
    bloque = ws.escrito["N8"]
    assert bloque[0][-2:] == [0.8123, "En Formación"]
    assert bloque[1][-2:] == [0.05, "Abandono de Formación"]
    assert bloque[2][-2:] == ["", "N.A."]


def test_abandono_del_10_nov_sale_en_todos_los_cortes_desde_esa_fecha():
    from tcf10 import seguimiento as S
    enc = ["#", "Mes", "ID SIS", "Numero de documento", "Estado", "Motivo desercion", "Fecha deserción",
           "Coherencia del motivo"]
    valores = [[""] * 8, [""] * 8, enc,
               ["", "", "", "1000000003", "Abandono", "Sin tiempo", "46336", "https://drive.google.com/e1"],
               ["", "", "555", "1000000004", "Retiro", "Salud", "martes, 10 de noviembre de 2026", ""]]
    seg = S.leer(valores)
    assert list(seg["seg_fecha"]) == [pd.Timestamp("2026-11-10")] * 2
    base = pd.DataFrame({"id_sis": [555], "huella": huella(pd.Series(["1000000004"]))})
    for dia, esperado in [("2026-11-09", 0), ("2026-11-10", 2), ("2026-11-22", 2), ("2026-12-25", 2)]:
        ab = D.abandonos_por_huella(S.abandonos(seg, pd.Timestamp(dia)), base)
        app = pd.DataFrame(columns=["grupo", "inicio", "fin", "sinc", "asinc", "pct", "en_sis"])
        app.attrs["abandonos"] = ab
        ws = HojaAbandono()
        r = D.escribir_seguimiento(ws, app, pd.Timestamp(dia))
        escrito = {d["range"]: d["values"][0][0] for d in ws.lotes}
        assert r["abandonos"] == esperado, dia
        if esperado:
            assert escrito["V8"] == "2026-11-10" and escrito["W8"] == "Sin tiempo"
            assert escrito["V9"] == "2026-11-10" and escrito["W9"] == "Salud"
            assert r["_enlaces"] == [(8, 23, ["https://drive.google.com/e1"])]
        else:
            assert escrito["V8"] == "N.A." and escrito["V9"] == "N.A."


def test_soporte_del_icp_va_en_control_icp_y_no_en_seg_formacion():
    class HojaICP(Hoja):
        def __init__(self):
            super().__init__()
            self.valores[6] = self.valores[6] + ["ICP · SEMANA DEL PLAN"]
            for f in self.valores[7:]:
                f.append("")
            self.valores[7][19] = "50,00%"
            self.borradas = []

        def delete_columns(self, j):
            self.borradas.append(j)
            for f in self.valores:
                if len(f) >= j:
                    del f[j - 1]

    libro = Libro()
    libro.ws = HojaICP()
    gc = type("GC", (), {"open_by_key": lambda self, _id: libro})()
    app = pd.DataFrame({
        "huella": huella(pd.Series(["1000000003"])), "grupo": ["M0136"], "inicio": [pd.Timestamp("2026-11-10")],
        "fin": [pd.Timestamp("2026-12-29")], "sinc": [12.0], "asinc": [33.0], "en_sis": [True], "icp": [1.25],
        "estado_db": ["En formación"], "cohorte_n": [2], "semana_plan": [4], "semana_exigida": [3],
        "horas_base_acum": [36.0], "linea_base": [0.4], "pct_real": [0.5]}).set_index("huella")
    app["pct"] = 0.5
    r = D.actualizar_libro(gc, "x", app, pd.Timestamp("2026-12-01"), log=lambda *_: None)
    ws = libro.ws
    assert ws.borradas == [22] and len(ws.valores[6]) == 21
    assert ws.escrito["N3"] == [[4]] and not any(k.startswith(("V", "W", "X", "Y", "Z")) for k in ws.escrito)
    ctrl = libro.pestanas["Control ICP"]
    assert ctrl[1][0].startswith("Cohorte 2") and "Se exigen las semanas 1 a 4" in ctrl[1][2]
    i = next(k for k, f in enumerate(ctrl) if f[:2] == ["NUMERO_DOCUMENTO", "Semana del plan"])
    assert ctrl[i + 1][:7] == ["1000000003", 4, 3, 36.0, 0.4, 0.5, 1.25]
    j = next(k for k, f in enumerate(ctrl) if f[:2] == ["NUMERO_DOCUMENTO", "ICP anterior"])
    assert ctrl[j + 1][:4] == ["1000000003", 0.5, 1.25, 0.75]
    assert r["semana"] == 4


def test_cortes_para_atenea_aprobado_al_cierre_de_la_semana_8():
    from tcf10 import config as C

    class HojaOp(Hoja):
        def __init__(self):
            super().__init__()
            self.lotes = []

        def batch_update(self, datos, value_input_option=None):
            self.lotes += datos

    app = pd.DataFrame({
        "huella": huella(pd.Series(["1000000003", "1000000004"])), "grupo": ["M0136", "M0136"],
        "inicio": [pd.Timestamp("2026-11-10")] * 2, "fin": [pd.Timestamp("2027-01-01")] * 2, "sinc": [31.5, 10.0],
        "asinc": [40.0, 10.0], "en_sis": [True, True], "icp": [1.1, 0.4],
        "estado_db": [C.APROBADO, C.RIESGO_BAJO]}).set_index("huella")
    app["pct"] = (app["sinc"] + app["asinc"]) / 90
    fin8 = pd.Timestamp("2027-01-03")
    for dia, esperado in (("2026-12-20", C.EN_FORMACION), ("2027-01-03", C.APROBADO)):
        ws = HojaOp()
        D.escribir_seguimiento(ws, app, pd.Timestamp(dia), fin_semana8=fin8)
        assert ws.escrito["N8"][0][-1] == esperado, dia
        assert ws.escrito["N8"][1][-1] == "En Riesgo Deserción Bajo"
        assert ws.escrito["V7"] == [["ESTADO_ESTUDIANTE_OPERADOR"]]
        op = {d["range"]: d["values"][0][0] for d in ws.lotes}
        assert op["V8"] == C.APROBADO and op["V9"] == "En Riesgo Deserción Bajo"
    ws = HojaOp()
    D.escribir_seguimiento(ws, app, pd.Timestamp("2026-12-20"))
    assert ws.escrito["N8"][0][-1] == C.APROBADO and "V7" not in ws.escrito


def test_icp_de_la_hoja_con_formato():
    assert D._icp_hoja("104,02%") == 1.0402 and D._icp_hoja("1,0402") == 1.0402 and D._icp_hoja("1.5") == 1.5
    assert D._icp_hoja("1.234,5%") == 12.345 and D._icp_hoja("#N/A") is None and D._icp_hoja("") is None
    assert D._icp_hoja("=S8/2") is None and D._icp_hoja("N.A.") is None


def test_fechas_vacias_toman_grupo_eliminado_o_cohorte():
    T = pd.Timestamp
    idx = pd.Index(["a", "b", "c", "d"])
    inicio = pd.Series([T("2026-11-10"), pd.NaT, pd.NaT, pd.NaT], index=idx)
    fin = pd.Series([T("2026-12-29"), pd.NaT, pd.NaT, pd.NaT], index=idx)
    ids = pd.Series([1, 2, 3, 4], index=idx)
    ci = pd.Series([T("2026-11-10")] * 4, index=idx)
    cf = pd.Series([T("2026-12-30")] * 4, index=idx)
    cand = pd.DataFrame({"id_sis": [2, 2, 3, 1], "inicio": [T("2026-11-11"), T("2026-11-24"), T("2026-12-01"),
                                                             T("2026-01-01")],
                         "fin": [T("2026-12-29"), T("2027-01-10"), T("2027-01-20"), T("2026-02-01")]})
    i, f, o = D.completar_fechas(inicio, fin, ids, ci, cf, cand)
    assert (i["a"], f["a"], o["a"]) == (T("2026-11-10"), T("2026-12-29"), "")
    assert (i["b"], f["b"], o["b"]) == (T("2026-11-11"), T("2026-12-29"), "Grupo eliminado")
    assert (i["c"], f["c"], o["c"]) == (T("2026-11-10"), T("2026-12-30"), "Cohorte")
    assert (i["d"], f["d"], o["d"]) == (T("2026-11-10"), T("2026-12-30"), "Cohorte")


def test_icp_con_dos_decimales_mas():
    ws = HojaAbandono()
    app = _app_abandono()
    app["ab_fecha"], app["ab_razon"], app["ab_enlaces"] = [pd.NaT, pd.NaT], [None, None], [[], []]
    app["icp"] = [0.81234567, 0.0512344]
    app["estado_db"] = ["En Formación", "Riesgo Deserción Alto"]
    D.escribir_seguimiento(ws, app, pd.Timestamp("2026-11-22"))
    assert ws.escrito["N8"][0][-2] == 0.812346 and ws.escrito["N8"][1][-2] == 0.051234
    assert D.patron_icp("0.00%") == "0.0000%" and D.patron_icp(D.patron_icp("0.00%")) == "0.0000%"
    assert D.patron_icp("0.0000") == "0.000000" and D.patron_icp("") == "0.0000%"


def test_formato_icp_pide_y_aplica_el_patron():
    pedidos = []

    class Libro:
        def fetch_sheet_metadata(self, params):
            return {"sheets": [{"data": [{"rowData": [{"values": [{"userEnteredFormat": {
                "numberFormat": {"type": "PERCENT", "pattern": "0.00%"}}}]}]}]}]}

        def batch_update(self, body):
            pedidos.extend(body["requests"])

    class Ws:
        title, id, spreadsheet = "Seg", 7, Libro()

    assert D.formato_icp(Ws(), 19, 8, 900) == "0.0000%"
    r = pedidos[0]["repeatCell"]
    assert r["range"] == {"sheetId": 7, "startRowIndex": 7, "endRowIndex": 900, "startColumnIndex": 19,
                          "endColumnIndex": 20}
    assert r["cell"]["userEnteredFormat"]["numberFormat"] == {"type": "PERCENT", "pattern": "0.0000%"}


def test_decimales_del_icp_elegibles():
    ws = HojaAbandono()
    app = _app_abandono()
    app["ab_fecha"], app["ab_razon"], app["ab_enlaces"] = [pd.NaT, pd.NaT], [None, None], [[], []]
    app["icp"] = [0.81234567, 0.0512344]
    app["estado_db"] = ["En Formación", "Riesgo Deserción Alto"]
    D.escribir_seguimiento(ws, app, pd.Timestamp("2026-11-22"), decimales=2)
    assert ws.escrito["N8"][0][-2] == 0.8123
    assert D.decimales_icp(9) == 6 and D.decimales_icp(-1) == 0 and D.decimales_icp(3) == 3
    assert D.patron_icp("0.0000%", 2) == "0.00%" and D.patron_icp("0.00%", 0) == "0%"


def test_tabla_de_avance_esperado_reemplaza_na():
    from tcf10 import icp
    vacia = [""] * 21
    valores = [list(vacia) for _ in range(7)]
    valores[1][15], valores[1][18] = "Auxiliar de información y Servicio al cliente con enfoque en IA", \
        "Marketing digital y finanzas con enfoque en IA"
    for k, n in enumerate(["Básico", "Intermedio", "Avanzado"]):
        valores[2 + k][15], valores[2 + k][16] = n, "#N/A"
        valores[2 + k][18], valores[2 + k][19] = n, "#N/A"
    valores[2][19] = "16,90%"
    fija = icp.tabla_fija()
    out = D.tabla_ritmo(valores, 6, 5, fija)
    celdas = {(r, c): v for r, c, v in out}
    assert (3, 20) not in celdas and len(out) == 5
    assert celdas[(3, 17)] == round(icp.esperado(fija, "Auxiliar", "Básico", 5)[1], 6) > 0
    assert celdas[(5, 20)] == round(icp.esperado(fija, "Marketing", "Avanzado", 5)[1], 6)


def test_tabla_de_avance_en_cortes_se_escribe_completa():
    from tcf10 import icp
    vacia = [""] * 21
    valores = [list(vacia) for _ in range(7)]
    valores[1][15] = "Auxiliar de información"
    valores[2][15], valores[2][16] = "Básico", "16,90%"
    assert D.tabla_ritmo(valores, 6, 5, icp.tabla_fija()) == []
    assert len(D.tabla_ritmo(valores, 6, 5, icp.tabla_fija(), solo_errores=False)) == 1
