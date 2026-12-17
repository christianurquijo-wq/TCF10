import pandas as pd

from tcf10 import contacto as K
from tcf10.base_atenea import huella


def _ll():
    return K.preparar_llamadas(pd.DataFrame({
        "id": ["a", "b", "c", "d", "e"],
        "fecha": pd.to_datetime(["2026-11-01 10:00", "2026-11-02 11:00", "2026-11-03 09:00", "2026-11-04 08:00",
                                 "2026-11-05 08:00"]),
        "sistema": ["sis", "sis", "crm", "crm", "crm"], "direccion": "Saliente (el equipo llamó)",
        "estado": ["answered", "no-answer", "answered", "answered", "busy"], "duracion_s": [120, 0, 60, "30", None],
        "agente": ["Ana", "Ana", "Beto", "Beto", "Beto"], "id_sis": [1, 1, None, None, None],
        "lead_doc": [None, None, "1000000001", None, None], "lead_correo": [None, None, None, "LUZ@Mail.com", None],
        "lead_tel": [None, None, None, None, None], "tel_marcado": [None, None, None, None, "+57 300 111 2233"],
        "tel_origen": None, "lead_nombre": None, "lead_estado": None, "modulo": None}))


def _personas():
    return pd.DataFrame({"id_sis": [1, 2, 3, 4], "huella": huella(pd.Series(["111", "1000000001", "333", "444"])),
                         "correo": ["", "", "luz@mail.com", ""], "telefono": ["", "", "", "3001112233"]})


def _ms():
    filas = [
        ("2026-11-11 16:18", "whatsapp", "outbound", '"accepted"', "MMe27", 1, None, "¡Hola! bienvenida"),
        ("2026-11-11 16:37", "whatsapp", "inbound", None, "SM8e0", 1, None, "Hola buen día"),
        ("2026-11-12 17:05", "whatsapp-bot", "inbound", '{"sid":null}', None, 1, None, "No me han dado acceso"),
        ("2026-11-12 17:06", "whatsapp", "inbound", None, None, 1, None, "Gestión creada desde botflow (Flujo General)"),
        ("2026-11-12 17:07", "whatsapp", "outbound", '{"sid":"SMc95","status":"queued"}', None, None, 1,
         "Un gestor estara en contacto contigo!"),
        ("2026-11-20 15:27", "student_aid_chat", None, None, None, None, 1, "Buenas tardes Ana, necesito…"),
        ("2026-11-19 21:09", "student_aid_chat", None, None, None, 1, None, "Cargue mal un Feedback"),
        ("2026-11-26 12:02", "whatsapp", "outbound", '"accepted"', "MM4e9", 1, None, "¡Ey, equipo! Pilas"),
        ("2026-12-09 16:42", "whatsapp", "outbound", None, "SM57a", 1, None, "Buenas tardes Ana, ATENEA es quién…"),
        ("2026-12-09 16:53", "whatsapp", "outbound", None, "SM743", 2, None, "Gracias por tu pregunta."),
    ]
    df = pd.DataFrame(filas, columns=["fecha", "tipo", "sentido_dato", "respuesta_twilio", "twilio_id",
                                      "id_sis_emisor", "id_sis_receptor", "contenido"])
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["id"] = [f"m{k}" for k in range(len(df))]
    df["emisor"] = ["Part" if pd.notna(e) else ("Gestor Tcf10-19" if t == "student_aid_chat" else None)
                    for e, t in zip(df["id_sis_emisor"], df["tipo"])]
    df["receptor"] = ["Gestor Tcf10-19" if pd.notna(e) else "Part" for e in df["id_sis_emisor"]]
    df["rol_emisor"] = df["rol_receptor"] = None
    return K.preparar_mensajes(df, ids=[1, 2, 3, 4])


def test_asociar_crm_por_documento_correo_y_telefono():
    a = K.asociar_llamadas(_ll(), _personas())
    assert a["id_sis"].tolist() == [1, 1, 2, 3, 4]
    assert a["asociada_por"].tolist() == ["usuario SIS", "usuario SIS", "documento", "correo", "teléfono"]


