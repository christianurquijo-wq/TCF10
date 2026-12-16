import pandas as pd
import pytest

from tcf10 import incentivos as I
from tcf10.seguimiento import FaltaEstructura

VALORES = [
    ["CONTROL DE INCENTIVOS"], [""],
    ["ID SIS", "Nombre", "Incentivo", "Elegible", "Entregado", "Fecha de entrega", "Evidencia"],
    ["101", "A", "Bono de conectividad", "Sí", "Sí", "10/12/2026", "https://drive/acta1"],
    ["101", "A", "Kit", "SI", "", "", ""],
    ["102", "B", "Bono de conectividad", "No", "", "", ""],
    ["", "sin id", "Kit", "Sí", "", "", ""],
    ["103", "C", "", "x", "no", "", ""],
]


def test_leer_normaliza_si_no_y_fechas():
    df = I.leer(VALORES)
    assert list(df["id_sis"]) == [101, 101, 102, 103]
    assert list(df["elegible"]) == [True, True, False, True]
    assert list(df["entregado"]) == [True, False, False, False]
    assert df.loc[0, "fecha_entrega"] == pd.Timestamp("2026-12-10")


def test_por_persona_y_unir():
    p = I.por_persona(I.leer(VALORES)).set_index("id_sis")
    assert p.loc[101, "incentivo_elegible"] and not p.loc[101, "incentivo_entregado"]
    assert p.loc[101, "incentivos"] == "Bono de conectividad (entregado 10/12/2026) · Kit (pendiente)"
    assert not p.loc[102, "incentivo_elegible"] and p.loc[102, "incentivos"] == ""
    assert p.loc[103, "incentivos"] == "Incentivo (pendiente)"
    base = pd.DataFrame({"id_sis": [101, 104, None]})
    u = I.unir(base, I.leer(VALORES))
    assert list(u["incentivo_elegible"]) == [True, False, False]
    assert u.loc[1, "incentivos"] == ""


def test_falta_columna_obligatoria():
    with pytest.raises(FaltaEstructura):
        I.leer([["ID SIS", "Incentivo"], ["1", "Kit"]])
    with pytest.raises(FaltaEstructura):
        I.leer([["Documento"], ["1"]])
    assert I.por_persona(pd.DataFrame()).empty
