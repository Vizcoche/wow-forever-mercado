#!/usr/bin/env python3
"""Ficha visual tipo armería: rejilla de iconos por spec, tooltip y lista de BiS por slot.

Lee las capturas guardadas en la base (pj_meta, pj_equipo) y las listas BiS, y escribe
un HTML autocontenido: iconos incrustados en base64, sin CDN, sin servidor.

Uso:
    python ficha_visual.py            # todas las fichas guardadas
"""
from __future__ import annotations

import base64
import html
import json
import sqlite3
import time
import unicodedata
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DB = RAIZ / "data" / "mercado.db"
CACHE_ITEM = RAIZ / "data" / "raw" / "items_json"
CACHE_ICONO = RAIZ / "data" / "raw" / "iconos"
SALIDA = RAIZ / "wiki" / "personajes"
CASA = "EU-B111-Alliance"
UA = "Mozilla/5.0 (WoWForeverMercado/0.1; uso personal)"

SLOTS = ["head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist",
         "legs", "feet", "finger 1", "finger 2", "trinket 1", "trinket 2",
         "weapon", "off hand", "ranged"]
SLOT_ES = {"head": "Cabeza", "neck": "Cuello", "shoulder": "Hombros", "back": "Espalda",
           "chest": "Pecho", "wrist": "Muñeca", "hands": "Manos", "waist": "Cintura",
           "legs": "Piernas", "feet": "Pies", "finger 1": "Anillo 1", "finger 2": "Anillo 2",
           "trinket 1": "Abalorio 1", "trinket 2": "Abalorio 2", "weapon": "Arma",
           "off hand": "Mano izquierda", "ranged": "A distancia"}
ESPEC = {"feral-tank-druid": "Feral tanque", "feral-dps-druid": "Feral dps",
         "balance-druid": "Equilibrio", "restoration-druid": "Restauración"}
COLOR = {"poor": "#9d9d9d", "common": "#ffffff", "uncommon": "#1eff00", "rare": "#0070dd",
         "epic": "#a335ee", "legendary": "#ff8000", "artifact": "#e6cc80"}


def _txt(v) -> str:
    if isinstance(v, list):
        return ", ".join(str(x) for x in v)
    return "" if v is None else str(v)


def detalle(item_id: int) -> dict:
    """Ficha del objeto desde Everlook, cacheada en disco."""
    CACHE_ITEM.mkdir(parents=True, exist_ok=True)
    ruta = CACHE_ITEM / f"{item_id}.json"
    if not ruta.exists():
        url = f"https://everlookdb.com/item/{item_id}.json"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                ruta.write_bytes(r.read())
        except Exception:
            ruta.write_text("{}", encoding="utf-8")
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return d.get("game_client") or {}


def icono(icon_id: int | None) -> str:
    """Icono en base64 para que la página funcione sin conexión."""
    if not icon_id:
        return ""
    CACHE_ICONO.mkdir(parents=True, exist_ok=True)
    ruta = CACHE_ICONO / f"{icon_id}.jpg"
    if not ruta.exists():
        url = f"https://everlookdb.com/i/{icon_id}.jpg"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                ruta.write_bytes(r.read())
        except Exception:
            return ""
    return "data:image/jpeg;base64," + base64.b64encode(ruta.read_bytes()).decode()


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