def test_recuento_exitosas_por_duracion_y_mensajes():
    ll = K.asociar_llamadas(_ll(), _personas())
    pp = K.por_persona(ll, _ms(), [1, 2, 3, 4, 5]).set_index("id_sis")
    assert pp.loc[1, "llamadas"] == 2 and pp.loc[1, "exitosas"] == 1 and pp.loc[1, "segundos"] == 120
    assert (pp.loc[1, "msj_participante"], pp.loc[1, "msj_equipo"], pp.loc[1, "msj_plantilla"]) == (3, 2, 3)
    assert pp.loc[1, "mensajes"] == 8
    assert pp.loc[2, "msj_equipo"] == 1 and pp.loc[2, "contactada"]
    assert pp.loc[4, "exitosas"] == 0 and not pp.loc[5, "contactada"]
    t = K.totales(pp.reset_index())
    assert t["llamadas"] == 5 and t["exitosas"] == 3 and t["mensajes"] == 9 and t["contactadas"] == 3
    base = pd.DataFrame({"id_sis": [1, 2, 3, 4, 5], "cohorte": ["C1"] * 3 + ["C2"] * 2, "grupo": list("AABCC")})
    g = K.tabla_por(pp.reset_index(), base, ["cohorte", "grupo"])
    assert g.iloc[-1]["Cohorte"] == "Total" and g.iloc[-1]["Llamadas intentadas"] == 5
    assert g.iloc[-1]["Personas"] == 5 and g.iloc[-1]["% contactadas"] == 60.0


def test_sentido_con_los_casos_reales_del_605():
    c = _ms().set_index("contenido")["clase"]
    assert c["¡Hola! bienvenida"] == K.PLANTILLA and c["¡Ey, equipo! Pilas"] == K.PLANTILLA
    assert c["Hola buen día"] == K.DEL_PARTICIPANTE and c["No me han dado acceso"] == K.DEL_PARTICIPANTE
    assert c["Gestión creada desde botflow (Flujo General)"] == K.NOTA
    assert c["Un gestor estara en contacto contigo!"] == K.PLANTILLA
    assert c["Buenas tardes Ana, ATENEA es quién…"] == K.DEL_EQUIPO
    assert c["Buenas tardes Ana, necesito…"] == K.DEL_EQUIPO
    assert c["Cargue mal un Feedback"] == K.DEL_PARTICIPANTE


def test_llamada_reportada_varias_veces_cuenta_una():
    base = pd.Timestamp("2026-12-10 10:00:00")
    dur = [436.0, 671.2, 821.5, 932.5]
    ll = pd.DataFrame({"id": list("abcd"), "fecha": [base + pd.Timedelta(seconds=d) for d in dur],
                       "duracion_s": dur, "tel_marcado": "3000000001", "extension": "8132", "id_sis": 1})
    assert len(K.preparar_llamadas(ll)) == 1 and K.preparar_llamadas(ll)["duracion_s"].iloc[0] == 932.5
    otra = ll.assign(fecha=[base + pd.Timedelta(minutes=10 * k) for k in range(4)])
    assert len(K.preparar_llamadas(otra)) == 4


def test_id_1283_una_llamada_por_bridge_y_exitosa_desde_10_s():
    t0 = pd.Timestamp("2026-12-03 12:55:20")
    filas = [("46b31cf4", t0 + pd.Timedelta(seconds=120 * k + 100), 100 + 120 * k) for k in range(46)]
    filas += [("284e04ba", pd.Timestamp("2026-12-04 13:26:06"), 1.0)]
    filas += [("284e04ba", pd.Timestamp("2026-12-04 16:00") + pd.Timedelta(minutes=2 * k), 0.0) for k in range(60)]
    filas += [(f"b{k}", pd.Timestamp("2026-12-07 10:00") + pd.Timedelta(minutes=k), 0.0) for k in range(9)]
    filas += [("660f56cf", pd.Timestamp("2026-12-07 10:10") + pd.Timedelta(minutes=k), 0.0) for k in range(17)]
    ll = pd.DataFrame(filas, columns=["bridge", "fecha", "duracion_s"]).assign(
        id_sis=1283, tel_marcado="3000000002", extension="8128")
    p = K.preparar_llamadas(ll)
    assert len(p) == 12
    assert p["exitosa"].sum() == 1
    larga = p[p["bridge"] == "46b31cf4"].iloc[0]
    assert larga["duracion_s"] == 100 + 120 * 45 and larga["fecha"] == t0 + pd.Timedelta(seconds=100)


