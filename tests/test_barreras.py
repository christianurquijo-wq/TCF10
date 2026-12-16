import pandas as pd

from tcf10 import barreras as B


def test_conectividad_sin_acceso_propio():
    assert B.conectividad("RED WI-FI DEL HOGAR", "CELULAR INTELIGENTE PROPIO") == (False, "")
    assert B.conectividad("RED WI-FI DE UN FAMILIAR O VECINO", "CELULAR INTELIGENTE PROPIO") == (True, "sin conexión propia")
    assert B.conectividad("2. Red Wi-Fi del hogar", "3. Celular inteligente prestado") == (True, "sin dispositivo propio")
    assert B.conectividad("BIBLIOTECA", "NINGUNO")[1] == "sin dispositivo propio y sin conexión propia"
    assert B.conectividad("2. Red Wi-Fi del hogar; 3. Red Wi-Fi de un familiar o vecino",
                          "2. Celular inteligente propio; 4. Computador prestado") == (False, "")
    assert B.conectividad("", "") == (False, "")
    assert B.conectividad("DATOS - CONEXIÓN MÓVIL DE OTRA PERSONA", "TELÉFONO INTELIGENTE PERSONAL")[0]


def test_prioridad_de_barreras():
    df = pd.DataFrame({
        "discapacidad": ["Sí", "No", "No", "No", "Sí"],
        "medio_internet": ["RED WI-FI DE UN FAMILIAR O VECINO", "BIBLIOTECA", "RED WI-FI DEL HOGAR", "", ""],
        "dispositivo_internet": ["CELULAR INTELIGENTE PROPIO"] * 5,
        "estudia": ["SI", "SI", "NO", "NO", "Sin información"], "trabaja": ["NO", "1. SI", "2. SI", "NO", "NO"]})
    out = B.clasificar(df)
    assert out["Barrera"].tolist() == ["Discapacidad", "Conectividad", "Estudia o trabaja", "Ninguna", "Discapacidad"]
    assert out["Barreras identificadas"].iloc[0] == "Discapacidad; Conectividad; Estudia o trabaja"
    assert out["Número de barreras"].tolist() == [3, 2, 1, 0, 1]
    assert out["Detalle estudia o trabaja"].tolist() == ["Estudia", "Estudia y trabaja", "Trabaja", "", ""]
