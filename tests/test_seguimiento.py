import pandas as pd

from tcf10 import config as C
from tcf10 import metrics as M
from tcf10 import seguimiento as S

ENC = ["#", "Mes", "ID SIS", "ID CRM", "Cohorte", "Grupo", "Gestor a cargo", "Estado", "Motivo desercion",
       "Coherencia del motivo"]


def _hoja(filas):
    return [[""] * len(ENC), [""] * len(ENC), ENC] + [["", "", *f] for f in filas]


def test_lee_encabezado_en_fila_3_y_normaliza_estado():
    seg = S.leer(_hoja([
        ["74", "", "Cohorte 1", "A0101", "Ana", "abandono", "Laboral", "Coherente"],
        ["75.0", "", "Cohorte 1", "A0101", "Ana", "Retiro", "", ""],
        ["76", "", "Cohorte 1", "A0101", "Ana", "Activo", "", ""],
        ["77", "", "Cohorte 1", "A0101", "Ana", "Matricula no exitosa", "", ""],
        ["", "", "", "", "", "Abandono", "", ""],
    ]))
    assert list(seg["id_sis"]) == [74, 75, 76, 77]
    assert list(seg["seg_estado"]) == ["Abandono", "Retiro", "Activo", "Matrícula no exitosa"]
    assert list(seg["abandono_confirmado"]) == [True, True, False, False]
    assert list(seg["seg_faltante"]) == ["", "motivo y coherencia del motivo", "", ""]


def test_id_repetido_manda_la_fila_con_estado():
    seg = S.leer(_hoja([["80", "", "", "", "", "Abandono", "Salud", ""], ["80", "", "", "", "", "", "", ""]]))
    assert len(seg) == 1 and seg["seg_estado"].iloc[0] == "Abandono"
    assert seg["seg_faltante"].iloc[0] == "coherencia del motivo"


def test_sin_columna_obligatoria():
    try:
        S.leer([["ID SIS", "Estado"], ["1", "Abandono"]])
    except S.FaltaEstructura as e:
        assert "Motivo" in str(e)
    else:
        raise AssertionError("debió fallar")


def _estado(**kw):
    base = dict(retirado=False, enrolado=True, culmino=False, cohorte_iniciada=True, cohorte_cerrada=False,
                dias_desde_inicio=8, dias_sin_actividad=2, horas_validas=0.0, avance_esperado_h=6.0,
                seg_disponible=True, abandono_confirmado=False)
    f = pd.Series({**base, **kw})
    f["pct_esperado"] = M.avance_frente_esperado(f)
    return M._riesgo(f)


def test_con_seguimiento_solo_cuenta_lo_confirmado():
    assert _estado(abandono_confirmado=True) == C.ABANDONO
    assert _estado(retirado=True) != C.ABANDONO
    assert _estado(cohorte_cerrada=True, horas_validas=0.0) == C.NO_APROBADO
    assert _estado(abandono_confirmado=True, culmino=True, horas_validas=63.0) == C.APROBADO
    assert _estado(seg_disponible=False, retirado=True) == C.ABANDONO
    assert _estado(seg_disponible=False, cohorte_cerrada=True, horas_validas=0.0) == C.ABANDONO


def test_unir_y_alertas():
    benef = pd.DataFrame({"id_sis": [74, 75, 99], "grupo": ["A0101"] * 3, "gestor": ["Ana"] * 3})
    seg = S.leer(_hoja([["74", "", "", "A0101", "Ana", "Abandono", "Laboral", "Coherente"],
                        ["75", "", "", "A0101", "Ana", "Retiro", "Viaje", ""]]))
    b = S.unir(benef, seg)
    assert list(b["abandono_confirmado"]) == [True, True, False]
    assert list(b["seg_en_hoja"]) == [True, True, False]
    df = b.assign(enrolado=True, retirado=False, culmino=False)
    al = M.alertas_seguimiento(df)
    assert set(al["alerta"]) == {"Retiro sin coherencia del motivo",
                                 "No aparece en el seguimiento interno (ID SIS no encontrado)"}


