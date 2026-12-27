import pytest
from conftest import analiza, una_columna

from clipformat.aplicar import aplicar
from clipformat.valores import cif_valido, dni_valido, partir_numero


@pytest.mark.parametrize("nombre,entrada,salida", [
    ("fecha", ["3/15/2025", "24-10-25", "3 de marzo de 2025", "45901", "2025-04-01"],
     ["15/03/2025", "24/10/2025", "03/03/2025", "01/09/2025", "01/04/2025"]),
    ("activo", ["1", "True", "no", "S", "0"], ["Sí", "Sí", "No", "Sí", "No"]),
    ("importe", ["1.250€", "980,5", "1100 EUR", "875,25 €"], ["1250,00", "980,50", "1100,00", "875,25"]),
    ("telefono", ["600 111 222", "+34 600333444", "600-555-666"], ["600111222", "600333444", "600555666"]),
    ("dni", ["12345678z", "00.000.001-R", "00000000t"], ["12345678Z", "00000001R", "00000000T"]),
    ("iban", ["es9121000418450200051332", "ES91-2100-0418-4502-0005-1332"], ["ES91 2100 0418 4502 0005 1332"] * 2),
    ("provincia", ["Alacant", "castelló", "VALENCIA"], ["Alicante", "Castellón", "Valencia"]),
    ("cp", ["8001", "46022", "3005"], ["08001", "46022", "03005"]),
    ("hora", ["9h30", "18:00", "7.05"], ["09:30", "18:00", "07:05"]),
    ("email", ["ANA@EJEMPLO.ES", "luis@ejemplo.es"], ["ana@ejemplo.es", "luis@ejemplo.es"]),
    ("matricula", ["1234bcd", "5678-FGH"], ["1234 BCD", "5678 FGH"]),
])
def test_cada_tipo_unifica_su_formato(nombre, entrada, salida):
    assert una_columna(nombre, entrada)[0] == salida


def test_los_formatos_se_pueden_elegir():
    assert una_columna("fecha", ["31/12/2025"], fecha="iso")[0] == ["2025-12-31"]
    assert una_columna("activo", ["si", "no"], booleano="1/0")[0] == ["1", "0"]
    assert una_columna("importe", ["1250"], importe="euros")[0] == ["1.250,00 €"]


def test_una_columna_solo_con_unos_y_ceros_se_confirma():
    valores, informe = una_columna("hijos", ["1", "0", "0", "1"])
    assert valores == ["1", "0", "0", "1"]
    assert next(p for p in informe.propuestas if p.tipo == "booleano").confianza == "revisar"


def test_fecha_ambigua_no_se_adivina():
    valores, informe = una_columna("fecha", ["1/2/2025", "3/4/2025"])
    assert valores == ["1/2/2025", "3/4/2025"]
    assert any("ambig" in i.mensaje for i in informe.incidencias)
    assert una_columna("fecha", ["1/2/2025", "3/4/2025"], orden_fecha="dmy")[0] == ["01/02/2025", "03/04/2025"]


def test_lo_que_no_se_entiende_se_avisa_y_no_se_borra():
    valores, informe = una_columna("fecha", ["13/02/2025", "24/10/2025", "15/03/2025", "20/05/2025", "pendiente"])
    assert valores[-1] == "pendiente"
    assert any("pendiente" in i.ejemplos for i in informe.incidencias)


def test_sexo_con_letra_ambigua_no_se_adivina():
    valores, _ = una_columna("sexo", ["H", "M", "F", "Mujer"])
    assert valores == ["Hombre", "M", "Mujer", "Mujer"]


def test_digitos_de_control():
    assert dni_valido("00000000T") and not dni_valido("00000000A")
    assert cif_valido("A58818501") and not cif_valido("A58818500")


def test_numeros_ambiguos_o_con_ceros_no_se_tocan():
    assert partir_numero("1.250,50") == ("1250.50", ",")
    assert partir_numero("1.234") is None
    assert partir_numero("007") is None


def test_errata_se_propone_pero_no_se_aplica_sola():
    valores, informe = una_columna("modalidad", ["Presencial"] * 20 + ["Presencal"])
    assert valores[-1] == "Presencal"
    errata = next(p for p in informe.propuestas if p.tipo == "errata")
    assert errata.confianza == "revisar"
    assert set(aplicar(informe, {errata.id: None}).datos["modalidad"]) == {"Presencial"}


def test_forzar_el_tipo_de_una_columna():
    informe = analiza("codigo\n8001\n3005\n", tipos={"codigo": "cp"})
    assert aplicar(informe).datos["codigo"] == ["08001", "03005"]


def test_columnas_y_filas_repetidas():
    informe = analiza("a;a;b\nx;x;1\ny;y;2\ny;y;2\n")
    resultado = aplicar(informe)
    assert resultado.columnas == ["a", "b"] and len(resultado.filas) == 3  # las filas requieren confirmación
    filas = next(p for p in informe.propuestas if p.tipo == "filas_duplicadas")
    assert len(aplicar(informe, {filas.id: None}).filas) == 2
