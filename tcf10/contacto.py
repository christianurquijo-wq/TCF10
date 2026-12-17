from __future__ import annotations

import re

import pandas as pd

VERSION = "2026-12-16 llamadas por BRIDGE, exitosa >= 10 s"
SEGUNDOS_EXITOSA = 10

COLS_LLAMADAS = ["id", "fecha", "sistema", "direccion", "estado", "duracion_s", "exitosa", "agente", "id_sis",
                 "lead_doc", "lead_correo", "lead_tel", "tel_marcado", "tel_origen", "lead_nombre", "lead_estado",
                 "modulo"]
COLS_MENSAJES = ["id", "fecha", "tipo", "sentido_dato", "respuesta_twilio", "twilio_id", "contenido", "id_sis_emisor",
                 "id_sis_receptor", "emisor", "receptor", "rol_emisor", "rol_receptor"]
DEL_PARTICIPANTE, DEL_EQUIPO, PLANTILLA = "Del participante", "Respuesta del equipo", "Plantilla automática"
NOTA = "Nota del sistema"

C_PARTICIPANTE, C_RESPUESTA, C_ENVIO, C_REBOTE = ("Correo del participante", "Respuesta por correo",
                                                  "Envío por correo", "Correo rebotado")
COLS_CORREOS = ["id_sis", "fecha", "clase", "asunto", "quien", "message_id"]
_ENC_CORREOS = {"fecha": "Fecha", "id": "ID Gmail", "message_id": "Message-ID", "tipo": "Tipo", "de": "De (correo)",
                "para": "Para", "cc": "CC", "cco": "CCO", "asunto": "Asunto", "responde_a": "Responde a (Message-ID)",
                "rebote_dest": "Rebote: destinatario", "rebote_tipo": "Rebote: tipo"}


def tel10(v) -> str:
    d = re.sub(r"\D", "", str(v or ""))
    return d[-10:] if len(d) >= 7 else ""


def _correo(v) -> str:
    v = str(v or "").strip().lower()
    return v if "@" in v else ""


def asociar_llamadas(ll: pd.DataFrame, personas: pd.DataFrame) -> pd.DataFrame:
    from tcf10.base_atenea import huella
    out = ll.copy()
    out["id_sis"] = pd.to_numeric(out.get("id_sis"), errors="coerce").astype("Int64")
    out["asociada_por"] = out["id_sis"].map(lambda x: "usuario SIS" if pd.notna(x) else "")
    if personas is None or personas.empty:
        return out
    p = personas.copy()
    p["id_sis"] = pd.to_numeric(p["id_sis"], errors="coerce").astype("Int64")
    p = p[p["id_sis"].notna()]
    mapas = []
    if "huella" in p and "lead_doc" in out:
        m = p.dropna(subset=["huella"]).drop_duplicates("huella").set_index("huella")["id_sis"]
        mapas.append(("documento", huella(out["lead_doc"].astype("string").fillna("")).map(m)))
    if "correo" in p and "lead_correo" in out:
        m = p.assign(k=p["correo"].map(_correo)).query("k != ''").drop_duplicates("k").set_index("k")["id_sis"]
        mapas.append(("correo", out["lead_correo"].map(_correo).map(m)))
    if "telefono" in p:
        m = p.assign(k=p["telefono"].map(tel10)).query("k != ''").drop_duplicates("k").set_index("k")["id_sis"]
        for col in ("lead_tel", "tel_marcado", "tel_origen"):
            if col in out:
                mapas.append(("teléfono", out[col].map(tel10).map(m)))
    for nombre, serie in mapas:
        falta = out["id_sis"].isna() & serie.notna()
        out.loc[falta, "id_sis"] = pd.to_numeric(serie[falta], errors="coerce").astype("Int64")
        out.loc[falta, "asociada_por"] = nombre
    return out


def correo_llave(v) -> str:
    v = str(v or "").strip().lower()
    if "@" not in v:
        return ""
    usuario, dominio = v.rsplit("@", 1)
    if dominio in ("gmail.com", "googlemail.com"):
        usuario, dominio = usuario.split("+")[0].replace(".", ""), "gmail.com"
    return f"{usuario}@{dominio}"


def _fecha_hoja(v):
    try:
        n = float(str(v).replace(",", "."))
        return pd.Timestamp("1899-12-30") + pd.Timedelta(days=n) if 20000 < n < 80000 else pd.NaT
    except ValueError:
        return pd.to_datetime(v, errors="coerce", dayfirst=True)


def leer_correos(valores: list[list]) -> pd.DataFrame:
    if not valores:
        return pd.DataFrame(columns=list(_ENC_CORREOS))
    enc = [str(c).strip() for c in valores[0]]
    pos = {k: enc.index(v) for k, v in _ENC_CORREOS.items() if v in enc}
    filas = [{k: (r[i] if i < len(r) else "") for k, i in pos.items()} for r in valores[1:] if any(r)]
    df = pd.DataFrame(filas, columns=list(_ENC_CORREOS))
    df["fecha"] = df["fecha"].map(_fecha_hoja)
    return df.drop_duplicates("id") if df["id"].astype(str).ne("").any() else df


