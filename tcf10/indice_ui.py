from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from tcf10 import indice as IX


def vista_actual() -> str:
    return "interna" if st.session_state.get("vista") == "interna" else "atenea"


def ir(url: str, pestana: str | None = None) -> None:
    p = IX.PAGINAS[url]
    if p.vista == "interna" and not st.session_state.get("interno_ok"):
        return
    st.session_state["vista"] = p.vista
    st.session_state["ir_a"] = p.ruta
    if p.tabs and pestana:
        st.session_state[f"ir_tab_{p.tabs}"] = pestana


def _elegido_banda() -> None:
    etiqueta = st.session_state.get("buscar_global")
    st.session_state["buscar_global"] = None
    e = _POR_ETIQUETA.get(etiqueta)
    if e is not None:
        ir(e.pagina, e.pestana)


_POR_ETIQUETA: dict[str, IX.Entrada] = {}


def buscador_banda(contenedor=None) -> None:
    vista = vista_actual()
    entradas = IX.de_vista(vista)
    _POR_ETIQUETA.clear()
    for e in entradas:
        _POR_ETIQUETA[IX.etiqueta(e, con_vista=vista == "interna")] = e
    (contenedor or st).selectbox("Buscar en el tablero", list(_POR_ETIQUETA), index=None, key="buscar_global",
                                 placeholder="¿Qué buscas? (p. ej. aprobados por día)", on_change=_elegido_banda,
                                 label_visibility="collapsed")


_NOCHE, _PROFUNDO, _AZUL, _CELESTE, _NARANJA = "#141439", "#05247D", "#2051A0", "#B7D9E6", "#E55B0E"
COLOR_TIPO = {"Indicador": _AZUL, "Gráfica": _NARANJA, "Tabla": _PROFUNDO, "Lista": _NOCHE, "Descarga": "#2E8B57",
              "Herramienta": "#6FA6C6", "Texto": "#8A8FA8"}
CSS = f"""<style>
.ix-hero {{background:linear-gradient(120deg,{_NOCHE} 0%,{_PROFUNDO} 60%,{_AZUL} 100%);border-radius:16px;
  padding:22px 26px;color:#fff;margin-bottom:14px}}
.ix-hero h2 {{color:#fff;margin:0 0 4px 0;font-size:1.6rem}}
.ix-hero p {{color:{_CELESTE};margin:0}}
.ix-stats {{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}}
.ix-stat {{background:rgba(255,255,255,.12);border-radius:10px;padding:6px 12px;font-size:.85rem}}
.ix-stat b {{font-size:1.15rem;color:#fff}}
.ix-pill {{display:inline-block;border-radius:999px;padding:1px 9px;font-size:.72rem;font-weight:600;color:#fff;
  margin-right:6px;vertical-align:middle}}
.ix-tag {{display:inline-block;border-radius:999px;padding:2px 10px;font-size:.75rem;margin:2px 4px 2px 0;
  background:#EEF3F9;color:{_NOCHE};border:1px solid #DCE3EA}}
.ix-titulo {{font-size:1.35rem;font-weight:700;color:{_NOCHE};margin:0}}
.ix-lead {{color:#3A3F63;font-size:1rem;margin:4px 0 8px 0}}
.ix-sec {{font-size:.78rem;letter-spacing:.06em;text-transform:uppercase;color:#6B7194;margin:14px 0 6px 0;
  font-weight:700}}
.ix-item {{line-height:1.35}}
.ix-item small {{color:#5A6080}}
.ix-tab {{font-weight:700;color:{_PROFUNDO}}}
mark {{background:#FFE3CC;padding:0 2px;border-radius:3px}}
</style>"""


def _pill(tipo: str) -> str:
    return f"<span class='ix-pill' style='background:{COLOR_TIPO.get(tipo, _NOCHE)}'>{html.escape(tipo)}</span>"


_VARIANTES = {"a": "[aáÁ]", "e": "[eéÉ]", "i": "[iíÍ]", "o": "[oóÓ]", "u": "[uúüÚÜ]", "n": "[nñÑ]"}


def _resaltar(texto: str, q: str) -> str:
    import re
    t = html.escape(texto)
    vacias = {"por", "del", "las", "los", "con", "para", "que", "una", "uno", "sus", "como"}
    for w in [w for w in IX._plano(q).split() if len(w) > 2 and w not in vacias]:
        patron = "".join(_VARIANTES.get(ch, re.escape(ch)) for ch in w)
        t = re.sub(patron, lambda m: f"<mark>{m.group(0)}</mark>", t, flags=re.I)
    return t


