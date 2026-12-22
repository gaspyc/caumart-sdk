"""`caumart`: validar, probar y empaquetar un plugin desde la terminal."""

import argparse
import json
import os
import sys
from pathlib import Path

from caumart_sdk.ejecutor import MAX_RENGLONES_DEL_CARRITO, ErrorDelPlugin, ejecutar
from caumart_sdk.empaquetado import empaquetar
from caumart_sdk.salida import revisar_catalogo, revisar_precios
from caumart_sdk.validacion import Informe, validar


def _mostrar(titulo: str, errores: list[str], avisos: list[str]) -> bool:
    for error in errores:
        print(f"  ✗ {error}")
    for aviso in avisos:
        print(f"  ! {aviso}")
    if not errores:
        print(f"  ✓ {titulo}" + (f" ({len(avisos)} aviso/s)" if avisos else ""))
    return not errores


def _validar(carpeta: Path) -> Informe | None:
    print(f"Validando {carpeta}")
    informe = validar(carpeta)
    return informe if _mostrar("El servidor lo aceptaría.", informe.errores, informe.avisos) else None


def _exigir_tipo(informe: Informe, tipo: str) -> None:
    if informe.tipo != tipo:
        raise SystemExit(f"Este plugin tiene role {informe.manifest.get('role')!r}: no es de {tipo}.")


def _correr(carpeta: Path, informe: Informe, tipo: str, payload: dict, fuente: Path | None, guardar: Path | None):
    if os.name == "nt":
        print("  ! En Windows la prueba corre sin límites de memoria ni CPU; el servidor sí los tiene.")
    try:
        corrida = ejecutar(carpeta, tipo=tipo, main_class=informe.manifest["main_class"], payload=payload, fuente=fuente)
    except ErrorDelPlugin as error:
        print(f"  ✗ El plugin falló:\n{error}")
        raise SystemExit(1) from None
    if corrida.diagnostico:
        print("  Salida del plugin:\n    " + corrida.diagnostico.replace("\n", "\n    "))
    if guardar:
        guardar.write_text(json.dumps(corrida.resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  Resultado guardado en {guardar}")
    return corrida.resultado


def comando_validar(args) -> int:
    return 0 if _validar(args.carpeta) else 1


def comando_empaquetar(args) -> int:
    informe = _validar(args.carpeta)
    if not informe:
        return 1
    manifest = informe.manifest
    destino = args.salida or Path("dist") / f"{manifest['unique_slug']}-{manifest['version']}.zip"
    empaquetar(args.carpeta, destino)
    print(f"ZIP listo: {destino}")
    return 0


def comando_probar_catalogo(args) -> int:
    informe = _validar(args.carpeta)
    if not informe:
        return 1
    _exigir_tipo(informe, "catalog")
    print(f"Leyendo {args.archivo}")
    payload = {"slug": informe.manifest["unique_slug"], "version": args.version}
    resultado = _correr(args.carpeta, informe, "catalog", payload, args.archivo, args.guardar)
    productos, precios = resultado.get("products", []), resultado.get("prices", [])
    print(f"  {len(productos)} producto/s y {len(precios)} precio/s")
    for producto in productos[:5]:
        print(f"    {producto.get('sku')}  {producto.get('name')}")
    if len(productos) > 5:
        print(f"    … y {len(productos) - 5} más")
    return 0 if _mostrar("La app puede importarlo.", *revisar_catalogo(resultado)) else 1


def comando_probar_precios(args) -> int:
    informe = _validar(args.carpeta)
    if not informe:
        return 1
    _exigir_tipo(informe, "pricing")
    payload = json.loads(args.carrito.read_text(encoding="utf-8"))
    renglones = payload.get("cart_items", [])
    if len(renglones) > MAX_RENGLONES_DEL_CARRITO:
        print(f"  ✗ El servidor no corre el plugin con más de {MAX_RENGLONES_DEL_CARRITO} renglones.")
        return 1
    payload.setdefault("business_id", 1)
    resultado = _correr(args.carpeta, informe, "pricing", payload, None, args.guardar)
    for renglon in renglones:
        sku = str(renglon.get("sku"))
        propuesta = resultado.get(sku)
        detalle = f"{propuesta.get('final_price')}  {propuesta.get('tag_name') or ''}" if isinstance(propuesta, dict) else "sin cambio"
        print(f"    {sku} x{renglon.get('quantity')}: {detalle}")
    return 0 if _mostrar("La app puede usar estos precios.", *revisar_precios(resultado, renglones)) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="caumart", description="Herramientas para plugins de CauMart.")
    comandos = parser.add_subparsers(dest="comando", required=True)

    validar_ = comandos.add_parser("validar", help="Revisa el plugin como lo haría el servidor al subirlo.")
    validar_.add_argument("carpeta", type=Path)
    validar_.set_defaults(funcion=comando_validar)

    empaquetar_ = comandos.add_parser("empaquetar", help="Valida y arma el ZIP para subir.")
    empaquetar_.add_argument("carpeta", type=Path)
    empaquetar_.add_argument("-o", "--salida", type=Path, help="Por defecto dist/<slug>-<version>.zip")
    empaquetar_.set_defaults(funcion=comando_empaquetar)

    catalogo = comandos.add_parser("probar-catalogo", help="Corre un plugin de catálogo sobre un archivo.")
    catalogo.add_argument("carpeta", type=Path)
    catalogo.add_argument("archivo", type=Path)
    catalogo.add_argument("--version", default="auto", help="Variante registrada a usar (por defecto auto).")
    catalogo.add_argument("--guardar", type=Path, help="Escribe el resultado completo en este JSON.")
    catalogo.set_defaults(funcion=comando_probar_catalogo)

    precios = comandos.add_parser("probar-precios", help="Corre un plugin de precios sobre un carrito.")
    precios.add_argument("carpeta", type=Path)
    precios.add_argument("carrito", type=Path, help="JSON con business_id, cart_items y prices.")
    precios.add_argument("--guardar", type=Path, help="Escribe el resultado completo en este JSON.")
    precios.set_defaults(funcion=comando_probar_precios)

    args = parser.parse_args(argv)
    return args.funcion(args)


if __name__ == "__main__":
    sys.exit(main())