CSS = """
:root{--bg:#0b0d10;--panel:#12151a;--panel2:#171b21;--line:#232a33;--ink:#e7eaee;
      --muted:#8b95a3;--dim:#5b6472;--up:#4cc38a;--accent:#d7a13b;
      --mono:ui-monospace,"Cascadia Mono","Consolas",monospace}
*{box-sizing:border-box}
html,body{margin:0;background:var(--bg);color:var(--ink)}
body{font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;padding:28px 32px 60px;max-width:980px}
header{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;border-bottom:1px solid var(--line);padding-bottom:12px}
h1{font-size:20px;margin:0;font-weight:600}
.meta{color:var(--muted);font-size:13px}
.meta b{color:var(--ink);font-weight:500}
.tabs{display:flex;gap:8px;margin:18px 0 14px}
.tab{background:var(--panel);border:1px solid var(--line);color:var(--muted);font:inherit;font-size:14px;
     padding:8px 16px;border-radius:4px;cursor:pointer}
.tab[aria-selected=true]{background:var(--panel2);border-color:var(--accent);color:var(--ink)}
.tab small{color:var(--dim);margin-left:6px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px}
.slot{position:relative;min-width:0;background:var(--panel);border:1px solid var(--line);border-radius:4px;
      padding:8px;display:flex;gap:10px;align-items:center;cursor:pointer;text-align:left;
      color:inherit;font:inherit;min-height:72px}
.slot:hover{border-color:var(--accent);background:var(--panel2)}
.slot img{width:46px;height:46px;border-radius:3px;border:1px solid #2a323c;flex:none}
.slot .txt{min-width:0}
.slot .sname{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--dim)}
.slot .iname{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;
            font-size:12.5px;line-height:1.25}
.badge{position:absolute;top:5px;left:46px;background:var(--accent);color:#101317;font-size:10.5px;
       font-weight:700;border-radius:9px;padding:1px 6px;font-family:var(--mono)}
.badge.no{background:#39414d;color:#c9d1db}
.tip{display:none;position:absolute;z-index:20;left:0;top:100%;margin-top:6px;width:320px;
     background:#0d1014;border:1px solid #3a434f;border-radius:4px;padding:10px 12px;
     box-shadow:0 12px 30px rgba(0,0,0,.6);font-size:12.5px;line-height:1.5}
.slot:hover .tip{display:block}
.tip .tname{font-size:13.5px;font-weight:600;margin-bottom:4px}
.tip .tline{color:#c3cbd6}
.tip .thead{color:var(--dim);font-size:11px;text-transform:uppercase;letter-spacing:.05em;margin-top:6px}
.detalle{display:none}
.detalle.on{display:block}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);margin:30px 0 10px}
table{width:100%;border-collapse:collapse;font-size:13.5px}
th{text-align:left;color:var(--muted);font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;
   font-weight:500;padding:6px 8px;border-bottom:1px solid var(--line)}
td{padding:6px 8px;border-bottom:1px solid #171b21}
tr.mio td{background:#151d18}
.num{font-family:var(--mono);text-align:right;white-space:nowrap}
.dim{color:var(--dim)}
.panelbox{border:1px solid var(--line);background:var(--panel);border-radius:4px;padding:4px 6px}
footer{margin-top:34px;border-top:1px solid var(--line);padding-top:12px;color:var(--dim);font-size:12px}
"""

JS = """
const tabs=[...document.querySelectorAll('.tab')];
const grids=[...document.querySelectorAll('.grid[data-spec]')];
tabs.forEach(t=>t.addEventListener('click',()=>{
  tabs.forEach(x=>x.setAttribute('aria-selected', x===t));
  grids.forEach(g=>g.style.display = (g.dataset.spec===t.dataset.spec)?'grid':'none');
  document.querySelectorAll('.detalle').forEach(d=>d.classList.remove('on'));
}));
document.querySelectorAll('.slot').forEach(s=>s.addEventListener('click',ev=>{
  ev.stopPropagation();
  const spec=s.closest('.grid').dataset.spec;
  document.querySelectorAll('.detalle').forEach(d=>d.classList.remove('on'));
  const box=document.getElementById('det-'+spec+'-'+s.dataset.slot.replace(/ /g,'_'));
  if(box){box.classList.add('on'); box.scrollIntoView({block:'nearest',behavior:'smooth'});}
}));
"""