def test_fecha_y_enlaces_de_evidencia():
    enc = ENC[:8] + ["Motivo desercion", "Fecha deserción", "Coherencia del motivo"]
    valores = [[""] * len(enc), [""] * len(enc), enc,
               ["", "", "74", "", "", "", "", "Abandono", "Laboral", "02/12/2026", "Acta llamada"],
               ["", "", "75", "", "", "", "", "Retiro", "Salud", "", "ver https://drive.google.com/x"],
               ["", "", "76", "", "", "", "", "Activo", "", "", ""]]
    seg = S.leer(valores, enlaces={3: ["https://drive.google.com/acta"]})
    s = seg.set_index("id_sis")
    assert s.loc[74, "seg_fecha"] == pd.Timestamp("2026-12-02")
    assert s.loc[74, "seg_enlaces"] == ["https://drive.google.com/acta"]
    assert s.loc[75, "seg_enlaces"] == ["https://drive.google.com/x"]
    assert s.loc[74, "seg_faltante"] == "" and s.loc[75, "seg_faltante"] == "fecha"
    assert S.columna(valores, "seg_coherencia") == 10
    ab = S.abandonos(seg)
    assert list(ab["id_sis"]) == [74, 75]
    ab = S.abandonos(seg, pd.Timestamp("2026-12-01"))
    assert ab.empty
    ab = S.abandonos(seg, pd.Timestamp("2026-12-02"))
    assert list(ab["id_sis"]) == [74] and ab["ab_razon"].iloc[0] == "Laboral"


def test_reconstruccion_a_una_fecha_trae_los_abandonos_de_ese_dia_o_antes():
    benef = pd.DataFrame({"id_sis": [1, 2, 3, 4], "grupo": ["A"] * 4})
    seg = pd.DataFrame({"id_sis": pd.array([1, 2, 3, 4], dtype="Int64"), "seg_documento": ["", "", "", ""],
                        "seg_estado": ["Abandono", "Retiro", "Abandono", "En formación"],
                        "seg_fecha": pd.to_datetime(["2026-11-10", "2026-12-10", "2026-12-11", None]),
                        "abandono_confirmado": [True, True, True, False], "seg_faltante": ["", "", "", ""]})
    b = S.unir(benef, S.a_la_fecha(seg, pd.Timestamp("2026-12-10")))
    assert list(b["abandono_confirmado"]) == [True, True, False, False]
    assert list(S.unir(benef, seg)["abandono_confirmado"]) == [True, True, True, False]
    sin_fecha = seg.assign(seg_fecha=pd.NaT)
    assert not S.unir(benef, S.a_la_fecha(sin_fecha, pd.Timestamp("2026-12-10")))["abandono_confirmado"].any()


def test_fila_sin_id_sis_se_ubica_por_documento():
    from tcf10.base_atenea import huella
    benef = pd.DataFrame({"id_sis": [10, 11], "huella": huella(pd.Series(["1000000001", "1000000002"]))})
    seg = pd.DataFrame({"id_sis": pd.array([None, 11], dtype="Int64"), "seg_documento": ["1000000001", ""],
                        "seg_estado": ["Abandono", "En formación"], "seg_fecha": pd.to_datetime(["2026-11-10", None]),
                        "abandono_confirmado": [True, False], "seg_faltante": ["", ""]})
    b = S.unir(benef, seg)
    assert list(b["abandono_confirmado"]) == [True, False]


def test_caso_especial_sdis_en_columna_az_sin_encabezado():
    def fila(ident, estado, sdis):
        r = ["", "", ident, "", "", "", "", estado, "", ""] + [""] * (S.COLUMNA_SDIS - 10 + 1)
        r[S.COLUMNA_SDIS] = sdis
        return r
    hoja = [[""] * len(ENC), [""] * len(ENC), ENC,
            fila("90", "Activo", "Caso especial SDIS"), fila("91", "Activo", ""),
            fila("92", "Activo", ""), fila("92", "", "caso especial sdis ")]
    seg = S.leer(hoja).set_index("id_sis")
    assert bool(seg.at[90, "caso_sdis"]) and not bool(seg.at[91, "caso_sdis"]) and bool(seg.at[92, "caso_sdis"])


def test_caso_especial_sdis_por_encabezado_y_union():
    enc = ENC + ["Caso especial SDIS"]
    hoja = [[""] * len(enc), [""] * len(enc), enc,
            ["", "", "10", "", "", "", "", "Activo", "", "", "Caso especial SDIS"],
            ["", "", "11", "", "", "", "", "Activo", "", "", ""]]
    seg = S.leer(hoja)
    benef = pd.DataFrame({"id_sis": [10, 11, 12]})
    b = S.unir(benef, seg)
    assert list(b["caso_sdis"]) == [True, False, False]
