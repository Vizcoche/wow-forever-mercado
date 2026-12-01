# Proyecto: mercado de WoW Forever (EU · Alianza)

Resumen de la conversación de diseño del 30-nov-2026. Sirve como punto de partida del proyecto
para no repetir lo ya hablado. Todo lo que se afirma como medido se comprobó ese día contra los
endpoints reales.

## 1. Objetivo

Un "cerebro" consultable sobre el mercado de WoW Forever:

- Seguir precios de la casa de subastas de forma continua y automática.
- Tener una base de conocimiento fidedigna y contrastable del juego (objetos, recetas, consumibles,
  raids) con la procedencia de cada dato marcada.
- Poder preguntarle cosas al agente: qué conviene fabricar según profesión, qué objetos van a subir
  antes de una raid, estudios de mercado con histórico.

Idea de partida: patrón **LLM Wiki de Karpathy** (markdown interconectado, compilado una
vez y mantenido al día) en vez de RAG, más un histórico de mercado. Aprobado como enfoque.

## 2. Decisiones tomadas

| Decisión | Detalle |
|---|---|
| Dónde vive | **Local, este PC** (decisión 30-nov-2026; el agente cloud de Nous queda aparcado). Ver sección 12. |
| Quién recolecta | **Script Python determinista** lanzado por cron. Ningún turno de LLM por hora: cuesta dinero y mete variabilidad en una resta. |
| Quién analiza | El LLM, solo al final: informes, movers y Q&A sobre datos ya construidos. |
| Transporte | **JSON siempre**. Cero scraping de HTML (todas las fuentes útiles exponen JSON). |
| Fuente de verdad | API de Blizzard con cliente OAuth propio (pendiente de crear). Los terceros son comodidad, no independencia: todos beben de Blizzard. |
| Nombre del proyecto | `WoW-Forever-Mercado` en `F:/Escritorio/Proyectos/` |

## 3. Contexto del juego

WoW Forever es un servidor propio de Blizzard, cap 60, no Classic ni un servidor privado. Su AH no es
una sola casa: hay una por tipo de reino y facción.

| Ruleset | Tipo | Alianza | Horda | Neutral |
|---|---|---|---|---|
| 1 | PvP | 110 | 113 | 116 |
| 2 | Normal (PvE) | **111** | 114 | 117 |
| 3 | Roleplay | 119 | 120 | 121 |
| 15 | RP-PvP | 123 | 124 | 125 |

El reino del usuario en Auctionator es "PvE Alliance" → **casa 111**. Volumen medido: 270.716 subastas
y 7.196 objetos en 111; 2,45 M de subastas en una pasada por las 24 casas EU+US.

## 4. Fuentes verificadas (30-nov-2026)

