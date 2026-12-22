"""Los contratos son copia del servidor: editarlos acá los desincroniza en silencio.

Se cambian en CompanyManager y se traen con `scripts/exportar_contratos_sdk.py`; este test
falla si alguien tocó una copia a mano.
"""

import hashlib
import json

from conftest import RAIZ

COPIAS = {
    "companymanager/modules/system/marketplace/infrastructure/plugin_zip.py": "src/caumart_sdk/servidor/plugin_zip.py",
    "companymanager/modules/system/marketplace/infrastructure/policy.py": "src/caumart_sdk/servidor/policy.py",
    "companymanager/adapters/permissions.py": "src/caumart_sdk/servidor/permissions.py",
}


def test_las_copias_coinciden_con_lo_exportado():
    registro = json.loads((RAIZ / "contratos.json").read_text(encoding="utf-8"))["archivos"]
    assert registro
    for origen, sha in registro.items():
        destino = RAIZ / COPIAS.get(origen, f"src/{origen}")
        assert hashlib.sha256(destino.read_bytes()).hexdigest() == sha, f"{destino} no es la copia exportada"


def test_el_paquete_companymanager_no_lleva_nada_que_el_servidor_no_monte():
    registro = json.loads((RAIZ / "contratos.json").read_text(encoding="utf-8"))["archivos"]
    exportados = {f"src/{origen}" for origen in registro if origen not in COPIAS}
    presentes = {
        archivo.relative_to(RAIZ).as_posix()
        for archivo in (RAIZ / "src" / "companymanager").rglob("*.py")
        if archivo.name != "__init__.py"
    }
    assert presentes == exportados
