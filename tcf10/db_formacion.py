from __future__ import annotations

import unicodedata

import pandas as pd

from tcf10 import config as C

PESTANA_CONTROL = "Control actualización"
PESTANA_ICP = "Control ICP"
COLUMNA_OPERADOR = "ESTADO_ESTUDIANTE_OPERADOR"
SOPORTE_ICP = {"semana_plan": "Semana del plan", "semana_exigida": "Se exigen semanas 1 a",
               "horas_base_acum": "Horas base acumuladas", "linea_base": "% esperado", "pct_real": "% real"}
PREFIJO_VIEJO = "ICP · "
COLUMNAS = {
    "documento": "NUMERO_DOCUMENTO",
    "grupo": "GRUPO DE FORMACIÓN",
    "inicio": "FECHA_INICIO_FORMACIÓN",
    "fin": "FECHA_FIN_FORMACIÓN",
    "sinc": "SÍNCRONO (35%)",
    "asinc": "ASÍNCRONO (65%)",
    "pct": "PORCENTAJE_AVANCE_FORMACIÓN",
}
ESCRIBE = ["grupo", "inicio", "fin", "sinc", "asinc", "pct"]
COLUMNAS_ESTADO = {"icp": "ICP", "estado": "ESTADO_ESTUDIANTE"}
ESTADO_DB = {C.RIESGO_BAJO: "En Riesgo Deserción Bajo", C.RIESGO_ALTO: "En Riesgo Deserción Alto"}
NO_APLICA = "N.A."
DECIMALES_PCT_DEFECTO = 4
OPCIONES_DECIMALES = list(range(0, 7))


def decimales_icp(elegidos: int | None = None) -> int:
    if elegidos is not None:
        return max(0, min(6, int(elegidos)))
    try:
        from tcf10 import validacion
        v = validacion.leer_config().get("icp_decimales")
        if v is not None:
            return max(0, min(6, int(v)))
    except Exception:
        pass
    try:
        from tcf10 import ajustes
        v = ajustes.valor("TCF10_ICP_DECIMALES")
        if v:
            return max(0, min(6, int(v)))
    except Exception:
        pass
    return DECIMALES_PCT_DEFECTO
COLUMNAS_ABANDONO = {
    "ab_fecha": "FECHA ABANDONO FORMACIÓN",
    "ab_razon": "RAZÓN DEL ABANDONO",
    "ab_enlace": "LINK REPOSITORIO EVIDENCIA ABANDONO FORMACIÓN",
}


def _vacio(v) -> bool:
    if v is None:
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def _texto(v) -> str:
    return "" if _vacio(v) else str(v).strip()


def _numero(v, dec: int) -> float:
    return 0 if _vacio(v) else round(float(v), dec)


def _icp_hoja(v) -> float | None:
    t = str(v if v is not None else "").strip().replace("\u00a0", "").replace(" ", "")
    if not t or t.startswith(("#", "=")):
        return None
    pct = t.endswith("%")
    t = t.rstrip("%")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        x = float(t)
    except ValueError:
        return None
    return round(x / 100 if pct else x, 4)


def _json(v):
    if _vacio(v):
        return ""
    if hasattr(v, "item"):
        v = v.item()
    return v


def _plano(t) -> str:
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t or "")) if not unicodedata.combining(c))
    return "".join(t.upper().split())


def ids_archivos() -> list[str]:
    from tcf10 import ajustes
    return ajustes.lista("DB_FORMACION_IDS", obligatorio=True)


TOLERANCIA_COHORTE_DIAS = 6


def completar_fechas(inicio: pd.Series, fin: pd.Series, id_sis: pd.Series, coh_ini: pd.Series, coh_fin: pd.Series,
                     candidatos: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series]:
    ini, fi = pd.to_datetime(inicio, errors="coerce").copy(), pd.to_datetime(fin, errors="coerce").copy()
    origen = pd.Series("", index=ini.index, dtype=object)
    vacia = ini.isna() | fi.isna()
    if not vacia.any():
        return ini, fi, origen
    cand = {}
    if candidatos is not None and len(candidatos):
        c = candidatos.copy()
        c["id_sis"] = pd.to_numeric(c["id_sis"], errors="coerce")
        for k, g in c.dropna(subset=["id_sis"]).groupby("id_sis"):
            cand[int(k)] = g
    tol = pd.Timedelta(days=TOLERANCIA_COHORTE_DIAS)
    ci, cf = pd.to_datetime(coh_ini, errors="coerce"), pd.to_datetime(coh_fin, errors="coerce")
    for i in ini.index[vacia]:
        nuevo = None
        k = id_sis.get(i)
        g = cand.get(int(k)) if pd.notna(k) else None
        if g is not None and pd.notna(ci.get(i)):
            g = g.assign(d_ini=(pd.to_datetime(g["inicio"]) - ci[i]).abs(),
                         d_fin=(pd.to_datetime(g["fin"]) - cf[i]).abs() if pd.notna(cf.get(i)) else pd.Timedelta(0))
            g = g[g["d_ini"] <= tol].sort_values(["d_ini", "d_fin"], na_position="last")
            if len(g):
                nuevo = (g["inicio"].iloc[0], g["fin"].iloc[0], "Grupo eliminado")
        if nuevo is None and (pd.notna(ci.get(i)) or pd.notna(cf.get(i))):
            nuevo = (ci.get(i), cf.get(i), "Cohorte")
        if nuevo is not None:
            ini[i], fi[i], origen[i] = pd.Timestamp(nuevo[0]) if pd.notna(nuevo[0]) else pd.NaT, \
                pd.Timestamp(nuevo[1]) if pd.notna(nuevo[1]) else pd.NaT, nuevo[2]
    return ini, fi, origen


