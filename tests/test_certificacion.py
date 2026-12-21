import pandas as pd

from tcf10 import certificacion as CI
from tcf10 import config as C
from tcf10 import sis_sheet

MKT = "Certificación Industria, nivel básico - Marketing"
AUX = "Certificación Industria, nivel básico - Auxiliar de información"


def test_patron_reconoce_los_cursos():
    s = pd.Series([MKT, AUX, "certificacion de industria x", "Nivel Básico Marketing digital y finanzas",
                   "Prueba Técnica Marketing Digital", None])
    assert C.curso_medible(s).tolist() == [False, False, False, True, False, True]
    assert "NOT REGEXP_CONTAINS" in C.sql_curso_medible() and "(?i)" in C.sql_curso_medible()
    assert "prueba" not in C.sql_curso_certificacion() and "industria" in C.sql_curso_certificacion()


def test_sis_sheet_quita_los_cursos():
    crudas = {"prog_det": pd.DataFrame({"course_name": [MKT, "Nivel Básico"], "x": [1, 2]})}
    assert sis_sheet.sin_cursos_excluidos(crudas)["prog_det"]["x"].tolist() == [2]


def _fila(pid, curso, tipo, actividad, estado, fecha=None, nota=None, leccion="L"):
    return {"id_sis": pid, "curso_id": curso, "curso": curso, "programa": "P", "seccion": "S", "grupo_curso": "G",
            "capitulo": "1", "leccion": leccion, "tipo_fila": tipo, "actividad": actividad,
            "tipo_recurso": "simulacrum" if "Simulación" in actividad else None, "estado": estado,
            "nota_simulacion": nota, "fecha_completado": fecha, "segundos": 600,
            "fecha_intento_entregable": fecha if estado == CI.ENTREGADO else None}


def _rep():
    f = pd.Timestamp("2026-12-10 10:00")
    filas = []
    for pid, s1, s2, cert, ent in ((1, 1, 1, 1, 1), (2, 1, 1, 1, 0), (3, 1, 0, 0, 0), (4, 0, 0, 0, 0)):
        ok = lambda b: "Completo" if b else "Sin registro de avance"
        filas += [_fila(pid, MKT, "Recurso", "Simulación 1", ok(s1), f if s1 else None, "87.5" if s1 else None),
                  _fila(pid, MKT, "Recurso", "Simulación 1", "Sin registro de avance"),
                  _fila(pid, MKT, "Recurso", "Simulación 2", ok(s2), f if s2 else None, "100" if s2 else None),
                  _fila(pid, MKT, "Lección", "Certificación oficial (cierre de lección 4)", ok(cert), f if cert else None),
                  _fila(pid, MKT, "Entregable", "Entregable: nivel básico - Marketing",
                        CI.ENTREGADO if ent else CI.POR_VERIFICAR, f if ent else None)]
    return pd.DataFrame(filas)


def test_franja_igual_al_reporte_manual():
    p = CI.por_persona(_rep(), C.LECCION_CERTIFICADO)
    r = CI.resumen(p)
    assert (r["certificados"], r["simulacion_1"], r["simulacion_2"], r["falta_entregable"], r["avance_cero"]) == \
        (1, 3, 2, 1, 1)
    x = p.set_index("id_sis")
    assert x.loc[1, "etapa"] == "Certificado" and x.loc[2, "etapa"] == "Falta entregable"
    assert x.loc[3, "etapa"] == "En curso" and x.loc[4, "etapa"] == "Sin avance"
    assert x.loc[1, "nota_simulacion_1"] == 87.5 and x.loc[1, "nota_simulacion_2"] == 100
    assert CI.certificados_por_id(p).to_dict() == {1: True, 2: False, 3: False, 4: False}


def test_corte_anterior_no_cuenta_lo_posterior():
    p = CI.por_persona(_rep(), C.LECCION_CERTIFICADO, pd.Timestamp("2026-12-09"))
    assert CI.resumen(p)["certificados"] == 0 and CI.resumen(p)["avance_cero"] == 4


