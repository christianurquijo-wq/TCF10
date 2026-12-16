from __future__ import annotations

import re

import pandas as pd

from tcf10 import config as C

DISCAPACIDAD, CONECTIVIDAD, ESTUDIA_TRABAJA, NINGUNA = "Discapacidad", "Conectividad", "Estudia o trabaja", "Ninguna"
PRIORIDAD = [DISCAPACIDAD, CONECTIVIDAD, ESTUDIA_TRABAJA, NINGUNA]

DISPOSITIVO_PROPIO = ("PROPIO", "PROPIA", "PERSONAL", "EN CASA DONDE VIVE")
DISPOSITIVO_AJENO = ("PRESTAD", "NINGUNO", "NINGUN DISPOSITIVO", "NO CUENTA", "PUBLICA", "BIBLIOTECA", "COLEGIO",
                     "OTRA PERSO")
CONEXION_PROPIA = ("HOGAR", "EN CASA", "EN SU CASA", "MOVIL PROPIA", "PERSONAL", "PLAN O RECARGAS", "CONEXION FIJA",
                   "FIBRA OPTICA", "ADSL", "CABLE")
CONEXION_AJENA = ("VECINO", "FAMILIAR", "CONOCIDO", "OTRA PERSO", "PUBLICA", "PUBLICO", "COMUNITARIA", "COMUNALES",
                  "BIBLIOTECA", "COLEGIO", "ESPACIO PUBLICO", "CAFE INTERNET", "NO CUENTA", "NO SE CONECTA",
                  "NINGUNO")


def _plano(v) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(v if v is not None else "")).encode("ascii", "ignore").decode()
    return " ".join(t.upper().split())


def _partes(v) -> list[str]:
    out = []
    for p in re.split(r"[;,]", str(v if v is not None else "")):
        p = re.sub(r"^\s*\d+\s*[.)]\s*", "", p)
        p = _plano(p)
        if p and p not in ("SIN INFORMACION", "NAN", "NONE", "NA", "N A", "#N/A", "N/A"):
            out.append(p)
    return out


def _tipo(partes: list[str], propios: tuple, ajenos: tuple) -> tuple[bool, bool]:
    ajeno = [any(a in p for a in ajenos) for p in partes]
    propio = [(not aj) and any(x in p for x in propios) for p, aj in zip(partes, ajeno)]
    return any(propio), any(ajeno)


def conectividad(medio, dispositivo) -> tuple[bool, str]:
    dp, da = _tipo(_partes(dispositivo), DISPOSITIVO_PROPIO, DISPOSITIVO_AJENO)
    cp, ca = _tipo(_partes(medio), CONEXION_PROPIA, CONEXION_AJENA)
    motivos = []
    if da and not dp:
        motivos.append("sin dispositivo propio")
    if ca and not cp:
        motivos.append("sin conexión propia")
    return bool(motivos), " y ".join(motivos)


def _si(v) -> bool:
    return _plano(re.sub(r"^\s*\d+\s*[.)]\s*", "", str(v if v is not None else ""))) in ("SI", "S")


