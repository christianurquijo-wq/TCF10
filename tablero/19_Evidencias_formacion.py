import re

import pandas as pd
import streamlit as st

from tcf10 import ajustes, data, ui
from tcf10 import envios as EN
from tcf10 import evidencias as E

ui.inicio("Evidencias de formación", "Videos de evidencia y reporte de avance por lección, como lo pide Atenea")
df = ui.datos()
hoy = ui.fecha_corte()

videos, reporte = ui.pestanas(["Videos de evidencia", "Reporte por lección"], "evid")

with videos:
    url = ajustes.valor("TCF10_N8N_EVIDENCIAS_URL") or "https://n8n.kuepa.com/form/tc10-audit"
    st.markdown("Formulario de n8n que arma el **video completo de evidencias** de un participante. "
                "El video se genera en n8n; esta página solo lo muestra.")
    st.link_button("Abrir el formulario en una pestaña nueva", url, icon=":material/open_in_new:")
    if hasattr(st, "iframe"):
        st.iframe(url, height=900)
    else:
        import streamlit.components.v1 as components
        components.iframe(url, height=900, scrolling=True)
    st.caption("Si el recuadro queda en blanco, el servidor de n8n no permite mostrarse dentro de otra página "
               "(cabecera X-Frame-Options o CSP frame-ancestors): usa el botón de arriba.")


@st.cache_data(ttl=3600, show_spinner="Leyendo los cursos del SIS…")
def _cursos() -> pd.DataFrame:
    return E.cursos()


@st.cache_data(ttl=3600, show_spinner="Consultando el avance por lección en BigQuery…")
def _piezas(curso_id: str, ids: tuple[int, ...]) -> dict:
    return E.consultar(curso_id, ids)


def _info(validos: pd.DataFrame) -> pd.DataFrame:
    doc = pd.Series("", index=validos.index)
    try:
        ident = data.identidades().dropna(subset=["huella"]).drop_duplicates("huella").set_index("huella")
        if "huella" in validos:
            doc = validos["huella"].map(ident["documento"]).fillna("")
    except Exception:
        pass
    col = lambda c: validos[c] if c in validos else pd.Series("", index=validos.index)
    return pd.DataFrame({"id_sis": validos["id_sis"].astype(int), "Documento": doc, "Programa": col("perfil"),
                         "Nivel": col("nivel"), "Grupo": col("grupo")})


def _ahora() -> pd.Timestamp:
    return pd.Timestamp.now(tz="America/Bogota").tz_localize(None)


def _registrar(filas: list[list[str]], n_personas: int, excluidos: int) -> None:
    try:
        data.registrar_envios(filas)
        extra = f" Se excluyeron {excluidos} no aprobados (regla del contrato)." if excluidos else ""
        st.session_state["evid_msg"] = ("ok", f"Envío a ATENEA registrado: {n_personas} persona(s)-curso con fecha "
                                              f"{_ahora():%d/%m/%Y}.{extra}")
    except Exception as e:
        st.session_state["evid_msg"] = ("error", f"El archivo se descargó, pero el envío NO quedó registrado: {e}")


