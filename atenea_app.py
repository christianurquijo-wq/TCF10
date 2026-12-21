import streamlit as st

from tcf10 import indice_ui, ui
from vista_atenea import acceso, asistente, comun, estilo, legal, persistencia, seguridad

st.set_page_config(page_title="Talento Capital F10", page_icon="assets/atenea_icono.png", layout="wide",
                   initial_sidebar_state="collapsed")
st.logo("assets/atenea_horizontal.png", icon_image="assets/atenea_icono.png", size="large")
estilo.css()

PAGINAS_ATENEA = [
    st.Page("vista_atenea/1_Resumen.py", title="Resumen", icon=":material/dashboard:", default=True, url_path="resumen"),
    st.Page("vista_atenea/0_Indice.py", title="Índice", icon=":material/travel_explore:", url_path="indice"),
    st.Page("vista_atenea/2_Asistencia.py", title="Asistencia", icon=":material/event_available:", url_path="asistencia"),
    st.Page("vista_atenea/3_Progreso.py", title="Progreso", icon=":material/trending_up:", url_path="progreso"),
    st.Page("vista_atenea/4_Participantes.py", title="Participantes", icon=":material/badge:", url_path="participantes"),
    st.Page("vista_atenea/5_Ficha.py", title="Ficha", icon=":material/person_search:", url_path="ficha"),
    st.Page("vista_atenea/7_Como_se_calcula.py", title="Cómo se calcula", icon=":material/menu_book:",
            url_path="como-se-calcula"),
    st.Page("vista_atenea/8_Privacidad.py", title="Privacidad y términos", icon=":material/policy:",
            url_path="privacidad"),
]
REPORTES_ATENEA = [
    st.Page("vista_atenea/9_Estrategias.py", title="Estrategias de acompañamiento", icon=":material/support_agent:",
            url_path="estrategias"),
    st.Page("vista_atenea/r12_Reporte_semanal.py", title="Reporte semanal", icon=":material/date_range:",
            url_path="reporte-semanal"),
    st.Page("vista_atenea/r13_Cortes_seguimiento.py", title="Cortes de seguimiento", icon=":material/flag:",
            url_path="cortes-seguimiento"),
    st.Page("vista_atenea/r14_Anexo_mensual.py", title="Anexo mensual", icon=":material/calendar_month:",
            url_path="anexo-mensual"),
    st.Page("vista_atenea/r15_Permanencia.py", title="Permanencia", icon=":material/filter_alt:",
            url_path="permanencia"),
    st.Page("vista_atenea/r16_Enfoque_diferencial.py", title="Enfoque diferencial", icon=":material/accessible:",
            url_path="enfoque-diferencial"),
    st.Page("vista_atenea/r17_Uso_plataforma.py", title="Uso de la plataforma", icon=":material/query_stats:",
            url_path="uso-plataforma"),
    st.Page("vista_atenea/r18_Grupos_docentes.py", title="Grupos y docentes", icon=":material/co_present:",
            url_path="grupos-docentes"),
]
PAGINAS_INTERNAS = [
    st.Page("tablero/6_Grupos_criticos.py", title="Grupos y casos críticos", icon=":material/crisis_alert:",
            default=True, url_path="interno-criticos"),
    st.Page("tablero/0_Indice.py", title="Índice", icon=":material/travel_explore:", url_path="interno-indice"),
    st.Page("tablero/7_Feedbacks.py", title="Feedbacks", icon=":material/rate_review:", url_path="interno-feedbacks"),
    st.Page("tablero/1_Metas_y_pagos.py", title="Metas y pagos", icon=":material/payments:", url_path="interno-metas"),
    st.Page("tablero/2_Avance_y_riesgo.py", title="Avance y estado", icon=":material/monitoring:",
            url_path="interno-avance"),
    st.Page("tablero/3_Cohortes_y_equipo.py", title="Cohortes y equipo", icon=":material/groups:",
            url_path="interno-cohortes"),
    st.Page("tablero/4_Asistencia_y_plataforma.py", title="Asistencia y plataforma", icon=":material/event_available:",
            url_path="interno-asistencia"),
    st.Page("tablero/5_Consulta_participante.py", title="Consulta", icon=":material/person_search:",
            url_path="interno-consulta"),
    st.Page("tablero/10_Bases_formacion.py", title="Bases de formación", icon=":material/sync:",
            url_path="interno-bases-formacion"),
    st.Page("tablero/9_Metodologia.py", title="Cómo se calcula", icon=":material/menu_book:",
            url_path="interno-metodologia"),
]
REPORTES_INTERNOS = [
    st.Page("tablero/11_Estrategias_acompanamiento.py", title="Estrategias de acompañamiento",
            icon=":material/support_agent:", url_path="interno-estrategias"),
    st.Page("tablero/12_Reporte_semanal.py", title="Reporte semanal", icon=":material/date_range:",
            url_path="interno-reporte-semanal"),
    st.Page("tablero/13_Cortes_seguimiento.py", title="Cortes de seguimiento", icon=":material/flag:",
            url_path="interno-cortes-seguimiento"),
    st.Page("tablero/14_Anexo_mensual.py", title="Anexo mensual", icon=":material/calendar_month:",
            url_path="interno-anexo-mensual"),
    st.Page("tablero/15_Permanencia.py", title="Permanencia", icon=":material/filter_alt:",
            url_path="interno-permanencia"),
    st.Page("tablero/16_Enfoque_diferencial.py", title="Enfoque diferencial", icon=":material/accessible:",
            url_path="interno-enfoque-diferencial"),
    st.Page("tablero/17_Uso_plataforma.py", title="Uso de la plataforma", icon=":material/query_stats:",
            url_path="interno-uso-plataforma"),
    st.Page("tablero/18_Grupos_docentes.py", title="Grupos y docentes", icon=":material/co_present:",
            url_path="interno-grupos-docentes"),
    st.Page("tablero/19_Evidencias_formacion.py", title="Evidencias de formación", icon=":material/video_library:",
            url_path="interno-evidencias"),
    st.Page("tablero/20_Revision_ICP.py", title="Revisión del ICP", icon=":material/fact_check:",
            url_path="interno-revision-icp"),
    st.Page("tablero/21_Certificacion_industria.py", title="Certificación industria", icon=":material/workspace_premium:",
            url_path="interno-certificacion-industria"),
]
MENU_ATENEA = {"Seguimiento": PAGINAS_ATENEA, "Reportes del contrato": REPORTES_ATENEA}
MENU_INTERNO = {"Seguimiento": PAGINAS_INTERNAS, "Reportes del contrato": REPORTES_INTERNOS}

