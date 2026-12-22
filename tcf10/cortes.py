from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from tcf10 import config as C
from tcf10 import db_formacion as D

DRIVE = "https://www.googleapis.com/drive/v3/files"
SHEETS = "https://sheets.googleapis.com/v4/spreadsheets"
ALCANCES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]
TIPO = "corte_semanal_db_formacion"
TZ = "America/Bogota"
PERIODICIDADES = ("diario", "semanal", "mensual")
SUBCARPETA = {"diario": "Diario", "semanal": "Semanal", "mensual": "Mensual"}
DIA_MES = 25
VERSION_CORTE = "2026-12-22b tabla-avance-esperado"
HORA_CUMPLIDO = 23
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_HOY_RE = re.compile(r"\b(TODAY|HOY)\(\s*\)", re.I)
_AHORA_RE = re.compile(r"\b(NOW|AHORA)\(\s*\)", re.I)


def ultimo_domingo(hoy) -> pd.Timestamp:
    d = pd.Timestamp(hoy).normalize()
    return d - pd.Timedelta(days=(d.weekday() + 1) % 7)


def primer_domingo_desde(fecha) -> pd.Timestamp:
    d = pd.Timestamp(fecha).normalize()
    return d + pd.Timedelta(days=(6 - d.weekday()) % 7)


def ultimo_25(fecha) -> pd.Timestamp:
    d = pd.Timestamp(fecha).normalize()
    return d.replace(day=DIA_MES) if d.day >= DIA_MES else (d.replace(day=1) - pd.Timedelta(days=1)).replace(day=DIA_MES)


def primer_25_desde(fecha) -> pd.Timestamp:
    d = pd.Timestamp(fecha).normalize()
    return d.replace(day=DIA_MES) if d.day <= DIA_MES else (d + pd.offsets.MonthBegin(1)).replace(day=DIA_MES)


def ultimo_dia_cumplido(ahora=None) -> pd.Timestamp:
    t = pd.Timestamp.now(tz=TZ) if ahora is None else pd.Timestamp(ahora)
    if t.tzinfo is not None:
        t = t.tz_convert(TZ).tz_localize(None)
    return t.normalize() if t.hour >= HORA_CUMPLIDO else t.normalize() - pd.Timedelta(days=1)


def fecha_de(periodicidad: str, fecha) -> pd.Timestamp:
    f = pd.Timestamp(fecha).normalize()
    return {"diario": f, "semanal": ultimo_domingo(f), "mensual": ultimo_25(f)}[periodicidad]


@dataclass
class Cohorte:
    sheet_id: str
    titulo: str
    inicio: pd.Timestamp | None
    fin: pd.Timestamp | None
    personas: int = 0
    fechas: dict[str, list[pd.Timestamp]] = field(default_factory=dict)
    inicio_plan: pd.Timestamp | None = None

    @property
    def domingos(self) -> list[pd.Timestamp]:
        return self.fechas.get("semanal", [])

    @property
    def cierre(self) -> pd.Timestamp | None:
        return primer_domingo_desde(self.fin) if self.fin is not None else None

    @property
    def fin_semana8(self) -> pd.Timestamp | None:
        from tcf10 import icp
        inicio = self.inicio_plan if self.inicio_plan is not None else self.inicio
        return icp.fin_semana(inicio, icp.SEMANAS) if inicio is not None else None

    def semana(self, corte) -> int:
        from tcf10 import icp
        inicio = self.inicio_plan if self.inicio_plan is not None else self.inicio
        return max(1, icp.semana_plan(inicio, corte)) if inicio is not None else 1


def calendario(inicios: pd.Series, fines: pd.Series) -> tuple[pd.Timestamp | None, pd.Timestamp | None]:
    i = pd.to_datetime(inicios, errors="coerce").dropna().dt.normalize()
    f = pd.to_datetime(fines, errors="coerce").dropna().dt.normalize()
    if i.empty:
        return None, None
    inicio = i.mode().iloc[0]
    fin = f.max() if len(f) else inicio + pd.Timedelta(weeks=C.SEMANAS_PLAN) - pd.Timedelta(days=1)
    return inicio, fin


