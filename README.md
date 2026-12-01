# Mercado de WoW Forever — EU · Alianza

Seguimiento de la casa de subastas de WoW Forever y análisis de mercado: precios,
histórico, márgenes por receta, cesta de consumibles para raid y listas BiS
cruzadas con el equipo real del personaje.

Todo se calcula con datos públicos y verificables. Cada cifra lleva su fuente; el
detalle de las fuentes y de las decisiones está en [`RESUMEN.md`](RESUMEN.md).

## Cómo funciona

```
cron (GitHub Actions, diario)
  colector.py   → precios de una casa (Everlook, tabla completa + 30 días)
  ingesta.py    → objetos, recetas y encantamientos del cliente
  bis.py        → listas BiS de las 30 specs (wowtbc.gg)
  wiki_gen.py   → páginas markdown por spec
  analisis.py   → márgenes con liquidez, cestas por raid, seguimiento y movimientos
  panel.py      → panel HTML oscuro, un solo fichero
```

La base (`data/mercado.db`) no se versiona: se reconstruye en cada ejecución en
menos de tres minutos. El histórico largo no se archiva aquí porque Everlook ya
lo conserva y lo sirve por objeto (`/api/v1/auctions/item/<id>`).

## Ejecutar en local

```bash
python scripts/colector.py --casa EU-B111-Alliance
python scripts/ingesta.py            # la primera vez descarga 67 MB
python scripts/bis.py
python scripts/wiki_gen.py
python scripts/analisis.py
python scripts/panel.py
python scripts/personaje.py --nombre "Nombre Apellido" --captura --spec feral-tank-druid
```

Solo stdlib de Python 3.11+. Sin dependencias.

## Cómo acceder a los datos

**1. Panel web** — `https://vizcoche.github.io/wow-forever-mercado/`
Sin login, funciona en el móvil. Se regenera cada día a las 06:10.

**2. Alertas** — pestaña **Issues** de este repo.
Cada día que algún objeto del seguimiento suba ≥25 % en un día, caiga ≥20 % o acumule ≥50 % en una
semana, se abre una issue con la tabla y el motivo. GitHub avisa por correo si sigues el repo
(*Watch → All activity*), y con la app del móvil llega como notificación.

**3. Artefacto** — Actions → `actualizar-mercado` → `panel-mercado`.
El HTML exacto de cada ejecución, guardado 90 días.

**4. En local** — todo el pipeline, sin depender de nadie:

```bash
python scripts/colector.py --casa EU-B111-Alliance   # precios de la casa
python scripts/ingesta.py                            # objetos y recetas
python scripts/analisis.py                           # márgenes, cestas, seguimiento
python scripts/panel.py                              # panel HTML
python scripts/alertas.py                            # alertas del día
```

Y la base para consultarla a mano:

```sql
-- los 20 objetos que más oro mueven
SELECT o.nombre, MIN(p.low), MIN(p.median), SUM(p.auctions)
FROM precio p JOIN objeto o ON o.item_id = p.item_id
GROUP BY p.item_id ORDER BY SUM(p.auctions) DESC LIMIT 20;

-- precio de un objeto en los últimos 30 días
SELECT day, low FROM dia WHERE item_id = 13446 ORDER BY day;
```

La base vive en `data/mercado.db` y no se versiona: se reconstruye en unos minutos con los comandos
de arriba.

## Fuentes

| Fuente | Uso |
|---|---|
| EverlookDB | precios de la casa, datos del cliente, histórico por objeto |
| wowtbc.gg | listas BiS por spec |
| Armería de Blizzard (vía proxy) | equipo y talentos del personaje |
| AHledger | contraste de liquidez y margen de recetas |

## Límites que conviene recordar

- Los precios son **mínimo listado**, no precio de venta.
- El beneficio por receta usa mínimo de reactivos y mínimo del producto: es el
  escenario más favorable.
- Sin la API de Blizzard propia, todo depende de terceros que a su vez dependen
  de Blizzard.
- Los datos de personaje no se guardan más de 30 días (condiciones de Blizzard) y
  no se publican en el panel.