def _direcciones(*celdas) -> list[str]:
    return [x for c in celdas for x in (correo_llave(t) for t in re.split(r"[,;\s]+", str(c or ""))) if x]


def correos_por_participante(co: pd.DataFrame, personas: pd.DataFrame) -> pd.DataFrame:
    vacio = pd.DataFrame(columns=COLS_CORREOS)
    if co is None or co.empty or personas is None or "correo" not in personas:
        return vacio
    p = personas.assign(k=personas["correo"].map(correo_llave),
                        id_sis=pd.to_numeric(personas["id_sis"], errors="coerce"))
    mapa = p[(p["k"] != "") & p["id_sis"].notna() & (p["id_sis"] > 0)].drop_duplicates("k").set_index("k")["id_sis"]
    if mapa.empty:
        return vacio
    tipo = co["tipo"].astype(str).str.strip()
    autor = {}
    filas = []
    for r in co[tipo.eq("Recibido")].itertuples(index=False):
        i = mapa.get(correo_llave(r.de))
        if i is not None:
            filas.append((int(i), r.fecha, C_PARTICIPANTE, r.asunto, "Participante", r.message_id))
            if r.message_id:
                autor[str(r.message_id).strip()] = int(i)
    for r in co[tipo.isin(["Enviado", "Gestor"])].itertuples(index=False):
        dest = list(dict.fromkeys(_direcciones(r.para, r.cc, r.cco)))
        externos = [d for d in dest if not d.endswith(("kuepa.com", "kuepa.edu.co", "agenciaatenea.gov.co"))]
        resp = str(r.responde_a or "").strip()
        quien = "Buzón del proyecto" if r.tipo == "Enviado" else (r.de or "Gestor")
        for d in externos:
            i = mapa.get(d)
            if i is None:
                continue
            es_resp = bool(resp) and (autor.get(resp) == int(i) or len(externos) <= 3)
            filas.append((int(i), r.fecha, C_RESPUESTA if es_resp else C_ENVIO, r.asunto, quien, r.message_id))
    reb = co[tipo.eq("Rebote") & co["rebote_tipo"].astype(str).eq("Fallido")]
    for r in reb.itertuples(index=False):
        i = mapa.get(correo_llave(r.rebote_dest))
        if i is not None:
            filas.append((int(i), r.fecha, C_REBOTE, r.asunto, "Servidor de correo", r.message_id))
    out = pd.DataFrame(filas, columns=COLS_CORREOS)
    out["id_sis"] = out["id_sis"].astype("Int64")
    out["fecha"] = pd.to_datetime(out["fecha"], errors="coerce")
    return out.drop_duplicates(["id_sis", "clase", "message_id"]).reset_index(drop=True)


def preparar_llamadas(ll: pd.DataFrame, segundos_exitosa: float | None = None) -> pd.DataFrame:
    x = ll.copy()
    x["fecha"] = pd.to_datetime(x["fecha"], errors="coerce")
    x["duracion_s"] = pd.to_numeric(x["duracion_s"], errors="coerce").fillna(0).clip(lower=0)
    x = quitar_repetidas(x)
    umbral = SEGUNDOS_EXITOSA if segundos_exitosa is None else segundos_exitosa
    x["exitosa"] = x["duracion_s"] >= umbral
    return x


def quitar_repetidas(x: pd.DataFrame, tolerancia_s: int = 15) -> pd.DataFrame:
    if x.empty:
        return x
    x = x.copy()
    bridge = x["bridge"].astype("string").fillna("").str.strip() if "bridge" in x else pd.Series("", index=x.index)
    con = bridge.ne("")
    partes = []
    if con.any():
        b = x[con].assign(_b=bridge[con])
        primera = b.groupby("_b")["fecha"].min()
        b = b.sort_values("duracion_s").drop_duplicates("_b", keep="last")
        b["fecha"] = b["_b"].map(primera)
        partes.append(b.drop(columns="_b"))
    sin = x[~con]
    if len(sin) and "tel_marcado" in sin:
        s = sin.copy()
        s["_inicio"] = s["fecha"] - pd.to_timedelta(s["duracion_s"], unit="s")
        s["_llave"] = s["tel_marcado"].astype(str) + "|" + s.get("extension", pd.Series("", index=s.index)).astype(str)
        s = s.sort_values(["_llave", "_inicio"])
        nuevo = (s["_llave"] != s["_llave"].shift()) | (s["_inicio"].diff().dt.total_seconds().abs() > tolerancia_s)
        s["_llamada"] = nuevo.cumsum()
        s = s.sort_values("duracion_s").drop_duplicates("_llamada", keep="last")
        partes.append(s.drop(columns=["_inicio", "_llave", "_llamada"]))
    elif len(sin):
        partes.append(sin)
    return pd.concat(partes).sort_values("fecha").reset_index(drop=True)