def domingos(inicio, fin, hasta) -> list[pd.Timestamp]:
    if inicio is None:
        return []
    ultimo = min(ultimo_domingo(hasta), primer_domingo_desde(fin)) if fin is not None else ultimo_domingo(hasta)
    return list(pd.date_range(primer_domingo_desde(inicio), ultimo, freq="7D")) if ultimo >= inicio else []


def dias(inicio, fin, hasta) -> list[pd.Timestamp]:
    if inicio is None:
        return []
    ultimo = min(pd.Timestamp(hasta).normalize(), fin) if fin is not None else pd.Timestamp(hasta).normalize()
    return list(pd.date_range(inicio, ultimo, freq="D")) if ultimo >= inicio else []


def dias_25(inicio, fin, hasta) -> list[pd.Timestamp]:
    if inicio is None:
        return []
    ultimo = ultimo_25(hasta)
    if fin is not None:
        ultimo = min(ultimo, primer_25_desde(fin))
    primero = primer_25_desde(inicio)
    out = []
    while primero <= ultimo:
        out.append(primero)
        primero = (primero + pd.offsets.MonthBegin(1)).replace(day=DIA_MES)
    return out


def fechas_cohorte(inicio, fin, hasta) -> dict[str, list[pd.Timestamp]]:
    return {"diario": dias(inicio, fin, hasta), "semanal": domingos(inicio, fin, hasta),
            "mensual": dias_25(inicio, fin, hasta)}


def etiqueta_cohorte(titulo: str) -> str:
    m = re.search(r"cohorte\s*(\d+)", str(titulo), re.I)
    if m:
        return f"Cohorte{int(m.group(1))}"
    return re.sub(r"[^\wÁÉÍÓÚÑáéíóúñ]+", "", str(titulo)) or "Cohorte"


def nombre_corte(c: Cohorte, corte, periodicidad: str = "semanal") -> str:
    corte = pd.Timestamp(corte)
    base = f"Base_Formación_TCF10_{etiqueta_cohorte(c.titulo)}"
    if periodicidad == "diario":
        return f"{base}_Corte Diario_{DIAS[corte.weekday()]}_{corte:%d-%m-%Y}_11.59 p.m."
    if periodicidad == "mensual":
        return f"{base}_Corte Mensual_{corte:%d-%m-%Y}_11.59 p.m."
    return f"{base}_Corte S{c.semana(corte)}_{DIAS[corte.weekday()]}_{corte:%d-%m-%Y}_11.59 p.m."


def renombrar(sesion, lista: list["Cohorte"], hechos: dict, log=print) -> int:
    por_id = {c.sheet_id: c for c in lista}
    n = 0
    for (origen, per, fecha), f in hechos.items():
        c = por_id.get(origen)
        if c is None or not fecha:
            continue
        nuevo = nombre_corte(c, pd.Timestamp(fecha), per)
        if f.get("name") != nuevo:
            _ok(sesion.patch(f"{DRIVE}/{f['id']}", params={"supportsAllDrives": "true"}, json={"name": nuevo},
                             timeout=60))
            f["name"] = nuevo
            n += 1
    if n:
        log(f"{n} corte(s) existente(s) renombrado(s) con el nombre oficial.")
    return n


def descripcion_corte(periodicidad: str, corte, semana: int, marca: str) -> str:
    corte = pd.Timestamp(corte)
    que = {"diario": f"Corte diario al {DIAS[corte.weekday()]} {corte:%d/%m/%Y} 11:59 p. m.",
           "semanal": f"Corte semanal al domingo {corte:%d/%m/%Y} 11:59 p. m.",
           "mensual": f"Corte mensual al {corte:%d/%m/%Y} 11:59 p. m."}[periodicidad]
    return f"{que} (semana {semana})"


def carpeta_cortes() -> str:
    from tcf10 import ajustes
    return ajustes.valor("DB_FORMACION_CARPETA_CORTES")


def conexiones():
    import gspread
    from google.auth.transport.requests import AuthorizedSession
    from tcf10 import data
    cred = data._credenciales(ALCANCES)
    return gspread.authorize(cred), AuthorizedSession(cred)


