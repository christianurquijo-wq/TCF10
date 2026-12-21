from __future__ import annotations

CUPOS_CONTRATADOS = 2_599
COSTO_UNITARIO = 1_246_154
VALOR_CONTRATO = CUPOS_CONTRATADOS * COSTO_UNITARIO
FIN_CONTRATO = "2027-07-30"

HORAS_TOTALES = 90.0
HORAS_SINCRONICAS = 31.5
HORAS_ASINCRONICAS = 58.5
ETQ_SINC = "Sincrónico (asistencia)"
ETQ_ASINC = "Asincrónico (contenidos)"
UMBRAL_CULMINACION = 0.70
HORAS_CULMINACION = HORAS_TOTALES * UMBRAL_CULMINACION
USUARIOS_PRUEBA = (3172, 2980)
HORAS_POR_SESION = 4.0
DIAS_SIN_PLATAFORMA = 7
ESTRATEGIA_DIAS_BAJO = 3
ESTRATEGIA_DIAS_ALTO = 7
ESTRATEGIA_SESIONES_MEDIO = 1
ESTRATEGIA_SESIONES_ALTO = 2
NIVEL_BAJO, NIVEL_MEDIO, NIVEL_ALTO = "Bajo", "Medio", "Alto"
NIVELES_ESTRATEGIA = [NIVEL_ALTO, NIVEL_MEDIO, NIVEL_BAJO]
FUERA_ESTRATEGIA = ["Grupo sin iniciar", "Aprobado", "Grupo cerrado", "Retirado", "No enrolado"]
ACCION_ESTRATEGIA = {
    NIVEL_ALTO: "Llamada desde la cola de gestión (mensaje de respaldo si no contesta) · día hábil siguiente",
    NIVEL_MEDIO: "Mensaje personalizado por WhatsApp institucional y correo · día hábil siguiente",
    NIVEL_BAJO: "Comunicaciones masivas preventivas y de reconocimiento · según calendario",
}
TIPOS_RUTA = ["No alcanza", "2 clases + plataforma", "1 clase + plataforma", "Solo plataforma", "Ya aprobó"]

PERFILES = {
    "Oficinista General": "Marketing digital, finanzas e IA (CUOC 41101)",
    "Auxiliar Informativo": "Servicio al cliente con enfoque en datos e IA generativa (CUOC 42251)",
}
NIVELES = ["Básico", "Intermedio", "Avanzado"]
POBLACIONES = ["Cerrada", "Abierta"]

MAX_ACTIVOS_POR_GRUPO = 35
MAX_GRUPOS_POR_DOCENTE = 3
MIN_GESTORES_POR_DOCENTE = 1
MIN_FRANJAS = 3
DESFASE_HORA_SIS = 5

FEEDBACKS_TOTAL = 8
FEEDBACK_ATRASO_CRITICO = 2
ESTADOS_FEEDBACK = ["3 o más pendientes", "2 pendientes", "1 pendiente", "Al día", "Aún no aplica"]
FRANJAS = [("Mañana", 8, "8:00 a. m."), ("Tarde", 13, "1:00 p. m."), ("Noche", 17, "5:00 p. m.")]


def etiqueta_franja(nombre: str) -> str:
    base = str(nombre or "").split("·")[0].strip().capitalize()
    for n, _, hora in FRANJAS:
        if base == n:
            return f"{n} · {hora}"
    return str(nombre)


def orden_franja(etiqueta: str) -> tuple:
    base = str(etiqueta).split("·")[0].strip()
    return next((i for i, (n, _, _) in enumerate(FRANJAS) if n == base), len(FRANJAS)), str(etiqueta)


def franja_de_hora(h: float) -> str:
    return min(FRANJAS, key=lambda f: abs(f[1] - h))[0]

PAGOS = {
    "enrolamiento": {
        "nombre": "Pago 1 · Enrolamiento",
        "pct_contrato": 0.03,
        "indice_ofertado": 1.00,
        "formula": "Enrolados de todas las cohortes ÷ cupos contratados "
                   "(o ÷ personas entregadas por Atenea, si fueron menos)",
    },
    "culminacion": {
        "nombre": "Pago 2 · Culminación",
        "pct_costo_unitario": 0.85,
        "formula": "85 % del costo unitario × personas que culminan (≥ 70 % de 90 h), por cohorte, "
                   "hasta el total de cupos",
    },
    "exito": {
        "nombre": "Pago 3 · Índice de éxito",
        "pct_contrato": 0.06,
        "indice_ofertado": 0.60,
        "formula": "Culminados con certificado de industria (lección «Certificación oficial» + entregable cargado) ÷ personas que culminaron",
    },
    "tml": {
        "nombre": "Pago 4 · Tránsito al mercado laboral",
        "pct_contrato": 0.06,
        "indice_ofertado": 0.40,
        "formula": "Solo convocatoria abierta: formales en PILA en t3 ÷ culminaron y empezaron "
                   "desempleados o no formales",
    },
}
VALOR_POR_CULMINADO = PAGOS["culminacion"]["pct_costo_unitario"] * COSTO_UNITARIO

