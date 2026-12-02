# ESTADO DEL PROYECTO — leer esto primero si retomas en otra sesión

Última actualización: 1-dic-2026, por la noche.

Proyecto: seguimiento de mercado de **WoW Forever** (EU · Alianza · reino Normal, casa `111` /
`EU-B111-Alliance`) más una **ficha visual del personaje** tipo armería. Todo en castellano.

---

## 1. Dónde está cada cosa

| Qué | Dónde |
|---|---|
| Carpeta local | `F:\Escritorio\Proyectos\WoW-Forever-Mercado` |
| Repo (público) | `github.com/Vizcoche/wow-forever-mercado` |
| Panel de mercado | https://vizcoche.github.io/wow-forever-mercado/ |
| Ficha del personaje | https://vizcoche.github.io/wow-forever-mercado/ficha.html |
| Página de la guild | https://vizcoche.github.io/wow-forever-mercado/web/buscar.html |
| Worker armería (guild) | https://wowforever-armory.wowmercado.workers.dev/pj?nombre=<slug> |
| Alertas | Issues del repo (una por día si hay movimientos) |
| Base de datos | `data/mercado.db` (no versionada, se regenera) |
| Crudos | `data/raw/` (items.json, spells.json, bis/, iconos/, items_json/) |

Documentación previa: `RESUMEN.md` (decisiones y fases), `docs/01-fuentes-y-metodos.md`
(informe de fuentes con mediciones), `README.md` (uso).

## 2. Scripts (todos stdlib salvo Pillow opcional)

| Script | Qué hace | Cuándo |
|---|---|---|
| `scripts/colector.py` | Baja el `/compact` de una casa (3,4 MB) con ETag → tablas `precio`, `dia`, `casa` | diario en Actions |
| `scripts/ingesta.py` | 23.033 objetos, 2.143 recetas con CD, 551 encantamientos, tabla `creador` | diario |
| `scripts/bis.py` | 30 specs de wowtbc.gg → `bis`, `bis_item`, `bis_cap`, `bis_encant` | diario (cachea en `data/raw/bis/`) |
| `scripts/fuentes.py` | fuente de cada BiS → enlace Wowhead (quest/npc) en `config/fuentes.json` | diario |
| `scripts/wiki_gen.py` | 30 páginas markdown en `wiki/specs/` | diario |
| `scripts/analisis.py` | márgenes con CD y coste de cadena, cestas por raid, seguimiento, movers → `data/analisis.json` | diario |
| `scripts/panel.py` | panel HTML oscuro autocontenido | diario |
| `scripts/exportar_web.py` | `web/bis.json` (30 specs) + `web/precios.json` para la página de la guild | diario |
| `scripts/alertas.py` | reglas de subida/bajada → `alertas.md` + issue | diario |
| `scripts/personaje.py` | captura equipo por spec, compara con BiS, exporta `config/personajes.json` | manual |
| `scripts/ficha_visual.py` | ficha tipo armería (HTML autocontenido con iconos y render) | manual + diario |
| `Ficha.bat`, `Guardar-tanque.bat`, `Guardar-dps.bat` | atajos de escritorio para el usuario | manual |

Workflow: `.github/workflows/actualizar.yml` — cron `10 5 * * *` (06:10 Madrid) + `workflow_dispatch`.
Corre todo, publica panel y ficha en Pages, sube artefacto y abre issue de alertas.

## 3. Hechos verificados que hay que recordar

- **Casas**: ruleset 1 PvP (110), 2 Normal (111), 3 RP (119), 15 RP-PvP (123); neutrales 116/117/121/125.
  El personaje del usuario es de la **111**.
- **Everlook** `/api/v1/auctions/house/<key>/compact` = tabla completa + 30 días de mínimos diarios.
  `/sales?limit=2000` = unidades vendidas/día estimadas (Everlook las marca como *rough*).
  Iconos en `https://everlookdb.com/i/<iconId>.jpg`. Los JSON de objeto **solo existen en inglés**.
- **Armería**: `https://foreverspec.com/api/armory/eu/<nombre-apellido>?locale=es&refresh=1`.
  Sin `&refresh=1` devuelve una copia cacheada de 10 min y **el equipo viejo**. La tilde importa
  (`vizcoché-ojosdeweber`); sin ella da 404.
