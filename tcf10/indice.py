from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Pagina:
    url: str
    ruta: str
    titulo: str
    vista: str
    descripcion: str
    tabs: str | None = None
    relacionadas: tuple = ()


@dataclass(frozen=True)
class Entrada:
    pagina: str
    titulo: str
    tipo: str
    que: str
    requisito: str = ""
    pestana: str | None = None
    palabras: str = ""
    tema: str = field(default="")


I, G, T, L, D, H, X = "Indicador", "Gráfica", "Tabla", "Lista", "Descarga", "Herramienta", "Texto"

PAGINAS: dict[str, Pagina] = {p.url: p for p in [
    Pagina("interno-indice", "tablero/0_Indice.py", "Índice", "interna",
           "Buscador y mapa de todo lo que hay en el tablero."),
    Pagina("interno-criticos", "tablero/6_Grupos_criticos.py", "Grupos y casos críticos", "interna",
           "Casos que requieren acción hoy: sin plataforma, no alcanzan el 70 % y atraso en Feedbacks.", "gc",
           ("interno-estrategias", "interno-avance", "interno-feedbacks")),
    Pagina("interno-feedbacks", "tablero/7_Feedbacks.py", "Feedbacks", "interna",
           "Feedbacks completados por persona y grupo frente a la meta a la fecha.", "fb",
           ("interno-criticos", "interno-grupos-docentes")),
    Pagina("interno-metas", "tablero/1_Metas_y_pagos.py", "Metas y pagos", "interna",
           "Índices del contrato, dinero asegurado y proyección de aprobados.", "mp",
           ("interno-permanencia", "interno-avance")),
    Pagina("interno-avance", "tablero/2_Avance_y_riesgo.py", "Avance y estado", "interna",
           "Horas completadas, estado por ICP, aprobados por día y lista priorizada.", "av",
           ("interno-permanencia", "interno-cortes-seguimiento", "interno-estrategias")),
    Pagina("interno-cohortes", "tablero/3_Cohortes_y_equipo.py", "Cohortes y equipo", "interna",
           "Programa y nivel, grupos, docentes, cohortes y alertas del equipo y del seguimiento interno.", "eq",
           ("interno-grupos-docentes", "interno-permanencia")),
    Pagina("interno-asistencia", "tablero/4_Asistencia_y_plataforma.py", "Asistencia y plataforma", "interna",
           "Asistencia por día y grupo, sesiones sin registro y avance en los cursos de la plataforma.", "ap",
           ("interno-uso-plataforma", "interno-grupos-docentes")),
    Pagina("interno-consulta", "tablero/5_Consulta_participante.py", "Consulta", "interna",
           "Ficha de una persona y lista de participantes con filtros.", None, ("interno-avance",)),
    Pagina("interno-bases-formacion", "tablero/10_Bases_formacion.py", "Bases de formación", "interna",
           "Actualiza la DB Formación (Seg.Formación) y genera los cortes diario, semanal y del 25.", None,
           ("interno-reporte-semanal", "interno-anexo-mensual")),
    Pagina("interno-metodologia", "tablero/9_Metodologia.py", "Cómo se calcula", "interna",
           "Fórmulas, fuentes y supuestos del tablero."),
    Pagina("interno-estrategias", "tablero/11_Estrategias_acompanamiento.py", "Estrategias de acompañamiento",
           "interna", "Niveles de riesgo de la Estrategia 7.9 por estudiante e incentivos.", "estr",
           ("interno-criticos", "interno-reporte-semanal", "interno-enfoque-diferencial")),
    Pagina("interno-reporte-semanal", "tablero/12_Reporte_semanal.py", "Reporte semanal", "interna",
           "Reporte de la semana con comparación frente a la anterior y análisis.", None,
           ("interno-cortes-seguimiento", "interno-anexo-mensual", "interno-permanencia")),
    Pagina("interno-cortes-seguimiento", "tablero/13_Cortes_seguimiento.py", "Cortes de seguimiento", "interna",
           "Cortes S2, S4, S6 y S8 por cohorte.", None, ("interno-reporte-semanal", "interno-avance")),
    Pagina("interno-anexo-mensual", "tablero/14_Anexo_mensual.py", "Anexo mensual", "interna",
           "Anexo Técnico Mensual del día 25.", None, ("interno-reporte-semanal", "interno-enfoque-diferencial")),
    Pagina("interno-permanencia", "tablero/15_Permanencia.py", "Permanencia", "interna",
           "Embudo, retención por semana, tasas por ruta y nivel, causas y abandonos.", None,
           ("interno-avance", "interno-cortes-seguimiento", "interno-metas")),
    Pagina("interno-enfoque-diferencial", "tablero/16_Enfoque_diferencial.py", "Enfoque diferencial", "interna",
           "Personas con discapacidad y casos especiales SDIS: avance, riesgo, barreras, contacto y rezago.", None,
           ("interno-estrategias", "interno-anexo-mensual")),
    Pagina("interno-uso-plataforma", "tablero/17_Uso_plataforma.py", "Uso de la plataforma", "interna",
           "Activos por día, semana o mes.", None, ("interno-asistencia", "interno-permanencia")),
    Pagina("interno-grupos-docentes", "tablero/18_Grupos_docentes.py", "Grupos y docentes", "interna",
           "Indicadores y asistencia por grupo y docente.", None, ("interno-cohortes", "interno-asistencia")),
    Pagina("interno-evidencias", "tablero/19_Evidencias_formacion.py", "Evidencias de formación", "interna",
           "Videos de evidencia (formulario n8n) y reporte de avance por lección para Atenea, con descarga CSV.", "evid",
           ("interno-uso-plataforma", "interno-bases-formacion")),
    Pagina("interno-revision-icp", "tablero/20_Revision_ICP.py", "Revisión del ICP", "interna",
           "Cálculo del ICP paso a paso por participante, línea base de cada cohorte y reporte por cohorte y semana.",
           "icp", ("interno-avance", "interno-bases-formacion")),
    Pagina("interno-certificacion-industria", "tablero/21_Certificacion_industria.py", "Certificación industria",
           "interna", "Cursos de Google Skills (fuera de horas, ICP y aprobación): certificados, simulaciones y notas, "
           "entregable, avance, estado por actividad y detalle por participante (reemplaza el reporte manual).", "ci",
           ("interno-revision-icp", "interno-evidencias")),
    Pagina("indice", "vista_atenea/0_Indice.py", "Índice", "atenea", "Buscador y mapa de todo lo que hay en el tablero."),
    Pagina("resumen", "vista_atenea/1_Resumen.py", "Resumen", "atenea",
           "Cifras generales, estado de formación, caracterización y metas del contrato.", None,
           ("permanencia", "progreso", "reporte-semanal")),
    Pagina("asistencia", "vista_atenea/2_Asistencia.py", "Asistencia", "atenea",
           "Asistencia a sesiones sincrónicas por día, franja y grupo.", None, ("uso-plataforma", "grupos-docentes")),
    Pagina("progreso", "vista_atenea/3_Progreso.py", "Progreso", "atenea",
           "Horas completadas, avance hacia la aprobación y avance en los cursos.", None,
           ("permanencia", "cortes-seguimiento")),
    Pagina("participantes", "vista_atenea/4_Participantes.py", "Participantes", "atenea",
           "Listado nominal con estado, ICP, asistencia y horas.", None, ("ficha",)),
    Pagina("ficha", "vista_atenea/5_Ficha.py", "Ficha", "atenea", "Ficha integral de un participante.", None,
           ("participantes",)),
    Pagina("como-se-calcula", "vista_atenea/7_Como_se_calcula.py", "Cómo se calcula", "atenea",
           "Fuentes, definiciones y fórmulas."),
    Pagina("privacidad", "vista_atenea/8_Privacidad.py", "Privacidad y términos", "atenea",
           "Aviso de privacidad, términos de uso y tratamiento de datos."),
    Pagina("estrategias", "vista_atenea/9_Estrategias.py", "Estrategias de acompañamiento", "atenea",
           "Niveles de riesgo de la Estrategia 7.9 por participante.", None, ("reporte-semanal", "enfoque-diferencial")),
    Pagina("reporte-semanal", "vista_atenea/r12_Reporte_semanal.py", "Reporte semanal", "atenea",
           "Reporte de la semana con comparación y análisis.", None, ("cortes-seguimiento", "anexo-mensual")),
    Pagina("cortes-seguimiento", "vista_atenea/r13_Cortes_seguimiento.py", "Cortes de seguimiento", "atenea",
           "Cortes S2, S4, S6 y S8 por cohorte.", None, ("reporte-semanal", "progreso")),
    Pagina("anexo-mensual", "vista_atenea/r14_Anexo_mensual.py", "Anexo mensual", "atenea",
           "Anexo Técnico Mensual del día 25.", None, ("reporte-semanal", "enfoque-diferencial")),
    Pagina("permanencia", "vista_atenea/r15_Permanencia.py", "Permanencia", "atenea",
           "Embudo, retención por semana, tasas, causas y abandonos.", None, ("resumen", "cortes-seguimiento")),
    Pagina("enfoque-diferencial", "vista_atenea/r16_Enfoque_diferencial.py", "Enfoque diferencial", "atenea",
           "Personas con discapacidad y casos especiales SDIS, en agregado (con contacto).", None,
           ("estrategias", "anexo-mensual")),
    Pagina("uso-plataforma", "vista_atenea/r17_Uso_plataforma.py", "Uso de la plataforma", "atenea",
           "Activos por día, semana o mes.", None, ("asistencia", "permanencia")),
    Pagina("grupos-docentes", "vista_atenea/r18_Grupos_docentes.py", "Grupos y docentes", "atenea",
           "Indicadores y asistencia por grupo y docente.", None, ("asistencia", "progreso")),
]}

