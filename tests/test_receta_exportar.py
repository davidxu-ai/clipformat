import io

from conftest import analiza
from openpyxl import load_workbook

from clipformat import receta
from clipformat.aplicar import aplicar
from clipformat.exportar import exportar_csv, exportar_xlsx


def test_la_receta_repite_decisiones_sin_guardar_datos_personales():
    texto = "modalidad;email\n" + "Presencial;A@ejemplo.es\n" * 20 + "Presencal;B@ejemplo.es\n"
    informe = analiza(texto)
    guardada = receta.crear(informe, {p.id: None for p in informe.propuestas}, [])
    assert "ejemplo.es" not in str(guardada)

    nuevo = analiza("modalidad\nPresencal\nOnline\n")
    estado = receta.cargar(nuevo, receta.validar(guardada))
    seleccion = {i: None for i, marcada in estado["decisiones"].items() if marcada}
    assert aplicar(nuevo, seleccion).datos["modalidad"] == ["Presencial", "Online"]


def test_csv_neutraliza_formulas_pero_respeta_negativos():
    salida = exportar_csv(["a", "b"], [["=1+1", "-5"]]).decode("utf-8-sig")
    assert "'=1+1;-5" in salida


def test_excel_con_tipos_reales():
    r = aplicar(analiza("fecha;importe;codigo;nota\n15/03/2025;1.250€;007;=1+1\n01/04/2025;980,5;008;x\n"))
    hoja = load_workbook(io.BytesIO(exportar_xlsx(r))).active
    assert hoja["A2"].is_date
    assert hoja["B2"].value == 1250 and "€" in hoja["B2"].number_format
    assert hoja["C2"].value == "007"
    assert hoja["D2"].value == "=1+1" and hoja["D2"].data_type == "s"   # nunca como fórmula
