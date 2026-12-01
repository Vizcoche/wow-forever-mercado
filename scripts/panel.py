#!/usr/bin/env python3
"""Genera el panel HTML (un solo fichero, sin dependencias, tema oscuro).

Lee data/analisis.json y lo incrusta: se abre con doble clic y funciona sin
internet ni servidor.

Uso:
    python panel.py [--salida panel/panel.html]
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANALISIS = RAIZ / "data" / "analisis.json"

ESTILO = """
  :root {
    --bg:#0b0d10; --panel:#12151a; --panel-2:#171b21; --line:#232a33;
    --ink:#e7eaee; --muted:#8b95a3; --dim:#5b6472;
    --up:#4cc38a; --down:#e5534b; --accent:#d7a13b;
    --mono: ui-monospace, "Cascadia Mono", "Consolas", monospace;
  }
  * { box-sizing: border-box; }
  html, body { margin:0; background:var(--bg); color:var(--ink); }
  body { font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
         padding:28px 32px 64px; max-width:1340px; }
  header { display:flex; align-items:baseline; gap:18px; flex-wrap:wrap;
           border-bottom:1px solid var(--line); padding-bottom:14px; }
  h1 { font-size:19px; font-weight:600; margin:0; letter-spacing:.01em; }
  .stamp { color:var(--muted); font-size:13px; font-variant-numeric:tabular-nums; }
  .stamp b { color: var(--ink); font-weight: 500; }
  .ficha { margin-left: auto; color: var(--accent); text-decoration: none; font-size: 13px;
           border: 1px solid var(--line); padding: 4px 10px; border-radius: 3px; }
  .ficha:hover { border-color: var(--accent); }
  h2 { font-size:13px; text-transform:uppercase; letter-spacing:.08em;
       color:var(--muted); font-weight:600; margin:34px 0 6px; }
  .nota { color:var(--dim); font-size:13px; margin:0 0 10px; max-width:78ch; }
  .kpis { display:grid; grid-template-columns:repeat(4,1fr); gap:1px;
          background:var(--line); border:1px solid var(--line); margin-top:22px; }
  .kpi { background:var(--panel); padding:14px 16px; }
  .kpi span { display:block; font-size:12px; color:var(--muted); }
  .kpi b { font-family:var(--mono); font-size:22px; font-weight:500; font-variant-numeric:tabular-nums; }
  .kpi i { font-style:normal; font-size:12px; color:var(--dim); margin-left:4px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th { text-align:left; font-weight:500; color:var(--muted); font-size:12px;
       text-transform:uppercase; letter-spacing:.06em; padding:6px 10px;
       border-bottom:1px solid var(--line); white-space:nowrap; }
  td { padding:5px 8px; border-bottom:1px solid #171b21; }
  tbody tr:hover td { background:#14181e; }
  .num { font-family:var(--mono); font-variant-numeric:tabular-nums; text-align:right; white-space:nowrap; }
  .dim { color:var(--dim); }
  .up { color:var(--up); }
  .down { color:var(--down); }
  td.receta { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:340px; }
  .group td { background:var(--panel-2); color:var(--accent); font-size:12px;
              text-transform:uppercase; letter-spacing:.07em; padding:8px 10px; }
  .bar { display:inline-block; height:8px; vertical-align:middle; background:currentColor;
         opacity:.55; border-radius:1px; min-width:2px; }
  .toolbar { display:flex; gap:10px; align-items:center; margin-bottom:8px; flex-wrap:wrap; }
  input[type=search], select { background:var(--panel); color:var(--ink); border:1px solid var(--line);
    border-radius:3px; padding:6px 9px; font:inherit; font-size:13px; min-width:180px; }
  input[type=search]:focus, select:focus { outline:1px solid var(--accent); border-color:var(--accent); }
  .hint { color:var(--dim); font-size:12px; }
  .box { border:1px solid var(--line); background:var(--panel); overflow-x:auto; }
  footer { margin-top:44px; border-top:1px solid var(--line); padding-top:14px;
           color:var(--dim); font-size:12px; line-height:1.7; }
  footer b { color:var(--muted); font-weight:500; }
  @media (max-width:900px) {
    body { padding:20px 16px 48px; }
    .kpis { grid-template-columns:1fr 1fr; }
  }
"""

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mercado · WoW Forever · __CASA__</title>
<style>__ESTILO__</style>
</head>
<body>
<header>
  <h1>Mercado · WoW Forever</h1>
  <div class="stamp">casa <b>__CASA__</b> · escaneo <b>__ESCANEO__</b> · generado <b>__GENERADO__</b></div>
  <a class="ficha" href="ficha.html">Mi personaje →</a>
  <a class="ficha" href="web/buscar.html">Personaje de la guild →</a>
</header>

<div class="kpis">
  <div class="kpi"><span>objetos listados</span><b>__K_OBJ__</b></div>
  <div class="kpi"><span>subastas</span><b>__K_SUB__</b></div>
  <div class="kpi"><span>valor a mínimo</span><b>__K_VAL__</b><i>oro</i></div>
  <div class="kpi"><span>con estimación de ventas</span><b>__K_LIQ__</b></div>
</div>

__CESTAS__

<h2>Seguimiento de 30 días</h2>
<p class="nota">Consumibles de las cestas, productos de las recetas más rentables y sus reactivos.
La línea es el mínimo diario de los últimos 30 días; solo aparecen objetos con datos y liquidez.</p>
<div class="box"><table>
  <thead><tr><th>Objeto</th><th>Motivo</th><th>Serie (30 d)</th><th class="num">Ahora</th>
  <th class="num">Hace 7 d</th><th class="num">Ventas/día</th></tr></thead>
  <tbody>__WATCHLIST_FILAS__</tbody>
</table></div>

<h2>Márgenes por receta</h2>
<p class="nota">Todo el dinero es <b>por tanda de fabricación</b>, que puede dar varias unidades
(Cured Rugged Hide da 2 con una sal). <b>Coste</b> es fabricando tú lo que se puede fabricar
(la sal refinada con el Salero, las barras con el mineral) — el coste comprando cada reactivo aparece
al pasar el ratón por encima —; <b>Ahorro</b> es lo que te ahorras frente a comprarlo. Beneficio usa el coste de cadena y precios mínimos: el
escenario más favorable. <b>Demanda/día</b> son las unidades que traga el mercado entero; <b>Máx./día</b> es lo
que puedes fabricar tú si la receta tiene espera (Mooncloth 95 h, sal refinada 71 h, Arcanite 47 h), y
<b>oro/día</b> usa el menor de los dos. Sin esa columna, una receta con cooldown aparecía como si
pudieras producir cientos al día.</p>
<div class="toolbar">
  <input type="search" id="q" placeholder="filtrar por receta o producto…" aria-label="Filtrar recetas">
  <select id="prof" aria-label="Filtrar por profesión">__PROF_OPCIONES__</select>
  <span class="hint" id="cuenta"></span>
</div>
<div class="box"><table id="recetas">
  <thead><tr><th>Receta</th><th>Profesión</th><th class="num">Skill</th>
  <th class="num">Coste</th><th class="num">Ahorro</th>
  <th class="num">Ingreso</th><th class="num">Beneficio</th>
  <th class="num">Margen</th><th class="num">Demanda</th><th class="num">CD</th>
  <th class="num">Máx.</th><th class="num">Oro/día</th></tr></thead>
  <tbody>__MARGENES_FILAS__</tbody>
</table></div>

<h2>Movimientos de 7 días</h2>
<p class="nota">Solo objetos de más de 2 de oro y con al menos 3 subastas: sin liquidez, un precio
no significa nada. El porcentaje compara el mínimo de hoy con el mínimo de hace siete días.</p>
<div class="box"><table>
  <thead><tr><th>Objeto</th><th class="num">Ahora</th><th class="num">Hace 7 d</th>
  <th>Cambio</th><th class="num">Ventas/día</th><th class="num">Subastas</th></tr></thead>
  <tbody>__MOVERS_FILAS__</tbody>
</table></div>

<footer>
  <b>Qué es esto.</b> Foto del mercado de una casa de subastas de WoW Forever, calculada con los
  escaneos de Everlook (no con la API de Blizzard) y sus 30 días de mínimos diarios. Los precios son
  <b>mínimo listado</b>, no precio de venta.<br>
  <b>Liquidez.</b> Las ventas/día son una estimación de Everlook comparando escaneos horarios: una
  subasta que desaparece pudo venderse o cancelarse. Márcala siempre como estimación.<br>
  <b>Cestas.</b> Editable en <span class="dim">config/cesta_raids.json</span>. Solo la resistencia al
  fuego de Onyxia está confirmada por Blizzard; el resto es cesta genérica.<br>
  <b>Etiquetas.</b> Objetos y recetas: <span class="dim">cliente 1.60.1</span> vía Everlook.
  Precios y liquidez: <span class="dim">Everlook, casa __CASA__</span>.
</footer>

<script>
const q = document.getElementById('q');
const prof = document.getElementById('prof');
const cuenta = document.getElementById('cuenta');
function filtrar() {
  const texto = q.value.trim().toLowerCase();
  const p = prof.value;
  let visibles = 0;
  for (const tr of document.querySelectorAll('#recetas tbody tr')) {
    const ver = (!texto || tr.dataset.buscar.includes(texto)) && (!p || tr.dataset.prof === p);
    tr.style.display = ver ? '' : 'none';
    if (ver) visibles++;
  }
  cuenta.textContent = visibles + ' de ' + document.querySelectorAll('#recetas tbody tr').length + ' recetas';
}
q.addEventListener('input', filtrar);
prof.addEventListener('change', filtrar);
filtrar();
</script>
</body>
</html>
"""


def oro(c):
    if c is None:
        return "—"
    if c >= 10000:
        return f"{c/10000:,.0f}".replace(",", ".") + " g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def num(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        if abs(v) >= 100 or abs(v - round(v)) < 0.05:
            return f"{v:,.0f}".replace(",", ".")
        return f"{v:,.1f}".replace(",", ".")
    return f"{int(v):,}".replace(",", ".")


PREFIJO = re.compile(r"^(Recipe|Pattern|Plans|Formula|Schematic|Enchanting Formula):\s*", re.I)


def celda_receta(receta: str, producto: str) -> str:
    """Una sola vez el nombre cuando la receta y el producto se llaman igual."""
    base = PREFIJO.sub("", receta).strip()
    if base.lower() == (producto or "").strip().lower():
        return f'<td class="receta">{producto}</td>'
    return f'<td class="receta">{base}<span class="dim"> → {producto}</span></td>'


def dur(h) -> str:
    if not h:
        return "—"
    return f"{h*60:.0f} min" if h < 1 else f"{h:.0f} h"


def barra(pct: float, maximo: float) -> str:
    ancho = max(2, min(90, abs(min(pct, maximo)) / maximo * 90))
    clase = "up" if pct >= 0 else "down"
    signo = "+" if pct >= 0 else ""
    return (f'<span class="{clase}"><span class="bar" style="width:{ancho:.0f}px"></span> '
            f'{signo}{pct:.0f} %</span>')


def spark(serie, ancho: int = 120, alto: int = 24) -> str:
    """Mini gráfico SVG de los 30 días de mínimo diario."""
    vals = [v for v in serie if v is not None]
    if len(vals) < 2:
        return '<span class="dim">—</span>'
    lo, hi = min(vals), max(vals)
    rango = (hi - lo) or 1
    n = len(serie)
    puntos = []
    for i, v in enumerate(serie):
        if v is None:
            continue
        x = i / max(n - 1, 1) * ancho
        y = alto - (v - lo) / rango * (alto - 3) - 1.5
        puntos.append(f"{x:.1f},{y:.1f}")
    clase = "up" if vals[-1] >= vals[0] else "down"
    return (f'<svg class="{clase}" width="{ancho}" height="{alto}" viewBox="0 0 {ancho} {alto}" '
            f'aria-label="serie de 30 días"><polyline points="{" ".join(puntos)}" fill="none" '
            f'stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/></svg>')


def bloque_cesta(c: dict) -> str:
    filas, actual = [], None
    for it in c["items"]:
        if it["grupo"] != actual:
            actual = it["grupo"]
            filas.append(f'<tr class="group"><td colspan="6">{actual}</td></tr>')
        if it.get("no_existe"):
            filas.append(f'<tr><td>{it["nombre"]}</td><td colspan="5" class="dim">'
                         f'no aparece en el catálogo del cliente</td></tr>')
            continue
        cambio = it.get("cambio")
        barra_html = barra(cambio, 60) if cambio is not None else '<span class="dim">sin historial</span>'
        filas.append(
            f'<tr><td>{it["nombre"]}</td>'
            f'<td class="num">{oro(it["ahora"])}</td>'
            f'<td class="num dim">{oro(it["hace7"])}</td>'
            f'<td>{barra_html}</td>'
            f'<td class="num">{num(it.get("ventas_dia"))}</td>'
            f'<td class="num">{it["subastas"] or 0}</td></tr>')
    return (f'<h2>{c["titulo"]}</h2>'
            f'<p class="nota">{c.get("nota","")}</p>'
            '<div class="box"><table>'
            '<thead><tr><th>Consumible</th><th class="num">Ahora</th><th class="num">Hace 7 d</th>'
            '<th>Cambio</th><th class="num">Ventas/día</th><th class="num">Subastas</th></tr></thead>'
            f'<tbody>{"".join(filas)}</tbody></table></div>')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "panel" / "panel.html"))
    args = ap.parse_args()

    d = json.loads(ANALISIS.read_text(encoding="utf-8"))
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)

    margenes, profesiones = [], set()
    for m in d["margenes"]:
        profesiones.add(m["profesion"])
        clase = "up" if m["beneficio"] > 0 else "down"
        margenes.append(
            f'<tr data-buscar="{(m["receta"] + " " + m["producto"]).lower()}" data-prof="{m["profesion"]}">'
            f'{celda_receta(m["receta"], m["producto"])}'
            f'<td class="dim">{m["profesion"]}</td>'
            f'<td class="num dim">{m["skill"]}</td>'
            f'<td class="num" title="Comprando todo: {oro(m.get("coste_mercado"))}">{oro(m["coste"])}</td>'
            f'<td class="num {"up" if (m.get("ahorro") or 0) > 0 else "dim"}">'
            f'{oro(m.get("ahorro")) if (m.get("ahorro") or 0) > 0 else "—"}</td>'
            f'<td class="num">{oro(m["ingreso"])}</td>'
            f'<td class="num {clase}">{oro(m["beneficio"])}</td>'
            f'<td class="num {clase}">{m["margen"]:.0f} %</td>'
            f'<td class="num dim">{num(m.get("ventas_dia"))}</td>'
            f'<td class="num dim">{dur(m.get("cd_h"))}</td>'
            f'<td class="num dim">{num(m.get("max_dia"))}</td>'
            f'<td class="num">{oro(m.get("oro_dia"))}</td></tr>')

    watch = []
    for w in d.get("watchlist", []):
        watch.append(
            f'<tr><td>{w["nombre"]}</td>'
            f'<td class="dim">{w["motivo"]}</td>'
            f'<td style="width:130px">{spark(w.get("serie") or [])}</td>'
            f'<td class="num">{oro(w["ahora"])}</td>'
            f'<td class="num dim">{oro(w["hace7"])}</td>'
            f'<td class="num dim">{num(w.get("ventas_dia"))}</td></tr>')

    movers = []
    for m in d["movers"]:
        movers.append(
            f'<tr><td>{m["nombre"]}</td>'
            f'<td class="num">{oro(m["ahora"])}</td>'
            f'<td class="num dim">{oro(m["hace7"])}</td>'
            f'<td>{barra(m["cambio"], 200)}</td>'
            f'<td class="num dim">{num(m.get("ventas_dia"))}</td>'
            f'<td class="num dim">{m["subastas"]}</td></tr>')

    opciones = '<option value="">todas</option>' + "".join(
        f'<option value="{p}">{p}</option>' for p in sorted(profesiones))

    k = d["kpi"]
    html = (PLANTILLA
            .replace("__ESTILO__", ESTILO)
            .replace("__CASA__", d["casa"])
            .replace("__ESCANEO__", time.strftime("%d-%m-%Y %H:%M", time.localtime(d["escaneo"])))
            .replace("__GENERADO__", time.strftime("%d-%m-%Y %H:%M", time.localtime(d["generado"])))
            .replace("__K_OBJ__", num(k["objetos"]))
            .replace("__K_SUB__", num(k["subastas"]))
            .replace("__K_VAL__", oro(k["valor"]).replace(" g", ""))
            .replace("__K_LIQ__", num(k.get("con_liquidez", 0)))
            .replace("__CESTAS__", "\n".join(bloque_cesta(c) for c in d["cestas"]))
            .replace("__PROF_OPCIONES__", opciones)
            .replace("__WATCHLIST_FILAS__", "\n".join(watch))
            .replace("__MARGENES_FILAS__", "\n".join(margenes))
            .replace("__MOVERS_FILAS__", "\n".join(movers)))
    salida.write_text(html, encoding="utf-8")
    print(f"panel: {salida.relative_to(RAIZ)} ({len(html)/1024:.0f} KB) · "
          f"{len(d['cestas'])} cestas, {len(watch)} seguimiento, "
          f"{len(margenes)} recetas, {len(movers)} movers")


if __name__ == "__main__":
    main()
