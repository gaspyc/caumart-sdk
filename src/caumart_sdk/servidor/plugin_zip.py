# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
"""Lo que se le exige al ZIP de un plugin, sin base ni disco del servidor.

Vive aparte de `loader.py` para que el SDK público pueda llevar **este mismo
archivo**: `scripts/exportar_contratos_sdk.py` lo copia tal cual, y así el
`manageysell validar` que corre un desarrollador en su PC rechaza lo mismo que
`/market/submit-zip`. Por eso no importa nada de la app salvo `policy.py`
(que también viaja): una dependencia nueva acá rompe la exportación.
"""

import json
import re
import stat
import zipfile
from json import JSONDecodeError
from pathlib import Path

from caumart_sdk.servidor.policy import validate_plugin_source_policy

MAX_PLUGIN_ARCHIVE_BYTES = 8 * 1024 * 1024
MAX_PLUGIN_CONTENT_BYTES = 32 * 1024 * 1024
MAX_PLUGIN_MEMBER_BYTES = 8 * 1024 * 1024
MAX_PLUGIN_ARCHIVE_ENTRIES = 256
MAX_PLUGIN_COMPRESSION_RATIO = 100
REQUIRED_MANIFEST_FIELDS = {"unique_slug", "name", "version", "main_class"}
SAFE_PLUGIN_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def validate_plugin_slug(slug: str) -> str:
    normalized = str(slug or "").strip()
    if not normalized:
        raise ValueError("El unique_slug del plugin no puede estar vacio.")
    if not SAFE_PLUGIN_SLUG_RE.fullmatch(normalized):
        raise ValueError("El unique_slug del plugin solo puede usar letras, numeros, puntos, guiones y guiones bajos.")
    return normalized


def _safe_member_path(member_name: str) -> Path:
    normalized = str(member_name or "").replace("\\", "/")
    if "\x00" in normalized or re.match(r"^[A-Za-z]:", normalized):
        raise ValueError(f"Ruta inválida dentro del ZIP: {member_name}")
    member_path = Path(*normalized.split("/"))
    if not normalized or normalized.startswith("/") or member_path.is_absolute() or ".." in member_path.parts:
        raise ValueError(f"Ruta inválida dentro del ZIP: {member_name}")
    return member_path


def _validate_archive_member(info: zipfile.ZipInfo) -> Path:
    member_path = _safe_member_path(info.filename)
    if stat.S_ISLNK(info.external_attr >> 16):
        raise ValueError(f"El ZIP no puede incluir enlaces simbólicos: {info.filename}")
    if info.flag_bits & 0x1:
        raise ValueError(f"El ZIP no puede incluir archivos cifrados: {info.filename}")
    if info.file_size > MAX_PLUGIN_MEMBER_BYTES:
        raise ValueError(f"Un archivo del plugin supera el tamaño máximo permitido: {info.filename}")
    if info.file_size and (
        info.compress_size <= 0 or info.file_size / info.compress_size > MAX_PLUGIN_COMPRESSION_RATIO
    ):
        raise ValueError(f"El ZIP contiene un archivo con compresión sospechosa: {info.filename}")
    return member_path


def _validate_manifest_assets(manifest_data: dict, archive_members: set[str]) -> None:
    assets = manifest_data.get("assets") or {}
    if not isinstance(assets, dict):
        raise ValueError("El campo assets del manifest.json debe ser un objeto.")

    for asset_name, filename in assets.items():
        if not isinstance(filename, str):
            raise ValueError(f"El asset '{asset_name}' debe indicar una ruta de archivo.")
        safe_path = _safe_member_path(filename).as_posix()
        if safe_path not in archive_members:
            raise ValueError(f"El asset '{asset_name}' no existe dentro del ZIP.")
        assets[asset_name] = safe_path


def inspect_plugin_zip(zip_path: str) -> dict:
    archive_path = Path(zip_path)
    if not archive_path.exists():
        raise ValueError("El archivo ZIP no existe.")

    if archive_path.stat().st_size > MAX_PLUGIN_ARCHIVE_BYTES:
        raise ValueError("El ZIP del plugin supera el tamaño máximo permitido.")

    with zipfile.ZipFile(archive_path, "r") as zip_ref:
        entries = zip_ref.infolist()
        if len(entries) > MAX_PLUGIN_ARCHIVE_ENTRIES:
            raise ValueError("El ZIP del plugin contiene demasiados archivos.")

        names: set[str] = set()
        canonical_names: set[str] = set()
        total_size = 0
        python_size = 0
        for info in entries:
            member_path = _validate_archive_member(info)
            normalized_name = member_path.as_posix()
            canonical_name = normalized_name.casefold()
            if canonical_name in canonical_names:
                raise ValueError(f"El ZIP contiene rutas duplicadas: {info.filename}")
            canonical_names.add(canonical_name)
            names.add(normalized_name)
            total_size += info.file_size
            if normalized_name == "manifest.json" and info.file_size > 65536:
                raise ValueError("El manifest.json supera el tamano permitido.")
            if member_path.suffix.lower() == ".py":
                python_size += info.file_size
                if info.file_size > 256 * 1024 or python_size > 2 * 1024 * 1024:
                    raise ValueError("El codigo Python del plugin supera el tamano permitido.")

        if "manifest.json" not in names:
            raise ValueError("El ZIP debe incluir un manifest.json en la raíz.")
        if "adapter.py" not in names:
            raise ValueError("El ZIP debe incluir un adapter.py en la raíz.")

        if total_size > MAX_PLUGIN_CONTENT_BYTES:
            raise ValueError("El contenido descomprimido del plugin supera el tamaño máximo permitido.")

        try:
            manifest_data = json.loads(zip_ref.read("manifest.json"))
        except (JSONDecodeError, UnicodeDecodeError):
            raise ValueError("El manifest.json del plugin no es un JSON valido.") from None
        if not isinstance(manifest_data, dict):
            raise ValueError("El manifest.json debe contener un objeto JSON.")
        _validate_manifest_assets(manifest_data, names)

    missing_fields = sorted(REQUIRED_MANIFEST_FIELDS - set(manifest_data.keys()))
    if missing_fields:
        raise ValueError(f"El manifest.json no incluye: {', '.join(missing_fields)}")

    slug = str(manifest_data["unique_slug"]).strip()
    if not slug:
        raise ValueError("El unique_slug del plugin no puede estar vacío.")

    slug = validate_plugin_slug(slug)
    manifest_data["unique_slug"] = slug
    for field, limit in {
        "name": 120,
        "version": 64,
        "author": 120,
        "description": 4000,
        "main_class": 120,
        "support_url": 2048,
        "docs_url": 2048,
        "changelog_url": 2048,
    }.items():
        value = manifest_data.get(field)
        if value is not None and (not isinstance(value, str) or len(value) > limit):
            raise ValueError(f"El campo {field} del manifest.json no es valido.")
    if not str(manifest_data["main_class"]).isidentifier():
        raise ValueError("main_class debe ser el nombre de una clase Python.")

    policy_report = validate_plugin_source_policy(str(archive_path), manifest_data)
    manifest_data["permissions"] = policy_report.requested_permissions
    return manifest_data
