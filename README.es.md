# Invoice Desk

[Read in English](README.md)

Sube facturas de proveedores en PDF, deja que la aplicación las lea, corrige lo que no cuadra y exporta a Excel las aprobadas.

![Una factura junto a los datos leídos. El total aparece marcado porque no coincide con el IVA.](docs/review.png)

Es un proyecto de portfolio. No lo ha usado ninguna empresa real, y todas las empresas y facturas que contiene son inventadas.

## Qué hace

- Lee PDF con texto y escaneados, en español e inglés.
- Comprueba el NIF, el IVA de cada tipo, la retención de IRPF, los totales, las fechas y los duplicados.
- Muestra el PDF junto a los datos. Una factura con errores no se puede aprobar.
- Exporta las facturas aprobadas a Excel o CSV y puede enviar cada una a un webhook firmado.

## Ponerlo en marcha

Necesitas Docker.

```sh
cp .env.example .env   # y rellena los dos valores
docker compose up --build
```

Abre <http://localhost:8000> y escribe tu `API_KEY`. Tienes facturas para probar en [`backend/samples/pdf`](backend/samples/pdf).

Las decisiones técnicas, los límites conocidos y cómo desarrollar están en el [README en inglés](README.md).