@st.dialog("¿Es para presentar a ATENEA?", width="large")
def _dialogo(tipo: str, lista: list, filtro: str, aprobados: set) -> None:
    ahora = _ahora()
    usuario = st.session_state.get("interno_correo", "")
    atenea, filas, excluidos, ya = [], [], 0, 0
    for cid, nombre_curso, t in lista:
        ta, ex = EN.para_atenea(t, aprobados, ahora)
        excluidos += ex
        ya += int((ta[EN.COL_N] > 1).sum())
        if len(ta):
            atenea.append((cid, nombre_curso, ta))
    personas = sum(len(t) for _, _, t in atenea)
    sin_n = lambda t: t.drop(columns=[EN.COL_N])
    if tipo == "csv":
        cid, nombre_curso, _ = lista[0]
        arch_a = E.nombre_archivo(nombre_curso, "ATENEA", ahora)
        datos_a = E.csv_bytes(sin_n(atenea[0][2])) if atenea else b""
        arch_c, datos_c = E.nombre_archivo(nombre_curso, filtro, ahora), E.csv_bytes(sin_n(lista[0][2]))
        mime = "text/csv"
    else:
        arch_a = f"reporte_por_leccion_ATENEA_{ahora:%Y-%m-%d}.zip"
        datos_a = E.zip_cursos({n: sin_n(t) for _, n, t in atenea}, "ATENEA", ahora) if atenea else b""
        arch_c = f"reporte_por_leccion_{filtro}_{ahora:%Y-%m-%d}.zip"
        datos_c = E.zip_cursos({n: sin_n(t) for _, n, t in lista}, filtro, ahora)
        mime = "application/zip"
    for cid, nombre_curso, ta in atenea:
        filas += EN.filas_registro(ta, cid, nombre_curso, arch_a, tipo.upper(), usuario, ahora)

    st.markdown(f"""
**Sí, para ATENEA:** el archivo lleva **solo aprobados** ({personas} persona(s)-curso) y cada uno queda con fecha de
envío **{ahora:%d/%m/%Y}** en el historial (quien ya tenía fecha conserva la primera).
{f"Se excluyen **{excluidos}** no aprobados: solo se pueden presentar a ATENEA quienes aprobaron." if excluidos else ""}
{f"**{ya}** ya se habían presentado antes: se suma un envío más a su historial." if ya else ""}

**No, solo consulta:** descarga la tabla tal como la ves y no registra nada.
""")
    a, b = st.columns(2)
    a.download_button("Sí, para ATENEA", datos_a, arch_a, mime, type="primary", icon=":material/send:",
                      disabled=not personas, key=f"dlg_si_{tipo}", on_click=_registrar,
                      args=(filas, personas, excluidos))
    b.download_button("No, solo consulta", datos_c, arch_c, mime, icon=":material/visibility:", key=f"dlg_no_{tipo}")
    if not personas:
        st.warning("No hay aprobados en esta descarga: no hay nada que presentar a ATENEA.", icon=":material/block:")