R_ANEXO5_TAB = "Anexo 5 · Tableros de control e indicadores"
R_ANEXO5_DATOS = "Anexo 5 · Datos e información"
R_EST79 = "Estrategia 7.9 · Niveles de riesgo (matriz R74)"
R_EST710 = "Estrategia 7.10 · Dashboard de seguimiento"
R_EST711 = "Estrategia 7.11 · Reportes"
R_EST89 = "Estrategia 8.9 · Indicadores de retención (R88)"
R_PAGOS = "Contrato · Cláusula 4 y Factor 5 · Índices de pago"


def _e(pagina, titulo, tipo, que, requisito="", pestana=None, palabras=""):
    return Entrada(pagina, titulo, tipo, que, requisito, pestana, palabras)


def _reportes(v: str) -> list[Entrada]:
    sem, cor, men, per = f"{v}reporte-semanal", f"{v}cortes-seguimiento", f"{v}anexo-mensual", f"{v}permanencia"
    enf, uso, gru, est = f"{v}enfoque-diferencial", f"{v}uso-plataforma", f"{v}grupos-docentes", f"{v}estrategias"
    interna = v == "interno-"
    out = [
        _e(est, "Personas por nivel de riesgo (alto, medio, bajo)", I,
           "Estudiantes en formación con el grupo en curso por nivel de la Estrategia 7.9, con la acción del protocolo.",
           R_EST79, "Gráficas" if interna else None, "alertas riesgo nivel alto medio bajo"),
        _e(est, "Nivel de riesgo por grupo", G, "Barras apiladas por grupo; más casos de nivel alto arriba.", R_EST79,
           "Gráficas" if interna else None),
        _e(est, "Condiciones que activan el nivel medio o alto", G,
           "Días sin conexión o consumo, sesiones sin asistencia, avance que no permite el 70 % y manifestación de "
           "retiro.", "Estrategia 7.8 y 7.9", "Gráficas" if interna else None, "alertas tempranas condiciones"),
        _e(est, "Tabla de estudiantes con nivel, ICP y horas", L,
           "Nivel, por qué, ICP, horas sincrónicas y asincrónicas, días sin conexión/consumo y acción del protocolo.",
           R_EST79, "Estudiantes" if interna else None, "lista estudiantes icp horas sincronicas asincronicas"),
        _e(est, "Elegibles a incentivo", I, "Desde la pestaña INCENTIVOS del seguimiento interno.",
           "Estrategia 8.7 · Apoyos e incentivos (R64)", None, "incentivos elegibilidad"),
        _e(est, "Llamadas intentadas y exitosas, tiempo en llamada, mensajes y correos", I,
           "Central telefónica (SIS y CRM), mensajes del SIS y correos del buzón del proyecto, todo el historial hasta "
           "la fecha de corte. Exitosa = 10 s o más de conversación (una llamada por sesión de la central); contactado "
           "= al menos una llamada exitosa, un mensaje que no sea plantilla o un correo del participante o respuesta "
           "por correo. Los envíos masivos por correo se cuentan aparte; rebotes = correo inválido.",
           "Estrategia 7.16 · contactabilidad (R86) · 7.11 registro del caso (R82)",
           "Contacto y bitácora" if interna else None,
           "llamadas mensajes correos email contacto contactabilidad tiempo en llamada rebotes"),
        *([_e(est, "Participantes con llamadas, mensajes y correos", L,
              "Por persona: documento, grupo, programa, nivel, gestor, estado, nivel 7.9, llamadas intentadas y "
              "exitosas, minutos, mensajes enviados por Kuepa y recibidos del participante, correos del participante, "
              "respuestas y envíos por correo, correo rebotado, contactado y último contacto. Filtro «Sin contacto» y "
              "CSV.", "Estrategia 7.11 · registro del caso (R82) · 7.16 (R86)",
              "Contacto y bitácora", "tabla participantes llamadas mensajes correos enviados recibidos sin contacto rebotado"),
           _e(est, "Bitácora tipo chat de un participante", L,
              "Llamadas, mensajes y correos (asunto) en orden cronológico (más antiguo arriba): participante a la "
              "izquierda; respuestas del equipo, plantillas y envíos a la derecha; notas del bot y rebotes al centro.", "Estrategia 7.11 · registro del "
              "caso (R82)", "Contacto y bitácora", "bitacora chat whatsapp conversacion historial")]
          if interna else []),
        _e(est, "Contacto por nivel de riesgo y por grupo", T,
           "Personas contactadas, llamadas, minutos, mensajes y correos por nivel 7.9 y por cohorte y grupo.",
           "Estrategia 7.16 · contactabilidad de críticos (R86)", "Contacto y bitácora" if interna else None,
           "contactados riesgo alto llamadas grupo"),
        _e(sem, "Retención, en ritmo, aprobados y abandonos de la semana", I,
           "A la semana que cierra el domingo elegido, con la variación frente a la semana anterior. Activo = sin "
           "abandono y no Matriculado Inactivo; en ritmo = ICP ≥ 60 %.", "Anexo 8 y Estrategia 12 · Reporte semanal "
           "(R67)", None, "semanal semana kpi retención"),
        _e(sem, "Estado de formación de la semana", G, "Personas por estado (Esquema TCF10) al domingo.", R_EST711),
        _e(sem, "Niveles de riesgo y acción del protocolo", T, "Niveles 7.9 con su acción.", R_EST79),
        _e(sem, "Alertas por condición y nivel", T, "Personas por condición de alerta en cada nivel.",
           "Estrategia 7.16 · Indicadores de acompañamiento (R86)", None, "alertas"),
        _e(sem, "Retención por cohorte", T, "Indicadores 8.9 por cohorte.", R_EST89),
        _e(sem, "Abandonos de la semana", L, "Abandonos con fecha en la semana y su causa tipificada.",
           "Estrategia 8.5 · El desistimiento se informa en el reporte semanal (R87)", None, "deserción retiros"),
        _e(sem, "Análisis de la semana", X, "Texto del equipo en la pestaña ANÁLISIS REPORTES del seguimiento.",
           "Anexo 8 · «con cifras y análisis»"),
        _e(sem, "Excel del reporte semanal", D, "Todas las tablas del reporte y el análisis.", R_EST711),
        _e(cor, "Decisión del corte (Estrategia 8.2)", X, "Acción que corresponde al corte S2, S4, S6 u S8.",
           "Estrategia 8.2 · Cortes de seguimiento (R63, R83)", None, "corte semana 2 4 6 8"),
        _e(cor, "Avance frente al ritmo esperado por programa y nivel", T,
           "Línea base a la fecha, avance promedio, ICP promedio y % en ritmo de cada programa y nivel.",
           "Estrategia 7.11 · Informe de corte (R83)", None, "ritmo línea base avance esperado"),
        _e(cor, "Cambio de estado desde el corte anterior", T, "Matriz de personas: estado antes (filas) y ahora.",
           "Estrategia 8.2"),
        _e(cor, "Deserción por causa al corte", T, "Abandonos acumulados por causa 8.5.", R_EST89, None, "causas"),
        *([_e(cor, "Estudiantes por debajo del ritmo", L, "Activos con ICP < 60 %, con nivel 7.9 y por qué.",
              "Estrategia 8.2 · acciones de puesta al día")] if interna else []),
        _e(cor, "Excel del corte", D, "Tablas del corte y análisis.", "Estrategia 7.11"),
        _e(men, "Consolidado por riesgo al 25", G, "Estados por ICP y niveles 7.9 a la foto del 25.",
           "Estrategia 7.11 y 12 · Anexo Técnico Mensual (R07, R84)", None, "mensual 25 riesgo"),
        _e(men, "Acompañamiento por gestor", T, "Indicadores y niveles de riesgo de las personas de cada gestor.",
           "Estrategia 12 · acompañamiento por gestor", None, "gestores"),
        _e(men, "Enfoque diferencial del mes", T, "Personas con discapacidad por tipo (agregado).",
           "Estrategia 12 · enfoque diferencial"),
        _e(men, "Alertas por nivel del mes", T, "Condiciones de alerta por nivel.", "Estrategia 12 · alertas por nivel"),
        _e(men, "Movimientos del 26 al 25", T, "Abandonos con fecha en el periodo, nuevos ≥ 70 % y cambios de estado.",
           "Estrategia 7.11", None, "movimientos periodo abandonos aprobados"),
        _e(men, "Excel del Anexo mensual", D, "Todas las tablas del anexo y el análisis.", "Estrategia 7.11"),
        _e(per, "Embudo de permanencia", G, "Enrolados → activos → en ritmo → ≥ 70 % (→ certificación).",
           "Estrategia 7.10 · vista Cohorte, ruta y nivel (R78)", None, "embudo funnel"),
        _e(per, "Retención y ritmo por semana", G, "Retención y % en ritmo en cada domingo de cada cohorte.",
           "Estrategia 8.9 · retención por corte (R88)", None, "retención semanal curva"),
        _e(per, "Tasas por cohorte, ruta, nivel y franja", T, "Retención, en ritmo, culminación y deserción.",
           "Anexo 5 · progreso por curso y cohorte (R37) · Estrategia 9.1", None, "finalización deserción tasas"),
        _e(per, "Niveles de la prueba de entrada", T, "Personas por cohorte, programa y nivel asignado.",
           "Anexo 1 · prueba de suficiencia (R12)", None, "prueba entrada suficiencia nivel"),
        _e(per, "Deserción por causa", T, "Abandonos por causa tipificada (8.5) ÷ enrolados.", R_EST89, None,
           "causas motivo"),
        _e(per, "Estudiantes que abandonan el proceso formativo", L,
           "Nombre y documento (Atenea) o nombre e ID SIS (interna), fecha y causa.",
           "Anexo 5 · reporte de abandonos (R30)", None, "abandonos deserción retiro lista"),
        _e(enf, "Personas con discapacidad, activas, en ritmo y con rezago", I, "Conteos exactos; embudo y estados (aprobadas, en ritmo, con rezago, inactivas, abandono).",
           "Estrategia 7.10 y 7.14 (R79)", None, "discapacidad"),
        _e(enf, "Por tipo de discapacidad", T, "Avance, en ritmo, niveles y abandonos por tipo.", "Estrategia 7.10",
           None, "discapacidad tipo"),
        _e(enf, "Casos especiales SDIS", H, "Botón «Población»: cambia toda la página (cifras, estados, contacto, tablas "
           "y Excel) a los marcados «Caso especial SDIS» en el seguimiento interno (columna AZ), con o sin "
           "discapacidad.", "Estrategia 7.10 · enfoque diferencial", None, "sdis caso especial secretaria integracion"),
        _e(enf, "Contacto: llamadas y mensajes de la población", I,
           "Las tarjetas de contactabilidad de Estrategias (llamadas intentadas y exitosas, tiempo, mensajes, "
           "correos, contactados) con tablas por tipo de discapacidad y por nivel 7.9"
           + (" y la tabla por participante (sin bitácora)." if interna else "; solo agregado."),
           "Estrategia 7.16 · contactabilidad (R86)", None, "llamadas mensajes contacto discapacidad sdis"),
        *([_e(enf, "Alertas de rezago de personas con discapacidad", L,
              "Nivel 7.9 alto/medio o ICP < 60 %: prioridad para el gestor; con barrera de conectividad.",
              "Estrategia 7.14 y 8.6 (R57)", None, "discapacidad rezago alerta"),
           _e(enf, "Todas las personas con discapacidad", L, "Lista nominal (solo vista interna).",
              "Estrategia 7.10")] if interna else []),
        _e(uso, "Activos por día, semana o mes", G,
           "Beneficiarios con ingreso a la plataforma, recurso completado o asistencia en cada periodo.",
           "Anexo 5 · informes de actividad y uso (R39)", None, "usuarios activos login ingresos uso"),
        _e(uso, "Tabla de activos por periodo", T, "Activos, con ingreso, consumo y asistencia; % de enrolados.",
           "Anexo 5"),
        _e(gru, "Indicadores por grupo", T, "Enrolados, activos, en ritmo, ICP, avance, asistencia y niveles 7.9.",
           "Estrategia 7.10 · vista Grupo y docente (R22, R41)", None, "grupo"),
        _e(gru, "Indicadores por docente", T, "Grupos a cargo y sus indicadores.", "Estrategia 7.10", None,
           "docente profesor"),
        _e(gru, "Asistencia por sesión de un grupo", G, "Porcentaje de asistencia en cada sesión.",
           "Estrategia 7.10 · asistencia por sesión", None, "asistencia sesión"),
    ]
    return out


