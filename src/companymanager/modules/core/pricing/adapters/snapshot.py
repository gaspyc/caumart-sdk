# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
"""Contrato de lectura del worker: datos del carrito, nunca una conexion SQL."""

from types import SimpleNamespace


class SnapshotPriceStore:
    def __init__(self, payload):
        self.business_id = payload["business_id"]
        self.rows = [SimpleNamespace(**row) for row in payload.get("prices", [])]

    def _scope(self, business_id):
        if business_id != self.business_id:
            raise PermissionError("Negocio fuera de los datos autorizados")

    async def list_prices(self, business_id):
        self._scope(business_id)
        return list(self.rows)

    async def list_for_product(self, business_id, product_id):
        self._scope(business_id)
        return [row for row in self.rows if row.product_id == product_id]

    async def get_price(self, business_id, product_id, quantity):
        """Como `SQLModelPriceStore.get_price`: la escala propia de la sede si hay una
        para la cantidad, y si no, la heredada de la marca (#333)."""
        rows = await self.list_for_product(business_id, product_id)
        valid = [
            row
            for row in rows
            if quantity >= row.min_quantity and (row.max_quantity is None or quantity <= row.max_quantity)
        ]
        propias = [row for row in valid if not getattr(row, "inherited", False)]
        candidatas = propias or valid
        return max(candidatas, key=lambda row: row.min_quantity) if candidatas else None

    async def get_customer_price(self, business_id, customer_id, product_id):
        self._scope(business_id)
        # Las reglas privadas de cliente se aplican en el servidor, no se
        # entregan al codigo aportado por otros usuarios.
        return None

    async def set_price(self, *args, **kwargs):
        raise PermissionError("El worker no puede modificar precios")

    set_customer_price = bulk_save = delete_prices_for_skus = set_price