def preparar_mensajes(ms: pd.DataFrame, ids=None) -> pd.DataFrame:
    x = ms.copy()
    x["fecha"] = pd.to_datetime(x["fecha"], errors="coerce")
    for c in ("id_sis_emisor", "id_sis_receptor"):
        x[c] = pd.to_numeric(x[c], errors="coerce").astype("Int64")
    part = set(int(i) for i in ids) if ids is not None else None
    en = (lambda s: s.isin(part).fillna(False)) if part is not None else (lambda s: s.notna())
    emisor_es = en(x["id_sis_emisor"])
    x["id_sis"] = x["id_sis_emisor"].where(emisor_es, x["id_sis_receptor"])
    x["contraparte"] = x["receptor"].where(emisor_es, x["emisor"])
    vacia = pd.Series(None, index=x.index, dtype="string")
    sentido = x.get("sentido_dato", vacia).astype("string").str.lower().fillna("")
    twilio = x.get("respuesta_twilio", vacia).astype("string").fillna("").str.strip()
    sid = x.get("twilio_id", vacia).astype("string").fillna("").str.strip()
    tipo = x.get("tipo", vacia).astype("string").str.lower().fillna("")
    clases = []
    for s, t, i, ty, e in zip(sentido, twilio, sid, tipo, emisor_es):
        if s == "inbound":
            clases.append(NOTA if ty == "whatsapp" and i in ("", "null") else DEL_PARTICIPANTE)
        elif s == "outbound":
            clases.append(PLANTILLA if t not in ("", "null") else DEL_EQUIPO)
        else:
            clases.append(DEL_PARTICIPANTE if e else DEL_EQUIPO)
    x["clase"] = clases
    return x


def por_persona(ll: pd.DataFrame, ms: pd.DataFrame, ids, co: pd.DataFrame | None = None) -> pd.DataFrame:
    ids = pd.Index(pd.to_numeric(pd.Series(list(ids)), errors="coerce").dropna().astype(int).unique(), name="id_sis")
    out = pd.DataFrame(index=ids)
    l = ll[ll["id_sis"].isin(ids)] if len(ll) else ll
    g = l.groupby("id_sis") if len(l) else None
    out["llamadas"] = g.size() if g is not None else 0
    out["exitosas"] = g["exitosa"].sum() if g is not None else 0
    out["segundos"] = g["duracion_s"].sum() if g is not None else 0
    m = ms[ms["id_sis"].isin(ids)] if len(ms) else ms
    for col, clase in (("msj_participante", DEL_PARTICIPANTE), ("msj_equipo", DEL_EQUIPO), ("msj_plantilla", PLANTILLA)):
        out[col] = m[m["clase"] == clase].groupby("id_sis").size() if len(m) else 0
    out = out.fillna(0)
    for c in ("llamadas", "exitosas", "msj_participante", "msj_equipo", "msj_plantilla"):
        out[c] = out[c].astype(int)
    out["mensajes"] = out["msj_participante"] + out["msj_equipo"] + out["msj_plantilla"]
    c = co[co["id_sis"].isin(ids)] if co is not None and len(co) else pd.DataFrame(columns=COLS_CORREOS)
    for col, clase in (("correo_participante", C_PARTICIPANTE), ("correo_respuesta", C_RESPUESTA),
                       ("correo_envio", C_ENVIO), ("correo_rebote", C_REBOTE)):
        out[col] = (c[c["clase"] == clase].groupby("id_sis").size().reindex(out.index).fillna(0).astype(int)
                    if len(c) else 0)
    out["correos"] = out["correo_participante"] + out["correo_respuesta"] + out["correo_envio"]
    fechas = []
    if len(l):
        fechas.append(l[l["exitosa"]].groupby("id_sis")["fecha"].max())
    if len(m):
        fechas.append(m[m["clase"].isin([DEL_PARTICIPANTE, DEL_EQUIPO])].groupby("id_sis")["fecha"].max())
    if len(c):
        fechas.append(c[c["clase"].isin([C_PARTICIPANTE, C_RESPUESTA])].groupby("id_sis")["fecha"].max())
    ult = pd.concat(fechas, axis=1).max(axis=1) if fechas else pd.Series(dtype="datetime64[ns]")
    out["contactada"] = ((out["exitosas"] > 0) | (out["msj_participante"] > 0) | (out["msj_equipo"] > 0)
                         | (out["correo_participante"] > 0) | (out["correo_respuesta"] > 0))
    out["ultimo_contacto"] = pd.to_datetime(ult.reindex(out.index), errors="coerce") if len(ult) else pd.NaT
    return out.reset_index()