def _ok(r):
    if r.status_code >= 400:
        detalle = r.text[:300]
        if r.status_code in (403, 404):
            detalle += (" · Revisa que la carpeta de cortes esté en una unidad compartida y que la cuenta de servicio "
                        "sea «Administrador de contenido» de esa unidad.")
        raise RuntimeError(f"Drive {r.status_code}: {detalle}")
    return r.json() if r.text else {}


FOLDER = "application/vnd.google-apps.folder"


def _listar(sesion, q: str, campos: str) -> list[dict]:
    out, token = [], None
    while True:
        params = {"q": q, "fields": f"nextPageToken,files({campos})", "pageSize": 200, "supportsAllDrives": "true",
                  "includeItemsFromAllDrives": "true", "corpora": "allDrives"}
        if token:
            params["pageToken"] = token
        r = _ok(sesion.get(DRIVE, params=params, timeout=60))
        out += r.get("files", [])
        token = r.get("nextPageToken")
        if not token:
            return out


def subcarpetas(sesion, carpeta: str, crear: bool = True) -> dict[str, str]:
    hay = {f["name"]: f["id"] for f in _listar(
        sesion, f"'{carpeta}' in parents and trashed = false and mimeType = '{FOLDER}'", "id,name")}
    out = {}
    for p, nombre in SUBCARPETA.items():
        if nombre not in hay and crear:
            hay[nombre] = _ok(sesion.post(DRIVE, params={"supportsAllDrives": "true", "fields": "id"},
                                          json={"name": nombre, "mimeType": FOLDER, "parents": [carpeta]},
                                          timeout=60))["id"]
        if nombre in hay:
            out[p] = hay[nombre]
    return out


def existentes(sesion, carpeta: str, subs: dict[str, str] | None = None) -> dict[tuple[str, str, str], dict]:
    padres = " or ".join(f"'{c}' in parents" for c in [carpeta, *(subs or {}).values()])
    q = f"({padres}) and trashed = false and appProperties has {{ key='tcf10_tipo' and value='{TIPO}' }}"
    out = {}
    for f in _listar(sesion, q, "id,name,webViewLink,createdTime,appProperties,parents"):
        p = f.get("appProperties", {})
        out[(p.get("tcf10_origen", ""), p.get("tcf10_periodicidad", "semanal"), p.get("tcf10_corte", ""))] = f
    return out


def ordenar_viejos(sesion, carpeta: str, subs: dict[str, str], hechos: dict, log=print) -> int:
    n = 0
    for (_o, per, _f), f in hechos.items():
        if carpeta in f.get("parents", []) and per in subs:
            _ok(sesion.patch(f"{DRIVE}/{f['id']}", params={"supportsAllDrives": "true", "addParents": subs[per],
                                                           "removeParents": carpeta},
                             json={"appProperties": {"tcf10_periodicidad": per}}, timeout=60))
            f["parents"] = [subs[per]]
            n += 1
    if n:
        log(f"{n} corte(s) viejo(s) movido(s) a la subcarpeta {SUBCARPETA['semanal']}.")
    return n


def _copiar(sesion, sheet_id: str, carpeta: str, nombre: str, props: dict, descripcion: str) -> dict:
    r = sesion.post(f"{DRIVE}/{sheet_id}/copy", params={"supportsAllDrives": "true", "fields": "id,name,webViewLink"},
                    json={"name": nombre, "parents": [carpeta], "appProperties": props, "description": descripcion},
                    timeout=120)
    return _ok(r)


def _papelera(sesion, file_id: str) -> None:
    _ok(sesion.patch(f"{DRIVE}/{file_id}", params={"supportsAllDrives": "true"}, json={"trashed": True}, timeout=60))


def _fijar_hoy(formula: str, corte: pd.Timestamp) -> str:
    fecha = f"DATE({corte.year},{corte.month},{corte.day})"
    return _AHORA_RE.sub(f"({fecha}+TIME(23,59,0))", _HOY_RE.sub(fecha, formula))


