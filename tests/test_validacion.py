"""Lo que el servidor rechaza o rompe, dicho en la PC del desarrollador."""

import pytest

from caumart_sdk.cli import main
from caumart_sdk.ejecutor import ErrorDelPlugin, ejecutar
from caumart_sdk.salida import revisar_precios
from caumart_sdk.validacion import validar

BASE = "from companymanager.adapters.base import BaseAdapter, AdapterMetadata, AdapterCapabilities\n"
CLASE = "\nclass Prueba(BaseAdapter):\n    pass\n"


def test_un_modulo_de_la_app_que_no_es_contrato_se_rechaza(plugin):
    # El caso real: un plugin que importaba un helper de la app funcionaba instalado en el
    # mismo proceso y fallaba dentro del sandbox, que solo monta los contratos.
    carpeta = plugin(BASE + "from companymanager.shared.utils.sku import make_sku\n" + CLASE)
    errores = validar(carpeta).errores
    assert any("companymanager.shared.utils.sku" in error for error in errores)


def test_una_biblioteca_que_el_servidor_no_tiene_se_rechaza(plugin):
    carpeta = plugin(BASE + "import xlrd\n" + CLASE)
    assert any("xlrd" in error and "no está instalada" in error for error in validar(carpeta).errores)


def test_las_del_servidor_la_estandar_y_los_modulos_propios_pasan(plugin):
    carpeta = plugin(BASE + "import csv\nimport pandas\nimport utilidades\nfrom datetime import date\n" + CLASE)
    (carpeta / "utilidades.py").write_text("X = 1\n", encoding="utf-8")
    assert validar(carpeta).errores == []


def test_la_red_sin_permiso_la_rechaza_la_politica_del_servidor(plugin):
    carpeta = plugin(BASE + "import requests\n" + CLASE)
    assert any("network" in error for error in validar(carpeta).errores)


def test_subprocess_esta_prohibido_siempre(plugin):
    carpeta = plugin(BASE + "import subprocess\n" + CLASE, permissions=["network"])
    assert any("subprocess" in error for error in validar(carpeta).errores)


def test_falta_un_campo_obligatorio_del_manifest(plugin):
    carpeta = plugin(BASE + CLASE, main_class=None)
    errores = validar(carpeta).errores
    assert errores


def test_main_class_que_no_existe(plugin):
    carpeta = plugin(BASE + CLASE, main_class="OtraClase")
    assert any("OtraClase" in error for error in validar(carpeta).errores)


def test_un_rol_desconocido_no_se_puede_probar(plugin):
    assert any("role" in error for error in validar(plugin(BASE + CLASE, role="bot")).errores)


def test_el_error_del_plugin_llega_con_su_traceback(plugin):
    carpeta = plugin(BASE + CLASE.replace("pass", "def extract(self, ruta):\n        raise RuntimeError('columna rara')"))
    with pytest.raises(ErrorDelPlugin, match="columna rara"):
        ejecutar(carpeta, tipo="catalog", main_class="Prueba", payload={"slug": "x"}, fuente=carpeta / "manifest.json")


def test_una_clase_que_no_hereda_del_contrato_no_corre(plugin):
    carpeta = plugin("class Prueba:\n    def extract(self, ruta):\n        return {}\n")
    with pytest.raises(ErrorDelPlugin, match="no hereda"):
        ejecutar(carpeta, tipo="catalog", main_class="Prueba", payload={"slug": "x"}, fuente=carpeta / "manifest.json")


def test_nan_no_es_json_y_el_servidor_lo_rechaza(plugin):
    carpeta = plugin(BASE + CLASE.replace("pass", "def extract(self, ruta):\n        return {'products': [float('nan')]}"))
    with pytest.raises(ErrorDelPlugin):
        ejecutar(carpeta, tipo="catalog", main_class="Prueba", payload={"slug": "x"}, fuente=carpeta / "manifest.json")


def test_un_precio_sin_is_promo_se_avisa_porque_la_app_lo_ignora():
    errores, avisos = revisar_precios({"A": {"final_price": 10}}, [{"sku": "A"}])
    assert errores == []
    assert any("is_promo" in aviso for aviso in avisos)


def test_un_precio_negativo_es_error():
    errores, _ = revisar_precios({"A": {"final_price": -1, "is_promo": True}}, [{"sku": "A"}])
    assert errores


def test_el_cli_no_empaqueta_lo_que_el_servidor_rechazaria(plugin, tmp_path):
    carpeta = plugin(BASE + "import subprocess\n" + CLASE)
    assert main(["empaquetar", str(carpeta), "-o", str(tmp_path / "x.zip")]) == 1
    assert not (tmp_path / "x.zip").exists()
