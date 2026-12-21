import pandas as pd

from tcf10 import config as C
from tcf10 import conciliacion as K
from tcf10.base_atenea import huella


def test_motivos_de_cada_diferencia():
    sis = pd.DataFrame({"id_sis": [1, 2, 3, 4, C.USUARIOS_PRUEBA[0], 6],
                        "documento": ["101", "102", "103", "104", "999", "106"],
                        "horas_sinc": [31.5] * 6, "horas_asinc": [40.0] * 6})
    base = pd.DataFrame({"id_sis": [1, 3, 40, 6, 7], "huella": huella(pd.Series(["101", "103", "104", "106", "107"])),
                         "enrolado": [True, False, True, True, True],
                         "riesgo": [C.APROBADO, C.NO_FORMALIZADO, C.APROBADO, C.EN_SEGUIMIENTO, C.APROBADO],
                         "horas_validas": [71.5, 71.5, 71.5, 50.0, 64.0]})
    c = K.conciliar(sis, base).set_index("id_sis")
    assert c.loc[1, "motivo"] == K.EN_AMBOS
    assert c.loc[2, "motivo"] == K.SIN_BASE
    assert c.loc[3, "motivo"] == K.NO_FORMALIZADO
    assert c.loc[4, "motivo"] == K.OTRO_ID and c.loc[4, "id_sis_tablero"] == 40
    assert c.loc[C.USUARIOS_PRUEBA[0], "motivo"] == K.PRUEBA
    assert c.loc[6, "motivo"].startswith(K.OTRO_ESTADO)
    assert c.loc[7, "motivo"] == K.SOLO_TABLERO
    r = K.resumen(c.reset_index(), base)
    assert r == {"sis": 6, "tablero": 3, "diferencias": 6}
