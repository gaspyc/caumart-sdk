"""Los ejemplos son la documentación que más se copia: tienen que pasar todo."""

import json

from conftest import EJEMPLOS
from caumart_sdk.cli import main
from caumart_sdk.ejecutor import ejecutar
from caumart_sdk.salida import revisar_catalogo, revisar_precios
from caumart_sdk.validacion import validar


def test_los_ejemplos_validan_sin_errores_ni_avisos():
    for carpeta in sorted(p for p in EJEMPLOS.iterdir() if p.is_dir()):
        informe = validar(carpeta)
        assert informe.errores == [], carpeta.name
        assert informe.avisos == [], carpeta.name


def test_el_ejemplo_de_catalogo_lee_montos_con_coma_y_sin_escala_vacia():
    carpeta = EJEMPLOS / "catalogo-csv"
    corrida = ejecutar(
        carpeta, tipo="catalog", main_class="ListaCsvAdapter",
        payload={"slug": "ejemplo.lista-csv", "version": "auto"}, fuente=carpeta / "ejemplo.csv",
    )  # fmt: skip
    resultado = corrida.resultado
    assert [p["sku"] for p in resultado["products"]] == ["YERBA_1KG", "AZUCAR_1KG", "CAFE_500"]
    yerba = [p for p in resultado["prices"] if p["sku"] == "YERBA_1KG"]
    assert [(p["amount"], p["min_quantity"], p["max_quantity"]) for p in yerba] == [(4250.0, 1, 11), (3900.0, 12, None)]
    # El azúcar no trae precio x12: una escala vacía no se inventa en cero.
    assert len([p for p in resultado["prices"] if p["sku"] == "AZUCAR_1KG"]) == 1
    assert revisar_catalogo(resultado) == ([], [])


def test_el_ejemplo_de_precios_reparte_la_unidad_gratis():
    carpeta = EJEMPLOS / "precios-lleva-3-paga-2"
    payload = json.loads((carpeta / "carrito.json").read_text(encoding="utf-8"))
    resultado = ejecutar(carpeta, tipo="pricing", main_class="LlevaTresPagaDos", payload=payload).resultado
    assert resultado["YERBA_1KG"]["final_price"] == round(4250 * 2 / 3, 2)
    # 7 unidades: se pagan 5. El café solo tiene la escala heredada de la marca, y alcanza.
    assert resultado["CAFE_500"]["final_price"] == round(7800 * 5 / 7, 2)
    assert "AZUCAR_1KG" not in resultado
    assert revisar_precios(resultado, payload["cart_items"]) == ([], [])


def test_el_cli_empaqueta_un_zip_reproducible(tmp_path):
    primero, segundo = tmp_path / "a.zip", tmp_path / "b.zip"
    assert main(["empaquetar", str(EJEMPLOS / "catalogo-csv"), "-o", str(primero)]) == 0
    assert main(["empaquetar", str(EJEMPLOS / "catalogo-csv"), "-o", str(segundo)]) == 0
    assert primero.read_bytes() == segundo.read_bytes()


def test_el_cli_prueba_los_dos_ejemplos():
    assert main(["probar-catalogo", str(EJEMPLOS / "catalogo-csv"), str(EJEMPLOS / "catalogo-csv" / "ejemplo.csv")]) == 0
    carpeta = EJEMPLOS / "precios-lleva-3-paga-2"
    assert main(["probar-precios", str(carpeta), str(carpeta / "carrito.json")]) == 0
