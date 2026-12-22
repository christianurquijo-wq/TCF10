from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv
    load_dotenv(RAIZ / ".env", override=False)
except ImportError:
    pass


@dataclass(frozen=True)
class Var:
    nombre: str
    grupo: str
    descripcion: str
    seccion: str | None = None
    clave: str | None = None
    tipo: str = "texto"
    vista: str = "ambas"
    pestanas: tuple = ()
    obligatoria: bool = False
    defecto: str = ""
    secreta: bool = False
    superponer: bool = True


G1 = "1. Google Sheets que alimentan el tablero (solo lectura)"
G2 = "2. Google Sheets y carpetas donde el tablero escribe"
G3 = "3. SIS en BigQuery"
G4 = "4. Nombres de pestañas (déjalos vacíos si no cambian)"
G5 = "5. Parámetros"
G6 = "6. Acceso a la vista interna (Consulta) y a la vista Atenea"
G7 = "7. Looker Studio (página oculta)"
G8 = "8. Solo GitHub Actions (bitácora de corridas)"

REGISTRO: tuple[Var, ...] = (
    Var("TCF10_SHEET_ID", G1, "DB Formalización TCF10: base de beneficiarios, nombres/documentos (vista Atenea) y "
        "usuarios de la vista Atenea", "tcf10", "sheet_id", "sheet_lectura", "ambas", ("USUARIOS STREAMLIT",), True),
    Var("TCF10_ASIGNACION_SHEET_ID", G1, "Asignación docente · TC Formación: programa, nivel, grupo, docente, gestor, "
        "franja", "tcf10", "asignacion_sheet_id", "sheet_lectura", "ambas", ("Base de estudiantes",), True),
    Var("TCF10_SEGUIMIENTO_SHEET_ID", G1, "Seguimiento general interno: abandono confirmado e incentivos. La vista interna ESCRIBE en la pestaña «ENVÍOS ATENEA» (Editor)", "tcf10",
        "seguimiento_sheet_id", "sheet_lectura", "ambas", ("SEGUIMIENTO GENERAL", "INCENTIVOS"), True),
    Var("TCF10_CORREOS_SHEET_ID", G1, "Registro de correos del buzón del proyecto (Apps Script "
        "scripts/apps_script_registro_correos.gs): correos de y para los participantes en la contactabilidad. "
        "Vacía = sin correos", "tcf10", "correos_sheet_id", "sheet_lectura", "ambas", ("CORREOS",)),
    Var("TCF10_SIS_SHEET_ID", G1, "Copia del SIS en Google Sheets. Déjala vacía si se usa TCF10_SIS_DATASET",
        "tcf10", "sis_sheet_id", "sheet_lectura", "ambas"),
    Var("DB_FORMACION_IDS", G2, "DB Formación Cohorte 1,Cohorte 2 (separados por coma, sin espacios): pestaña "
        "Seg.Formación", "db_formacion", "ids", "sheet_escritura", "interna", ("Seg.Formación",), True),
    Var("DB_FORMACION_CARPETA_CORTES", G2, "Carpeta de cortes diario/semanal/mensual (unidad compartida; la cuenta de "
        "servicio como Administrador de contenido)", "db_formacion", "carpeta_cortes", "carpeta", "interna",
        obligatoria=True),
    Var("TCF10_REGISTRO_SHEET_ID", G2, "Registro de accesos y descargas de la vista Atenea (vacía = usa la Asignación "
        "docente)", "atenea", "registro_sheet_id", "sheet_escritura", "atenea"),
    Var("LOOKER_SHEET_ID", G2, "«TCF10 · Datos Looker Atenea»: tablas para el informe de Looker Studio", "looker",
        "sheet_id", "sheet_escritura", "atenea"),
    Var("TCF10_SIS_DATASET", G3, "proyecto.dataset del SIS. Si está, la app lee BigQuery y no TCF10_SIS_SHEET_ID",
        "tcf10", "sis_dataset", "bigquery"),
    Var("TCF10_DS_LLAMADAS", G3, "proyecto.dataset de la central telefónica (EGE400600_call_log). Vacía = proyecto del "
        "SIS + DSGE_MSC", vista="ambas", defecto="<proyecto del SIS>.DSGE_MSC"),
    Var("TCF10_DS_CRM", G3, "proyecto.dataset del CRM (leads y asesores). Vacía = proyecto del SIS + DSTD_CRM",
        vista="ambas", defecto="<proyecto del SIS>.DSTD_CRM"),
    Var("TCF10_DS_SIS_CRUDO", G3, "proyecto.dataset de tablas crudas del SIS (usuarios, roles, mensajes). Vacía = "
        "proyecto del SIS + DSTD_SIS", vista="ambas", defecto="<proyecto del SIS>.DSTD_SIS"),
    Var("TCF10_SIS_DATASET_VISTAS", G3, "proyecto.dataset de las vistas VTD10 (descarga de vistas crudas en la vista "
        "Atenea; vacía = TCF10_SIS_DATASET)", "tcf10", "sis_dataset", "bigquery", "atenea", superponer=False),
    Var("TCF10_BQ_PROJECT", G3, "Proyecto donde corren (y se cobran) las consultas (vacía = el de la cuenta de "
        "servicio)", "tcf10", "bq_project", "bigquery"),
    Var("TCF10_PESTANA_BENEFICIARIOS", G4, "Pestaña de beneficiarios de la DB Formalización", "tcf10",
        "pestana_beneficiarios", defecto="BENEFICIARIOS (o la primera que tenga NUMERO_DOCUMENTO)"),
    Var("TCF10_PESTANA_COHORTES", G4, "Pestaña de cohortes de la DB Formalización", "tcf10", "pestana_cohortes",
        defecto="COHORTES"),
    Var("TCF10_ASIGNACION_PESTANA", G4, "Pestaña de la Asignación docente", "tcf10", "asignacion_pestana",
        defecto="Base de estudiantes"),
    Var("TCF10_SEGUIMIENTO_PESTANA", G4, "Pestaña del seguimiento general interno", "tcf10", "seguimiento_pestana",
        defecto="SEGUIMIENTO GENERAL"),
    Var("TCF10_INCENTIVOS_PESTANA", G4, "Pestaña de incentivos del seguimiento interno", "tcf10",
        "incentivos_pestana", defecto="INCENTIVOS"),
    Var("TCF10_ANALISIS_PESTANA", G4, "Pestaña del seguimiento interno con el análisis escrito de los reportes",
        "tcf10", "analisis_pestana", defecto="ANÁLISIS REPORTES"),
    Var("TCF10_ENVIOS_PESTANA", G4, "Pestaña del seguimiento interno con el historial de envíos a ATENEA del reporte "
        "por lección (la app la crea; necesita Editor)", vista="interna", defecto="ENVÍOS ATENEA"),
    Var("TCF10_CORREOS_PESTANA", G4, "Pestaña del registro de correos", "tcf10", "correos_pestana",
        defecto="CORREOS"),
    Var("ATENEA_USUARIOS_PESTANA", G4, "Pestaña de usuarios de la vista Atenea (en la DB Formalización)", "atenea",
        "usuarios_pestana", vista="atenea", defecto="USUARIOS STREAMLIT"),
    Var("TCF10_ICP_INICIOS", G5, "ICP: fecha de inicio fija de cada cohorte, en orden (Cohorte 1,Cohorte 2), "
        "AAAA-MM-DD separadas por coma. Las 8 semanas del plan se cuentan desde aquí y cierran el domingo. Vacía = "
        "la fecha de inicio de la pestaña COHORTES", "tcf10", "icp_inicios", defecto="2026-11-10,2026-11-17"),
    Var("TCF10_CURSOS_EXCLUIDOS", G5, "Cursos del SIS que NO cuentan para horas, ICP ni aprobación (expresión regular "
        "sobre el nombre del curso, sin distinguir mayúsculas). Dic-2026: los de Certificación Industria (se "
        "miden aparte en su propia página) y los de Prueba Técnica", "tcf10", "cursos_excluidos",
        defecto=r"certificaci[oó]n\s*(de\s*)?industria|prueba\s+t[eé]cnica"),
    Var("TCF10_ICP_DECIMALES", G5, "Decimales del porcentaje del ICP en la DB Formación y los cortes (0 a 6). Lo que se "
        "elija en «Bases de formación» manda sobre este valor", "db_formacion", "icp_decimales", vista="interna",
        defecto="4"),
    Var("TCF10_ESTADOS_ATENEA", G5, "Estados de formación autorizados por ATENEA (ESTADO_ESTUDIANTE), separados por "
        "coma. Todo reporte con otro estado o con campos clave vacíos se marca en el banner de «Bases de formación»",
        "db_formacion", "estados_atenea", vista="interna",
        defecto="En Formación,En Seguimiento,En Riesgo Deserción Bajo,En Riesgo Deserción Alto,Matriculado Inactivo,"
                "Aprobado Operador,No Aprobado,Abandono de Formación"),
    Var("TCF10_GRUPOS_EXCLUIDOS", G5, "Grupos del SIS que no son de formación TCF10 (expresión regular sobre el nombre "
        "del grupo): no se usan como grupo de la persona ni suman asistencias. Dic-2026: los de Certificación "
        "Industria («-CI»)", "tcf10", "grupos_excluidos", defecto=r"-\s*ci\s*$"),
    Var("TCF10_CI_CURSO_MARKETING", G5, "ID (course_id) del curso Certificación Industria nivel básico - Marketing",
        vista="interna"),
    Var("TCF10_CI_RECURSO_ENTREGABLE_MARKETING", G5, "ID (resource_id) del recurso «Entregable: nivel básico - "
        "Marketing»", vista="interna"),
    Var("TCF10_CI_CONFIG_ENTREGABLE_MARKETING", G5, "ID de la configuración (academic_resource_config) del entregable "
        "de Marketing", vista="interna"),
    Var("TCF10_CI_CATEGORIA_CONFIG_ENTREGABLE", G5, "ID de la categoría (SOURCE_CONFIG_CATEGORY) de las "
        "configuraciones de entregables", vista="interna"),
    Var("TCF10_CI_ENTREGABLES_DESDE", G5, "Fecha (AAAA-MM-DD) desde la que cuentan los intentos de carga del "
        "entregable", vista="interna", defecto="2026-12-07"),
    Var("TCF10_CI_CONFIGS_DESDE", G5, "Fecha (AAAA-MM-DD) desde la que se buscan configuraciones nuevas de "
        "entregable (rondas)", vista="interna", defecto="2026-12-01"),
    Var("TCF10_CACHE_MINUTOS", G5, "Minutos que se guardan en memoria los datos leídos", "tcf10", "cache_minutos",
        defecto="360"),
    Var("TCF10_DIVISOR_TIME_VIEW", G5, "Divisor del tiempo de plataforma del SIS (segundos → horas)", "tcf10",
        "divisor_time_view", defecto="3600"),
    Var("TCF10_EVIDENCIAS_MAX_GB", G5, "Tope de GB facturados por consulta del reporte por lección (Evidencias de "
        "formación)", vista="interna", defecto="5"),
    Var("TCF10_N8N_EVIDENCIAS_URL", G5, "Formulario n8n que genera los videos de evidencia (página Evidencias de "
        "formación)", tipo="enlace", vista="interna", defecto="https://n8n.kuepa.com/form/tc10-audit"),
    Var("TCF10_SLUG_LLAMADAS", G5, "SLUG del programa en la central telefónica", defecto="talento-capital-formacion-10"),
    Var("TCF10_CONTACTO_MAX_GB", G5, "Tope de GB facturados por consulta de llamadas o mensajes", defecto="20"),
    Var("TCF10_DEMO", G5, "true = usar los datos SINTÉTICOS de data/demo/ (solo pruebas). Con Secrets reales "
        "déjala vacía: si falta algo, el tablero dice qué falta en vez de mostrar el demo", defecto="vacía"),
    Var("ATENEA_DOMINIOS", G6, "Dominios que entran a la vista Atenea con Google (separados por coma)", "atenea",
        "dominios", "lista", "atenea", defecto="agenciaatenea.gov.co,kuepa.com"),
    Var("ATENEA_CORREOS", G6, "Correos sueltos autorizados en la vista Atenea", "atenea", "correos", "lista",
        "atenea"),
    Var("ATENEA_INTERNOS", G6, "Correos (Google) que ven el botón «Vista interna»", "atenea", "internos", "lista",
        "interna"),
    Var("ATENEA_CORREO_URL", G6, "URL del Apps Script que envía los códigos para crear/recuperar contraseña",
        "atenea", "correo_url", "enlace", "atenea", secreta=True),
    Var("ATENEA_CORREO_SECRETO", G6, "Secreto compartido con ese Apps Script", "atenea", "correo_secreto", "texto",
        "atenea", secreta=True),
    Var("ATENEA_SESION_SECRETO", G6, "Clave para firmar la cookie que mantiene la sesión al refrescar la página "
        "(vacía = se deriva de la cuenta de servicio). Cambiarla cierra todas las sesiones abiertas", "atenea",
        "sesion_secreto", "texto", "ambas", secreta=True),
    Var("ATENEA_SIN_LOGIN", G6, "true = vista Atenea SIN inicio de sesión (solo pruebas; nunca en producción)",
        "atenea", "sin_login", vista="atenea", defecto="false"),
    Var("TCF10_CONSULTA_DOMINIOS", G6, "Dominios autorizados en la página interna «Consulta» (vacía = ATENEA… / "
        "kuepa.com)", "tcf10", "consulta_dominios", "lista", "interna", defecto="kuepa.com"),
    Var("TCF10_CONSULTA_CORREOS", G6, "Correos sueltos autorizados en «Consulta»", "tcf10", "consulta_correos",
        "lista", "interna"),
    Var("TCF10_SIN_LOGIN", G6, "true = «Consulta» sin inicio de sesión (solo pruebas)", "tcf10", "sin_login",
        vista="interna", defecto="false"),
    Var("TCF10_LOOKER_URL", G7, "Enlace de inserción del informe (…/embed/reporting/…)", "atenea", "looker_url",
        "enlace", "atenea"),
    Var("OPS_SHEET_ID", G8, "Sheet de la bitácora de corridas (ops_logger.py)", tipo="sheet_escritura",
        vista="actions"),
    Var("OPS_LOG_SA_JSON", G8, "Contenido JSON de la cuenta que escribe la bitácora (secret del repositorio)",
        vista="actions", secreta=True),
    Var("OPS_LOG_SA_FILE", G8, "Ruta local al JSON de la cuenta que escribe la bitácora (en Actions: secret "
        "OPS_LOG_SA_JSON)", vista="actions"),
    Var("OPS_ALERT_WEBHOOK", G8, "Webhook de alertas cuando una corrida falla", tipo="enlace", vista="actions",
        secreta=True),
    Var("OPS_ALERT_TOKEN", G8, "Token de ese webhook", vista="actions", secreta=True),
)
POR_NOMBRE = {v.nombre: v for v in REGISTRO}
LISTAS = {v.nombre for v in REGISTRO if v.tipo == "lista"}

