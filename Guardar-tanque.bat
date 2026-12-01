@echo off
rem Guarda una captura del equipo con la spec puesta y regenera la ficha visual.
rem Antes: ponte la spec en el juego y sal al menu de personajes (o desconecta).
cd /d "%~dp0"

echo Guardando captura: Feral tanque
python scripts\personaje.py --captura --spec feral-tank-druid --sin-cache --refrescar
python scripts\ficha_visual.py

start "" "wiki\personajes\vizcoche-ojosdeweber.html"
