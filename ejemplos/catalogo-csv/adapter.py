"""Ejemplo de plugin de catálogo: una lista de precios en CSV.

El servidor llama a `extract(source_path)`, que reparte entre `extract_products` y
`extract_prices` según las `capabilities`. `source_path` es una copia del archivo que subió
el comerciante, de solo lectura.

Columnas que espera: sku, nombre, categoria, marca, precio, precio_x12. Los montos pueden
venir como `1234.5` o como `1.234,50`.
"""

import csv

from companymanager.adapters.base import AdapterCapabilities, AdapterMetadata, BaseAdapter

# (columna del CSV, desde cuántas unidades vale, hasta cuántas)
ESCALAS = [("precio", 1, 11), ("precio_x12", 12, None)]


def leer_monto(texto: str | None) -> float | None:
    """`1.234,50` y `1234.50` son el mismo número; vacío o cero es "sin precio"."""
    limpio = (texto or "").strip().replace("$", "").replace(" ", "")
    if not limpio:
        return None
    if "," in limpio:
        limpio = limpio.replace(".", "").replace(",", ".")
    try:
        monto = float(limpio)
    except ValueError:
        return None
    return monto if monto > 0 else None


class ListaCsvAdapter(BaseAdapter):
    metadata = AdapterMetadata(
        version="1.0.0",
        name="Lista de precios en CSV",
        type="csv",
        capabilities=AdapterCapabilities(products=True, pricing=True),
        main_class="ListaCsvAdapter",
    )

    @classmethod
    def can_handle(cls, source_path: str) -> bool:
        return source_path.lower().endswith(".csv")

    def _filas(self, source_path: str) -> list[dict]:
        with open(source_path, encoding="utf-8-sig", newline="") as archivo:
            return [fila for fila in csv.DictReader(archivo) if (fila.get("sku") or "").strip()]

    def extract_products(self, source_path: str) -> list[dict]:
        return [
            {
                "sku": fila["sku"].strip(),
                "name": (fila.get("nombre") or fila["sku"]).strip(),
                "category": (fila.get("categoria") or "").strip() or None,
                "brand": (fila.get("marca") or "").strip() or None,
                # Lo que no es un campo del producto va acá, no como clave suelta.
                "metadata_info": {"origen": "lista-csv"},
            }
            for fila in self._filas(source_path)
        ]

    def extract_prices(self, source_path: str) -> list[dict]:
        precios = []
        for fila in self._filas(source_path):
            for columna, desde, hasta in ESCALAS:
                monto = leer_monto(fila.get(columna))
                if monto is not None:
                    precios.append(
                        {
                            "sku": fila["sku"].strip(),
                            "amount": monto,
                            "min_quantity": desde,
                            "max_quantity": hasta,
                            "currency": "ARS",
                        }
                    )
        return precios
