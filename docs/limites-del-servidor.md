# Límites del servidor

Todo plugin externo corre en un proceso aislado. Lo que sigue lo hace cumplir el servidor, no la
revisión.

| | |
|---|---|
| Red | No hay. Ni DNS ni sockets. |
| Disco | Solo lectura. No se pueden crear ni escribir archivos, tampoco temporales: lo que necesites, en memoria. El archivo de entrada está en `/input`. |
| Procesos | No se pueden lanzar procesos ni hilos. Bibliotecas que paralelizan solas (numpy, pandas) corren con un hilo. |
| Memoria | 512 MB. |
| Tiempo | 20 s de CPU, 25 s en total. |
| Entrada | El archivo del comerciante, hasta 25 MiB. |
| Salida | Un objeto JSON de hasta 8 MiB. `print` y los logs van a un canal aparte, hasta 64 KiB; se ven en el diagnóstico, no en el resultado. |
| Carrito | Hasta 200 renglones. |
| ZIP | Hasta 8 MiB comprimido, 32 MiB descomprimido, 256 archivos y 8 MiB por archivo. |

## Qué se puede importar

- La biblioteca estándar de Python 3.11.
- Tus propios módulos, dentro del ZIP.
- De `companymanager`, **solo** las clases base que trae este SDK en `src/companymanager/`.
- Las bibliotecas de `requirements-servidor.txt`, en esas versiones. Cualquier otra no está instalada.

`caumart validar` marca como error lo que no está en esta lista.

## Lo que la revisión rechaza

El servidor analiza el código al recibir el ZIP y lo rechaza si usa `subprocess`, `ctypes`,
`multiprocessing`, `pickle`, `marshal`, `eval`, `exec`, `compile`, `__import__`,
`importlib.import_module` u `os.system` y parientes. Después de eso, una persona revisa cada plugin
antes de publicarlo.
