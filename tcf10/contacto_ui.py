from __future__ import annotations

import pandas as pd
import streamlit as st

from tcf10 import config as C
from tcf10 import contacto as K
from tcf10 import data, ui


def _datos(base_todos: pd.DataFrame, corte: pd.Timestamp):
    try:
        ll, ms, aviso = data.contacto(base_todos, corte)
    except data.ErrorConfiguracion as e:
        st.error(str(e), icon=":material/error:")
        return None
    co, aviso_co = data.correos(base_todos, corte)
    return ll, ms, co, " ".join(x for x in (aviso, aviso_co) if x)


POR_GRUPO = ("Por cohorte y grupo", ["cohorte", "grupo"], None)
POR_NIVEL = ("Por nivel de riesgo (Estrategia 7.9) · en formación con el grupo en curso", ["nivel_estrategia"],
             list(C.NIVELES_ESTRATEGIA))


def resumen(df: pd.DataFrame, base_todos: pd.DataFrame, corte: pd.Timestamp, atenea: bool, clave: str,
            tablas: list[tuple[str, list[str], list | None]] | None = None, descargar: bool = True,
            nota_personas: str = "formalizados") -> dict[str, pd.DataFrame]:
    r = _datos(base_todos, corte)
    if r is None:
        return {}
    ll, ms, co, aviso = r
    form = df[df["enrolado"]] if "enrolado" in df else df
    pp = K.por_persona(ll, ms, form["id_sis"], co)
    t = K.totales(pp)
    tc = K.totales_correos(co, form["id_sis"])
    tarjetas = [
        ("Llamadas intentadas", ui.num(t["llamadas"]), f"a {ui.num(t['con_llamada'])} participantes", "noche"),
        ("Llamadas exitosas", ui.num(t["exitosas"]), f"{ui.pct(t['pct_exito'])} de las intentadas", "azul"),
        ("Tiempo en llamada", K.duracion(t["segundos"]),
         f"promedio {K.duracion(t['promedio_exitosa_s'])} por llamada exitosa", "naranja"),
        ("Mensajes intercambiados", ui.num(t["mensajes"]),
         f"{ui.num(t['msj_participante'])} de participantes · {ui.num(t['msj_equipo'])} respuestas del equipo · "
         f"{ui.num(t['msj_plantilla'])} plantillas", "celeste"),
        ("Correos", ui.num(t["correos"]),
         f"{ui.num(t['correo_participante'])} de participantes · {ui.num(t['correo_respuesta'])} respuestas · "
         f"{ui.num(t['correo_envio'])} envíos · {ui.num(t['con_rebote'])} con rebote", "naranja"),
        ("Participantes contactados", ui.num(t["contactadas"]),
         f"{ui.pct(t['pct_contactadas'])} de {ui.num(t['personas'])} {nota_personas}", "noche"),
    ]
    if atenea:
        from vista_atenea import estilo
        cols = estilo.fila(len(tarjetas), f"cont_{clave}")
        for col, (et, v, nota, tono) in zip(cols, tarjetas):
            with col:
                estilo.kpi(et, v, nota, tono)
    else:
        colores = {"noche": ui.NOCHE, "azul": ui.AZUL, "naranja": ui.NARANJA, "celeste": ui.AZUL_PROFUNDO}
        cols = st.columns(len(tarjetas))
        for col, (et, v, nota, tono) in zip(cols, tarjetas):
            with col:
                ui.tarjeta(et, v, nota, colores[tono])
    st.caption("Todo el historial hasta el " + f"{pd.Timestamp(corte):%d/%m/%Y}" + " (incluye convocatoria y "
               "formalización). Exitosa = 10 s o más de conversación. Varios registros de la misma sesión de la central cuentan como una llamada. Contactado = al menos una llamada "
               "exitosa, un mensaje que no sea plantilla automática o un correo del participante o respuesta del "
               "equipo por correo. Los envíos masivos por correo se cuentan pero no hacen «contactado». «Correos» cuenta "
               "por participante: un envío a varios destinatarios suma 1 a cada uno (intento de contacto por persona); "
               "equivale a " + f"{ui.num(tc['correos'])} correos distintos del registro." + (f" {aviso}" if aviso else ""))

    tablas = tablas or [POR_NIVEL, POR_GRUPO]
    salida: dict[str, pd.DataFrame] = {}
    anchos = [1, 1.4] if len(tablas) == 2 else [1] * len(tablas)
    for col, (titulo, por, orden) in zip(st.columns(anchos, gap="large"), tablas):
        with col:
            negrita, _, resto = titulo.partition(" · ")
            st.markdown(f"**{negrita}**" + (f" · {resto}" if resto else ""))
            sub = form
            if por == ["nivel_estrategia"]:
                sub = form[form["nivel_estrategia"].notna()] if "nivel_estrategia" in form else form.iloc[0:0]
            if not len(sub) or any(c not in sub for c in por):
                st.caption("Nadie en formación con el grupo en curso con estos filtros." if por == ["nivel_estrategia"]
                           else "Sin personas con estos filtros.")
                continue
            t_ = K.tabla_por(pp, sub, por, orden)
            st.dataframe(t_, hide_index=True, width="stretch", height=360 if len(t_) > 9 else "auto",
                         column_config=_formato())
            salida[negrita] = t_
    if descargar and salida:
        _descarga(salida.get(POR_GRUPO[0], next(iter(salida.values()))), atenea, clave)
    if not atenea:
        st.divider()
        participantes(form, pp, clave)
    return salida


