# Plugin de precios

Se ejecuta cada vez que se calcula un carrito (tienda, caja, pedidos) y propone precios de promoción.

Ejemplo completo: [ejemplos/precios-lleva-3-paga-2](../ejemplos/precios-lleva-3-paga-2).

## La clase

```python
from companymanager.modules.core.pricing.adapters.base import BasePricingAdapter, PricingMetadata

class MiPromo(BasePricingAdapter):
    metadata = PricingMetadata(name="Mi promo", description="...", version="1.0.0",
                               category="pricing", role="pricing", price=0.0, main_class="MiPromo")

    async def calculate_raw_prices(self, business_id: int, cart_items: list[dict], store) -> dict:
        ...
```

## Lo que recibe

- `business_id`: la sucursal del carrito.
- `cart_items`: un renglón por producto, con **solo** `product_id`, `sku` y `quantity`. No llegan
  datos del cliente, de la marca ni la configuración de precios del negocio.
- `store`: precios de solo lectura de los productos del carrito.
  - `await store.get_price(business_id, product_id, cantidad)`: la escala que corresponde a esa cantidad
    (la de la sucursal, y si no tiene, la que hereda de la marca), o `None`.
  - `await store.list_for_product(business_id, product_id)` y `await store.list_prices(business_id)`:
    todas las filas. Cada una tiene `amount`, `currency`, `min_quantity`, `max_quantity`,
    `base_percentage` e `inherited`.
  - Los precios especiales de un cliente no se entregan: `get_customer_price` siempre devuelve `None`.
  - Pedir otro `business_id` o intentar escribir levanta `PermissionError`.

## Lo que devuelve

Un diccionario por sku, solo para los renglones que cambian:

```python
{"YERBA_1KG": {"final_price": 2833.33, "base_price": 4250, "is_promo": True,
               "discount_reason": "lleva_3_paga_2", "tag_name": "3x2"}}
```

- `final_price` es el precio **unitario**.
- La app usa la propuesta solo si `is_promo` es `True`, `final_price` es un número ≥ 0 y, después de
  aplicarle las reglas del negocio, queda **por debajo** del precio que ya tenía el renglón. Un plugin no
  puede subir un precio.
- `tag_name` es la etiqueta que se ve junto al precio.

## Probarlo

El carrito de prueba es un JSON con `business_id`, `cart_items` y `prices` (las filas que va a tener
el `store`). Mirá `ejemplos/precios-lleva-3-paga-2/carrito.json`.

```bash
caumart probar-precios mi-plugin carrito.json
```

El servidor no llama al plugin con carritos de más de 200 renglones.