EN_FORMACION, EN_SEGUIMIENTO = "En Formación", "En Seguimiento"
RIESGO_BAJO, RIESGO_ALTO, INACTIVO = "Riesgo Deserción Bajo", "Riesgo Deserción Alto", "Matriculado Inactivo"
ESTADOS_FORMACION = [
    (EN_FORMACION, 0.75), (EN_SEGUIMIENTO, 0.60), (RIESGO_BAJO, 0.40), (RIESGO_ALTO, 0.10), (INACTIVO, 0.0)]
EN_CURSO = [e for e, _ in ESTADOS_FORMACION]
APROBADO, NO_APROBADO, ABANDONO = "Aprobado Operador", "No Aprobado", "Abandono de Formación"
ESTADOS_FINALES = [APROBADO, NO_APROBADO, ABANDONO]
POR_INICIAR, NO_FORMALIZADO = "Por iniciar", "No formalizado"
ORDEN_ESTADOS = EN_CURSO + ESTADOS_FINALES + [POR_INICIAR, NO_FORMALIZADO]
CONCEPTO_FINAL = {APROBADO: "Supera el 70 %", NO_APROBADO: "No supera el 70 %",
                  ABANDONO: "Voluntaria o no realiza la formación"}


CARACTERIZACION = {"sexo": "Sexo", "estrato": "Estrato", "nivel_educativo": "Nivel educativo",
                   "discapacidad": "Discapacidad", "tipo_discapacidad": "Tipo de discapacidad"}
CARACT_SENSIBLES = ("discapacidad", "tipo_discapacidad")
MINIMO_CONTEO_SENSIBLE = 1
SIN_INFO = "Sin información"

LINEA_BASE = {
    ("Auxiliar", "Básico"): [0.23449, 0.43770, 0.68381, 0.89805, 0.93920, 0.96627, 0.97556, 1.0],
    ("Auxiliar", "Intermedio"): [0.18750, 0.40696, 0.62331, 0.84469, 0.88821, 0.92413, 0.95987, 1.0],
    ("Auxiliar", "Avanzado"): [0.21139, 0.40759, 0.61250, 0.81833, 0.85667, 0.92426, 0.96519, 1.0],
    ("Marketing", "Básico"): [0.20847, 0.43024, 0.64478, 0.87626, 0.91131, 0.94372, 0.97163, 1.0],
    ("Marketing", "Intermedio"): [0.20792, 0.42321, 0.62459, 0.86902, 0.89867, 0.92675, 0.96309, 1.0],
    ("Marketing", "Avanzado"): [0.20183, 0.39406, 0.62643, 0.82987, 0.88232, 0.90861, 0.94677, 1.0],
}
SEMANAS_PLAN = 8
LINEA_BASE_PROMEDIO = [sum(v[i] for v in LINEA_BASE.values()) / len(LINEA_BASE) for i in range(SEMANAS_PLAN)]


def _curso_plan(perfil: str) -> str | None:
    t = str(perfil or "").lower()
    if "auxiliar" in t:
        return "Auxiliar"
    if "marketing" in t or "oficinista" in t:
        return "Marketing"
    return None


def _nivel_plan(nivel: str) -> str | None:
    import unicodedata
    t = "".join(c for c in unicodedata.normalize("NFKD", str(nivel or "")) if not unicodedata.combining(c)).lower()
    return {"basico": "Básico", "intermedio": "Intermedio", "avanzado": "Avanzado"}.get(t.strip())


def linea_base(perfil: str, nivel: str, dias: float) -> float:
    if dias is None or dias != dias or dias <= 0:
        return 0.0
    curva = LINEA_BASE.get((_curso_plan(perfil), _nivel_plan(nivel)), LINEA_BASE_PROMEDIO)
    semana = min(float(dias) / 7.0, SEMANAS_PLAN)
    k = int(semana)
    previo = curva[k - 1] if k >= 1 else 0.0
    if k >= SEMANAS_PLAN:
        return curva[-1]
    return previo + (curva[k] - previo) * (semana - k)