ENTRADAS: list[Entrada] = [
    _e("interno-criticos", "Casos críticos, sin plataforma, no alcanzan el 70 %, atraso en Feedbacks", I,
       "Personas de grupos en curso que requieren acción.", "Anexo 8 · monitoreo y alertas tempranas (R57)"),
    _e("interno-criticos", "Ruta para llegar al 70 %", G,
       "Clases que le faltan a cada persona: solo plataforma, 1 clase + plataforma, 2 clases + plataforma, no alcanza.",
       "Anexo 8 · alertas", "Gráficas", "ruta 70 clases faltantes"),
    _e("interno-criticos", "Grupos con casos críticos", G, "Grupos con más casos críticos.", "", "Gráficas"),
    _e("interno-criticos", "Casos críticos por grupo", T, "Conteos por grupo.", "", "Por grupo"),
    _e("interno-criticos", "Estudiantes críticos con motivo", L, "Por qué es crítico, faltan horas, clases que quedan.",
       "Anexo 8 · alertas", "Estudiantes", "lista críticos"),
    _e("interno-criticos", "Excel de casos críticos", D, "Estudiantes y grupos.", "", "Estudiantes"),
    _e("interno-feedbacks", "Meta a hoy, promedio completado y al día", I,
       "Un Feedback por clase dictada al grupo, hasta 8.", "Anexo 5 · actividades completadas", None, "feedback"),
    _e("interno-feedbacks", "Promedio de Feedbacks por grupo frente a su meta", G, "Grupos más atrasados arriba.", "",
       "Gráficas", "feedback grupo"),
    _e("interno-feedbacks", "Estudiantes según Feedbacks completados", G, "Distribución de 0 a 8.", "", "Gráficas"),
    _e("interno-feedbacks", "Cumplimiento de cada Feedback", G, "% que completó el Feedback 1…8.", "", "Gráficas"),
    _e("interno-feedbacks", "Feedbacks por grupo", T, "Tabla por grupo.", "", "Por grupo"),
    _e("interno-feedbacks", "Feedbacks por estudiante", L, "Detalle y descarga en Excel.", "", "Estudiantes"),
    _e("interno-metas", "Valor del contrato, asegurado, proyección del pago 2 y en riesgo", I,
       "Dinero por culminados y proyección según la probabilidad de aprobar de cada estado.", R_PAGOS, None,
       "dinero pagos plata"),
    _e("interno-metas", "Estado de cada pago (enrolamiento, culminación, éxito, TML)", I,
       "Avance de cada índice frente a la meta ofertada.", R_PAGOS, None, "índices metas enrolamiento éxito tml"),
    _e("interno-metas", "¿Cuántas personas llegarán a aprobar?", G, "Distribución por cohorte según su estado.",
       R_PAGOS, "Proyección por cohorte", "proyección aprobados"),
    _e("interno-metas", "Personas en riesgo de no aprobar", L, "Lista con ruta al 70 % y motivo.", "", "Personas"),
    _e("interno-avance", "Personas por estado de formación (ICP)", I,
       "En Formación, En Seguimiento, Riesgo Bajo/Alto e Inactivo; estados finales.", "Anexo 8 · monitoreo",
       None, "estados icp"),
    _e("interno-avance", "Distribución de horas completadas", G, "Histograma de horas por estado, con la meta de 63 h.",
       R_ANEXO5_DATOS, "Gráficas", "horas histograma"),
    _e("interno-avance", "Estado de formación por grupo", G, "Barras apiladas; más inactivos y riesgo alto arriba.", "",
       "Gráficas"),
    _e("interno-avance", "Aprobados por día", G,
       "Día en que cada persona llega a 63 h (sesiones asistidas × 4 h, tope 31,5 + recursos completados, tope "
       "58,5). Barras por día (azul: fin de semana o festivo) y línea acumulada.",
       "Contrato · culminación (índice de pago)", "Gráficas",
       "aprobados por dia aprobación diaria aprobado operador 63 horas culminación"),
    _e("interno-avance", "Lista de seguimiento priorizada", L, "En curso por estado, ICP, horas, faltan y por qué.",
       "Anexo 8", "Lista de seguimiento", "lista priorizada"),
    _e("interno-cohortes", "Programa y nivel", G, "Formalizados por programa y nivel.", "", "Programa y nivel"),
    _e("interno-cohortes", "Diferencias con el SIS", L, "Personas con otro grupo o sin asignación.", "",
       "Programa y nivel"),
    _e("interno-cohortes", "Activos por grupo", G, "Tope de 30 activos por grupo (Anexo 5).",
       "Anexo 5 · grupos de formación (R14)", "Grupos", "tope 30 grupo"),
    _e("interno-cohortes", "Docentes y sus grupos", T, "Máximo 3 grupos por docente.", "Anexo 5 (R14)", "Docentes"),
    _e("interno-cohortes", "Cohortes: enrolamiento, deserción y culminación", T, "Por cohorte; abandonos confirmados.",
       R_EST89, "Cohortes", "cohorte"),
    _e("interno-cohortes", "Alertas del seguimiento interno", L, "Abandono o retiro sin fecha, motivo o coherencia.",
       "Estrategia 8.5", "Alertas", "seguimiento alertas motivo"),
    _e("interno-cohortes", "Alertas del equipo formativo", L, "Grupos sobre el tope, docentes con más grupos…", "",
       "Alertas"),
    _e("interno-asistencia", "Asistencia, asistencia registrada, sesiones dictadas, cursos completados", I, "", "",
       None, "asistencia"),
    _e("interno-asistencia", "Asistencia por día o semana", G, "Tendencia de la asistencia.",
       "Anexo 5 · asistencia a sesiones", "Tendencia", "asistencia tendencia"),
    _e("interno-asistencia", "Asistencia por grupo", G, "Más baja arriba.", "", "Por grupo"),
    _e("interno-asistencia", "Asistencia sin registrar", G, "Sesiones sin registro por grupo.", "", "Por grupo",
       "sin registro"),
    _e("interno-asistencia", "Avance en los cursos de la plataforma", G, "Completado, en progreso y sin iniciar.",
       "Anexo 5 · lecciones completadas", "Plataforma por curso", "cursos lecciones"),
    _e("interno-asistencia", "Tabla de asistencia", T, "Detalle por grupo y sesión.", "", "Tabla"),
    _e("interno-consulta", "Ficha de un participante", H, "Datos y avance de una persona (requiere inicio de sesión).",
       "", None, "buscar persona documento"),
    _e("interno-indice", "Asistente de datos (botón flotante)", H,
       "Consultas con cifra y CSV: listas por estado o ruta, casos críticos, sin actividad, sin contacto, llamadas y "
       "mensajes por participante, quién faltó, asistencia por grupo, tablas y distribuciones. En el Constructor: "
       "columnas, filtros (contactado, sin contacto, con llamada exitosa, rangos de llamadas, minutos y mensajes, "
       "último contacto) y distribución por tipo de contacto.", "",
       None, "asistente consultas constructor contacto llamadas mensajes filtro"),
    _e("indice", "Asistente de datos (botón flotante)", H,
       "Consultas con cifra y CSV: listas por estado, aprobados, abandonos, nivel de riesgo, sin actividad, quién "
       "faltó, asistencia por grupo y comparaciones por cohorte, grupo o franja (incluye personas contactadas, "
       "llamadas exitosas y mensajes, en agregado).", "", None, "asistente consultas comparar contacto"),
    _e("interno-consulta", "Bitácora de contacto de un participante", L,
       "Llamadas y mensajes de la persona en orden cronológico, con el texto de los mensajes (en la ficha).",
       "Estrategia 7.11 · registro del caso (R82)", None, "bitacora llamadas mensajes historial contacto"),
    _e("interno-consulta", "Lista de participantes", L, "Con filtros y descarga CSV.", "", None, "participantes csv"),
    _e("interno-bases-formacion", "Actualizar bases de formación ahora", H,
       "Escribe N:X de Seg.Formación (horas, %, ICP, estado y abandono).", "Contrato · B.8 · Entrega de bases (R04)",
       None, "db formación actualizar"),
    _e("interno-bases-formacion", "Abandonos que van a las bases", L, "Abandonos del seguimiento con su fecha.",
       "Estrategia 8.5", None, "abandonos v w x"),
    _e("interno-bases-formacion", "Cortes diario, semanal y del 25", T, "Copias congeladas a las 11:59 p. m.",
       "Estrategia 7.11 · base de progreso semanal (R72)", None, "cortes copias drive"),
    _e("interno-metodologia", "Fórmulas y supuestos", X, "Formación, estados, ICP, pagos, ruta al 70 %, Feedbacks.", "",
       None, "metodología fórmulas"),
    _e("resumen", "Base entregada, formalizados, en curso, aprobados y abandonos", I, "Cifras generales.",
       R_ANEXO5_TAB, None, "resumen"),
    _e("resumen", "Estado de formación", G, "Participantes con grupo en curso por estado (ICP).", R_ANEXO5_TAB),
    _e("resumen", "Caracterización", G, "Sexo, estrato, nivel educativo y discapacidad (agregado).",
       "Anexo 8 · Etapa 1", None, "caracterización sexo estrato"),
    _e("resumen", "Participantes por programa y nivel", T, "Grupos y participantes.", ""),
    _e("resumen", "Metas del contrato", I, "Enrolamiento, culminación, éxito y tránsito laboral.", R_PAGOS, None,
       "metas índices"),
    _e("resumen", "Participantes por cohorte y estado", T, "Cada persona en un solo estado.", R_ANEXO5_TAB),
    _e("asistencia", "Asistencia, sesiones dictadas, convocados", I, "", "Anexo 5 · asistencia"),
    _e("asistencia", "Asistencia por día", G, "", "Anexo 5 · asistencia", None, "asistencia diaria"),
    _e("asistencia", "Asistencia por franja", G, "", ""),
    _e("asistencia", "Asistencia por grupo", T, "", ""),
    _e("progreso", "Horas completadas promedio y avance hacia la aprobación", I, "", R_ANEXO5_DATOS, None, "horas"),
    _e("progreso", "Personas según sus horas completadas", G, "", R_ANEXO5_DATOS),
    _e("progreso", "Horas promedio por grupo", G, "", ""),
    _e("progreso", "Avance en los cursos", G, "", "Anexo 5 · lecciones completadas"),
    _e("participantes", "Listado de participantes", L, "Nombre, documento, estado, ICP, asistencia y horas; Excel.",
       "Contrato · B.6 · acceso a la información (R02)", None, "nombre documento lista"),
    _e("ficha", "Ficha integral del participante", H,
       "Trayectoria de horas, asistencia por sesión, avance por curso, recursos y comparación.",
       "Anexo 5 · reporte individual (R37)", None, "ficha persona individual"),
    _e("como-se-calcula", "Fuentes y fórmulas", X, "Definiciones del tablero.", ""),
    _e("privacidad", "Privacidad, términos y tratamiento de datos", X, "", "Ley 1581 de 2012"),
    *_reportes("interno-"),
    _e("interno-evidencias", "Formulario de videos de evidencia", H,
       "Formulario n8n que arma el video completo de evidencias de un participante (insertado o en pestaña nueva).",
       "Anexo 5 · Evidencias de formación", "Videos de evidencia", "video evidencia n8n auditoria"),
    _e("interno-evidencias", "Reporte por lección (formato de la plataforma)", T,
       "Por curso y nivel: progreso y tiempo académico del curso y de cada lección, última conexión. "
       "Filtro aprobados o todos, cohorte y grupo.", "Anexo 5 · Datos e información", "Reporte por lección",
       "reporte leccion progreso tiempo academico ultima conexion aprobados"),
    _e("interno-evidencias", "CSV del reporte por lección (un curso o ZIP con todos)", D,
       "Mismo formato que el reporte que pide Atenea, con documento, programa, nivel, grupo y fecha de envío. Al "
       "descargar pregunta si es para ATENEA: si lo es, solo lleva aprobados y registra la fecha de envío.",
       "Anexo 5 · Datos e información", "Reporte por lección", "descargar csv zip enviar presentar atenea"),
    _e("interno-evidencias", "Presentados y no presentados a ATENEA", L,
       "Filtro por historial de envíos de cada curso (pestaña «ENVÍOS ATENEA» del seguimiento interno).",
       "Anexo 5 · Datos e información", "Reporte por lección", "fecha de envio no presentados pendientes atenea"),
    _e("interno-revision-icp", "ICP paso a paso por participante", L,
       "Semana del plan, semanas exigidas, horas base acumuladas, % esperado, horas válidas, % real e ICP, con "
       "buscador, filtros y CSV. ICP = (horas válidas ÷ 90) ÷ (horas base acumuladas de las semanas 1 a la en curso ÷ 90).",
       "Anexo 1 · ICP (R12) · Estrategia 7.9", "Por participante",
       "icp indice cumplimiento plan avance esperado linea base calculo"),
    _e("interno-revision-icp", "Línea base de cada cohorte", T,
       "Horas acumuladas por curso, nivel y semana leídas de «Líneas Base - Detalle» de la DB Formación de cada "
       "cohorte (columna Horas Decimal); marca las semanas exigidas a la fecha y avisa si un curso no suma 90 h.",
       "Anexo 1 · ICP", "Línea base por cohorte", "lineas base detalle horas decimal semana plan"),
    _e("interno-revision-icp", "Reporte del ICP por cohorte y semana", D,
       "Excel con el ICP de cada participante al cierre de la semana elegida (domingo 11:59 p. m.), resumen por "
       "programa y nivel y la línea base usada. Pide confirmación antes de generar.", "Anexo 1 · ICP",
       "Reporte por cohorte y semana", "reporte icp semana cohorte excel"),
    _e("interno-revision-icp", "Conciliación de aprobados con el SIS", T,
       "Aprobados del tablero frente a quienes tienen 63 h en el SIS, con el motivo de cada diferencia (cuenta de "
       "prueba, no está en la base, no formalizado, otro ID SIS, otro estado).", "Anexo 1 · ICP · culminación",
       "Aprobados vs. SIS", "aprobados conciliacion sis diferencia cifra 63 horas"),
    *_reportes(""),
]


