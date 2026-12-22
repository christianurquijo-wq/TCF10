import pandas as pd

from tcf10 import db_formacion as D
from tcf10 import validacion as V
from tests.test_db_formacion import HojaAbandono, _app_abandono

AUT = {D._plano(e) for e in V.ESTADOS_ATENEA_DEFECTO}


def _p(vals, id_sis=10, en_base=True):
    return V.problemas_fila(vals, id_sis, en_base, AUT, D._plano)


def test_fila_completa_y_estado_autorizado():
    ok = {"grupo": "M0136", "inicio": "2026-11-10", "fin": "2026-12-29", "sinc": 0, "asinc": 0, "pct": 0,
          "icp": 0.81, "estado": "En Riesgo Deserción Bajo"}
    assert _p(ok) == []
    assert _p({**ok, "estado": "en formacion"}) == []


def test_detecta_estados_ajenos_y_vacios():
    malo = {"grupo": "", "inicio": None, "fin": float("nan"), "sinc": 1, "asinc": 2, "pct": 0.1, "icp": "",
            "estado": "Por iniciar"}
    p = _p(malo)
    assert "Estado no autorizado por ATENEA: «Por iniciar»" in p and "GRUPO DE FORMACIÓN vacío" in p
    assert "FECHA_INICIO_FORMACIÓN vacío" in p and "FECHA_FIN_FORMACIÓN vacío" in p and "ICP vacío" in p
    assert _p({"estado": "N.A."}, None) == ["Sin ID SIS (no cruza con el SIS)", "Estado no autorizado por ATENEA: «N.A.»"]
    assert _p({}, None, en_base=False) == ["No está en la base del tablero"]
    assert "2 registro(s): 2 × Estado no autorizado" in V.resumen([{"problemas": "Estado no autorizado por ATENEA: «x»"},
                                                                    {"problemas": "Estado no autorizado por ATENEA: «y»"}])


def test_escribir_seguimiento_reporta_lo_que_queda_escrito():
    ws = HojaAbandono()
    app = _app_abandono()
    app["ab_fecha"], app["ab_razon"], app["ab_enlaces"] = [pd.NaT, pd.NaT], [None, None], [[], []]
    app["icp"] = [0.81, None]
    app["estado_db"] = ["En Formación", "Por iniciar"]
    app["id_sis"] = [101, 102]
    r = D.escribir_seguimiento(ws, app, pd.Timestamp("2026-11-22"))
    assert ws.escrito["N8"]
    malos = {p["documento"]: p for p in r["_validacion"]}
    assert "1000000003" not in malos
    assert "Estado no autorizado por ATENEA: «Por iniciar»" in malos["1000000004"]["problemas"]
    assert "ICP vacío" in malos["1000000004"]["problemas"] and malos["1000000004"]["id_sis"] == 102
    assert malos["999"]["problemas"].startswith("No está en la base del tablero")
    assert r["_generales"] == []


def test_registro_en_drive_reemplaza_la_entrada(monkeypatch):
    import json
    from tcf10 import cortes
    almacen = {}

    class R:
        def __init__(self, texto="", code=200):
            self.text, self.status_code = texto, code

        def json(self):
            return json.loads(self.text) if self.text else {}

    class Sesion:
        def get(self, url, params=None, timeout=None):
            return R(almacen.get("json", ""))

        def patch(self, url, params=None, data=None, headers=None, timeout=None):
            almacen["json"] = data.decode("utf-8")
            return R("{}")

        def post(self, url, params=None, data=None, headers=None, timeout=None):
            cuerpo = data.decode("utf-8")
            almacen["json"] = cuerpo.split("\r\n\r\n")[2].rsplit("\r\n--", 1)[0]
            almacen["id"] = "f1"
            return R('{"id": "f1"}')

    monkeypatch.setattr(cortes, "carpeta_cortes", lambda: "carpeta")
    monkeypatch.setattr(cortes, "_listar", lambda s, q, c: [{"id": almacen["id"]}] if "id" in almacen else [])
    s = Sesion()
    malo = V.entrada("Semanal", "abc", "C2", [{"documento": "1", "problemas": "ICP vacío"}], corte="2026-12-21")
    V.registrar([malo], sesion=s, log=lambda *_: None)
    assert V.leer(s)[malo["clave"]]["total"] == 1
    V.registrar([V.entrada("Semanal", "abc", "C2", [], corte="2026-12-21")], sesion=s, log=lambda *_: None)
    assert V.leer(s)[malo["clave"]]["total"] == 0


def test_revalidar_lo_escrito_en_la_hoja():
    ws = HojaAbandono()
    for f, fila in enumerate(ws.valores[7:10]):
        fila[13:21] = ["M01", "2026-11-10", "2026-12-29", "12,5", "33", "50%", "81,23%", "En Formación"]
    ws.valores[9][14] = ""
    previos = [{"documento": "999", "id_sis": None, "problemas": "No está en la base del tablero; FECHA_INICIO_FORMACIÓN vacío"},
               {"documento": "1000000003", "id_sis": 5, "problemas": "FECHA_FIN_FORMACIÓN vacío"}]
    out = {p["documento"]: p for p in V.validar_hoja(ws.get_all_values(), previos)}
    assert "1000000003" not in out and "1000000004" not in out
    assert out["999"]["problemas"] == "No está en la base del tablero; FECHA_INICIO_FORMACIÓN vacío"


def test_alerta_de_copia_reemplazada_se_ignora():
    from tcf10 import cortes
    e = {"tipo": "Diario", "sheet_id": "S", "corte": "2026-12-20", "url": "https://docs.google.com/spreadsheets/d/VIEJA/edit"}
    actual = {"id": "NUEVA", "appProperties": {"tcf10_version": cortes.VERSION_CORTE}}
    assert V.vigente(e, {("S", "diario", "2026-12-20"): actual}) == "reemplazado"
    assert V.vigente({**e, "file_id": "NUEVA"}, {("S", "diario", "2026-12-20"): actual}) == "vigente"
    vieja = {"id": "VIEJA", "appProperties": {"tcf10_version": "otra"}}
    assert V.vigente(e, {("S", "diario", "2026-12-20"): vieja}) == "version_anterior"
    assert V.vigente({"tipo": "Base"}, {}) == "vigente"


def test_config_se_guarda_sin_borrar_el_registro(monkeypatch):
    import json
    from tcf10 import cortes
    almacen = {"json": json.dumps({"reportes": {"k": {"total": 1}}}), "id": "f1"}

    class R:
        def __init__(self, texto="", code=200):
            self.text, self.status_code = texto, code

        def json(self):
            return json.loads(self.text) if self.text else {}

    class Sesion:
        def get(self, url, params=None, timeout=None):
            return R(almacen["json"])

        def patch(self, url, params=None, data=None, headers=None, timeout=None):
            almacen["json"] = data.decode("utf-8")
            return R("{}")

    monkeypatch.setattr(cortes, "carpeta_cortes", lambda: "carpeta")
    monkeypatch.setattr(cortes, "_listar", lambda s, q, c: [{"id": "f1"}])
    V.guardar_config({"icp_decimales": 2}, sesion=Sesion())
    assert V.leer_config(Sesion()) == {"icp_decimales": 2} and V.leer(Sesion()) == {"k": {"total": 1}}
    V.registrar([V.entrada("Base", "s", "x", [])], sesion=Sesion(), log=lambda *_: None)
    assert V.leer_config(Sesion()) == {"icp_decimales": 2}
