"""Exportación del comparador de cotizaciones a Excel."""

import io
from datetime import UTC, datetime

from openpyxl import load_workbook

from app.models.enums import JobStatus
from app.services.extraction.quotes_report import Comparacion, Cotizacion, reporte_comparacion, reporte_listado
from app.services.recaudos.exportar import a_excel


def _dato(value, verified=True):
    return {"value": value, "page": 1, "quote": "x", "verified": verified}


def _extraido(nombre: str, total: float, verificado: bool = True) -> dict:
    return {
        "provider_name": nombre,
        "provider_tax_id": "900.123.456-7",
        "subtotal": _dato(total / 1.19),
        "tax": _dato(total - total / 1.19),
        "total": _dato(total, verificado),
        "warranty": _dato("2 años"),
        "warranty_months": 24,
        "delivery": _dato("15 días hábiles"),
        "delivery_days": 15,
        "delivery_business_days": True,
        "payment_terms": _dato("50 % anticipo"),
        "valid_until": _dato(None, False),
        "includes": ["andamios", "materiales"],
        "excludes": ["retiro de escombros"],
        "items": [{"description": "Pintura fachada", "quantity": 1, "unit": "gl", "total": total}],
    }


def _comparacion() -> Comparacion:
    return Comparacion(
        titulo="Pintura de fachada",
        estado=JobStatus.SUCCEEDED,
        creada=datetime(2026, 12, 10, 15, tzinfo=UTC),
        resultado={
            "best": {
                "total": "a",
                "warranty": None,
                "delivery": None,
                "min_total": 40_000_000,
                "max_total": 48_500_000,
            },
            "analysis": {
                "summary": "ImperTec es la más barata.",
                "comparability_warnings": ["Solo una incluye retiro de escombros."],
                "assessments": [
                    {"provider_name": "ImperTec", "strengths": ["Precio"], "weaknesses": ["Garantía corta"]}
                ],
                "recommendation": "Contratar ImperTec previa confirmación del alcance.",
            },
        },
        cotizaciones=[
            Cotizacion("cot-a.pdf", "ImperTec", _extraido("ImperTec", 40_000_000), "a"),
            Cotizacion("cot-b.pdf", "Fachadas SAS", _extraido("Fachadas SAS", 48_500_000, verificado=False), "b"),
        ],
    )


def _libro(r):
    return load_workbook(io.BytesIO(a_excel(r)))


def test_excel_de_una_comparacion() -> None:
    wb = _libro(reporte_comparacion(_comparacion(), "Conjunto Los Pinos"))
    assert wb.sheetnames == [
        "Resumen",
        "Cuadro comparativo",
        "Análisis",
        "Fortalezas y debilidades",
        "Alcance",
        "Ítems cotizados",
    ]
    ws = wb["Cuadro comparativo"]
    encabezados = [c.value for c in ws[4]]
    fila_a = dict(zip(encabezados, [c.value for c in ws[5]], strict=True))
    fila_b = dict(zip(encabezados, [c.value for c in ws[6]], strict=True))
    assert fila_a["Total"] == 40_000_000  # número, no texto: se puede sumar
    assert fila_a["Destacado"] == "Mejor precio"
    assert fila_b["Diferencia vs. más barata"] == 8_500_000
    assert fila_b["Datos por verificar"] == "Total"
    assert fila_a["Datos por verificar"] in (None, "")  # validez vacía no cuenta como "por verificar"
    assert ws["F5"].number_format.startswith('"$"')
    resumen = {wb["Resumen"].cell(i, 1).value: wb["Resumen"].cell(i, 2).value for i in range(6, 12)}
    assert resumen["Mejor precio"] == "ImperTec"


def test_excel_del_listado() -> None:
    pendiente = Comparacion("Ascensores", JobStatus.RUNNING, datetime(2026, 12, 1, tzinfo=UTC), {}, [])
    wb = _libro(reporte_listado([_comparacion(), pendiente], "Conjunto Los Pinos"))
    assert wb.sheetnames == ["Resumen", "Comparaciones", "Cotizaciones"]
    comp = wb["Comparaciones"]
    assert [comp.cell(5, j).value for j in (1, 3, 4, 8)] == ["Pintura de fachada", "Lista", 2, "ImperTec"]
    assert [comp.cell(6, j).value for j in (1, 3, 4)] == ["Ascensores", "En análisis", 0]
    cot = wb["Cotizaciones"]
    assert [cot.cell(i, 3).value for i in (5, 6)] == ["ImperTec", "Fachadas SAS"]  # ordenadas por total
    assert cot.cell(5, 7).value == 40_000_000


def test_listado_vacio() -> None:
    wb = _libro(reporte_listado([], "Conjunto Los Pinos"))
    ws = wb["Cotizaciones"]
    assert ws.cell(4, 3).value == "Proveedor" and ws.cell(5, 1).value is None  # solo encabezados