def columnas_asistente(pp: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "id_sis": pp["id_sis"], "llamadas": pp["llamadas"], "llamadas_exitosas": pp["exitosas"],
        "minutos_llamada": (pp["segundos"] / 60).round(1), "msj_enviados": pp["msj_equipo"] + pp["msj_plantilla"],
        "msj_recibidos": pp["msj_participante"], "contactado": pp["contactada"], "sin_contacto": ~pp["contactada"],
        "con_llamada_exitosa": pp["exitosas"] > 0, "estado_contacto": estado_contacto(pp),
        "correos_recibidos": pp.get("correo_participante", 0),
        "correos_enviados": pp.get("correo_respuesta", 0) + pp.get("correo_envio", 0),
        "correo_rebotado": pp.get("correo_rebote", pd.Series(0, index=pp.index)) > 0,
        "ultimo_contacto": pp["ultimo_contacto"]})


ESTADOS_CONTACTO = ["Llamada y escritos", "Solo llamada", "Solo escritos", "Sin contacto"]


def estado_contacto(pp: pd.DataFrame) -> pd.Series:
    llam = pp["exitosas"] > 0
    esc = (pp["msj_participante"] + pp["msj_equipo"] + pp.get("correo_participante", 0)
           + pp.get("correo_respuesta", 0)) > 0
    return pd.Series([ESTADOS_CONTACTO[0] if a and b else ESTADOS_CONTACTO[1] if a else ESTADOS_CONTACTO[2] if b
                      else ESTADOS_CONTACTO[3] for a, b in zip(llam, esc)], index=pp.index)


def totales(pp: pd.DataFrame) -> dict:
    n = len(pp)
    lla, exi, seg = int(pp["llamadas"].sum()), int(pp["exitosas"].sum()), float(pp["segundos"].sum())
    return {"personas": n, "llamadas": lla, "exitosas": exi, "pct_exito": exi / lla if lla else None,
            "segundos": seg, "promedio_exitosa_s": seg / exi if exi else None,
            "mensajes": int(pp["mensajes"].sum()), "msj_participante": int(pp["msj_participante"].sum()),
            "msj_equipo": int(pp["msj_equipo"].sum()), "msj_plantilla": int(pp["msj_plantilla"].sum()),
            "correos": int(pp.get("correos", pd.Series(0)).sum()),
            "correo_participante": int(pp.get("correo_participante", pd.Series(0)).sum()),
            "correo_respuesta": int(pp.get("correo_respuesta", pd.Series(0)).sum()),
            "correo_envio": int(pp.get("correo_envio", pd.Series(0)).sum()),
            "con_rebote": int((pp.get("correo_rebote", pd.Series(0)) > 0).sum()),
            "con_correo": int((pp.get("correos", pd.Series(0)) > 0).sum()),
            "contactadas": int(pp["contactada"].sum()),
            "pct_contactadas": pp["contactada"].mean() if n else None,
            "con_llamada": int((pp["llamadas"] > 0).sum())}


def totales_correos(co: pd.DataFrame | None, ids) -> dict:
    vacio = {"correos": 0, "de_participantes": 0, "respuestas": 0, "envios": 0, "entregas": 0, "con_rebote": 0}
    if co is None or co.empty:
        return vacio
    ids = set(pd.to_numeric(pd.Series(list(ids)), errors="coerce").dropna().astype(int))
    c = co[co["id_sis"].isin(ids)]
    if c.empty:
        return vacio
    clave = c["message_id"].astype(str).where(c["message_id"].astype(str).str.strip().ne(""),
                                              c.index.astype(str))
    c = c.assign(_k=clave)
    utiles = c[c["clase"] != C_REBOTE]
    return {"correos": int(utiles["_k"].nunique()),
            "de_participantes": int(c.loc[c["clase"] == C_PARTICIPANTE, "_k"].nunique()),
            "respuestas": int(c.loc[c["clase"] == C_RESPUESTA, "_k"].nunique()),
            "envios": int(c.loc[c["clase"] == C_ENVIO, "_k"].nunique()),
            "entregas": int((c["clase"] == C_ENVIO).sum()),
            "con_rebote": int(c.loc[c["clase"] == C_REBOTE, "id_sis"].nunique())}


