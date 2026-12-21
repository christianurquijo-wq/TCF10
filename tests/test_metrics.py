import pandas as pd
import pytest

from tcf10 import config as C
from tcf10 import metrics as M


def _base(n_culm=0, n_activos=0, n_sin=0, cerrada=False):
    filas, avance = [], []
    i = 0
    for tipo, n in (("culm", n_culm), ("act", n_activos), ("sin", n_sin)):
        for _ in range(n):
            i += 1
            filas.append({"id_sis": i, "documento": str(i), "nombre": "Ana Pérez", "cohorte": "Cohorte 1",
                          "poblacion": "Abierta", "perfil": "Auxiliar", "nivel": "A1", "grupo": "G1",
                          "docente": "D1", "gestor": "Ge1", "franja": "Mañana", "enrolado": tipo != "sin",
                          "estado": "Activo" if tipo != "sin" else "Entregado", "lab_inicio": "Desempleado",
                          "certificado": None, "formal_t3": None})
            if tipo == "culm":
                avance.append({"id_sis": i, "horas_sinc": 31.5, "horas_asinc": 40, "sesiones_asistidas": 10,
                               "ultima_actividad": pd.Timestamp("2026-11-10")})
            elif tipo == "act":
                avance.append({"id_sis": i, "horas_sinc": 5, "horas_asinc": 5, "sesiones_asistidas": 2,
                               "ultima_actividad": pd.Timestamp("2026-11-12")})
    fin = "2026-11-10" if cerrada else "2026-12-30"
    coh = pd.DataFrame([{"cohorte": "Cohorte 1", "fecha_inicio": pd.Timestamp("2026-09-21"),
                         "fecha_fin": pd.Timestamp(fin), "tipo": "Cerrada"}])
    return M.preparar(pd.DataFrame(filas), pd.DataFrame(avance), coh, pd.Timestamp("2026-11-13"))


def test_redondeo_tipo_excel():
    assert M._redondear_pct(0.975) == 98
    assert M._redondear_pct(0.9749) == 97
    assert M._redondear_pct(None) is None


def test_culminacion_respeta_topes():
    df = _base(n_culm=1)
    assert bool(df["culmino"].iloc[0])
    assert df["horas_validas"].iloc[0] == pytest.approx(71.5)


def test_horas_de_mas_no_compensan():
    df = _base(n_culm=1)
    df2 = M.preparar(df[["id_sis", "documento", "nombre", "cohorte", "poblacion", "perfil", "nivel", "grupo",
                         "docente", "gestor", "franja", "enrolado", "estado", "lab_inicio", "certificado",
                         "formal_t3"]],
                     pd.DataFrame([{"id_sis": 1, "horas_sinc": 0, "horas_asinc": 200, "sesiones_asistidas": 0,
                                    "ultima_actividad": pd.Timestamp("2026-11-12")}]),
                     pd.DataFrame([{"cohorte": "Cohorte 1", "fecha_inicio": pd.Timestamp("2026-09-21"),
                                    "fecha_fin": pd.Timestamp("2026-12-30"), "tipo": "Cerrada"}]),
                     pd.Timestamp("2026-11-13"))
    assert df2["horas_validas"].iloc[0] == pytest.approx(C.HORAS_ASINCRONICAS)
    assert not bool(df2["culmino"].iloc[0])


def test_enrolamiento_en_curso_no_es_incumplido():
    df = _base(n_activos=50, n_sin=50)
    p = {x["clave"]: x for x in M.pagos(df)}["enrolamiento"]
    assert p["estado"] in {"En curso", "No cumplido"}
    assert p["alcanzado_pct"] == 50
    assert p["faltan"] == 50


def test_pago_culminacion_por_persona():
    df = _base(n_culm=10, n_activos=5)
    p = {x["clave"]: x for x in M.pagos(df)}["culminacion"]
    assert p["culminados"] == 10
    assert p["monto_actual"] == pytest.approx(10 * C.VALOR_POR_CULMINADO)


def test_activo_rezagado_es_riesgo_alto():
    df = _base(n_activos=1)
    assert df["riesgo"].iloc[0] == C.RIESGO_ALTO


