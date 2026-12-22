# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
# companymanager/modules/core/pricing/adapters/base.py

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class PricingMetadata:
    name: str
    description: str
    version: str
    category: str
    role: str
    price: float
    main_class: str
    id: str = ""


class BasePricingAdapter(ABC):
    metadata = PricingMetadata(
        name="Base Pricing Adapter",
        description="Adaptador genérico de precios",
        version="1.0.0",
        category="pricing",
        role="pricing",
        price=0.0,
        main_class="GenericPricingAdapter",
    )

    @abstractmethod
    # CAMBIO AQUÍ: Ahora devuelve Dict[str, Any] en lugar de Dict[str, float]
    async def calculate_raw_prices(self, business_id: int, cart_items: List[Dict], store: Any) -> Dict[str, Any]:
        pass