- **La armería solo publica el equipo de la spec activa**: hace falta una captura por spec.
  Sus `lines` traen el tooltip **en castellano y con las estadísticas del sufijo** (los verdes
  completos). El catálogo del cliente no las tiene: solo el objeto base.
- **CORS**: la armería **no** se puede leer desde el navegador. `GET` sin `Access-Control-Allow-Origin`,
  preflight `OPTIONS` = 405 con `*`, y desde la web publicada `fetch` da `Failed to fetch`. Una página
  estática no puede consultarla; solo Python (script/CI) o un proxy.
- **BiS (wowtbc.gg)**: Gatsby → `page-data.json` por spec, ~600 KB, 30 specs. Los IDs coinciden con
  Everlook. `discovered: false` = objeto aún no visto en el servidor.
- **Nombres en castellano**: 125 de 227 traducidos vía Wowhead (`locale=6`, cache en
  `config/nombres_es.json`). El resto son objetos exclusivos de Forever (`250xxx`, `272xxx`) que no
  existen en ninguna base en español: se quedan en inglés a propósito.
- **Cooldowns**: Mooncloth 95 h, Arcanite/Legionite 47 h, esencias 23 h, **Salero (ítem de ingeniería,
  skill 250, 3 g) 71 h** para refinar sal. El CD se hereda hacia arriba: Cured Rugged Hide no tiene CD
  propio pero usa sal refinada. Herrería no tiene CDs propios; hereda el de Arcanite.
- **Cantidades por tanda** (no confundir con el coste por unidad): 1 Sal de roca profunda → 1 Sal de
  roca refinada (3,2 s → 38,5 g en la AH); 1 Sal refinada + 1 Pellejo curtido → **2 Piel tupida
  curtida** (`receta.cantidad = 2`), así que el ciclo de 71 h da 2 curtidas, no 1. Leer siempre
  `receta.cantidad` / `creador.cantidad` antes de calcular margen.
- **Autoridad Comercial de Azeroth (ACA)**: facción solo Alianza, campamento en Three Corners
  (Redridge). Las **cajas** (`Waylaid Crate: <tramo> <tipo>`, ids 248682-248713) se rellenan con un
  lote de materias primas — de peletería solo cueros y pellejos curtidos — y se entregan a Marcy Baker
  por **Favores de Mercader** (≈10/20/30/40 por aprendiz/journeyman/expert/artesano); **solo la
  primera caja da reputación** (2.000). La reputación sale de las **libranzas** (`Craftsman's Writ`,
  ids 264xxx, comerciables): 75 rep journeyman, 125 expert, 200 artesano + 30 s / 50-85 s / 1,44 g.
  Los objetos `Waylaid Supplies: <objeto fabricado>` (ids 21xxxx, p. ej. «Rugged Armor Kits») son
  **restos de Season of Discovery que Forever no usa** (ForeverDB los marca *Speculation*): no sirven
  para nada y no hay que contarlos como demanda.
- **Reglas de márgenes**: excluir `categoria='Projectile'` (munición por montones), beneficio mínimo
  1 plata, una fila por producto, y ordenar por **oro/día = beneficio × min(demanda, producción)**.
  El coste se calcula "fabricando tú lo fabricable" (coste de cadena) y se compara con comprarlo.

## 4. Estado de la ficha del personaje

- Personaje: **Vizcoché Ojosdeweber** (`vizcoché-ojosdeweber`), nivel 60, druida, Alianza, guild
  *Wind Fury*. Peletería 280, Desuello 300.
- Guardadas dos capturas: **feral dps** (con líneas de tooltip) y **feral tanque** (captura antigua,
  **sin líneas** → sus tooltips usan traducción aproximada y los verdes salen incompletos).
  Pendiente: `Guardar-tanque.bat` estando en tanque y fuera del juego.
- `config/personajes.json` es la fuente de la web; `config/renderes/<spec>.jpg` son los renders
  reducidos con Pillow (los PNG no se versionan).
