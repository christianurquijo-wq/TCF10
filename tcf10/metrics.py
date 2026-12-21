from __future__ import annotations

import numpy as np
import pandas as pd

from tcf10 import config as C

NIVELES_RIESGO = C.EN_CURSO
VERSION = "2026-12-21 aprobado aunque la Formalización diga Retirado"


def _n(x) -> str:
    return f"{x:,.0f}".replace(",", ".")


def _marcados(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df:
        return pd.Series(False, index=df.index)
    def es_si(v) -> bool:
        if isinstance(v, (bool, np.bool_)):
            return bool(v)
        return isinstance(v, str) and v.strip().upper() in {"SI", "SÍ", "TRUE", "1", "X", "VERDADERO"}
    return pd.Series([es_si(v) for v in df[col].tolist()], index=df.index, dtype=bool)


def _hay_dato(df: pd.DataFrame, col: str) -> bool:
    return col in df and any(v is not None and v is not pd.NA and not (isinstance(v, float) and np.isnan(v)) for v in df[col].tolist())


def _redondear_pct(x: float | None) -> int | None:
    if x is None or pd.isna(x):
        return None
    return int(np.floor(x * 100 + 0.5))


def preparar(benef: pd.DataFrame, avance: pd.DataFrame, cohortes: pd.DataFrame,
             hoy: pd.Timestamp) -> pd.DataFrame:
    df = benef.merge(avance, on="id_sis", how="left").merge(cohortes, on="cohorte", how="left")
    for c in ("horas_sinc", "horas_asinc"):
        df[c] = pd.to_numeric(df.get(c), errors="coerce").fillna(0.0)
    df["horas_sinc_val"] = df["horas_sinc"].clip(upper=C.HORAS_SINCRONICAS)
    df["horas_asinc_val"] = df["horas_asinc"].clip(upper=C.HORAS_ASINCRONICAS)
    df["horas_validas"] = df["horas_sinc_val"] + df["horas_asinc_val"]
    df["pct_avance"] = df["horas_validas"] / C.HORAS_TOTALES
    df["enrolado"] = df["enrolado"].astype(bool)
    df["retirado"] = df["estado"].eq("Retirado")
    if "seg_disponible" not in df:
        df["seg_disponible"] = False
    df["seg_disponible"] = [v is True or (hasattr(v, "dtype") and bool(v)) for v in df["seg_disponible"]]
    df["abandono_confirmado"] = ([v is True or (hasattr(v, "dtype") and bool(v)) for v in df["abandono_confirmado"]]
                                 if "abandono_confirmado" in df else False)
    bloquea_retiro = df["retirado"] & ~pd.Series(df["seg_disponible"], index=df.index).astype(bool)
    df["culmino"] = df["enrolado"] & ~bloquea_retiro & (
        (df["horas_validas"] >= C.HORAS_CULMINACION - 1e-9) | df["estado"].eq("Culminado"))

    inicio = pd.to_datetime(df["fecha_inicio"])
    fin = pd.to_datetime(df["fecha_fin"])
    if "fi_grupo" in df:
        inicio = pd.to_datetime(df["fi_grupo"]).fillna(inicio)
        fin = pd.to_datetime(df["ff_grupo"]).fillna(fin)
    for c in ("sesiones_asistidas", "sesiones_registradas", "sesiones_a_la_fecha", "sesiones_totales"):
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    duracion = (fin - inicio).dt.days.clip(lower=1)
    transcurrido = ((hoy - inicio).dt.days / duracion).clip(lower=0, upper=1)
    for c, v in icp_columnas(df, hoy).items():
        df[c] = v
    df["avance_esperado_h"] = C.HORAS_TOTALES * df["linea_base"]
    df["ritmo"] = np.where(df["avance_esperado_h"] > 0, df["horas_validas"] / df["avance_esperado_h"], np.nan)
    df["transcurrido"] = transcurrido
    ultima = pd.to_datetime(df.get("ultima_actividad"), errors="coerce")
    referencia = ultima.fillna(inicio)
    df["dias_sin_actividad"] = (hoy - referencia).dt.days.clip(lower=0)
    df["dias_desde_inicio"] = (hoy - inicio).dt.days
    df["cohorte_iniciada"] = inicio <= hoy
    from tcf10 import icp
    fin_plan = pd.to_datetime(df["inicio_plan"], errors="coerce").map(
        lambda i: icp.fin_semana(i, icp.SEMANAS) if pd.notna(i) else pd.NaT)
    df["fin_formacion"] = pd.concat([fin, pd.to_datetime(fin_plan)], axis=1).max(axis=1)
    df["cohorte_cerrada"] = df["fin_formacion"] < hoy

    df["pct_esperado"] = pd.to_numeric(df.apply(avance_frente_esperado, axis=1), errors="coerce")
    df["icp"] = df["pct_esperado"]
    df["riesgo"] = df.apply(_riesgo, axis=1)
    df = tipificar(df, hoy)
    df = estrategia(df, hoy)
    df["prob_culminar"] = np.select(
        [df["culmino"], df["riesgo"].isin(C.PROB_CULMINAR)],
        [1.0, df["riesgo"].map(C.PROB_CULMINAR).fillna(0)], default=0.0)
    return df


def icp_columnas(df: pd.DataFrame, hoy: pd.Timestamp) -> pd.DataFrame:
    from tcf10 import icp
    try:
        from tcf10 import data
        tablas, inicios, origenes, _ = data.lineas_base()
    except Exception:
        tablas, inicios, origenes = {}, {}, {}
    return icp.columnas(df, hoy, tablas, inicios, origenes)


def linea_base_persona(f, fechas) -> list[float]:
    base = pd.DataFrame([{k: f.get(k) for k in ("cohorte", "perfil", "nivel", "fecha_inicio")}])
    return [float(icp_columnas(base, pd.Timestamp(x))["linea_base"].iloc[0]) for x in fechas]


def avance_frente_esperado(f: pd.Series) -> float | None:
    if f.get("en_sis") in (False,):
        return 0.0
    esperado = f.get("avance_esperado_h")
    if pd.isna(esperado) or esperado <= 0:
        return None
    return float(f["horas_validas"]) / float(esperado)


def _riesgo(f: pd.Series) -> str:
    if not f["enrolado"]:
        return C.NO_FORMALIZADO
    if f.get("seg_disponible") is True or f.get("seg_disponible") == True:
        if f["culmino"]:
            return C.APROBADO
        if f.get("abandono_confirmado"):
            return C.ABANDONO
        if not f["cohorte_iniciada"]:
            return C.POR_INICIAR
        if f["cohorte_cerrada"]:
            return C.NO_APROBADO
    else:
        if f["retirado"]:
            return C.ABANDONO
        if f["culmino"]:
            return C.APROBADO
        if not f["cohorte_iniciada"]:
            return C.POR_INICIAR
        if f["cohorte_cerrada"]:
            return C.ABANDONO if float(f["horas_validas"]) <= 0 else C.NO_APROBADO
    pct = f.get("pct_esperado")
    return C.EN_FORMACION if pct is None or pd.isna(pct) else C.estado_por_avance(pct)


def motivo_riesgo(f: pd.Series) -> str:
    if f.get("en_sis") in (False,):
        return "formalizado pero sin usuario en el SIS"
    icp = f.get("pct_esperado")
    if icp is None or pd.isna(icp):
        return "su grupo inicia hoy: aún no se espera avance"
    lb = float(f.get("linea_base") or 0)
    texto = (f"ICP {icp * 100:.0f} %: {f['horas_validas']:.1f} h ({f['horas_validas'] / C.HORAS_TOTALES * 100:.0f} %) "
             f"frente a {lb * 100:.0f} % del plan a hoy").replace(".", ",")
    if f.get("dias_sin_actividad", 0) >= 7:
        texto += f"; {int(f['dias_sin_actividad'])} días sin actividad"
    return texto


def pagos(df: pd.DataFrame) -> list[dict]:
    salida = []
    entregados = len(df)
    enrolados = int(df["enrolado"].sum())
    solo_sis = "fuente" in df and bool(df["fuente"].eq("sis").all())
    denominador = C.CUPOS_CONTRATADOS if solo_sis else (min(C.CUPOS_CONTRATADOS, entregados) or C.CUPOS_CONTRATADOS)
    todas_iniciadas = bool(len(df)) and bool(df["cohorte_iniciada"].all())
    todas_cerradas = bool(len(df)) and bool(df["cohorte_cerrada"].all())
    if solo_sis:
        salida.append(_indice("enrolamiento", enrolados, C.CUPOS_CONTRATADOS, medible=False,
                              detalle=f"{_n(enrolados)} estudiantes en el SIS frente a {_n(C.CUPOS_CONTRATADOS)} "
                                      "cupos. Se mide con la base que entrega Atenea."))
    else:
        salida.append(_indice("enrolamiento", enrolados, denominador, medible=entregados > 0, final=todas_iniciadas,
                              detalle=f"{_n(enrolados)} enrolados de {_n(denominador)} "
                                      f"({'cupos' if denominador == C.CUPOS_CONTRATADOS else 'entregados por Atenea'})"))

    culminados = int(df["culmino"].sum())
    proyectados = float(df.loc[df["enrolado"] & ~df["retirado"], "prob_culminar"].sum())
    tope = min(C.CUPOS_CONTRATADOS, max(enrolados, 1))
    maximo = C.VALOR_POR_CULMINADO * C.CUPOS_CONTRATADOS
    salida.append({
        "clave": "culminacion", "nombre": C.PAGOS["culminacion"]["nombre"],
        "actual": culminados / tope if enrolados else None, "meta": None, "cumple": None,
        "monto_maximo": maximo,
        "monto_actual": C.VALOR_POR_CULMINADO * min(culminados, C.CUPOS_CONTRATADOS),
        "monto_proyectado": C.VALOR_POR_CULMINADO * min(proyectados, C.CUPOS_CONTRATADOS),
        "culminados": culminados, "proyectados": proyectados,
        "detalle": f"{_n(culminados)} culminaron · proyección {_n(proyectados)}",
        "medible": enrolados > 0, "estado": "En curso" if enrolados else "Sin datos",
    })

    certificados = int(_marcados(df[df["culmino"]], "certificado").sum())
    hay_cert = _hay_dato(df, "certificado")
    salida.append(_indice("exito", certificados, culminados, medible=bool(hay_cert and culminados),
                          final=todas_cerradas,
                          detalle=f"{_n(certificados)} certificados de {_n(culminados)} que culminaron"))

    base_tml = df[df["poblacion"].eq("Abierta") & df["culmino"]
                  & df["lab_inicio"].isin(["Desempleado", "No formal"])]
    formales = int(_marcados(base_tml, "formal_t3").sum())
    hay_pila = _hay_dato(df, "formal_t3")
    salida.append(_indice("tml", formales, len(base_tml), medible=bool(hay_pila and len(base_tml)),
                          final=todas_cerradas,
                          detalle=f"{_n(formales)} formales en PILA de {_n(len(base_tml))} (convocatoria abierta)"))
    return salida


def _indice(clave: str, numerador: int, denominador: int, medible: bool, detalle: str,
            final: bool = False) -> dict:
    p = C.PAGOS[clave]
    valor = numerador / denominador if denominador else None
    alcanzado = _redondear_pct(valor) if medible else None
    meta = int(round(p["indice_ofertado"] * 100))
    logrado = medible and alcanzado is not None and alcanzado >= meta
    cumple = True if logrado else (False if (medible and final) else None)
    estado = ("Cumplido" if logrado else "No cumplido" if cumple is False
              else "En curso" if medible else "Sin datos")
    monto = p["pct_contrato"] * C.VALOR_CONTRATO
    faltan = None
    if denominador and not cumple:
        faltan = max(0, int(np.ceil((meta - 0.5) / 100 * denominador)) - numerador)
    return {"clave": clave, "nombre": p["nombre"], "actual": valor, "alcanzado_pct": alcanzado,
            "meta": p["indice_ofertado"], "cumple": cumple, "monto_maximo": monto,
            "monto_actual": monto if cumple else 0.0, "monto_proyectado": None,
            "faltan": faltan, "detalle": detalle, "medible": medible, "estado": estado}


def resumen_dinero(lista: list[dict]) -> dict:
    total = sum(p["monto_maximo"] for p in lista)
    asegurado = sum(p["monto_actual"] for p in lista)
    return {"total": total, "asegurado": asegurado, "en_juego": total - asegurado}


def por_cohorte(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("cohorte").agg(
        entregados=("id_sis", "size"), enrolados=("enrolado", "sum"), retirados=("retirado", "sum"),
        culminados=("culmino", "sum"), horas_promedio=("horas_validas", "mean"),
        riesgo_alto=("riesgo", lambda s: int(s.eq(C.RIESGO_ALTO).sum())),
        riesgo_bajo=("riesgo", lambda s: int(s.eq(C.RIESGO_BAJO).sum())),
        inactivos=("riesgo", lambda s: int(s.eq(C.INACTIVO).sum())),
        fecha_inicio=("fecha_inicio", "first"), fecha_fin=("fecha_fin", "first")).reset_index()
    g["pct_enrolados"] = g["enrolados"] / g["entregados"]
    g["pct_culminados"] = np.where(g["enrolados"] > 0, g["culminados"] / g["enrolados"], np.nan)
    if bool(df["seg_disponible"].any()) if "seg_disponible" in df else False:
        conf = df[df["enrolado"]].groupby("cohorte")["riesgo"].apply(lambda s: int(s.eq(C.ABANDONO).sum()))
        g["retirados"] = g["cohorte"].map(conf).fillna(0).astype(int)
    g["desercion"] = np.where(g["enrolados"] > 0, g["retirados"] / g["enrolados"], np.nan)
    return g


def alertas_seguimiento(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["id_sis", "grupo", "gestor", "estado_seguimiento", "alerta"]
    if "seg_disponible" not in df or not bool(df["seg_disponible"].any()):
        return pd.DataFrame(columns=cols)
    filas = []
    for _, f in df[df["enrolado"]].iterrows():
        gestor = f.get("seg_gestor") or f.get("gestor")
        base = {"id_sis": f["id_sis"], "grupo": f.get("grupo"), "gestor": gestor,
                "estado_seguimiento": f.get("seg_estado") or "Sin estado"}
        if f.get("abandono_confirmado"):
            if f.get("seg_faltante"):
                filas.append({**base, "alerta": f"{f['seg_estado']} sin {f['seg_faltante']}"})
            if f["culmino"]:
                filas.append({**base, "alerta": f"Marcado {f['seg_estado']} pero ya tiene 63 h: cuenta como "
                                                f"{C.APROBADO}"})
        elif f["retirado"]:
            filas.append({**base, "alerta": "Desistido en Formalización sin Abandono ni Retiro en el seguimiento: "
                                            "no cuenta como abandono"})
        if not f.get("seg_en_hoja", True):
            filas.append({**base, "alerta": "No aparece en el seguimiento interno (ID SIS no encontrado)"})
    return pd.DataFrame(filas, columns=cols)


def activos(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["enrolado"] & df["estado"].isin(C.ESTADOS_ACTIVOS) & ~df["culmino"]]


def grupos(df: pd.DataFrame) -> pd.DataFrame:
    base = df[df["enrolado"] & ~df["retirado"]]

    def moda(s: pd.Series):
        v = s.dropna().astype(str)
        v = v[v.ne("Sin dato")]
        return v.mode().iloc[0] if len(v) else "Sin dato"
    g = base.groupby(["cohorte", "grupo"], dropna=False).agg(
        perfil=("perfil", moda), nivel=("nivel", moda), docente=("docente", moda), gestor=("gestor", moda),
        franja=("franja", moda), integrantes=("id_sis", "size"),
        activos=("estado", lambda s: int(s.isin(C.ESTADOS_ACTIVOS).sum())),
        culminados=("culmino", "sum"), horas_promedio=("horas_validas", "mean"),
        riesgo_alto=("riesgo", lambda s: int(s.isin([C.RIESGO_ALTO, C.INACTIVO]).sum()))).reset_index()
    g["excede_maximo"] = g["activos"] > C.MAX_ACTIVOS_POR_GRUPO
    return g.sort_values(["cohorte", "grupo"])


def docentes(df: pd.DataFrame) -> pd.DataFrame:
    base = df[df["enrolado"] & ~df["retirado"] & df["docente"].ne("Sin dato")]
    d = base.groupby(["docente", "cohorte"]).agg(
        grupos=("grupo", "nunique"), gestores=("gestor", "nunique"), franjas=("franja", "nunique"),
        activos=("estado", lambda s: int(s.isin(C.ESTADOS_ACTIVOS).sum()))).reset_index()
    d["alerta"] = np.select(
        [d["grupos"] > C.MAX_GRUPOS_POR_DOCENTE, d["gestores"] < C.MIN_GESTORES_POR_DOCENTE],
        [f"Más de {C.MAX_GRUPOS_POR_DOCENTE} grupos simultáneos", "Sin gestor asignado"], default="")
    return d.sort_values(["cohorte", "docente"])


def alertas_equipo(df: pd.DataFrame) -> list[str]:
    msgs = []
    g, d = grupos(df), docentes(df)
    for _, r in g[g["excede_maximo"]].iterrows():
        msgs.append(f"Grupo {r['grupo']} ({r['cohorte']}) tiene {r['activos']} activos: máximo "
                    f"{C.MAX_ACTIVOS_POR_GRUPO} por grupo acordado con Atenea ({r['activos'] - C.MAX_ACTIVOS_POR_GRUPO} de más).")
    for _, r in d[d["alerta"] != ""].iterrows():
        msgs.append(f"{r['docente']} · {r['cohorte']}: {r['alerta'].lower()}.")
    if "en_sis" in df:
        sin = int((df["enrolado"] & ~df["retirado"] & ~df["en_sis"].astype(bool)).sum())
        if sin:
            msgs.insert(0, f"{sin} personas formalizadas no tienen usuario en el SIS (no se encontró su documento): "
                           "no pueden registrar asistencia ni avance.")
    base = df[df["enrolado"] & ~df["retirado"] & df["franja"].ne("Sin dato")]
    for coh, s in base.groupby("cohorte")["franja"]:
        if s.nunique() < C.MIN_FRANJAS:
            msgs.append(f"{coh}: {s.nunique()} franja(s) horaria(s); el contrato pide mínimo {C.MIN_FRANJAS}.")
    return msgs


def tipificar(df: pd.DataFrame, hoy: pd.Timestamp) -> pd.DataFrame:
    df = df.copy()
    sinc, asinc = df["horas_sinc_val"], df["horas_asinc_val"]
    falta_sinc = (C.HORAS_CULMINACION - C.HORAS_ASINCRONICAS - sinc).clip(lower=0)
    df["clases_faltantes"] = np.ceil(falta_sinc / C.HORAS_POR_SESION - 1e-9).astype(int)
    restantes = (df["sesiones_totales"] - df["sesiones_a_la_fecha"]).clip(lower=0) \
        if "sesiones_totales" in df else pd.Series(np.nan, index=df.index)
    restantes = restantes.where(~df["cohorte_cerrada"], 0)
    df["sesiones_restantes"] = restantes
    sinc_max = (sinc + restantes.fillna(np.inf) * C.HORAS_POR_SESION).clip(upper=C.HORAS_SINCRONICAS)
    df["max_alcanzable_h"] = np.where(restantes.notna(), sinc_max + C.HORAS_ASINCRONICAS, np.nan)
    df["faltan_h"] = (C.HORAS_CULMINACION - df["horas_validas"]).clip(lower=0).round(1)
    sinc_meta = (sinc + df["clases_faltantes"] * C.HORAS_POR_SESION).clip(upper=C.HORAS_SINCRONICAS)
    df["faltan_plataforma_h"] = (C.HORAS_CULMINACION - sinc_meta - asinc).clip(lower=0,
                                                                              upper=C.HORAS_ASINCRONICAS).round(1)
    activo = df["enrolado"] & ~df["retirado"] & ~df["culmino"]
    df["no_alcanza"] = activo & (df["cohorte_cerrada"] | (restantes.notna() & (df["clases_faltantes"] > restantes)))
    df["tipo_ruta"] = np.select(
        [df["culmino"], df["no_alcanza"], df["clases_faltantes"] >= 2, df["clases_faltantes"] == 1],
        ["Ya aprobó", "No alcanza", "2 clases + plataforma", "1 clase + plataforma"], default="Solo plataforma")
    df.loc[~df["enrolado"] | df["retirado"], "tipo_ruta"] = None

    en_curso = activo & df["cohorte_iniciada"] & ~df["cohorte_cerrada"]
    ultima_plat = pd.to_datetime(df["ultima_plataforma"], errors="coerce") if "ultima_plataforma" in df \
        else pd.Series(pd.NaT, index=df.index)
    dias_plat = (hoy - ultima_plat).dt.days
    cero = (df["horas_asinc"] <= 0) & (df["dias_desde_inicio"] >= C.DIAS_SIN_PLATAFORMA)
    inactivo = dias_plat >= C.DIAS_SIN_PLATAFORMA
    df["dias_sin_plataforma"] = dias_plat
    df["sin_plataforma"] = en_curso & (cero | inactivo.fillna(False))
    df["critico"] = df["sin_plataforma"] | (df["no_alcanza"] & ~df["cohorte_cerrada"])

    def motivo(f: pd.Series) -> str:
        partes = []
        if f["no_alcanza"]:
            partes.append(f"su grupo cerró con {f['horas_validas']:.1f} h".replace(".", ",") if f["cohorte_cerrada"]
                          else f"le faltan {int(f['clases_faltantes'])} clases y quedan {int(f['sesiones_restantes'])}")
        if f["sin_plataforma"]:
            if f["horas_asinc"] <= 0:
                partes.append("0 h en plataforma")
            elif pd.notna(f["dias_sin_plataforma"]):
                partes.append(f"{int(f['dias_sin_plataforma'])} días sin entrar a la plataforma")
        return "; ".join(partes)
    df["motivo_critico"] = df.apply(motivo, axis=1) if len(df) else pd.Series(dtype=str)
    return df


def estrategia(df: pd.DataFrame, hoy: pd.Timestamp) -> pd.DataFrame:
    df = df.copy()
    n = len(df)
    inicio = hoy - pd.to_timedelta(df["dias_desde_inicio"].fillna(0), unit="D")
    vacio = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")

    def _dias(col: str) -> pd.Series:
        ult = pd.to_datetime(df[col], errors="coerce") if col in df else vacio
        ult = ult.where(ult.dt.normalize() <= hoy)
        ref = pd.concat([ult, inicio - pd.Timedelta(days=1)], axis=1).max(axis=1)
        return (hoy - ref.dt.normalize()).dt.days.clip(lower=0)

    df["dias_sin_conexion"] = _dias("ultimo_ingreso")
    df["dias_sin_consumo"] = _dias("ultimo_completado")
    dias = df[["dias_sin_conexion", "dias_sin_consumo"]].max(axis=1)
    perdidas = (df["sesiones_a_la_fecha"] - df["sesiones_asistidas"]).clip(lower=0)
    df["sesiones_sin_asistencia"] = perdidas
    retiro = df["abandono_confirmado"].astype(bool) if "abandono_confirmado" in df else pd.Series(False, index=df.index)
    no_alc = df["no_alcanza"].astype(bool) if "no_alcanza" in df else pd.Series(False, index=df.index)

    aplica = df["enrolado"] & ~df["retirado"] & ~df["culmino"] & df["cohorte_iniciada"] & ~df["cohorte_cerrada"]
    alto = (dias >= C.ESTRATEGIA_DIAS_ALTO) | (perdidas >= C.ESTRATEGIA_SESIONES_ALTO) | no_alc | retiro
    medio = (dias > C.ESTRATEGIA_DIAS_BAJO) | (perdidas >= C.ESTRATEGIA_SESIONES_MEDIO)
    nivel = np.select([alto, medio], [C.NIVEL_ALTO, C.NIVEL_MEDIO], default=C.NIVEL_BAJO)
    df["nivel_estrategia"] = pd.Series(np.where(aplica, nivel, None), index=df.index, dtype=object)
    fuera = np.select([~df["enrolado"], df["retirado"], df["culmino"], ~df["cohorte_iniciada"]],
                      ["No enrolado", "Retirado", "Aprobado", "Grupo sin iniciar"], default="Grupo cerrado")
    df["situacion_estrategia"] = np.where(aplica, nivel, fuera) if n else pd.Series(dtype=object)

    def criterio(i) -> str:
        if not aplica.loc[i]:
            return ""
        partes = []
        d, p = dias.loc[i], perdidas.loc[i]
        dc, dk = df.at[i, "dias_sin_conexion"], df.at[i, "dias_sin_consumo"]
        if pd.notna(d) and d > C.ESTRATEGIA_DIAS_BAJO:
            que = ("sin conexión ni consumo" if dc == dk else
                   "sin conexión" if dc > dk else "sin consumo de contenido")
            partes.append(f"{int(d)} días {que}")
        if pd.notna(p) and p >= C.ESTRATEGIA_SESIONES_MEDIO:
            partes.append(f"{int(p)} sesión sin asistencia" if p == 1 else f"{int(p)} sesiones sin asistencia")
        if no_alc.loc[i]:
            partes.append("su avance ya no permite llegar al 70 %")
        if retiro.loc[i]:
            partes.append(f"manifestó retiro ({df.at[i, 'seg_estado'] if 'seg_estado' in df else 'seguimiento'})")
        return "; ".join(partes) or f"se conectó y consumió contenido en los últimos {C.ESTRATEGIA_DIAS_BAJO} días"

    df["criterio_estrategia"] = [criterio(i) for i in df.index] if n else pd.Series(dtype=object)
    df["accion_estrategia"] = df["nivel_estrategia"].map(C.ACCION_ESTRATEGIA)
    return df


def por_nivel(df: pd.DataFrame) -> pd.DataFrame:
    sub = df[df["nivel_estrategia"].notna()] if "nivel_estrategia" in df else df.iloc[0:0]
    t = sub["nivel_estrategia"].value_counts().reindex(C.NIVELES_ESTRATEGIA, fill_value=0)
    total = int(t.sum())
    return pd.DataFrame({"nivel": t.index, "personas": t.values,
                         "pct": [v / total if total else 0.0 for v in t.values]})


def feedback(df: pd.DataFrame, fb: pd.DataFrame, asis: pd.DataFrame, hoy: pd.Timestamp) -> pd.DataFrame:
    df = df.copy()
    tot = C.FEEDBACKS_TOTAL
    hechos_por_id: dict[int, set] = {}
    for i, n in zip(fb["id_sis"], fb["n"]):
        if pd.notna(i):
            hechos_por_id.setdefault(int(i), set()).add(int(n))
    ids = [int(i) if pd.notna(i) else None for i in df["id_sis"]]
    for n in range(1, tot + 1):
        df[f"fb_{n}"] = [i is not None and n in hechos_por_id.get(i, ()) for i in ids]
    df["feedbacks_hechos"] = df[[f"fb_{n}" for n in range(1, tot + 1)]].sum(axis=1).astype(int)

    a = asis.copy()
    a["fecha"] = pd.to_datetime(a["fecha"], errors="coerce")
    clases = (a[a["fecha"] < pd.Timestamp(hoy).normalize()].groupby("grupo")["session_id"].nunique()
              .clip(upper=tot).to_dict())
    activo = df["enrolado"] & ~df["retirado"] & df["cohorte_iniciada"]
    meta = [float(clases.get(str(g), 0)) if ok else np.nan for g, ok in zip(df["grupo"].astype(str), activo)]
    df["feedbacks_meta"] = pd.Series(meta, index=df.index)
    df["feedbacks_atraso"] = (df["feedbacks_meta"] - df["feedbacks_hechos"]).clip(lower=0)
    at = df["feedbacks_atraso"]
    df["estado_feedback"] = np.select(
        [df["feedbacks_meta"].isna(), df["feedbacks_meta"].eq(0), at.eq(0), at.eq(1), at.eq(2)],
        [None, "Aún no aplica", "Al día", "1 pendiente", "2 pendientes"], default="3 o más pendientes")
    df.loc[df["feedbacks_meta"].isna(), "estado_feedback"] = None
    hay_datos = len(fb) > 0
    en_curso = activo & ~df["culmino"] & ~df["cohorte_cerrada"]
    df["critico_feedback"] = hay_datos & en_curso & (at >= C.FEEDBACK_ATRASO_CRITICO)
    if "critico" in df:
        df["critico"] = df["critico"] | df["critico_feedback"]
        extra = [f"{int(p)} feedbacks pendientes (lleva {h} de {int(m)})" if c else ""
                 for c, p, h, m in zip(df["critico_feedback"], at.fillna(0), df["feedbacks_hechos"],
                                       df["feedbacks_meta"].fillna(0))]
        df["motivo_critico"] = ["; ".join(x for x in (m, e) if x) for m, e in zip(df["motivo_critico"].fillna(""), extra)]
    return df


def programa_nivel(df: pd.DataFrame) -> pd.DataFrame:
    f = df[df["enrolado"]] if "enrolado" in df else df
    orden_n = {n: i for i, n in enumerate(["Básico", "Intermedio", "Avanzado"])}

    def grupos(s):
        return int(s[~s.astype(str).isin(["Sin dato", "", "nan"])].nunique())

    filas = []
    for prog in sorted(f["perfil"].astype(str).unique()):
        p = f[f["perfil"].astype(str).eq(prog)]
        niveles = sorted(p["nivel"].astype(str).unique(), key=lambda n: (orden_n.get(n, 9), n))
        for n in niveles:
            x = p[p["nivel"].astype(str).eq(n)]
            filas.append({"programa": prog, "nivel": n, "grupos": grupos(x["grupo"]), "participantes": len(x),
                          "tipo": "detalle"})
        filas.append({"programa": prog, "nivel": "", "grupos": grupos(p["grupo"]), "participantes": len(p),
                      "tipo": "subtotal"})
    filas.append({"programa": "Total", "nivel": "", "grupos": grupos(f["grupo"]), "participantes": len(f),
                  "tipo": "total"})
    return pd.DataFrame(filas)