COLS_PARTICIPANTES = {
    "nombre_completo": "Nombre", "documento": "Documento", "id_sis": "ID SIS", "cohorte": "Cohorte",
    "grupo": "Grupo", "perfil": "Programa", "nivel": "Nivel", "franja": "Franja", "docente": "Docente",
    "gestor": "Gestor", "riesgo": "Estado", "nivel_estrategia": "Nivel de riesgo (7.9)",
    "llamadas": "Llamadas intentadas", "exitosas": "Llamadas exitosas", "minutos": "Minutos en llamada",
    "msj_enviados": "Mensajes enviados (Kuepa)", "msj_participante": "Mensajes recibidos (participante)",
    "msj_equipo": "De ellos: respuestas del equipo", "msj_plantilla": "De ellos: plantillas",
    "correo_participante": "Correos del participante", "correo_respuesta": "Respuestas por correo",
    "correo_envio": "Envíos por correo", "correo_rebotado": "Correo rebotado",
    "contactada": "Contactado", "ultimo_contacto": "Último contacto",
}


def participantes(form: pd.DataFrame, pp: pd.DataFrame, clave: str) -> None:
    st.markdown("#### Participantes · llamadas y mensajes")
    if ui.sensible_activo():
        ui.aviso_sensible()
        return
    from vista_atenea import comun
    t = comun.con_identidad(form.reset_index(drop=True))
    t["id_sis"] = pd.to_numeric(t["id_sis"], errors="coerce")
    t = t.merge(pp, on="id_sis", how="left")
    t["sin_sis"] = ~(t["id_sis"] > 0)
    t["id_sis"] = t["id_sis"].where(t["id_sis"] > 0)
    for c in ("llamadas", "exitosas", "msj_participante", "msj_equipo", "msj_plantilla", "correo_participante",
              "correo_respuesta", "correo_envio", "correo_rebote"):
        t[c] = t[c].fillna(0).astype(int) if c in t else 0
    t["correo_rebotado"] = t["correo_rebote"] > 0
    t["minutos"] = (t["segundos"].fillna(0) / 60).round(1)
    t["msj_enviados"] = t["msj_equipo"] + t["msj_plantilla"]
    t["contactada"] = t["contactada"].fillna(False).astype(bool)
    t["nombre_completo"] = t["nombre_completo"].fillna(ui.nombres(t))
    c1, c2 = st.columns([1.2, 2])
    ver = c1.segmented_control("Mostrar", ["Todos", "Sin contacto", "Contactados"], default="Todos",
                               key=f"cont_ver_{clave}") or "Todos"
    if ver == "Sin contacto":
        t = t[~t["contactada"]]
    elif ver == "Contactados":
        t = t[t["contactada"]]
    c2.caption("Enviados = respuestas del equipo + plantillas automáticas. Recibidos = escritos por el participante. "
               "Primero quienes no han sido contactados y tienen nivel de riesgo alto.")
    orden = {n: i for i, n in enumerate(C.NIVELES_ESTRATEGIA)}
    t["_o"] = t.get("nivel_estrategia", pd.Series(index=t.index)).map(orden).fillna(9)
    t = t.sort_values(["contactada", "_o", "llamadas", "nombre_completo"])
    cols = [c for c in COLS_PARTICIPANTES if c in t]
    vista = t[cols].rename(columns=COLS_PARTICIPANTES).reset_index(drop=True)
    sin_sis = int(t["sin_sis"].sum())
    st.caption(f"{ui.num(len(vista))} participantes · {ui.num(int(t['contactada'].sum()))} contactados"
               + (f" · {ui.num(sin_sis)} sin usuario en el SIS (ID SIS vacío: no tienen llamadas ni mensajes "
                  f"asociados)" if sin_sis else ""))
    st.dataframe(vista, hide_index=True, width="stretch", height=460, column_config={
        "ID SIS": st.column_config.NumberColumn(format="%d"),
        "Minutos en llamada": st.column_config.NumberColumn(format="%.1f"),
        "Contactado": st.column_config.CheckboxColumn(),
        "Correo rebotado": st.column_config.CheckboxColumn(),
        "Último contacto": st.column_config.DatetimeColumn(format="DD/MM/YYYY HH:mm")})
    st.download_button("Descargar CSV (participantes)", vista.to_csv(index=False).encode("utf-8-sig"),
                       "tcf10_contacto_participantes.csv", "text/csv", icon=":material/download:",
                       key=f"dl_cont_part_{clave}")


