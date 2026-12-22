# Plugin de catálogo

Lee el archivo que sube un comerciante (la lista de un proveedor, un Excel, un PDF) y devuelve productos y
precios. La app muestra una vista previa y el comerciante confirma qué importa.

Ejemplo completo: [ejemplos/catalogo-csv](../ejemplos/catalogo-csv).

## La clase

```python
from companymanager.adapters.base import AdapterCapabilities, AdapterMetadata, BaseAdapter

class MiAdapter(BaseAdapter):
    metadata = AdapterMetadata(
        version="1.0.0",
        name="Mi proveedor",
        type="pdf",                      # pdf, csv, excel, api
        capabilities=AdapterCapabilities(products=True, pricing=True),
        main_class="MiAdapter",
    )

    def extract_products(self, source_path: str) -> list[dict]: ...
    def extract_prices(self, source_path: str) -> list[dict]: ...
```

El servidor llama a `extract(source_path)`, que llama a `extract_products` y `extract_prices` según las
`capabilities`. Podés sobrescribir `extract` directamente si te conviene leer el archivo una sola vez.
`source_path` es una copia de solo lectura del archivo, con su extensión original.

### Varias variantes

Si un proveedor cambió de formato y querés leer los dos, definí `register_variants()` en `adapter.py`
y registrá cada clase con `AdapterRegistry.register_external(slug, Clase)`, cada una con su
`metadata.version`. El comerciante elige la variante o deja `auto`, que usa la más nueva. Se prueba con
`caumart probar-catalogo CARPETA ARCHIVO --version 1.0.0`.

## Qué devolver

```python
{
    "products": [{"sku": "YERBA_1KG", "name": "Yerba 1 kg", "brand": "Acme", "category": "Almacén"}],
    "prices":   [{"sku": "YERBA_1KG", "amount": 4250.0, "min_quantity": 1, "max_quantity": 11, "currency": "ARS"},
                 {"sku": "YERBA_1KG", "amount": 3900.0, "min_quantity": 12, "max_quantity": None, "currency": "ARS"}],
}
```

**Productos**: `sku` y `name` son obligatorios. Los demás campos que lee la importación son `barcode`,
`description`, `category`, `brand`, `line`, `cost_price`, `image_url`, `parent_sku`,
`variant_name`, `base_unit`, `allows_decimal`, `is_active` y `metadata_info`, entre otros (la lista
completa está en `CAMPOS_DE_PRODUCTO`, en `src/caumart_sdk/salida.py`). Una clave que no está en esa
lista se descarta sin aviso; lo propio del proveedor va dentro de `metadata_info`.

**Precios**: `sku`, `amount` (número ≥ 0) y la escala: `min_quantity` (desde, ≥ 1) y `max_quantity`
(hasta, `None` = sin tope). Un producto puede tener varias escalas.

Todo tiene que poder pasarse a JSON: nada de `Decimal`, fechas ni `NaN`.

`caumart probar-catalogo` avisa de cada una de estas cosas.