def test_bitacora_cronologica_mas_antiguo_arriba():
    ll = K.asociar_llamadas(_ll(), _personas())
    b = K.bitacora(ll, _ms(), 1)
    assert b["Fecha y hora"].is_monotonic_increasing
    assert b.iloc[0]["Canal"] == "Llamada" and b.iloc[0]["Resultado"].startswith("Exitosa")
    lados = dict(zip(b["Detalle"], b["lado"]))
    assert lados["Buenas tardes Ana, ATENEA es quién…"] == "equipo" and lados["Hola buen día"] == "participante"
    assert lados["Gestión creada desde botflow (Flujo General)"] == "nota"
    from tcf10 import contacto_ui
    html = contacto_ui.linea_de_tiempo(b.assign(Detalle=b["Detalle"].where(b["Canal"] == "Llamada", "<b>x</b>")))
    assert "bt-participante" in html and "bt-equipo" in html and "&lt;b&gt;x" in html


def test_utilidades():
    assert K.tel10("+57 (300) 111-2233") == "3001112233" and K.tel10("123") == ""
    assert K.duracion(3725) == "1 h 02 min" and K.duracion(200) == "3 min 20 s" and K.duracion(None) == "–"
    assert K.texto_mensaje("<p>Hola<br>mundo</p>") == "Hola\nmundo"
    cols = K.columnas_lead([("CONTACT_DATA_DOCUMENT_TYPE", "STRING"), ("CONTACT_DATA_DOCUMENT_NUMBER", "STRING"),
                            ("CONTACT_DATA_EMAIL", "STRING"), ("CONTACT_DATA_PHONE_COUNTRY_CODE", "STRING"),
                            ("CONTACT_DATA_PHONE", "STRING"), ("SALES_ADVISOR_DATA_EMAIL", "STRING")])
    assert cols == {"doc": "CONTACT_DATA_DOCUMENT_NUMBER", "correo": "CONTACT_DATA_EMAIL", "tel": "CONTACT_DATA_PHONE"}
    assert K.expr_fecha("x", "TIMESTAMP") == "x" and "TIMESTAMP_MILLIS" in K.expr_fecha("x", "INT64")


def test_estado_contacto():
    pp = pd.DataFrame({"exitosas": [1, 1, 0, 0], "msj_participante": [1, 0, 0, 0], "msj_equipo": [0, 0, 2, 0]})
    assert K.estado_contacto(pp).tolist() == ["Llamada y escritos", "Solo llamada", "Solo escritos", "Sin contacto"]


ENC_CORREOS = ["Fecha", "ID Gmail", "Message-ID", "ID hilo", "Tipo", "De (correo)", "De (nombre)", "Para", "CC", "CCO",
               "Asunto", "Etiquetas", "Responde a (Message-ID)", "Rebote: destinatario", "Rebote: tipo",
               "Rebote: motivo", "Correos externos", "Registrado"]


def _fila(fecha, gid, mid, tipo, de, para="", cco="", asunto="", resp="", rdest="", rtipo=""):
    return [fecha, gid, mid, "h", tipo, de, "", para, "", cco, asunto, "", resp, rdest, rtipo, "", "", ""]


def test_correo_llave_normaliza_gmail():
    assert K.correo_llave(" Ana.Perez+tc@GMAIL.com ") == "anaperez@gmail.com"
    assert K.correo_llave("a.b@googlemail.com") == "ab@gmail.com"
    assert K.correo_llave("A.B@hotmail.com") == "a.b@hotmail.com" and K.correo_llave("sin arroba") == ""