SECCIONES_CREDENCIALES = {
    "gcp_service_account": "Cuenta de servicio de Google (Sheets y Drive). Pega el contenido del JSON de la llave.",
    "gcp_service_account_bq": "Opcional: cuenta exclusiva para BigQuery (si no está, se usa la anterior).",
    "auth": "Inicio de sesión con Google de Streamlit (OIDC): redirect_uri, cookie_secret, client_id, client_secret, "
            "server_metadata_url.",
    "atenea.usuarios": "Opcional: cuentas usuario/contraseña de la vista Atenea, una subsección por usuario con "
                       "nombre y hash (python scripts/crear_usuario_atenea.py).",
}

VARIABLES = {v.nombre: (v.seccion, v.clave) for v in REGISTRO if v.seccion}
FUENTES = {v.nombre: (v.seccion, v.clave, v.tipo, v.descripcion, v.vista, v.pestanas, v.obligatoria)
           for v in REGISTRO if v.tipo in ("sheet_lectura", "sheet_escritura", "carpeta", "bigquery", "enlace")
           and not v.secreta}
CFG_TCF10 = tuple(v.clave for v in REGISTRO if v.seccion == "tcf10")


class FaltaAjuste(RuntimeError):
    pass


def _secrets():
    try:
        import streamlit as st
        return st.secrets
    except Exception:
        return None


