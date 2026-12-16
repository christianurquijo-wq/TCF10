import pytest

from tcf10 import ajustes


def test_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("TCF10_SEGUIMIENTO_SHEET_ID", "  abc123  ")
    assert ajustes.valor("TCF10_SEGUIMIENTO_SHEET_ID") == "abc123"


def test_lista_separada_por_comas(monkeypatch):
    monkeypatch.setenv("DB_FORMACION_IDS", "uno, dos,,tres ")
    assert ajustes.lista("DB_FORMACION_IDS") == ["uno", "dos", "tres"]


def test_obligatoria_faltante_dice_que_variable(monkeypatch):
    monkeypatch.delenv("LOOKER_SHEET_ID", raising=False)
    monkeypatch.setattr(ajustes, "_secrets", lambda: None)
    assert ajustes.valor("LOOKER_SHEET_ID") == ""
    with pytest.raises(ajustes.FaltaAjuste, match="LOOKER_SHEET_ID"):
        ajustes.valor("LOOKER_SHEET_ID", obligatorio=True)


def test_respaldo_en_seccion_de_secrets(monkeypatch):
    monkeypatch.delenv("DB_FORMACION_IDS", raising=False)
    monkeypatch.setattr(ajustes, "_secrets", lambda: {"db_formacion": {"ids": ["a", "b"]}})
    assert ajustes.lista("DB_FORMACION_IDS") == ["a", "b"]


def test_sin_ids_en_el_codigo():
    import re
    patron = re.compile(r"['\"]1[A-Za-z0-9_-]{43}['\"]")
    for ruta in list((ajustes.RAIZ / "tcf10").glob("*.py")) + list((ajustes.RAIZ / "vista_atenea").glob("*.py")):
        assert not patron.search(ruta.read_text(encoding="utf-8")), f"ID fijo en {ruta.name}"


def _codigo():
    rutas = [*(ajustes.RAIZ / "tcf10").glob("*.py"), *(ajustes.RAIZ / "vista_atenea").glob("*.py"),
             *(ajustes.RAIZ / "tablero").glob("*.py"), *(ajustes.RAIZ / "scripts").glob("*.py"),
             ajustes.RAIZ / "atenea_app.py", ajustes.RAIZ / "ops_logger.py"]
    return {r.name: r.read_text(encoding="utf-8") for r in rutas if r.exists()}


def test_todo_lo_que_lee_el_codigo_esta_en_el_registro():
    import re
    nombres = set(ajustes.POR_NOMBRE)
    for archivo, txt in _codigo().items():
        for n in re.findall(r"ajustes\.(?:valor|lista|origen)\(\s*[\"']([A-Z0-9_]+)[\"']", txt):
            assert n in nombres, f"{archivo} lee {n}, que no está en ajustes.REGISTRO"
    ops = _codigo()["ops_logger.py"]
    for n in set(re.findall(r"os\.getenv\([\"'](OPS_[A-Z_]+)[\"']", ops)) - {"OPS_ORIGEN", "OPS_ACTOR", "OPS_REQUEST_ID"}:
        assert n in nombres, f"ops_logger.py lee {n}, que no está en ajustes.REGISTRO"


def test_claves_de_seccion_registradas():
    import re
    claves = {v.clave for v in ajustes.REGISTRO if v.clave} | {"usuarios"}
    txt = "\n".join(t for n, t in _codigo().items() if n in ("data.py", "ui.py", "acceso.py", "usuarios.py",
                                                             "ficha_datos.py", "seguridad.py"))
    for c in re.findall(r"(?:cfg|_cfg\(\)|sec)(?:\.get\(|\[)[\"']([a-z_]+)[\"']", txt):
        assert c in claves, f"La clave «{c}» se lee de los Secrets pero no está en ajustes.REGISTRO"


def test_plantillas_al_dia():
    import tomllib
    if not (ajustes.RAIZ / ".env.example").exists() or not (ajustes.RAIZ / ".streamlit" / "secrets.toml.ejemplo").exists():
        pytest.skip("Plantillas no generadas: python scripts/esquema_config.py")
    env = (ajustes.RAIZ / ".env.example").read_text(encoding="utf-8")
    toml = tomllib.loads((ajustes.RAIZ / ".streamlit" / "secrets.toml.ejemplo").read_text(encoding="utf-8"))
    for v in ajustes.REGISTRO:
        assert f"\n{v.nombre}=" in env, f"Falta {v.nombre} en .env.example"
        if v.vista != "actions":
            assert v.nombre in toml, f"Falta {v.nombre} en secrets.toml.ejemplo"
    assert {"gcp_service_account", "auth"} <= set(toml)


def test_seccion_superpone_variables(monkeypatch):
    monkeypatch.setattr(ajustes, "_secrets", lambda: {"atenea": {"dominios": ["viejo.com"], "usuarios": {"a": {}}},
                                                      "ATENEA_INTERNOS": ["x@kuepa.com"], "ATENEA_CORREOS": ""})
    monkeypatch.setenv("ATENEA_DOMINIOS", "agenciaatenea.gov.co, kuepa.com")
    monkeypatch.setenv("TCF10_SIS_DATASET_VISTAS", "p.vistas")
    a = ajustes.seccion("atenea")
    assert a["dominios"] == ["agenciaatenea.gov.co", "kuepa.com"]
    assert a["internos"] == ["x@kuepa.com"] and "correos" not in a
    assert a["usuarios"] == {"a": {}}
    assert "sis_dataset" not in ajustes.seccion("tcf10")


def test_con_secrets_a_medias_no_muestra_el_demo(monkeypatch):
    from tcf10 import data
    monkeypatch.setattr(data, "_hay_secrets", lambda: True)
    monkeypatch.setattr(data, "_hay_sa", lambda: False)
    monkeypatch.delenv("TCF10_DEMO", raising=False)
    assert data.modo() == "demo" and not data.demo_permitido()
    with pytest.raises(data.ErrorConfiguracion, match="TCF10_SIS_DATASET"):
        data.cargar()
    monkeypatch.setenv("TCF10_DEMO", "true")
    assert data.cargar()[3] is True
