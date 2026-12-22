import pandas as pd
import pytest

from tcf10 import cortes as K
from tcf10.base_atenea import huella

T = pd.Timestamp


def test_ultimo_domingo_aguanta_cron_tarde():
    assert K.ultimo_domingo("2026-11-22") == T("2026-11-22")
    assert K.ultimo_domingo("2026-11-23") == T("2026-11-22")
    assert K.ultimo_domingo("2026-11-27") == T("2026-11-22")


def test_domingos_desde_inicio_hasta_cierre():
    d = K.domingos(T("2026-10-13"), T("2026-12-04"), T("2026-12-31"))
    assert d[0] == T("2026-10-18") and d[-1] == T("2026-12-06") and len(d) == 8
    d = K.domingos(T("2026-10-13"), T("2026-12-04"), T("2026-11-27"))
    assert d[-1] == T("2026-11-22") and len(d) == 6
    assert K.domingos(T("2026-11-30"), T("2027-01-20"), T("2026-11-27")) == []
    assert K.domingos(None, None, T("2026-11-27")) == []


def test_calendario_usa_moda_de_inicio_y_ultimo_fin():
    i, f = K.calendario(pd.Series([T("2026-10-13")] * 3 + [T("2026-10-20")]),
                        pd.Series([T("2026-12-04"), T("2026-12-11"), None, None]))
    assert i == T("2026-10-13") and f == T("2026-12-11")


def test_semana_y_nombre():
    c = K.Cohorte("x", "01. DB Formación TCF10 - Cohorte1", T("2026-10-13"), T("2026-12-04"))
    assert c.semana(T("2026-10-18")) == 1 and c.semana(T("2026-11-22")) == 6 and c.semana(T("2026-12-20")) == 8
    c1 = K.Cohorte("x", "01. DB Formación TCF10 - Cohorte1", T("2026-11-10"), T("2027-01-01"))
    assert K.nombre_corte(c1, T("2026-11-15")) == "Base_Formación_TCF10_Cohorte1_Corte S1_domingo_15-11-2026_11.59 p.m."
    assert K.nombre_corte(c1, T("2026-11-17"), "diario") == ("Base_Formación_TCF10_Cohorte1_Corte Diario_martes_"
                                                             "17-11-2026_11.59 p.m.")
    assert K.nombre_corte(c1, T("2026-11-25"), "mensual") == ("Base_Formación_TCF10_Cohorte1_Corte Mensual_"
                                                              "25-11-2026_11.59 p.m.")
    assert K.etiqueta_cohorte("02. DB Formación TCF10 - Cohorte 2") == "Cohorte2"


def test_renombra_copias_existentes():
    c1 = K.Cohorte("o1", "01. DB Formación TCF10 - Cohorte1", T("2026-11-10"), T("2027-01-01"))
    s = SesionDrive()
    hechos = {("o1", "semanal", "2026-11-15"): {"id": "v", "name": "01. DB … · Corte S1 · domingo 15-11-2026"},
              ("o1", "diario", "2026-11-17"): {"id": "d", "name": K.nombre_corte(c1, T("2026-11-17"), "diario")},
              ("otro", "semanal", "2026-11-15"): {"id": "z", "name": "x"}}
    assert K.renombrar(s, [c1], hechos, log=lambda *_: None) == 1
    fid, _, cuerpo = s.parches[0]
    assert fid == "v" and cuerpo == {"name": "Base_Formación_TCF10_Cohorte1_Corte S1_domingo_15-11-2026_11.59 p.m."}


def test_hoy_y_ahora_se_fijan_a_la_fecha_del_corte():
    f = K._fijar_hoy('=IF(TODAY()-O8>56,"Fin",IF(now() > P8,"x",""))', T("2026-11-22"))
    assert f == '=IF(DATE(2026,11,22)-O8>56,"Fin",IF((DATE(2026,11,22)+TIME(23,59,0)) > P8,"x",""))'
    assert K._fijar_hoy("=S8/90", T("2026-11-22")) == "=S8/90"


class Hoja:
    id = 7
    title = "Seg.Formación TCF10 C1"

    def __init__(self):
        enc = ["No.", "NUMERO_DOCUMENTO", "GRUPO DE FORMACIÓN", "FECHA_INICIO_FORMACIÓN", "FECHA_FIN_FORMACIÓN",
               "SÍNCRONO (35%)", "ASÍNCRONO (65%)", "PORCENTAJE_AVANCE_FORMACIÓN", "ESTADO_ESTUDIANTE"]
        self.valores = [[""] * 9 for _ in range(2)] + [enc, ["1", "1000000003", "", "", "", "0", "0", "0",
                                                              '=IF(TODAY()>E4,"Terminó","Activo")']]
        self.escrito = {}

    def get_all_values(self, value_render_option=None):
        return [list(f) for f in self.valores]

    def update(self, range_name, values, value_input_option=None):
        self.escrito[range_name] = values