| Fuente | Qué da | Auth / límite | Medido |
|---|---|---|---|
| **API Blizzard** `eu.api.blizzard.com/data/wow/ruleset/2/auctions/111?namespace=dynamic-forever-eu` | Subasta cruda completa (item, buyout, bid, quantity, time_left), ~9 MB por casa, sin histórico | OAuth propio, 36.000 req/h, 100 req/s | El endpoint existe (401 con token falso); **no se ha probado la descarga: falta client_id/secret** |
| **EverlookDB** `/api/v1/auctions/house/EU-B111-Alliance/compact` | 29.127 filas objeto+variante con low/p10/median/qty/auctions/tiempos + **30 días de mínimos diarios** | Sin clave, ~5-10 req/s, ETag/304, endpoint `/versions` | 3,44 MB en 4,6 s |
| **EverlookDB** `/api/v1/auctions/item/<id>` | Histórico por objeto; según su `llms.txt` **se guarda para siempre** (`?range=all`) | Sin clave | 137 KB por objeto |
| **EverlookDB** `/downloads/*.json` | Cliente completo: 23.015 items, 10.799 spells, 6.846 quests, 9.303 npcs, 518 enchants, zonas | Sin clave | items 38,2 MB · spells 16,5 · quests 8,0 · npcs 3,8 · enchants 0,5 → **67 MB** |
| **AHledger** `api.ahledger.com` | Histórico 24h/7d/90d, mediana 30 d, vendidos/día, deals, margen por receta, señales, CSV | Sin clave, 300 req/min | pricetable 313 KB; 100 objetos en 25 KB vía `/tooltip` |
| **Forever AH** `forever-ah.com/v1` | Único tercero con **subasta individual** de un objeto | ~1 req/s, latencia ~3 s | 339 subastas de lino en 17 KB |
| **Umbral Market** | 24 casas EU+US, orientado a embeds | 1 req/casa/hora | — |
| **ForeverDB** `api.foreverdb.net` | Recetas, profesiones, loot de mazmorras/raids con probabilidades medidas por jugadores | Clave gratis: 5.000 req/día, 30/min. **No sirve datos de AH** (los remite a Blizzard) | — |
| **Auctionator** (local) | Agregados diarios del propio reino, 21 días, solo de lo escaneado | Cargar juego + `/reload` | 7.283 objetos, 50.806 filas (2026-11-20) |
| **wowtbc.gg BiS** `/page-data/warcraftforever/bis-list/<spec>/page-data.json` | 30 specs: BiS por slot + versión "realistic", caps por nivel 20/30/40/50/60, objetos con stats y `source_type`, encantamientos con reactivos, 541 sets | Sin clave. Es el artefacto de build (Gatsby), no una API | ~600 KB por spec → **18 MB** los 30; IDs coinciden con Everlook |
| **Armería (API Profile)** `/profile/wow/character/<nombre-apellido>/equipment?namespace=profile-forever-eu` | Equipo, encantamientos, gemas, talentos, profesiones y stats de un personaje | OAuth propio. Forever **no tiene reinos**: nombre-apellido único por región | Namespaces `profile-forever-eu/us` confirmados por ForeverDB; sin probar aún (falta credential) |

Comportamiento útil: Everlook ingiere **763 MB/día** de Blizzard para las 24 casas. Copiar el crudo por
cuenta propia no aporta nada que no esté ya destilado.

## 5. Wowhead Forever — qué páginas entran en el cerebro

405 guías en 8 categorías; para mercado sirven ~80:

| Familia | Patrón | Para qué |
|---|---|---|
| Enchants & Consumables por spec (~28) | `/forever/guide/classes/<clase>/<spec>/enchants-consumables-pve-<rol>` | Cesta de demanda de raid por spec y rol |
| Profesiones 1-300 (8) | `/forever/guide/professions/<prof>/leveling-1-300` | Lista de la compra con cantidades exactas (Alchemy: 56 Silverleaf, 174 Empty Vial, 93 Leaded Vial…) |
| Overviews de profesión (~13) | `/forever/guides/professions` | Trainers, recetas nuevas, Craftsman's Writs, Waylaid Supply Crates |
| Raids (5) | `/forever/guide/raids-overview-hub-dates-locations` | Calendario, tamaño, jefes, tier sets, attunements |
| Dungeons (~20) | `/forever/guide/<dungeon>-dungeon-overview-location-rewards` | Loot por jefe, pre-raid BiS |
| Reputación (~10) | `/forever/guide/reputation/<facción>-...` | Quartermasters y turn-ins de tela |
| News + Blue Tracker | `/forever/news`, `/forever/blue-tracker` | Hotfixes que mueven precios |
| Comentarios de objeto | `/forever/item=<id>` | Solo bajo demanda (drop rate, bugs, precios vistos) |

**Fuera**: las 23.015 páginas de objeto (Everlook las cubre con números), quests sueltas y cualquier
página Classic sin marca de Forever.

Frescura barata: cada guía lleva `Updated:` y un id de changelog. Se guarda ese id en la página de la
wiki y solo se re-ingiere cuando cambia.