def _item(e: IX.Entrada, clave: str, q: str = "", donde: bool = False, con_vista: bool = False) -> None:
    p = IX.PAGINAS[e.pagina]
    a, b = st.columns([7, 1.2], vertical_alignment="center")
    lugar = ""
    if donde:
        lugar = f" <small>· {html.escape(p.titulo)}{' › ' + html.escape(e.pestana) if e.pestana else ''}" + \
            (f" · {'vista Atenea' if p.vista == 'atenea' else 'vista interna'}" if con_vista else "") + "</small>"
    cuerpo = f"<div class='ix-item'>{_pill(e.tipo)}<b>{_resaltar(e.titulo, q)}</b>{lugar}"
    if e.que:
        cuerpo += f"<br><small>{_resaltar(e.que, q)}</small>"
    if e.requisito:
        cuerpo += f"<br><small>⚖ {html.escape(e.requisito)}</small>"
    a.markdown(cuerpo + "</div>", unsafe_allow_html=True)
    b.button("Ir", key=f"ir_{clave}", icon=":material/arrow_forward:", on_click=ir, args=(e.pagina, e.pestana),
             width="stretch")


def _paginas_de(vista_lista: str) -> list[IX.Pagina]:
    return [p for p in IX.PAGINAS.values() if p.vista == vista_lista and not p.url.endswith("indice")]


def _detalle(p: IX.Pagina) -> None:
    f = IX.FICHAS[p.url]
    ents = [e for e in IX.ENTRADAS if e.pagina == p.url]
    with st.container(border=True):
        a, b = st.columns([4, 1.3], vertical_alignment="center")
        a.markdown(f"#### :material/{f.icono}: {p.titulo}")
        a.markdown(f"<span class='ix-lead'>{html.escape(f.resumen)}</span>", unsafe_allow_html=True)
        b.button("Abrir página", key=f"ir_pag_{p.url}", on_click=ir, args=(p.url,), icon=":material/open_in_new:",
                 type="primary", width="stretch")
        if f.preguntas:
            st.markdown("<div class='ix-sec'>Responde a</div>" + "".join(
                f"<span class='ix-tag'>{html.escape(q)}</span>" for q in f.preguntas), unsafe_allow_html=True)
        if f.pestanas:
            sueltas = [e for e in ents if not e.pestana]
            if sueltas:
                st.markdown("<div class='ix-sec'>Arriba de las pestañas</div>", unsafe_allow_html=True)
                for j, e in enumerate(sueltas):
                    _item(e, f"{p.url}_s_{j}")
            st.markdown(f"<div class='ix-sec'>Pestañas de la página · {len(f.pestanas)}</div>", unsafe_allow_html=True)
            for k, (nombre, resumen) in enumerate(f.pestanas):
                with st.container(border=True):
                    c1, c2 = st.columns([5, 1.3], vertical_alignment="center")
                    c1.markdown(f"<span class='ix-tab'>{html.escape(nombre)}</span><br>"
                                f"<small>{html.escape(resumen)}</small>", unsafe_allow_html=True)
                    c2.button("Abrir pestaña", key=f"ir_tab_{p.url}_{k}", on_click=ir, args=(p.url, nombre),
                              width="stretch")
                    for j, e in enumerate([e for e in ents if e.pestana == nombre]):
                        _item(e, f"{p.url}_{k}_{j}")
        elif ents:
            st.markdown(f"<div class='ix-sec'>Contenido de la página · {len(ents)}</div>", unsafe_allow_html=True)
            for j, e in enumerate(ents):
                _item(e, f"{p.url}_{j}")
        rel = [IX.PAGINAS[u] for u in p.relacionadas if u in IX.PAGINAS]
        if rel:
            st.markdown("<div class='ix-sec'>Relacionadas</div>", unsafe_allow_html=True)
            cols = st.columns(len(rel))
            for c, r in zip(cols, rel):
                c.button(r.titulo, key=f"ix_rel_{p.url}_{r.url}", on_click=_elegir_pagina, args=(r.url,),
                         icon=f":material/{IX.FICHAS[r.url].icono}:", width="stretch")


def _elegir_pagina(url: str) -> None:
    st.session_state["ix_pagina"] = url