def fijar_hoy_y_congelar(libro, corte: pd.Timestamp) -> list[str]:
    from gspread.utils import ValueRenderOption, rowcol_to_a1
    avisos, cambios = [], []
    for ws in libro.worksheets():
        formulas = ws.get_all_values(value_render_option=ValueRenderOption.formula)
        importrange = False
        for i, fila in enumerate(formulas):
            for j, v in enumerate(fila):
                if isinstance(v, str) and v.startswith("="):
                    importrange |= "IMPORTRANGE(" in v.upper()
                    nueva = _fijar_hoy(v, corte)
                    if nueva != v:
                        cambios.append({"range": f"'{ws.title}'!{rowcol_to_a1(i + 1, j + 1)}", "values": [[nueva]]})
        if importrange:
            avisos.append(f"«{ws.title}» usa IMPORTRANGE: en la copia puede quedar #REF! (revísala).")
    for k in range(0, len(cambios), 2000):
        libro.values_batch_update({"valueInputOption": "USER_ENTERED", "data": cambios[k:k + 2000]})
    libro.batch_update({"requests": [{"copyPaste": {"source": {"sheetId": ws.id}, "destination": {"sheetId": ws.id},
                                                    "pasteType": "PASTE_VALUES"}} for ws in libro.worksheets()]})
    return avisos


def cohortes(gc, hasta, log=print) -> list[Cohorte]:
    from tcf10 import data
    vivo = D.datos_app()
    inicios = data.lineas_base()[1]
    out = []
    for n, sid in enumerate(D.ids_archivos(), start=1):
        libro = gc.open_by_key(sid)
        hu = D.documentos(D.hoja_seguimiento(libro))
        sub = vivo.loc[vivo.index.intersection(hu)]
        sub = sub[sub["en_sis"]]
        inicio, fin = calendario(sub["inicio"], sub["fin"])
        c = Cohorte(sid, libro.title, inicio, fin, int(len(hu)), inicio_plan=inicios.get(n))
        c.fechas = fechas_cohorte(inicio, fin, hasta)
        log(f"{c.titulo}: inicio {inicio:%d/%m/%Y} · fin {fin:%d/%m/%Y} · cumplidos {len(c.fechas['diario'])} "
            f"día(s), {len(c.fechas['semanal'])} domingo(s), {len(c.fechas['mensual'])} corte(s) del 25"
            if inicio is not None else f"{c.titulo}: sin fechas de grupo, no hay cortes que generar")
        out.append(c)
    return out


def quitar_pestana(libro, nombre: str) -> None:
    for w in libro.worksheets():
        if w.title == nombre:
            libro.del_worksheet(w)


def generar_uno(gc, sesion, c: Cohorte, corte: pd.Timestamp, app: pd.DataFrame, carpeta: str, log=print,
                periodicidad: str = "semanal", decimales: int | None = None) -> dict:
    marca = pd.Timestamp.now(tz=TZ).strftime("%Y-%m-%d %H:%M")
    nombre = nombre_corte(c, corte, periodicidad)
    props = {"tcf10_tipo": TIPO, "tcf10_origen": c.sheet_id, "tcf10_corte": f"{corte:%Y-%m-%d}",
             "tcf10_periodicidad": periodicidad, "tcf10_version": VERSION_CORTE}
    que = descripcion_corte(periodicidad, corte, c.semana(corte), marca)
    copia = _copiar(sesion, c.sheet_id, carpeta, nombre, props,
                    f"{que}, reconstruido el {marca} con los datos del tablero TCF10. Archivo congelado en valores: "
                    "no se actualiza.")
    try:
        libro = gc.open_by_key(copia["id"])
        ws = D.hoja_seguimiento(libro)
        D.quitar_columnas_viejas(ws)
        res = D.escribir_seguimiento(ws, app, corte, fin_semana8=c.fin_semana8, decimales=decimales)
        D._control(libro, res.pop("_sin_cruce"), corte, titulo=f"{que} · generado {marca}")
        problemas, generales = res.pop("_validacion", []), res.pop("_generales", [])
        res.pop("_icp", None)
        quitar_pestana(libro, D.PESTANA_ICP)
        avisos = res.pop("avisos", []) + fijar_hoy_y_congelar(libro, corte)
        D.enlazar(ws, res.pop("_enlaces", []))
    except Exception:
        _papelera(sesion, copia["id"])
        raise
    for a in avisos:
        log(f"  AVISO {a}")
    log(f"  ✔ {nombre}: {res['personas']} personas, {res['sin_cruce']} sin cruce · {copia.get('webViewLink', '')}")
    from tcf10 import validacion as V
    V.registrar([V.entrada(periodicidad.capitalize(), c.sheet_id, f"{c.titulo} · {nombre}", problemas,
                           corte=f"{corte:%Y-%m-%d}", url=copia.get("webViewLink", ""), personas=res["personas"],
                           generales=generales, file_id=copia["id"], version=VERSION_CORTE)],
               sesion=sesion, log=log)
    if problemas or generales:
        log(f"  REVISAR {nombre}: {V.resumen(problemas)}" + (f" · {' '.join(generales)}" if generales else ""))
    return {"archivo": c.titulo, "corte": f"{corte:%Y-%m-%d}", "periodicidad": periodicidad, "estado": "generado",
            "url": copia.get("webViewLink"), "semana": res["semana"], "sin_cruce": res["sin_cruce"],
            "abandonos": res.get("abandonos", 0), "avisos": avisos, "revisar": len(problemas) + len(generales),
            "resumen_validacion": V.resumen(problemas)}