sesion = acceso.sesion_actual()
if sesion:
    acceso.identificar(sesion)
    if sesion.get("via") in ("usuario", "google") and seguridad.expirada():
        acceso.cerrar_sesion(sesion, motivo="cierre_inactividad")
        st.rerun()
    seguridad.tocar()
    acceso.restaurar_vista(sesion)
persistencia.aplicar_borrado()
interno_ok = acceso.es_interno(sesion)
st.session_state["interno_ok"] = interno_ok
st.session_state["interno_correo"] = (sesion or {}).get("nombre", "")
_pedida = st.query_params.get("vista")
if _pedida in ("interna", "atenea"):
    if _pedida == "atenea" or interno_ok:
        st.session_state["vista"] = _pedida
        st.session_state["ir_inicio"] = True
    del st.query_params["vista"]
if not interno_ok:
    st.session_state["vista"] = "atenea"
interna = st.session_state.get("vista") == "interna"
if sesion:
    persistencia.guardar(sesion, "interna" if interna else "atenea", seguridad.INACTIVIDAD_MIN)

nav = st.navigation(MENU_INTERNO if interna else MENU_ATENEA, position="top" if sesion else "hidden")
if not sesion:
    acceso.pantalla_ingreso()
if sesion:
    acceso.exigir_aceptacion(sesion)
if st.session_state.pop("ir_inicio", False):
    st.switch_page(PAGINAS_INTERNAS[0] if interna else PAGINAS_ATENEA[0])
if sesion and st.session_state.get("ir_a"):
    st.switch_page(st.session_state.pop("ir_a"))
acceso.aviso_modo(sesion)
correo = sesion.get("nombre", "")


def cambiar_vista(destino: str) -> None:
    st.session_state["vista"] = destino
    st.session_state["ir_inicio"] = True


if interna:
    with st.container(key="banda"):
        st.markdown(estilo.banda_html(f"{comun.hoy():%d/%m/%Y}", interna=True, enlace="?vista=atenea"),
                    unsafe_allow_html=True)
        indice_ui.buscador_banda()
        pie = st.columns([1.3, 1.7, 1.2, 1, 1], vertical_alignment="bottom")
        ui.selector_corte(pie[0])
        pie[1].caption(f"Vista interna Kuepa · {correo}" if correo else "Vista interna Kuepa")
        pie[2].button("Vista Atenea", icon=":material/visibility:", on_click=cambiar_vista, args=("atenea",),
                      width="stretch", type="primary")
        if pie[3].button("Actualizar", icon=":material/refresh:", width="stretch"):
            ui.refrescar()
            st.rerun()
        if correo:
            pie[4].button("Salir", icon=":material/logout:", on_click=acceso.cerrar_sesion, args=(sesion,),
                          width="stretch")
    asistente.boton_flotante()
else:
    with st.container(key="banda"):
        st.markdown(estilo.banda_html(f"{comun.hoy():%d/%m/%Y}", enlace="?vista=interna" if interno_ok else None),
                    unsafe_allow_html=True)
        comun.filtros_banda(comun.todos())
        indice_ui.buscador_banda()
        pie = st.columns([4, 1, 1])
        if correo:
            pie[0].caption(f"Sesión: {correo}")
        if pie[1].button("Actualizar", icon=":material/refresh:", width="stretch"):
            ui.refrescar()
            st.rerun()
        if correo:
            pie[2].button("Salir", icon=":material/logout:", on_click=acceso.cerrar_sesion, args=(sesion,),
                          width="stretch")
    if sesion:
        asistente.boton_flotante("atenea")

nav.run()

try:
    _df = comun.todos()
    _sis = _df["actualizado_sis"].max() if "actualizado_sis" in _df else None
    import pandas as _pd
    _sis_txt = "" if _sis is None or _pd.isna(_pd.to_datetime(_sis, errors="coerce")) else \
        f" · SIS actualizado: {_pd.to_datetime(_sis):%d/%m/%Y %H:%M}"
    st.markdown(
        f"<div class='pie-legal'>Corte: {comun.hoy():%d/%m/%Y}{_sis_txt} · Fuentes: base de formalización, asignación "
        f"docente y plataforma académica (SIS) de Kuepa EduTech · Información confidencial: uso exclusivo para el "
        f"seguimiento del contrato {legal.CONTRATO}.</div>", unsafe_allow_html=True)
    indice_ui.ver_tambien(nav.url_path)
    if not interna:
        p1, p2, _ = st.columns([1, 1, 3])
        p1.page_link(PAGINAS_ATENEA[-2], label="Cómo se calcula", icon=":material/menu_book:")
        p2.page_link(PAGINAS_ATENEA[-1], label="Privacidad y términos", icon=":material/policy:")
except Exception:
    pass
