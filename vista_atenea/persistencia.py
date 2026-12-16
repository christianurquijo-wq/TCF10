from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

import streamlit as st

COOKIE = "tcf10_s"
RENOVAR_CADA_S = 300


def firmar(datos: dict, clave: bytes) -> str:
    cuerpo = base64.urlsafe_b64encode(json.dumps(datos, separators=(",", ":")).encode()).decode().rstrip("=")
    firma = hmac.new(clave, cuerpo.encode(), hashlib.sha256).hexdigest()
    return f"{cuerpo}.{firma}"


def leer(token: str | None, clave: bytes, ahora: float | None = None) -> tuple[dict | None, str]:
    if not token:
        return None, "ausente"
    try:
        cuerpo, firma = token.rsplit(".", 1)
        if not hmac.compare_digest(firma, hmac.new(clave, cuerpo.encode(), hashlib.sha256).hexdigest()):
            return None, "invalida"
        datos = json.loads(base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4)))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None, "invalida"
    if float(datos.get("e", 0)) < (time.time() if ahora is None else ahora):
        return datos, "vencida"
    return datos, "ok"


def _clave() -> bytes:
    from tcf10 import ajustes
    secreto = ajustes.valor("ATENEA_SESION_SECRETO")
    if not secreto:
        try:
            cuenta = dict(st.secrets.get("gcp_service_account", {}))
            secreto = "tcf10-sesion|" + str(cuenta.get("private_key", "")) + str(cuenta.get("private_key_id", ""))
        except Exception:
            secreto = ""
    return hashlib.sha256(secreto.encode()).digest() if secreto else b""


def _token_navegador() -> str | None:
    try:
        return st.context.cookies.get(COOKIE)
    except Exception:
        return None


def restaurar() -> tuple[dict | None, str]:
    clave = _clave()
    if not clave or st.session_state.get("pers_salio"):
        return None, "ausente"
    return leer(_token_navegador(), clave)


def _escribir(valor: str, max_age: int) -> None:
    import streamlit.components.v1 as components
    seguro = "; Secure" if str(getattr(st.context, "url", "") or "").startswith("https") else ""
    with st.container(key="pers_cookie", height=1, border=False):
        components.html(f"<script>document.cookie = {json.dumps(COOKIE + '=' + valor)} + "
                        f"'; path=/; max-age={max_age}; SameSite=Lax{seguro}';</script>", height=0)


def guardar(sesion: dict, vista: str, minutos: int) -> None:
    clave = _clave()
    if not clave or not sesion or sesion.get("via") not in ("usuario", "google"):
        return
    ahora = time.time()
    ultima = st.session_state.get("pers_escrita")
    if ultima and ultima[0] == vista and ahora - ultima[1] < RENOVAR_CADA_S:
        return
    datos = {"s": sesion.get("usuario") or sesion.get("nombre", ""), "n": sesion.get("nombre", ""),
             "v": sesion.get("via"), "vi": vista, "t": st.session_state.get("at_acepto", ""),
             "e": ahora + minutos * 60}
    _escribir(firmar(datos, clave), 12 * 3600)
    st.session_state["pers_escrita"] = (vista, ahora)


def borrar() -> None:
    st.session_state["pers_salio"] = True
    st.session_state["pers_borrar"] = True
    st.session_state.pop("pers_escrita", None)


def aplicar_borrado() -> None:
    if st.session_state.pop("pers_borrar", False):
        _escribir("", 0)
