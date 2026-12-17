from __future__ import annotations

import datetime as dt

import pandas as pd
import streamlit as st

from tcf10 import config as C
from tcf10 import consultas as Q
from tcf10 import data, metrics, ui
from vista_atenea import comun, seguridad

VISTA_PREVIA = 300
CSS = """<style>
.st-key-asistente_fab { position: fixed; right: 24px; bottom: 24px; z-index: 999990; width: auto !important; }
.st-key-asistente_fab button { border-radius: 999px; padding: .65rem 1.25rem; font-weight: 600;
                               box-shadow: 0 8px 22px rgba(0,0,0,.28); }
@media (max-width: 640px) { .st-key-asistente_fab { right: 12px; bottom: 12px; } }
</style>"""


def boton_flotante(perfil: str = "interna") -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    if st.button("Asistente de datos", icon=":material/forum:", key="asistente_fab", type="primary",
                 help="Consultas puntuales con cifra y CSV"):
        st.session_state["asis_perfil"] = perfil
        dialogo()


def _p() -> Q.Perfil:
    return Q.PERFILES.get(st.session_state.get("asis_perfil", "interna"), Q.INTERNA)


def _es_atenea() -> bool:
    return _p().nombre == "atenea"


def _corte() -> pd.Timestamp:
    hoy = ui.hoy_real()
    if _es_atenea():
        return comun.hoy()
    elegido = st.session_state.get("asis_corte")
    return min(pd.Timestamp(elegido).normalize(), hoy) if elegido else ui.fecha_corte()


def _base(corte: pd.Timestamp) -> pd.DataFrame:
    if _es_atenea():
        todos = comun.todos()
        return Q.preparar_base(_con_contacto_cols(comun.filtrado(todos), todos, corte))
    df, _ = ui._preparado(corte, getattr(metrics, "VERSION", ""), corte < ui.hoy_real())
    return Q.preparar_base(_con_contacto_cols(df, df, corte))


def _con_contacto_cols(df: pd.DataFrame, todos: pd.DataFrame, corte: pd.Timestamp) -> pd.DataFrame:
    from tcf10 import contacto as K
    try:
        ll, ms, _ = data.contacto(todos, corte)
        co, _ = data.correos(todos, corte)
        cols = K.columnas_asistente(K.por_persona(ll, ms, todos["id_sis"], co))
    except Exception as e:
        st.caption(f":material/info: Sin datos de llamadas y mensajes en el asistente ({type(e).__name__}).")
        return df
    out = df.drop(columns=[c for c in cols.columns if c != "id_sis" and c in df]).merge(cols, on="id_sis", how="left")
    for c in ("llamadas", "llamadas_exitosas", "minutos_llamada", "msj_enviados", "msj_recibidos",
              "correos_recibidos", "correos_enviados"):
        out[c] = out[c].fillna(0)
    out["correo_rebotado"] = out["correo_rebotado"].fillna(False).astype(bool)
    out["contactado"] = out["contactado"].fillna(False).astype(bool)
    out["sin_contacto"] = ~out["contactado"]
    out["con_llamada_exitosa"] = out["con_llamada_exitosa"].fillna(False).astype(bool)
    out["estado_contacto"] = out["estado_contacto"].fillna("Sin contacto")
    out.index = df.index
    return out


@st.cache_data(ttl=data.TTL, show_spinner="Cargando contactos…")
def _contactos() -> tuple[pd.DataFrame, str]:
    c = data.contactos()
    return c, c.attrs.get("origen", "")


@st.cache_data(ttl=data.TTL, show_spinner="Cargando asistencia por sesión…")
def _detalle_asistencia(corte: pd.Timestamp | None) -> pd.DataFrame:
    return data.asistencia_detalle(corte)