def tabla_por(pp: pd.DataFrame, base: pd.DataFrame, por: list[str], orden: list | None = None) -> pd.DataFrame:
    b = base[["id_sis"] + por].copy()
    b["id_sis"] = pd.to_numeric(b["id_sis"], errors="coerce")
    x = b.merge(pp, on="id_sis", how="left").fillna({"llamadas": 0, "exitosas": 0, "segundos": 0, "mensajes": 0,
                                                    "correos": 0, "contactada": False})
    if "correos" not in x:
        x["correos"] = 0
    for c in por:
        x[c] = x[c].fillna("Sin dato").astype(str)
    g = x.groupby(por, dropna=False)
    t = pd.DataFrame({
        "Personas": g.size(), "Contactadas": g["contactada"].sum().astype(int),
        "Llamadas intentadas": g["llamadas"].sum().astype(int), "Llamadas exitosas": g["exitosas"].sum().astype(int),
        "Minutos en llamada": (g["segundos"].sum() / 60).round(1), "Mensajes intercambiados": g["mensajes"].sum().astype(int),
        "Correos": g["correos"].sum().astype(int),
    }).reset_index()
    if orden:
        t["_o"] = t[por[0]].map({v: i for i, v in enumerate(orden)}).fillna(len(orden))
        t = t.sort_values(["_o"] + por[1:]).drop(columns="_o")
    t.insert(len(por) + 2, "% contactadas", (t["Contactadas"] / t["Personas"].where(t["Personas"] > 0) * 100).round(1))
    t.insert(len(por) + 5, "% exitosas", (t["Llamadas exitosas"] / t["Llamadas intentadas"].where(
        t["Llamadas intentadas"] > 0) * 100).round(1))
    tot = {por[0]: "Total", "Personas": int(t["Personas"].sum()), "Contactadas": int(t["Contactadas"].sum()),
           "Llamadas intentadas": int(t["Llamadas intentadas"].sum()), "Llamadas exitosas": int(t["Llamadas exitosas"].sum()),
           "Minutos en llamada": round(float(t["Minutos en llamada"].sum()), 1),
           "Mensajes intercambiados": int(t["Mensajes intercambiados"].sum()), "Correos": int(t["Correos"].sum())}
    tot["% contactadas"] = round(tot["Contactadas"] / tot["Personas"] * 100, 1) if tot["Personas"] else None
    tot["% exitosas"] = round(tot["Llamadas exitosas"] / tot["Llamadas intentadas"] * 100, 1) \
        if tot["Llamadas intentadas"] else None
    return pd.concat([t, pd.DataFrame([tot])], ignore_index=True).rename(columns={
        "cohorte": "Cohorte", "grupo": "Grupo", "nivel_estrategia": "Nivel de riesgo (7.9)",
        "tipo": "Tipo de discapacidad"})


def duracion(seg) -> str:
    if seg is None or pd.isna(seg):
        return "–"
    s = int(round(float(seg)))
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    if h:
        return f"{h} h {m:02d} min"
    return f"{m} min {s:02d} s" if m else f"{s} s"


def _quien_llamo(r) -> str:
    a = r.get("agente")
    if isinstance(a, str) and a.strip():
        return a.strip()
    e = r.get("extension")
    return f"Extensión {e}" if isinstance(e, str) and e.strip() else "–"


def bitacora(ll: pd.DataFrame, ms: pd.DataFrame, id_sis: int, co: pd.DataFrame | None = None) -> pd.DataFrame:
    i = int(id_sis)
    filas = []
    for _, r in (ll[ll["id_sis"].eq(i).fillna(False)].iterrows() if len(ll) else []):
        filas.append({"Fecha y hora": r["fecha"], "Canal": "Llamada", "lado": "llamada",
                      "Sentido": r.get("direccion") or "–",
                      "Resultado": ("Exitosa · " + duracion(r["duracion_s"])) if r["exitosa"] else
                                   ("No contestada" if not r["duracion_s"] else f"Muy corta · {duracion(r['duracion_s'])}"),
                      "Quién": _quien_llamo(r),
                      "Detalle": " · ".join(x for x in (
                          f"Sistema {str(r.get('sistema') or '').upper()}",
                          f"asociada por {r['asociada_por']}" if r.get("asociada_por") and r.get("asociada_por") != "usuario SIS" else "",
                          f"lead: {r['lead_estado']}" if isinstance(r.get("lead_estado"), str) and r.get("lead_estado") else "")
                          if x)})
    if len(ms):
        m = ms[ms["id_sis"].eq(i).fillna(False)]
        for _, r in m.iterrows():
            clase = r.get("clase")
            filas.append({"Fecha y hora": r["fecha"], "Canal": "Mensaje",
                          "lado": {DEL_PARTICIPANTE: "participante", DEL_EQUIPO: "equipo", PLANTILLA: "plantilla",
                                   NOTA: "nota"}.get(clase, "equipo"),
                          "Sentido": {DEL_PARTICIPANTE: "Escribió el participante", DEL_EQUIPO: "Respondió el equipo",
                                      PLANTILLA: "Plantilla automática", NOTA: "Nota del sistema"}.get(clase, "–"),
                          "Resultado": str(r.get("tipo") or "–"),
                          "Quién": "Participante" if clase == DEL_PARTICIPANTE else
                                   ("Sistema" if clase in (PLANTILLA, NOTA) else (r.get("contraparte") or "Equipo")),
                          "Detalle": str(r.get("contenido") or "")})
    if co is not None and len(co):
        lado = {C_PARTICIPANTE: "participante", C_RESPUESTA: "equipo", C_ENVIO: "plantilla", C_REBOTE: "nota"}
        sentido = {C_PARTICIPANTE: "Escribió el participante", C_RESPUESTA: "Respondió el equipo",
                   C_ENVIO: "Envío del equipo", C_REBOTE: "No se pudo entregar"}
        for _, r in co[co["id_sis"].eq(i).fillna(False)].iterrows():
            filas.append({"Fecha y hora": r["fecha"], "Canal": "Correo", "lado": lado.get(r["clase"], "equipo"),
                          "Sentido": sentido.get(r["clase"], "–"), "Resultado": "correo",
                          "Quién": r.get("quien") or "–", "Detalle": str(r.get("asunto") or "(sin asunto)")})
    t = pd.DataFrame(filas, columns=["Fecha y hora", "Canal", "lado", "Sentido", "Resultado", "Quién", "Detalle"])
    return t.sort_values("Fecha y hora", na_position="first", kind="stable").reset_index(drop=True)