class Libro:
    title = "01. DB Formación TCF10 - Cohorte1"

    def __init__(self):
        self.ws = Hoja()
        self.formulas, self.pegados, self.control = [], [], None

    def worksheets(self):
        return [self.ws]

    def worksheet(self, nombre):
        import gspread
        raise gspread.exceptions.WorksheetNotFound(nombre)

    def add_worksheet(self, nombre, rows, cols):
        libro = self

        class Control:
            id, title = 8, nombre

            def clear(self):
                pass

            def update(self, range_name, values, value_input_option=None):
                if nombre == "Control actualización":
                    libro.control = values
                else:
                    libro.control_icp = values
        return Control()

    def values_batch_update(self, body):
        self.formulas += body["data"]

    def batch_update(self, body):
        self.pegados += body["requests"]


class Resp:
    def __init__(self, data, code=200):
        self.data, self.status_code, self.text = data, code, "x"

    def json(self):
        return self.data


class Sesion:
    def __init__(self):
        self.copias, self.papelera = [], []

    def post(self, url, params=None, json=None, timeout=None):
        self.copias.append((url, json))
        return Resp({"id": "copia1", "name": json["name"], "webViewLink": "https://docs/copia1"})

    def patch(self, url, params=None, json=None, timeout=None):
        self.papelera.append(url.rsplit("/", 1)[-1])
        return Resp({})


@pytest.fixture
def app():
    a = pd.DataFrame({"huella": huella(pd.Series(["1000000003"])), "grupo": ["M0101"],
                      "inicio": [T("2026-10-13")], "fin": [T("2026-12-04")], "sinc": [9.0], "asinc": [18.0],
                      "en_sis": [True]}).set_index("huella")
    a["pct"] = (a["sinc"] + a["asinc"]) / 90
    return a


def test_generar_uno_copia_escribe_fija_hoy_y_congela(app):
    libro, sesion = Libro(), Sesion()
    gc = type("GC", (), {"open_by_key": lambda self, _id: libro})()
    c = K.Cohorte("orig1", libro.title, T("2026-10-13"), T("2026-12-04"))
    r = K.generar_uno(gc, sesion, c, T("2026-11-01"), app, "carpeta", log=lambda *_: None)
    url, cuerpo = sesion.copias[0]
    assert url.endswith("/orig1/copy") and cuerpo["parents"] == ["carpeta"]
    assert cuerpo["appProperties"] == {"tcf10_tipo": K.TIPO, "tcf10_origen": "orig1", "tcf10_corte": "2026-11-01",
                                       "tcf10_periodicidad": "semanal", "tcf10_version": K.VERSION_CORTE}
    assert libro.ws.escrito["C4"][0] == ["M0101", "2026-10-13", "2026-12-04", 9.0, 18.0, 0.3]
    assert libro.ws.escrito["N3"] == [[3]]
    assert libro.formulas == [{"range": "'Seg.Formación TCF10 C1'!I4",
                               "values": [['=IF(DATE(2026,11,1)>E4,"Terminó","Activo")']]}]
    assert libro.pegados[0]["copyPaste"]["pasteType"] == "PASTE_VALUES"
    assert "Corte semanal al domingo 01/11/2026" in libro.control[0][0]
    assert not hasattr(libro, "control_icp")
    assert r["estado"] == "generado" and not sesion.papelera


def test_si_falla_la_copia_va_a_la_papelera(app):
    libro, sesion = Libro(), Sesion()
    libro.batch_update = lambda body: (_ for _ in ()).throw(RuntimeError("cuota"))
    gc = type("GC", (), {"open_by_key": lambda self, _id: libro})()
    c = K.Cohorte("orig1", libro.title, T("2026-10-13"), T("2026-12-04"))
    with pytest.raises(RuntimeError):
        K.generar_uno(gc, sesion, c, T("2026-11-01"), app, "carpeta", log=lambda *_: None)
    assert sesion.papelera == ["copia1"]


