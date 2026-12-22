# CauMart SDK

Herramientas para escribir plugins de [CauMart](https://caumart.com) en Python, probarlos en tu
máquina y armar el ZIP que se sube a la tienda de plugins.

Un plugin es una carpeta con dos archivos obligatorios, `manifest.json` y `adapter.py`. Hay dos tipos:

| Tipo | `role` | Qué hace | Guía |
|---|---|---|---|
| Catálogo | `extractor` | Lee el archivo de un proveedor (PDF, CSV, Excel) y devuelve productos y precios. | [docs/plugin-de-catalogo.md](docs/plugin-de-catalogo.md) |
| Precios | `pricing` | Recibe un carrito y propone precios de promoción. | [docs/plugin-de-precios.md](docs/plugin-de-precios.md) |

## Instalar

Hace falta Python 3.11 o más nuevo.

```bash
git clone https://github.com/gaspyc/caumart-sdk.git
cd caumart-sdk
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

Si tu plugin usa bibliotecas de terceros, instalá las mismas versiones que tiene el servidor:

```bash
pip install -r requirements-servidor.txt
```

## Primeros pasos

Copiá uno de los ejemplos y cambiale el `unique_slug`:

```bash
cp -r ejemplos/catalogo-csv mi-plugin
caumart validar mi-plugin
caumart probar-catalogo mi-plugin ejemplos/catalogo-csv/ejemplo.csv
caumart empaquetar mi-plugin          # deja dist/<slug>-<version>.zip
```

El ZIP se sube desde la tienda de plugins de la app, con "Enviar a revisión". Ver
[docs/publicar-y-cobrar.md](docs/publicar-y-cobrar.md).

## Comandos

| Comando | Qué hace |
|---|---|
| `caumart validar CARPETA` | Revisa el plugin con el mismo código que usa el servidor al recibir el ZIP, más las importaciones que el servidor no va a tener. |
| `caumart empaquetar CARPETA [-o ZIP]` | Valida y arma el ZIP. Deja afuera ocultos, `__pycache__` y `.zip`. |
| `caumart probar-catalogo CARPETA ARCHIVO` | Corre el plugin de catálogo sobre un archivo y dice si la app puede importar lo que devolvió. |
| `caumart probar-precios CARPETA CARRITO.json` | Corre el plugin de precios sobre un carrito y dice qué propuestas usaría la app. |

`probar-*` aceptan `--guardar salida.json` para ver el resultado entero.

## Qué tan parecido es esto al servidor

- **La validación del ZIP es la misma**: `src/caumart_sdk/servidor/` es una copia literal del código
  que corre el servidor al recibir un plugin. Si `validar` pasa, la subida no lo rechaza por forma.
- **Las clases base son las mismas**: `src/companymanager/` son las únicas piezas de la app que el
  servidor monta junto a tu plugin. Lo que importes de `companymanager` fuera de eso no existe allá.
- **La ejecución se parece, no es idéntica**: en el servidor el plugin corre aislado, sin red, sin
  escribir en disco y con límites de memoria y tiempo. El SDK aplica los mismos límites de tamaño y tiempo
  y, en Linux y macOS, los de memoria y CPU; no corta la red ni la escritura de archivos. Que pase acá no garantiza
  que pase allá: ver [docs/limites-del-servidor.md](docs/limites-del-servidor.md).

`contratos.json` dice de qué versión de la app salieron las copias.

## Documentación

- [docs/manifest.md](docs/manifest.md) — cada campo del `manifest.json`.
- [docs/plugin-de-catalogo.md](docs/plugin-de-catalogo.md)
- [docs/plugin-de-precios.md](docs/plugin-de-precios.md)
- [docs/limites-del-servidor.md](docs/limites-del-servidor.md) — qué puede y qué no puede hacer un plugin.
- [docs/publicar-y-cobrar.md](docs/publicar-y-cobrar.md)

## Para quien mantiene el SDK

Los archivos copiados de la app (`src/companymanager/`, `src/caumart_sdk/servidor/`,
`requirements-servidor.txt`, `contratos.json`) no se editan a mano: se regeneran desde el repo de la app
con

```bash
python scripts/exportar_contratos_sdk.py ../caumart-sdk
```

`tests/test_contratos.py` falla si alguno no coincide con el hash que dejó la exportación.

```bash
pip install -e '.[dev]'
pytest
```