def clasificar(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    disc = out["discapacidad"].astype(str).eq("Sí")
    con = [conectividad(m, d) for m, d in zip(out["medio_internet"], out["dispositivo_internet"])]
    out["conectividad_barrera"] = [c[0] for c in con]
    out["Detalle conectividad"] = [c[1] for c in con]
    est, trab = out["estudia"].map(_si), out["trabaja"].map(_si)
    out["Detalle estudia o trabaja"] = [("Estudia y trabaja" if e and t else "Estudia" if e else "Trabaja" if t else "")
                                        for e, t in zip(est, trab)]
    banderas = pd.DataFrame({DISCAPACIDAD: disc.values, CONECTIVIDAD: out["conectividad_barrera"].values,
                             ESTUDIA_TRABAJA: (est | trab).values}, index=out.index)
    out["Barreras identificadas"] = banderas.apply(lambda f: "; ".join(k for k in PRIORIDAD[:3] if f[k]) or NINGUNA,
                                                   axis=1)
    out["Número de barreras"] = banderas.sum(axis=1).astype(int)
    out["Barrera"] = banderas.apply(lambda f: next((k for k in PRIORIDAD[:3] if f[k]), NINGUNA), axis=1)
    return out.drop(columns=["conectividad_barrera"])


def base(hoy: pd.Timestamp | None = None) -> pd.DataFrame:
    from tcf10 import base_atenea as B
    from tcf10 import data, looker, metrics
    from tcf10.ui import hoy_real
    hoy = pd.Timestamp(hoy or hoy_real()).normalize()
    benef, avance, cohortes, demo = data.cargar()
    if demo:
        raise RuntimeError("La app está en modo demostración: no hay datos reales.")
    df = metrics.preparar(benef, avance, cohortes, hoy)
    df = df[df["enrolado"]].drop(columns=[c for c in ("nombre_completo", "tipo_documento", "documento") if c in df])
    crudo = data._formalizacion_cruda()
    por_plano = {B._plano(c): c for c in crudo.columns}

    def col(nombre):
        c = por_plano.get(B._plano(nombre))
        return crudo[c].astype("string").fillna("").str.strip() if c else pd.Series("", index=crudo.index)

    contacto = pd.DataFrame({"huella": B.huella(col("NUMERO_DOCUMENTO")), "correo": col("CORREO"),
                             "telefono": col("TELEFONO_PRINCIPAL"), "telefono_2": col("TELEFONO_SECUNDARIO")})
    contacto = contacto.dropna(subset=["huella"]).drop_duplicates("huella")
    p = (df.merge(data.identidades(), on="huella", how="left")
           .merge(looker.caracterizacion_extra(crudo, hoy), on="huella", how="left")
           .merge(contacto, on="huella", how="left"))
    for c in ("medio_internet", "dispositivo_internet", "estudia", "trabaja"):
        p[c] = p[c].fillna(C.SIN_INFO)
    orig = pd.DataFrame({"huella": B.huella(col("NUMERO_DOCUMENTO")),
                         "_medio": col("SDIS_MEDIO_CONEXION_INTERNET"), "_disp": col("SDIS_DISPOSITIVO_INTERNET")})
    p = p.merge(orig.dropna(subset=["huella"]).drop_duplicates("huella"), on="huella", how="left")
    clas = clasificar(p.assign(medio_internet=p["_medio"], dispositivo_internet=p["_disp"]))
    reg = pd.to_numeric(p["sesiones_registradas"], errors="coerce")
    salida = pd.DataFrame({
        "Tipo de documento": p["tipo_documento"], "Número de documento": p["documento"],
        "Nombre completo": p["nombre_completo"], "Correo": p["correo"], "Teléfono": p["telefono"],
        "Teléfono 2": p["telefono_2"],
        "Localidad": p["localidad"], "Zona": p["zona"], "Estrato": p["estrato"], "Sexo": p["sexo"],
        "Edad": p["edad"], "Rango de edad": p["rango_edad"], "Estado civil": p["estado_civil"],
        "Tiene hijos": p["tiene_hijos"], "Rol de cuidado": p["rol_cuidado"], "Nivel educativo": p["nivel_educativo"],
        "Estudia actualmente": p["estudia"], "Trabaja actualmente": p["trabaja"],
        "Medio de conexión a internet": p["_medio"].replace("", C.SIN_INFO),
        "Dispositivo de acceso a internet": p["_disp"].replace("", C.SIN_INFO),
        "Presenta discapacidad": p["discapacidad"], "Tipo de discapacidad": p["tipo_discapacidad"],
        "Cohorte": p["cohorte"], "Programa": p["perfil"], "Nivel": p["nivel"], "Grupo": p["grupo"],
        "Franja": p.get("franja"),
        "Barreras identificadas": clas["Barreras identificadas"], "Número de barreras": clas["Número de barreras"],
        "Detalle conectividad": clas["Detalle conectividad"],
        "Detalle estudia o trabaja": clas["Detalle estudia o trabaja"],
        "Barrera": clas["Barrera"],
        "Nivel de riesgo": p["riesgo"],
        "ICP (%)": (pd.to_numeric(p["pct_esperado"], errors="coerce") * 100).round(1),
        "Horas completadas": p["horas_validas"].round(1),
        "% asistencia": (pd.to_numeric(p["sesiones_asistidas"], errors="coerce") * 100
                         / reg.where(reg > 0)).round(1),
    })
    orden_b = {b: i for i, b in enumerate(PRIORIDAD)}
    orden_r = {e: i for i, e in enumerate(C.ORDEN_ESTADOS)}
    return (salida.assign(_b=salida["Barrera"].map(orden_b), _r=salida["Nivel de riesgo"].map(orden_r))
                  .sort_values(["_b", "_r", "Localidad", "Nombre completo"], na_position="last")
                  .drop(columns=["_b", "_r"]).reset_index(drop=True))
