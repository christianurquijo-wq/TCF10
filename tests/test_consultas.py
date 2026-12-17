import pandas as pd
import pytest

from tcf10 import config as C
from tcf10 import consultas as Q
from tcf10 import data, metrics, ui


@pytest.fixture(scope="module")
def df():
    if not data.modo_demo():
        pytest.skip("las pruebas usan los datos de demostración")
    d, _ = ui._preparado(ui.hoy_real(), metrics.VERSION, False)
    return Q.preparar_base(d)


def en_curso(df):
    return df[df["enrolado"] & ~df["retirado"] & df["cohorte_iniciada"] & ~df["cohorte_cerrada"] & ~df["culmino"]]


def test_solo_plataforma_coincide_con_la_tipificacion(df):
    a = Q.POR_CLAVE["solo_plataforma"]
    r = Q.aplicar(df, a.filtros)
    esperado = en_curso(df)["tipo_ruta"].eq("Solo plataforma").sum()
    assert len(r) == esperado > 0
    assert (r["clases_faltantes"] == 0).all()


def test_criticos_igual_que_la_pagina(df):
    r = Q.aplicar(df, Q.POR_CLAVE["criticos"].filtros)
    assert len(r) == int(en_curso(df)["critico"].sum())


def test_filtros_se_combinan_con_y(df):
    grupo = df["grupo"].dropna().iloc[0]
    f = Q.Filtros("en_curso", cat={"grupo": [grupo], "tipo_ruta": ["1 clase + plataforma"]})
    r = Q.aplicar(df, f)
    assert r["grupo"].eq(grupo).all() and r["tipo_ruta"].eq("1 clase + plataforma").all()
    assert "Grupo: " + str(grupo) in Q.describir(f)


def test_rango_y_fecha(df):
    f = Q.Filtros("en_curso", rango={"horas_validas": (10, 30)})
    r = Q.aplicar(df, f)
    assert r["horas_validas"].between(10, 30).all()
    dia = pd.Timestamp("2026-11-05")
    r = Q.aplicar(df, Q.Filtros("en_curso", fecha={"ultima_actividad": ("antes", dia)}))
    ult = pd.to_datetime(r["ultima_actividad"])
    assert (ult.isna() | (ult < dia)).all()


def test_resumen_total_cuadra(df):
    d = Q.aplicar(df, Q.Filtros("todos"))
    t = Q.resumen(d, "cohorte")
    assert t.iloc[-1]["Cohorte"] == "Total"
    assert t.iloc[-1]["Personas"] == len(d) == t.iloc[:-1]["Personas"].sum()


def test_distribucion_sensible_con_cifra_exacta(monkeypatch):
    d = pd.DataFrame({"discapacidad": ["Sí"] * 3 + ["No"] * 8, "riesgo": [C.APROBADO] * 11})

    def fila_si(t):
        return t[t["Discapacidad"] == "Sí"].iloc[0] if "Discapacidad" in t else t[t.iloc[:, 0] == "Sí"].iloc[0]
    assert fila_si(Q.distribucion(d, "discapacidad", "riesgo"))[C.APROBADO] == 3
    monkeypatch.setattr(Q, "MIN_CELDA_SENSIBLE", 5)
    assert fila_si(Q.distribucion(d, "discapacidad", "riesgo"))[C.APROBADO] == "< 5"
    assert Q.Filtros(cat={"discapacidad": ["Sí"]}).sensible()


def test_faltas_por_rango(df):
    det = data.asistencia_detalle()
    personas = Q.aplicar(df, Q.Filtros("activos"))
    desde, hasta = det["fecha"].min(), det["fecha"].min() + pd.Timedelta(days=10)
    r = Q.faltas(det, personas, desde, hasta)
    assert len(r) > 0
    assert r["estado_asistencia"].eq("No asistió").all()
    assert pd.to_datetime(r["fecha"]).between(desde, hasta).all()


def test_csv_para_excel_en_espanol():
    t = Q.para_csv(pd.DataFrame({"horas_validas": [12.345], "critico": [True],
                                 "ultima_actividad": [pd.Timestamp("2026-11-03")]}))
    b = Q.a_csv(t)
    assert b.startswith(b"\xef\xbb\xbf")
    texto = b.decode("utf-8-sig")
    assert texto.splitlines()[0] == "Horas completadas;Caso crítico;Última actividad"
    assert texto.splitlines()[1] == "12,3;Sí;03/11/2026"


def test_todos_los_atajos_corren(df):
    for a in Q.ATAJOS:
        if a.tipo == "lista":
            r = Q.lista(Q.aplicar(df, a.filtros), a.columnas, a.orden, a.asc)
            assert all(c in Q.CAMPOS for c in r.columns)