def datos_app(hoy: pd.Timestamp | None = None, al_corte: bool = False,
              desde: pd.Timestamp | None = None) -> pd.DataFrame:
    from tcf10 import data, metrics
    from tcf10.ui import hoy_real
    hoy = hoy or hoy_real()
    benef, avance, cohortes, _ = data.cargar(hoy if al_corte else None, desde=desde if al_corte else None)
    df = metrics.preparar(benef, avance, cohortes, hoy)
    if "huella" not in df:
        raise RuntimeError("La app está en modo demostración o sin la base de Formalización: no hay documentos para "
                           "cruzar. Revisa [tcf10] sheet_id y [gcp_service_account] en los Secrets.")
    out = pd.DataFrame({
        "huella": df["huella"],
        "grupo": df["grupo"].where(df["grupo"].astype(str).ne("Sin dato"), None),
        "inicio": pd.to_datetime(df.get("fi_grupo"), errors="coerce"),
        "fin": pd.to_datetime(df.get("ff_grupo"), errors="coerce"),
        "sinc": df["horas_sinc_val"].astype(float),
        "asinc": df["horas_asinc_val"].astype(float),
        "en_sis": df.get("en_sis", pd.Series(True, index=df.index)).astype(bool),
        "id_sis": pd.to_numeric(df.get("id_sis"), errors="coerce"),
    })
    try:
        candidatos = data.fechas_grupo_eliminado()
    except Exception:
        candidatos = None
    out["inicio"], out["fin"], out["origen_fechas"] = completar_fechas(
        out["inicio"], out["fin"], out["id_sis"], df.get("fecha_inicio"), df.get("fecha_fin"), candidatos)
    out["pct"] = ((out["sinc"] + out["asinc"]) / C.HORAS_TOTALES).clip(0, 1)
    out["icp"] = pd.to_numeric(df["icp"], errors="coerce") if "icp" in df else float("nan")
    for c in ("cohorte_n", "semana_plan", "semana_exigida", "horas_base_acum", "linea_base", "pct_real"):
        out[c] = df[c].values if c in df else None
    out["estado_db"] = df["riesgo"].astype(object) if "riesgo" in df else None
    from tcf10 import seguimiento
    seg, aviso = data._seguimiento() if data.modo() == "completo" else (pd.DataFrame(), "")
    ab = seguimiento.abandonos(seg, hoy if al_corte else None)
    out = out.dropna(subset=["huella"]).drop_duplicates("huella").set_index("huella")
    out.attrs["abandonos"] = abandonos_por_huella(ab, df)
    out.attrs["aviso_abandonos"] = aviso
    a = out.attrs["abandonos"]
    out["ab_fecha"] = pd.to_datetime(pd.Series([a.at[h, "ab_fecha"] if h in a.index else pd.NaT for h in out.index],
                                               index=out.index), errors="coerce")
    out["ab_razon"] = [a.at[h, "ab_razon"] if h in a.index else None for h in out.index]
    out["ab_enlaces"] = [a.at[h, "ab_enlaces"] if h in a.index else [] for h in out.index]
    if al_corte:
        confirmado = out["ab_fecha"].notna() & out["estado_db"].ne(C.APROBADO)
        out.loc[confirmado, "estado_db"] = C.ABANDONO
    return out