def _con_contacto(d: pd.DataFrame) -> pd.DataFrame:
    d = comun.con_identidad(d.reset_index(drop=True))
    if _es_atenea():
        return d
    try:
        c, origen = _contactos()
    except Exception as e:
        st.warning(f"No se pudieron leer teléfono y correo ({type(e).__name__}). La lista sale sin contacto.",
                   icon=":material/warning:")
        d["telefono"], d["correo"] = None, None
        return d
    llave = "huella" if "huella" in d and "huella" in c else "id_sis"
    d = d.drop(columns=[x for x in ("telefono", "correo") if x in d])
    d = d.merge(c[[llave, "telefono", "correo"]].drop_duplicates(llave), on=llave, how="left")
    d.attrs["origen_contacto"] = origen
    return d


@st.dialog("Asistente de datos · TCF-10", width="large")
def dialogo() -> None:
    hoy = ui.hoy_real().date()
    c1, c2 = st.columns([1.3, 2], vertical_alignment="bottom")
    if _p().fecha_propia:
        if "asis_corte" not in st.session_state:
            st.session_state["asis_corte"] = min(ui.fecha_corte().date(), hoy)
        c1.date_input("Fecha de corte", key="asis_corte", min_value=dt.date(2026, 10, 1), max_value=hoy,
                      format="DD/MM/YYYY", help="Las cifras como estaban ese día (incluido). Por defecto, la de la banda.")
    else:
        c1.caption(f"Corte **{comun.hoy():%d/%m/%Y}** y filtros de la banda superior (cámbialos allí).")
    modo = c2.segmented_control("Modo", ["Consultas frecuentes", "Constructor", "¿Dónde está?"], key="asis_modo",
                                default="Consultas frecuentes", label_visibility="collapsed")
    if modo == "¿Dónde está?":
        from tcf10 import indice_ui
        indice_ui.donde_esta()
        return
    corte = _corte()
    try:
        df = _base(corte)
    except data.ErrorConfiguracion as e:
        st.error(str(e), icon=":material/error:")
        return
    if modo == "Constructor":
        _constructor(df, corte)
    else:
        _conversacion(df, corte)


def _elegir(clave_widget: str) -> None:
    elegido = st.session_state.get(clave_widget)
    for g in {a.grupo for a in _p().atajos}:
        k = f"asis_pill_{g}"
        if k != clave_widget:
            st.session_state[k] = None
    st.session_state["asis_atajo"] = elegido


def _conversacion(df: pd.DataFrame, corte: pd.Timestamp) -> None:
    atajos = _p().atajos
    titulos = {a.titulo: a.clave for a in atajos}
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        st.markdown("Hola. ¿Qué necesitas? Elige una consulta: te digo la cifra y te dejo el CSV. Después puedes "
                    "acotarla con más filtros (cohorte, grupo, franja, docente, caracterización…).")
        for grupo in dict.fromkeys(a.grupo for a in atajos):
            k = f"asis_pill_{grupo}"
            st.pills(grupo, [a.titulo for a in atajos if a.grupo == grupo], key=k, on_change=_elegir, args=(k,))
    clave = titulos.get(st.session_state.get("asis_atajo") or "")
    if not clave:
        return
    a = _p().por_clave[clave]
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(a.pregunta)
    with st.chat_message("assistant", avatar=":material/smart_toy:"):
        st.markdown(f"**{a.titulo.rstrip('…')}.** {a.definicion}")
        extra = _parametro(a, df, corte, f"asis_p_{clave}")
        with st.expander("Más filtros", icon=":material/filter_alt:"):
            mas = _panel_filtros(df, f"asis_f_{clave}", universo_fijo=a.filtros.universo)
        f = _combinar(a.filtros, mas, extra.get("filtros"))
        _resultado(a.tipo, df, f, corte, a.columnas, a.orden, a.asc, extra, a.clave)


