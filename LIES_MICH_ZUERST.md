# Operation Zeitdrift – Lies mich zuerst

Du bist Teil der Technik-Crew einer Abwehrbatterie. Die Feuerleitsoftware steckt voller Fehler.
In elf Missionen findest du sie, beweist sie mit Tests und reparierst sie. Du arbeitest allein
und in deinem Tempo – der Fortschritt bleibt gespeichert.

## Loslegen in 3 Schritten

1. **ZIP entpacken** – an einen Ort, an dem du schreiben darfst, z. B. `Dokumente\operation-zeitdrift`.
   Nicht direkt aus dem ZIP heraus starten.

2. **Doppelklick auf `Einsatzzentrale.bat`.** Das Fenster der Einsatzzentrale öffnet sich.
   (Erscheint „Der Computer wurde durch Windows geschützt“: *Weitere Informationen* →
   *Trotzdem ausführen*.) Wähle zuerst **SYSTEMCHECK** – bei „Batterie einsatzbereit.“ passt alles.

3. **Ordner in VS Code oder PyCharm öffnen** und mit `notebooks/m0_grundausbildung.ipynb` beginnen.
   Fragt der Editor beim ersten Ausführen einer Zelle, ob er `ipykernel` installieren soll: Ja.
   **Nur in PyCharm, einmalig:** Rechtsklick auf den Ordner `src` → *Mark Directory as* →
   *Sources Root*, dasselbe für `einsatzzentrale`. Dann kennt PyCharm `feuerleitung` und schlägt
   beim Tippen Funktionen und Felder vor (z. B. bei `Radarmeldung(`). VS Code ist schon eingestellt.

Später weitermachen: wieder `Einsatzzentrale.bat` und den Editor öffnen. Dann geht es sofort los.

## Die Einsatzzentrale

Alles Wichtige erreichst du im Fenster der Einsatzzentrale – mit Maus oder Pfeiltasten und ENTER:

| Menüpunkt | Wozu |
|---|---|
| **MISSIONEN** | Missionen fliegen: Briefing, Radar, Analyse. Im Briefing öffnet **N** das passende Notebook. |
| **LAGEKARTE** | prüft alles automatisch: Punkte, Rang, vorläufige Note – und schaltet die nächste Mission frei |
| **EIGENE TESTS** / **ALLE TESTS** | deine Tests (bzw. alle Tests) ausführen |
| **HINWEIS** | nächster Hinweis zu einem Fehler, z. B. M1 (ab Stufe 2 kostet er Punkte) |
| **SYSTEMCHECK** | prüft, ob Python und alle Pakete bereit sind |
| **ABSCHLUSSBERICHT** | Abschlussbericht und Abgabe-ZIP erstellen |
| **BERICHT ANSEHEN** | den Abschlussbericht im Browser öffnen |

Das Fenster kann offen bleiben, während du im Code reparierst: Jede Mission lädt deinen
aktuellen Code neu.

## Was liegt wo?

| Ordner | Inhalt |
|---|---|
| `notebooks/` | deine Aufträge, Mission 0 bis 12 |
| `src/feuerleitung/` | die fehlerhafte Software – **hier reparierst du** |
| `tests/eigene/` | deine Tests – **hier schreibst du**. Jede Testdatei kannst du auch direkt starten (Run-Knopf), in VS Code zusätzlich im Test-Explorer (Kolben-Symbol). |
| `csharp/` | Bonusmission „Zweite Front“ (freiwillig) |
| `einsatzzentrale/` | Simulator und Prüfsystem – nicht verändern |

## Spielregeln

- **Kein Fix ohne Beweis:** erst ein Test, der den Fehler zeigt (rot), dann der Fix (grün), dann
  die Mission im Simulator erneut fliegen.
- Den Ordner `einsatzzentrale/` und `tests/vorgegeben/` **nicht verändern** – sonst meldet die
  Einsatzzentrale „Prüfsystem verändert“ und es gibt keine Wertung.
- Bonus: Committe jeden Fix einzeln mit Git, Nachricht `Fix MX: …` (Test und Fix im selben Commit).

## Typische Probleme

| Problem | Lösung |
|---|---|
| Doppelklick zeigt „Batterie ist noch nicht einsatzbereit“ | Es fehlt ein Paket. Im Terminal im Projektordner: `python -m pip install -r einsatzzentrale/requirements.txt` |
| „Python wurde nicht gefunden“ | Frag deine Lehrkraft – Python muss im PATH sein. |
| Fenster geht sofort wieder zu | Die Fehlermeldung steht in `einsatzzentrale\.einsatz\simulator.log` – zeig sie deiner Lehrkraft. |
| „Prüfsystem verändert – Wertung ungültig“ | Du hast eine geschützte Datei geändert. Mit `git checkout -- <datei>` zurückholen. |
| Editor unterstreicht `from feuerleitung import …` rot, keine Vorschläge beim Tippen | VS Code: den ganzen Projektordner öffnen (*Datei → Ordner öffnen*), nicht nur ein Notebook. PyCharm: `src` und `einsatzzentrale` als *Sources Root* markieren (siehe oben). |
| Notebook öffnet sich nicht mit **N** | Notebook in VS Code oder PyCharm selbst öffnen (Ordner `notebooks`). |
| Abschlussbericht zeigt „0/6 Abschnitte“, obwohl alles ausgefüllt ist | Notebook speichern (Strg+S) und den Bericht neu erstellen – geprüft wird die gespeicherte Datei. |
| Testabdeckung unter 80 % | Nur mit Reproduktionstests bleibt Code ohne Fehler ungetestet (z. B. `feuerleitrechner.py`). Schreib dafür eigene Tests in `tests/eigene/`. |

## Abgabe

Am Ende in der Einsatzzentrale **ABSCHLUSSBERICHT** wählen.
Es entstehen `abschlussbericht.html` und `abgabe_<name>.zip`. Die ZIP-Datei lädst du auf die
Lernplattform hoch.
