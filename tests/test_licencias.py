from clipformat import licencias

SECRETO = "secreto-solo-para-pruebas"


def test_licencia_valida():
    assert licencias.verificar(licencias.crear("Oficina", 30, SECRETO), SECRETO)["cliente"] == "Oficina"


def test_licencias_rechazadas():
    buena = licencias.crear("Oficina", 30, SECRETO)
    _, cuerpo, firma = buena.split(".")
    otro = licencias.crear("Otra", 999, SECRETO).split(".")[1]
    for mala in ("", "x", "CF1.a.b", f"CF1.{otro}.{firma}", buena + "a", licencias.crear("Oficina", -1, SECRETO)):
        assert licencias.verificar(mala, SECRETO) is None
    assert licencias.verificar(buena, "otro-secreto-distinto") is None
    assert licencias.verificar(buena, "") is None      # sin secreto no hay plan Pro