## 6. Arquitectura propuesta (4 capas)

```
cron (Python, 0 tokens)
  └─ Capa 0  Recolector → SQLite: precio_hora(item, house, ts, low, p10, median, qty, auctions)
       └─ Capa 1  Wiki (markdown, patrón Karpathy) ← data.json + ForeverDB + Wowhead
            └─ Capa 2  Derivados (Python diario): margen receta, cesta de raid, liquidez, movers
                 └─ Capa 3  Agente (LLM): Q&A + informe semanal escrito en la wiki
```

La wiki **no** contiene los volcados: contiene páginas destiladas con procedencia marcada
(Cliente / Visto en Forever / ≈Classic / ForeverDB). Los 67 MB de datos viven en SQLite y el agente
los consulta con SQL.

## 7. Almacenamiento (números reales)

| Qué | Tamaño |
|---|---|
| Todo por hora, por objeto, 8 casas | 3,5 GB/mes → llena 25 GB en 7 meses |
| Lo mismo con variantes/sufijos | 13,4 GB/mes → 2 meses |
| **Diseño elegido**: diario para todo + horario para watchlist de ~400 objetos | **0,33 GB/mes** (0,17 GB/mes con solo las 4 casas de Alianza) |
| Datos del cliente en SQLite indexado | 70-90 MB (comprimido ~12 MB) |
| Wiki markdown (400-800 páginas) | 3-6 MB |
| **Total primera versión** | **~150-250 MB** (en local: 113 GB libres en F:) |

## 8. Calendario

**Las raids salen globalmente el 9-dic-2026**: Hyjal Summit (20 jugadores, 13 jefes), Barrow Deeps
(10, 8 jefes) y Onyxia's Lair. Scarlet Enclave confirmada para más adelante.

Consecuencia: el feed de AH de Forever nació el 23-nov y hoy hay ~158 escaneos (≈1 semana). No hay
nada que backtestear; la primera fase es acumular. Antes de la raid hay 9 días: la cesta de demanda se
construye con Wowhead y la subida de precios se mide con lo que se acumule desde ya.

## 9. Riesgos y trampas

- El namespace `dynamic-forever-*` **no está documentado**: aislar el colector por fuente y validar el
  esquema al arrancar.
- Todos los terceros beben de Blizzard: si uno cae, la independencia se compra con el cliente OAuth.
- Los IDs propios de Forever no existen en Wowhead: nombres desde EverlookDB/ForeverDB o el cliente.
- `low`/`median` son agregados de lo listado, **no** precio de venta. "Vendidos/día" es estimación.
- Blizzard no permite redistribuir los datos de su API; uso personal y análisis, sin problema. Las webs
  piden enlace visible.
- Forever tiene semanas de vida: drops y recetas están en parte marcados como ≈ (Classic 1.12) o "visto
  por jugadores". Sin esa etiqueta en cada afirmación, la wiki parecerá más fiable de lo que es.

## 10. Pendiente / siguientes pasos

1. Crear cliente OAuth en develop.battle.net. **Bloqueado hasta el sábado 5-dic**: exige autenticador y el
   móvil nuevo llega ese día. Mientras tanto se trabaja con Everlook (precios y cliente), wowtbc.gg
   (BiS) y la armería vía proxy de terceros, todas sin credenciales.
2. Preparar el esqueleto del proyecto (colector, esquema SQLite, plantilla de wiki) en local y subirlo
   al agente cloud.
3. Elegir la raid/fase objetivo para la watchlist y la cesta de demanda inicial.
4. Crear la clave gratis de EverlookDB (50 req/s identificado) y dejar el cron local apuntando a
   la watchlist.

## 11. Estado

- Hecho: comparación de métodos con mediciones reales (`docs/01-fuentes-y-metodos.md`), mapa de casas,
  inventario de fuentes, arquitectura y estimación de almacenamiento.