def _parametro(a: Q.Atajo, df: pd.DataFrame, corte: pd.Timestamp, pfx: str) -> dict:
    p = a.parametro
    if p == "fecha_sin_actividad":
        dia = st.date_input("Sin actividad desde", value=(corte - pd.Timedelta(days=7)).date(), key=f"{pfx}_dia",
                            format="DD/MM/YYYY", max_value=corte.date())
        return {"filtros": Q.Filtros(fecha={"ultima_actividad": ("antes", dia)})}
    if p == "estados":
        sel = st.multiselect("Estados", C.ORDEN_ESTADOS, default=[C.RIESGO_ALTO, C.INACTIVO], key=f"{pfx}_est")
        return {"filtros": Q.Filtros(cat={"riesgo": sel or C.ORDEN_ESTADOS})}
    if p == "feedbacks":
        sel = st.pills("Pendientes", ["1 pendiente", "2 pendientes", "3 o más pendientes"], selection_mode="multi",
                       default=["2 pendientes", "3 o más pendientes"], key=f"{pfx}_fb")
        return {"filtros": Q.Filtros(cat={"estado_feedback": sel or ["1 pendiente", "2 pendientes",
                                                                     "3 o más pendientes"]})}
    if p == "niveles":
        sel = st.pills("Nivel", C.NIVELES_ESTRATEGIA, selection_mode="multi", default=[C.NIVELES_ESTRATEGIA[0]],
                       key=f"{pfx}_niv")
        return {"filtros": Q.Filtros(cat={"nivel_estrategia": sel or list(C.NIVELES_ESTRATEGIA)})}
    if p == "comparar":
        c1, c2 = st.columns([1, 2])
        por = c1.selectbox("Comparar", _p().por_resumen, format_func=Q.ETIQ_RESUMEN.get,
                           key=f"{pfx}_cmp_por")
        col = Q.POR_RESUMEN[por][-1]
        cuales = c2.multiselect("Cuáles (2 o más; vacío = todos)", _opciones(df, col), key=f"{pfx}_cmp_val",
                                placeholder="Todos")
        return {"por": por, "filtros": Q.Filtros(cat={col: cuales} if cuales else {})}
    if p == "rango_fechas":
        return _rango_fechas(corte, pfx, faltas=a.tipo == "faltas")
    if p == "por":
        return {"por": st.segmented_control("Agrupar por", _p().por_resumen, format_func=Q.ETIQ_RESUMEN.get,
                                            default="grupo", key=f"{pfx}_por") or "grupo"}
    if p == "dim":
        c1, c2 = st.columns(2)
        dims = [d for d in _p().dim_distribucion if d in df]
        dim = c1.selectbox("Filas", dims, format_func=lambda x: Q.CAMPOS.get(x, Q.ETIQUETA.get(x, x)),
                           key=f"{pfx}_dim")
        cols_d = [c for c in _p().col_distribucion if c in df]
        por = c2.segmented_control("Columnas", cols_d, format_func=_p().col_distribucion.get,
                                   default="riesgo", key=f"{pfx}_col") or "riesgo"
        return {"dim": dim, "por_col": por}
    return {}


def _rango_fechas(corte: pd.Timestamp, pfx: str, faltas: bool) -> dict:
    c1, c2 = st.columns([2, 1.4], vertical_alignment="bottom")
    r = c1.date_input("Sesiones entre", value=((corte - pd.Timedelta(days=6)).date(), corte.date()),
                      max_value=corte.date(), format="DD/MM/YYYY", key=f"{pfx}_rango")
    r = list(r) if isinstance(r, (list, tuple)) else [r]
    desde, hasta = (r[0], r[-1]) if r else (corte.date(), corte.date())
    sin_reg = c2.toggle("Incluir «sin registro»", key=f"{pfx}_sinreg",
                        help="Sesiones pasadas en las que el docente no marcó asistencia.") if faltas else False
    return {"desde": desde, "hasta": hasta, "sin_registro": sin_reg}


TIPOS = {"lista": "Lista de personas (cifra + CSV)", "faltas": "Quién faltó a clase",
         "asis_grupos": "Asistencia por grupo y fecha", "resumen": "Tabla resumen por…",
         "distribucion": "Distribución (conteo cruzado)"}