def _formato() -> dict:
    return {"% contactadas": st.column_config.NumberColumn(format="%.1f %%"),
            "% exitosas": st.column_config.NumberColumn(format="%.1f %%"),
            "Minutos en llamada": st.column_config.NumberColumn(format="%.1f")}


def _descarga(t: pd.DataFrame, atenea: bool, clave: str) -> None:
    if atenea:
        from vista_atenea import seguridad
        seguridad.boton_descarga("Descargar Excel (por cohorte y grupo)", t, "TCF10_contacto_por_grupo.xlsx",
                                 "Contacto", titulo="TCF10 · Contacto con los participantes", clave=f"dl_cont_{clave}")
    else:
        st.download_button("Descargar CSV (por cohorte y grupo)", t.to_csv(index=False).encode("utf-8-sig"),
                           "tcf10_contacto_por_grupo.csv", "text/csv", icon=":material/download:",
                           key=f"dl_cont_{clave}")


def bitacora(df: pd.DataFrame, base_todos: pd.DataFrame, corte: pd.Timestamp, clave: str,
             id_sis: int | None = None) -> None:
    r = _datos(base_todos, corte)
    if r is None:
        return
    ll, ms, co, _ = r
    if id_sis is None:
        p = df[pd.to_numeric(df["id_sis"], errors="coerce") > 0].copy()
        if p.empty:
            st.info("No hay participantes con estos filtros.", icon=":material/filter_alt_off:")
            return
        pp = K.por_persona(ll, ms, p["id_sis"], co).set_index("id_sis")
        p["persona"] = ui.nombres(p)
        p["_n"] = p["id_sis"].astype(int).map(pp["llamadas"] + pp["mensajes"] + pp["correos"] + pp["correo_rebote"]
                                              ).fillna(0).astype(int)
        p = p.sort_values("persona")
        etiquetas = {int(i): f"{n} · ID {int(i)} · {g or 'sin grupo'} · {k} registro(s)"
                     for i, n, g, k in zip(p["id_sis"], p["persona"], p["grupo"], p["_n"])}
        id_sis = st.selectbox("Participante (escribe el nombre o el ID SIS)", list(etiquetas),
                              format_func=etiquetas.get, index=None, placeholder="Busca a una persona…",
                              key=f"bit_{clave}")
        if id_sis is None:
            st.caption("Elige una persona para ver sus llamadas y mensajes en orden cronológico.")
            return
    b = K.bitacora(ll, ms, int(id_sis), co)
    uno = K.por_persona(ll, ms, [int(id_sis)], co).iloc[0]
    st.markdown(f"**{ui.num(uno['llamadas'])} llamadas** ({ui.num(uno['exitosas'])} exitosas, "
                f"{K.duracion(uno['segundos'])} en llamada) · **{ui.num(uno['mensajes'])} mensajes** "
                f"({ui.num(uno['msj_participante'])} del participante, {ui.num(uno['msj_equipo'])} respuestas del "
                f"equipo, {ui.num(uno['msj_plantilla'])} plantillas) · **{ui.num(uno['correos'])} correos** "
                f"({ui.num(uno['correo_participante'])} del participante, {ui.num(uno['correo_respuesta'])} respuestas, "
                f"{ui.num(uno['correo_envio'])} envíos" + (f", {ui.num(uno['correo_rebote'])} rebotados" if
                                                           uno["correo_rebote"] else "") + ")")
    if b.empty:
        st.info("Sin llamadas, mensajes ni correos registrados hasta la fecha de corte.", icon=":material/call_end:")
        return
    todos_canales = ["Llamada", "Mensaje", "Correo"]
    canales = st.pills("Ver", todos_canales, selection_mode="multi", default=todos_canales, key=f"bit_canal_{clave}")
    b = b[b["Canal"].isin(canales or todos_canales)]
    st.markdown(linea_de_tiempo(b), unsafe_allow_html=True)
    st.download_button("Descargar bitácora (CSV)", b.drop(columns=["lado"]).to_csv(index=False).encode("utf-8-sig"),
                       f"tcf10_bitacora_{int(id_sis)}_{pd.Timestamp(corte):%Y%m%d}.csv", "text/csv",
                       icon=":material/download:", key=f"bit_dl_{clave}")
    st.caption("Más antiguo arriba. A la izquierda lo que escribió el participante; a la derecha lo que salió de Kuepa "
               "(respuestas del equipo y plantillas automáticas). Información confidencial de uso interno.")