- No hecho: ni una línea de código, ni cuenta OAuth, ni cron configurado. Nada se construye hasta que
  haya un OK explícito.

## 12. Ejecución local (decisión 30-nov-2026)

Se aparca el agente cloud de Nous Portal; el proyecto se ejecuta en este PC.

| Elemento | Valor |
|---|---|
| Raíz | `F:/Escritorio/Proyectos/WoW-Forever-Mercado` |
| Colector | `scripts/` — Python 3.14.9, solo stdlib (`sqlite3`, `json`, `urllib`): cero dependencias |
| Datos | `data/mercado.db` (SQLite) + exportaciones CSV/Parquet |
| Cerebro | `wiki/` — markdown con procedencia marcada por afirmación |
| Disparador | cron local de Hermes sobre este perfil, cada hora |

Condiciones que impone:

- El PC tiene que estar encendido y Hermes corriendo para que dispare el cron. Si hay un hueco, se
  rellena con el histórico propio de Everlook (`?range=`), nunca inventando datos.
- Todo es lectura local: la base no se expone a internet.
- La independencia de Blizzard (cliente OAuth) sigue pendiente, igual que en la nube.

Cuándo volver a la nube: si el PC va a estar apagado muchas horas, o si quieres consultar el cerebro
desde el móvil. El mismo proyecto se sube al agente Plus sin cambios de diseño (misma estructura de
carpetas, misma SQLite).

## 13. BiS y armería (30-nov-2026)

**BiS por spec — wowtbc.gg.** Se descarga de `page-data.json` (Gatsby), no de la página HTML:

```
https://wowtbc.gg/page-data/warcraftforever/bis-list/<spec>/page-data.json
```

30 specs × ~600 KB ≈ 18 MB. Dentro:

- `bisList.pre-raid.gear`: 17 slots con lista ordenada y marca `alternative`; más
  `pre-raid-realistic` (la versión asequible).
- `bisList.caps`: BiS por slot para niveles 20, 30, 40, 50 y 60.
- `gearData`: objetos con id, rareza, bind, slot, ilvl, set y `source_type` (Crafted, Quest,
  Quest (Alliance/Horde), Reputation, ~50 mazmorras, vendedores de "Tarnished Undermine Real").
- `enchantsData`: encantamientos con slots, stats y **reactivos con cantidades**.
- `setsData`: 541 sets con bonus.

Join verificado: el id 226773 ("Feralheart Cowl") devuelve el mismo objeto en
`everlookdb.com/api/v1/items?ids=`, con stats y precio de vendedor (121.457 c). Eso permite poner
precio a cada pieza BiS y saber si está en la AH (`/auctions/item/226773` → "No auction data",
porque es BoP de quest).

Cautelas: `discovered: false` en 37 % de los objetos del spec de prueba (existen en la base pero
nadie los ha visto aún en el servidor); y el fichero es un artefacto de build, así que se guarda
crudo y se compara hash para detectar cambios.

**Armería — sí, existe para Forever.** Confirmado por ForeverDB (24-nov): namespaces
`profile-forever-eu` y `profile-forever-us`. Forever no tiene reinos, así que la ruta es el nombre y
apellido unidos por guion, en minúsculas:

```
GET eu.api.blizzard.com/profile/wow/character/ruly-stormeye/equipment?namespace=profile-forever-eu
GET eu.api.blizzard.com/profile/wow/character/ruly-stormeye?namespace=profile-forever-eu
GET eu.api.blizzard.com/data/wow/guild/goblinomics/roster?namespace=profile-forever-eu
```

Tres vías para "mi equipo", de más a menos oficial:

1. **Cliente OAuth propio** (recomendada): `equipment` + `specializations` + `professions`. Exacto y
   automatizable. Requiere el client_id/secret pendiente.
2. **Armarios de terceros** que hacen de proxy de Blizzard (foreverspec.com, warcraftmaps.com,
   forever-tool.com, aotc.gg). Sirven para salir del paso, pero son scraping y dependen de ellos.
