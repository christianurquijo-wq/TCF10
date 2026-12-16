import re

from tcf10 import indice as IX
from tcf10.ajustes import RAIZ


def test_cada_pagina_del_menu_esta_en_el_indice_y_viceversa():
    app = (RAIZ / "atenea_app.py").read_text(encoding="utf-8")
    menu = set(re.findall(r'url_path="([^"]+)"', app))
    activas = {u for u in menu if f'url_path="{u}"' in "\n".join(
        ln for ln in app.splitlines() if not ln.strip().startswith("#"))}
    assert set(IX.PAGINAS) == activas, set(IX.PAGINAS) ^ activas
    for p in IX.PAGINAS.values():
        assert (RAIZ / p.ruta).exists(), p.ruta
        assert f'"{p.ruta}"' in app, f"{p.ruta} no está en el menú"
        assert all(r in IX.PAGINAS for r in p.relacionadas), p.url


def test_cada_entrada_apunta_a_una_pestana_que_existe():
    for e in IX.ENTRADAS:
        p = IX.PAGINAS[e.pagina]
        if e.pestana:
            txt = (RAIZ / p.ruta).read_text(encoding="utf-8")
            m = re.search(r"pestanas\(\[(.*?)\],\s*\"(\w+)\"\)", txt, re.S)
            assert m and p.tabs == m.group(2), f"{p.ruta}: clave de pestañas"
            assert f'"{e.pestana}"' in m.group(1), f"{e.titulo}: pestaña «{e.pestana}» no existe en {p.ruta}"
    assert len(IX.ENTRADAS) >= 100


def test_buscador():
    r = IX.buscar("aprobados por día", "interna")
    assert r[0].pagina == "interno-avance" and r[0].pestana == "Gráficas"
    assert IX.buscar("retencion semanal", "atenea")
    assert all(IX.PAGINAS[e.pagina].vista == "atenea" for e in IX.buscar("", "atenea"))
    assert any(e.pagina.startswith("interno-") for e in IX.buscar("discapacidad", "interna"))
    assert not IX.buscar("zzzz no existe", "interna")


def test_ficha_de_cada_pagina_y_sus_pestanas():
    assert set(IX.FICHAS) == set(IX.PAGINAS)
    for url, f in IX.FICHAS.items():
        p = IX.PAGINAS[url]
        assert f.seccion in (IX.S, IX.RC) and f.resumen
        if f.pestanas:
            txt = (RAIZ / p.ruta).read_text(encoding="utf-8")
            m = re.search(r"pestanas\(\[(.*?)\],\s*\"(\w+)\"\)", txt, re.S)
            nombres = re.findall(r'"([^"]+)"', m.group(1))
            assert [n for n, _ in f.pestanas] == nombres, f"{url}: pestañas {nombres}"