def _plano(t: str) -> str:
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return " ".join(t.replace("·", " ").replace("›", " ").split())


def de_vista(vista: str) -> list[Entrada]:
    return [e for e in ENTRADAS if vista == "interna" or PAGINAS[e.pagina].vista == "atenea"]


def etiqueta(e: Entrada, con_vista: bool = False) -> str:
    p = PAGINAS[e.pagina]
    donde = p.titulo + (f" › {e.pestana}" if e.pestana else "")
    return f"{e.titulo} — {donde}" + (f" ({'vista Atenea' if p.vista == 'atenea' else 'interna'})" if con_vista else "")


def buscar(texto: str, vista: str = "interna", limite: int | None = None) -> list[Entrada]:
    palabras = [w for w in _plano(texto).split() if len(w) > 1]
    lista = de_vista(vista)
    if not palabras:
        return lista[:limite] if limite else lista
    puntaje = []
    for e in lista:
        p = PAGINAS[e.pagina]
        titulo = _plano(e.titulo)
        todo = " ".join(_plano(x) for x in (e.titulo, e.que, e.palabras, e.requisito, p.titulo, e.pestana or ""))
        if all(w in todo for w in palabras):
            puntaje.append((sum(w in titulo for w in palabras) * 3 + sum(w in _plano(e.palabras) for w in palabras)
                            + (1 if p.vista == vista else 0), e))
    puntaje.sort(key=lambda x: -x[0])
    out = [e for _, e in puntaje]
    return out[:limite] if limite else out


