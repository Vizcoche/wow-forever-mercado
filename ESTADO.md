# ESTADO DEL PROYECTO — leer esto primero si retomas en otra sesión

Última actualización: 1-dic-2026, madrugada.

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
| `scripts/wiki_gen.py` | 30 páginas markdown en `wiki/specs/` | diario |
| `scripts/analisis.py` | márgenes con CD y coste de cadena, cestas por raid, seguimiento, movers → `data/analisis.json` | diario |
| `scripts/panel.py` | panel HTML oscuro autocontenido | diario |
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

## 5. Decisiones abiertas

1. **Ficha para 4-6 miembros de la guild.** El usuario quiere: no guardar histórico, contrastar el
   equipo puesto con un **selector de spec**. Dos caminos:
   - **A (recomendada)**: `config/roster.json` con los nombres → el workflow genera una página por
     persona y un índice con buscador. Sin infraestructura nueva, sin CORS, actualización diaria.
   - **B**: proxy en Cloudflare Workers (free) para consulta en vivo de cualquier nombre. Requiere
     cuenta de Cloudflare del usuario (3 min suyos: crear cuenta y aprobar el login); el despliegue lo
     haría el agente.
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
