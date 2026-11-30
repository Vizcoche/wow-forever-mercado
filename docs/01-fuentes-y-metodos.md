# Obtención de datos de la Casa de Subastas — WoW Forever (EU · Alianza)

Fecha: 30-nov-2026 · Estado: evaluación de métodos con pruebas reales de endpoints.

## 1. Las casas que importan (EU)

WoW Forever no tiene "un" AH: hay una casa por tipo de reino y facción. En la API de Blizzard
cada casa es `/data/wow/ruleset/{ruleset}/auctions/{houseId}`.

| Ruleset | Tipo | Alianza | Horda | Neutral (Blackwater) |
|---|---|---|---|---|
| 1 | PvP | 110 | 113 | 116 |
| 2 | Normal (PvE) | **111** | 114 | 117 |
| 3 | Roleplay | 119 | 120 | 121 |
| 15 | RP-PvP | 123 | 124 | 125 |

El reino del usuario en Auctionator es **"PvE Alliance" → house 111**. Volumen medido hoy:
270.716 subastas y 7.196 objetos distintos en 111; 257.249 en 110; 46.154 en el neutral 117.

## 2. Opciones probadas

### A. API oficial de Blizzard (Battle.net Game Data API)
- Endpoint: `https://eu.api.blizzard.com/data/wow/ruleset/2/auctions/111?namespace=dynamic-forever-eu`
  (la barra final en `/auctions/` es obligatoria para el índice).
- Verificado hoy: sin token devuelve 404; con token falso devuelve **401** → el namespace
  `dynamic-forever-eu` existe y está protegido por OAuth. **No he podido bajar un snapshot**
  porque hace falta un client_id/secret de develop.battle.net.
- Requisitos: cuenta Battle.net + autenticador + aceptar los términos de la API + crear cliente
  (client credentials). Gratis.
- Límites: 36.000 req/hora, 100 req/s.
- Datos: listado **crudo completo** (id, item, buyout, bid, quantity, time_left) — ~9 MB por casa.
  Sin histórico: Blizzard solo publica el estado actual, ~1 vez por hora. El histórico lo creas tú.
- Riesgo: Forever no está documentado en el portal (rutas descubiertas por la comunidad); puede
  cambiar sin aviso. Los términos de Blizzard limitan **redistribuir** estos datos, no usarlos
  en local.

### B. EverlookDB — `/api/v1/auctions/house/{house}/compact` (el más eficiente hoy)
- Medido: **3,44 MB, 1 petición, 4,6 s** para `EU-B111-Alliance`.
- Contenido: 29.127 filas (una por objeto+variante) con `low, p10, median, qty, auctions,
  bid_only, with_bids, short/medium/long/very_long, min_bid` + **30 días de mínimos diarios**
  por objeto (`lows`), más el número de escaneos y el instante del último.
- Sin clave (5 req/s, ráfagas de 30; con clave gratis 50 req/s). ETag/304 y endpoint
  `/auctions/versions?houses=...` para saber si cambió antes de descargar.
- Origen declarado: feed de Blizzard + escaneos de su addon. Ya agregado → se analiza directo.

### C. AHledger — `https://api.ahledger.com`
- Mercados con nombre legible: `forever.normal.alliance.eu`, `forever.pvp.horde.eu`, etc.
- Medido: `/v1/prices/{market}/{item}?range=7d` = 18 KB con histórico (24 h por escaneo, 7 d por
  hora, 30/90 d por día) y unidades vendidas/día estimadas.
- `/v1/pricetable/{market}` = tabla completa en texto plano (313 KB, ETag) — formato que lee su addon.
- `/v1/tooltip/{market}?items=1,2,3...` = 100 objetos en 25 KB. **La forma más barata de consultar
  precios puntuales.**
- Extras: `/deals`, `/crafting` (margen por receta), `/signals` (reglas de compra), `/economy`,
  `/timing`, `format=csv`. Límite observado: 300 peticiones/minuto (cabeceras `x-ratelimit-*`).

### D. Forever AH — `https://forever-ah.com/v1`
- Único tercero probado que da **subasta individual**: `/houses/19/items/2589/auctions` →
  339 subastas de lino con `quantity`, `buyout`, `unit_buyout`, `time_left` (17 KB).
- Agregados por objeto: min/p10/median, market value, tendencia, días vistos, vendidos/día.
  Histórico horario hasta 62 días.
- Sin clave, ~1 req/s recomendado, latencia real 3 s por petición. También servidor MCP.

### E. Umbral Market — `https://umbralmarket.com/api/forever/v1`
- 24 casas EU+US, sin clave, regla explícita: **1 petición por casa y hora**. `updated` con
  la marca de Blizzard. Enfocado a embeds y tooltips, no a analítica.

### F. Auctionator (escaneo propio en el juego) — ya montado
- `SavedVariables/Auctionator.lua` → CBOR, agregados diarios (m = mínimo del día, a = cantidad máx.),
  retención 21 días, sin vendedor ni subasta individual, y solo de lo que escaneas tú.
- Coste real: cargar el juego, escanear, `/reload`, y volver a hacerlo cada día. Sirve para tu reino
  y para objetos con IDs propios de Forever, no para un archivo sistemático.