3. **Addon local** que vuelque `GetInventoryItemLink` de los 19 slots a SavedVariables, igual que
   `AuctNamesExport` en la skill `auctionator-data-export`. Cero auth, datos exactos del cliente,
   funciona hoy mismo.

Límite legal a respetar: los términos de Blizzard dicen **no conservar sus datos más de 30 días**.
El equipo del personaje se refresca y no se archiva como histórico; los precios y los datos del
cliente (Everlook/ForeverDB) no tienen esa restricción.

## 14. Estado de ejecución (30-nov, madrugada)

| Fase | Estado | Salida |
|---|---|---|
| 1. Colector AH | ✅ | `scripts/colector.py` → 34.651 variantes, 58.069 mínimos diarios, ETag 304 |
| 2. Datos del cliente | ✅ | `scripts/ingesta.py` → 23.033 objetos, 2.143 recetas, 551 encantamientos |
| 3. BiS + wiki | ✅ | `scripts/bis.py` + `scripts/wiki_gen.py` → 30 specs, 10.067 filas, `wiki/specs/*.md` |
| 4. Ficha de personaje (doble spec) | ✅ | `scripts/personaje.py` → **una captura por spec** (la armería solo publica el equipo de la spec activa y el equipo cambia al cambiar de spec) |
| 5. Derivados + panel HTML oscuro | ✅ | `scripts/analisis.py` → `data/analisis.json`; `scripts/panel.py` → `panel/panel.html`. Cestas por raid en `config/cesta_raids.json`; liquidez (ventas/día) desde Everlook `/sales` |
| 6. Cron | pendiente | decidir tarea programada local o GitHub Actions |

Para retomar:

```bash
# en el juego: ponte la spec, sal al menú de personajes, espera un minuto
python scripts/personaje.py --nombre "Vizcoché Ojosdeweber" --captura --spec feral-tank-druid
python scripts/colector.py --casa EU-B111-Alliance
python scripts/ingesta.py --local
python scripts/bis.py
python scripts/wiki_gen.py
python scripts/personaje.py --nombre "Vizcoché Ojosdeweber"
```

Datos: `data/mercado.db` (24 MB) y crudos en `data/raw/` (67 MB). Todo regenerable.

## 15. Ejecución en GitHub Actions (1-dic-2026)

El proyecto ya no depende del PC: el repo `github.com/Vizcoche/wow-forever-mercado`
(privado) tiene el workflow `.github/workflows/actualizar.yml`.

| | |
|---|---|
| Disparo | cron `10 5 * * *` (06:10 Madrid) + ejecución manual |
| Duración | ~2 min (colector, ingesta 67 MB, BiS, wiki, análisis, panel) |
| Salida | artefacto `panel-mercado` (panel.html, 90 días) + resumen en la ejecución |
| Prueba | run 46535155488 en verde; panel con escaneo 30-11 22:23 UTC y 141 filas |

Por qué diario y no cada hora: el histórico horario vive en Everlook y se puede
pedir por objeto (`?range=all`), así que el cron no archiva nada que se pierda.
Un cron horario en Actions solo añadiría ejecuciones y commits sin datos nuevos.

Lo que **no** entra en el repo: `data/` (base y crudos), `panel/` y
`wiki/personajes/` — el `.gitignore` los excluye, y la ficha del personaje no se
publica nunca.

**Publicación web (hecha).** El repo pasó a público y el panel está en:

```
https://vizcoche.github.io/wow-forever-mercado/
```

Verificado: HTTP 200, 43 KB, 141 filas, escaneo 30-11 22:23 UTC. El workflow lo
publica en cada ejecución (job `publicar`, `actions/deploy-pages`).
GitHub Pages rechaza un repo privado con plan Free (HTTP 422), de ahí el cambio
de visibilidad. No hay nada personal en el repo: `data/`, `panel/` y
`wiki/personajes/` están en `.gitignore`.
