"""Corre un plugin en un proceso aparte, con los límites y los datos que le da el servidor."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

# Los mismos valores por defecto que el servidor (`docs/limites-del-servidor.md`).
MEMORIA_MB = 512
CPU_SEGUNDOS = 20
TIEMPO_TOTAL_SEGUNDOS = 25
MAX_SALIDA_BYTES = 8 * 1024 * 1024
MAX_ARCHIVO_DE_ENTRADA_BYTES = 25 * 1024 * 1024
MAX_RENGLONES_DEL_CARRITO = 200
ENTRADA = Path(__file__).with_name("_entrada.py")


class ErrorDelPlugin(Exception):
    """El plugin falló. En el servidor esto sería un 422 o un 503 sin más detalle."""


@dataclass
class Corrida:
    resultado: dict
    diagnostico: str


def ejecutar(carpeta: Path, *, tipo: str, main_class: str, payload: dict, fuente: Path | None = None) -> Corrida:
    datos = dict(payload)
    with tempfile.TemporaryDirectory(prefix="caumart-") as temporal:
        raiz = Path(temporal)
        entrada, trabajo = raiz / "input", raiz / "work"
        entrada.mkdir()
        trabajo.mkdir()
        if fuente is not None:
            if not fuente.is_file():
                raise ErrorDelPlugin(f"No existe el archivo {fuente}.")
            if fuente.stat().st_size > MAX_ARCHIVO_DE_ENTRADA_BYTES:
                raise ErrorDelPlugin("El archivo supera los 25 MiB que acepta el servidor.")
            copia = entrada / f"source{fuente.suffix.lower()}"
            shutil.copyfile(fuente, copia)
            datos["source"] = str(copia)
        codificado = json.dumps(datos, ensure_ascii=False, allow_nan=False).encode()
        if len(codificado) > MAX_SALIDA_BYTES:
            raise ErrorDelPlugin("Los datos de entrada superan los 8 MiB que acepta el servidor.")
        (entrada / "payload.json").write_bytes(codificado)
        salida = trabajo / "result.json"
        comando = [
            sys.executable,
            "-B",
            str(ENTRADA),
            "--kind",
            tipo,
            "--main-class",
            main_class,
            "--plugin",
            str(carpeta.resolve()),
            "--payload",
            str(entrada / "payload.json"),
            "--output",
            str(salida),
            "--memory-mb",
            str(MEMORIA_MB),
            "--cpu-seconds",
            str(CPU_SEGUNDOS),
        ]
        entorno = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(trabajo),
            "TMPDIR": str(trabajo),
            "PYTHONDONTWRITEBYTECODE": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            # Para que el proceso encuentre los contratos aunque el SDK no esté instalado.
            "PYTHONPATH": str(Path(__file__).resolve().parents[1]),
        }
        if os.name == "nt":
            entorno["SYSTEMROOT"] = os.environ.get("SYSTEMROOT", "")
        try:
            proceso = subprocess.run(
                comando,
                cwd=trabajo,
                env=entorno,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=TIEMPO_TOTAL_SEGUNDOS,
            )
        except subprocess.TimeoutExpired:
            raise ErrorDelPlugin(
                f"El plugin tardó más de {TIEMPO_TOTAL_SEGUNDOS} s: el servidor lo corta ahí."
            ) from None
        diagnostico = (proceso.stdout + proceso.stderr).strip()
        if len(proceso.stdout.encode()) > 64 * 1024 or len(proceso.stderr.encode()) > 64 * 1024:
            raise ErrorDelPlugin("El plugin imprimió más de 64 KiB: el servidor lo corta por eso.")
        if proceso.returncode:
            raise ErrorDelPlugin(diagnostico or f"El plugin terminó con código {proceso.returncode}.")
        if not salida.is_file():
            raise ErrorDelPlugin("El plugin terminó sin dejar resultado.")
        if salida.stat().st_size > MAX_SALIDA_BYTES:
            raise ErrorDelPlugin("La respuesta supera los 8 MiB que acepta el servidor.")
        resultado = json.loads(salida.read_text(encoding="utf-8"))
        if not isinstance(resultado, dict):
            raise ErrorDelPlugin("La respuesta tiene que ser un objeto JSON (un dict).")
        return Corrida(resultado=resultado, diagnostico=diagnostico)
