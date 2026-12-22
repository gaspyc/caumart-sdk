# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
# companymanager/adapters/base.py

from abc import ABC
from dataclasses import dataclass, field, replace
from typing import Any, Dict, List


@dataclass(frozen=True)
class AdapterCapabilities:
    products: bool = False
    pricing: bool = False
    inventory: bool = False
    bot_config: bool = False


@dataclass(frozen=True)
class AdapterMetadata:
    version: str
    name: str
    type: str  # pdf, api, csv, excel
    capabilities: AdapterCapabilities

    role: str = "generic"
    category: str = "tools"
    id: str = ""  # En plugins externos, el registry sobreescribirá esto con el unique_slug
    description: str | None = None
    author: str | None = None
    icon_url: str | None = None
    banner_url: str | None = None
    source: str = "generic"
    price: float = 0.0
    currency: str = "ARS"
    is_subscription: bool = False
    rating: float = 0.0
    permissions: List[str] = field(default_factory=list)
    support_email: str | None = None
    support_url: str | None = None
    docs_url: str | None = None
    changelog_url: str | None = None
    main_class: str = field(default="BaseAdapter")


class BaseAdapter(ABC):
    metadata: AdapterMetadata

    def __init_subclass__(cls):
        super().__init_subclass__()
        if hasattr(cls, "metadata") and cls.metadata:
            if not cls.metadata.id and cls.__module__.startswith("companymanager.adapters.collection"):
                auto_id = cls.__name__.lower().replace("adapter", "")
                cls.metadata = replace(cls.metadata, id=auto_id)

            if not getattr(cls.metadata, "main_class", None):
                cls.metadata = replace(cls.metadata, main_class=cls.__name__)

    @classmethod
    def can_handle(cls, source_path: str) -> bool:
        """Determina si este adaptador puede leer el archivo basándose en la extensión o contenido."""
        return False

    def extract(self, source_path: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        Orquestador principal llamado por el CatalogService.
        Debe devolver un diccionario con 'products' y 'prices'.
        """
        return {
            "products": self.extract_products(source_path) if self.metadata.capabilities.products else [],
            "prices": self.extract_prices(source_path) if self.metadata.capabilities.pricing else [],
        }

    def extract_products(self, source_path: str) -> List[Dict[str, Any]]:
        """Debe retornar una lista de diccionarios compatibles con ProductImportSchema"""
        if self.metadata.capabilities.products:
            raise NotImplementedError("Product extraction not implemented but requested in capabilities")
        return []

    def extract_prices(self, source_path: str) -> List[Dict[str, Any]]:
        """Debe retornar una lista de diccionarios compatibles con PriceImportSchema"""
        if self.metadata.capabilities.pricing:
            raise NotImplementedError("Price extraction not implemented but requested in capabilities")
        return []
