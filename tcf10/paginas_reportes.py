from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tcf10 import config as C
from tcf10 import data, ui
from tcf10 import reportes as R
from tcf10 import reportes_ui as U


def _titulo(titulo: str, sub: str, atenea: bool) -> None:
    if atenea:
        from vista_atenea import estilo
        estilo.pagina(titulo, sub)
    else:
        ui.inicio(titulo, sub)


def _sensible(atenea: bool) -> bool:
    if ui.sensible_activo():
        ui.aviso_sensible()
        return True
    return False


def semanal(atenea: bool) -> None:
    _titulo("Reporte semanal", "Cifras de riesgo, retención, enfoque diferencial y abandonos de la semana, con "
            "comparación frente a la semana anterior (Anexo 8 · Estrategia 7.11 y 12)", atenea)
    df, hoy = U.contexto(atenea, "rsem")
    dom = U.domingos(df, hoy)
    if not dom:
        st.info("Todavía no hay semanas cumplidas.", icon=":material/event_upcoming:")
        return
    sel = st.selectbox("Semana que cierra el domingo", list(reversed(dom)), format_func=lambda d: f"{d:%d/%m/%Y}",
                       key="rsem_dom")
    previo_d = sel - pd.Timedelta(days=7)
    ahora = U.base(sel, df)
    antes = U.base(previo_d, df) if previo_d >= dom[0] - pd.Timedelta(days=7) else None
    i, ip = R.indicadores(ahora), (R.indicadores(antes) if antes is not None and len(antes) else None)
    st.caption(f"Semana del {sel - pd.Timedelta(days=6):%d/%m} al {sel:%d/%m/%Y} (11:59 p. m.). Activo = enrolado sin "
               "abandono ni retiro y no «Matriculado Inactivo». En ritmo = ICP ≥ 60 % frente a la línea base del curso.")
    U.bloque_indicadores(i, ip, atenea, "rsem")

    pestanas = ui.pestanas(["Estados y riesgo", "Retención y abandonos", "Enfoque y análisis"], f"rsem_{atenea}")
    with pestanas[0]:
        t1, t2 = st.columns(2, gap="large")
        with t1:
            U.seccion("Estado de formación", atenea)
            est = R.estados(ahora)
            U.grafica_estados(est, atenea)
        with t2:
            U.seccion("Niveles de riesgo (Estrategia 7.9)", atenea)
            niv = R.niveles(ahora)
            U.grafica_niveles(niv, atenea)
            U.mostrar_tabla(niv.rename(columns={"nivel": "nivel_r"}))
        U.seccion("Alertas por condición y nivel", atenea)
        al = R.alertas(ahora)
        U.mostrar_tabla(al)

    with pestanas[1]:
        U.seccion("Retención por cohorte", atenea)
        porc = R.por_dimension(ahora, "cohorte")
        U.mostrar_tabla(porc)

        U.seccion("Abandonos de la semana", atenea)
        mov = R.movimientos(antes if antes is not None else ahora.iloc[0:0], ahora, previo_d, sel)
        U.aviso_causas(ahora, atenea)
        lst = U.lista_abandonos(mov["abandonos"], atenea) if not _sensible(atenea) else pd.DataFrame()
        if lst.empty:
            st.caption("Sin abandonos con fecha en esta semana.")
        else:
            U.tabla(lst)
        cau = R.causas(ahora)
        st.caption("Deserción acumulada por causa (Estrategia 8.5 y 8.9):")
        U.mostrar_tabla(cau)

    with pestanas[2]:
        U.seccion("Enfoque diferencial (agregado)", atenea)
        enf = U.enfoque_agregado(ahora, atenea)
        U.seccion("Acompañamiento, tutorías y tickets", atenea)
        st.caption(U.SIN_FUENTE)
        U.seccion("Análisis", atenea)
        an = U.bloque_analisis("Semanal", sel)
    U.descarga({"Indicadores": pd.DataFrame([i]), "Estados": est, "Niveles 7.9": niv, "Alertas": al,
                "Por cohorte": porc, "Abandonos semana": lst, "Causas": cau, "Enfoque diferencial": enf,
                "Análisis": an}, f"TCF10 · Reporte semanal al {sel:%d/%m/%Y}",
               f"TCF10_reporte_semanal_{sel:%Y%m%d}.xlsx", atenea, f"dl_rsem_{atenea}")


