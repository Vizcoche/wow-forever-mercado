#!/usr/bin/env python3
"""Convierte la ficha de personaje (markdown) en una página HTML para abrir con doble clic.

El markdown que genera personaje.py usa un subconjunto muy concreto (títulos, tablas,
citas y negritas), así que se convierte aquí sin dependencias.

Uso:
    python ficha_html.py            # todas las fichas de wiki/personajes
"""
from __future__ import annotations

import html
import re
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "wiki" / "personajes"

ESTILO = """
  :root{--bg:#0b0d10;--panel:#12151a;--line:#232a33;--ink:#e7eaee;--muted:#8b95a3;
        --dim:#5b6472;--up:#4cc38a;--down:#e5534b;--accent:#d7a13b;
        --mono:ui-monospace,"Cascadia Mono","Consolas",monospace;}
  *{box-sizing:border-box}
  html,body{margin:0;background:var(--bg);color:var(--ink)}
  body{font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:32px;max-width:1000px}
  h1{font-size:22px;font-weight:600;margin:0 0 6px}
  h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);
     margin:32px 0 10px;font-weight:600}
  h3{font-size:14px;margin:22px 0 8px;color:var(--accent);font-weight:600}
  table{width:100%;border-collapse:collapse;font-size:13.5px;margin:6px 0 18px}
  th{text-align:left;font-weight:500;color:var(--muted);font-size:11.5px;text-transform:uppercase;
     letter-spacing:.06em;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
  td{padding:6px 8px;border-bottom:1px solid #171b21}
  tbody tr:hover td{background:#14181e}
  blockquote{margin:14px 0;padding:10px 14px;border-left:2px solid var(--accent);
             background:var(--panel);color:var(--muted);font-size:13.5px}
  strong{font-weight:600}
  code{font-family:var(--mono);font-size:12.5px;color:var(--dim);background:#14181e;padding:1px 4px;border-radius:3px}
  .meta{color:var(--dim);font-size:12px;margin-bottom:18px}
  ul{margin:6px 0 16px;padding-left:20px}
  li{margin:3px 0}
"""


def tabla_a_html(lineas: list[str]) -> str:
    filas = [l.strip().strip("|").split("|") for l in lineas]
    cabecera, cuerpo = filas[0], [f for f in filas[2:] if f and any(c.strip() for c in f)]
    out = ["<table><thead><tr>"]
    for c in cabecera:
        clases = ' class="num"' if c.strip().startswith(("Ahora", "Hace", "Precio", "Demanda",
                                                          "CD", "Máx", "Oro", "Ventas", "Coste",
                                                          "Beneficio", "Ingreso", "Margen")) else ""
        out.append(f"<th{clases}>{inline(c.strip())}</th>")
    out.append("</tr></thead><tbody>")
    for f in cuerpo:
        out.append("<tr>" + "".join(f"<td>{inline(c.strip())}</td>" for c in f) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def inline(texto: str) -> str:
    t = html.escape(texto)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return t


def convertir(md: str) -> str:
    lineas = md.splitlines()
    salida, i = [], 0
    while i < len(lineas):
        linea = lineas[i]
        if linea.startswith("|"):
            bloque = []
            while i < len(lineas) and lineas[i].startswith("|"):
                bloque.append(lineas[i])
                i += 1
            salida.append(tabla_a_html(bloque))
            continue
        if linea.startswith("### "):
            salida.append(f"<h3>{inline(linea[4:])}</h3>")
        elif linea.startswith("## "):
            salida.append(f"<h2>{inline(linea[3:])}</h2>")
        elif linea.startswith("# "):
            salida.append(f"<h1>{inline(linea[2:])}</h1>")
        elif linea.startswith("> "):
            salida.append(f"<blockquote>{inline(linea[2:])}</blockquote>")
        elif linea.startswith("- "):
            items = []
            while i < len(lineas) and lineas[i].startswith("- "):
                items.append(f"<li>{inline(lineas[i][2:])}</li>")
                i += 1
            salida.append("<ul>" + "".join(items) + "</ul>")
            continue
        elif linea.strip() == "---":
            salida.append("<hr>")
        elif linea.strip():
            clases = ' class="meta"' if "Generado por" in linea or "Capturar la otra" in linea else ""
            salida.append(f"<p{clases}>{inline(linea)}</p>")
        i += 1
    return "\n".join(salida)


def sin_acentos(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def main() -> None:
    fichas = sorted(ENTRADA.glob("*.md"))
    if not fichas:
        print("no hay fichas en wiki/personajes")
        return
    for ficha in fichas:
        md = ficha.read_text(encoding="utf-8")
        cuerpo = convertir(md)
        primera = next((l[2:].strip() for l in md.splitlines() if l.startswith("# ")), ficha.stem)
        titulo = primera
        pagina = (f'<!doctype html><html lang="es"><head><meta charset="utf-8">'
                  f'<meta name="viewport" content="width=device-width, initial-scale=1">'
                  f"<title>{html.escape(titulo)}</title><style>{ESTILO}</style></head><body>"
                  f"{cuerpo}</body></html>")
        destino = ficha.with_name(sin_acentos(ficha.stem) + ".html")
        destino.write_text(pagina, encoding="utf-8")
        print(f"{destino.relative_to(RAIZ)}  ({len(pagina)/1024:.0f} KB)")


if __name__ == "__main__":
    main()
