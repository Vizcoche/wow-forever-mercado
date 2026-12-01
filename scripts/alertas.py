#!/usr/bin/env python3
"""Alertas de mercado a partir de data/analisis.json.

Reglas (pensadas para no hacer ruido):
  - subida del día  >= 25 %  y precio >= 1 oro y al menos 3 subastas
  - caída del día   <= -20 %  (oportunidad de compra)
  - tendencia 7 días >= 50 %  (calentamiento pre-raid)

Escribe alertas.md y, si corre en GitHub Actions, deja `hay=true` en
$GITHUB_OUTPUT para que el workflow abra una issue.

Uso:
    python alertas.py [--salida alertas.md]
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANALISIS = RAIZ / "data" / "analisis.json"
UMBRAL_SUBE = 25.0
UMBRAL_BAJA = -20.0
UMBRAL_TENDENCIA = 50.0
PRECIO_MINIMO = 10000  # 1 oro en cobre


def oro(c):
    if c is None:
        return "—"
    if c >= 10000:
        return f"{c/10000:,.0f}".replace(",", ".") + " g"
    if c >= 100:
        return f"{c/100:.0f} p"
    return f"{c} c"


def clasificar(w: dict) -> list[str]:
    avisos = []
    dia, tendencia = w.get("cambio_dia"), w.get("cambio")
    if dia is not None and dia >= UMBRAL_SUBE and (w.get("ahora") or 0) >= PRECIO_MINIMO \
            and (w.get("subastas") or 0) >= 3:
        avisos.append(f"sube {dia:+.0f} % en un día")
    if dia is not None and dia <= UMBRAL_BAJA and (w.get("ahora") or 0) >= PRECIO_MINIMO:
        avisos.append(f"cae {dia:+.0f} % en un día")
    if tendencia is not None and tendencia >= UMBRAL_TENDENCIA \
            and (w.get("ahora") or 0) >= PRECIO_MINIMO:
        avisos.append(f"acumula {tendencia:+.0f} % en 7 días")
    return avisos


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default="alertas.md")
    args = ap.parse_args()

    d = json.loads(ANALISIS.read_text(encoding="utf-8"))
    filas = []
    for w in d.get("watchlist", []):
        avisos = clasificar(w)
        if not avisos:
            continue
        filas.append({
            "nombre": w["nombre"], "motivo": w["motivo"],
            "ahora": w.get("ahora"), "dia": w.get("cambio_dia"), "semana": w.get("cambio"),
            "ventas": w.get("ventas_dia"), "avisos": avisos,
        })

    filas.sort(key=lambda r: -(abs(r["dia"] or 0)))

    salida = Path(args.salida)
    if not filas:
        salida.write_text("Sin alertas: ningún objeto del seguimiento ha superado los umbrales.\n",
                          encoding="utf-8")
        print("sin alertas")
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
                f.write("hay=false\n")
        return

    L = [f"# Alertas de mercado — {time.strftime('%d-%m-%Y %H:%M')}",
         "",
         f"Casa `{d['casa']}` · escaneo {time.strftime('%d-%m-%Y %H:%M', time.localtime(d['escaneo']))}",
         "",
         "| Objeto | Ahora | Día | 7 días | Ventas/día | Qué pasa |",
         "|---|---:|---:|---:|---:|---|"]
    for r in filas:
        dia_txt = f"{r['dia']:+.0f} %" if r["dia"] is not None else "—"
        sem_txt = f"{r['semana']:+.0f} %" if r["semana"] is not None else "—"
        ventas_txt = (f"{r['ventas']:,.0f}".replace(",", ".")
                      if r["ventas"] is not None else "—")
        L.append(f"| {r['nombre']} | {oro(r['ahora'])} | {dia_txt} | {sem_txt} | "
                 f"{ventas_txt} | {', '.join(r['avisos'])} |")
    L += ["", "---", "",
          "Precios mínimos listados, no precios de venta. Ventas/día es una estimación de Everlook.",
          f"Panel: https://vizcoche.github.io/wow-forever-mercado/", ""]
    salida.write_text("\n".join(L), encoding="utf-8")

    print(f"{len(filas)} alertas → {salida}")
    for r in filas[:5]:
        print(f"  {r['nombre'][:30]:<30} {'; '.join(r['avisos'])}")
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("hay=true\n")


if __name__ == "__main__":
    main()
