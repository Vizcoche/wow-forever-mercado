#!/usr/bin/env python3
"""Ficha visual tipo armería: muñeco en el centro, slots alrededor, tooltip y BiS por slot.

Lee config/personajes.json (lo escribe personaje.py al capturar), y escribe un HTML
autocontenido: iconos y render del personaje en base64, sin CDN ni servidor.

Uso:
    python ficha_visual.py [--salida RUTA]
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import unicodedata
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
DATOS = RAIZ / "config" / "personajes.json"
CACHE_ITEM = RAIZ / "data" / "raw" / "items_json"
CACHE_IMG = RAIZ / "data" / "raw" / "imagenes"
SALIDA = RAIZ / "wiki" / "personajes"
CASA = "EU-B111-Alliance"
UA = "Mozilla/5.0 (WoWForeverMercado/0.1; uso personal)"

IZQUIERDA = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands"]
DERECHA = ["waist", "legs", "feet", "finger 1", "finger 2", "trinket 1", "trinket 2"]
ARRIBA = ["weapon", "off hand", "ranged"]
TODOS = IZQUIERDA + DERECHA + ARRIBA
SLOT_ES = {"head": "Cabeza", "neck": "Cuello", "shoulder": "Hombros", "back": "Espalda",
           "chest": "Pecho", "wrist": "Muñeca", "hands": "Manos", "waist": "Cintura",
           "legs": "Piernas", "feet": "Pies", "finger 1": "Anillo 1", "finger 2": "Anillo 2",
           "trinket 1": "Abalorio 1", "trinket 2": "Abalorio 2", "weapon": "Arma principal",
           "off hand": "Mano izquierda", "ranged": "A distancia"}
ESPEC = {"feral-tank-druid": "Feral tanque", "feral-dps-druid": "Feral dps",
         "balance-druid": "Equilibrio", "restoration-druid": "Restauración"}
COLOR = {"poor": "#9d9d9d", "common": "#ffffff", "uncommon": "#1eff00", "rare": "#0070dd",
         "epic": "#a335ee", "legendary": "#ff8000", "artifact": "#e6cc80"}


def _cache(url: str, destino: Path) -> bytes:
    destino.parent.mkdir(parents=True, exist_ok=True)
    if not destino.exists():
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                destino.write_bytes(r.read())
        except Exception:
            destino.write_bytes(b"")
    return destino.read_bytes()


def detalle(item_id: int) -> dict:
    datos = _cache(f"https://everlookdb.com/item/{item_id}.json",
                   CACHE_ITEM / f"{item_id}.json")
    try:
        return (json.loads(datos) or {}).get("game_client") or {}
    except Exception:
        return {}


def render_uri(spec: str, url: str) -> str:
    """Render del personaje. Si hay Pillow se guarda reducido en config/renderes/,
    así la página pesa ~60 KB por spec en vez de 400."""
    if not url:
        return ""
    carpeta = RAIZ / "config" / "renderes"
    carpeta.mkdir(parents=True, exist_ok=True)
    reducido = carpeta / f"{spec}.jpg"
    local = carpeta / f"{spec}.png"
    if reducido.exists() and (not local.exists() or reducido.stat().st_mtime >= local.stat().st_mtime):
        return "data:image/jpeg;base64," + base64.b64encode(reducido.read_bytes()).decode()
    crudo = local.read_bytes() if local.exists() else _cache(url, CACHE_IMG / f"render-{spec}.png")
    if not crudo:
        return ""
    try:
        from PIL import Image  # opcional: solo hace falta al generar por primera vez
        import io
        im = Image.open(io.BytesIO(crudo)).convert("RGBA")
        ancho, alto = im.size
        destino = 620
        if ancho > destino:
            filtro = getattr(Image, "Resampling", Image).LANCZOS
            im = im.resize((destino, round(alto * destino / ancho)), filtro)
        fondo = Image.new("RGBA", im.size, (0, 0, 0, 0))
        fondo.alpha_composite(im)
        buf = io.BytesIO()
        fondo.convert("RGB").save(buf, "JPEG", quality=86)
        reducido.write_bytes(buf.getvalue())
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return "data:image/png;base64," + base64.b64encode(crudo).decode()


def data_uri(url: str, nombre: str, mime: str) -> str:
    if not url:
        return ""
    datos = _cache(url, CACHE_IMG / nombre)
    if not datos:
        return ""
    return f"data:{mime};base64," + base64.b64encode(datos).decode()


CACHE_ES = RAIZ / "config" / "nombres_es.json"
FUENTES = RAIZ / "config" / "fuentes.json"
SEP = "\x1f"

# Enlaces de la fuente (resueltos por fuentes.py): quest/npc de Wowhead por fuente_tipo/fuente.
def cargar_fuentes() -> dict:
    if FUENTES.exists():
        return json.loads(FUENTES.read_text(encoding="utf-8"))
    return {}

BIND = {"bop": "Se liga al recogerlo", "boe": "Se liga al equiparlo",
        "bou": "Se liga al usarlo"}
STAT_PRI = {"strength": "Fuerza", "agility": "Agilidad", "stamina": "Aguante",
            "intellect": "Intelecto", "spirit": "Espíritu"}
STAT_RES = {"shadow_resistance": "Resistencia a las Sombras",
            "fire_resistance": "Resistencia al Fuego",
            "nature_resistance": "Resistencia a la Naturaleza",
            "frost_resistance": "Resistencia a la Escarcha",
            "arcane_resistance": "Resistencia a lo Arcano",
            "holy_resistance": "Resistencia a lo Sagrado"}
STAT_SEC = {"crit": "Golpe crítico", "hit": "Golpe", "spell_power": "Poder con hechizos",
            "haste": "Celeridad", "attack_power": "Poder de ataque",
            "healing": "Mayor sanación", "spirit": "Espíritu"}
ESPECIAL = {"armor": "Armadura"}

# Traducción de las frases que repite el cliente en inglés (Everlook solo sirve enUS).
FRASES = [("Binds when picked up", "Se liga al recogerlo"),
          ("Binds when equipped", "Se liga al equiparlo"),
          ("Binds when used", "Se liga al usarlo"),
          ("Requires Level", "Requiere nivel"),
          ("Requires ", "Requiere "),
          ("Durability", "Durabilidad"),
          ("Sell Price", "Precio de venta"),
          ("Item Level", "Nivel de objeto"),
          ("Unique", "Único"), ("Unique-Equipped", "Único-equipado"),
          ("Critical Strike", "golpe crítico"), ("Attack Power", "poder de ataque"),
          ("Spell Power", "poder con hechizos"), ("Spell Damage", "daño con hechizos"),
          ("Healing", "sanación"), ("Mana", "maná"), ("Health", "salud"),
          ("Agility", "agilidad"), ("Stamina", "aguante"), ("Intellect", "intelecto"),
          ("Spirit", "espíritu"), ("Strength", "fuerza"), ("Armor", "armadura"),
          ("Damage", "daño"), ("Speed", "velocidad"), ("Hit", "golpe"),
          ("Dodge", "esquiva"), ("Parry", "parada"), ("Block", "bloqueo"),
          ("Defense", "defensa"), ("Resistance", "resistencia"), ("resistances", "resistencias"),
          ("per 5 sec", "cada 5 s"), ("Use:", "Uso:"), ("Equip:", "Equipar:"),
          ("Chance on hit:", "Probabilidad al golpear:"),
          ("Main Hand", "Mano principal"), ("Off Hand", "Mano izquierda"),
          ("Two-Hand", "Dos manos"), ("One-Hand", "Una mano"),
          ("Head", "Cabeza"), ("Neck", "Cuello"), ("Shoulder", "Hombros"),
          ("Chest", "Pecho"), ("Waist", "Cintura"), ("Legs", "Piernas"),
          ("Feet", "Pies"), ("Wrist", "Muñeca"), ("Hands", "Manos"),
          ("Finger", "Dedo"), ("Trinket", "Abalorio"), ("Back", "Espalda"),
          ("Shirt", "Camisa"), ("Tabard", "Tabardo"), ("Held In Off-hand", "Sostenido")]


def traducir(linea: str) -> str:
    salida = linea
    for en, es in FRASES:
        salida = salida.replace(en, es)
    return salida


def nombre_es(item_id: int, por_defecto: str) -> str:
    """Nombre en castellano desde Wowhead (solo el nombre; las características salen
    siempre de los datos de Forever). Cacheado en config/nombres_es.json."""
    cache = json.loads(CACHE_ES.read_text(encoding="utf-8")) if CACHE_ES.exists() else {}
    if str(item_id) in cache:
        return cache[str(item_id)] or por_defecto
    nombre = ""
    try:
        url = f"https://nether.wowhead.com/tooltip/item/{item_id}?dataEnv=1&locale=6"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=25) as r:
            datos = json.loads(r.read())
        nombre = (datos.get("name") or "").strip()
    except Exception:
        nombre = ""
    cache[str(item_id)] = nombre
    CACHE_ES.parent.mkdir(parents=True, exist_ok=True)
    CACHE_ES.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding="utf-8")
    return nombre or por_defecto


def oro(c) -> str:
    if not c:
        return "—"
    if c >= 10000:
        return f"{c/10000:,.0f}".replace(",", ".") + " g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def fuente(it) -> str:
    if not it:
        return "?"
    t = it["fuente_tipo"]
    if t:
        if "Tarnished Undermine Real" in t:
            return "Moneda (Undermine)"
        return {"Crafted": "Crafteable", "Quest": "Quest", "Quest (Alliance)": "Quest (Alianza)",
                "Quest (Horde)": "Quest (Horda)", "Reputation": "Reputación",
                "Vendor": "Vendedor"}.get(t, t)
    return it["fuente"] or "?"


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def stats_lineas(o: dict) -> list[str]:
    """Líneas de características para el tooltip de una opción BiS, desde
    bis_item.stats (incluye el sufijo). En castellano."""
    try:
        st = json.loads(o["stats"]) if o.get("stats") else {}
    except Exception:
        st = {}
    lineas = []
    for k, v in (st.get("special_stats") or {}).items():
        if k in ESPECIAL:
            lineas.append(f"+{v:g} {ESPECIAL[k]}")
    for k, v in (st.get("primary_stats") or {}).items():
        if k in STAT_RES:
            lineas.append(f"+{v:g} {STAT_RES[k]}")
        elif k in STAT_PRI:
            lineas.append(f"+{v:g} {STAT_PRI[k]}")
    for k, v in (st.get("secondary_stats") or {}).items():
        if k in STAT_SEC:
            lineas.append(f"+{v:g} {STAT_SEC[k]}")
    return lineas


def tooltip_item(o: dict, nombre_html: str) -> str:
    """Tooltip (hover) de una fila BiS: nombre coloreado + estadísticas + meta."""
    color = COLOR.get((o["rareza"] or "common").lower(), "#fff")
    cuerpo = "".join(f'<div class="tline">{l}</div>' for l in stats_lineas(o))
    meta = ""
    if o.get("bind"):
        bind = BIND.get(o["bind"], o["bind"])
        meta += f'<div class="tmeta">{html.escape(str(bind))}</div>'
    if o.get("ilvl"):
        meta += f'<div class="tmeta">Nivel de objeto {o["ilvl"]}</div>'
    if o.get("conjunto") and o["conjunto"] not in (None, "", "None"):
        meta += f'<div class="tmeta">Conjunto: {html.escape(str(o["conjunto"]))}</div>'
    return (f'<span class="tip"><span class="tname" style="color:{color}">'
            f'{nombre_html}</span>{cuerpo}{meta}</span>')


def fuente_celda(o: dict, link) -> str:
    """Columna «Dónde»: categoría (dim) + enlace a su sección de Wowhead cuando la hay."""
    cat = o.get("fuente_label") or "?"
    if link and link.get("href"):
        texto = (o.get("fuente") or "").strip() or cat
        return (f'<span class="dim">{html.escape(cat)}</span>'
                f'<a class="dlink" target="_blank" rel="noopener" '
                f'href="{html.escape(link["href"])}">{html.escape(texto)}</a>')
    return f'<span class="dim">{html.escape(cat)}</span>'


CSS = """
:root{--bg:#08090b;--panel:#111418;--panel2:#171c22;--line:#252c36;--ink:#e7eaee;
      --muted:#8b95a3;--dim:#5b6472;--accent:#d7a13b;
      --mono:ui-monospace,"Cascadia Mono","Consolas",monospace}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink)}