def _tipos(tipos) -> list[str]:
    if tipos in (None, "", "todos"):
        return list(PERIODICIDADES)
    tipos = [tipos] if isinstance(tipos, str) else list(tipos)
    malos = [t for t in tipos if t not in PERIODICIDADES]
    if malos:
        raise ValueError(f"Periodicidad desconocida: {', '.join(malos)} (usa diario, semanal, mensual o todos).")
    return tipos


def al_dia(previo: dict | None) -> bool:
    return bool(previo) and previo.get("appProperties", {}).get("tcf10_version") == VERSION_CORTE


def plan(lista: list[Cohorte], hechos: dict, tipos=None, fecha=None, forzar: bool = False, solo=None,
         rehacer_viejos: bool = True) -> tuple[dict[pd.Timestamp, list[tuple[Cohorte, str]]], list[dict]]:
    pendientes: dict[pd.Timestamp, list[tuple[Cohorte, str]]] = {}
    saltados = []
    for c in lista:
        if solo and c.sheet_id not in solo:
            continue
        for per in _tipos(tipos):
            fechas = c.fechas.get(per, [])
            if fecha is not None:
                f = fecha_de(per, fecha)
                if f not in fechas:
                    saltados.append({"archivo": c.titulo, "corte": f"{f:%Y-%m-%d}", "periodicidad": per,
                                     "estado": "fuera de la cohorte"})
                    continue
                fechas = [f]
            for f in fechas:
                previo = hechos.get((c.sheet_id, per, f"{f:%Y-%m-%d}"))
                if previo and not forzar and (al_dia(previo) or not rehacer_viejos):
                    saltados.append({"archivo": c.titulo, "corte": f"{f:%Y-%m-%d}", "periodicidad": per,
                                     "estado": "ya existía", "url": previo.get("webViewLink")})
                    continue
                pendientes.setdefault(f, []).append((c, per))
    return pendientes, saltados