def test_perfil_atenea_no_expone_datos_privados():
    from tcf10 import consultas as Q
    p = Q.ATENEA
    privados = Q.PRIVADOS_ATENEA
    assert not privados & set(p.columnas_lista) and not privados & set(p.columnas_base)
    assert not privados & {c for c, _ in p.filtros_cat}
    assert {k for k, _ in p.filtros_bool} <= {"sin_plataforma", "caso_sdis"}
    for a in p.atajos:
        assert not privados & set(a.columnas), a.clave
        assert not privados & set(a.filtros.cat), a.clave
        assert not {"critico", "no_alcanza", "critico_feedback", "sin_sis"} & set(a.filtros.si), a.clave
    assert "telefono" not in p.contacto and "correo" not in p.contacto
    t = pd.DataFrame({"Nombre": ["A"], "Teléfono": ["300"], "correo": ["a@b.co"], "Casos críticos": [1],
                      "Gestor": ["G"], "Aprobados": [1]})
    assert list(Q.para_atenea(t).columns) == ["Nombre", "Aprobados"]


def test_perfil_interno_intacto():
    from tcf10 import consultas as Q
    assert Q.INTERNA.atajos is Q.ATAJOS and "telefono" in Q.INTERNA.columnas_base


def test_tablas_del_constructor_incluyen_aprobados():
    from vista_atenea import asistente as A
    assert A.UNIVERSO_DEFECTO["resumen"] in ("formalizados", "todos")
    assert A.UNIVERSO_DEFECTO["distribucion"] in ("formalizados", "todos")


def test_atenea_no_agrupa_ni_filtra_por_docente_ni_gestor():
    from tcf10 import consultas as Q
    p = Q.ATENEA
    for x in ("docente", "gestor"):
        assert x not in p.por_resumen and x not in p.dim_distribucion and x not in {c for c, _ in p.filtros_cat}
    assert "docente" in Q.INTERNA.por_resumen


def test_contacto_en_el_asistente():
    from tcf10 import consultas as Q
    assert {"llamadas", "msj_enviados", "msj_recibidos"} <= set(Q.INTERNA.columnas_lista)
    assert "sin_contacto" in {k for k, _ in Q.INTERNA.filtros_bool} and "sin_contacto" in Q.POR_CLAVE
    assert not set(Q.CONTACTO_COLS) & set(Q.ATENEA.columnas_lista)
    assert "ultimo_contacto" not in {c for c, _ in Q.ATENEA.filtros_fecha}
    d = pd.DataFrame({"cohorte": ["C1", "C1", "C2"], "enrolado": True, "retirado": False, "cohorte_iniciada": True,
                      "cohorte_cerrada": False, "culmino": False, "critico": False, "pct_esperado": .5,
                      "horas_validas": 10.0, "horas_asinc_val": 5.0, "sesiones_asistidas": 1, "sesiones_registradas": 2,
                      "contactado": [True, False, True], "llamadas_exitosas": [2, 0, 1], "msj_enviados": [3, 1, 0],
                      "msj_recibidos": [1, 0, 0]})
    t = Q.resumen(d, "cohorte").set_index("Cohorte")
    assert t.loc["C1", "Personas contactadas"] == 1 and t.loc["Total", "Mensajes (total)"] == 5
    assert "Personas contactadas" in Q.para_atenea(t.reset_index()).columns


def test_constructor_interno_con_contacto():
    from tcf10 import consultas as Q
    p = Q.INTERNA
    assert {"llamadas", "msj_enviados", "msj_recibidos", "estado_contacto"} <= set(p.columnas_base)
    assert {"contactado", "con_llamada_exitosa", "sin_contacto"} <= {k for k, _ in p.filtros_bool}
    assert {"llamadas_exitosas", "minutos_llamada", "msj_recibidos"} <= {r[0] for r in p.filtros_rango}
    assert "estado_contacto" in {c for c, _ in p.filtros_cat} and "estado_contacto" in p.col_distribucion
    a = Q.ATENEA
    assert "estado_contacto" not in {c for c, _ in a.filtros_cat} and "estado_contacto" not in a.col_distribucion
    assert not {"contactado", "con_llamada_exitosa"} & {k for k, _ in a.filtros_bool}


def test_caso_sdis_es_filtro_sensible_en_ambos_perfiles():
    from tcf10 import consultas as Q
    assert Q.Filtros(si={"caso_sdis": True}).sensible()
    assert not Q.Filtros(si={"sin_plataforma": True}).sensible()
    assert "caso_sdis" in dict(Q.INTERNA.filtros_bool) and "caso_sdis" in dict(Q.ATENEA.filtros_bool)
