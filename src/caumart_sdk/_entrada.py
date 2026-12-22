"""Lo que corre dentro del proceso de prueba: el espejo de `plugin_entry.py` del servidor.

Hace lo mismo y en el mismo orden (importa los contratos, carga `adapter.py`, llama a
`register_variants` si existe, exige que la clase herede del contrato, llama a `extract` o a
`calculate_raw_prices`) para que un plugin que pasa acá pase allá. Lo que no puede imitar es
el aislamiento: sin bubblewrap ni seccomp, acá un plugin puede escribir archivos, abrir hilos
o usar la red, y en el servidor eso lo corta el kernel. La validación previa caza casi todo
eso en el código; lo que se escape aparece recién en el servidor.

A diferencia del servidor, acá el error sí se muestra con su traceback: es tu código.
"""

import argparse
import asyncio
import importlib.util
import json
import sys


def _limitar(memoria_mb: int, cpu_segundos: int) -> None:
    try:
        import resource
    except ImportError:  # Windows: no hay límites, se avisa desde el CLI.
        return
    for limite, valor in [
        ("RLIMIT_AS", memoria_mb * 1024 * 1024),
        ("RLIMIT_CPU", cpu_segundos),
        ("RLIMIT_FSIZE", 8 * 1024 * 1024),
        ("RLIMIT_NOFILE", 64),
        ("RLIMIT_CORE", 0),
    ]:
        if hasattr(resource, limite):
            try:
                resource.setrlimit(getattr(resource, limite), (valor, valor))
            except (ValueError, OSError):
                pass  # macOS no deja bajar algunos; el servidor sí los aplica.


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=["catalog", "pricing"], required=True)
    parser.add_argument("--main-class", required=True)
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--payload", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--memory-mb", type=int, required=True)
    parser.add_argument("--cpu-seconds", type=int, required=True)
    args = parser.parse_args()
    _limitar(args.memory_mb, args.cpu_seconds)

    from companymanager.adapters.base import BaseAdapter
    from companymanager.adapters.registry import AdapterRegistry
    from companymanager.modules.core.pricing.adapters.base import BasePricingAdapter
    from companymanager.modules.core.pricing.adapters.snapshot import SnapshotPriceStore

    sys.path.insert(0, args.plugin)
    especificacion = importlib.util.spec_from_file_location("user_plugin", f"{args.plugin}/adapter.py")
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["user_plugin"] = modulo
    especificacion.loader.exec_module(modulo)
    if hasattr(modulo, "register_variants"):
        modulo.register_variants()
    adaptador = getattr(modulo, args.main_class)
    base = BaseAdapter if args.kind == "catalog" else BasePricingAdapter
    if not issubclass(adaptador, base):
        raise SystemExit(f"{args.main_class} no hereda de {base.__name__}: el servidor no lo ejecuta.")
    with open(args.payload, encoding="utf-8") as archivo:
        payload = json.load(archivo)
    if args.kind == "catalog":
        elegido = AdapterRegistry.get_adapter(payload["slug"], payload.get("version", "auto")) or adaptador
        resultado = elegido().extract(payload["source"])
    else:
        resultado = asyncio.run(
            adaptador().calculate_raw_prices(
                business_id=payload["business_id"],
                cart_items=payload["cart_items"],
                store=SnapshotPriceStore(payload),
            )
        )
    with open(args.output, "w", encoding="utf-8") as salida:
        json.dump(resultado, salida, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    main()