def pagina() -> None:
    vista = vista_actual()
    st.markdown(CSS, unsafe_allow_html=True)
    visibles = IX.de_vista(vista)
    paginas = [p for p in IX.PAGINAS.values() if not p.url.endswith("indice") and (vista == "interna" or
                                                                                    p.vista == "atenea")]
    n_pest = sum(len(IX.FICHAS[p.url].pestanas) for p in paginas)
    st.markdown(f"""<div class='ix-hero'><h2>Índice del tablero</h2>
<p>Busca un dato o recorre las páginas: qué muestra cada una, sus pestañas y el requisito del contrato que cumple.</p>
<div class='ix-stats'><span class='ix-stat'><b>{len(paginas)}</b> páginas</span>
{f"<span class='ix-stat'><b>{n_pest}</b> pestañas</span>" if n_pest else ""}<span class='ix-stat'><b>{len(visibles)}</b> datos</span></div>
</div>""", unsafe_allow_html=True)
    q = st.text_input("Buscar", placeholder="Busca un dato: aprobados por día, retención, discapacidad, Anexo 5, 8.9…",
                      key="indice_q", icon=":material/search:", label_visibility="collapsed")
    if q.strip():
        lista = IX.buscar(q, vista)
        if not lista:
            st.info("Sin resultados. Prueba con otra palabra: «asistencia», «abandonos», «horas», «riesgo»…",
                    icon=":material/search_off:")
            return
        st.caption(f"{len(lista)} resultado(s) en {len({e.pagina for e in lista})} página(s). «Ir» abre la página "
                   "y la pestaña donde está.")
        grupos: dict[str, list[IX.Entrada]] = {}
        for e in lista[:80]:
            grupos.setdefault(e.pagina, []).append(e)
        for url, ents in grupos.items():
            p, f = IX.PAGINAS[url], IX.FICHAS[url]
            with st.container(border=True):
                etiqueta = (" · vista Atenea" if p.vista == "atenea" else " · vista interna") \
                    if vista == "interna" else ""
                st.markdown(f"<span class='ix-tab'>:material/{f.icono}: {html.escape(p.titulo)}</span>"
                            f"<small>{etiqueta}</small>", unsafe_allow_html=True)
                for j, e in enumerate(ents):
                    _item(e, f"q_{url}_{j}", q)
        return

    if vista == "interna":
        ver = st.segmented_control("Vista", ["Vista interna", "Vista Atenea"], default="Vista interna",
                                   key="ix_vista", label_visibility="collapsed") or "Vista interna"
        vista_lista = "interna" if ver == "Vista interna" else "atenea"
    else:
        vista_lista = "atenea"
    lista_p = _paginas_de(vista_lista)
    urls = [p.url for p in lista_p]
    if st.session_state.get("ix_pagina") not in urls:
        st.session_state["ix_pagina"] = urls[0]
    izq, der = st.columns([1, 2.6], gap="large")
    with izq:
        for seccion in (IX.S, IX.RC):
            st.markdown(f"<div class='ix-sec'>{seccion}</div>", unsafe_allow_html=True)
            for p in [p for p in lista_p if IX.FICHAS[p.url].seccion == seccion]:
                f = IX.FICHAS[p.url]
                n = sum(1 for e in IX.ENTRADAS if e.pagina == p.url)
                st.button(f"{p.titulo}  ·  {n}", key=f"ix_p_{p.url}", icon=f":material/{f.icono}:",
                          on_click=_elegir_pagina, args=(p.url,), width="stretch",
                          type="primary" if st.session_state["ix_pagina"] == p.url else "secondary")
    with der:
        _detalle(IX.PAGINAS[st.session_state["ix_pagina"]])
    tabla = pd.DataFrame([{"Vista": IX.PAGINAS[e.pagina].vista, "Página": IX.PAGINAS[e.pagina].titulo,
                           "Pestaña": e.pestana or "", "Dato": e.titulo, "Tipo": e.tipo, "Qué muestra": e.que,
                           "Requisito": e.requisito} for e in visibles])
    st.download_button("Descargar el índice completo (CSV)", tabla.to_csv(index=False).encode("utf-8-sig"),
                       "TCF10_indice_tablero.csv", "text/csv", icon=":material/download:", key="indice_dl")


def donde_esta() -> None:
    q = st.text_input("¿Qué dato buscas?", placeholder="Ej.: aprobados por día", key="asis_donde_q",
                      icon=":material/search:")
    if not q:
        st.caption("Escribe lo que buscas y te digo en qué página y pestaña está, con el enlace.")
        return
    lista = IX.buscar(q, vista_actual(), limite=12)
    if not lista:
        st.info("No encontré nada con esas palabras. Prueba con otra (p. ej. «retención», «asistencia», «abandonos»).",
                icon=":material/search_off:")
        return
    st.markdown(CSS, unsafe_allow_html=True)
    for k, e in enumerate(lista):
        _item(e, f"asis_{k}", q, donde=True, con_vista=vista_actual() == "interna")


def ver_tambien(url_actual: str) -> None:
    p = IX.PAGINAS.get(url_actual)
    if p is None or not p.relacionadas:
        return
    rel = [IX.PAGINAS[u] for u in p.relacionadas if u in IX.PAGINAS and IX.PAGINAS[u].vista == p.vista]
    if not rel:
        return
    cols = st.columns([0.8] + [1] * len(rel) + [max(0.1, 4 - len(rel))], vertical_alignment="center")
    cols[0].caption("Ver también:")
    for c, r in zip(cols[1:], rel):
        c.button(r.titulo, key=f"vt_{r.url}", on_click=ir, args=(r.url,), icon=":material/arrow_outward:",
                 type="tertiary")
