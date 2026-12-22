import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "ejemplos"


@pytest.fixture
def plugin(tmp_path):
    """Arma un plugin de catálogo mínimo; el test reemplaza lo que quiere romper."""

    def armar(adapter: str, **manifest) -> Path:
        carpeta = tmp_path / "plugin"
        carpeta.mkdir(exist_ok=True)
        datos = {
            "unique_slug": "prueba.plugin",
            "name": "Prueba",
            "version": "0.0.1",
            "role": "extractor",
            "category": "adapter",
            "main_class": "Prueba",
            "author": "Tests",
            "description": "Plugin de prueba",
            "support_email": "tests@example.com",
        }
        datos.update(manifest)
        (carpeta / "manifest.json").write_text(json.dumps(datos), encoding="utf-8")
        (carpeta / "adapter.py").write_text(adapter, encoding="utf-8")
        return carpeta

    return armar
