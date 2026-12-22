"""Lo que rechazaría el servidor, dicho antes de subir el ZIP.

Junta tres revisiones: la del ZIP y el manifest (`servidor/plugin_zip.py`, el mismo código que
corre `/market/submit-zip`), la de los imports (`importaciones.py`) y algunas de sentido que el
servidor no hace pero que dejan un plugin que nadie puede usar (`main_class` que no existe, un
rol que la app no sabe dónde mostrar).
"""

import ast
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from caumart_sdk.empaquetado import empaquetar
from caumart_sdk.importaciones import revisar_importaciones
from caumart_sdk.servidor.plugin_zip import inspect_plugin_zip

# Dónde aparece un plugin en la app, según su rol, y qué contrato corre el servidor.
TIPOS = {
    "extractor": {"tipo": "catalog", "category": "adapter", "base": "BaseAdapter"},
    "pricing": {"tipo": "pricing", "category": "pricing", "base": "BasePricingAdapter"},
}


@dataclass
class Informe:
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    manifest: dict = field(default_factory=dict)

    @property
    def tipo(self) -> str | None:
        return TIPOS.get(self.manifest.get("role"), {}).get("tipo")


def _clases_de(adapter: Path) -> dict[str, list[str]]:
    arbol = ast.parse(adapter.read_text(encoding="utf-8"))
    return {
        nodo.name: [getattr(base, "id", getattr(base, "attr", "")) for base in nodo.bases]
        for nodo in arbol.body
        if isinstance(nodo, ast.ClassDef)
    }


def validar(carpeta: Path) -> Informe:
    informe = Informe()
    carpeta = carpeta.resolve()
    if not carpeta.is_dir():
        informe.errores.append(f"{carpeta} no es una carpeta.")
        return informe

    with tempfile.TemporaryDirectory() as temporal:
        zip_de_prueba = empaquetar(carpeta, Path(temporal) / "plugin.zip")
        try:
            informe.manifest = inspect_plugin_zip(str(zip_de_prueba))
        except Exception as error:  # El servidor contesta el mismo texto como 400.
            informe.errores.append(str(error))
            return informe

    informe.errores += revisar_importaciones(carpeta)
    manifest = informe.manifest

    rol = manifest.get("role")
    tipo = TIPOS.get(rol)
    if not tipo:
        informe.errores.append(
            f"role {rol!r} no es un tipo de plugin que este SDK sepa probar: usá {' o '.join(map(repr, TIPOS))}."
        )
    else:
        if manifest.get("category") != tipo["category"]:
            informe.avisos.append(
                f"Con role {rol!r} la app lo busca con category {tipo['category']!r}; "
                f"con {manifest.get('category')!r} puede no aparecer donde se elige."
            )
        clases = _clases_de(carpeta / "adapter.py")
        main_class = manifest["main_class"]
        if main_class not in clases:
            informe.errores.append(f"adapter.py no define la clase {main_class!r} que nombra main_class.")
        elif tipo["base"] not in clases[main_class]:
            informe.avisos.append(
                f"{main_class} no hereda directamente de {tipo['base']}: el servidor lo exige "
                "(si hereda a través de otra clase tuya, ignorá este aviso)."
            )

    precio = manifest.get("price", 0)
    if not isinstance(precio, (int, float)) or isinstance(precio, bool) or precio < 0:
        informe.errores.append("price tiene que ser un número mayor o igual a cero.")
    if manifest.get("access_mode", "public") not in {"public", "admin_only", "allowlist"}:
        informe.errores.append("access_mode tiene que ser public, admin_only o allowlist.")
    for campo in ("author", "description", "support_email"):
        if not manifest.get(campo):
            informe.avisos.append(f"Falta {campo}: se muestra en la ficha de la tienda.")
    return informe