@dataclass(frozen=True)
class Ficha:
    icono: str
    seccion: str
    resumen: str
    preguntas: tuple = ()
    pestanas: tuple = ()


S, RC = "Seguimiento", "Reportes del contrato"
_INT = {
    "interno-indice": Ficha("travel_explore", S, "Encuentra cualquier dato del tablero y llega a él con un clic."),
    "interno-criticos": Ficha(
        "crisis_alert", S, "Lo que hay que atender hoy: personas que no van a llegar al 70 % si nadie actúa.",
        ("¿Quién no entra a la plataforma?", "¿Quién ya no alcanza el 70 %?", "¿Qué grupos concentran los casos?"),
        (("Gráficas", "Ruta que le falta a cada persona para el 70 % y grupos con más casos críticos."),
         ("Por grupo", "Casos críticos, sin plataforma y no alcanzan, grupo por grupo."),
         ("Estudiantes", "Cada caso crítico con su motivo, horas que faltan y clases que quedan; Excel."))),
    "interno-feedbacks": Ficha(
        "rate_review", S, "Feedbacks completados frente a la meta: uno por clase dictada, hasta 8.",
        ("¿Qué grupos van atrasados?", "¿Quién tiene 3 o más pendientes?"),
        (("Gráficas", "Promedio por grupo frente a su meta, distribución 0–8 y cumplimiento de cada Feedback."),
         ("Por grupo", "Tabla de Feedbacks por grupo."),
         ("Estudiantes", "Detalle por persona con pendientes; Excel."))),
    "interno-metas": Ficha(
        "payments", S, "Cuánto del contrato está asegurado y cuánto se proyecta en cada pago.",
        ("¿Cuánto dinero llevamos asegurado?", "¿Cumplimos cada índice de pago?", "¿Cuántos llegarán a aprobar?"),
        (("Proyección por cohorte", "Cuántas personas de cada cohorte llegarían a aprobar según su estado."),
         ("Personas", "Quién está en riesgo de no aprobar y qué ruta le falta."))),
    "interno-avance": Ficha(
        "monitoring", S, "Horas completadas, estado por ICP y aprobados día a día.",
        ("¿Cuántos aprueban cada día?", "¿Cómo se reparten las horas?", "¿A quién priorizar?"),
        (("Gráficas", "Histograma de horas, estado por grupo y aprobados por día (fines de semana y festivos en "
                      "azul)."),
         ("Lista de seguimiento", "Personas en curso ordenadas por urgencia, con ICP, horas, faltantes y motivo."))),
    "interno-cohortes": Ficha(
        "groups", S, "Organización de la formación: programas, grupos, docentes, cohortes y alertas del equipo.",
        ("¿Algún grupo pasa del tope de 30 activos?", "¿Qué docente tiene más grupos?",
         "¿Qué abandonos no tienen fecha o motivo?"),
        (("Programa y nivel", "Formalizados por programa y nivel, y diferencias de grupo con el SIS."),
         ("Grupos", "Activos por grupo frente al tope de 30."),
         ("Docentes", "Grupos a cargo de cada docente (máximo 3)."),
         ("Cohortes", "Enrolamiento, deserción y culminación por cohorte."),
         ("Alertas", "Alertas del seguimiento interno y del equipo formativo."))),
    "interno-asistencia": Ficha(
        "event_available", S, "Asistencia a las sesiones sincrónicas y avance en los cursos de la plataforma.",
        ("¿Cómo va la asistencia por día?", "¿Qué grupos no registran asistencia?", "¿Cómo avanzan los cursos?"),
        (("Tendencia", "Asistencia por día o por semana."),
         ("Por grupo", "Asistencia por grupo (la más baja arriba) y sesiones sin registrar."),
         ("Plataforma por curso", "Completado, en progreso y sin iniciar por curso."),
         ("Tabla", "Detalle de asistencia por grupo y sesión."))),
    "interno-consulta": Ficha(
        "person_search", S, "Consulta de una persona y lista de participantes con filtros.",
        ("¿Cómo va una persona en particular?",)),
    "interno-bases-formacion": Ficha(
        "sync", S, "Actualiza la DB Formación de Atenea y guarda los cortes diario, semanal y del 25.",
        ("¿Están al día las bases?", "¿Qué cortes faltan?", "¿Qué abandonos van a las bases?")),
    "interno-metodologia": Ficha("menu_book", S, "Cómo se calcula cada cifra del tablero."),
    "interno-estrategias": Ficha(
        "support_agent", RC, "Nivel de riesgo de la Estrategia 7.9 de cada estudiante y la acción que le toca.",
        ("¿Cuántos están en riesgo alto?", "¿Qué condición los pone en riesgo?", "¿Quién es elegible a incentivo?"),
        (("Gráficas", "Nivel de riesgo por grupo y condiciones que activan el nivel medio o alto."),
         ("Estudiantes", "Tabla con nivel, por qué, ICP, horas sincrónicas y asincrónicas; Excel."),
         ("Contacto y bitácora", "Llamadas y mensajes: totales, por nivel 7.9 y por grupo, tabla por participante "
                                 "y bitácora tipo chat por persona."),
         ("Cómo se calcula", "Criterios de cada nivel y fuentes."))),
    "interno-reporte-semanal": Ficha(
        "date_range", RC, "El reporte de la semana para la reunión de seguimiento, con cifras y análisis.",
        ("¿Cómo cerró la semana frente a la anterior?", "¿Quién abandonó esta semana y por qué?")),
    "interno-cortes-seguimiento": Ficha(
        "flag", RC, "Informe de los cortes de las semanas 2, 4, 6 y 8 de cada cohorte.",
        ("¿Cuántos van al ritmo de la línea base?", "¿Qué decisión toca en este corte?")),
    "interno-anexo-mensual": Ficha(
        "calendar_month", RC, "Anexo Técnico Mensual del 25: foto al 25 y movimientos del mes.",
        ("¿Qué entregamos a Atenea el 25?", "¿Qué pasó entre el 26 y el 25?")),
    "interno-permanencia": Ficha(
        "filter_alt", RC, "Cuántos siguen, cuántos van en ritmo y por qué se van.",
        ("¿Cuál es la retención por semana?", "¿Qué ruta o nivel deserta más?", "¿Quién abandonó?")),
    "interno-enfoque-diferencial": Ficha(
        "accessible", RC, "Seguimiento de las personas con discapacidad (dato sensible).",
        ("¿Quién con discapacidad va atrasado?", "¿Qué barreras tienen?")),
    "interno-uso-plataforma": Ficha(
        "query_stats", RC, "Cuántos beneficiarios usan la plataforma cada día, semana o mes.",
        ("¿Cuántos activos hubo esta semana?",)),
    "interno-grupos-docentes": Ficha(
        "co_present", RC, "Cada grupo y cada docente: avance, ritmo, asistencia y riesgo.",
        ("¿Qué grupo va peor?", "¿Cómo fue la asistencia de cada sesión?")),
    "interno-evidencias": Ficha(
        "video_library", RC, "Evidencias de formación: videos de n8n y reporte por lección como el de la plataforma.",
        ("¿Cómo genero el video de evidencias?", "¿Cuánto avanzó cada aprobado en cada lección?"),
        (("Videos de evidencia", "Formulario n8n que genera el video completo."),
         ("Reporte por lección", "Progreso y tiempo por curso y lección, con descarga CSV."))),
    "interno-revision-icp": Ficha(
        "fact_check", S, "Cómo se calcula el ICP de cada participante, con la línea base de cada cohorte.",
        ("¿Por qué esta persona tiene este ICP?", "¿Qué horas exige el plan esta semana?",
         "¿Cómo estaba el ICP de la cohorte al cierre de una semana?"),
        (("Por participante", "Cálculo paso a paso, filtros, buscador y CSV."),
         ("Línea base por cohorte", "Horas acumuladas por curso, nivel y semana del Detalle."),
         ("Reporte por cohorte y semana", "Excel al cierre de la semana, con confirmación."),
         ("Aprobados vs. SIS", "Por qué difieren los aprobados del tablero y los del SIS, persona por persona."))),
    "interno-certificacion-industria": Ficha(
        "workspace_premium", S, "Los cursos de Certificación Industria (Google Skills), medidos aparte de TCF10.",
        ("¿Cuántos están certificados en industria?", "¿Quién completó la Simulación 1 o la 2?",
         "¿A quién le falta adjuntar el entregable?", "¿Cómo va el índice de éxito del Pago 3?",
         "¿Qué notas sacaron en las simulaciones?", "¿Quién tiene avance del 0 %?"),
        (("Embudo y avance", "Inscritos, simulaciones, entregable y certificados por curso, cohorte y grupo."),
         ("Simulaciones", "Notas de Simulación 1 y 2: distribución y promedio por grupo."),
         ("Actividades y recursos", "Estado de cada lección, recurso y entregable; horas y notas."),
         ("Detalle por participante", "Cada persona en Excel y el reporte por actividad igual al Sheet manual."))),}