def estado_por_avance(pct: float) -> str:
    for estado, minimo in ESTADOS_FORMACION:
        if pct >= minimo - 1e-9:
            return estado
    return INACTIVO


def rango_estado(estado: str) -> str:
    for i, (e, minimo) in enumerate(ESTADOS_FORMACION):
        if e == estado:
            maximo = ESTADOS_FORMACION[i - 1][1] if i else 1.0
            return f"{minimo * 100:.0f} % a < {maximo * 100:.0f} %" if i else f"≥ {minimo * 100:.0f} %"
    return CONCEPTO_FINAL.get(estado, "")
RIESGO_MIN_ESPERADO_H = 9.0
RIESGO_GRACIA_DIAS = 7
RIESGO_FASE_INICIAL_DIAS = 14
RIESGO_MIN_SESIONES = 2
RIESGO_ASISTENCIA_MEDIO = 0.5
COHORTE_SEPARACION_DIAS = 21
REGISTRO_GRACIA_HORAS = 24
PROB_CULMINAR = {EN_FORMACION: 0.90, EN_SEGUIMIENTO: 0.75, RIESGO_BAJO: 0.50, RIESGO_ALTO: 0.20, INACTIVO: 0.05}

ESTADOS_ACTIVOS = {"Enrolado", "Activo"}
ESTADOS = ["Enrolado", "Activo", "Culminado", "Retirado"]


def festivos_colombia(desde, hasta) -> dict:
    import pandas as pd
    try:
        import holidays
    except ImportError:
        return {}
    d0, d1 = pd.Timestamp(desde), pd.Timestamp(hasta)
    h = holidays.country_holidays("CO", years=range(d0.year, d1.year + 1), language="es")
    return {pd.Timestamp(f): n for f, n in h.items() if d0 <= pd.Timestamp(f) <= d1}


def tipo_dia(fechas, festivos: dict | None = None) -> list[str]:
    import pandas as pd
    fechas = [pd.Timestamp(f).normalize() for f in fechas]
    if festivos is None:
        festivos = festivos_colombia(min(fechas), max(fechas)) if fechas else {}
    return [f"Festivo · {festivos[f]}" if f in festivos else "Fin de semana" if f.weekday() >= 5 else "Día hábil"
            for f in fechas]


PATRON_CERTIFICACION = r"certificaci[oó]n\s*(de\s*)?industria"
PATRON_PRUEBA_TECNICA = r"prueba\s+t[eé]cnica"
PATRON_CURSOS_EXCLUIDOS = f"{PATRON_CERTIFICACION}|{PATRON_PRUEBA_TECNICA}"
LECCION_CERTIFICADO = r"certificaci[oó]n\s+oficial"
LECCION_ENTREGABLE = r"^\s*entregable"


PATRON_GRUPOS_EXCLUIDOS = r"-\s*ci\s*$"


def patron_grupos_excluidos() -> str:
    try:
        from tcf10 import ajustes
        return ajustes.valor("TCF10_GRUPOS_EXCLUIDOS") or PATRON_GRUPOS_EXCLUIDOS
    except Exception:
        return PATRON_GRUPOS_EXCLUIDOS


def grupo_medible(serie):
    return ~serie.fillna("").astype(str).str.contains(patron_grupos_excluidos(), case=False, regex=True)


def patron_cursos_excluidos() -> str:
    try:
        from tcf10 import ajustes
        return ajustes.valor("TCF10_CURSOS_EXCLUIDOS") or PATRON_CURSOS_EXCLUIDOS
    except Exception:
        return PATRON_CURSOS_EXCLUIDOS


def _regex_sql(columna: str, patron: str) -> str:
    return f"REGEXP_CONTAINS(COALESCE(CAST({columna} AS STRING), ''), r'(?i){patron.replace(chr(39), '')}')"


def sql_curso_medible(columna: str = "course_name") -> str:
    return "NOT " + _regex_sql(columna, patron_cursos_excluidos())


def sql_curso_certificacion(columna: str = "course_name") -> str:
    return _regex_sql(columna, PATRON_CERTIFICACION)


def curso_medible(serie):
    return ~serie.fillna("").astype(str).str.contains(patron_cursos_excluidos(), case=False, regex=True)