def texto_mensaje(v) -> str:
    t = str(v or "")
    t = re.sub(r"<br\s*/?>|</p>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"[ \t]+", " ", t).strip()


_LEAD_DOC = re.compile(r"(DOCUMENT|IDENTIFICA|CEDULA|DNI)", re.I)
_LEAD_MAIL = re.compile(r"(EMAIL|CORREO)", re.I)
_LEAD_TEL = re.compile(r"(PHONE|MOBILE|CELL|TELEF|CELULAR)", re.I)


def columnas_lead(columnas: list[tuple[str, str]]) -> dict[str, str]:
    simples = [(n, t) for n, t in columnas if t.upper() in ("STRING", "INT64", "INTEGER", "NUMERIC", "FLOAT64")]
    malas = re.compile(r"(TYPE|TIPO|COUNTRY|CODE|PREFIX|VERIF|VALID|_ID$|STATUS|DATE|ADVISOR)", re.I)
    out = {}
    for clave, patron in (("doc", _LEAD_DOC), ("correo", _LEAD_MAIL), ("tel", _LEAD_TEL)):
        cands = [n for n, _ in simples if patron.search(n) and not malas.search(n.replace("NUMBER", ""))]
        cands.sort(key=lambda n: (not n.upper().startswith("CONTACT_DATA"), len(n)))
        if cands:
            out[clave] = cands[0]
    return out


SQL_LLAMADAS = """
WITH call_log AS (
  SELECT
    E400600._ID, E400600.CALLERENDPOINT, E400600.CALLEEENDPOINT, E400600.DURATION, E400600.CREATEDAT,
    E400600.SYSTEM, E400600.MODULE, E400600.CALLEEID, E400600.CALLERID, E400600.CALLSTATUS, E400600.BRIDGE,
    REGEXP_EXTRACT(COALESCE(E400600.CALLEEID, E400600.CALLERID), r'^[A-Za-z_]+-[^-]+-([0-9a-f]{{24}})') AS ENTITY_ID,
    REGEXP_CONTAINS(IFNULL(E400600.CALLEEID, ''), r'^[A-Za-z_]+-[^-]+-[0-9a-f]{{24}}') AS SALIENTE,
    {ts_llamada} AS TS
  FROM `{ds_llamadas}.EGE400600_call_log` E400600
  WHERE E400600._ID IS NOT NULL
    AND E400600.SLUG = @slug
)
SELECT
  call_log._ID                                   AS id,
  DATETIME(call_log.TS, 'America/Bogota')        AS fecha,
  LOWER(call_log.SYSTEM)                         AS sistema,
  IF(call_log.SALIENTE, 'Saliente (el equipo llamó)', 'Entrante (llamó el participante)') AS direccion,
  CAST(call_log.CALLSTATUS AS STRING)            AS estado,
  {dur_llamada}                                  AS duracion_s,
  COALESCE(
    NULLIF(TRIM(CONCAT(IFNULL(E200010.PROFILE_FIRST_NAME, ''), ' ', IFNULL(E200010.PROFILE_LAST_NAME, ''))), ''),
    NULLIF(TRIM(CONCAT(IFNULL(E200060.SALES_ADVISOR_DATA_FIRST_NAME, ''), ' ', IFNULL(E200060.SALES_ADVISOR_DATA_LAST_NAME, ''))), '')
  )                                              AS agente,
  CAST(IF(call_log.SALIENTE, call_log.CALLERENDPOINT, call_log.CALLEEENDPOINT) AS STRING) AS extension,
  SAFE_CAST(E100010.INCREMENTAL_USER_CODE AS INT64) AS id_sis,
  {lead_doc}                                     AS lead_doc,
  {lead_correo}                                  AS lead_correo,
  {lead_tel}                                     AS lead_tel,
  CAST(call_log.CALLEEENDPOINT AS STRING)        AS tel_marcado,
  CAST(call_log.CALLERENDPOINT AS STRING)        AS tel_origen,
  E200060.CONTACT_DATA_FULL_NAME                 AS lead_nombre,
  E200060.LEAD_STATUS_DATA_NAME                  AS lead_estado,
  CAST(call_log.MODULE AS STRING)                AS modulo,
  CAST(call_log.BRIDGE AS STRING)                AS bridge
FROM call_log
LEFT JOIN `{ds_crm}.ETD200060_lead` E200060
  ON call_log.SYSTEM = 'crm' AND E200060._ID = call_log.ENTITY_ID
LEFT JOIN `{ds_crm}.ETD200010_user` E200010
  ON E200010._ID = E200060.CONFIG_SALES_ADVISOR
LEFT JOIN `{ds_sis}.ETD100010_user` E100010
  ON call_log.SYSTEM = 'sis' AND E100010._ID = call_log.ENTITY_ID
WHERE DATE(call_log.TS, 'America/Bogota') <= @corte
"""

SQL_MENSAJES = """
WITH users AS (
  SELECT
    E100010._ID,
    TRIM(CONCAT(IFNULL(E100010.PROFILE_FIRST_NAME, ''), ' ', IFNULL(E100010.PROFILE_LAST_NAME, ''))) AS FULL_NAME,
    SAFE_CAST(E100010.INCREMENTAL_USER_CODE AS INT64) AS INCREMENTAL,
    STRING_AGG(DISTINCT E100005.NAME, ', ') AS ROLE_NAME
  FROM `{ds_sis}.ETD100010_user` E100010
  LEFT JOIN `{ds_sis}.ETD100011_roles` E100011 ON E100010._ID = E100011.__MODEL
  LEFT JOIN `{ds_sis}.ETD100005_role` E100005 ON E100005._ID = E100011.__ROLES
  GROUP BY 1, 2, 3
)
SELECT
  E101015._ID                                         AS id,
  DATETIME({ts_mensaje}, 'America/Bogota')           AS fecha,
  CAST(E101015.MESSAGE_TYPE AS STRING)                AS tipo,
  LOWER(CAST(E101015.DATA_TYPE AS STRING))            AS sentido_dato,
  CAST(E101015.DATA_WHATSAPP_TWILIO_RESPONSE AS STRING) AS respuesta_twilio,
  CAST(E101015.MESSAGE_TWILIO_ID AS STRING)           AS twilio_id,
  CAST(E101015.DATA_BODY AS STRING)                   AS contenido,
  sender_user.INCREMENTAL                             AS id_sis_emisor,
  receiver_user.INCREMENTAL                           AS id_sis_receptor,
  sender_user.FULL_NAME                               AS emisor,
  receiver_user.FULL_NAME                             AS receptor,
  sender_user.ROLE_NAME                               AS rol_emisor,
  receiver_user.ROLE_NAME                             AS rol_receptor
FROM `{ds_sis}.ETD101015_log_message` E101015
LEFT JOIN users receiver_user ON receiver_user._ID = E101015.RECEIVER
LEFT JOIN users sender_user   ON sender_user._ID = E101015.SENDER
WHERE E101015._ID IS NOT NULL
  AND E101015.DELETED IS NOT TRUE
  AND (receiver_user.INCREMENTAL IN UNNEST(@ids) OR sender_user.INCREMENTAL IN UNNEST(@ids))
  AND DATE({ts_mensaje}, 'America/Bogota') <= @corte
"""

SQL_COLUMNAS = """
SELECT column_name, data_type FROM `{ds}.INFORMATION_SCHEMA.COLUMNS`
WHERE table_name = @tabla
"""


def expr_fecha(col: str, tipo: str) -> str:
    t = (tipo or "").upper()
    if t == "TIMESTAMP":
        return col
    if t in ("DATETIME", "DATE"):
        return f"TIMESTAMP({col})"
    if t in ("INT64", "INTEGER", "NUMERIC", "FLOAT64"):
        return f"IF({col} > 100000000000, TIMESTAMP_MILLIS(CAST({col} AS INT64)), TIMESTAMP_SECONDS(CAST({col} AS INT64)))"
    return f"SAFE_CAST({col} AS TIMESTAMP)"


def expr_duracion(col: str, tipo: str) -> str:
    if (tipo or "").upper() == "STRING":
        return (f"COALESCE(SAFE_CAST({col} AS FLOAT64), "
                f"TIME_DIFF(SAFE.PARSE_TIME('%H:%M:%S', {col}), TIME '00:00:00', SECOND))")
    return f"SAFE_CAST({col} AS FLOAT64)"


def datasets() -> dict[str, str]:
    from tcf10 import ajustes
    sis = ajustes.valor("TCF10_SIS_DATASET_VISTAS") or ajustes.valor("TCF10_SIS_DATASET")
    proyecto = sis.split(".")[0] if "." in sis else ""

    def ds(var: str, defecto: str) -> str:
        v = ajustes.valor(var)
        if v:
            return v
        if not proyecto:
            raise ajustes.FaltaAjuste(f"Falta {var} (o TCF10_SIS_DATASET para deducir el proyecto).")
        return f"{proyecto}.{defecto}"

    return {"ds_llamadas": ds("TCF10_DS_LLAMADAS", "DSGE_MSC"), "ds_crm": ds("TCF10_DS_CRM", "DSTD_CRM"),
            "ds_sis": ds("TCF10_DS_SIS_CRUDO", "DSTD_SIS")}


def _correr(sql: str, params: list, nombre: str) -> pd.DataFrame:
    from google.cloud import bigquery
    from tcf10 import ajustes, data
    gb = float(ajustes.valor("TCF10_CONTACTO_MAX_GB") or 20)
    cfg = bigquery.QueryJobConfig(query_parameters=params, maximum_bytes_billed=int(gb * 1024 ** 3))
    try:
        return data._cliente_bq().query(sql, job_config=cfg).to_dataframe(create_bqstorage_client=False)
    except Exception as e:
        detalle = getattr(e, "message", None) or str(e)
        if "bytesbilledlimitexceeded" in detalle.lower().replace(" ", ""):
            pista = "La consulta pasaría el tope de bytes (TCF10_CONTACTO_MAX_GB); súbelo si el volumen lo justifica."
        else:
            pista = {403: "La cuenta de servicio no tiene permiso sobre las tablas de llamadas o mensajes "
                          "(necesita «BigQuery Data Viewer» en DSGE_MSC, DSTD_CRM y DSTD_SIS).",
                     404: "No se encontró la tabla o el dataset (TCF10_DS_LLAMADAS / TCF10_DS_CRM / TCF10_DS_SIS_CRUDO).",
                     400: "La consulta tiene un error (columna o tipo distinto al esperado)."}.get(
                getattr(e, "code", None), "Error al consultar BigQuery.")
        raise data.ErrorConfiguracion(f"{pista}\n\nConsulta: {nombre}\n\nDetalle: {detalle[:600]}") from e


def _columnas(ds: str, tabla: str) -> dict[str, str]:
    from google.cloud import bigquery
    c = _correr(SQL_COLUMNAS.format(ds=ds), [bigquery.ScalarQueryParameter("tabla", "STRING", tabla)],
                f"columnas de {tabla}")
    return dict(zip(c["column_name"].str.upper(), c["data_type"]))


def leer_llamadas(corte: pd.Timestamp) -> pd.DataFrame:
    from google.cloud import bigquery
    from tcf10 import ajustes
    ds = datasets()
    tipos = _columnas(ds["ds_llamadas"], "EGE400600_call_log")
    elegidas = columnas_lead(list(_columnas(ds["ds_crm"], "ETD200060_lead").items()))
    campo = lambda k: f"CAST(E200060.{elegidas[k]} AS STRING)" if k in elegidas else "CAST(NULL AS STRING)"
    sql = SQL_LLAMADAS.format(**ds, lead_doc=campo("doc"), lead_correo=campo("correo"), lead_tel=campo("tel"),
                              ts_llamada=expr_fecha("E400600.CREATEDAT", tipos.get("CREATEDAT", "")),
                              dur_llamada=expr_duracion("call_log.DURATION", tipos.get("DURATION", "")))
    slug = ajustes.valor("TCF10_SLUG_LLAMADAS") or "talento-capital-formacion-10"
    df = _correr(sql, [bigquery.ScalarQueryParameter("slug", "STRING", slug),
                       bigquery.ScalarQueryParameter("corte", "DATE", pd.Timestamp(corte).date())], "llamadas")
    df.attrs["columnas_lead"] = elegidas
    return df


def leer_mensajes(ids: tuple[int, ...], corte: pd.Timestamp) -> pd.DataFrame:
    from google.cloud import bigquery
    ds = datasets()
    tipos = _columnas(ds["ds_sis"], "ETD101015_log_message")
    sql = SQL_MENSAJES.format(**ds, ts_mensaje=expr_fecha("E101015.CREATED_AT", tipos.get("CREATED_AT", "")))
    df = _correr(sql, [bigquery.ArrayQueryParameter("ids", "INT64", [int(i) for i in ids]),
                       bigquery.ScalarQueryParameter("corte", "DATE", pd.Timestamp(corte).date())], "mensajes")
    df["contenido"] = df["contenido"].map(texto_mensaje)
    return df
