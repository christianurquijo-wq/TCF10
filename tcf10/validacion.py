from __future__ import annotations

import json

import pandas as pd

ESTADOS_ATENEA_DEFECTO = ["En Formación", "En Seguimiento", "En Riesgo Deserción Bajo", "En Riesgo Deserción Alto",
                          "Matriculado Inactivo", "Aprobado Operador", "No Aprobado", "Abandono de Formación"]
CAMPOS = {
    "grupo": "GRUPO DE FORMACIÓN", "inicio": "FECHA_INICIO_FORMACIÓN", "fin": "FECHA_FIN_FORMACIÓN",
    "sinc": "SÍNCRONO (35%)", "asinc": "ASÍNCRONO (65%)", "pct": "PORCENTAJE_AVANCE_FORMACIÓN", "icp": "ICP",
    "estado": "ESTADO_ESTUDIANTE"}
ARCHIVO = "validacion_reportes_tcf10.json"
MARCA = "validacion_reportes_tcf10"
MAX_FILAS = 500


def estados_autorizados() -> list[str]:
    try:
        from tcf10 import ajustes
        return ajustes.lista("TCF10_ESTADOS_ATENEA") or list(ESTADOS_ATENEA_DEFECTO)
    except Exception:
        return list(ESTADOS_ATENEA_DEFECTO)


def _vacio(v) -> bool:
    if v is None:
        return True
    if isinstance(v, str):
        return not v.strip()
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def _es_numero(v) -> bool:
    try:
        float(str(v).replace(",", "."))
        return True
    except (TypeError, ValueError):
        return False


def problemas_fila(vals: dict, id_sis, en_base: bool, autorizados: set[str], plano) -> list[str]:
    out = []
    if not en_base:
        out.append("No está en la base del tablero")
    elif _vacio(id_sis) or not _es_numero(id_sis) or float(id_sis) <= 0:
        out.append("Sin ID SIS (no cruza con el SIS)")
    for k, nombre in CAMPOS.items():
        if k not in vals:
            continue
        v = vals[k]
        if k == "estado":
            if _vacio(v):
                out.append(f"{nombre} vacío")
            elif plano(v) not in autorizados:
                out.append(f"Estado no autorizado por ATENEA: «{v}»")
        elif _vacio(v):
            out.append(f"{nombre} vacío")
        elif k == "icp" and not _es_numero(v):
            out.append(f"ICP no numérico: «{v}»")
    return out


def resumen(problemas: list[dict]) -> str:
    conteo: dict[str, int] = {}
    for p in problemas:
        for m in str(p.get("problemas", "")).split("; "):
            if m:
                clave = m.split(": «")[0]
                conteo[clave] = conteo.get(clave, 0) + 1
    detalle = ", ".join(f"{n} × {m}" for m, n in sorted(conteo.items(), key=lambda x: -x[1]))
    return f"{len(problemas)} registro(s): {detalle}" if problemas else "sin problemas"


def clave(tipo: str, sheet_id: str, corte: str = "") -> str:
    return f"{tipo}|{sheet_id}|{corte}"


def _buscar(sesion, carpeta: str) -> str | None:
    from tcf10 import cortes
    q = (f"'{carpeta}' in parents and trashed = false and "
         f"appProperties has {{ key='tcf10_tipo' and value='{MARCA}' }}")
    f = cortes._listar(sesion, q, "id")
    return f[0]["id"] if f else None


def leer(sesion=None) -> dict:
    from tcf10 import cortes
    carpeta = cortes.carpeta_cortes()
    if not carpeta:
        return {}
    sesion = sesion or cortes.conexiones()[1]
    fid = _buscar(sesion, carpeta)
    if not fid:
        return {}
    r = sesion.get(f"{cortes.DRIVE}/{fid}", params={"alt": "media", "supportsAllDrives": "true"}, timeout=60)
    if r.status_code >= 400 or not r.text.strip():
        return {}
    return json.loads(r.text).get("reportes", {})


def registrar(entradas: list[dict], sesion=None, log=print) -> None:
    if not entradas:
        return
    try:
        from tcf10 import cortes
        carpeta = cortes.carpeta_cortes()
        if not carpeta:
            log("  AVISO sin DB_FORMACION_CARPETA_CORTES no se guarda la validación (el banner no la verá).")
            return
        sesion = sesion or cortes.conexiones()[1]
        actual = leer(sesion)
        for e in entradas:
            actual[e["clave"]] = e
        cuerpo = json.dumps({"actualizado": pd.Timestamp.now(tz=cortes.TZ).strftime("%Y-%m-%d %H:%M"),
                             "reportes": actual}, ensure_ascii=False, default=str).encode("utf-8")
        fid = _buscar(sesion, carpeta)
        subir = "https://www.googleapis.com/upload/drive/v3/files"
        if fid:
            cortes._ok(sesion.patch(f"{subir}/{fid}", params={"uploadType": "media", "supportsAllDrives": "true"},
                                    data=cuerpo, headers={"Content-Type": "application/json"}, timeout=60))
        else:
            meta = {"name": ARCHIVO, "parents": [carpeta], "mimeType": "application/json",
                    "appProperties": {"tcf10_tipo": MARCA},
                    "description": "Validación de los reportes de formación para ATENEA (lo lee la app TCF10)."}
            limite = "tcf10validacion"
            cuerpo_mp = (f"--{limite}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                         f"--{limite}\r\nContent-Type: application/json\r\n\r\n").encode("utf-8") + cuerpo + \
                f"\r\n--{limite}--".encode("utf-8")
            cortes._ok(sesion.post(subir, params={"uploadType": "multipart", "supportsAllDrives": "true"},
                                   data=cuerpo_mp, headers={"Content-Type": f"multipart/related; boundary={limite}"},
                                   timeout=60))
    except Exception as e:
        log(f"  AVISO no se pudo guardar la validación: {type(e).__name__}: {str(e)[:200]}")


def entrada(tipo: str, sheet_id: str, archivo: str, problemas: list[dict], corte: str = "", url: str = "",
            personas: int = 0, generales: list[str] | None = None) -> dict:
    from tcf10 import cortes
    return {"clave": clave(tipo, sheet_id, corte), "tipo": tipo, "sheet_id": sheet_id, "archivo": archivo,
            "corte": corte, "url": url or f"https://docs.google.com/spreadsheets/d/{sheet_id}/edit",
            "generado": pd.Timestamp.now(tz=cortes.TZ).strftime("%Y-%m-%d %H:%M"), "personas": int(personas),
            "total": len(problemas) + len(generales or []), "generales": list(generales or []),
            "problemas": problemas[:MAX_FILAS], "resumen": resumen(problemas)}
