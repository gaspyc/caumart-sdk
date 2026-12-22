"""Revisa que lo que devolvió el plugin sea algo que la app sabe usar.

El sandbox solo garantiza un objeto JSON. Lo que no tiene la forma esperada no rompe la app:
se descarta en silencio, y eso es lo difícil de descubrir. Acá se dice.
"""

import math

# Los campos de un producto que lee la importación de catálogo (`ProductImportSchema`).
CAMPOS_DE_PRODUCTO = {
    "sku", "barcode", "name", "description", "category", "taxonomy_type", "brand", "line",
    "is_active", "cost_price", "type", "catalog_kind", "service_duration", "supplier_id",
    "image_url", "parent_sku", "variant_name", "digital_file_url", "production_role",
    "base_unit", "allows_decimal", "purchase_unit", "purchase_to_base_factor",
    "metadata_info", "linked_suppliers",
}  # fmt: skip


def _numero(valor) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def revisar_catalogo(resultado: dict) -> tuple[list[str], list[str]]:
    errores, avisos = [], []
    productos = resultado.get("products", [])
    precios = resultado.get("prices", [])
    if not isinstance(productos, list) or not isinstance(precios, list):
        return ["products y prices tienen que ser listas."], avisos
    skus = set()
    desconocidos = set()
    for indice, producto in enumerate(productos):
        if not isinstance(producto, dict):
            errores.append(f"products[{indice}] no es un objeto.")
            continue
        for campo in ("sku", "name"):
            if not isinstance(producto.get(campo), str) or not producto[campo].strip():
                errores.append(f"products[{indice}] no tiene {campo}.")
        if producto.get("sku") in skus:
            avisos.append(f"El sku {producto['sku']!r} aparece dos veces: queda uno solo.")
        skus.add(producto.get("sku"))
        desconocidos |= set(producto) - CAMPOS_DE_PRODUCTO
    if desconocidos:
        avisos.append(
            f"Campos de producto que la importación no lee: {', '.join(sorted(desconocidos))}. "
            "Lo propio va dentro de metadata_info."
        )
    for indice, precio in enumerate(precios):
        if not isinstance(precio, dict) or not precio.get("sku"):
            errores.append(f"prices[{indice}] no tiene sku.")
            continue
        monto = precio.get("amount", precio.get("price"))
        if not _numero(monto) or monto < 0:
            errores.append(f"prices[{indice}] ({precio['sku']}): amount tiene que ser un número >= 0.")
        minimo = precio.get("min_quantity", 1)
        maximo = precio.get("max_quantity")
        if not _numero(minimo) or minimo <= 0:
            errores.append(f"prices[{indice}] ({precio['sku']}): min_quantity tiene que ser > 0.")
        elif maximo is not None and (not _numero(maximo) or maximo < minimo):
            errores.append(f"prices[{indice}] ({precio['sku']}): max_quantity menor que min_quantity.")
        if skus and precio["sku"] not in skus:
            avisos.append(f"prices[{indice}]: el sku {precio['sku']!r} no está entre los productos del archivo.")
    if not productos and not precios:
        avisos.append("El plugin no devolvió productos ni precios.")
    return errores, avisos


def revisar_precios(resultado: dict, renglones: list[dict]) -> tuple[list[str], list[str]]:
    errores, avisos = [], []
    del_carrito = {str(renglon.get("sku")) for renglon in renglones}
    for sku, propuesta in resultado.items():
        if not isinstance(propuesta, dict):
            errores.append(f"{sku}: tiene que ser un objeto con final_price.")
            continue
        final = propuesta.get("final_price")
        if not _numero(final) or final < 0:
            errores.append(f"{sku}: final_price tiene que ser un número >= 0 (si no, la app lo descarta).")
        if propuesta.get("is_promo") is not True:
            avisos.append(f"{sku}: sin is_promo: true la app ignora este precio.")
        if sku not in del_carrito:
            avisos.append(f"{sku}: no está en el carrito; la app lo ignora.")
    return errores, avisos