def test_cohortes_agrupan_grupos_de_la_misma_semana():
    from tcf10.data import agrupar_cohortes
    s = pd.Series(pd.to_datetime(["2026-11-10", "2026-11-11", "2026-11-17", "2026-11-18", "2027-02-01", None]))
    c = agrupar_cohortes(s).tolist()
    assert c[0] == c[3] == "Cohorte 1 · 10–18 nov 2026"
    assert c[4] == "Cohorte 2 · 1 feb 2027"
    assert c[5] == "Sin grupo con fecha"


def _estado(**kw):
    base = dict(retirado=False, enrolado=True, culmino=False, cohorte_iniciada=True, cohorte_cerrada=False,
                dias_desde_inicio=8, dias_sin_actividad=2, horas_validas=0.0, avance_esperado_h=6.0)
    f = pd.Series({**base, **kw})
    f["pct_esperado"] = M.avance_frente_esperado(f)
    return M._riesgo(f)


def test_linea_base_icp_como_la_db_formacion():
    assert abs(C.linea_base("Marketing y finanzas", "Básico", 21) - 0.64478) < 1e-4
    assert C.linea_base("Auxiliar y servicio al cliente", "Avanzado", 56) == 1.0
    assert C.linea_base("Marketing y finanzas", "Básico", 0) == 0.0
    assert abs(C.linea_base("Marketing y finanzas", "Básico", 3.5) - 0.20847 / 2) < 1e-4
    esperado = 90 * C.linea_base("Marketing y finanzas", "Básico", 21)
    assert _estado(avance_esperado_h=esperado, horas_validas=40.0) == C.EN_SEGUIMIENTO
    assert _estado(avance_esperado_h=0.0) == C.EN_FORMACION


def test_estado_por_avance_esperado_y_finales():
    assert _estado(avance_esperado_h=40.0, horas_validas=30.0) == C.EN_FORMACION
    assert _estado(avance_esperado_h=40.0, horas_validas=29.0) == C.EN_SEGUIMIENTO
    assert _estado(avance_esperado_h=40.0, horas_validas=3.0) == C.INACTIVO
    assert _estado(culmino=True, horas_validas=63.0) == C.APROBADO
    assert _estado(cohorte_cerrada=True, horas_validas=40.0) == C.NO_APROBADO
    assert _estado(cohorte_cerrada=True, horas_validas=0.0) == C.ABANDONO
    assert _estado(retirado=True) == C.ABANDONO
    assert _estado(cohorte_iniciada=False) == C.POR_INICIAR
    assert _estado(enrolado=False) == C.NO_FORMALIZADO


def _persona(i, sinc_clases, asinc, a_la_fecha, totales, ult_plat, inicio="2026-11-01", fin="2026-12-30"):
    benef = {"id_sis": i, "documento": str(i), "nombre": "X", "cohorte": "Cohorte 1", "poblacion": "Abierta",
             "perfil": "Auxiliar", "nivel": "A1", "grupo": "G1", "docente": "D1", "gestor": "Ge1",
             "franja": "Mañana", "enrolado": True, "estado": "Activo", "lab_inicio": "", "certificado": None,
             "formal_t3": None}
    av = {"id_sis": i, "horas_sinc": sinc_clases * C.HORAS_POR_SESION, "horas_asinc": asinc,
          "sesiones_asistidas": sinc_clases, "sesiones_registradas": a_la_fecha, "sesiones_a_la_fecha": a_la_fecha,
          "sesiones_totales": totales, "ultima_plataforma": pd.Timestamp(ult_plat) if ult_plat else pd.NaT,
          "ultima_actividad": pd.Timestamp("2026-11-12")}
    return benef, av


def _tipificados(personas, hoy="2026-11-20", fin="2026-12-30"):
    b, a = zip(*personas)
    coh = pd.DataFrame([{"cohorte": "Cohorte 1", "fecha_inicio": pd.Timestamp("2026-11-01"),
                         "fecha_fin": pd.Timestamp(fin), "tipo": "Cerrada"}])
    return M.preparar(pd.DataFrame(b), pd.DataFrame(a), coh, pd.Timestamp(hoy)).set_index("id_sis")