CSS_LINEA = f"""<style>
.bt {{ display:flex; flex-direction:column; gap:6px; margin:8px 0 14px 0; }}
.bt-dia {{ align-self:center; background:{ui.CELESTE}; color:{ui.NOCHE}; font-weight:600; font-size:.8rem;
          padding:2px 12px; border-radius:999px; margin:10px 0 4px 0; }}
.bt-m {{ max-width:78%; padding:8px 12px; border-radius:12px; font-size:.9rem; line-height:1.35;
        white-space:pre-wrap; overflow-wrap:anywhere; box-shadow:0 1px 2px rgba(20,20,57,.12); }}
.bt-m .bt-h {{ display:block; font-size:.72rem; opacity:.75; margin-bottom:3px; white-space:normal; }}
.bt-participante {{ align-self:flex-start; background:#FFFFFF; border:1px solid #D6DEEA; color:{ui.NOCHE};
                   border-top-left-radius:2px; }}
.bt-equipo {{ align-self:flex-end; background:{ui.AZUL}; color:#FFFFFF; border-top-right-radius:2px; }}
.bt-plantilla {{ align-self:flex-end; background:#E9EDF3; color:{ui.NOCHE}; border:1px dashed #9AA6BD;
                border-top-right-radius:2px; }}
.bt-nota {{ align-self:center; background:transparent; color:#5A6280; font-style:italic; font-size:.8rem;
           box-shadow:none; padding:2px 8px; }}
.bt-llamada {{ align-self:center; background:#FFF4EC; color:{ui.NOCHE}; border:1px solid {ui.NARANJA};
              text-align:center; }}
</style>"""


def linea_de_tiempo(b: pd.DataFrame) -> str:
    import html
    partes, dia = [CSS_LINEA, "<div class='bt'>"], None
    for _, r in b.iterrows():
        f = pd.Timestamp(r["Fecha y hora"]) if pd.notna(r["Fecha y hora"]) else None
        d = f"{f:%d/%m/%Y}" if f is not None else "Sin fecha"
        if d != dia:
            partes.append(f"<div class='bt-dia'>{d}</div>")
            dia = d
        hora = f"{f:%H:%M}" if f is not None else ""
        lado = r["lado"]
        if r.get("Canal") == "Correo":
            cab = f"✉️ {hora} · {html.escape(str(r['Sentido']))} · {html.escape(str(r['Quién']))}"
            if lado == "nota":
                partes.append(f"<div class='bt-m bt-nota'>✉️ {hora} · Correo no entregado: "
                              f"{html.escape(str(r['Detalle']))}</div>")
                continue
            partes.append(f"<div class='bt-m bt-{lado}'><span class='bt-h'>{cab}</span>"
                          f"Asunto: {html.escape(str(r['Detalle']))}</div>")
            continue
        if lado == "llamada":
            cab = f"📞 {hora} · Llamada {html.escape(str(r['Sentido']).split(' (')[0].lower())} · {html.escape(str(r['Quién']))}"
            cuerpo = f"<b>{html.escape(str(r['Resultado']))}</b>"
            if r["Detalle"]:
                cuerpo += f"<br><span style='font-size:.75rem;opacity:.75'>{html.escape(str(r['Detalle']))}</span>"
        elif lado == "nota":
            partes.append(f"<div class='bt-m bt-nota'>{hora} · {html.escape(str(r['Detalle']))}</div>")
            continue
        else:
            quien = {"participante": "Participante", "plantilla": "Plantilla automática"}.get(lado, str(r["Quién"]))
            cab = f"{hora} · {html.escape(quien)} · {html.escape(str(r['Resultado']))}"
            cuerpo = html.escape(str(r["Detalle"] or "(sin texto)"))
        partes.append(f"<div class='bt-m bt-{lado}'><span class='bt-h'>{cab}</span>{cuerpo}</div>")
    partes.append("</div>")
    return "".join(partes)