def cortes(atenea: bool) -> None:
    _titulo("Cortes de seguimiento", "Semanas 2, 4, 6 y 8 de cada cohorte: avance frente al ritmo esperado (línea base "
            "del curso), niveles de riesgo y deserción (Estrategia 8.2 y 7.11)", atenea)
    df, hoy = U.contexto(atenea, "rcor")
    ini = R.inicio_cohortes(df)
    opciones = {f"{coh} · Corte S{n} · domingo {f:%d/%m/%Y}": (coh, n, f)
                for coh, i0 in sorted(ini.items()) for n, f in R.cortes_cumplidos(i0, hoy).items()}
    if not opciones:
        st.info("Ninguna cohorte ha cumplido todavía la semana 2.", icon=":material/event_upcoming:")
        return
    elegido = st.selectbox("Corte", list(reversed(list(opciones))), key="rcor_sel")
    coh, n, f = opciones[elegido]
    pob = df[df["cohorte"].astype(str).eq(coh)]
    ahora = U.base(f, pob)
    previos = [m for m in R.CORTES_SEGUIMIENTO if m < n]
    antes = U.base(R.domingo_semana(ini[coh], previos[-1]), pob) if previos else None
    i = R.indicadores(ahora)
    ip = R.indicadores(antes) if antes is not None else None
    st.info(f"**Decisión del corte S{n} (Estrategia 8.2):** {R.DECISIONES_CORTE[n]}", icon=":material/flag:")
    U.bloque_indicadores(i, ip, atenea, "rcor")

    pestanas = ui.pestanas(["Ritmo esperado", "Estados y riesgo", "Deserción y acciones", "Análisis"], f"rcor_{atenea}")
    with pestanas[0]:
        U.seccion("Avance frente al ritmo esperado por programa y nivel", atenea)
        filas = []
        for (p, nv), g in ahora[ahora["enrolado"]].groupby(["perfil", "nivel"]):
            lb = float(pd.to_numeric(g["linea_base"], errors="coerce").mean())
            act = g[g["activo"]]
            filas.append({"Programa": p, "Nivel": nv, "Enrolados": len(g), "Activos": len(act),
                          "Línea base a la fecha": lb,
                          "Avance promedio (activos)": float((act["horas_validas"] / C.HORAS_TOTALES).mean())
                          if len(act) else None,
                          "ICP promedio (activos)": float(pd.to_numeric(act["icp"], errors="coerce").mean())
                          if len(act) else None,
                          "En ritmo": int(g["en_ritmo"].sum()), "% en ritmo": g["en_ritmo"].sum() / max(1, len(g))})
        ritmo = pd.DataFrame(filas)
        U.tabla(ritmo, {c: st.column_config.NumberColumn(format="percent") for c in
                        ("Línea base a la fecha", "Avance promedio (activos)", "ICP promedio (activos)", "% en ritmo")})
        st.caption("Ritmo esperado = horas base acumuladas de las semanas 1 a la del corte (incluida) del curso y nivel según «Líneas Base - "
                   "Detalle» de la cohorte ÷ 90 h (el mismo % esperado del ICP y de la DB Formación).")

    with pestanas[1]:
        c1, c2 = st.columns(2, gap="large")
        with c1:
            U.seccion("Estado de formación", atenea)
            est = R.estados(ahora)
            U.grafica_estados(est, atenea)
        with c2:
            U.seccion("Niveles de riesgo (7.9)", atenea)
            niv = R.niveles(ahora)
            U.grafica_niveles(niv, atenea)
        if antes is not None:
            U.seccion(f"Cambio de estado desde el corte S{previos[-1]}", atenea)
            cam = R.cambios_nivel(antes, ahora)
            if len(cam):
                st.dataframe(cam, width="stretch")
    with pestanas[2]:
        U.seccion("Deserción por causa (acumulada al corte)", atenea)
        U.aviso_causas(ahora, atenea)
        cau = R.causas(ahora)
        U.mostrar_tabla(cau)
        U.seccion("Acciones de puesta al día", atenea)
        st.caption(U.SIN_FUENTE)
        lista = pd.DataFrame()
        if not atenea and not _sensible(atenea):
            U.seccion("Por debajo del ritmo (activos con ICP < 60 %)", atenea)
            bajo = ahora[ahora["activo"] & ~ahora["en_ritmo"]].copy()
            lista = pd.DataFrame({"ID SIS": bajo["id_sis"].where(bajo["id_sis"] > 0),
                                  "Estudiante": ui.nombres(bajo),
                                  "Grupo": bajo["grupo"], "Gestor": bajo.get("gestor"), "Estado": bajo["estado_reporte"],
                                  "ICP": bajo["icp"], "Horas": bajo["horas_validas"].round(1),
                                  "Nivel 7.9": bajo.get("nivel_estrategia"), "Por qué": bajo.get("criterio_estrategia")})
            U.tabla(lista.sort_values("ICP"), {"ICP": st.column_config.NumberColumn(format="percent")}, 420)
    with pestanas[3]:
        U.seccion("Análisis", atenea)
        an = U.bloque_analisis(f"Corte S{n}", f, coh)
    U.descarga({"Indicadores": pd.DataFrame([i]), "Ritmo por programa": ritmo, "Estados": est, "Niveles 7.9": niv,
                "Causas": cau, "Bajo el ritmo": lista, "Análisis": an},
               f"TCF10 · {coh} · Corte S{n} al {f:%d/%m/%Y}",
               f"TCF10_{coh.replace(' ', '')}_corte_S{n}_{f:%Y%m%d}.xlsx", atenea, f"dl_rcor_{atenea}")