def test_tipificacion_por_clases_asistidas():
    df = _tipificados([_persona(1, 2, 10, 4, 15, "2026-11-19"),
                       _persona(2, 1, 10, 4, 15, "2026-11-19"),
                       _persona(3, 0, 10, 4, 15, "2026-11-19"),
                       _persona(4, 0, 10, 14, 15, "2026-11-19"),
                       _persona(5, 8, 58.5, 10, 15, "2026-11-19")])
    assert df.loc[1, "tipo_ruta"] == "Solo plataforma" and df.loc[1, "clases_faltantes"] == 0
    assert df.loc[2, "tipo_ruta"] == "1 clase + plataforma"
    assert df.loc[3, "tipo_ruta"] == "2 clases + plataforma"
    assert df.loc[4, "tipo_ruta"] == "No alcanza" and bool(df.loc[4, "critico"])
    assert df.loc[5, "tipo_ruta"] == "Ya aprobó" and df.loc[5, "faltan_h"] == 0
    assert df.loc[1, "faltan_h"] == pytest.approx(45) and df.loc[1, "faltan_plataforma_h"] == pytest.approx(45)
    assert df.loc[3, "faltan_plataforma_h"] == pytest.approx(45)


def test_sin_uso_de_plataforma():
    df = _tipificados([_persona(1, 1, 0, 3, 15, None),
                       _persona(2, 1, 6, 3, 15, "2026-11-10"),
                       _persona(3, 1, 6, 3, 15, "2026-11-18")])
    assert bool(df.loc[1, "sin_plataforma"]) and "0 h en plataforma" in df.loc[1, "motivo_critico"]
    assert bool(df.loc[2, "sin_plataforma"]) and "10 días" in df.loc[2, "motivo_critico"]
    assert not bool(df.loc[3, "critico"])


def test_grupo_cerrado_sin_aprobar_no_alcanza():
    df = _tipificados([_persona(1, 2, 20, 15, 15, "2026-11-19")], hoy="2027-01-05")
    assert df.loc[1, "tipo_ruta"] == "No alcanza"


def test_vista_interna_solo_para_correos_listados(monkeypatch):
    from vista_atenea import acceso
    monkeypatch.setattr(acceso, "_cfg", lambda: {"internos": ["Christian.Urquijo@kuepa.com"]})
    assert acceso.es_interno({"nombre": "christian.urquijo@kuepa.com", "via": "google"})
    assert not acceso.es_interno({"nombre": "otra@kuepa.com", "via": "google"})
    assert not acceso.es_interno({"nombre": "christian.urquijo@kuepa.com", "via": "usuario"})
    assert not acceso.es_interno(None)


def test_feedback_meta_por_clase_y_critico():
    import pandas as pd
    from tcf10 import metrics as M
    from tcf10 import sis_sheet as S
    hoy = pd.Timestamp("2026-11-20")
    df = pd.DataFrame({"id_sis": pd.array([1, 2, 3, 4], dtype="Int64"), "grupo": ["G1", "G1", "G2", "G1"],
                       "enrolado": True, "retirado": [False, False, False, True], "cohorte_iniciada": True,
                       "culmino": False, "cohorte_cerrada": False, "critico": False, "motivo_critico": ""})
    asis = pd.DataFrame({"grupo": ["G1"] * 5, "session_id": list("abcde"),
                         "fecha": pd.to_datetime(["2026-11-10", "2026-11-12", "2026-11-14", "2026-11-17", "2026-11-20"])})
    crudo = pd.DataFrame({"incremental": ["1", "1", "1", "2", "2"],
                          "feedback": ["Feedback 1", "Feedback 2", "Feedback 3", "Feedback 1", "Feedback 2"],
                          "completado": ["true", "true", "true", "true", "false"], "fecha": ""})
    r = M.feedback(df, S.feedbacks(crudo), asis, hoy).set_index("id_sis")
    assert r.loc[1, "feedbacks_meta"] == 4 and r.loc[1, "feedbacks_hechos"] == 3 and r.loc[1, "estado_feedback"] == "1 pendiente"
    assert r.loc[2, "feedbacks_hechos"] == 1 and r.loc[2, "feedbacks_atraso"] == 3
    assert r.loc[2, "estado_feedback"] == "3 o más pendientes" and r.loc[2, "critico"]
    assert "3 feedbacks pendientes (lleva 1 de 4)" in r.loc[2, "motivo_critico"]
    assert not r.loc[1, "critico"] and r.loc[3, "estado_feedback"] == "Aún no aplica"
    assert pd.isna(r.loc[4, "feedbacks_meta"]) and not r.loc[4, "critico"]