def _constructor(df: pd.DataFrame, corte: pd.Timestamp) -> None:
    tipo = st.selectbox("¿Qué necesitas?", list(TIPOS), format_func=TIPOS.get, key="asis_c_tipo")
    extra: dict = {}
    p = _p()
    columnas = p.columnas_base
    if tipo == "lista":
        columnas = st.multiselect("Columnas del CSV", p.columnas_lista, default=p.columnas_base,
                                  format_func=Q.CAMPOS.get, key="asis_c_cols")
    elif tipo in ("faltas", "asis_grupos"):
        extra = _rango_fechas(corte, "asis_c", faltas=tipo == "faltas")
    elif tipo == "resumen":
        extra = {"por": st.segmented_control("Agrupar por", p.por_resumen, format_func=Q.ETIQ_RESUMEN.get,
                                             default="grupo", key="asis_c_por") or "grupo"}
    elif tipo == "distribucion":
        c1, c2 = st.columns(2)
        dims = [d for d in p.dim_distribucion if d in df]
        cols_d = [c for c in p.col_distribucion if c in df]
        extra = {"dim": c1.selectbox("Filas", dims, format_func=lambda x: Q.CAMPOS.get(x, Q.ETIQUETA.get(x, x)),
                                     key="asis_c_dim"),
                 "por_col": c2.segmented_control("Columnas", cols_d, format_func=p.col_distribucion.get,
                                                 default="riesgo", key="asis_c_col") or "riesgo"}
    st.markdown("**Filtros**")
    f = _panel_filtros(df, "asis_c", universo_defecto=UNIVERSO_DEFECTO.get(tipo, "en_curso"), sufijo=tipo)
    if f.universo == "en_curso" and tipo in ("resumen", "distribucion"):
        st.caption("«En curso» no incluye a quienes ya aprobaron: para ver los aprobados elige «Todos los "
                   "formalizados» o «Toda la base».")
    _resultado(tipo, df, f, corte, p.permitidas(columnas or p.columnas_base), ["grupo"], True, extra, "constructor")


def _opciones(df: pd.DataFrame, col: str) -> list[str]:
    v = df[col].dropna().astype(str)
    v = v[v.ne("")].unique().tolist()
    if col == "riesgo":
        return [e for e in C.ORDEN_ESTADOS if e in v] + sorted(set(v) - set(C.ORDEN_ESTADOS))
    if col == "tipo_ruta":
        return [e for e in Q.ORDEN_RUTA if e in v]
    if col == "franja":
        return sorted(v, key=C.orden_franja)
    if col == "nivel":
        return sorted(v, key=lambda n: (["Básico", "Intermedio", "Avanzado", n].index(n), n))
    return sorted(v)


UNIVERSO_DEFECTO = {"lista": "en_curso", "faltas": "activos", "asis_grupos": "activos", "resumen": "formalizados",
                    "distribucion": "formalizados"}


def _panel_filtros(df: pd.DataFrame, pfx: str, universo_fijo: str | None = None, universo_defecto: str = "en_curso",
                   sufijo: str = "") -> Q.Filtros:
    f = Q.Filtros(universo_fijo or universo_defecto)
    if universo_fijo is None:
        opciones = list(Q.UNIVERSOS)
        f.universo = st.selectbox("¿A quiénes incluyo?", opciones, format_func=Q.UNIVERSOS.get,
                                  index=opciones.index(universo_defecto), key=f"{pfx}_univ_{sufijo}")
    p = _p()
    cats = [(c, e) for c, e in p.filtros_cat if c in df]
    cols = st.columns(3)
    for i, (col, etiqueta) in enumerate(cats):
        ayuda = "Dato sensible: solo permite cifras agregadas (resumen o distribución), no listas." \
            if col in Q.SENSIBLES else None
        sel = cols[i % 3].multiselect(etiqueta, _opciones(df, col), key=f"{pfx}_{col}", placeholder="Todos",
                                      help=ayuda)
        if sel:
            f.cat[col] = sel
    marcas = st.pills("Solo los que tengan", [k for k, _ in p.filtros_bool], selection_mode="multi",
                      format_func=dict(p.filtros_bool).get, key=f"{pfx}_bool")
    for k in marcas or []:
        f.si[k] = True
    with st.expander("Rangos y fechas", icon=":material/tune:"):
        cols = st.columns(2)
        for i, (col, etiqueta, lo, hi) in enumerate(p.filtros_rango):
            if col not in df:
                continue
            if col in Q.RANGO_DINAMICO:
                maximo = pd.to_numeric(df[col], errors="coerce").max()
                hi = float(max(hi if pd.isna(maximo) else maximo, 1))
            r = cols[i % 2].slider(etiqueta, lo, hi, (lo, hi), step=1.0 if hi > 20 else .5, key=f"{pfx}_r_{col}")
            if r != (lo, hi):
                f.rango[col] = r
        cols = st.columns(max(len(p.filtros_fecha), 1))
        for i, (col, etiqueta) in enumerate(p.filtros_fecha):
            with cols[i]:
                modo = st.selectbox(etiqueta, ["Sin filtro", "Sin registro desde", "Con registro desde"],
                                    key=f"{pfx}_fm_{col}")
                if modo != "Sin filtro":
                    dia = st.date_input("Fecha", key=f"{pfx}_fd_{col}", format="DD/MM/YYYY",
                                        value=(ui.hoy_real() - pd.Timedelta(days=7)).date(),
                                        label_visibility="collapsed")
                    f.fecha[col] = ("antes" if modo.startswith("Sin") else "desde", dia)
    return f