def mensual(atenea: bool) -> None:
    _titulo("Anexo Técnico Mensual", "Foto al día 25 (11:59 p. m.) y movimientos del 26 del mes anterior al 25: "
            "consolidado por riesgo, acompañamiento por gestor, enfoque diferencial y alertas por nivel "
            "(Estrategia 7.11 y 12 · Anexo 8)", atenea)
    df, hoy = U.contexto(atenea, "rmen")
    ini = R.inicio_cohortes(df)
    if not ini:
        st.info("Sin cohortes iniciadas.")
        return
    desde = min(ini.values())
    fechas = [d for d in pd.date_range(desde, hoy, freq="MS") + pd.Timedelta(days=24) if desde <= d <= hoy]
    if not fechas:
        st.info("Todavía no se cumple ningún día 25 desde el inicio de la formación.", icon=":material/event_upcoming:")
        return
    f = st.selectbox("Anexo del", list(reversed(fechas)), format_func=lambda d: f"25/{d:%m/%Y}", key="rmen_sel")
    f0 = (f - pd.DateOffset(months=1)).normalize()
    ahora, antes = U.base(f, df), U.base(f0, df)
    i = R.indicadores(ahora)
    st.caption(f"Foto al {f:%d/%m/%Y} 11:59 p. m. · movimientos del {f0 + pd.Timedelta(days=1):%d/%m/%Y} al "
               f"{f:%d/%m/%Y}.")
    if f == pd.Timestamp(f.year, 12, 25):
        st.caption("El 25 de diciembre es festivo: entregar el anexo el día hábil anterior.")
    U.bloque_indicadores(i, R.indicadores(antes) if len(antes) else None, atenea, "rmen")

    pestanas = ui.pestanas(["1. Consolidado", "2. Gestores", "3-4. Enfoque y alertas", "5. Movimientos", "6. Análisis"], f"rmen_{atenea}")
    with pestanas[0]:
        U.seccion("1. Consolidado por riesgo", atenea)
        c1, c2 = st.columns(2, gap="large")
        with c1:
            est = R.estados(ahora)
            U.grafica_estados(est, atenea, "Estado de formación (ICP)")
        with c2:
            niv = R.niveles(ahora)
            U.grafica_niveles(niv, atenea, "Niveles de la Estrategia 7.9")
        porc = R.por_dimension(ahora, "cohorte")
        U.mostrar_tabla(porc)

    with pestanas[1]:
        U.seccion("2. Acompañamiento por gestor", atenea)
        ges = R.por_dimension(ahora, "gestor") if "gestor" in ahora else pd.DataFrame()
        if len(ges):
            niv_g = ahora[ahora["nivel_estrategia"].notna() & ~ahora["abandono"]].groupby("gestor")["nivel_estrategia"] \
                .value_counts().unstack(fill_value=0).reindex(columns=C.NIVELES_ESTRATEGIA, fill_value=0)
            ges = ges.merge(niv_g.add_prefix("Nivel ").reset_index(), on="gestor", how="left")
            U.mostrar_tabla(ges)
        st.caption("Contactos realizados y casos críticos atendidos: " + U.SIN_FUENTE.lower())

    with pestanas[2]:
        U.seccion("3. Enfoque diferencial", atenea)
        enf = U.enfoque_agregado(ahora, atenea)

        U.seccion("4. Alertas por nivel", atenea)
        al = R.alertas(ahora)
        U.mostrar_tabla(al)

    with pestanas[3]:
        U.seccion("5. Movimientos del periodo", atenea)
        mov = R.movimientos(antes, ahora, f0, f)
        m1, m2 = st.columns(2)
        m1.metric("Abandonos con fecha en el periodo", ui.num(len(mov["abandonos"])))
        m2.metric("Nuevos ≥ 70 % en el periodo", ui.num(len(mov["aprobados"])))
        U.aviso_causas(ahora, atenea)
        lst = U.lista_abandonos(mov["abandonos"], atenea) if not _sensible(atenea) else pd.DataFrame()
        if len(lst):
            U.tabla(lst)
        cau = R.causas(ahora)
        U.mostrar_tabla(cau)
        if len(mov["cambios"]):
            st.caption(f"Cambio de estado entre el {f0:%d/%m} y el {f:%d/%m} (filas: antes · columnas: ahora)")
            st.dataframe(mov["cambios"], width="stretch")
    with pestanas[4]:
        U.seccion("6. Análisis", atenea)
        an = U.bloque_analisis("Mensual", f)
    U.descarga({"Indicadores": pd.DataFrame([i]), "Estados": est, "Niveles 7.9": niv, "Por cohorte": porc,
                "Por gestor": ges, "Enfoque diferencial": enf, "Alertas por nivel": al, "Abandonos periodo": lst,
                "Causas": cau, "Cambios de estado": mov["cambios"].reset_index() if len(mov["cambios"]) else
                pd.DataFrame(), "Análisis": an},
               f"TCF10 · Anexo Técnico Mensual al {f:%d/%m/%Y}", f"TCF10_anexo_mensual_{f:%Y%m%d}.xlsx", atenea,
               f"dl_rmen_{atenea}")