- La ficha (`ficha.html`) enlaza la columna **«Dónde»** de cada opción BiS a su sección de Wowhead
  (quest/jefe/mazmorra) y muestra el **tooltip de características** de cada opción al pasar el ratón
  (desde `bis_item.stats`, en castellano). Lo hacen `fuentes.py` (`config/fuentes.json`) + `ficha_visual.py`.

## 5. Decisiones abiertas

1. **Ficha para toda la guild — HECHO y operativa (1-dic, noche).** Plan decidido (opción B,
   Cloudflare Worker) y ejecutado: Worker + `web/buscar.html` en producción. Resumen en la sección 8.
2. **Validar la cesta de Hyjal** cuando la raid abra el 9-dic.
3. **Cliente OAuth de Blizzard** cuando llegue el móvil nuevo (sábado 5-dic): da fuente propia,
   nombres en castellano también para objetos custom y fin del "todo depende de Everlook".

## 6. Convenciones con este usuario

- Responder en **castellano**, directo, sin relleno. Rutas `F:/Escritorio/...`.
- **No construir hasta que diga que sí**; cuando pide análisis, entregar tabla/medición y siguiente paso.
- Confirmar antes de borrar o gastar. Evidencia visible (captura, run en verde, URL) antes de dar por hecho.
- Cuando algo falla, decirlo tal cual y con la alternativa.

## 7. Comandos de emergencia

```bash
cd F:/Escritorio/Proyectos/WoW-Forever-Mercado
python scripts/colector.py --casa EU-B111-Alliance
python scripts/ingesta.py --local
python scripts/bis.py
python scripts/analisis.py && python scripts/panel.py
python scripts/personaje.py --captura --spec feral-tank-druid --sin-cache --refrescar
python scripts/personaje.py --exportar && python scripts/ficha_visual.py
gh workflow run actualizar.yml
```

Skill relacionada con todo esto: **`wow-forever-market-data`** (fuentes, límites medidos, trampas).

## 8. Página de la guild — HECHO y operativa (1-dic, noche)

**En producción** (cuenta Cloudflare registrada con Google, plan gratis, sin tarjeta):

- Worker: `https://wowforever-armory.wowmercado.workers.dev/pj?nombre=<slug>`
- Página: https://vizcoche.github.io/wow-forever-mercado/web/buscar.html (enlaces desde panel y ficha.html)

**Modelo de uso:** búsqueda por nombre y apellido sin registro; el selector de spec se **restringe a la
clase del personaje** buscado; decides contra qué lista BiS contrastas y no cambia el equipo mostrado
(la armería solo tiene la foto de la spec activa al desconectar). Nada se guarda; `noindex`.

**Mantenimiento (clave)**
- El Worker pide SIEMPRE `&refresh=1` (foreverspec cachea 10 min y devuelve el equipo viejo). Caché
  Worker 60 s. CORS abierto solo para `vizcoche.github.io`; rechaza todo lo que no sea `/pj`.
- Spec por defecto se deduce con **«la lista BiS con más piezas equipadas»** (multiclase, sin mapa de
  nombres de árboles en español). Anillos/abalorios **cuentan igual en hueco 1 y 2** (unión de la
  familia): las listas `trinket 1` y `trinket 2` son distintas (ej. *Ojo de la bestia* es el #1 de
  `trinket 2`). Bug típico: marcar «fuera» algo válido por mirar solo el hueco de esa lista.
- Despliegue: `cd worker && npx wrangler deploy` (replica con `npx --yes wrangler@latest`). Cuenta:
  `dr.pelotagorda@gmail.com` · ID `03107600f5503013d2e0e7757f8948f9` · subdominio `wowmercado.workers.dev`
  ya registrado. Skill **`cloudflare-workers`**: flujo de login sin autoabrir navegador, registro del
  subdominio, propagación TLS tras crearlo y el bug del `Response`→1101 en la caché.
- La web **no depende de la BD local ni de git**: todo lo genera CI en cada run (`data/` está
  gitignored). La BD local solo sirve para previsualizar/desarrollar (`Ficha.bat`, probar scripts).

**Lo pendiente NO es de la guild:** validar la cesta de Hyjal (raid abre el 9-dic) y el cliente OAuth
de Blizzard (móvil nuevo el sábado 5-dic).
