"""Arma el ZIP que se sube a la tienda de plugins.

El ZIP sale siempre igual para la misma carpeta (fechas fijas, orden fijo): dos
empaquetados del mismo código se pueden comparar byte a byte.
"""

import zipfile
from pathlib import Path

FECHA_FIJA = (2020, 1, 1, 0, 0, 0)


def _se_incluye(relativo: Path) -> bool:
    if any(parte.startswith(".") or parte == "__pycache__" for parte in relativo.parts):
        return False
    return relativo.suffix not in {".pyc", ".pyo", ".zip"}


def archivos_del_plugin(carpeta: Path) -> list[Path]:
    return sorted(
        archivo.relative_to(carpeta)
        for archivo in carpeta.rglob("*")
        if archivo.is_file() and not archivo.is_symlink() and _se_incluye(archivo.relative_to(carpeta))
    )


def empaquetar(carpeta: Path, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destino, "w", compression=zipfile.ZIP_DEFLATED) as zip_salida:
        for relativo in archivos_del_plugin(carpeta):
            info = zipfile.ZipInfo(relativo.as_posix(), date_time=FECHA_FIJA)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zip_salida.writestr(info, (carpeta / relativo).read_bytes())
    return destino