def generar(fecha=None, forzar: bool = False, solo: list[str] | None = None, hasta=None, log=print,
            tipos=None, maximo: int | None = None, rehacer_viejos: bool = True,
            decimales: int | None = None) -> list[dict]:
    from tcf10 import data
    carpeta = carpeta_cortes()
    if not carpeta:
        raise RuntimeError("Falta la carpeta de cortes: agrega DB_FORMACION_CARPETA_CORTES en el .env o los Secrets.")
    if hasta is not None:
        hasta = pd.Timestamp(hasta).normalize()
    elif data.modo_demo():
        from tcf10.ui import hoy_real
        hasta = hoy_real()
    else:
        hasta = ultimo_dia_cumplido()
    gc, sesion = conexiones()
    subs = subcarpetas(sesion, carpeta)
    hechos = existentes(sesion, carpeta, subs)
    ordenar_viejos(sesion, carpeta, subs, hechos, log)
    lista = cohortes(gc, hasta, log)
    renombrar(sesion, lista, hechos, log)
    pendientes, resultados = plan(lista, hechos, tipos, fecha, forzar, solo, rehacer_viejos)
    dec = D.decimales_icp(decimales)
    if pendientes:
        log(f"ICP con {dec} decimales en el porcentaje.")
    hechas = 0
    total = sum(len(v) for v in pendientes.values())
    for f in sorted(pendientes, reverse=True):
        if maximo is not None and hechas >= maximo:
            log(f"Tope de {maximo} copias por corrida: quedan {total - hechas} para la siguiente.")
            resultados += [{"archivo": c.titulo, "corte": f"{g:%Y-%m-%d}", "periodicidad": per, "estado": "pendiente"}
                           for g in sorted(pendientes, reverse=True) if g <= f for c, per in pendientes[g]]
            break
        log(f"Corte {DIAS[f.weekday()]} {f:%d/%m/%Y}: reconstruyendo datos del tablero hasta ese día…")
        try:
            app = D.datos_app(f, al_corte=True)
        except Exception as e:
            resultados += [{"archivo": c.titulo, "corte": f"{f:%Y-%m-%d}", "periodicidad": per,
                            "error": f"{type(e).__name__}: {e}"} for c, per in pendientes[f]]
            hechas += len(pendientes[f])
            continue
        for c, per in pendientes[f]:
            previo = hechos.get((c.sheet_id, per, f"{f:%Y-%m-%d}"))
            hechas += 1
            try:
                r = generar_uno(gc, sesion, c, f, app, subs.get(per, carpeta), log, per, decimales=dec)
                if previo:
                    _papelera(sesion, previo["id"])
                    r["estado"] = "reemplazado"
                resultados.append(r)
            except Exception as e:
                msg = f"{type(e).__name__}: {str(e)[:400]}"
                log(f"  ERROR {c.titulo} · {per} · {f:%d/%m/%Y}: {msg}")
                resultados.append({"archivo": c.titulo, "corte": f"{f:%Y-%m-%d}", "periodicidad": per, "error": msg})
    return resultados


TIPO_RANGO = "rango_db_formacion"
SUBCARPETA_RANGO = "Por rango"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def intervalo_texto(desde, hasta) -> str:
    d, h = pd.Timestamp(desde), pd.Timestamp(hasta)
    return (f"desde el {DIAS[d.weekday()]} {d:%d/%m/%Y} a las 00:00 hasta el {DIAS[h.weekday()]} {h:%d/%m/%Y} "
            "a las 23:59 (hora de Colombia)")


def validar_rango(desde, hasta, hoy=None) -> list[str]:
    from tcf10.ui import hoy_real
    hoy = pd.Timestamp(hoy or hoy_real()).normalize()
    errores = []
    if desde is None or hasta is None:
        return ["Elige la fecha de inicio y la de fin."]
    d, h = pd.Timestamp(desde).normalize(), pd.Timestamp(hasta).normalize()
    if h < d:
        errores.append("La fecha de fin no puede ser anterior a la de inicio.")
    if h >= hoy:
        errores.append(f"La fecha de fin puede ser máximo ayer ({(hoy - pd.Timedelta(days=1)):%d/%m/%Y}): el día de hoy "
                       "todavía no ha terminado.")
    return errores


def nombre_rango(c: Cohorte, desde, hasta) -> str:
    return (f"Base_Formación_TCF10_{etiqueta_cohorte(c.titulo)}_Rango_{pd.Timestamp(desde):%d-%m-%Y} 00.00_a_"
            f"{pd.Timestamp(hasta):%d-%m-%Y} 11.59 p.m.")


def _subcarpeta(sesion, carpeta: str, nombre: str) -> str:
    hay = _listar(sesion, f"'{carpeta}' in parents and trashed = false and mimeType = '{FOLDER}' and name = '{nombre}'",
                  "id")
    if hay:
        return hay[0]["id"]
    return _ok(sesion.post(DRIVE, params={"supportsAllDrives": "true", "fields": "id"},
                           json={"name": nombre, "mimeType": FOLDER, "parents": [carpeta]}, timeout=60))["id"]


def exportar_xlsx(sesion, file_id: str) -> bytes:
    r = sesion.get(f"{DRIVE}/{file_id}/export", params={"mimeType": XLSX}, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"Drive {r.status_code} al exportar a Excel: {r.text[:200]}")
    return r.content


