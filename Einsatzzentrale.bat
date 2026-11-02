@echo off
rem Operation Zeitdrift - Einsatzzentrale starten (Doppelklick)
rem Oeffnet das Fenster mit Missionen, Lagekarte, Tests, Hinweisen und Abschlussbericht.
rem Lehrkraft: Einsatzzentrale.bat --demo  (Live-Demo Mission 1)
chcp 65001 >nul
cd /d "%~dp0"

python -c "import pygame, numpy, matplotlib, coverage" >nul 2>nul
if errorlevel 1 goto fehlt

start "" /D "%~dp0einsatzzentrale" pythonw -m sim.radar_sim %*
exit /b 0

:fehlt
echo.
echo  OPERATION ZEITDRIFT - Die Batterie ist noch nicht einsatzbereit.
echo.
python einsatzzentrale\einsatz.py check
if errorlevel 9009 (
    echo  Python wurde nicht gefunden. Frag deine Lehrkraft.
)
echo.
echo  Fehlende Pakete installierst du mit:
echo      python -m pip install -r einsatzzentrale\requirements.txt
echo.
pause