## 3. Comparativa

| Criterio | Blizzard API | EverlookDB | AHledger | Forever AH | Umbral | Auctionator |
|---|---|---|---|---|---|---|
| Autenticación | OAuth (cliente propio) | ninguna (clave opcional) | ninguna | ninguna | ninguna | ninguna |
| Coste | 0 € | 0 € | 0 € | 0 € | 0 € | 0 € + tiempo en juego |
| Granularidad | subasta cruda | agregado + variantes | agregado | subasta cruda y agregado | agregado | agregado diario |
| Histórico | ninguno (lo creas tú) | 30 d diarios | 24 h/7 d/30-90 d | 62 d horarios | no | 21 d |
| Frescura | ~1 h | ~1 h | 1 min de caché | ~1 h | ~1 h | manual |
| Límite | 36.000/h | 5-50 req/s | 300/min | ~1 req/s | 1/casa/hora | — |
| Volumen por casa | ~9 MB | 3,4 MB | 313 KB (tabla) | 131 KB (tabla) | pequeño | grande local |
| Derivados (vendidos/día, deals, margen) | no | ventas estimadas | sí, muchos | sí | parcial | no |
| Independencia | total | depende de un tercero | depende de un tercero | depende de un tercero | depende de un tercero | total |
| Estabilidad | namespace no documentado | estable | estable | estable | estable | — |

## 4. Recomendación

**Capa 1 — registro de verdad: API de Blizzard.** Es la única fuente sin intermediario, con el
listado completo y la que te deja calcular lo que quieras (pujas, tiempo restante, competencia por
objeto). Una petición por casa y hora basta (8 casas EU Alianza = 8 req/h). Necesita crear un
cliente en develop.battle.net.

**Capa 2 — histórico y tabla de análisis: EverlookDB `/compact`.** Resuelve hoy y sin registro lo
que Blizzard no da: 30 días de mínimos diarios y una tabla ya agregada por objeto. Con ETag y
`/versions` se mantiene al día con 1 petición pequeña por hora.

**Capa 3 — métricas y contraste: AHledger y Forever AH.** Vendidos/día, deals, margen de
crafteo y señales de compra; y verificación cruzada cuando dos fuentes discrepen. Forever AH es el
único tercero que permite auditar subastas individuales de un objeto concreto.

**Auctionator** queda como relleno de huecos: objetos con ID propio de Forever que ninguna base
nombre, o datos de un reino que no cubran las webs.

No elegiría un solo método: los tres primeros comparten el mismo origen (Blizzard), así que la
elección entre ellos es de comodidad, no de datos. La dependencia crítica es el cliente OAuth:
con él, cualquier tercero puede caerse y sigues teniendo datos.

## 5. Riesgos y trampas

- El namespace `dynamic-forever-*` **no está documentado** por Blizzard. Rutas y formato pueden
  cambiar; conviene tener el colector aislado por fuente y validar el esquema al arrancar.
- Los términos de la API de Blizzard prohíben redistribuir los datos; para uso personal no hay
  problema. Las webs de terceros piden atribución y no permiten revender su feed.
- Los IDs propios de Forever (284712, 250600…) no existen en Wowhead: los nombres deben salir de
  EverlookDB/ForeverDB o del propio cliente.
- Nunca presentar `m`/`median` como precio de venta real; y el "vendidos por día" de los terceros
  es una estimación (desaparición de subasta ≠ venta).
- Volumen: a 3,4 MB/h por casa, el histórico completo de una casa son ~80 MB/día en bruto. Con
  SQLite + compresión y solo agregados diarios, un año cabe en pocos cientos de MB.

## 6. Siguiente paso propuesto

1. Crear el cliente de API en develop.battle.net (5 min, hace falta el autenticador) y guardar
   client_id/secret fuera del repo.
2. Montar el colector: Blizzard (crudo, 1/h) + Everlook compact (ETag) → SQLite con dos tablas
   (snapshot por subasta, serie diaria por objeto) y export a CSV/Parquet.
3. Validación: comparar mínimo y mediana de 20 objetos contra AHledger y Forever AH; si discrepan
   más del 5 %, revisar el mapeo de casa (110 vs 111) antes de seguir.

## Anexo (30-nov-2026): fuentes añadidas después de este informe

| Fuente | Endpoint | Qué aporta |
|---|---|---|
| wowtbc.gg BiS | `https://wowtbc.gg/page-data/warcraftforever/bis-list/<spec>/page-data.json` | BiS por slot de 30 specs, versión "realistic", caps por nivel 20-60, objetos con stats y `source_type`, encantamientos con reactivos, 541 sets. ~600 KB por spec. IDs compatibles con Everlook (verificado con el id 226773). |
| Armería | `eu.api.blizzard.com/profile/wow/character/<nombre-apellido>/equipment?namespace=profile-forever-eu` | Equipo del personaje. Forever no tiene reinos: nombre-apellido en minúsculas. Namespaces `profile-forever-eu/us` confirmados por ForeverDB. |

Nota: cualquier petición a la API de Blizzard con un token inválido devuelve 401 aunque el namespace
no exista, así que un 401 **no** demuestra que un namespace esté publicado.