def permanencia(atenea: bool) -> None:
    _titulo("Permanencia por cohorte, ruta y nivel", "Embudo de permanencia, retención en cada semana, tasas por ruta, "
            "nivel y franja, causas de deserción y listado de abandonos (Estrategia 7.10, 8.5 y 8.9)", atenea)
    df, hoy = U.contexto(atenea, "rper")
    ahora = U.base(hoy, df)
    i = R.indicadores(ahora)
    U.bloque_indicadores(i, None, atenea, "rper")
    pestanas = ui.pestanas(["Embudo y retención", "Tasas y prueba de entrada", "Deserción y abandonos"], f"rper_{atenea}")
    with pestanas[0]:
        c1, c2 = st.columns([1, 1.2], gap="large")
        with c1:
            U.seccion("Embudo de permanencia", atenea)
            emb = R.embudo(ahora)
            U.grafica_embudo(emb, atenea)
            st.caption("Certificación: sin datos todavía (Google Skills).")
        with c2:
            U.seccion("Retención y ritmo por semana", atenea)
            ini = R.inicio_cohortes(ahora)
            filas = []
            for coh, i0 in sorted(ini.items()):
                pob = df[df["cohorte"].astype(str).eq(coh)]
                for n in range(1, C.SEMANAS_PLAN + 1):
                    d = R.domingo_semana(i0, n)
                    if d > hoy:
                        break
                    ind = R.indicadores(U.base(d, pob))
                    filas.append({"cohorte": coh, "Semana": n, "Domingo": d.date(), "retencion": ind["retencion"],
                                  "en_ritmo_pct": ind["en_ritmo_pct"], "abandonos": ind["abandonos"]})
            serie = pd.DataFrame(filas)
            if len(serie):
                fig = go.Figure()
                for coh, g in serie.groupby("cohorte"):
                    fig.add_scatter(x=g["Semana"], y=g["retencion"], name=f"{coh} · retención", mode="lines+markers")
                    fig.add_scatter(x=g["Semana"], y=g["en_ritmo_pct"], name=f"{coh} · en ritmo", mode="lines+markers",
                                    line=dict(dash="dot"))
                fig.add_hline(y=R.REFERENCIAS["retencion"][0], line_dash="dash", line_color=ui.NARANJA,
                              annotation_text="Ref. 65 %")
                fig.update_layout(yaxis=dict(tickformat=".0%", range=[0, 1.05], title=None),
                                  xaxis=dict(title="Semana de la cohorte", dtick=1), separators=",.")
                U.grafica(fig, atenea, 320)
    with pestanas[1]:
        U.seccion("Tasas por dimensión", atenea)
        dims = {"Cohorte": "cohorte", "Ruta (programa)": "perfil", "Nivel": "nivel", "Franja": "franja"}
        dim = st.segmented_control("Ver por", list(dims), default="Ruta (programa)", key=f"rper_dim_{atenea}") \
            or "Ruta (programa)"
        tdim = R.por_dimension(ahora, dims[dim])
        U.mostrar_tabla(tdim)
        U.seccion("Niveles de la prueba de entrada por cohorte y programa", atenea)
        ent = ahora[ahora["enrolado"]].pivot_table(index=["cohorte", "perfil"], columns="nivel", values="enrolado",
                                                   aggfunc="count", fill_value=0).reset_index()
        U.tabla(ent.rename(columns={"cohorte": "Cohorte", "perfil": "Programa"}))
    with pestanas[2]:
        U.seccion("Deserción por causa", atenea)
        U.aviso_causas(ahora, atenea)
        cau = R.causas(ahora)
        U.mostrar_tabla(cau)
        U.seccion("Estudiantes que abandonan el proceso formativo", atenea)
        lst = U.lista_abandonos(ahora, atenea) if not _sensible(atenea) else pd.DataFrame()
        if lst.empty:
            st.caption("Sin abandonos registrados.")
        else:
            U.tabla(lst, alto=420)
    U.descarga({"Indicadores": pd.DataFrame([i]), "Embudo": emb, "Por semana": serie, f"Por {dim}": tdim,
                "Prueba de entrada": ent, "Causas": cau, "Abandonos": lst},
               f"TCF10 · Permanencia al {hoy:%d/%m/%Y}", f"TCF10_permanencia_{hoy:%Y%m%d}.xlsx", atenea,
               f"dl_rper_{atenea}")


