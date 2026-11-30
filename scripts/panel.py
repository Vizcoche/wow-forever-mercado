#!/usr/bin/env python3
"""Genera el panel HTML (un solo fichero, sin dependencias, tema oscuro).

Lee data/analisis.json y lo incrusta en el HTML: se abre con doble clic, funciona
sin internet y sin servidor.

Uso:
    python panel.py [--salida panel/panel.html]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANALISIS = RAIZ / "data" / "analisis.json"

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mercado · WoW Forever · __CASA__</title>
<style>
  :root {
    --bg: #0b0d10;
    --panel: #12151a;
    --panel-2: #171b21;
    --line: #232a33;
    --ink: #e7eaee;
    --muted: #8b95a3;
    --dim: #5b6472;
    --up: #4cc38a;
    --down: #e5534b;
    --accent: #d7a13b;
    --mono: ui-monospace, "Cascadia Mono", "Consolas", monospace;
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; background: var(--bg); color: var(--ink); }
  body {
    font: 15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
    padding: 28px 32px 64px;
    max-width: 1180px;
  }
  header { display: flex; align-items: baseline; gap: 18px; flex-wrap: wrap;
           border-bottom: 1px solid var(--line); padding-bottom: 14px; }
  h1 { font-size: 19px; font-weight: 600; margin: 0; letter-spacing: .01em; }
  .stamp { color: var(--muted); font-size: 13px; font-variant-numeric: tabular-nums; }
  .stamp b { color: var(--ink); font-weight: 500; }
  h2 { font-size: 13px; text-transform: uppercase; letter-spacing: .08em;
       color: var(--muted); font-weight: 600; margin: 34px 0 10px; }
  .kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px;
          background: var(--line); border: 1px solid var(--line); margin-top: 22px; }
  .kpi { background: var(--panel); padding: 14px 16px; }
  .kpi span { display: block; font-size: 12px; color: var(--muted); }
  .kpi b { font-family: var(--mono); font-size: 22px; font-weight: 500;
           font-variant-numeric: tabular-nums; }
  .kpi i { font-style: normal; font-size: 12px; color: var(--dim); margin-left: 4px; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th { text-align: left; font-weight: 500; color: var(--muted); font-size: 12px;
       text-transform: uppercase; letter-spacing: .06em; padding: 6px 10px;
       border-bottom: 1px solid var(--line); white-space: nowrap; }
  td { padding: 6px 10px; border-bottom: 1px solid #171b21; }
  tbody tr:hover td { background: #14181e; }
  .num { font-family: var(--mono); font-variant-numeric: tabular-nums; text-align: right;
         white-space: nowrap; }
  .dim { color: var(--dim); }
  .up { color: var(--up); }
  .down { color: var(--down); }
  .group td { background: var(--panel-2); color: var(--accent); font-size: 12px;
              text-transform: uppercase; letter-spacing: .07em; padding: 8px 10px; }
  .bar { display: inline-block; height: 8px; vertical-align: middle;
         background: currentColor; opacity: .55; border-radius: 1px; min-width: 2px; }
  .toolbar { display: flex; gap: 10px; align-items: center; margin-bottom: 8px; flex-wrap: wrap; }
  input[type=search], select {
    background: var(--panel); color: var(--ink); border: 1px solid var(--line);
    border-radius: 3px; padding: 6px 9px; font: inherit; font-size: 13px; min-width: 180px;
  }
  input[type=search]:focus, select:focus { outline: 1px solid var(--accent); border-color: var(--accent); }
  .hint { color: var(--dim); font-size: 12px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 32px; }
  .box { border: 1px solid var(--line); background: var(--panel); overflow-x: auto; }
  footer { margin-top: 44px; border-top: 1px solid var(--line); padding-top: 14px;
           color: var(--dim); font-size: 12px; line-height: 1.7; }
  footer b { color: var(--muted); font-weight: 500; }
  @media (max-width: 900px) {
    body { padding: 20px 16px 48px; }
    .kpis { grid-template-columns: 1fr 1fr; }
    .two { grid-template-columns: 1fr; gap: 24px; }
  }
</style>
</head>
<body>
<header>
  <h1>Mercado · WoW Forever</h1>
  <div class="stamp">casa <b>__CASA__</b> · escaneo <b>__ESCANEO__</b> · generado <b>__GENERADO__</b></div>
</header>

<div class="kpis">
  <div class="kpi"><span>objetos listados</span><b>__K_OBJ__</b></div>
  <div class="kpi"><span>subastas</span><b>__K_SUB__</b></div>
  <div class="kpi"><span>valor a mínimo</span><b>__K_VAL__</b><i>oro</i></div>
  <div class="kpi"><span>mediana de mínimos</span><b>__K_MED__</b><i>oro</i></div>
</div>

<h2>__CESTA_TITULO__</h2>
<div class="box"><table>
  <thead><tr><th>Consumible</th><th class="num">Ahora</th><th class="num">Hace 7 d</th>
  <th>Cambio</th><th class="num">Subastas</th><th class="num">Unidades</th></tr></thead>
  <tbody>__CESTA_FILAS__</tbody>
</table></div>

<h2>Márgenes por receta</h2>
<div class="toolbar">
  <input type="search" id="q" placeholder="filtrar por receta o producto…" aria-label="Filtrar recetas">
  <select id="prof" aria-label="Filtrar por profesión">__PROF_OPCIONES__</select>
  <span class="hint" id="cuenta"></span>
</div>
<div class="box"><table id="recetas">
  <thead><tr><th>Receta</th><th>Profesión</th><th class="num">Skill</th>
  <th class="num">Coste</th><th class="num">Ingreso</th><th class="num">Beneficio</th>
  <th class="num">Margen</th><th class="num">Subastas</th></tr></thead>
  <tbody>__MARGENES_FILAS__</tbody>
</table></div>

<h2>Movimientos de 7 días <span class="hint">(solo objetos con ≥3 subastas: sin liquidez un precio no significa nada)</span></h2>
<div class="box"><table>
  <thead><tr><th>Objeto</th><th class="num">Ahora</th><th class="num">Hace 7 d</th>
  <th>Cambio</th><th class="num">Subastas</th></tr></thead>
  <tbody>__MOVERS_FILAS__</tbody>
</table></div>

<footer>
  <b>Qué es esto.</b> Foto del mercado de una casa de subastas de WoW Forever, calculada con los
  escaneos de Everlook (no con la API de Blizzard) y los 30 días de mínimos diarios que publica.
  Los precios son <b>mínimo listado</b>, no precio de venta: una pieza puede llevar días sin venderse.
  El beneficio por receta usa mínimo de reactivos y mínimo del producto, así que es el escenario
  más favorable; si el producto no tiene subasta, no aparece.<br>
  <b>Etiquetas.</b> Datos de objetos e inventario: <span class="dim">cliente 1.60.1</span>.
  Precios: <span class="dim">Everlook, casa __CASA__</span>. Recetas y reactivos: <span class="dim">cliente, vía Everlook</span>.
</footer>

<script>
const DATOS = __DATOS__;
const q = document.getElementById('q');
const prof = document.getElementById('prof');
const cuenta = document.getElementById('cuenta');
function filtrar() {
  const texto = q.value.trim().toLowerCase();
  const p = prof.value;
  let visibles = 0;
  for (const tr of document.querySelectorAll('#recetas tbody tr')) {
    const okTexto = !texto || tr.dataset.buscar.includes(texto);
    const okProf = !p || tr.dataset.prof === p;
    const ver = okTexto && okProf;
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


def oro(c, unidades: bool = False):
    if c is None:
        return "—"
    if unidades:
        return f"{c:,}".replace(",", ".")
    if c >= 10000:
        return f"{c/10000:,.0f}".replace(",", ".") + " g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def barra(pct: float, maximo: float) -> str:
    # la barra se satura: un +1800 % no debe romper la columna
    ancho = max(2, min(90, abs(min(pct, maximo)) / maximo * 90))
    clase = "up" if pct >= 0 else "down"
    signo = "+" if pct >= 0 else ""
    return (f'<span class="{clase}"><span class="bar" style="width:{ancho:.0f}px"></span> '
            f'{signo}{pct:.0f} %</span>')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=str(RAIZ / "panel" / "panel.html"))
    args = ap.parse_args()

    d = json.loads(ANALISIS.read_text(encoding="utf-8"))
    salida = Path(args.salida)
    salida.parent.mkdir(parents=True, exist_ok=True)

    grupos, filas, actual = None, [], None
    for it in d["cesta"]["items"]:
        if it["grupo"] != actual:
            actual = it["grupo"]
            filas.append(f'<tr class="group"><td colspan="6">{actual}</td></tr>')
        if it.get("falta"):
            filas.append(f'<tr><td>{it["nombre"]}</td><td colspan="5" class="dim">'
                         'no aparece en el catálogo del cliente</td></tr>')
            continue
        cambio = it.get("cambio")
        barra_html = barra(cambio, 60) if cambio is not None else '<span class="dim">sin historial</span>'
        filas.append(
            f'<tr><td>{it["nombre"]}</td>'
            f'<td class="num">{oro(it["ahora"])}</td>'
            f'<td class="num dim">{oro(it["hace7"])}</td>'
            f'<td>{barra_html}</td>'
            f'<td class="num">{it["subastas"] or 0}</td>'
            f'<td class="num">{it["unidades"] or 0}</td></tr>')

    margenes, profesiones = [], set()
    for m in d["margenes"]:
        profesiones.add(m["profesion"])
        clase = "up" if m["beneficio"] > 0 else "down"
        margenes.append(
            f'<tr data-buscar="{(m["receta"] + " " + m["producto"]).lower()}" data-prof="{m["profesion"]}">'
            f'<td>{m["receta"]}<span class="dim"> → {m["producto"]}</span></td>'
            f'<td class="dim">{m["profesion"]}</td>'
            f'<td class="num dim">{m["skill"]}</td>'
            f'<td class="num">{oro(m["coste"])}</td>'
            f'<td class="num">{oro(m["ingreso"])}</td>'
            f'<td class="num {clase}">{oro(m["beneficio"])}</td>'
            f'<td class="num {clase}">{m["margen"]:.0f} %</td>'
            f'<td class="num dim">{m["subastas"]}</td></tr>')

    movers = []
    for m in d["movers"]:
        movers.append(
            f'<tr><td>{m["nombre"]}</td>'
            f'<td class="num">{oro(m["ahora"])}</td>'
            f'<td class="num dim">{oro(m["hace7"])}</td>'
            f'<td>{barra(m["cambio"], 200)}</td>'
            f'<td class="num dim">{m["subastas"]}</td></tr>')

    opciones = '<option value="">todas</option>' + "".join(
        f'<option value="{p}">{p}</option>' for p in sorted(profesiones))

    k = d["kpi"]
    html = (PLANTILLA
            .replace("__CASA__", d["casa"])
            .replace("__ESCANEO__", time.strftime("%d-%m-%Y %H:%M", time.localtime(d["escaneo"])))
            .replace("__GENERADO__", time.strftime("%d-%m-%Y %H:%M", time.localtime(d["generado"])))
            .replace("__K_OBJ__", f"{k['objetos']:,}".replace(",", "."))
            .replace("__K_SUB__", f"{k['subastas']:,}".replace(",", "."))
            .replace("__K_VAL__", oro(k["valor"]).replace(" g", ""))
            .replace("__K_MED__", oro(k["mediana"]).replace(" g", ""))
            .replace("__CESTA_TITULO__", d["cesta"]["titulo"])
            .replace("__CESTA_FILAS__", "\n".join(filas))
            .replace("__PROF_OPCIONES__", opciones)
            .replace("__MARGENES_FILAS__", "\n".join(margenes))
            .replace("__MOVERS_FILAS__", "\n".join(movers))
            .replace("__DATOS__", json.dumps({"casa": d["casa"]}, ensure_ascii=False)))
    salida.write_text(html, encoding="utf-8")
    print(f"panel: {salida.relative_to(RAIZ)} ({len(html)/1024:.0f} KB) · "
          f"{len(filas)} filas de cesta, {len(margenes)} recetas, {len(movers)} movers")


if __name__ == "__main__":
    main()
