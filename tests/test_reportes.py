import pandas as pd

from tcf10 import analisis as A
from tcf10 import config as C
from tcf10 import reportes as R
from tcf10.base_atenea import huella

T = pd.Timestamp


def _base():
    docs = ["1", "2", "3", "4", "5", "6"]
    return pd.DataFrame({
        "id_sis": [11, 12, 13, 14, 15, None], "huella": huella(pd.Series(docs)),
        "cohorte": ["Cohorte 1"] * 5 + ["Cohorte 2"], "perfil": ["Aux"] * 3 + ["Ofi"] * 3,
        "nivel": ["Básico"] * 6, "grupo": ["A1", "A1", "A1", "M1", "M1", "B1"], "gestor": ["G"] * 6,
        "enrolado": [True] * 6, "retirado": [False] * 6, "culmino": [False, False, False, False, True, False],
        "cohorte_iniciada": [True] * 5 + [False],
        "riesgo": [C.EN_FORMACION, C.EN_SEGUIMIENTO, C.RIESGO_ALTO, C.INACTIVO, C.APROBADO, C.POR_INICIAR],
        "icp": [0.9, 0.65, 0.2, 0.05, 1.2, None], "horas_validas": [30, 20, 8, 1, 64, 0],
        "fi_grupo": [T("2026-11-10")] * 5 + [T("2026-11-17")],
        "nivel_estrategia": ["Bajo", "Medio", "Alto", "Alto", None, None],
        "criterio_estrategia": ["", "4 días sin conexión", "2 sesiones sin asistencia", "9 días sin conexión", "", ""],
        "discapacidad": ["Sí", "No", "Sí", "No", "No", "No"], "tipo_discapacidad": ["Visual", "", "Visual", "", "", ""]})


def _ab():
    return pd.DataFrame({"id_sis": [None, 12], "documento": ["4", ""], "fecha": [T("2026-11-10"), T("2026-11-24")],
                         "motivo": ["Laboral", "retiro voluntario"], "causa": ["Laboral", R.NO_TIPIFICADA],
                         "enlaces": [[], []], "estado_seg": ["Retiro", "Abandono"]})


def test_definiciones_activo_en_ritmo_y_abandono_por_fecha():
    m = R.marcar(_base(), _ab(), T("2026-11-22"))
    assert list(m["abandono"]) == [False, False, False, True, False, False]
    assert m.loc[3, "estado_reporte"] == C.ABANDONO and m.loc[3, "causa_abandono"] == "Laboral"
    assert list(m["activo"]) == [True, True, True, False, True, True]
    assert list(m["en_ritmo"]) == [True, True, False, False, True, False]
    i = R.indicadores(m)
    assert i["enrolados"] == 5 and i["activos"] == 4 and i["abandonos"] == 1 and i["aprobados"] == 1
    assert i["retencion"] == 0.8 and i["en_ritmo_pct"] == 0.6
    m2 = R.marcar(_base(), _ab(), T("2026-11-24"))
    assert m2["abandono"].sum() == 2


def test_embudo_causas_alertas_y_movimientos():
    m = R.marcar(_base(), _ab(), T("2026-11-30"))
    e = R.embudo(m)
    assert list(e["personas"][:4]) == [5, 3, 2, 1] and pd.isna(e["personas"].iloc[4])
    c = R.causas(m).set_index("causa")
    assert c.loc["Laboral", "abandonos"] == 1 and c.loc[R.NO_TIPIFICADA, "abandonos"] == 1
    al = R.alertas(m).set_index("condicion")
    assert al.loc["Sesiones sin asistencia", "Alto"] == 1 and al.loc["Días sin conexión o consumo", "Medio"] == 0
    antes = R.marcar(_base(), _ab(), T("2026-11-22"))
    mov = R.movimientos(antes, m, T("2026-11-22"), T("2026-11-30"))
    assert list(mov["abandonos"]["id_sis"]) == [12]
    assert R.causa("  laboral ") == "Laboral" and R.causa("") == R.SIN_CAUSA and R.causa("x") == R.NO_TIPIFICADA


def test_calendario_dominical_y_cortes():
    i0 = T("2026-11-10")
    assert R.domingo_semana(i0, 1) == T("2026-11-15") and R.domingo_semana(i0, 2) == T("2026-11-22")
    assert R.semana_de(i0, T("2026-11-15")) == 1 and R.semana_de(i0, T("2026-11-16")) == 2
    assert R.cortes_cumplidos(i0, T("2026-12-07")) == {2: T("2026-11-22"), 4: T("2026-12-06")}
    assert R.inicio_cohortes(_base()) == {"Cohorte 1": T("2026-11-10"), "Cohorte 2": T("2026-11-17")}