def _barrera_conectividad(df: pd.DataFrame) -> pd.Series:
    if data.modo() != "completo" or "huella" not in df:
        return pd.Series("", index=df.index)
    try:
        from tcf10 import barreras
        from tcf10 import base_atenea as B
        crudo = data._formalizacion_cruda()
        plano = {B._plano(c): c for c in crudo.columns}

        def col(n):
            c = plano.get(B._plano(n))
            return crudo[c].astype("string").fillna("") if c else pd.Series("", index=crudo.index)
        t = pd.DataFrame({"huella": B.huella(col("NUMERO_DOCUMENTO")), "m": col("SDIS_MEDIO_CONEXION_INTERNET"),
                          "d": col("SDIS_DISPOSITIVO_INTERNET")}).dropna(subset=["huella"]).drop_duplicates("huella")
        t["b"] = [barreras.conectividad(m, d)[1] or ("Sí" if barreras.conectividad(m, d)[0] else "")
                  for m, d in zip(t["m"], t["d"])]
        return df["huella"].map(t.set_index("huella")["b"]).fillna("")
    except Exception:
        return pd.Series("", index=df.index)


def _base_contacto(atenea: bool) -> pd.DataFrame:
    if atenea:
        from vista_atenea import comun
        return comun.todos()
    return ui.datos()