def test_grupos_una_fila_por_grupo_aunque_falten_datos():
    import pandas as pd
    from tcf10 import metrics as M
    df = pd.DataFrame({"cohorte": ["C1"] * 4, "grupo": ["G1"] * 4, "perfil": ["A", "A", "Sin dato", "A"],
                       "nivel": "N", "docente": ["D1", "D1", "Sin dato", "D1"], "gestor": "X", "franja": "Mañana",
                       "id_sis": [1, 2, 3, 4], "estado": "Activo", "culmino": False, "horas_validas": 1.0,
                       "riesgo": "Bajo", "enrolado": True, "retirado": False})
    g = M.grupos(df)
    assert len(g) == 1 and g.iloc[0]["docente"] == "D1" and g.iloc[0]["integrantes"] == 4


def _base_estrategia(**cols):
    import pandas as pd
    n = len(next(iter(cols.values())))
    base = {"enrolado": [True] * n, "retirado": [False] * n, "culmino": [False] * n,
            "cohorte_iniciada": [True] * n, "cohorte_cerrada": [False] * n, "dias_desde_inicio": [20] * n,
            "sesiones_a_la_fecha": [3] * n, "sesiones_asistidas": [3] * n, "no_alcanza": [False] * n,
            "abandono_confirmado": [False] * n, "ultimo_ingreso": [pd.Timestamp("2026-12-13")] * n,
            "ultimo_completado": [pd.Timestamp("2026-12-13")] * n}
    base.update(cols)
    return pd.DataFrame(base)


def test_estrategia_niveles_por_dias_y_sesiones():
    import pandas as pd
    from tcf10 import metrics as M
    T = pd.Timestamp
    hoy = T("2026-12-14")
    df = _base_estrategia(
        ultimo_ingreso=[T("2026-12-11"), T("2026-12-13"), T("2026-12-08"), T("2026-12-13"), T("2026-12-13"),
                        T("2026-12-13")],
        ultimo_completado=[T("2026-12-13"), T("2026-12-10"), T("2026-12-13"), T("2026-12-13"), T("2026-12-13"),
                           T("2026-12-13")],
        sesiones_asistidas=[3, 3, 3, 2, 1, 3], no_alcanza=[False] * 5 + [True])
    r = M.estrategia(df, hoy)
    assert list(r["nivel_estrategia"]) == ["Bajo", "Medio", "Medio", "Medio", "Alto", "Alto"]
    assert r.loc[1, "criterio_estrategia"] == "4 días sin consumo de contenido"
    assert r.loc[2, "dias_sin_conexion"] == 6 and r.loc[2, "criterio_estrategia"] == "6 días sin conexión"
    assert r.loc[3, "criterio_estrategia"] == "1 sesión sin asistencia"
    assert r.loc[4, "criterio_estrategia"] == "2 sesiones sin asistencia"
    assert "70 %" in r.loc[5, "criterio_estrategia"]
    assert r.loc[0, "accion_estrategia"].startswith("Comunicaciones masivas")