def _crudo(nombre: str):
    v = os.getenv(nombre, "").strip()
    if v:
        return v
    s = _secrets()
    if s is None:
        return None
    try:
        if nombre in s and str(s[nombre]).strip() not in ("", "[]"):
            return s[nombre]
        seccion, clave = VARIABLES.get(nombre, (None, None))
        if seccion and seccion in s:
            return s[seccion].get(clave)
    except Exception:
        return None
    return None


def origen(nombre: str) -> str:
    if os.getenv(nombre, "").strip():
        return "entorno/.env"
    s = _secrets()
    try:
        if s is not None and nombre in s and str(s[nombre]).strip():
            return "Secrets (raíz)"
        seccion, clave = VARIABLES.get(nombre, (None, None))
        if s is not None and seccion and seccion in s and str(s[seccion].get(clave, "") or "").strip():
            return f"Secrets [{seccion}] {clave} (histórico)"
    except Exception:
        pass
    return "falta"


def _mensaje(nombre: str) -> str:
    return (f"Falta la variable {nombre}. Agrégala al archivo .env de la raíz del proyecto (ver .env.example) o, en "
            f"Streamlit Cloud, como clave raíz al inicio de los Secrets: {nombre} = \"…\".")


def valor(nombre: str, obligatorio: bool = False) -> str:
    v = _crudo(nombre)
    if isinstance(v, (list, tuple)):
        v = ",".join(str(x) for x in v)
    v = "" if v is None else str(v).strip()
    if not v and obligatorio:
        raise FaltaAjuste(_mensaje(nombre))
    return v


def lista(nombre: str, obligatorio: bool = False) -> list[str]:
    v = _crudo(nombre)
    items = [str(x).strip() for x in v] if isinstance(v, (list, tuple)) else str(v or "").split(",")
    items = [x for x in (i.strip() for i in items) if x]
    if not items and obligatorio:
        raise FaltaAjuste(_mensaje(nombre))
    return items


def seccion(nombre: str) -> dict:
    s = _secrets()
    try:
        base = dict(s.get(nombre, {})) if s is not None else {}
    except Exception:
        base = {}
    for v in REGISTRO:
        if v.seccion != nombre or not v.clave or not v.superponer:
            continue
        crudo = os.getenv(v.nombre, "").strip() or _raiz(s, v.nombre)
        if crudo in (None, ""):
            continue
        base[v.clave] = lista(v.nombre) if v.nombre in LISTAS else crudo
    return base


def _raiz(s, nombre: str):
    try:
        return s[nombre] if s is not None and nombre in s and str(s[nombre]).strip() not in ("", "[]") else None
    except Exception:
        return None