def test_actividades_sin_datos_personales():
    a = CI.actividades(_rep())
    assert "id_sis" not in a and set(a["actividad"]) >= {"Simulación 1", "Simulación 2"}


def test_sql_completa_y_simple():
    ids = {"curso_marketing": "a" * 24, "recurso_entregable_marketing": "b" * 24,
           "config_entregable_marketing": "c" * 24, "categoria_config_entregable": "d" * 24}
    completa = CI.sql_reporte("p.V", "p.D", ids, "1")
    assert "ETD100175_academic_resource_attempt" in completa and "student_name" not in completa
    simple = CI.sql_reporte("p.V", None, {}, "1")
    assert "ETD100175" not in simple and "VTD10_student_progress_detail" in simple
    try:
        CI.sql_reporte("p.V", "p.D", {**ids, "curso_marketing": "x'; DROP"}, "1")
        assert False
    except ValueError:
        pass


def test_notas_y_demo():
    assert CI._nota("100 | 87.5") == 100 and pd.isna(CI._nota("2026-05-12")) and pd.isna(CI._nota(None))
    p = CI.por_persona(CI.demo(list(range(1, 400))), C.LECCION_CERTIFICADO)
    assert len(p) == 165 and p["certificado"].any() and CI.curso_corto(MKT) == "Marketing (básico)"
    niveles = ["Nivel avanzado", "Nivel básico", "Sin nivel", "Nivel intermedio"]
    assert sorted(niveles, key=CI.orden_nivel) == ["Nivel básico", "Nivel intermedio", "Nivel avanzado", "Sin nivel"]
    assert "certificacion(?:es)?\\b.*\\bindustria" in CI.sql_reporte("p.V", None, {}, "1")


def test_grupos_eliminados_y_ci():
    from tcf10 import data
    el = "(SELECT 'x' AS id)"
    asis = data.sql_vista("asis_res", "VTD10_student_attendance_per_group_summary",
                          ["incremental", "group_name", "attended_sessions"],
                          {"incremental", "group_name", "group_id", "attended_sessions"}, "p.V", "1", el)
    assert "e.id IS NULL" in asis and "LEFT JOIN (SELECT 'x' AS id) AS e" in asis and "ci" in asis
    cur = data.sql_vista("prog_cur", "VTD10_student_progress_per_course_summary",
                         ["incremental", "group_name", "group_start_date", "course_name"],
                         {"incremental", "group_name", "group_start_date", "course_name", "group_id"}, "p.V", "1", el)
    assert "IF(e.id IS NULL, v.`group_name`, NULL)" in cur and "e.id IS NULL AND" not in cur
    sin = data.sql_vista("asis_res", "V", ["incremental"], {"incremental", "group_id"}, "p.V", "1", None)
    assert "JOIN" not in sin
    assert C.grupo_medible(pd.Series(["M0129-CI", "M0103- CI", "G101", None])).tolist() == [False, False, True, True]
    assert "ETD100100_structure" in CI.sql_reporte("p.V", "p.D", {"curso_marketing": "a" * 24,
        "recurso_entregable_marketing": "b" * 24, "config_entregable_marketing": "c" * 24,
        "categoria_config_entregable": "d" * 24}, "1")


def test_identidad_sin_llave_no_falla(monkeypatch):
    from tcf10 import data
    from vista_atenea import comun
    monkeypatch.setattr(data, "identidades", lambda: pd.DataFrame({"huella": ["h1"], "nombre_completo": ["A"]}))
    d = comun.con_identidad(pd.DataFrame({"id_sis": [1]}))
    assert d["nombre_completo"].isna().all()
    d = comun.con_identidad(pd.DataFrame({"id_sis": [1], "huella": ["h1"]}))
    assert d["nombre_completo"].tolist() == ["A"]