def test_enfoque_enmascara_y_rezago():
    m = R.marcar(_base(), _ab(), T("2026-11-22"))
    t = R.enfoque(m)
    assert t.iloc[0]["personas"] == 2 and t.iloc[0]["nivel_alto"] == 1
    assert R.enmascarar(t, ["personas"]).iloc[0]["personas"] == 2
    v = R.enmascarar(t, ["personas", "nivel_alto"], 5)
    assert v.iloc[0]["personas"] == "< 5" and v.iloc[0]["nivel_alto"] == "< 5"
    assert list(R.alertas_discapacidad(m)["id_sis"]) == [13]


def test_activos_por_periodo():
    act = pd.DataFrame({"fecha": [T("2026-11-16"), T("2026-11-16"), T("2026-11-17"), T("2026-11-23")],
                        "id_sis": [11, 11, 12, 11], "tipo": ["ingreso", "consumo", "asistencia", "ingreso"]})
    d = R.activos_por_periodo(act, [11, 12], "D").set_index("periodo")
    assert d.loc[T("2026-11-16"), "activos"] == 1 and d.loc[T("2026-11-16"), "consumo"] == 1
    w = R.activos_por_periodo(act, [11, 12], "W").set_index("periodo")
    assert w.loc[T("2026-11-22"), "activos"] == 2 and w.loc[T("2026-11-29"), "activos"] == 1


def test_analisis_de_la_pestana():
    an = A.leer([["Tipo", "Cohorte", "Fecha de corte", "Análisis", "Responsable"],
                 ["Semanal", "", "22/11/2026", "Buena semana", "Ana"],
                 ["Corte S2", "Cohorte 1", "22/11/2026", "Corte bien", ""], ["", "", "", "", ""]])
    assert len(an) == 2 and an.iloc[0]["cohorte"] == "Todas"
    assert len(A.buscar(an, "Semanal", T("2026-11-22"))) == 1
    assert len(A.buscar(an, "Corte S2", T("2026-11-22"), "Cohorte 1")) == 1
    assert len(A.buscar(an, "Corte S2", T("2026-11-22"), "Cohorte 2")) == 0


def test_redactar_borrador_de_analisis():
    m = R.marcar(_base(), _ab(), T("2026-11-22"))
    t = R.redactar("Corte S2", m, None, 2)
    assert t.startswith("La retención es 80,0 % de 5 enrolados (por encima de la referencia de 65 %)")
    assert "1 abandonos" in t and "Decisión del corte S2: acciones de puesta al día" in t


def test_tipos_y_estados_del_enfoque_diferencial():
    assert R.tipo_limpio("Multiple") == "Múltiple" and R.tipo_limpio("Fisica") == "Física"
    assert R.tipo_limpio("Auditiva, visual") == "Múltiple" and R.tipo_limpio("Alteracion desarrollo") == \
        "Alteración del desarrollo"
    assert R.tipo_limpio(None) == "Sin dato"
    m = R.marcar(_base(), _ab(), T("2026-11-22"))
    e = R.estado_enfoque(m)
    assert list(e) == ["Activas en ritmo", "Activas con rezago", "Activas con rezago", "Abandono",
                       "Aprobadas (≥ 70 %)", "Otro estado"]


def test_nombres_completos_en_lugar_de_iniciales(monkeypatch):
    from tcf10 import data, ui
    ident = pd.DataFrame({"huella": huella(pd.Series(["1", "2"])), "nombre_completo": ["Ana Pérez", ""]})
    monkeypatch.setattr(data, "identidades", lambda: ident)
    df = pd.DataFrame({"huella": huella(pd.Series(["1", "2", "3"])), "nombre": ["A.P.", "B.C.", "C.D."]})
    assert list(ui.nombres(df)) == ["Ana Pérez", "B.C.", "C.D."]


def test_poblacion_enfoque_discapacidad_y_sdis():
    from tcf10 import reportes as R
    df = pd.DataFrame({"enrolado": [True, True, True, False], "cohorte_iniciada": [True] * 4,
                       "discapacidad": ["Sí", "No", "Sí", "Sí"], "tipo_discapacidad": ["visual", "", "fisica", ""],
                       "caso_sdis": [False, True, True, True]})
    assert list(R.poblacion_enfoque(df).index) == [0, 2]
    sd = R.poblacion_enfoque(df, R.POBLACION_SDIS)
    assert list(sd.index) == [1, 2]
    assert list(R.tipo_enfoque(sd)) == [R.SIN_DISCAPACIDAD, R.tipo_limpio("fisica")]
    assert R.poblacion_enfoque(df.drop(columns="caso_sdis"), R.POBLACION_SDIS).empty
