import pandas as pd

from tcf10 import envios as EN


def _tabla():
    return pd.DataFrame({"ID": ["1", "2", "3"], "Estudiantes": ["Ana", "Beto", "Caro"], "Última conexión": ["", "", ""],
                         "Curso Progreso": ["100%", "25%", "N.A."]})


def _info():
    return pd.DataFrame({"id_sis": [1, 2, 3], "Documento": ["100", "200", "300"], "Programa": ["Aux"] * 3,
                         "Nivel": ["Básico"] * 3, "Grupo": ["G1", "G1", "G2"]})


def _hist():
    return EN.leer([EN.ENCABEZADOS,
                    ["10/12/2026 09:00", "1", "100", "Ana", "c1", "Curso", "a.csv", "CSV", "x@kuepa.com"],
                    ["12/12/2026 10:00", "1", "100", "Ana", "c1", "Curso", "b.csv", "CSV", "x@kuepa.com"],
                    ["12/12/2026 10:00", "2", "200", "Beto", "c2", "Otro", "b.csv", "CSV", "x@kuepa.com"]])


def test_completar_columnas_y_envios():
    t = EN.completar(_tabla(), _info(), EN.resumen(_hist()), "c1")
    assert list(t.columns) == ["ID", "Estudiantes", "Documento", "Programa", "Nivel", "Grupo", "Última conexión",
                               "Curso Progreso", EN.COL_FECHA, EN.COL_N]
    c = t.set_index("ID")
    assert c.loc["1", EN.COL_FECHA] == "10/12/2026" and c.loc["1", EN.COL_N] == 2
    assert c.loc["2", EN.COL_N] == 0
    assert c.loc["3", "Documento"] == "300"
    assert EN.filtrar_presentacion(t, "No presentados")["ID"].tolist() == ["2", "3"]
    assert EN.filtrar_presentacion(t, "Presentados")["ID"].tolist() == ["1"]


def test_para_atenea_solo_aprobados():
    t = EN.completar(_tabla(), _info(), EN.resumen(_hist()), "c1")
    ahora = pd.Timestamp("2026-12-16 15:30")
    a, excluidos = EN.para_atenea(t, aprobados={1, 2}, ahora=ahora)
    assert a["ID"].tolist() == ["1", "2"] and excluidos == 1
    c = a.set_index("ID")
    assert c.loc["1", EN.COL_FECHA] == "10/12/2026"
    assert c.loc["2", EN.COL_FECHA] == "16/12/2026"
    filas = EN.filas_registro(a, "c1", "Curso", "x.csv", "CSV", "yo@kuepa.com", ahora)
    assert len(filas) == 2 and filas[0][0] == "16/12/2026 15:30" and filas[1][1] == "2" and filas[1][2] == "200"
    assert len(filas[0]) == len(EN.ENCABEZADOS)


def test_leer_tolera_vacios_y_encabezados_sin_tilde():
    assert EN.leer([]).empty
    h = EN.leer([["fecha de envio", "id sis", "curso id"], ["", "1", "c1"], ["01/12/2026", "x", "c1"],
                 ["02/12/2026 08:00", "5", "c9"]])
    assert h["id_sis"].tolist() == [5]
