"""Qué puede importar un plugin: lo que existe dentro del sandbox, y nada más.

El servidor corre el plugin con el Python 3.11 de su imagen, que trae la biblioteca estándar,
las bibliotecas de `servidor/bibliotecas.json` y los contratos de `companymanager` que este
SDK lleva. Un import de otra cosa funciona en la PC de quien lo escribe y falla recién en el
servidor, con un error que no dice cuál: por eso se revisa acá, antes de empaquetar.
"""

import ast
import json
import sys
from importlib import resources
from pathlib import Path

import companymanager


def modulos_de_contrato(solo_archivos: bool = False) -> set[str]:
    """Los módulos de `companymanager` que el servidor le monta al plugin.

    Con `solo_archivos` deja afuera los paquetes intermedios (`companymanager.modules`...),
    que existen pero no traen nada: es la lista que sirve para un mensaje.
    """
    raiz = Path(companymanager.__file__).parent
    modulos = set() if solo_archivos else {"companymanager"}
    for archivo in raiz.rglob("*.py"):
        partes = archivo.relative_to(raiz.parent).with_suffix("").parts
        if partes[-1] == "__init__":
            if solo_archivos:
                continue
            partes = partes[:-1]
        modulos.add(".".join(partes))
    return modulos


def bibliotecas_del_servidor() -> dict[str, str]:
    texto = resources.files("caumart_sdk.servidor").joinpath("bibliotecas.json").read_text(encoding="utf-8")
    return json.loads(texto)


def _es_local(carpeta: Path, nombre: str) -> bool:
    return (carpeta / f"{nombre}.py").is_file() or (carpeta / nombre).is_dir()


def revisar_importaciones(carpeta: Path) -> list[str]:
    """Devuelve un error por cada import que el sandbox no va a poder resolver."""
    contratos = modulos_de_contrato()
    bibliotecas = bibliotecas_del_servidor()
    errores = []
    for archivo in sorted(carpeta.rglob("*.py")):
        relativo = archivo.relative_to(carpeta).as_posix()
        try:
            arbol = ast.parse(archivo.read_text(encoding="utf-8"), filename=relativo)
        except (SyntaxError, UnicodeDecodeError):
            continue  # Lo informa la validación del ZIP, con la línea.
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                nombres = [alias.name for alias in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
                nombres = [nodo.module]
            else:
                continue
            for nombre in nombres:
                raiz = nombre.split(".")[0]
                if raiz == "companymanager":
                    if nombre not in contratos:
                        errores.append(
                            f"{relativo}:{nodo.lineno}: `{nombre}` no existe en el servidor para un plugin. "
                            f"Solo se montan los contratos: {', '.join(sorted(modulos_de_contrato(solo_archivos=True)))}."
                        )
                elif raiz in sys.stdlib_module_names or raiz in bibliotecas or _es_local(carpeta, raiz):
                    continue
                else:
                    errores.append(
                        f"{relativo}:{nodo.lineno}: `{raiz}` no está instalada en el servidor. "
                        f"Disponibles además de la biblioteca estándar: {', '.join(sorted(bibliotecas))}."
                    )
    return errores