def main() -> None:
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    SALIDA.mkdir(parents=True, exist_ok=True)

    ts = con.execute("SELECT MAX(ts) FROM precio WHERE house=?", (CASA,)).fetchone()[0]
    precios = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM precio WHERE house=? AND ts=? AND low IS NOT NULL"
        " GROUP BY item_id", (CASA, ts))}
    hist = {r[0]: r[1] for r in con.execute(
        "SELECT item_id, MIN(low) FROM dia WHERE house=? AND low IS NOT NULL AND day >="
        " (SELECT MAX(day) FROM dia WHERE house=?) - 7 GROUP BY item_id", (CASA, CASA))}

    for pj in sorted({r["pj"] for r in con.execute("SELECT pj FROM pj_meta")}):
        metas = con.execute("SELECT * FROM pj_meta WHERE pj=? ORDER BY spec", (pj,)).fetchall()
        if not metas:
            continue
        equipos = {m["spec"]: {r["slot"]: r for r in con.execute(
            "SELECT * FROM pj_equipo WHERE pj=? AND spec=?", (pj, m["spec"]))} for m in metas}

        tabs, grids, detalles = [], [], []
        for i, m in enumerate(metas):
            spec = m["spec"]
            eq = equipos[spec]
            activo = "true" if i == 0 else "false"
            tabs.append(f'<button class="tab" role="tab" aria-selected="{activo}" data-spec="{spec}">'
                        f'{ESPEC.get(spec, spec)}<small>{time.strftime("%d-%m %H:%M", time.localtime(m["ts"]))}</small>'
                        f'</button>')
            celdas = []
            for slot in SLOTS:
                fila = eq.get(slot)
                opciones = con.execute(
                    "SELECT item_id, item_nombre FROM bis WHERE slug=? AND tipo='pre-raid'"
                    " AND slot=? ORDER BY orden", (spec, slot)).fetchall()
                ids = [o["item_id"] for o in opciones]
                puesto = None
                if fila and fila["item_id"] in ids:
                    puesto = ids.index(fila["item_id"]) + 1
                if fila:
                    det = detalle(fila["item_id"])
                    img = icono(det.get("icon"))
                    color = COLOR.get((fila["calidad"] or "").lower(), "#fff")
                    lineas = [l.strip() for l in _txt(det.get("text")).split("/") if l.strip()]
                    cuerpo = "".join(f'<div class="tline">{html.escape(l)}</div>' for l in lineas[1:])
                    tip = (f'<div class="tip"><div class="tname" style="color:{color}">'
                           f'{html.escape(fila["nombre"])}</div>{cuerpo}</div>')
                    badge = f'<span class="badge">#{puesto}</span>' if puesto else ''
                    img_html = f'<img src="{img}" alt="">' if img else ""
                    celdas.append(
                        f'<button class="slot" data-slot="{slot}">{img_html}'
                        f'<span class="txt"><span class="sname">{SLOT_ES[slot]}</span>'
                        f'<span class="iname" style="color:{color}">{html.escape(fila["nombre"])}</span>'
                        f'</span>{badge}{tip}</button>')
                else:
                    celdas.append(
                        f'<button class="slot" data-slot="{slot}">'
                        f'<span class="txt"><span class="sname">{SLOT_ES[slot]}</span>'
                        f'<span class="iname dim">vacío</span></span></button>')

                # panel de opciones BiS para ese slot
                filas_bis = []
                for n, o in enumerate(opciones, start=1):
                    it = con.execute("SELECT * FROM bis_item WHERE slug=? AND item_id=?",
                                     (spec, o["item_id"])).fetchone()
                    rareza = (it["rareza"] if it and it["rareza"] else "common")
                    mio = " class=\"mio\"" if fila and fila["item_id"] == o["item_id"] else ""
                    precio = precios.get(o["item_id"]) or hist.get(o["item_id"])
                    filas_bis.append(
                        f'<tr{mio}><td class="num dim">{n}</td>'
                        f'<td style="color:{COLOR.get(rareza, "#fff")}">{html.escape(o["item_nombre"] or "")}</td>'
                        f'<td class="dim">{html.escape(fuente(it))}</td>'
                        f'<td class="num dim">{oro(precio)}</td></tr>')
                detalles.append(
                    f'<div class="detalle panelbox" id="det-{spec}-{slot.replace(" ", "_")}">'
                    f'<h2 style="margin:6px 0 8px">{SLOT_ES[slot]} · {ESPEC.get(spec, spec)}</h2>'
                    '<table><thead><tr><th class="num">#</th><th>Objeto</th><th>Dónde</th>'
                    f'<th class="num">Precio</th></tr></thead><tbody>{"".join(filas_bis)}</tbody></table></div>')

            grids.append(f'<div class="grid" data-spec="{spec}" '
                         f'style="display:{"grid" if i == 0 else "none"}">{"".join(celdas)}</div>')

        m0 = metas[0]
        pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(pj.replace('-', ' ').title())}</title><style>{CSS}</style></head><body>
<header>
  <h1>{html.escape(pj.replace('-', ' ').title())}</h1>
  <div class="meta">nivel <b>{m0['nivel']}</b> · {html.escape(_txt(m0['clase']))} · {html.escape(_txt(m0['reglas']))}
   · hermandad <b>{html.escape(_txt(m0['hermandad']) or '—')}</b></div>
</header>
<div class="tabs" role="tablist">{''.join(tabs)}</div>
<p class="meta">Pulsa un objeto para ver <b>todas las opciones BiS</b> de ese slot y dónde se consiguen.
El número de la esquina es el puesto que ocupa lo que llevas en la lista de esa spec; <b>—</b> significa que
no está en la lista.</p>
{''.join(grids)}
{''.join(detalles)}
<footer>Cada spec tiene su propia captura porque la armería solo publica el equipo de la spec activa y el
equipo cambia al cambiarla. Iconos y textos: cliente vía Everlook. Precios: mínimo listado en {CASA}.</footer>
<script>{JS}</script></body></html>"""

        destino = SALIDA / f"{sin_acentos(pj)}.html"
        destino.write_text(pagina, encoding="utf-8")
        print(f"{destino.relative_to(RAIZ)}  ({len(pagina)/1024:.0f} KB, {len(metas)} specs)")


if __name__ == "__main__":
    main()