def abandonos_por_huella(ab: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    from tcf10.base_atenea import huella
    cols = ["ab_fecha", "ab_razon", "ab_enlaces", "id_sis"]
    if ab is None or ab.empty:
        return pd.DataFrame(columns=cols).rename_axis("huella")
    por_id = {}
    if "id_sis" in base and "huella" in base:
        por_id = {int(i): h for i, h in zip(pd.to_numeric(base["id_sis"], errors="coerce"), base["huella"])
                  if pd.notna(i) and int(i) > 0 and isinstance(h, str)}
    doc = ab["documento"].fillna("").astype(str) if "documento" in ab else pd.Series("", index=ab.index)
    h_doc = huella(doc.where(doc.str.len() > 0))
    claves = [hd if isinstance(hd, str) else por_id.get(int(i)) if pd.notna(i) else None
              for hd, i in zip(h_doc, ab["id_sis"])]
    out = ab.assign(huella=claves).dropna(subset=["huella"]).drop_duplicates("huella", keep="last")
    return out.set_index("huella")[cols]


def semana_cohorte(inicios: pd.Series, hoy: pd.Timestamp) -> int:
    s = pd.to_datetime(inicios, errors="coerce").dropna().dt.normalize()
    if s.empty:
        return 1
    inicio = s.mode().iloc[0]
    dias = (pd.Timestamp(hoy).normalize() - inicio).days
    return int(min(C.SEMANAS_PLAN, max(1, dias // 7 + 1)))


def _fila_titulos(valores: list[list[str]]) -> int:
    for i, fila in enumerate(valores[:20]):
        if _plano(COLUMNAS["documento"]) in {_plano(c) for c in fila}:
            return i
    raise ValueError("No encontré la fila de títulos (columna NUMERO_DOCUMENTO).")


def hoja_seguimiento(libro):
    ws = next((w for w in libro.worksheets() if _plano(w.title).startswith(_plano("Seg.Formación"))), None)
    if ws is None:
        raise ValueError(f"{libro.title}: no tiene una pestaña «Seg.Formación…».")
    return ws


def documentos(ws) -> pd.Series:
    from tcf10.base_atenea import huella
    valores = ws.get_all_values()
    t = _fila_titulos(valores)
    j = {_plano(c): k for k, c in enumerate(valores[t])}[_plano(COLUMNAS["documento"])]
    docs = pd.Series([f[j] for f in valores[t + 1:] if j < len(f) and str(f[j]).strip()])
    return huella(docs).dropna()


def actualizar_libro(gc, sheet_id: str, app: pd.DataFrame, hoy: pd.Timestamp, log=print,
                     decimales: int | None = None) -> dict:
    libro = gc.open_by_key(sheet_id)
    ws = hoja_seguimiento(libro)
    quitar_columnas_viejas(ws)
    res = escribir_seguimiento(ws, app, hoy, decimales=decimales)
    sin_cruce = res.pop("_sin_cruce")
    enlazar(ws, res.pop("_enlaces"))
    _control(libro, sin_cruce, hoy)
    control_icp(libro, res.pop("_icp"), hoy)
    from tcf10 import validacion as V
    problemas, generales = res.pop("_validacion", []), res.pop("_generales", [])
    V.registrar([V.entrada("Base", sheet_id, libro.title, problemas, personas=res["personas"],
                           generales=generales)], log=log)
    res = {"archivo": libro.title, **res, "revisar": len(problemas) + len(generales),
           "resumen_validacion": V.resumen(problemas), "url": f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit"}
    if res["revisar"]:
        log(f"  REVISAR {libro.title}: {V.resumen(problemas)}" + (f" · {' '.join(generales)}" if generales else ""))
    log(f"{res['archivo']} · {res['pestana']}: {res['personas']} personas, {res['sin_cruce']} sin cruce, "
        f"{res['abandonos']} abandonos, semana {res['semana']}")
    for a in res["avisos"]:
        log(f"  AVISO {a}")
    return res


def escribir_seguimiento(ws, app: pd.DataFrame, hoy: pd.Timestamp,
                         fin_semana8: pd.Timestamp | None = None, decimales: int | None = None) -> dict:
    from gspread.utils import rowcol_to_a1
    from tcf10.base_atenea import huella
    valores = ws.get_all_values()
    t = _fila_titulos(valores)
    titulos = {_plano(c): j for j, c in enumerate(valores[t])}
    col = {k: titulos.get(_plano(v)) for k, v in COLUMNAS.items()}
    faltan = [COLUMNAS[k] for k, j in col.items() if j is None]
    if faltan:
        raise ValueError(f"{ws.spreadsheet.title} / {ws.title}: faltan columnas {', '.join(faltan)}.")
    filas = valores[t + 1:]
    docs = pd.Series([f[col["documento"]] if col["documento"] < len(f) else "" for f in filas])
    h = huella(docs)
    col_ab = {k: next((j for p, j in titulos.items() if p.startswith(_plano(v))), None)
              for k, v in COLUMNAS_ABANDONO.items()}
    avisos = []
    escribe_ab = all(j is not None for j in col_ab.values()) and ("ab_fecha" in app or "abandonos" in app.attrs)
    if not all(j is not None for j in col_ab.values()):
        avisos.append("No encontré las columnas de abandono (" + ", ".join(
            v for k, v in COLUMNAS_ABANDONO.items() if col_ab[k] is None) + "): no se escribieron.")
    col_est = {k: titulos.get(_plano(v)) for k, v in COLUMNAS_ESTADO.items()}
    esc = list(ESCRIBE) + ([k for k in COLUMNAS_ESTADO if col_est[k] is not None] if "icp" in app else [])
    if "icp" in app and any(j is None for j in col_est.values()):
        avisos.append("No encontré la columna ICP o ESTADO_ESTUDIANTE: no se escribió.")
    col = {**col, **{k: j for k, j in col_est.items() if j is not None}}
    icp_previo = [filas_k[col_est["icp"]] if col_est["icp"] is not None and col_est["icp"] < len(filas_k) else ""
                  for filas_k in valores[t + 1:]]
    hay_soporte = "semana_plan" in app
    dec_pct = decimales_icp(decimales)
    from tcf10 import validacion as V
    autorizados = {_plano(e) for e in V.estados_autorizados()}
    problemas, generales = [], []
    if "icp" in app and any(j is None for j in col_est.values()):
        generales.append("No se escribieron ICP / ESTADO_ESTUDIANTE: el archivo no tiene esas columnas.")
    operador = fin_semana8 is not None and "estado" in esc
    estados_op = []
    if operador:
        fin_semana8 = pd.Timestamp(fin_semana8).normalize()
    soporte, cambios_icp, semanas, cohortes_n = [], [], [], []
    from tcf10.seguimiento import _fecha
    ab_h = app.attrs.get("abandonos")
    datos_ab, enlaces, n_ab, manuales = [], [], 0, []
    datos, sin_cruce, inicios, bloque = [], [], [], []
    for k, (doc, hu) in enumerate(zip(docs, h)):
        fila_hoja = t + 2 + k
        actual = filas[k]
        if not str(doc).strip():
            bloque.append([_json(actual[col[c]]) if col[c] < len(actual) else "" for c in esc])
            continue
        r = app.loc[hu] if isinstance(hu, str) and hu in app.index else None
        if escribe_ab:
            fuente = ab_h.loc[hu] if ab_h is not None and isinstance(hu, str) and hu in ab_h.index else \
                (r if ab_h is None else None)
            fecha = pd.to_datetime(fuente["ab_fecha"], errors="coerce") if fuente is not None else pd.NaT
            razon = _texto(fuente["ab_razon"]) if fuente is not None else ""
            links = [u for u in (fuente["ab_enlaces"] if fuente is not None and isinstance(fuente["ab_enlaces"],
                                                                                      (list, tuple)) else [])
                     if isinstance(u, str) and u.strip()]
            abandono = fuente is not None and (pd.notna(fecha) or bool(razon) or bool(links))
            previa = _fecha(actual[col_ab["ab_fecha"]] if col_ab["ab_fecha"] < len(actual) else "")
            if abandono:
                vals_ab = {"ab_fecha": fecha.strftime("%Y-%m-%d") if pd.notna(fecha) else "",
                           "ab_razon": razon or NO_APLICA, "ab_enlace": "\n".join(links) or NO_APLICA}
            elif pd.notna(previa) and previa.normalize() <= pd.Timestamp(hoy).normalize():
                vals_ab = None
                manuales.append(str(doc).strip())
                abandono = True
            else:
                vals_ab = {"ab_fecha": NO_APLICA, "ab_razon": NO_APLICA, "ab_enlace": NO_APLICA}
            n_ab += abandono
            for c, v in (vals_ab or {}).items():
                datos_ab.append({"range": rowcol_to_a1(fila_hoja, col_ab[c] + 1), "values": [[_json(v)]]})
            if links:
                enlaces.append((fila_hoja, col_ab["ab_enlace"], links))
        if hay_soporte:
            if r is None or not bool(r["en_sis"]):
                fila_sop = {k_: "" for k_ in SOPORTE_ICP}
            else:
                fila_sop = {k_: "" if _vacio(r.get(k_)) else (int(r[k_]) if k_.startswith("semana") else
                                                              round(float(r[k_]), 4)) for k_ in SOPORTE_ICP}
                if not _vacio(r.get("semana_plan")):
                    semanas.append(int(r["semana_plan"]))
                if not _vacio(r.get("cohorte_n")):
                    cohortes_n.append(int(r["cohorte_n"]))
            fila_sop["documento"] = str(doc).strip()
            soporte.append(fila_sop)
        if r is None or not bool(r["en_sis"]):
            vals = {"grupo": "", "inicio": "", "fin": "", "sinc": 0, "asinc": 0, "pct": 0, "icp": "",
                    "estado": NO_APLICA}
            sin_cruce.append([str(doc).strip(), "No está en la base del tablero" if r is None else "Sin usuario en el SIS"])
        else:
            if pd.notna(r["inicio"]):
                inicios.append(r["inicio"])
            vals = {"grupo": _texto(r["grupo"]),
                    "inicio": r["inicio"].strftime("%Y-%m-%d") if pd.notna(r["inicio"]) else "",
                    "fin": r["fin"].strftime("%Y-%m-%d") if pd.notna(r["fin"]) else "",
                    "sinc": _numero(r["sinc"], 2), "asinc": _numero(r["asinc"], 2), "pct": _numero(r["pct"], 4),
                    "icp": "" if "icp" not in r or _vacio(r["icp"]) else round(float(r["icp"]), dec_pct + 2),
                    "estado": ESTADO_DB.get(_texto(r.get("estado_db")), _texto(r.get("estado_db"))) or NO_APLICA}
            if not vals["grupo"]:
                origen = _texto(r.get("origen_fechas")) if "origen_fechas" in r else ""
                sin_cruce.append([str(doc).strip(), "Sin grupo asignado" +
                                  (f" · fechas tomadas de: {origen}" if origen else "")])
        if escribe_ab and abandono and vals.get("estado") != C.APROBADO and "estado" in esc:
            vals["estado"] = C.ABANDONO
        if operador:
            estados_op.append((fila_hoja, vals.get("estado", "")))
            if vals.get("estado") == C.APROBADO and pd.Timestamp(hoy).normalize() < fin_semana8:
                vals["estado"] = C.EN_FORMACION
        bloque.append([_json(vals[c]) for c in esc])
        id_fila = r.get("id_sis") if r is not None else None
        p_fila = V.problemas_fila({c: vals.get(c) for c in esc if c in V.CAMPOS}, id_fila, r is not None,
                                  autorizados, _plano)
        if p_fila:
            problemas.append({"documento": str(doc).strip(), "fila": fila_hoja,
                              "id_sis": None if _vacio(id_fila) else int(float(id_fila)),
                              "estado": _texto(vals.get("estado")), "inicio": _texto(vals.get("inicio")),
                              "fin": _texto(vals.get("fin")), "problemas": "; ".join(p_fila)})
        if hay_soporte:
            soporte[-1]["icp_nuevo"] = vals.get("icp", "")
            soporte[-1]["estado"] = vals.get("estado", "")
        if "icp" in esc:
            previo_k = _icp_hoja(icp_previo[k])
            nuevo_k = vals.get("icp")
            nuevo_k = None if nuevo_k in ("", None) else float(nuevo_k)
            if (previo_k is None) != (nuevo_k is None) or (previo_k is not None and abs(nuevo_k - previo_k) >= 0.005):
                cambios_icp.append([str(doc).strip(), previo_k, nuevo_k,
                                    None if previo_k is None or nuevo_k is None else round(nuevo_k - previo_k, 4)])
        for c in esc:
            datos.append({"range": rowcol_to_a1(fila_hoja, col[c] + 1), "values": [[_json(vals[c])]]})
    semana = (int(pd.Series(semanas).mode().iloc[0]) if semanas else semana_cohorte(pd.Series(inicios), hoy))
    indices = [col[c] for c in esc]
    if bloque and indices == list(range(indices[0], indices[0] + len(indices))):
        ws.update(range_name=rowcol_to_a1(t + 2, indices[0] + 1), values=bloque, value_input_option="USER_ENTERED")
    else:
        for i in range(0, len(datos), 3000):
            ws.batch_update(datos[i:i + 3000], value_input_option="USER_ENTERED")
    for i in range(0, len(datos_ab), 3000):
        ws.batch_update(datos_ab[i:i + 3000], value_input_option="USER_ENTERED")
    ws.update(range_name="N3", values=[[semana]], value_input_option="USER_ENTERED")
    try:
        cohorte_n = int(pd.Series(cohortes_n).mode().iloc[0]) if cohortes_n else None
        ritmo = tabla_ritmo(valores, t, semana, _tabla_linea_base(cohorte_n), solo_errores=fin_semana8 is None)
        if ritmo:
            ws.batch_update([{"range": rowcol_to_a1(r_, c_), "values": [[v_]]} for r_, c_, v_ in ritmo],
                            value_input_option="USER_ENTERED")
            if fin_semana8 is None:
                avisos.append(f"Tabla de avance esperado (semana {semana}): {len(ritmo)} celda(s) vacías o con error "
                              "se llenaron con la línea base de la cohorte.")
    except Exception as e:
        avisos.append(f"No pude llenar la tabla de avance esperado: {type(e).__name__}: {str(e)[:120]}")
    if "icp" in esc and filas and hasattr(getattr(ws, "spreadsheet", None), "fetch_sheet_metadata"):
        try:
            formato_icp(ws, col["icp"], t + 2, t + 1 + len(filas), dec_pct)
        except Exception as e:
            avisos.append(f"No pude ajustar el formato de la columna ICP: {type(e).__name__}: {str(e)[:120]}")
    if operador:
        j = titulos.get(_plano(COLUMNA_OPERADOR))
        if j is None:
            j = max((k for k, c in enumerate(valores[t]) if str(c).strip()), default=-1) + 1
            if hasattr(ws, "col_count") and ws.col_count < j + 1:
                ws.add_cols(j + 1 - ws.col_count)
            ws.update(range_name=rowcol_to_a1(t + 1, j + 1), values=[[COLUMNA_OPERADOR]], value_input_option="RAW")
        datos_op = [{"range": rowcol_to_a1(f_, j + 1), "values": [[_json(e_)]]} for f_, e_ in estados_op]
        for i in range(0, len(datos_op), 3000):
            ws.batch_update(datos_op[i:i + 3000], value_input_option="USER_ENTERED")
    if manuales:
        avisos.append(f"{len(manuales)} abandono(s) escritos a mano en la DB Formación que no están en el seguimiento "
                      f"interno (se dejaron): {', '.join(manuales[:10])}{'…' if len(manuales) > 10 else ''}.")
    return {"pestana": ws.title, "personas": int(sum(1 for d in docs if str(d).strip())),
            "sin_cruce": len(sin_cruce), "semana": semana, "abandonos": int(n_ab), "avisos": avisos,
            "_sin_cruce": sin_cruce, "_enlaces": enlaces, "_validacion": problemas, "_generales": generales,
            "_icp": {"cohorte": int(pd.Series(cohortes_n).mode().iloc[0]) if cohortes_n else None,
                     "semana": semana, "cambios": cambios_icp, "personas": soporte}}


def patron_icp(previo: str, decimales: int = DECIMALES_PCT_DEFECTO) -> str:
    import re
    p = str(previo or "").strip()
    if not p or p.upper() == "GENERAL":
        p = "0%"
    n = decimales if "%" in p else decimales + 2
    base = re.sub(r"0\.0+", "0", p)
    return re.sub(r"0(?!.*0)", "0" + ("." + "0" * n if n else ""), base, count=1)


NIVELES_TABLA = {"BASICO": "Básico", "INTERMEDIO": "Intermedio", "AVANZADO": "Avanzado"}


def tabla_ritmo(valores: list[list[str]], t: int, semana: int, tabla_lb: pd.DataFrame,
                solo_errores: bool = True) -> list[tuple[int, int, float]]:
    from tcf10 import icp
    se = icp.semana_exigida(int(semana or 0))
    out = []
    for i in range(min(t, len(valores))):
        fila = valores[i]
        for j, celda in enumerate(fila):
            nivel = NIVELES_TABLA.get(_plano(celda))
            if not nivel:
                continue
            programa = next((str(valores[k][j]) for k in range(i - 1, -1, -1)
                             if j < len(valores[k]) and str(valores[k][j]).strip()
                             and _plano(valores[k][j]) not in NIVELES_TABLA), "")
            curso = C._curso_plan(programa)
            if curso is None:
                continue
            actual = str(fila[j + 1]).strip() if j + 1 < len(fila) else ""
            if solo_errores and actual and not actual.startswith("#"):
                continue
            out.append((i + 1, j + 2, round(icp.esperado(tabla_lb, curso, nivel, se)[1], 6)))
    return out


def _tabla_linea_base(cohorte_n) -> pd.DataFrame:
    from tcf10 import icp
    try:
        from tcf10 import data
        tablas = data.lineas_base()[0]
        t = tablas.get(int(cohorte_n)) if cohorte_n is not None and not _vacio(cohorte_n) else None
        if t is not None and not t.empty:
            return t
    except Exception:
        pass
    return icp.tabla_fija()


def formato_icp(ws, j: int, fila_ini: int, fila_fin: int, decimales: int = DECIMALES_PCT_DEFECTO) -> str:
    rango = f"'{ws.title}'!{_a1(fila_ini, j)}"
    meta = ws.spreadsheet.fetch_sheet_metadata(params={
        "ranges": rango, "includeGridData": "true",
        "fields": "sheets(data(rowData(values(userEnteredFormat(numberFormat)))))"})
    try:
        nf = meta["sheets"][0]["data"][0]["rowData"][0]["values"][0]["userEnteredFormat"]["numberFormat"]
    except (KeyError, IndexError):
        nf = {}
    patron = patron_icp(nf.get("pattern", ""), decimales)
    tipo = "PERCENT" if "%" in patron else "NUMBER"
    ws.spreadsheet.batch_update({"requests": [{"repeatCell": {
        "range": {"sheetId": ws.id, "startRowIndex": fila_ini - 1, "endRowIndex": fila_fin,
                  "startColumnIndex": j, "endColumnIndex": j + 1},
        "cell": {"userEnteredFormat": {"numberFormat": {"type": tipo, "pattern": patron}}},
        "fields": "userEnteredFormat.numberFormat"}}]})
    return patron


def _a1(fila: int, j: int) -> str:
    from gspread.utils import rowcol_to_a1
    return rowcol_to_a1(fila, j + 1)


def enlazar(ws, enlaces: list[tuple[int, int, list[str]]]) -> None:
    pedidos = []
    for fila, col, links in enlaces:
        texto, runs, pos = "", [], 0
        for n, u in enumerate(links):
            if n:
                runs.append({"startIndex": pos, "format": {}})
                texto += "\n"
                pos += 1
            runs.append({"startIndex": pos, "format": {"link": {"uri": u}}})
            texto += u
            pos += len(u)
        pedidos.append({"updateCells": {
            "range": {"sheetId": ws.id, "startRowIndex": fila - 1, "endRowIndex": fila,
                      "startColumnIndex": col, "endColumnIndex": col + 1},
            "rows": [{"values": [{"userEnteredValue": {"stringValue": texto}, "textFormatRuns": runs}]}],
            "fields": "userEnteredValue,textFormatRuns"}})
    for i in range(0, len(pedidos), 500):
        ws.spreadsheet.batch_update({"requests": pedidos[i:i + 500]})


def _control(libro, sin_cruce: list[list[str]], hoy: pd.Timestamp, titulo: str | None = None) -> None:
    import gspread
    try:
        ws = libro.worksheet(PESTANA_CONTROL)
    except gspread.exceptions.WorksheetNotFound:
        ws = libro.add_worksheet(PESTANA_CONTROL, rows=max(100, len(sin_cruce) + 5), cols=3)
    ws.clear()
    marca = pd.Timestamp.now(tz="America/Bogota").strftime("%Y-%m-%d %H:%M")
    titulo = titulo or f"Actualizado {marca}"
    filas = [[f"{titulo} · {len(sin_cruce)} personas sin cruce (grupo y fechas vacíos, 0 h)", "", ""],
             ["NUMERO_DOCUMENTO", "Motivo", ""]] + [r + [""] for r in sin_cruce]
    ws.update(range_name="A1", values=filas, value_input_option="RAW")


def quitar_columnas_viejas(ws) -> int:
    valores = ws.get_all_values()
    t = _fila_titulos(valores)
    js = [j for j, c in enumerate(valores[t]) if str(c).strip().startswith(PREFIJO_VIEJO)]
    for j in sorted(js, reverse=True):
        ws.delete_columns(j + 1)
    return len(js)


def control_icp(libro, info: dict, hoy: pd.Timestamp) -> None:
    import gspread
    from tcf10 import data, icp
    tablas, inicios, origenes, avisos = data.lineas_base()
    n = info.get("cohorte")
    tabla = tablas.get(n) if n is not None else None
    origen = origenes.get(n, icp.ORIGEN_DETALLE) if tabla is not None else icp.ORIGEN_FIJO
    if tabla is None:
        tabla = icp.tabla_fija()
    firma = "|".join(f"{r.curso}/{r.nivel}/{r.semana}:{r.horas_acum:.2f}" for r in tabla.itertuples())
    firma = str(abs(hash(firma)) % 10**10)
    try:
        ws = libro.worksheet(PESTANA_ICP)
        previa = (ws.get_all_values() or [[""]])[0]
        firma_previa = previa[-1] if previa else ""
    except gspread.exceptions.WorksheetNotFound:
        ws = libro.add_worksheet(PESTANA_ICP, rows=400, cols=8)
        firma_previa = ""
    semana = int(info.get("semana") or 0)
    exigida = icp.semana_exigida(semana)
    marca = pd.Timestamp.now(tz="America/Bogota").strftime("%Y-%m-%d %H:%M")
    ini = inicios.get(n)
    cambio = bool(firma_previa) and firma_previa != firma
    filas = [[f"Control del ICP · corte {pd.Timestamp(hoy):%Y-%m-%d} 11:59 p. m. · actualizado {marca}", "", "", "", "",
              "", "", firma],
             [f"Cohorte {n or '?'} · inicio del plan {ini:%Y-%m-%d}" if ini is not None else f"Cohorte {n or '?'}",
              f"Semana del plan: {semana}", f"Se exigen las semanas 1 a {exigida}", f"Origen: {origen}", "", "", "",
              ""],
             ["⚠ La línea base cambió desde la última actualización" if cambio else "", "", "", "", "", "", "", ""],
             ["ICP = (horas válidas ÷ 90 h) ÷ (horas base acumuladas de las semanas exigidas ÷ 90 h). Semana 1: se "
              "exigen las semanas 1 a la semana en curso, incluida (las semanas cierran el domingo 11:59 p. m.).",
              "", "", "", "", "", "", ""],
             ["", "", "", "", "", "", "", ""],
             ["Curso", "Nivel", "Semana", "Horas de la semana", "Horas acumuladas", "% esperado acumulado",
              "Exigida a esta fecha", ""]]
    for r in tabla.sort_values(["curso", "nivel", "semana"]).itertuples():
        filas.append([r.curso, r.nivel, int(r.semana), round(r.horas_semana, 2), round(r.horas_acum, 2),
                      round(r.pct_acum, 4), "Sí" if r.semana == exigida else "", ""])
    totales = tabla[tabla["semana"] == icp.SEMANAS]
    raros = totales[(totales["horas_acum"] - C.HORAS_TOTALES).abs() > 0.5]
    filas += [["", "", "", "", "", "", "", ""]]
    for r in raros.itertuples():
        filas.append([f"⚠ {r.curso} {r.nivel}: el Detalle suma {r.horas_acum:.2f} h en las 8 semanas (se esperan "
                      f"{C.HORAS_TOTALES:g} h)", "", "", "", "", "", "", ""])
    personas = info.get("personas") or []
    filas += [["", "", "", "", "", "", "", ""],
              [f"Detalle por participante ({len(personas)}): ICP = % real ÷ % esperado", "", "", "", "", "", "", ""],
              ["NUMERO_DOCUMENTO", "Semana del plan", "Se exigen semanas 1 a", "Horas base acumuladas", "% esperado",
               "% real", "ICP", "Estado"]]
    for p_ in personas:
        filas.append([p_.get("documento", ""), p_.get("semana_plan", ""), p_.get("semana_exigida", ""),
                      p_.get("horas_base_acum", ""), p_.get("linea_base", ""), p_.get("pct_real", ""),
                      p_.get("icp_nuevo", ""), p_.get("estado", "")])
    cambios = info.get("cambios") or []
    filas += [["", "", "", "", "", "", "", ""],
              [f"Participantes cuyo ICP cambió frente a lo que había en la hoja: {len(cambios)}", "", "", "", "", "",
               "", ""],
              ["NUMERO_DOCUMENTO", "ICP anterior", "ICP nuevo", "Diferencia", "", "", "", ""]]
    for c in sorted(cambios, key=lambda x: -abs(x[3] or 0)):
        filas.append([c[0], "" if c[1] is None else c[1], "" if c[2] is None else c[2],
                      "" if c[3] is None else c[3], "", "", "", ""])
    for a in avisos:
        filas.append([a, "", "", "", "", "", "", ""])
    ws.clear()
    if hasattr(ws, "row_count") and ws.row_count < len(filas) + 5:
        ws.add_rows(len(filas) + 5 - ws.row_count)
    ws.update(range_name="A1", values=filas, value_input_option="RAW")


def actualizar_todo(hoy: pd.Timestamp | None = None, log=print, decimales: int | None = None) -> list[dict]:
    import gspread
    from tcf10 import data
    from tcf10.ui import hoy_real
    hoy = hoy or hoy_real()
    app = datos_app(hoy)
    gc = gspread.authorize(data._credenciales(["https://www.googleapis.com/auth/spreadsheets"]))
    dec = decimales_icp(decimales)
    log(f"ICP con {dec} decimales en el porcentaje.")
    resultados = []
    for sid in ids_archivos():
        try:
            resultados.append(actualizar_libro(gc, sid, app, hoy, log, decimales=dec))
        except Exception as e:
            msg = f"{type(e).__name__}: {str(e)[:300]}"
            if "403" in msg or "PERMISSION" in msg.upper():
                msg += " · Comparte el archivo como Editor con la cuenta de servicio de la app."
            log(f"ERROR {sid}: {msg}")
            resultados.append({"archivo": sid, "error": msg})
    return resultados