def enfoque(atenea: bool) -> None:
    _titulo("Enfoque diferencial", "Personas con discapacidad y casos especiales de la SDIS: avance, nivel de riesgo, "
            "barreras, contacto y alertas de rezago (Estrategia 7.10, 7.14 y 8.6). "
            + ("Información agregada, sin datos por persona." if atenea else "Vista interna nominal: dato sensible."),
            atenea)
    df, hoy = U.contexto(atenea, "renf")
    ahora = U.base(hoy, df)
    hay_sdis = "caso_sdis" in ahora
    pob = st.segmented_control("Población", [R.POBLACION_DISCAPACIDAD, R.POBLACION_SDIS],
                               default=R.POBLACION_DISCAPACIDAD, key=f"renf_pob_{atenea}") \
        or R.POBLACION_DISCAPACIDAD
    sdis = pob == R.POBLACION_SDIS
    if sdis and not hay_sdis:
        st.info("El seguimiento interno no está disponible o no trae la columna de casos especiales SDIS.",
                icon=":material/info:")
        return
    if not sdis and "discapacidad" not in ahora:
        st.info("La base no trae la caracterización de discapacidad.", icon=":material/info:")
        return
    todas = R.poblacion_enfoque(ahora, pob).copy()
    todas["tipo"] = R.tipo_enfoque(todas)
    if todas.empty:
        st.info("Sin casos especiales SDIS en este filtro." if sdis
                else "Sin personas con discapacidad registrada en este filtro.", icon=":material/info:")
        return
    if sdis:
        st.caption("Casos especiales SDIS = marcados «Caso especial SDIS» en el seguimiento interno (enrolados con el "
                   "grupo iniciado), tengan o no discapacidad registrada.")
    tipos = todas["tipo"].value_counts().index.tolist()
    elegido = st.pills("Tipo de discapacidad", ["Todos", *tipos], default="Todos", key=f"renf_tipo_{atenea}_{sdis}") \
        or "Todos"
    disc = todas if elegido == "Todos" else todas[todas["tipo"].eq(elegido)]
    total = len(disc)
    rez = disc[R.rezago(disc)]
    cols = st.columns(5)
    nt = (lambda v, d=total: f"{ui.pct(v / d if d else None)} de {ui.num(d)}")
    U.kpi(cols[0], "Casos especiales SDIS" if sdis else "Con discapacidad", ui.num(total),
          "enrolados" + ("" if elegido == "Todos" else f" · {elegido}"), atenea, "noche", ui.NOCHE)
    U.kpi(cols[1], "Activas", ui.num(int(disc["activo"].sum())), nt(int(disc["activo"].sum())), atenea, "azul",
          ui.AZUL)
    U.kpi(cols[2], "En ritmo", ui.num(int(disc["en_ritmo"].sum())), "ICP ≥ 60 % · " + nt(int(disc["en_ritmo"].sum())),
          atenea, "profundo", ui.AZUL_PROFUNDO)
    U.kpi(cols[3], "Aprobadas", ui.num(int(disc["aprobado"].sum())), "≥ 70 % (63 h) · " +
          nt(int(disc["aprobado"].sum())), atenea, "celeste", ui.NOCHE)
    U.kpi(cols[4], "Con rezago", ui.num(len(rez)), "nivel alto/medio o ICP < 60 %", atenea, "naranja", ui.NARANJA)

    pestanas = ui.pestanas(["Embudo y estados", "Por tipo", "Contacto", "Alertas y ajustes"], f"renf_{atenea}")
    with pestanas[0]:
        U.seccion("Embudo y estados", atenea)
        g1, g2 = st.columns([1, 1.25], gap="large")
        with g1:
            emb = pd.DataFrame({"paso": ["Enroladas", "Activas", "En ritmo (ICP ≥ 60 %)", "Aprobadas (≥ 70 %)"],
                                "personas": [total, int(disc["activo"].sum()), int(disc["en_ritmo"].sum()),
                                             int(disc["aprobado"].sum())]})
            U.grafica_embudo(emb, atenea, "Embudo de permanencia")
        with g2:
            est_total = U.barra_estados(disc, atenea, titulo="Cada persona en un solo estado (suman el total)")
            st.caption("Aprobadas: ya llegaron a 63 h. Activas en ritmo: ICP ≥ 60 % y sin rezago. Activas con rezago: "
                       "nivel 7.9 alto o medio, o ICP < 60 %. Matriculado inactivo: ICP < 10 %. Abandono: confirmado en "
                       "el seguimiento interno.")
        U.seccion("Estados por tipo de discapacidad", atenea)
        est_tipo = U.barra_estados(todas, atenea, por="tipo")

    with pestanas[1]:
        U.seccion("Por tipo de discapacidad", atenea)
        enf = U.enfoque_agregado(ahora, atenea, pob)

    with pestanas[2]:
        U.seccion("Contacto con los participantes (llamadas y mensajes)", atenea)
        from tcf10 import contacto_ui as CU
        contacto = CU.resumen(disc, _base_contacto(atenea), hoy, atenea, f"renf_{atenea}_{sdis}",
                              tablas=[("Por tipo de discapacidad", ["tipo"], tipos), CU.POR_NIVEL], descargar=False,
                              nota_personas="casos SDIS" if sdis else "personas con discapacidad")

    with pestanas[3]:
        nominal = pd.DataFrame()
        if not atenea and total:
            U.seccion("Alertas de rezago: prioridad para el gestor", atenea)
            st.caption("Seguimiento personalizado sin importar el nivel de riesgo (7.14). Aquí, quienes van atrasados.")
            b = _barrera_conectividad(disc)
            nominal = pd.DataFrame({
                "ID SIS": disc["id_sis"].where(disc["id_sis"] > 0),
                "Estudiante": ui.nombres(disc),
                "Tipo de discapacidad": disc["tipo"],
                "Caso especial SDIS": disc["caso_sdis"].map({True: "Sí", False: "No"}) if hay_sdis else "",
                "Cohorte": disc["cohorte"], "Grupo": disc["grupo"],
                "Gestor": disc.get("gestor"), "Estado": R.estado_enfoque(disc), "Estado de formación":
                    disc["estado_reporte"], "ICP": disc["icp"], "Horas": disc["horas_validas"].round(1),
                "Nivel 7.9": disc.get("nivel_estrategia"), "Por qué": disc.get("criterio_estrategia"),
                "Días sin conexión": disc.get("dias_sin_conexion"), "Barrera de conectividad": b,
                "Rezago": disc.index.isin(rez.index)})
            if not hay_sdis:
                nominal = nominal.drop(columns="Caso especial SDIS")
            U.tabla(nominal[nominal["Rezago"]].drop(columns="Rezago").sort_values("ICP"),
                    {"ICP": st.column_config.NumberColumn(format="percent")}, 360)
            U.seccion("Todos los casos especiales SDIS" if sdis else "Todas las personas con discapacidad", atenea)
            U.tabla(nominal.sort_values(["Rezago", "ICP"], ascending=[False, True]),
                    {"ICP": st.column_config.NumberColumn(format="percent")}, 420)
        U.seccion("Ajustes razonables implementados", atenea)
        st.caption("Sin fuente todavía: se completa con el registro de ajustes (necesidad, ajuste, responsable, fecha de "
                   "implementación y verificación).")
    hojas = {"Embudo": emb, "Estados": est_total, "Estados por tipo": est_tipo, "Por tipo": enf}
    hojas.update({("Contacto por tipo" if "tipo" in k.lower() else "Contacto por nivel 7.9"): v
                  for k, v in contacto.items()})
    if not atenea:
        hojas["Personas"] = nominal
    sufijo = "_sdis" if sdis else ""
    U.descarga(hojas, f"TCF10 · Enfoque diferencial{' · casos SDIS' if sdis else ''} al {hoy:%d/%m/%Y}",
               f"TCF10_enfoque_diferencial{sufijo}_{hoy:%Y%m%d}.xlsx", atenea, f"dl_renf_{atenea}")