def generar_rango(desde, hasta, solo: list[str] | None = None, log=print, decimales: int | None = None,
                  excel: bool = True) -> list[dict]:
    errores = validar_rango(desde, hasta)
    if errores:
        raise ValueError(" ".join(errores))
    desde, hasta = pd.Timestamp(desde).normalize(), pd.Timestamp(hasta).normalize()
    carpeta = carpeta_cortes()
    if not carpeta:
        raise RuntimeError("Falta la carpeta de cortes: agrega DB_FORMACION_CARPETA_CORTES en el .env o los Secrets.")
    gc, sesion = conexiones()
    destino = _subcarpeta(sesion, carpeta, SUBCARPETA_RANGO)
    lista = [c for c in cohortes(gc, hasta, log) if not solo or c.sheet_id in solo]
    dec = D.decimales_icp(decimales)
    texto = intervalo_texto(desde, hasta)
    log(f"Reconstruyendo los datos {texto}…")
    app = D.datos_app(hasta, al_corte=True, desde=desde)
    resultados = []
    for c in lista:
        marca = pd.Timestamp.now(tz=TZ).strftime("%Y-%m-%d %H:%M")
        nombre = nombre_rango(c, desde, hasta)
        props = {"tcf10_tipo": TIPO_RANGO, "tcf10_origen": c.sheet_id, "tcf10_desde": f"{desde:%Y-%m-%d}",
                 "tcf10_hasta": f"{hasta:%Y-%m-%d}", "tcf10_version": VERSION_CORTE}
        try:
            copia = _copiar(sesion, c.sheet_id, destino, nombre, props,
                            f"Reporte por rango {texto}, generado el {marca} con los datos del tablero TCF10. "
                            "Archivo congelado en valores: no se actualiza.")
            try:
                libro = gc.open_by_key(copia["id"])
                ws = D.hoja_seguimiento(libro)
                D.quitar_columnas_viejas(ws)
                res = D.escribir_seguimiento(ws, app, hasta, fin_semana8=c.fin_semana8, decimales=dec)
                D._control(libro, res.pop("_sin_cruce"), hasta, titulo=f"Reporte por rango {texto} · generado {marca}")
                problemas, generales = res.pop("_validacion", []), res.pop("_generales", [])
                res.pop("_icp", None)
                quitar_pestana(libro, D.PESTANA_ICP)
                avisos = res.pop("avisos", []) + fijar_hoy_y_congelar(libro, hasta)
                D.enlazar(ws, res.pop("_enlaces", []))
            except Exception:
                _papelera(sesion, copia["id"])
                raise
            from tcf10 import validacion as V
            V.registrar([V.entrada("Rango", c.sheet_id, f"{c.titulo} · {nombre}", problemas,
                                   corte=f"{desde:%Y-%m-%d}_{hasta:%Y-%m-%d}", url=copia.get("webViewLink", ""),
                                   personas=res["personas"], generales=generales, file_id=copia["id"],
                                   version=VERSION_CORTE)], sesion=sesion, log=log)
            r = {"archivo": c.titulo, "nombre": nombre, "url": copia.get("webViewLink"), "intervalo": texto,
                 "personas": res["personas"], "sin_cruce": res["sin_cruce"], "avisos": avisos,
                 "revisar": len(problemas) + len(generales), "resumen_validacion": V.resumen(problemas)}
            if excel:
                try:
                    r["xlsx"] = exportar_xlsx(sesion, copia["id"])
                except Exception as e:
                    r["avisos"] = avisos + [f"No pude preparar el Excel: {type(e).__name__}: {str(e)[:150]}"]
            log(f"  ✔ {nombre}: {res['personas']} personas · {copia.get('webViewLink', '')}")
            resultados.append(r)
        except Exception as e:
            msg = f"{type(e).__name__}: {str(e)[:400]}"
            log(f"  ERROR {c.titulo}: {msg}")
            resultados.append({"archivo": c.titulo, "intervalo": texto, "error": msg})
    return resultados


def estado(hasta=None, log=lambda *_: None) -> tuple[list[Cohorte], dict, dict]:
    gc, sesion = conexiones()
    carpeta = carpeta_cortes()
    subs = subcarpetas(sesion, carpeta, crear=False) if carpeta else {}
    hasta = pd.Timestamp(hasta).normalize() if hasta is not None else ultimo_dia_cumplido()
    return cohortes(gc, hasta, log), (existentes(sesion, carpeta, subs) if carpeta else {}), subs
