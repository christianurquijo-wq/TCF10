from vista_atenea import persistencia as P


def test_firma_y_vencimiento():
    clave = b"k" * 32
    t = P.firmar({"s": "ana@kuepa.com", "v": "usuario", "vi": "atenea", "e": 1000.0}, clave)
    datos, estado = P.leer(t, clave, ahora=999.0)
    assert estado == "ok" and datos["s"] == "ana@kuepa.com"
    assert P.leer(t, clave, ahora=1001.0)[1] == "vencida"
    assert P.leer(t, b"x" * 32, ahora=0)[1] == "invalida"
    cuerpo, firma = t.rsplit(".", 1)
    falso = P.firmar({"s": "otro@x.com", "v": "usuario", "e": 9e9}, b"x" * 32).rsplit(".", 1)[0] + "." + firma
    assert P.leer(falso, clave)[1] == "invalida"
    assert P.leer(None, clave)[1] == "ausente" and P.leer("basura", clave)[1] == "invalida"
