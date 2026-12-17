import pandas as pd

from tcf10 import config as C
from tcf10 import icp

AUX = "Auxiliar de información y Servicio al cliente con enfoque en Inteligencia Artificial"
MKT = "Marketing Digital y Finanzas con enfoque en IA"
ENC = ["Curso", "Nivel", "Semana", "Módulo", "Sesion", "Modalidad", "Horas", "Horas Decimal"]


def _detalle():
    filas = [ENC]
    for s in range(1, 10):
        filas.append([AUX, "Básico", str(s), str(s), "Sesión", "SINCRÓNICO", "3:56:15 a. m.", "3,94"])
        filas.append([AUX, "Básico", str(s), "", "Recurso", "ASINCRÓNICO ", "12:45:00 a. m.", "7,31"])
    filas.append([MKT, "Intermedio", "1", "1", "Sesión", "SINCRÓNICO", "", "10,00"])
    filas.append([AUX, "Básico", "", "", "Sin semana", "ASINCRÓNICO", "", "1,00"])
    return filas


def test_tabla_acumulada_desde_el_detalle_sin_semana_9():
    t = icp.tabla_lineas(icp.leer_detalle([["título"], *_detalle()]))
    a = t[(t["curso"] == "Auxiliar") & (t["nivel"] == "Básico")].set_index("semana")
    assert list(a.index) == list(range(1, 9))
    assert abs(a.at[1, "horas_semana"] - 11.25) < 1e-9
    assert abs(a.at[3, "horas_acum"] - 33.75) < 1e-9 and abs(a.at[8, "horas_acum"] - 90.0) < 1e-9
    assert abs(a.at[2, "pct_acum"] - 22.5 / 90) < 1e-9
    m = t[(t["curso"] == "Marketing") & (t["nivel"] == "Intermedio")].set_index("semana")
    assert m.at[1, "horas_acum"] == 10 and m.at[8, "horas_acum"] == 10


def test_semana_del_plan_cierra_el_domingo_y_no_hay_semana_9():
    ini = pd.Timestamp("2026-11-10")
    assert icp.semana_plan(ini, "2026-11-09") == 0
    assert icp.semana_plan(ini, "2026-11-10") == 1 and icp.semana_plan(ini, "2026-11-15") == 1
    assert icp.semana_plan(ini, "2026-11-16") == 2 and icp.semana_plan(ini, "2026-11-22") == 2
    assert icp.semana_plan(ini, "2026-11-23") == 3
    assert icp.semana_plan(ini, "2027-01-02") == 8 and icp.semana_plan("2026-11-17", "2027-01-13") == 8
    assert icp.fin_semana(ini, 1) == pd.Timestamp("2026-11-15") and icp.fin_semana(ini, 3) == pd.Timestamp("2026-11-29")
    assert [icp.semana_exigida(s) for s in (0, 1, 2, 3, 4, 8)] == [0, 1, 2, 3, 4, 8]


def test_columnas_icp_por_persona():
    t = icp.tabla_lineas(icp.leer_detalle(_detalle()))
    df = pd.DataFrame({"cohorte": ["Cohorte 1", "Cohorte 1", "Cohorte 2", "Cohorte 1"],
                       "perfil": [AUX, AUX, AUX, "Otro curso"], "nivel": ["Básico"] * 3 + ["Básico"],
                       "fecha_inicio": pd.to_datetime(["2026-11-10"] * 4), "horas_validas": [30.0, 0, 0, 0]})
    out = icp.columnas(df, pd.Timestamp("2026-11-25"), {1: t}, {1: pd.Timestamp("2026-11-10"),
                                                                 2: pd.Timestamp("2026-11-17")})
    assert out.at[0, "semana_plan"] == 3 and out.at[0, "semana_exigida"] == 3
    assert abs(out.at[0, "horas_base_acum"] - 33.75) < 1e-9 and abs(out.at[0, "pct_real"] - 30 / 90) < 1e-9
    assert abs(out.at[0, "pct_real"] / out.at[0, "linea_base"] - 30 / 33.75) < 1e-9
    assert out.at[2, "semana_plan"] == 2 and out.at[2, "origen_linea"] == icp.ORIGEN_FIJO
    assert abs(out.at[2, "linea_base"] - C.LINEA_BASE[("Auxiliar", "Básico")][1]) < 1e-9
    assert abs(out.at[3, "horas_base_acum"] - t[t["semana"] == 3]["horas_acum"].mean()) < 1e-9


def test_semana_1_exige_la_semana_1_completa():
    t = icp.tabla_lineas(icp.leer_detalle(_detalle()))
    df = pd.DataFrame({"cohorte": ["Cohorte 1"], "perfil": [AUX], "nivel": ["Básico"],
                       "fecha_inicio": [pd.Timestamp("2026-11-10")], "horas_validas": [5.625]})
    out = icp.columnas(df, pd.Timestamp("2026-11-11"), {1: t}, {1: pd.Timestamp("2026-11-10")})
    assert out.at[0, "semana_exigida"] == 1 and abs(out.at[0, "horas_base_acum"] - 11.25) < 1e-9


def test_preparar_usa_el_icp_nuevo():
    from tcf10 import data, metrics
    benef, avance, cohortes, _ = data.cargar()
    hoy = pd.Timestamp(cohortes["fecha_inicio"].min()) + pd.Timedelta(days=20)
    df = metrics.preparar(benef, avance, cohortes, hoy)
    fila = df[df["enrolado"] & (df["linea_base"] > 0)].iloc[0]
    assert fila["semana_exigida"] == icp.semana_exigida(fila["semana_plan"])
    assert abs(fila["icp"] - fila["horas_validas"] / (90 * fila["linea_base"])) < 1e-9


def test_cambios_de_icp():
    t = icp.cambios(pd.Series([1.0, 0.5, None]), pd.Series([1.001, 0.6, 0.3]))
    assert list(t.index) == [1, 2]
