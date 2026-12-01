@echo off
rem Actualiza la ficha del personaje y la abre en el navegador. Doble clic.
cd /d "%~dp0"

echo Generando la ficha visual...
python scripts\ficha_visual.py

if exist "wiki\personajes\vizcoche-ojosdeweber.html" (
  start "" "wiki\personajes\vizcoche-ojosdeweber.html"
) else (
  echo No se ha podido generar la ficha. Comprueba que Python esta en el PATH.
  pause
)
