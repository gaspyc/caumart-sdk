# Publicar y cobrar

## Publicar

1. `caumart empaquetar mi-plugin`.
2. En la app, entrá a la tienda de plugins y usá **Enviar a revisión** con el ZIP.
3. El servidor valida el ZIP (lo mismo que `caumart validar`) y lo deja pendiente.
4. Una persona lo revisa. Si lo rechaza, te llega el motivo.

Para una versión nueva, subí el ZIP con el mismo `unique_slug` y otra `version`.

## Cobrar

> **Todavía no se cobra ningún plugin.** El campo `price` existe y se muestra, pero la venta de plugins
> pagos no está habilitada. Lo que sigue es el esquema previsto, y puede cambiar antes de habilitarlo.

- La plataforma se queda con una comisión del **10%** de cada venta.
- La comisión de la pasarela de pago sale de la parte del desarrollador.
- Lo que queda es tu ganancia neta.
