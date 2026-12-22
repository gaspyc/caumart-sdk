# SPDX-License-Identifier: MIT
# Parte del SDK de plugins de CauMart: ver LICENSE-PLUGINS.txt.
import ast
import zipfile
from dataclasses import dataclass
from pathlib import Path

from caumart_sdk.servidor.permissions import AdapterPermission

ALLOWED_PLUGIN_PERMISSIONS = {permission.value for permission in AdapterPermission}
ALWAYS_FORBIDDEN_IMPORTS = {
    "subprocess",
    "ctypes",
    "multiprocessing",
    "pickle",
    "marshal",
}
NETWORK_IMPORTS = {"httpx", "requests", "urllib", "socket", "websocket", "websockets"}
DATABASE_IMPORTS = {"sqlalchemy", "sqlmodel", "sqlite3", "psycopg2", "asyncpg"}
WRITE_MODE_FLAGS = {"w", "a", "x", "+"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_QUALIFIED_CALLS = {
    "importlib.import_module",
    "os.popen",
    "os.startfile",
    "os.system",
}
FORBIDDEN_QUALIFIED_CALL_PREFIXES = {
    "os.exec",
    "os.posix_spawn",
    "os.spawn",
}
FORBIDDEN_IMPORTED_CALLS = {
    "importlib": {"*", "import_module"},
    "os": {"*", "popen", "startfile", "system"},
}
FORBIDDEN_IMPORTED_CALL_PREFIXES = {
    "os": {"exec", "posix_spawn", "spawn"},
}


def _is_null_device_target(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value in {"os.devnull", "/dev/null", "NUL", "nul"}

    if isinstance(node, ast.Attribute):
        if isinstance(node.value, ast.Name) and node.value.id == "os" and node.attr == "devnull":
            return True

    return False


def _qualified_name(node: ast.AST) -> str | None:
    parts: list[str] = []
    current = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if not isinstance(current, ast.Name):
        return None
    parts.append(current.id)
    return ".".join(reversed(parts))


def _resolve_alias(
    qualified_name: str | None,
    module_aliases: dict[str, str],
    imported_call_aliases: dict[str, str],
) -> str | None:
    if not qualified_name:
        return None
    root, separator, remainder = qualified_name.partition(".")
    if root in module_aliases:
        return module_aliases[root] + (f".{remainder}" if separator else "")
    if root in imported_call_aliases:
        return imported_call_aliases[root] + (f".{remainder}" if separator else "")
    return qualified_name


@dataclass
class PluginPolicyReport:
    requested_permissions: list[str]
    warnings: list[str]


def _normalize_permissions(manifest_data: dict) -> list[str]:
    permissions = manifest_data.get("permissions") or []
    if not isinstance(permissions, list):
        raise ValueError("El manifest.json debe declarar 'permissions' como lista.")

    normalized = [str(permission).strip() for permission in permissions if str(permission).strip()]
    invalid = sorted(set(normalized) - ALLOWED_PLUGIN_PERMISSIONS)
    if invalid:
        raise ValueError(f"El plugin solicita permisos inválidos: {', '.join(invalid)}")
    return normalized


def _iter_python_sources(zip_path: str):
    with zipfile.ZipFile(zip_path, "r") as zip_ref:
        for member in zip_ref.infolist():
            member_path = Path(member.filename)
            if member.is_dir() or member_path.suffix != ".py":
                continue
            try:
                source_code = zip_ref.read(member.filename).decode("utf-8")
            except UnicodeDecodeError:
                raise ValueError(f"El archivo {member.filename} no está guardado en UTF-8.") from None
            yield member.filename, source_code


def validate_plugin_source_policy(zip_path: str, manifest_data: dict) -> PluginPolicyReport:
    requested_permissions = _normalize_permissions(manifest_data)
    requested_set = set(requested_permissions)
    warnings: list[str] = []

    for source_name, source_code in _iter_python_sources(zip_path):
        try:
            tree = ast.parse(source_code, filename=source_name)
        except SyntaxError as exc:
            raise ValueError(f"El archivo {source_name} tiene un error de sintaxis en la línea {exc.lineno}.") from None
        module_aliases: dict[str, str] = {}
        imported_call_aliases: dict[str, str] = {}

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_names = [alias.name.split(".")[0] for alias in node.names]
                _validate_imports(imported_names, requested_set, source_name)
                for alias in node.names:
                    module_aliases[alias.asname or alias.name.split(".")[0]] = alias.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_name = node.module.split(".")[0]
                _validate_imports([imported_name], requested_set, source_name)
                _validate_imported_calls(imported_name, [alias.name for alias in node.names], source_name)
                for alias in node.names:
                    imported_call_aliases[alias.asname or alias.name] = f"{imported_name}.{alias.name}"
            elif isinstance(node, ast.Call):
                _validate_call(node, requested_set, source_name, module_aliases, imported_call_aliases)

    return PluginPolicyReport(requested_permissions=requested_permissions, warnings=warnings)


def _validate_imports(imported_names: list[str], requested_set: set[str], source_name: str):
    for imported_name in imported_names:
        if imported_name in ALWAYS_FORBIDDEN_IMPORTS:
            raise ValueError(f"El plugin usa '{imported_name}' en {source_name}, y ese módulo está prohibido.")
        if imported_name in NETWORK_IMPORTS and AdapterPermission.NETWORK.value not in requested_set:
            raise ValueError(
                f"El plugin importa '{imported_name}' en {source_name} pero no declara el permiso '{AdapterPermission.NETWORK.value}'."
            )
        if imported_name in DATABASE_IMPORTS and AdapterPermission.DATABASE.value not in requested_set:
            raise ValueError(
                f"El plugin importa '{imported_name}' en {source_name} pero no declara el permiso '{AdapterPermission.DATABASE.value}'."
            )


def _validate_imported_calls(module_name: str, imported_names: list[str], source_name: str):
    forbidden_names = FORBIDDEN_IMPORTED_CALLS.get(module_name, set())
    forbidden_prefixes = FORBIDDEN_IMPORTED_CALL_PREFIXES.get(module_name, set())
    for imported_name in imported_names:
        if imported_name in forbidden_names or any(imported_name.startswith(prefix) for prefix in forbidden_prefixes):
            raise ValueError(
                f"El plugin importa '{module_name}.{imported_name}' en {source_name}, y esa llamada esta prohibida."
            )


def _validate_call(
    node: ast.Call,
    requested_set: set[str],
    source_name: str,
    module_aliases: dict[str, str],
    imported_call_aliases: dict[str, str],
):
    qualified_name = _resolve_alias(_qualified_name(node.func), module_aliases, imported_call_aliases)
    if isinstance(node.func, ast.Call) and _qualified_name(node.func.func) == "getattr" and len(node.func.args) >= 2:
        target_name = _resolve_alias(_qualified_name(node.func.args[0]), module_aliases, imported_call_aliases)
        attribute = node.func.args[1]
        if target_name and isinstance(attribute, ast.Constant) and isinstance(attribute.value, str):
            qualified_name = f"{target_name}.{attribute.value}"
    if qualified_name and (
        qualified_name in FORBIDDEN_QUALIFIED_CALLS
        or any(qualified_name.startswith(prefix) for prefix in FORBIDDEN_QUALIFIED_CALL_PREFIXES)
    ):
        raise ValueError(f"El plugin usa '{qualified_name}()' en {source_name}, y esa llamada esta prohibida.")

    if isinstance(node.func, ast.Name):
        function_name = node.func.id
        if function_name in FORBIDDEN_CALLS:
            raise ValueError(f"El plugin usa '{function_name}()' en {source_name}, y esa llamada está prohibida.")
        if function_name == "open" and len(node.args) >= 2:
            if _is_null_device_target(node.args[0]):
                return
            mode_arg = node.args[1]
            if isinstance(mode_arg, ast.Constant) and isinstance(mode_arg.value, str):
                if (
                    any(flag in mode_arg.value for flag in WRITE_MODE_FLAGS)
                    and AdapterPermission.WRITE_FILES.value not in requested_set
                ):
                    raise ValueError(
                        f"El plugin abre archivos en modo escritura en {source_name} sin declarar '{AdapterPermission.WRITE_FILES.value}'."
                    )
