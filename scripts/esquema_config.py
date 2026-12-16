from __future__ import annotations

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
os.chdir(RAIZ)
sys.path.insert(0, str(RAIZ))

CABECERA_ENV = """# TCF10 · ESQUEMA ÚNICO DE CONFIGURACIÓN (generado por scripts/esquema_config.py desde tcf10/ajustes.py)
# Local: copia este archivo como .env y llena los valores. El .env NO se sube a GitHub.
# Streamlit Cloud y SECRETS_BUNDLE de GitHub: las MISMAS claves, con comillas, al INICIO de los Secrets (antes de
# cualquier [sección]). Plantilla completa en .streamlit/secrets.toml.ejemplo.
# Las credenciales (cuenta de servicio, login de Google) NO van aquí: van en .streamlit/secrets.toml.
# Revisa todo con: python scripts/revisar_fuentes.py
"""

CREDENCIALES_TOML = """
# =================================================================================================================
# CREDENCIALES · las únicas secciones. Van DESPUÉS de todas las claves de arriba.
# =================================================================================================================
[gcp_service_account]
# Cuenta de servicio de Google (Sheets y Drive): pega aquí el contenido del JSON de la llave, clave = "valor".
type = "service_account"
project_id = ""
private_key_id = ""
private_key = ""
client_email = ""
client_id = ""
token_uri = "https://oauth2.googleapis.com/token"

# [gcp_service_account_bq]
# Opcional: cuenta exclusiva para BigQuery, mismo formato. Si no está, se usa la de arriba.

[auth]
# Inicio de sesión con Google (Streamlit OIDC)
redirect_uri = "https://<tu-app>.streamlit.app/oauth2callback"
cookie_secret = ""
client_id = ""
client_secret = ""
server_metadata_url = "https://accounts.google.com/.well-known/openid-configuration"

# [atenea.usuarios.prueba]
# Opcional: cuenta usuario/contraseña de la vista Atenea (una subsección por usuario).
# nombre = "Usuario de prueba Atenea"
# hash = "pbkdf2_sha256$200000$<sal>$<hash>"     # python scripts/crear_usuario_atenea.py
"""


def _linea(v, valor: str, toml: bool) -> list[str]:
    nota = v.descripcion + (f" · por defecto: {v.defecto}" if v.defecto else "") + \
        (" · OBLIGATORIA" if v.obligatoria else "")
    if toml:
        return [f"# {nota}", f"{v.nombre} = \"{valor}\""]
    return [f"# {nota}", f"{v.nombre}={valor}"]


def generar(valores: dict | None = None, toml: bool = False, incluir_actions: bool = True) -> str:
    from tcf10 import ajustes
    valores = valores or {}
    out, grupo = [], None
    for v in ajustes.REGISTRO:
        if v.vista == "actions" and not incluir_actions:
            continue
        if v.grupo != grupo:
            grupo = v.grupo
            out += ["", f"# ---------------------------------------------------------------- {grupo}"]
            if v.vista == "actions":
                out.append("# (en GitHub van como secrets del repositorio; en Streamlit Cloud no se usan)")
        out += _linea(v, valores.get(v.nombre, ""), toml)
    return "\n".join(out).lstrip("\n") + "\n"


def main() -> None:
    (RAIZ / ".env.example").write_text(CABECERA_ENV + "\n" + generar(), encoding="utf-8")
    toml = ("# TCF10 · Secrets de Streamlit Cloud (Settings › Secrets) · ESQUEMA ÚNICO, sin valores reales.\n"
            "# 1) Todas las variables como claves raíz, ARRIBA. 2) Debajo, solo las secciones de credenciales.\n"
            "# Generado por scripts/esquema_config.py desde tcf10/ajustes.py.\n\n"
            + generar(toml=True, incluir_actions=False) + CREDENCIALES_TOML)
    (RAIZ / ".streamlit").mkdir(exist_ok=True)
    (RAIZ / ".streamlit" / "secrets.toml.ejemplo").write_text(toml, encoding="utf-8")
    print("OK: .env.example y .streamlit/secrets.toml.ejemplo")
    if "--migrar" in sys.argv:
        from tcf10 import ajustes
        actuales = {v.nombre: ajustes.valor(v.nombre) for v in ajustes.REGISTRO}
        (RAIZ / ".env.nuevo").write_text(CABECERA_ENV + "\n" + generar(actuales), encoding="utf-8")
        (RAIZ / ".streamlit" / "secrets_raiz.nuevo.toml").write_text(
            "# Pega esto AL INICIO de los Secrets de Streamlit Cloud (antes de [gcp_service_account]).\n\n"
            + generar(actuales, toml=True, incluir_actions=False), encoding="utf-8")
        faltan = [v.nombre for v in ajustes.REGISTRO if v.obligatoria and not actuales[v.nombre]]
        print("OK: .env.nuevo y .streamlit/secrets_raiz.nuevo.toml con tus valores actuales (no se suben a GitHub)."
              + (f" Faltan obligatorias: {', '.join(faltan)}" if faltan else ""))


if __name__ == "__main__":
    main()
