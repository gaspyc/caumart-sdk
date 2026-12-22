"""Ejemplo de plugin de precios: lleva 3, paga 2.

El servidor llama a `calculate_raw_prices` con el carrito y un `store` de solo lectura que
tiene los precios de esos productos (las escalas propias de la sede y las que hereda de la
marca). Lo que devuelve es una propuesta por sku; la app la toma solo si:

- trae `is_promo: True` y un `final_price` numérico mayor o igual a cero, y
- después de aplicarle las reglas del negocio (impuestos, redondeo) queda **más barato** que
  el precio que ya tenía el renglón. Un plugin no puede subir un precio.

`final_price` es el precio **unitario**: el descuento de la unidad gratis se reparte entre
todas las del renglón.
"""

from companymanager.modules.core.pricing.adapters.base import BasePricingAdapter, PricingMetadata


class LlevaTresPagaDos(BasePricingAdapter):
    metadata = PricingMetadata(
        name="Lleva 3, paga 2",
        description="Cada tres unidades del mismo producto, una sale gratis.",
        version="1.0.0",
        category="pricing",
        role="pricing",
        price=0.0,
        main_class="LlevaTresPagaDos",
    )

    async def calculate_raw_prices(self, business_id: int, cart_items: list[dict], store) -> dict:
        propuestas = {}
        for renglon in cart_items:
            try:
                cantidad = float(renglon.get("quantity") or 0)
            except (TypeError, ValueError):
                continue
            # Solo unidades enteras: medio kilo no es "una unidad".
            if cantidad < 3 or cantidad != int(cantidad):
                continue
            cantidad = int(cantidad)
            precio = await store.get_price(business_id, renglon["product_id"], cantidad)
            if precio is None:
                continue
            pagadas = cantidad - cantidad // 3
            propuestas[renglon["sku"]] = {
                "final_price": round(precio.amount * pagadas / cantidad, 2),
                "base_price": precio.amount,
                "is_promo": True,
                "discount_reason": "lleva_3_paga_2",
                "tag_name": "3x2",
            }
        return propuestas
