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

1. **Ficha para toda la guild — DECIDIDO: opción B (Cloudflare Worker).** El usuario la eligió el
   1-dic: quiere que cualquiera de la guild consulte su personaje en vivo, no solo una lista cerrada.
   Plan detallado en la sección 8.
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

## 8. Plan Cloudflare (siguiente sesión, decidido)

Objetivo: que **cualquier miembro de la guild** abra una página, escriba su nombre y apellido y vea su
equipo contra la lista BiS de la spec que elija. Sin guardar histórico de nadie.

**Modelo de uso (confirmado por el usuario)**

1. Buscas por **nombre y apellido**, sin registro ni nada guardado.
2. El **selector de spec de arriba** decide contra qué lista BiS se contrasta; no cambia el equipo
   mostrado, porque la armería solo tiene una foto: la de la spec que llevabas puesta al desconectar.
3. Para ver el equipo de tanque: te lo pones en el juego, **desconectas** y recargas la búsqueda.
   El selector sigue en *Feral tanque* y los puestos se recalculan contra esa lista.

Ventaja: cero almacenamiento, cero datos que envejecen, cero mantenimiento de fichas ajenas.
Consecuencia a decir en la página: si buscas con el equipo de dps y eliges *tanque*, verás tus piezas
marcadas como "fuera" — es correcto y además te dice qué te falta.

Detalle técnico que no se puede olvidar: el Worker debe pedir siempre con **`&refresh=1`**, porque
foreverspec cachea 10 minutos y devuelve el equipo viejo; y el perfil de Blizzard tarda un par de
minutos en regenerarse tras desconectar. La caché del Worker se queda en 60 s.

**Reparto de trabajo**

- El usuario (3 minutos): crear cuenta en `dash.cloudflare.com` (correo y contraseña, sin tarjeta para
  el plan gratis de Workers) y **aprobar el login** cuando el agente lance `wrangler login`.
- El agente: instalar `wrangler`, escribir y desplegar el Worker, conectarlo a la página y probarlo.

**Entorno verificado**: Node v24.19.0, npm 11.17.0 y npx disponibles en el PATH.

**Arquitectura**

```
navegador  →  https://<worker>.workers.dev/pj?nombre=<slug>&locale=es
                 └─ Worker: fetch a foreverspec.com (sin problema de CORS desde el servidor)
                    + Cache API 60 s + `Access-Control-Allow-Origin: *`
             ←  JSON de la armería intacto
página estática (Pages) → lee ese JSON y pinta el muñeco con las listas BiS publicadas
```

**Piezas a crear**

1. `worker/wrangler.toml` + `worker/index.js`: proxy con lista blanca de host, caché de 60 s, CORS
   abierto solo para `vizcoche.github.io`, y rechazo de cualquier ruta que no sea `/pj`.
2. Exportar desde el workflow lo que la página necesita para pintar sin base de datos:
   `web/bis.json` (30 specs, orden de slots) y `web/precios.json` (último mínimo por objeto).
   Se generan con un script nuevo a partir de `bis`/`bis_item` y de `precio_ultimo`.
3. `web/buscar.html`: buscador nombre+apellido, selector de spec (30), muñeco reutilizando el CSS y el
   JS de `ficha_visual.py` (mismo lenguaje visual), aviso de que el equipo mostrado es el de la spec
   activa al desconectar.
4. Enlace desde el panel y desde `ficha.html`; `noindex` en todas las páginas de personajes.

**Reglas que no se rompen**

- No se guarda nada de nadie: la página es efímera y el Worker solo cachea 60 s.
- Atribución visible a Blizzard y a Everlook.
- Si el Worker cae, la página debe decirlo y no inventar datos; la ficha propia (`ficha.html`) sigue
  funcionando porque se genera en CI.

**Criterio de aceptación**

Desde el móvil, en la URL pública, buscar `vizcoché ojosdeweber`, cambiar entre *Feral tanque* y
*Feral dps*, ver el muñeco con iconos, tooltips en castellano y el puesto BiS de cada pieza.