def _combinar(base: Q.Filtros, *otros: Q.Filtros | None) -> Q.Filtros:
    f = Q.Filtros(base.universo, dict(base.cat), dict(base.si), dict(base.rango), dict(base.fecha))
    for o in otros:
        if o is None:
            continue
        f.cat.update({k: v for k, v in o.cat.items() if v})
        f.si.update(o.si)
        f.rango.update(o.rango)
        f.fecha.update(o.fecha)
    return f


def _resultado(tipo: str, df: pd.DataFrame, f: Q.Filtros, corte: pd.Timestamp, columnas: list[str],
               orden: list[str], asc, extra: dict, nombre: str) -> None:
    d = Q.aplicar(df, f)
    base_n = len(Q.universo(df, f.universo))
    filtros_txt = Q.describir(f)
    personales = tipo in ("lista", "faltas")
    if personales and f.sensible():
        st.warning("Discapacidad y caso especial SDIS son datos sensibles: con ese filtro solo se permiten cifras "
                   "agregadas. Usa "
                   "«Tabla resumen» o «Distribución» en el Constructor.", icon=":material/lock:")
        return
    st.divider()
    if tipo == "lista":
        pct = ui.pct(len(d) / base_n, 1) if base_n else "—"
        st.markdown(f"Encontré **{ui.num(len(d))} personas** ({pct} de {ui.num(base_n)} · "
                    f"{Q.UNIVERSOS[f.universo].split(' (')[0].lower()}).")
        if d.empty:
            _sin_resultados()
            return
        e = _con_contacto(d)
        t = Q.lista(e, columnas, orden, asc)
        _salida(Q.para_csv(t), nombre, corte, filtros_txt, e.attrs.get("origen_contacto"))
    elif tipo == "faltas":
        desde, hasta = extra["desde"], extra["hasta"]
        det = _detalle_asistencia(corte if corte < ui.hoy_real() else None)
        r = Q.faltas(det, d, desde, hasta, incluir_sin_registro=extra.get("sin_registro", False))
        st.markdown(f"Encontré **{ui.num(len(r))} inasistencias** de **{ui.num(r['id_sis'].nunique())} personas** "
                    f"entre el {desde:%d/%m/%Y} y el {hasta:%d/%m/%Y}.")
        if r.empty:
            _sin_resultados()
            return
        r = _con_contacto(r)
        origen = r.attrs.get("origen_contacto")
        cols = _p().contacto + ["grupo", "franja", "docente", "sesion", "fecha", "estado_asistencia",
                                "sesiones_asistidas", "riesgo"]
        t = Q.lista(r, cols, ["grupo", "fecha", "sesion"])
        _salida(Q.para_csv(t), nombre, corte, f"{filtros_txt} · sesiones del {desde:%d/%m/%Y} al {hasta:%d/%m/%Y}",
                origen)
    elif tipo == "asis_grupos":
        desde, hasta = extra["desde"], extra["hasta"]
        ids = tuple(sorted(int(x) for x in d["id_sis"].dropna().unique() if int(x) > 0))
        asis, _ = data.agregados(ids, corte if corte < ui.hoy_real() else None)
        t = Q.asistencia_grupos(asis, set(d["grupo"].dropna()), desde, hasta)
        if t.empty:
            st.markdown(f"No hay sesiones entre el {desde:%d/%m/%Y} y el {hasta:%d/%m/%Y} para este filtro.")
            return
        reg = (t["Asistieron"] + t["No asistieron"]).sum()
        st.markdown(f"**{ui.num(len(t))} sesiones** de **{ui.num(t['Grupo'].nunique())} grupos** entre el "
                    f"{desde:%d/%m/%Y} y el {hasta:%d/%m/%Y} · asistencia de los registrados: "
                    f"**{ui.pct(t['Asistieron'].sum() / reg if reg else None, 1)}**.")
        _salida(t, nombre, corte, f"{filtros_txt} · {desde:%d/%m/%Y}–{hasta:%d/%m/%Y}")
    elif tipo == "resumen":
        por = extra.get("por", "grupo")
        if d.empty:
            _sin_resultados()
            return
        t = Q.resumen(d, por).drop(columns=list(_p().resumen_sin), errors="ignore")
        if f.sensible():
            for c in [x for x in ("Personas", "Formalizados activos", "En curso", "Aprobados", "Casos críticos")
                      if x in t]:
                t[c] = [f"< {Q.MIN_CELDA_SENSIBLE}" if 0 < int(v) < Q.MIN_CELDA_SENSIBLE else int(v) for v in t[c]]
        st.markdown(f"Resumen por **{Q.ETIQ_RESUMEN[por].lower()}** de **{ui.num(len(d))} personas**.")
        _salida(t, f"{nombre}_{por}", corte, filtros_txt)
    elif tipo == "distribucion":
        dim, por = extra.get("dim"), extra.get("por_col", "riesgo")
        if d.empty or not dim:
            _sin_resultados()
            return
        t = Q.distribucion(d, dim, por, sensible=f.sensible())
        st.markdown(f"**{ui.num(len(d))} personas** por {Q.CAMPOS.get(dim, Q.ETIQUETA.get(dim, dim)).lower()} y "
                    f"{Q.COL_DISTRIBUCION[por].lower()}.")
        _salida(t, f"{nombre}_{dim}", corte, filtros_txt)
    st.caption(f"Corte: {corte:%d/%m/%Y} · Filtros: {filtros_txt}")