def test_correos_por_participante_clases_y_contactado():
    buzon = "contactotalentocapital@kuepa.com"
    hoja = [ENC_CORREOS,
            _fila(46350.5, "g1", "<m1>", "Recibido", "ana.perez@gmail.com", buzon, asunto="Duda"),
            _fila(46351.5, "g2", "<m2>", "Enviado", buzon, "anaperez@gmail.com", asunto="Re: Duda", resp="<m1>"),
            _fila(46352.5, "g3", "<m3>", "Enviado", buzon, "", "anaperez@gmail.com, beto@hotmail.com, x@y.co, z@w.co",
                  asunto="Recordatorio"),
            _fila(46352.6, "g4", "<m4>", "Rebote", "mailer-daemon@googlemail.com", buzon, rdest="beto@hotmail.com",
                  rtipo="Fallido"),
            _fila(46352.7, "g5", "<m5>", "Rebote", "mailer-daemon@googlemail.com", buzon, rdest="beto@hotmail.com",
                  rtipo="Demora"),
            _fila(46353.5, "g6", "<m6>", "Gestor", "gestor.tcf10_1@kuepa.edu.co", "carla@gmail.com",
                  asunto="Seguimiento"),
            _fila(46353.5, "g6", "<m6>", "Gestor", "gestor.tcf10_1@kuepa.edu.co", "carla@gmail.com")]
    co = K.leer_correos(hoja)
    assert len(co) == 6 and co["fecha"].iloc[0] == pd.Timestamp("2026-11-24 12:00")
    personas = pd.DataFrame({"id_sis": [1, 2, 3], "correo": ["Ana.Perez@gmail.com", "beto@hotmail.com", "carla@gmail.com"]})
    pc = K.correos_por_participante(co, personas)
    clases = pc.groupby("id_sis")["clase"].apply(sorted).to_dict()
    assert clases[1] == sorted([K.C_PARTICIPANTE, K.C_RESPUESTA, K.C_ENVIO])
    assert clases[2] == sorted([K.C_ENVIO, K.C_REBOTE])
    assert clases[3] == [K.C_ENVIO]
    pp = K.por_persona(_ll().iloc[0:0], _ms().iloc[0:0], [1, 2, 3], pc).set_index("id_sis")
    assert pp.loc[1, "contactada"] and not pp.loc[2, "contactada"] and not pp.loc[3, "contactada"]
    assert pp.loc[1, "correos"] == 3 and pp.loc[2, "correo_rebote"] == 1
    assert K.estado_contacto(pp.reset_index()).tolist() == ["Solo escritos", "Sin contacto", "Sin contacto"]
    b = K.bitacora(_ll().iloc[0:0], _ms().iloc[0:0], 1, pc)
    assert list(b["Canal"]) == ["Correo"] * 3 and b["Sentido"].iloc[0] == "Escribió el participante"
    t = K.tabla_por(pp.reset_index(), pd.DataFrame({"id_sis": [1, 2, 3], "cohorte": ["C1", "C1", "C2"]}), ["cohorte"])
    assert list(t["Correos"]) == [4, 1, 5]


def test_sin_correos_no_cambia_nada():
    pp = K.por_persona(_ll(), _ms(), [1, 2, 3, 4, 5])
    assert (pp["correos"] == 0).all() and (pp["correo_rebote"] == 0).all()
    assert K.correos_por_participante(pd.DataFrame(), pd.DataFrame({"id_sis": [1], "correo": ["a@b.co"]})).empty


def test_totales_correos_cuenta_correos_distintos():
    pc = pd.DataFrame({"id_sis": pd.array([1, 2, 3, 1, 2], dtype="Int64"), "fecha": pd.Timestamp("2026-12-01"),
                       "clase": [K.C_ENVIO, K.C_ENVIO, K.C_ENVIO, K.C_PARTICIPANTE, K.C_REBOTE],
                       "asunto": "", "quien": "", "message_id": ["<masivo>", "<masivo>", "<masivo>", "<p1>", "<r>"]})
    t = K.totales_correos(pc, [1, 2, 3])
    assert t == {"correos": 2, "de_participantes": 1, "respuestas": 0, "envios": 1, "entregas": 3, "con_rebote": 1}
    assert K.totales_correos(pc, [3])["correos"] == 1 and K.totales_correos(None, [1])["correos"] == 0