def test_25_anterior_y_siguiente():
    assert K.ultimo_25("2026-12-25") == T("2026-12-25")
    assert K.ultimo_25("2026-12-24") == T("2026-11-25")
    assert K.ultimo_25("2027-01-03") == T("2026-12-25")
    assert K.primer_25_desde("2026-12-26") == T("2027-01-25")
    assert K.primer_25_desde("2026-11-10") == T("2026-11-25")


def test_dia_cumplido_desde_las_11_pm():
    assert K.ultimo_dia_cumplido(T("2026-12-14 22:59")) == T("2026-12-13")
    assert K.ultimo_dia_cumplido(T("2026-12-14 23:00")) == T("2026-12-14")
    assert K.ultimo_dia_cumplido(pd.Timestamp("2026-12-15 05:20", tz="UTC")) == T("2026-12-14")
    assert K.ultimo_dia_cumplido(pd.Timestamp("2026-12-15 04:59", tz="UTC")) == T("2026-12-14")


def test_fechas_por_periodicidad():
    f = K.fechas_cohorte(T("2026-11-10"), T("2027-01-01"), T("2027-02-28"))
    assert f["diario"][0] == T("2026-11-10") and f["diario"][-1] == T("2027-01-01") and len(f["diario"]) == 53
    assert f["semanal"][0] == T("2026-11-15") and f["semanal"][-1] == T("2027-01-03")
    assert f["mensual"] == [T("2026-11-25"), T("2026-12-25"), T("2027-01-25")]
    f = K.fechas_cohorte(T("2026-11-10"), T("2027-01-01"), T("2026-12-13"))
    assert f["diario"][-1] == T("2026-12-13") and f["mensual"] == [T("2026-11-25")]
    assert K.fechas_cohorte(None, None, T("2026-12-13")) == {"diario": [], "semanal": [], "mensual": []}
    assert K.fecha_de("semanal", "2026-12-16") == T("2026-12-13")
    assert K.fecha_de("mensual", "2026-12-16") == T("2026-11-25")
    assert K.fecha_de("diario", "2026-12-16") == T("2026-12-16")


def test_plan_agrupa_por_fecha_y_salta_los_hechos():
    c = K.Cohorte("o1", "C1", T("2026-11-22"), T("2027-01-01"))
    c.fechas = K.fechas_cohorte(c.inicio, c.fin, T("2026-11-25"))
    hechos = {("o1", "diario", "2026-11-22"): {"id": "a", "appProperties": {"tcf10_version": K.VERSION_CORTE}}}
    pend, salt = K.plan([c], hechos)
    assert sorted(pend) == [T("2026-11-22"), T("2026-11-23"), T("2026-11-24"), T("2026-11-25")]
    assert [p for _, p in pend[T("2026-11-22")]] == ["semanal"]
    assert sorted(p for _, p in pend[T("2026-11-25")]) == ["diario", "mensual"]
    assert salt[0]["estado"] == "ya existía"
    pend, salt = K.plan([c], hechos, tipos="mensual", fecha=T("2026-11-30"))
    assert list(pend) == [T("2026-11-25")]
    with pytest.raises(ValueError):
        K.plan([c], {}, tipos="quincenal")


class SesionDrive:

    def __init__(self, carpetas=None, archivos=None):
        self.carpetas = dict(carpetas or {})
        self.archivos = archivos or []
        self.creadas, self.parches, self.q = [], [], []

    def get(self, url, params=None, timeout=None):
        self.q.append(params["q"])
        if "mimeType" in params["q"]:
            return Resp({"files": [{"id": i, "name": n} for n, i in self.carpetas.items()]})
        return Resp({"files": self.archivos})

    def post(self, url, params=None, json=None, timeout=None):
        self.creadas.append(json["name"])
        self.carpetas[json["name"]] = f"id_{json['name']}"
        return Resp({"id": f"id_{json['name']}"})

    def patch(self, url, params=None, json=None, timeout=None):
        self.parches.append((url.rsplit("/", 1)[-1], params, json))
        return Resp({})


def test_subcarpetas_se_crean_una_vez():
    s = SesionDrive({"Semanal": "sem"})
    assert K.subcarpetas(s, "raiz") == {"diario": "id_Diario", "semanal": "sem", "mensual": "id_Mensual"}
    assert s.creadas == ["Diario", "Mensual"]
    assert K.subcarpetas(SesionDrive(), "raiz", crear=False) == {}


