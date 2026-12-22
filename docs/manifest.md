# manifest.json

Va en la raíz del ZIP, al lado de `adapter.py`. Es un objeto JSON.

## Obligatorios

| Campo | Ejemplo | Qué es |
|---|---|---|
| `unique_slug` | `"acme.lista-csv"` | Identidad del plugin en toda la tienda. Minúsculas, números, `.`, `_` y `-`; no se puede cambiar después. Conviene prefijarlo con tu nombre. |
| `name` | `"Lista de precios en CSV"` | Lo que ve el comerciante. |
| `version` | `"1.2.0"` | Se compara como versión (`1.10` es más nueva que `1.9`). Cada subida nueva lleva una versión mayor. |
| `main_class` | `"ListaCsvAdapter"` | La clase de `adapter.py` que corre el servidor. |

## Tipo

| Campo | Valores |
|---|---|
| `role` | `"extractor"` (catálogo) o `"pricing"` (precios). |
| `category` | `"adapter"` para catálogo, `"pricing"` para precios. La importación de catálogo solo ofrece los plugins con `category: "adapter"`. |

`main_class` tiene que heredar de `BaseAdapter` (catálogo) o de `BasePricingAdapter` (precios).

## Ficha en la tienda

| Campo | Qué es |
|---|---|
| `author` | Tu nombre o el de tu empresa. |
| `description` | Qué hace, en una o dos oraciones. |
| `support_email`, `support_url` | A dónde escribe un comerciante con un problema. `caumart validar` avisa si falta. |
| `docs_url`, `changelog_url` | Opcionales. |
| `assets` | `{"icon": "icon.png", "banner": "banner.png"}`, rutas dentro del ZIP. PNG, JPG o WEBP. |

## Precio y acceso

| Campo | Por defecto | Qué es |
|---|---|---|
| `price` | `0` | Número mayor o igual a cero. Ver [publicar-y-cobrar.md](publicar-y-cobrar.md). |
| `currency` | `"ARS"` | |
| `is_subscription` | `false` | |
| `access_mode` | `"public"` | `"public"`, `"admin_only"` o `"allowlist"` (solo para los usuarios de `allowed_user_ids`). Sirve para probar con un comerciante antes de abrirlo a todos. |

## Permisos

`"permissions": ["read_files"]`. Los valores posibles son `read_files`, `write_files`, `network` y
`database`. Declararlos no los concede: el servidor corre todo plugin externo sin red, sin base y sin
escribir en disco (ver [limites-del-servidor.md](limites-del-servidor.md)). Sí cuentan para la revisión
del código: importar algo de red o de base sin declararlo hace rechazar el ZIP.