_AT = {
    "indice": Ficha("travel_explore", S, "Encuentra cualquier dato del tablero y llega a él con un clic."),
    "resumen": Ficha("dashboard", S, "La foto general del programa y las metas del contrato.",
                     ("¿Cuántos formalizados, en curso y aprobados hay?", "¿Cómo van las metas?")),
    "asistencia": Ficha("event_available", S, "Asistencia a las sesiones sincrónicas.",
                        ("¿Cómo va la asistencia por día, franja y grupo?",)),
    "progreso": Ficha("trending_up", S, "Horas completadas y avance hacia la aprobación.",
                      ("¿Cuántas horas llevan en promedio?", "¿Cómo avanzan los cursos?")),
    "participantes": Ficha("badge", S, "Listado nominal de participantes con su estado.",
                           ("¿En qué estado está cada participante?",)),
    "ficha": Ficha("person_search", S, "Todo sobre un participante.", ("¿Cómo va una persona en particular?",)),
    "como-se-calcula": Ficha("menu_book", S, "Fuentes y fórmulas."),
    "privacidad": Ficha("policy", S, "Aviso de privacidad, términos de uso, cookies y eliminación de datos."),
}
for _u, _f in list(_INT.items()):
    _a = _u.replace("interno-", "")
    if _a in ("estrategias", "reporte-semanal", "cortes-seguimiento", "anexo-mensual", "permanencia",
              "enfoque-diferencial", "uso-plataforma", "grupos-docentes"):
        _AT[_a] = Ficha(_f.icono, RC, _f.resumen.replace(" (dato sensible)", " (en agregado)"), _f.preguntas)
FICHAS: dict[str, Ficha] = {**_INT, **_AT}