def test_estrategia_siete_dias_retiro_y_fuera_de_formacion():
    import pandas as pd
    from tcf10 import metrics as M
    T = pd.Timestamp
    hoy = T("2026-12-14")
    df = _base_estrategia(
        ultimo_ingreso=[T("2026-12-07"), None, T("2026-12-13"), T("2026-12-13"), T("2026-12-13")],
        ultimo_completado=[T("2026-12-07"), None, T("2026-12-13"), T("2026-12-13"), T("2026-12-13")],
        dias_desde_inicio=[20, 2, 20, 20, -3], abandono_confirmado=[False, False, True, False, False],
        culmino=[False, False, False, True, False], seg_estado=["", "", "Retiro", "", ""],
        cohorte_iniciada=[True, True, True, True, False])
    r = M.estrategia(df, hoy)
    assert r.loc[0, "nivel_estrategia"] == "Alto" and r.loc[0, "criterio_estrategia"] == "7 días sin conexión ni consumo"
    assert r.loc[1, "dias_sin_conexion"] == 3 and r.loc[1, "nivel_estrategia"] == "Bajo"
    assert r.loc[2, "nivel_estrategia"] == "Alto" and "manifestó retiro (Retiro)" in r.loc[2, "criterio_estrategia"]
    assert r.loc[3, "nivel_estrategia"] is None and r.loc[3, "situacion_estrategia"] == "Aprobado"
    assert r.loc[4, "situacion_estrategia"] == "Grupo sin iniciar"
    t = M.por_nivel(r)
    assert list(t["nivel"]) == ["Alto", "Medio", "Bajo"] and list(t["personas"]) == [2, 0, 1]


def test_tipo_de_dia_colombia():
    import pandas as pd
    from tcf10 import config as C
    t = C.tipo_dia(pd.to_datetime(["2026-12-07", "2026-12-08", "2026-12-12", "2026-12-13", "2027-01-11"]))
    assert t[0] == "Día hábil" and t[2] == t[3] == "Fin de semana"
    assert t[1].startswith("Festivo") and t[4].startswith("Festivo")


def test_aprobado_aunque_la_formalizacion_diga_retirado_si_hay_seguimiento():
    b, a = _persona(1, 8, 40.0, 8, 8, "2026-11-12")
    b2, a2 = _persona(2, 8, 40.0, 8, 8, "2026-11-12")
    b["estado"] = b2["estado"] = "Retirado"
    b["seg_disponible"] = True
    b["abandono_confirmado"] = False
    b2["seg_disponible"] = False
    df = _tipificados([(b, a), (b2, a2)])
    assert df.loc[1, "culmino"] and df.loc[1, "riesgo"] == C.APROBADO
    assert not df.loc[2, "culmino"] and df.loc[2, "riesgo"] == C.ABANDONO


def test_no_aprobado_solo_despues_de_la_semana_8():
    from tcf10 import icp
    df = _base(n_activos=1, cerrada=True)
    assert df["riesgo"].iloc[0] != C.NO_APROBADO and not df["cohorte_cerrada"].iloc[0]
    assert df["fin_formacion"].iloc[0] == icp.fin_semana(pd.Timestamp("2026-09-21"), icp.SEMANAS)
    despues = M.preparar(*_entradas_cerrada(), pd.Timestamp("2026-11-16"))
    assert despues["riesgo"].iloc[0] == C.NO_APROBADO


def _entradas_cerrada():
    filas = [{"id_sis": 1, "documento": "1", "nombre": "Ana Pérez", "cohorte": "Cohorte 1", "poblacion": "Abierta",
              "perfil": "Auxiliar", "nivel": "A1", "grupo": "G1", "docente": "D1", "gestor": "Ge1",
              "franja": "Mañana", "enrolado": True, "estado": "Activo", "lab_inicio": "Desempleado",
              "certificado": None, "formal_t3": None, "seg_disponible": True, "abandono_confirmado": False}]
    avance = [{"id_sis": 1, "horas_sinc": 5, "horas_asinc": 5, "sesiones_asistidas": 2,
               "ultima_actividad": pd.Timestamp("2026-11-12")}]
    coh = pd.DataFrame([{"cohorte": "Cohorte 1", "fecha_inicio": pd.Timestamp("2026-09-21"),
                         "fecha_fin": pd.Timestamp("2026-11-10"), "tipo": "Cerrada"}])
    return pd.DataFrame(filas), pd.DataFrame(avance), coh
