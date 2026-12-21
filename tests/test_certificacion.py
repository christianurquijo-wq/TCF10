import pandas as pd

from tcf10 import certificacion as CI
from tcf10 import config as C
from tcf10 import sis_sheet

MKT = "Certificación Industria, nivel básico - Marketing"
AUX = "Certificación Industria, nivel básico - Auxiliar de información"


def _det(filas):
    cols = ["id_sis", "curso", "grupo_curso", "categoria", "leccion", "componente", "componente_id", "completo",
            "fecha", "segundos"]
    return pd.DataFrame(filas, columns=cols)


def test_patron_reconoce_los_cursos():
    s = pd.Series([MKT, AUX, "certificacion de industria x", "Nivel Básico Marketing digital y finanzas",
                   "Prueba Técnica Marketing Digital", None])
    assert C.curso_medible(s).tolist() == [False, False, False, True, False, True]
    assert "NOT REGEXP_CONTAINS" in C.sql_curso_medible() and "(?i)" in C.sql_curso_medible()
    assert "prueba" not in C.sql_curso_certificacion() and "industria" in C.sql_curso_certificacion()


def test_sis_sheet_quita_los_cursos():
    crudas = {"prog_det": pd.DataFrame({"course_name": [MKT, "Nivel Básico"], "x": [1, 2]})}
    out = sis_sheet.sin_cursos_excluidos(crudas)
    assert out["prog_det"]["x"].tolist() == [2]


def test_por_persona_certificado_entregable_y_recursos():
    f = pd.Timestamp("2026-12-10 15:00", tz="UTC")
    det = _det([
        (1, MKT, "G1", "resource", "1. Consulta", "R1", "r1", True, f, 3600),
        (1, MKT, "G1", "resource", "1. Consulta", "R2", "r2", False, None, 0),
        (1, MKT, "G1", "lesson", "Certificación oficial (cierre de lección 4)", "C", "c", True, f, 0),
        (1, MKT, "G1", "lesson", "Entregable: nivel básico - Marketing", "E", "e", False, None, 0),
        (2, AUX, "G2", "resource", "1. Consulta", "R9", "r9", False, None, 0),
        (2, AUX, "G2", "lesson", "Certificación oficial (cierre de lección 4)", "C", "c2", False, None, 0),
    ])
    ins = pd.DataFrame({"id_sis": [1, 2, 3], "curso": [MKT, AUX, AUX], "grupo_curso": ["G1", "G2", "G2"],
                        "progreso": [.8, .1, 0.0], "estado_sis": ["x"] * 3})
    t = CI.por_persona(det, ins, C.LECCION_CERTIFICADO, C.LECCION_ENTREGABLE).set_index("id_sis")
    assert bool(t.loc[1, "certificado"]) and t.loc[1, "etapa"] == "Certificado"
    assert t.loc[1, "entregable"] == "Pendiente" and t.loc[2, "entregable"] == "No aplica"
    assert t.loc[1, "recursos_completados"] == 1 and t.loc[1, "recursos_curso"] == 2 and t.loc[1, "horas"] == 1
    assert t.loc[2, "etapa"] == "En la certificación" and t.loc[3, "etapa"] == "Sin actividad"
    assert CI.certificados_por_id(t.reset_index()).to_dict() == {1: True, 2: False, 3: False}
    t2 = CI.por_persona(det, ins, C.LECCION_CERTIFICADO, C.LECCION_ENTREGABLE, pd.Timestamp("2026-12-09"))
    assert not t2.set_index("id_sis").loc[1, "certificado"]
    r = CI.recursos(det)
    assert set(r["recurso"]) == {"R1", "R2", "R9"} and "id_sis" not in r


def test_demo_y_curso_corto():
    det, ins = CI.demo(list(range(1, 200)))
    t = CI.por_persona(det, ins, C.LECCION_CERTIFICADO, C.LECCION_ENTREGABLE)
    assert len(t) == 160 and t["certificado"].any()
    assert CI.curso_corto(MKT) == "Marketing"