body{font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;padding:24px 26px 56px;max-width:1120px;margin:0 auto}
header{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:12px}
h1{font-size:19px;margin:0;font-weight:600;letter-spacing:.01em}
.meta{color:var(--muted);font-size:13px}.meta b{color:var(--ink);font-weight:500}
header .guildlink{margin-left:auto;color:var(--accent);font-size:13px;text-decoration:none;border-bottom:1px dotted var(--accent)}
header .guildlink:hover{text-decoration:underline}
.tabs{display:flex;gap:8px;margin:16px 0 18px;flex-wrap:wrap}
.tab{background:var(--panel);border:1px solid var(--line);color:var(--muted);font:inherit;font-size:14px;
     padding:8px 16px;border-radius:3px;cursor:pointer}
.tab[aria-selected=true]{background:var(--panel2);border-color:var(--accent);color:var(--ink)}
.tab small{color:var(--dim);margin-left:7px;font-size:11.5px}
.doll{display:grid;grid-template-columns:210px 1fr 210px;gap:22px;align-items:start}
@media(max-width:820px){.doll{grid-template-columns:1fr;gap:12px}
  .col{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
  .center{order:-1}}
.col{display:flex;flex-direction:column;gap:8px}
.center{text-align:center;position:relative;padding-top:6px}
.center img.render{max-width:100%;max-height:430px;filter:drop-shadow(0 14px 24px rgba(0,0,0,.65))}
.who{margin-top:6px}
.who .nick{font-size:17px;font-weight:600}
.who .sub{font-size:12px;color:var(--muted)}
.slot{display:flex;gap:10px;align-items:center;background:var(--panel);border:1px solid var(--line);
      border-radius:3px;padding:5px 7px;cursor:pointer;color:inherit;font:inherit;text-align:left;
      min-width:0;position:relative}
.slot:hover{border-color:var(--accent);background:var(--panel2)}
.slot .ico{width:42px;height:42px;border-radius:2px;flex:none;background:#0c0f13;
           border:2px solid #2a323c;overflow:hidden;position:relative}
.slot .ico img{width:100%;height:100%;display:block}
.slot .ico.vacio{border-style:dashed;border-color:#2e3742}
.slot .txt{min-width:0}
.slot .sname{display:block;font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:var(--dim)}
.slot .iname{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
             font-size:12px;line-height:1.22}
.badge{position:absolute;top:-5px;right:-5px;background:var(--accent);color:#101317;font-size:10px;
       font-weight:700;border-radius:8px;padding:0 5px;font-family:var(--mono);line-height:15px}
.weapons{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:16px}
@media(max-width:820px){.weapons{grid-template-columns:1fr}}
.tip{display:none;position:absolute;z-index:30;left:0;top:100%;margin-top:6px;width:330px;
     background:#0d1014;border:1px solid #3a434f;border-radius:3px;padding:10px 12px;
     box-shadow:0 14px 34px rgba(0,0,0,.7);font-size:12.5px;line-height:1.5}
.slot:hover .tip{display:block}
.tip .tname{font-size:13.5px;font-weight:600;margin-bottom:4px}
.tip .tline{color:#c3cbd6}
.detalle{display:none;margin-top:18px}
.detalle.on{display:block}
h2{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:0 0 8px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.06em;
   font-weight:500;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:6px 8px;border-bottom:1px solid #161a20}
tr.mio td{background:#141d18}
.num{font-family:var(--mono);text-align:right;white-space:nowrap}
.dim{color:var(--dim)}
.box{border:1px solid var(--line);background:var(--panel);border-radius:3px;padding:10px 12px}
.ctip{position:relative;display:inline-block;cursor:help}
.ctip:hover>.tip{display:block}
.tip .tmeta{color:#9aa4b0;font-size:11.5px;margin-top:3px;border-top:1px solid #232b35;padding-top:5px}
.donde .dim{display:block;font-size:11.5px;color:var(--dim);margin-bottom:1px}
a.dlink{color:var(--accent);text-decoration:none;border-bottom:1px dotted var(--accent)}
a.dlink:hover{color:#e6bd5c;text-decoration:underline}
footer{margin-top:30px;border-top:1px solid var(--line);padding-top:12px;color:var(--dim);font-size:12px}
"""

JS = """
const tabs=[...document.querySelectorAll('.tab')];
tabs.forEach(t=>t.addEventListener('click',()=>{
  tabs.forEach(x=>x.setAttribute('aria-selected', x===t));
  document.querySelectorAll('.muñeco').forEach(g=>g.style.display=(g.dataset.spec===t.dataset.spec)?'block':'none');
  document.querySelectorAll('.detalle').forEach(d=>d.classList.remove('on'));
}));
document.querySelectorAll('.slot').forEach(s=>s.addEventListener('click',ev=>{
  ev.stopPropagation();
  const spec=s.closest('.muñeco').dataset.spec;
  document.querySelectorAll('.detalle').forEach(d=>d.classList.remove('on'));
  const box=document.getElementById('det-'+spec+'-'+s.dataset.slot.replace(/ /g,'_'));
  if(box){box.classList.add('on'); box.scrollIntoView({block:'nearest',behavior:'smooth'});}
}));
"""


def cargar_datos() -> dict:
    if DATOS.exists():
        return json.loads(DATOS.read_text(encoding="utf-8"))
    raise SystemExit("no hay config/personajes.json: ejecuta personaje.py --exportar")


def precios_y_bis(spec: str) -> tuple[dict, dict]:
    import sqlite3
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    ts = con.execute("SELECT MAX(ts) FROM precio WHERE house=?", (CASA,)).fetchone()[0]
    precios = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM precio WHERE house=? AND ts=? AND low IS NOT NULL GROUP BY item_id",
        (CASA, ts))}
    opciones = {}
    for slot in TODOS:
        filas = []
        for o in con.execute("SELECT item_id, item_nombre FROM bis WHERE slug=? AND tipo='pre-raid'"
                             " AND slot=? ORDER BY orden", (spec, slot)):
            it = con.execute("SELECT fuente_tipo, fuente, rareza, stats, bind, ilvl, conjunto"
                             " FROM bis_item WHERE slug=? AND item_id=?",
                             (spec, o["item_id"])).fetchone()
            fila = {"item_id": o["item_id"], "nombre": o["item_nombre"],
                    "precio": precios.get(o["item_id"]), "rareza": "common"}
            if it:
                fila.update({"fuente_tipo": it["fuente_tipo"], "fuente": it["fuente"],
                             "rareza": it["rareza"] or "common", "stats": it["stats"],
                             "bind": it["bind"], "ilvl": it["ilvl"],
                             "conjunto": it["conjunto"], "fuente_label": fuente(it)})
            else:
                fila["fuente_label"] = "?"
            filas.append(fila)
        opciones[slot] = filas
    return precios, opciones


def tarjeta(slot: str, equipo: dict | None, puesto: int | None, det: dict, extra: str = "") -> str:
    nombre = equipo["nombre"] if equipo else "vacío"
    calidad = (equipo["calidad"] if equipo else "common") or "common"
    color = COLOR.get(calidad.lower(), "#fff")
    icono = ""
    if equipo:
        icono = data_uri(f"https://everlookdb.com/i/{det.get('icon')}.jpg",
                         f"i{det.get('icon')}.jpg", "image/jpeg") if det.get("icon") else ""
    # Prioridad: las líneas que da la armería (castellano y datos de Forever).
    # Si la captura es antigua y no las tiene, se traducen las del cliente.
    lineas = []
    if equipo and equipo.get("lineas"):
        lineas = [str(l[0]) for l in equipo["lineas"] if l and l[0]]
    if not lineas:
        lineas = [traducir(l.strip()) for l in str(det.get("text") or "").split("/") if l.strip()]
    tip = ""
    if equipo and lineas:
        cuerpo = "".join(f'<div class="tline">{html.escape(l)}</div>' for l in lineas[1:])
        tip = (f'<div class="tip"><div class="tname" style="color:{color}">'
               f'{html.escape(nombre)}</div>{cuerpo}</div>')
    badge = f'<span class="badge">#{puesto}</span>' if puesto else ""
    clase_ico = "ico vacio" if not icono else "ico"
    img = f"<img src='{icono}' alt=''>" if icono else ""
    return (f'<button class="slot{extra}" data-slot="{slot}">'
            f'<span class="{clase_ico}" style="border-color:{color}">{img}</span>'
            f'<span class="txt"><span class="sname">{SLOT_ES[slot]}</span>'
            f'<span class="iname" style="color:{color if equipo else "#5b6472"}">{html.escape(nombre)}</span>'
            f'</span>{badge}{tip}</button>')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=None)
    args = ap.parse_args()

    d = cargar_datos()
    pj = d["pj"]
    equipos = {s["spec"]: {e["slot"]: e for e in s["equipo"]} for s in d["specs"]}
    fuentes = cargar_fuentes()

    tabs, bloques, detalles = [], [], []
    for i, s in enumerate(d["specs"]):
        spec = s["spec"]
        eq = equipos[spec]
        titulo_spec = ESPEC.get(spec, spec)
        tabs.append(f'<button class="tab" role="tab" aria-selected="{"true" if i == 0 else "false"}" '
                    f'data-spec="{spec}">{titulo_spec}'
                    f'<small>{__import__("time").strftime("%d-%m %H:%M", __import__("time").localtime(s["ts"]))}</small>'
                    f'</button>')

        render = render_uri(spec, (s.get("media") or {}).get("main", ""))
        imagen = f'<img class="render" src="{render}" alt="render del personaje">' if render else ""

        _, opciones = precios_y_bis(spec)

        def bloque_slots(slots):
            salida = []
            for slot in slots:
                e = eq.get(slot)
                ids = [o["item_id"] for o in opciones.get(slot, [])]
                puesto = ids.index(e["item_id"]) + 1 if e and e["item_id"] in ids else None
                det = detalle(e["item_id"]) if e else {}
                salida.append(tarjeta(slot, e, puesto, det))
            return "".join(salida)

        bloques.append(f"""<div class="muñeco" data-spec="{spec}"
            style="display:{'block' if i == 0 else 'none'}">
          <div class="doll">
            <div class="col">{bloque_slots(IZQUIERDA)}</div>
            <div class="center">{imagen}
              <div class="who"><div class="nick">{html.escape(pj.replace('-', ' ').title())}</div>
              <div class="sub">nivel {s['nivel']} · {html.escape(str(s['clase']))} ·
                {html.escape(str(s['hermandad'] or '—'))}</div></div>
            </div>
            <div class="col">{bloque_slots(DERECHA)}</div>
          </div>
          <div class="weapons">{bloque_slots(ARRIBA)}</div>
        </div>""")

        for slot in TODOS:
            filas = []
            for n, o in enumerate(opciones.get(slot, []), start=1):
                e = eq.get(slot)
                mio = ' class="mio"' if e and e["item_id"] == o["item_id"] else ""
                color = COLOR.get((o["rareza"] or "common").lower(), "#fff")
                nombre = html.escape(nombre_es(o["item_id"], o["nombre"] or ""))
                tip_item = tooltip_item(o, nombre) if o.get("stats") else ""
                link = fuentes.get(f"{o.get('fuente_tipo') or ''}{SEP}{o.get('fuente') or ''}")
                filas.append(f'<tr{mio}><td class="num dim">{n}</td>'
                             f'<td><span class="ctip" style="color:{color}">{nombre}{tip_item}</span></td>'
                             f'<td class="donde">{fuente_celda(o, link)}</td>'
                             f'<td class="num dim">{oro(o["precio"])}</td></tr>')
            detalles.append(
                f'<div class="detalle box" id="det-{spec}-{slot.replace(" ", "_")}">'
                f'<h2>{SLOT_ES[slot]} · {titulo_spec}</h2>'
                f'<table><thead><tr><th class="num">#</th><th>Objeto</th><th>Dónde</th>'
                f'<th class="num">Precio</th></tr></thead><tbody>{"".join(filas)}</tbody></table></div>')

    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(pj.replace('-', ' ').title())} · WoW Forever</title>
<style>{CSS}</style></head><body>
<header>
  <h1>{html.escape(pj.replace('-', ' ').title())}</h1>
  <div class="meta">nivel <b>{d['specs'][0]['nivel']}</b> · {html.escape(str(d['specs'][0]['clase']))}
    · {html.escape(str(d['specs'][0]['reglas']))} · hermandad
    <b>{html.escape(str(d['specs'][0]['hermandad'] or '—'))}</b></div>
  <a class="guildlink" href="web/buscar.html">Personaje de la guild →</a>
</header>
<div class="tabs" role="tablist">{''.join(tabs)}</div>
{''.join(bloques)}
<p class="meta" style="margin-top:16px">Pulsa un objeto para ver todas las opciones BiS de ese slot y
dónde se consiguen. El número de la esquina es el puesto de lo que llevas en la lista de esa spec.</p>
{''.join(detalles)}
<footer>Capturas guardadas por spec: la armería solo publica el equipo de la spec activa y el equipo
cambia al cambiarla. Iconos, render y textos: cliente y Blizzard, vía Everlook. Precios: mínimo listado
en {CASA}.</footer>
<script>{JS}</script></body></html>"""

    destino = Path(args.salida) if args.salida else SALIDA / f"{sin_acentos(pj)}.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina, encoding="utf-8")
    print(f"{destino}  ({len(pagina)/1024:.0f} KB, {len(d['specs'])} specs)")


if __name__ == "__main__":
    main()