def test_existentes_busca_en_subcarpetas_y_ordena_los_viejos():
    viejo = {"id": "v1", "parents": ["raiz"], "appProperties": {"tcf10_tipo": K.TIPO, "tcf10_origen": "o1",
                                                                  "tcf10_corte": "2026-11-15"}}
    nuevo = {"id": "n1", "parents": ["d"], "appProperties": {"tcf10_tipo": K.TIPO, "tcf10_origen": "o1",
                                                               "tcf10_corte": "2026-11-16",
                                                               "tcf10_periodicidad": "diario"}}
    s = SesionDrive(archivos=[viejo, nuevo])
    subs = {"diario": "d", "semanal": "s", "mensual": "m"}
    h = K.existentes(s, "raiz", subs)
    assert set(h) == {("o1", "semanal", "2026-11-15"), ("o1", "diario", "2026-11-16")}
    assert "'raiz' in parents or 'd' in parents" in s.q[-1]
    assert K.ordenar_viejos(s, "raiz", subs, h, log=lambda *_: None) == 1
    fid, params, cuerpo = s.parches[0]
    assert fid == "v1" and params["addParents"] == "s" and params["removeParents"] == "raiz"
    assert cuerpo == {"appProperties": {"tcf10_periodicidad": "semanal"}}


def test_copias_de_version_anterior_se_rehacen():
    c = K.Cohorte("o1", "C1", T("2026-11-22"), T("2027-01-01"))
    c.fechas = K.fechas_cohorte(c.inicio, c.fin, T("2026-11-22"))
    viejo = {("o1", "diario", "2026-11-22"): {"id": "a", "appProperties": {}}}
    pend, salt = K.plan([c], viejo, tipos="diario")
    assert [p for _, p in pend[T("2026-11-22")]] == ["diario"] and not salt
    pend, salt = K.plan([c], viejo, tipos="diario", rehacer_viejos=False)
    assert not pend and salt[0]["estado"] == "ya existía"


def test_el_corte_no_lleva_control_icp():
    borradas = []

    class W:
        def __init__(self, t):
            self.title = t

    class L:
        def worksheets(self):
            return [W("Seg.Formación TCF10 C1"), W("Control ICP"), W("Control actualización")]

        def del_worksheet(self, w):
            borradas.append(w.title)
    K.quitar_pestana(L(), "Control ICP")
    assert borradas == ["Control ICP"]


def test_reporte_por_rango_reglas_y_textos():
    from tcf10 import cortes as K
    hoy = pd.Timestamp("2026-12-22")
    assert K.validar_rango("2026-12-01", "2026-12-21", hoy) == []
    assert "anterior a la de inicio" in K.validar_rango("2026-12-10", "2026-12-05", hoy)[0]
    assert "máximo ayer (21/12/2026)" in K.validar_rango("2026-12-01", "2026-12-22", hoy)[0]
    assert K.intervalo_texto("2026-12-01", "2026-12-21") == (
        "desde el martes 01/12/2026 a las 00:00 hasta el lunes 21/12/2026 a las 23:59 (hora de Colombia)")
    c = K.Cohorte("s", "01. DB Formación TCF10 - Cohorte1", None, None)
    assert K.nombre_rango(c, "2026-12-01", "2026-12-21") == \
        "Base_Formación_TCF10_Cohorte1_Rango_01-12-2026 00.00_a_21-12-2026 11.59 p.m."


def test_avance_por_rango_solo_cuenta_lo_del_intervalo():
    from tcf10 import sis_sheet as S
    T = pd.Timestamp
    t = {"asis_det": pd.DataFrame({"id_sis": [1, 1, 1], "session_id": ["a", "b", "c"],
                                   "session_date": [T("2026-11-30"), T("2026-12-02"), T("2026-12-22")],
                                   "attended": [1, 1, 1], "not_attended": [0, 0, 0]}),
         "prog_det": pd.DataFrame({"id_sis": [1, 1, 1], "component_category": ["resource"] * 3,
                                   "is_completed": [True] * 3, "course_name": ["C"] * 3, "lesson_name": ["L"] * 3,
                                   "component_name": ["r1", "r2", "r3"], "pedagogical_time": [3600, 7200, 1800],
                                   "completed_date": [T("2026-11-29 23:59"), T("2026-12-01 00:00"),
                                                      T("2026-12-21 23:59")]})}
    a = S._asistencia_al_corte(t, {1}, T("2026-12-21"), T("2026-12-01"))
    assert int(a.loc[1, "sesiones_asistidas"]) == 1
    r = S.recursos(t, [1], T("2026-12-21"), T("2026-12-01"))
    assert set(r["recurso"]) == {"r2", "r3"}
