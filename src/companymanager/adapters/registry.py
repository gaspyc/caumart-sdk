# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
# companymanager/adapters/registry.py
import importlib
import logging
from dataclasses import replace
from typing import Any, Dict, List, Optional, Type

from packaging.version import InvalidVersion, Version

from companymanager.adapters.base import BaseAdapter

logger = logging.getLogger(__name__)


def _version_key(version: str) -> tuple:
    """Orden de versiones por numero y no por texto: como texto `2.9` le ganaba a `2.10`.

    Una version que no se puede leer como tal queda por debajo de las legibles,
    ordenada por su texto entre ellas, en vez de romper la eleccion de la ultima.
    """
    try:
        return (1, Version(str(version)), "")
    except InvalidVersion:
        return (0, Version("0"), str(version))


class AdapterRegistry:
    _adapters: Dict[str, Dict[str, Type[BaseAdapter]]] = {}
    _manifests: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def register(cls, adapter_cls: Type[BaseAdapter]):
        """Registra un adaptador (built-in o externo ya procesado)."""
        if not hasattr(adapter_cls, "metadata"):
            logger.warning(f"⚠️ {adapter_cls.__name__} sin metadata")
            return

        meta = adapter_cls.metadata

        if not meta.id:
            logger.error(f"❌ {adapter_cls.__name__} tiene metadata pero id vacío")
            return

        adapter_id = meta.id
        version = meta.version

        cls._adapters.setdefault(adapter_id, {})
        cls._adapters[adapter_id][version] = adapter_cls

        logger.debug(f"💾 [REGISTRY] {adapter_id} [{version}] ✓")

        # Intentar cargar manifest (solo para built-in)
        try:
            module_path = adapter_cls.__module__.rsplit(".", 1)[0]
            if "versions" in module_path:
                module_path = module_path.split(".versions")[0]

            manifest_module = importlib.import_module(f"{module_path}.manifest")
            cls._manifests.setdefault(adapter_id, {})
            cls._manifests[adapter_id][version] = getattr(manifest_module, "manifest", None)
        except Exception:
            # Si no hay manifest (común en externos), no falla
            cls._manifests.setdefault(adapter_id, {})
            cls._manifests[adapter_id][version] = None

    @classmethod
    def register_external(cls, unique_slug: str, adapter_cls: Type[BaseAdapter]):
        """Registra externos forzando id = unique_slug."""
        if not hasattr(adapter_cls, "metadata"):
            logger.error(f"❌ Externo '{unique_slug}' sin metadata")
            return

        # Forzar ID al slug único (garantiza unicidad global)
        adapter_cls.metadata = replace(adapter_cls.metadata, id=unique_slug)

        # Registrar normalmente
        cls.register(adapter_cls)
        logger.info(f"✅ Externo '{unique_slug}' registrado")

    @classmethod
    def get_adapter(cls, adapter_id: str, version: str = None) -> Optional[Type[BaseAdapter]]:
        """
        Obtiene una clase de adaptador por ID y versión.
        Si version es None, 'auto' o 'latest', devuelve la más reciente.
        """
        versions_dict = cls._adapters.get(adapter_id)
        if not versions_dict:
            return None

        if not version or version == "auto" or version == "latest":
            latest_version = max(versions_dict.keys(), key=_version_key)
            return versions_dict.get(latest_version)

        return versions_dict.get(version)

    @classmethod
    def list_all(cls) -> Dict[str, Dict[str, Type[BaseAdapter]]]:
        """
        Devuelve el diccionario completo de adaptadores.
        Útil para debugging y admin endpoints.
        """
        return cls._adapters

    @classmethod
    def list_versions(cls, adapter_id: str) -> List[str]:
        """
        Devuelve las versiones disponibles de un adaptador, ordenadas descendente.
        Útil para UI (dropdowns) y API responses.
        """
        versions_dict = cls._adapters.get(adapter_id, {})
        return sorted(versions_dict.keys(), key=_version_key, reverse=True)

    @classmethod
    def list_adapter_ids(cls) -> List[str]:
        """Devuelve lista de IDs de adaptadores disponibles."""
        return list(cls._adapters.keys())

    @classmethod
    def get_manifest(cls, adapter_id: str, version: str = None) -> Optional[dict]:
        """Obtiene el manifest de un adaptador si existe."""
        if adapter_id not in cls._manifests:
            return None

        versions = cls._manifests[adapter_id]
        if not version or version == "auto":
            latest_version = sorted(versions.keys(), reverse=True)[0] if versions else None
            return versions.get(latest_version) if latest_version else None

        return versions.get(version)