with reporte:
    if data.modo_demo():
        st.info("Con datos de demostración no hay SIS en BigQuery: este reporte necesita TCF10_SIS_DATASET.",
                icon=":material/info:")
        st.stop()
    try:
        cursos = _cursos()
    except data.ErrorConfiguracion as e:
        st.error(str(e), icon=":material/error:")
        st.stop()
    if cursos.empty:
        st.warning("El SIS no devolvió cursos.")
        st.stop()

    c1, c2, c3, c4 = st.columns([1.1, 1.3, 1, 1])
    poblacion = c1.segmented_control("Participantes", ["Aprobados", "Todos"], default="Aprobados", key="evid_pob",
                                     help="Aprobados = Aprobado Operador (63 h válidas, enrolado y sin retiro), "
                                          "igual que en «Avance y estado».") or "Aprobados"
    presentacion = c2.segmented_control("Presentación a ATENEA", ["Todos", "No presentados", "Presentados"],
                                        default="Todos", key="evid_pres",
                                        help="Según el historial de envíos de ESTE curso (pestaña «ENVÍOS ATENEA» "
                                             "del seguimiento interno).") or "Todos"
    coh = c3.multiselect("Cohorte", sorted(df["cohorte"].dropna().astype(str).unique()), key="evid_coh",
                         placeholder="Todas")
    grupos = sorted(df["grupo"].dropna().astype(str).unique()) if "grupo" in df else []
    gru = c4.multiselect("Grupo", grupos, key="evid_gru", placeholder="Todos")

    validos = df[df["id_sis"].notna() & (pd.to_numeric(df["id_sis"], errors="coerce") > 0)]
    aprobados = set(validos.loc[validos["culmino"], "id_sis"].astype(int))
    base = validos[validos["culmino"]] if poblacion == "Aprobados" else validos
    if coh:
        base = base[base["cohorte"].astype(str).isin(coh)]
    if gru:
        base = base[base["grupo"].astype(str).isin(gru)]
    ids = tuple(sorted(int(i) for i in base["id_sis"].unique()))
    nombres = dict(zip(base["id_sis"].astype(int), ui.nombres(base)))
    info = _info(validos)
    envios, aviso_envios = data.envios_atenea()
    if aviso_envios:
        st.warning(aviso_envios, icon=":material/warning:")
    res_envios = EN.resumen(envios)

    etiquetas = {r.curso_id: f"{r.curso} · {int(r.personas)} inscritos en el SIS" for r in cursos.itertuples()}
    curso_id = st.selectbox("Curso y nivel", list(etiquetas), format_func=etiquetas.get, key="evid_curso")
    curso = cursos.set_index("curso_id").loc[curso_id, "curso"]

    if msg := st.session_state.pop("evid_msg", None):
        (st.success if msg[0] == "ok" else st.error)(msg[1], icon=":material/task_alt:" if msg[0] == "ok"
                                                     else ":material/error:")
    if not ids:
        st.info("No hay participantes con esos filtros.", icon=":material/filter_alt_off:")
        st.stop()

    def _tabla(cid: str, nombre_curso: str) -> pd.DataFrame:
        t = E.armar_tabla(nombre_curso, nombres=nombres, **_piezas(cid, ids))
        return EN.filtrar_presentacion(EN.completar(t, info, res_envios, cid), presentacion).reset_index(drop=True)

    try:
        tabla = _tabla(curso_id, curso)
    except data.ErrorConfiguracion as e:
        st.error(str(e), icon=":material/error:")
        st.stop()

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Personas en el reporte", f"{len(tabla):,}".replace(",", "."))
    m2.metric("Lecciones del curso", len(_piezas(curso_id, ids)["lecciones"]))
    m3.metric("Presentados a ATENEA", int((tabla[EN.COL_N] > 0).sum()))
    m4.metric("Filtro", poblacion + (f" · {presentacion}" if presentacion != "Todos" else ""))
    st.caption(f"{len(ids):,} personas con los filtros; en el reporte quedan las inscritas en este curso en el SIS. "
               "«N.A.» = la lección no tiene registro de avance para esa persona (la plataforma muestra "
               "«undefined%»). Documento, programa, nivel y grupo son los del tablero (Formalización y Asignación "
               "docente).".replace(",", "."))
    st.dataframe(tabla, hide_index=True, width="stretch", height=520)

    filtro = re.sub(r"[^\w\-]+", "_", poblacion.lower() + ("_" + "_".join(coh) if coh else ""))
    d1, d2 = st.columns(2)
    if d1.button("Descargar CSV de este curso", icon=":material/download:", type="primary", key="evid_csv"):
        _dialogo("csv", [(curso_id, curso, tabla)], filtro, aprobados)
    if d2.button("Preparar ZIP con todos los cursos", icon=":material/folder_zip:", key="evid_zip_btn"):
        lista = []
        barra = st.progress(0.0, "Consultando cursos…")
        try:
            for i, r in enumerate(cursos.itertuples(), start=1):
                barra.progress(i / len(cursos), f"{r.curso}")
                t = _tabla(r.curso_id, r.curso)
                if len(t):
                    lista.append((r.curso_id, r.curso, t))
        except data.ErrorConfiguracion as e:
            st.error(str(e), icon=":material/error:")
            st.stop()
        barra.empty()
        st.session_state["evid_zip_datos"] = (lista, filtro)
    if st.session_state.get("evid_zip_datos"):
        lista, filtro_zip = st.session_state["evid_zip_datos"]
        if d2.button(f"Descargar ZIP ({len(lista)} cursos)", icon=":material/download:", key="evid_zip"):
            _dialogo("zip", lista, filtro_zip, aprobados)

    with st.expander("Cómo se calcula"):
        st.markdown("""
- **Fuente:** BigQuery, vistas del SIS `VTD10_student_progress_course` (curso), `VTD10_student_progress_detail`
  (lección y recursos) y `VTD10_student_login_activity` (última conexión). Una tabla por curso y nivel, como el
  reporte de la plataforma.
- **Progreso del curso:** `course_completed_status`. **Tiempo académico del curso:** `pedagogical_time`.
- **Progreso de la lección:** `completed_status` de la fila de la lección; si no lo trae, recursos completados ÷
  recursos de la lección. **Tiempo académico de la lección:** `pedagogical_time` de la lección (o la suma de los
  recursos completados).
- **Última conexión:** el ingreso más reciente del registro de ingresos (hora de Bogotá).
- **Aprobados:** Aprobado Operador del tablero (63 h válidas). **Todos:** todos los participantes del tablero.
- Las lecciones van en el orden del curso (capítulo y lección según el SIS).
- **Documento, Programa, Nivel y Grupo:** los del tablero (Formalización y Asignación docente).
- **Envíos a ATENEA:** al descargar se pregunta si es para ATENEA. Si lo es, el archivo lleva **solo aprobados**
  (Aprobado Operador) y cada persona y curso queda en la pestaña «ENVÍOS ATENEA» del seguimiento interno (historial:
  una fila por envío). «Fecha de envío a ATENEA» es la primera; «Envíos a ATENEA», cuántas veces se presentó.
""")