def uso(atenea: bool) -> None:
    _titulo("Uso de la plataforma", "Beneficiarios activos por día, semana o mes: ingreso a la plataforma, recurso "
            "completado o asistencia a sesión sincrónica (Anexo 5 · informes de actividad y uso)", atenea)
    df, hoy = U.contexto(atenea, "ruso")
    ids = tuple(sorted(int(x) for x in df["id_sis"].dropna().unique() if int(x) > 0))
    act = data.actividad(ids)
    if act.empty:
        st.info("Sin registro de actividad (modo demostración o el SIS no trae ingresos).", icon=":material/info:")
        return
    act = act[act["fecha"] <= pd.Timestamp(hoy)]
    per = {"Día": "D", "Semana (cierra domingo)": "W", "Mes": "M"}
    p = st.segmented_control("Periodo", list(per), default="Semana (cierra domingo)", key=f"ruso_p_{atenea}") \
        or "Semana (cierra domingo)"
    t = R.activos_por_periodo(act, ids, per[p])
    enrol = int(df["enrolado"].sum())
    if len(t):
        ult = t.iloc[-1]
        cols = st.columns(4)
        U.kpi(cols[0], f"Activos ({p.split(' ')[0].lower()} más reciente)", ui.num(int(ult["activos"])),
              f"{ui.pct(ult['activos'] / enrol if enrol else None)} de {ui.num(enrol)} enrolados", atenea, "noche",
              ui.NOCHE)
        U.kpi(cols[1], "Con ingreso", ui.num(int(ult["ingreso"])), "", atenea, "azul", ui.AZUL)
        U.kpi(cols[2], "Con consumo", ui.num(int(ult["consumo"])), "recurso completado", atenea, "profundo",
              ui.AZUL_PROFUNDO)
        U.kpi(cols[3], "Con asistencia", ui.num(int(ult["asistencia"])), "sesión sincrónica", atenea, "celeste",
              ui.NOCHE)
    fig = go.Figure()
    for c, color, nombre in (("activos", ui.NOCHE, "Activos (cualquier actividad)"), ("ingreso", ui.AZUL, "Ingreso"),
                             ("consumo", ui.NARANJA, "Consumo"), ("asistencia", ui.CELESTE, "Asistencia")):
        fig.add_scatter(x=t["periodo"], y=t[c], name=nombre, mode="lines+markers" if p != "Día" else "lines",
                        line=dict(color=color, width=3 if c == "activos" else 2))
    fig.update_layout(yaxis_title="Beneficiarios", xaxis_title=None, separators=",.")
    U.grafica(fig, atenea, 360)
    vista = t.assign(periodo=t["periodo"].dt.date, pct_enrolados=t["activos"] / max(1, enrol)) \
        .rename(columns={"periodo": "Periodo", "activos": "Activos", "ingreso": "Con ingreso", "consumo":
                         "Con consumo", "asistencia": "Con asistencia"})
    U.tabla(vista.sort_values("Periodo", ascending=False), {"pct_enrolados": st.column_config.NumberColumn(
        "% de enrolados", format="percent")}, 360)
    U.descarga({"Activos": vista}, f"TCF10 · Uso de la plataforma por {p.lower()}", f"TCF10_uso_{per[p]}.xlsx",
               atenea, f"dl_ruso_{atenea}")


