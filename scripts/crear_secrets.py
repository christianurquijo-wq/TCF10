import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from tcf10 import ajustes


def toml_str(v: str) -> str:
    return json.dumps(v, ensure_ascii=False)


def bloque_bq(ruta: str) -> None:
    sa = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if sa.get("type") != "service_account":
        sys.exit("El archivo no es una llave de cuenta de servicio (type != service_account).")
    print("[gcp_service_account_bq]")
    for k, v in sa.items():
        print(f"{k} = {toml_str(v)}")


def main() -> None:
    if "--bq" in sys.argv:
        return bloque_bq(sys.argv[sys.argv.index("--bq") + 1])
    origen = Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "credenciales.json")
    sa = json.loads(origen.read_text(encoding="utf-8"))
    if sa.get("type") != "service_account":
        sys.exit("El archivo no es una llave de cuenta de servicio (type != service_account).")
    destino = RAIZ / ".streamlit" / "secrets.toml"
    if destino.exists() and "--forzar" not in sys.argv:
        sys.exit(f"{destino} ya existe. Usa --forzar para reemplazarlo.")
    lineas = [
        "[tcf10]",
        '# sheet_id = ""                               # cuando exista el Google Sheet operativo',
        '# Datos del SIS: copia de las vistas VTD10 en Google Sheets (sin BigQuery)',
        f'sis_sheet_id = {toml_str(ajustes.valor("TCF10_SIS_SHEET_ID"))}',
        '# Alternativa con BigQuery (requiere permisos sobre DVTD_SIS, DSTD_SIS y DSGE_SIS):',
        f'# sis_dataset = {toml_str(ajustes.valor("TCF10_SIS_DATASET_VISTAS"))}',
        f'# bq_project = {toml_str(sa.get("project_id", ""))}',
        "divisor_time_view = 3600",
        "",
        "[gcp_service_account]",
        *[f"{k} = {toml_str(v)}" for k, v in sa.items()],
        "",
    ]
    destino.parent.mkdir(exist_ok=True)
    destino.write_text("\n".join(lineas), encoding="utf-8")
    print(f"OK: {destino.relative_to(RAIZ)} creado para {sa.get('client_email')}")
    print("Siguiente: streamlit run app.py")


if __name__ == "__main__":
    main()