def _sin_resultados() -> None:
    st.info("No hay resultados con estos filtros. Prueba quitando alguno en «Más filtros».",
            icon=":material/filter_alt_off:")


def _salida(t: pd.DataFrame, nombre: str, corte: pd.Timestamp, detalle: str, origen_contacto: str | None = None
            ) -> None:
    if _es_atenea():
        t = Q.para_atenea(t)
    previa = t.head(VISTA_PREVIA)
    st.dataframe(previa, hide_index=True, width="stretch", height=min(420, 38 + 35 * len(previa)))
    if len(t) > VISTA_PREVIA:
        st.caption(f"Vista previa de {VISTA_PREVIA} filas; el CSV trae las {ui.num(len(t))}.")
    archivo = f"TCF10_{nombre}_{corte:%Y%m%d}.csv"
    st.download_button(f"Descargar CSV ({ui.num(len(t))} filas)", Q.a_csv(t), archivo, "text/csv",
                       icon=":material/download:", type="primary", key=f"asis_dl_{nombre}",
                       on_click=seguridad.registrar,
                       args=("descarga", seguridad.usuario_actual(), st.session_state.get("seg_via", ""),
                             f"{archivo} · {len(t)} filas · {detalle}"[:480]))
    nota = "Información confidencial: la descarga queda registrada con tu usuario."
    if origen_contacto:
        nota += f" Contacto tomado de la base de Formalización ({origen_contacto})."
    st.caption(nota)
