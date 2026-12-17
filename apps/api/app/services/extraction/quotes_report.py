"""Exportación del comparador de cotizaciones a Excel.

Arma `Reporte` neutros (los mismos que usan Recaudos, Cartera y Activos) para que
`recaudos.exportar.a_excel` los dibuje: montos como números en pesos, filtros y
encabezados fijos. Dos informes:

- `reporte_comparacion`: una comparación completa (cuadro comparativo, análisis,
  alcance, ítems y evaluación por proveedor).
- `reporte_listado`: todas las comparaciones y todas sus cotizaciones en filas,
  para filtrar y sumar en Excel.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from app.models.enums import JobStatus
from app.services.recaudos.dominio import TZ
from app.services.recaudos.reportes import Columna, Reporte, Tabla


@dataclass
class Cotizacion:
    documento: str
    proveedor: str | None
    extraido: dict[str, Any] | None
    document_id: str


@dataclass
class Comparacion:
    titulo: str
    estado: JobStatus
    creada: datetime
    resultado: dict[str, Any]
    cotizaciones: list[Cotizacion]


ESTADOS = {
    JobStatus.SUCCEEDED: "Lista",
    JobStatus.FAILED: "Con error",
}
CAMPOS_VERIFICABLES = {
    "subtotal": "Subtotal",
    "tax": "IVA",
    "total": "Total",
    "warranty": "Garantía",
    "delivery": "Entrega",
    "payment_terms": "Forma de pago",
    "valid_until": "Validez",
}


def _estado(e: JobStatus) -> str:
    return ESTADOS.get(e, "En análisis")


def _valor(ex: dict[str, Any], campo: str) -> Any:
    dato = ex.get(campo) or {}
    return dato.get("value") if isinstance(dato, dict) else None


def _entrega(ex: dict[str, Any]) -> str | None:
    texto = _valor(ex, "delivery")
    dias = ex.get("delivery_days")
    if dias and not texto:
        return f"{dias} días{' hábiles' if ex.get('delivery_business_days') else ''}"
    return texto


def _por_verificar(ex: dict[str, Any]) -> str:
    """Datos presentes que NO se encontraron escritos en el documento."""
    pendientes = [
        etiqueta
        for campo, etiqueta in CAMPOS_VERIFICABLES.items()
        if isinstance(ex.get(campo), dict)
        and ex[campo].get("value") not in (None, "")
        and not ex[campo].get("verified")
    ]
    return ", ".join(pendientes)


def _destacados(c: Comparacion, q: Cotizacion) -> str:
    best = c.resultado.get("best") or {}
    etiquetas = {"total": "Mejor precio", "warranty": "Mayor garantía", "delivery": "Entrega más rápida"}
    return ", ".join(texto for clave, texto in etiquetas.items() if best.get(clave) == q.document_id)


def _proveedor(q: Cotizacion) -> str:
    return q.proveedor or (q.extraido or {}).get("provider_name") or q.documento


def _rango(fechas: list[datetime], generado: datetime) -> tuple[date, date]:
    if not fechas:
        return generado.date(), generado.date()
    locales = [f.astimezone(TZ).date() for f in fechas]
    return min(locales), max(locales)


# --- Una comparación ----------------------------------------------------------------------

COLUMNAS_CUADRO = [
    Columna("Proveedor"),
    Columna("NIT"),
    Columna("Documento"),
    Columna("Subtotal", "dinero"),
    Columna("IVA", "dinero"),
    Columna("Total", "dinero"),
    Columna("Diferencia vs. más barata", "dinero"),
    Columna("Garantía"),
    Columna("Garantía (meses)", "entero"),
    Columna("Plazo de entrega"),
    Columna("Forma de pago"),
    Columna("Validez de la oferta"),
    Columna("Destacado"),
    Columna("Datos por verificar"),
]


def _fila_cuadro(c: Comparacion, q: Cotizacion, minimo: float | None) -> list[Any]:
    ex = q.extraido or {}
    total = _valor(ex, "total")
    return [
        _proveedor(q),
        ex.get("provider_tax_id"),
        q.documento,
        _valor(ex, "subtotal"),
        _valor(ex, "tax"),
        total,
        (total - minimo) if total is not None and minimo is not None else None,
        _valor(ex, "warranty"),
        ex.get("warranty_months"),
        _entrega(ex),
        _valor(ex, "payment_terms"),
        _valor(ex, "valid_until"),
        _destacados(c, q),
        _por_verificar(ex),
    ]


def reporte_comparacion(c: Comparacion, copropiedad: str, generado: datetime | None = None) -> Reporte:
    generado = generado or datetime.now(TZ)
    best = c.resultado.get("best") or {}
    analisis = c.resultado.get("analysis") or {}
    minimo, maximo = best.get("min_total"), best.get("max_total")
    desde, hasta = _rango([c.creada], generado)

    resumen = [
        ("Comparación", c.titulo),
        ("Estado", _estado(c.estado)),
        ("Cotizaciones comparadas", str(len(c.cotizaciones))),
    ]
    ganador = next((q for q in c.cotizaciones if q.document_id == best.get("total")), None)
    if ganador:
        resumen.append(("Mejor precio", _proveedor(ganador)))
    if minimo is not None and maximo is not None:
        resumen.append(("Diferencia entre la más cara y la más barata", f"$ {maximo - minimo:,.0f}".replace(",", ".")))

    tablas = [
        Tabla(
            "Cuadro comparativo",
            COLUMNAS_CUADRO,
            [_fila_cuadro(c, q, minimo) for q in c.cotizaciones],
            nota="«Datos por verificar»: la cifra o condición no se encontró escrita literalmente en la cotización; "
            "revísela en el documento antes de decidir.",
        )
    ]

    filas_analisis: list[list[Any]] = []
    if analisis.get("summary"):
        filas_analisis.append(["Conclusión", analisis["summary"]])
    filas_analisis += [["Advertencia", w] for w in analisis.get("comparability_warnings") or []]
    if analisis.get("recommendation"):
        filas_analisis.append(["Sugerencia para el consejo", analisis["recommendation"]])
    if filas_analisis:
        tablas.append(
            Tabla(
                "Análisis",
                [Columna("Tema"), Columna("Detalle")],
                filas_analisis,
                nota="Texto redactado con IA a partir de los datos verificados. Es una sugerencia, no una decisión.",
            )
        )

    evaluacion = [
        [a.get("provider_name"), "Fortaleza", s]
        for a in analisis.get("assessments") or []
        for s in a.get("strengths") or []
    ] + [
        [a.get("provider_name"), "Debilidad", s]
        for a in analisis.get("assessments") or []
        for s in a.get("weaknesses") or []
    ]
    if evaluacion:
        evaluacion.sort(key=lambda f: (str(f[0]), f[1] != "Fortaleza"))
        tablas.append(
            Tabla("Fortalezas y debilidades", [Columna("Proveedor"), Columna("Tipo"), Columna("Detalle")], evaluacion)
        )

    alcance = [
        [_proveedor(q), tipo, texto]
        for q in c.cotizaciones
        for tipo, clave in (("Incluye", "includes"), ("No incluye", "excludes"))
        for texto in (q.extraido or {}).get(clave) or []
    ]
    if alcance:
        tablas.append(Tabla("Alcance", [Columna("Proveedor"), Columna("Tipo"), Columna("Descripción")], alcance))

    items = [
        [_proveedor(q), i.get("description"), i.get("quantity"), i.get("unit"), i.get("total")]
        for q in c.cotizaciones
        for i in (q.extraido or {}).get("items") or []
    ]
    if items:
        tablas.append(
            Tabla(
                "Ítems cotizados",
                [
                    Columna("Proveedor"),
                    Columna("Descripción"),
                    Columna("Cantidad"),
                    Columna("Unidad"),
                    Columna("Valor", "dinero"),
                ],
                items,
            )
        )

    return Reporte(
        tipo="comparacion-cotizaciones",
        titulo=f"Comparación de cotizaciones · {c.titulo}",
        copropiedad=copropiedad,
        desde=desde,
        hasta=hasta,
        generado=generado,
        resumen=resumen,
        tablas=tablas,
    )


# --- Todas las comparaciones --------------------------------------------------------------


def reporte_listado(comparaciones: list[Comparacion], copropiedad: str, generado: datetime | None = None) -> Reporte:
    generado = generado or datetime.now(TZ)
    desde, hasta = _rango([c.creada for c in comparaciones], generado)

    filas_comp: list[list[Any]] = []
    filas_cot: list[list[Any]] = []
    for c in comparaciones:
        best = c.resultado.get("best") or {}
        minimo, maximo = best.get("min_total"), best.get("max_total")
        ganador = next((q for q in c.cotizaciones if q.document_id == best.get("total")), None)
        filas_comp.append(
            [
                c.titulo,
                c.creada,
                _estado(c.estado),
                len(c.cotizaciones),
                minimo,
                maximo,
                (maximo - minimo) if minimo is not None and maximo is not None else None,
                _proveedor(ganador) if ganador else None,
                (c.resultado.get("analysis") or {}).get("recommendation"),
            ]
        )
        for q in sorted(
            c.cotizaciones,
            key=lambda q: (_valor(q.extraido or {}, "total") is None, _valor(q.extraido or {}, "total") or 0),
        ):
            ex = q.extraido or {}
            filas_cot.append(
                [
                    c.titulo,
                    c.creada,
                    _proveedor(q),
                    ex.get("provider_tax_id"),
                    _valor(ex, "subtotal"),
                    _valor(ex, "tax"),
                    _valor(ex, "total"),
                    _valor(ex, "warranty"),
                    _entrega(ex),
                    _valor(ex, "payment_terms"),
                    _valor(ex, "valid_until"),
                    _destacados(c, q),
                    _por_verificar(ex),
                ]
            )

    return Reporte(
        tipo="cotizaciones",
        titulo="Cotizaciones y comparaciones",
        copropiedad=copropiedad,
        desde=desde,
        hasta=hasta,
        generado=generado,
        resumen=[
            ("Comparaciones", str(len(comparaciones))),
            ("Cotizaciones", str(len(filas_cot))),
        ],
        tablas=[
            Tabla(
                "Comparaciones",
                [
                    Columna("Comparación"),
                    Columna("Fecha", "fecha"),
                    Columna("Estado"),
                    Columna("Cotizaciones", "entero"),
                    Columna("Precio más bajo", "dinero"),
                    Columna("Precio más alto", "dinero"),
                    Columna("Diferencia", "dinero"),
                    Columna("Mejor precio"),
                    Columna("Sugerencia para el consejo"),
                ],
                filas_comp,
            ),
            Tabla(
                "Cotizaciones",
                [
                    Columna("Comparación"),
                    Columna("Fecha", "fecha"),
                    Columna("Proveedor"),
                    Columna("NIT"),
                    Columna("Subtotal", "dinero"),
                    Columna("IVA", "dinero"),
                    Columna("Total", "dinero"),
                    Columna("Garantía"),
                    Columna("Plazo de entrega"),
                    Columna("Forma de pago"),
                    Columna("Validez de la oferta"),
                    Columna("Destacado"),
                    Columna("Datos por verificar"),
                ],
                filas_cot,
                nota="Una fila por cotización. «Datos por verificar»: no se encontraron escritos literalmente en el documento.",
            ),
        ],
    )