def grupos(atenea: bool) -> None:
    _titulo("Grupos y docentes", "Asistencia por sesión, avance promedio y distribución por nivel de riesgo de cada "
            "grupo y docente (Estrategia 7.10 · vista Grupo y docente)", atenea)
    df, hoy = U.contexto(atenea, "rgru")
    ahora = U.base(hoy, df)
    ids = tuple(sorted(int(x) for x in ahora["id_sis"].dropna().unique() if int(x) > 0))
    try:
        asis, _ = data.agregados(ids, hoy if hoy < ui.hoy_real() else None)
    except Exception:
        asis = pd.DataFrame()
    g = R.por_dimension(ahora, "grupo")
    info = ahora.groupby("grupo").agg(docente=("docente", "first"), cohorte=("cohorte", "first"),
                                      franja=("franja", "first"),
                                      avance=("horas_validas", lambda s: float((s / C.HORAS_TOTALES).mean())))
    niv = ahora[ahora["nivel_estrategia"].notna() & ~ahora["abandono"]].groupby("grupo")["nivel_estrategia"] \
        .value_counts().unstack(fill_value=0).reindex(columns=C.NIVELES_ESTRATEGIA, fill_value=0).add_prefix("Nivel ")
    g = g.merge(info.reset_index(), on="grupo", how="left").merge(niv.reset_index(), on="grupo", how="left")
    if len(asis):
        a = asis.groupby("grupo")[["asistieron", "no_asistieron"]].sum()
        a["asistencia"] = a["asistieron"] / (a["asistieron"] + a["no_asistieron"]).replace(0, pd.NA)
        g = g.merge(a[["asistencia"]].reset_index(), on="grupo", how="left")
    cols = ["grupo", "cohorte", "docente", "franja", "enrolados", "activos", "en_ritmo_pct", "icp_promedio", "avance",
            "asistencia", *[c for c in g if c.startswith("Nivel ")], "abandonos"]
    g = g[[c for c in cols if c in g]].sort_values("grupo")
    pestanas = ui.pestanas(["Por grupo", "Por docente", "Asistencia por sesión"], f"rgru_{atenea}")
    with pestanas[0]:
        U.seccion("Por grupo", atenea)
        U.tabla(U.legible(g), {**U.cfg_legible(g), "avance": st.column_config.NumberColumn("Avance promedio",
                                                                                           format="percent"),
                               "asistencia": st.column_config.NumberColumn("Asistencia", format="percent")}, 460)
    with pestanas[1]:
        U.seccion("Por docente", atenea)
        d = R.por_dimension(ahora, "docente")
        gd = ahora.groupby("docente")["grupo"].nunique().rename("grupos").reset_index()
        d = gd.merge(d, on="docente", how="right")
        U.mostrar_tabla(d)
    with pestanas[2]:
        U.seccion("Asistencia por sesión", atenea)
        sesiones = pd.DataFrame()
        if len(asis):
            gsel = st.selectbox("Grupo", sorted(asis["grupo"].dropna().unique()), key=f"rgru_g_{atenea}")
            s = asis[asis["grupo"].eq(gsel)].sort_values("fecha")
            s = s.assign(pct=s["asistieron"] / (s["asistieron"] + s["no_asistieron"]).replace(0, pd.NA))
            fig = go.Figure(go.Bar(x=s["fecha"].dt.strftime("%d/%m"), y=s["pct"], marker_color=ui.AZUL,
                                   text=[f"{v:.0%}" if pd.notna(v) else "" for v in s["pct"]],
                                   hovertemplate="%{x}: %{y:.0%}<extra></extra>"))
            fig.update_layout(yaxis=dict(tickformat=".0%", range=[0, 1.05], title="Asistencia"), xaxis_title="Sesión",
                              separators=",.")
            U.grafica(fig, atenea, 300)
            sesiones = asis.assign(fecha=asis["fecha"].dt.date)
        else:
            st.caption("Sin sesiones registradas para este filtro.")
    U.descarga({"Grupos": g, "Docentes": d, "Asistencia por sesión": sesiones},
               f"TCF10 · Grupos y docentes al {hoy:%d/%m/%Y}", f"TCF10_grupos_docentes_{hoy:%Y%m%d}.xlsx", atenea,
               f"dl_rgru_{atenea}")
