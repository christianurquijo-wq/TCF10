import io
import zipfile

import pandas as pd

from tcf10 import evidencias as E


def _piezas():
    lecciones = pd.DataFrame({"leccion_id": ["b2", "a1", "c3"], "leccion": ["Feedback 1", "Bienvenida  ", "Feedback 1"],
                              "capitulo_id": ["k1", "k1", "k2"], "mediana_completado": [2, 1, None]})
    resumen = pd.DataFrame({"id_sis": [12, 1348, 7], "nombre_sis": ["ana prueba", "x", "ana sin nombre"],
                            "progreso_curso": [30.4, 84.5, None], "tiempo_curso": [66453, 193563, 0]})
    avance = pd.DataFrame({
        "id_sis": [12, 12, 1348, 1348],
        "leccion_id": ["a1", "b2", "a1", "b2"],
        "progreso_leccion": [1.0, None, 1.0, 0.71],
        "tiempo_leccion": [5640, None, 5640, 2726],
        "recursos": [3, 4, 3, 4], "recursos_completados": [3, 1, 3, 3], "tiempo_recursos": [5640, 900, 5640, 2726]})
    conexion = pd.DataFrame({"id_sis": [12, 1348], "ultima_conexion": pd.to_datetime(["2026-12-14 15:11:40",
                                                                                     "2026-12-14 11:25:00"])})
    return dict(lecciones=lecciones, resumen=resumen, avance=avance, conexion=conexion)


def test_formatos():
    assert E.tiempo(66453) == "18h 27m 33s"
    assert E.tiempo(None) == E.TIEMPO_CERO == "0h 0m 0s"
    assert E.porcentaje(70.5) == "71%" and E.porcentaje(None) == E.SIN_DATO


def test_tabla_igual_a_la_plataforma():
    t = E.armar_tabla("Nivel Básico - Marketing", nombres={1348: "Pedro Prueba"}, **_piezas())
    assert list(t.columns[:5]) == ["ID", "Estudiantes", "Última conexión", "Nivel Básico - Marketing Progreso",
                                   "Nivel Básico - Marketing Tiempo académico"]
    assert list(t.columns[5:]) == ["Bienvenida   Progreso", "Bienvenida   Tiempo académico", "Feedback 1 Progreso",
                                   "Feedback 1 Tiempo académico", "Feedback 1 (2) Progreso",
                                   "Feedback 1 (2) Tiempo académico"]
    c = t.set_index("ID")
    assert c.loc["12", "Estudiantes"] == "Ana Prueba" and c.loc["1348", "Estudiantes"] == "Pedro Prueba"
    assert c.loc["12", "Última conexión"] == "14/12/2026 15:11"
    assert c.loc["12", "Nivel Básico - Marketing Progreso"] == "30%"
    assert c.loc["12", "Nivel Básico - Marketing Tiempo académico"] == "18h 27m 33s"
    assert c.loc["12", "Bienvenida   Progreso"] == "100%" and c.loc["12", "Bienvenida   Tiempo académico"] == "1h 34m 0s"
    assert c.loc["12", "Feedback 1 Progreso"] == "25%"
    assert c.loc["12", "Feedback 1 Tiempo académico"] == "0h 15m 0s"
    assert c.loc["1348", "Feedback 1 Progreso"] == "71%"
    assert c.loc["12", "Feedback 1 (2) Progreso"] == "N.A."
    assert c.loc["7", "Feedback 1 (2) Tiempo académico"] == "0h 0m 0s"
    assert c.loc["7", "Nivel Básico - Marketing Progreso"] == "N.A." and c.loc["7", "Última conexión"] == ""


def test_orden_por_fecha():
    l = E.ordenar_lecciones(_piezas()["lecciones"], "fecha")
    assert l["leccion_id"].tolist() == ["a1", "b2", "c3"]


def test_csv_y_zip():
    t = E.armar_tabla("Curso", **_piezas())
    b = E.csv_bytes(t)
    assert b.startswith("﻿".encode()) and "Última conexión".encode() in b
    nombre = E.nombre_archivo("Nivel Básico - Marketing digital", "aprobados", pd.Timestamp("2026-12-15"))
    assert nombre.endswith("_2026-12-15.csv") and " " not in nombre
    z = zipfile.ZipFile(io.BytesIO(E.zip_cursos({"A": t, "B": t}, "todos", pd.Timestamp("2026-12-15"))))
    assert len(z.namelist()) == 2


def test_sin_avance():
    p = _piezas()
    p["avance"] = p["avance"].iloc[0:0]
    t = E.armar_tabla("Curso", **p)
    assert (t["Bienvenida   Progreso"] == "N.A.").all()
