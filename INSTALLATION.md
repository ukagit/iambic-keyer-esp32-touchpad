# Installation und Wiederherstellung

Erprobt mit einem klassischen ESP32, MicroPython 1.24.1 und CP2102 unter Linux. Alle Befehle laufen im Projektverzeichnis auf dem PC. Vor dem Test Funkgerät ausschalten, KEY abziehen, serielle Programme schließen und Paddles loslassen.

## Port wählen und sichern

Im aktiven Python-venv bei Bedarf mit `python -m pip install mpremote` das Werkzeug installieren. Den Keyer über seine Seriennummer identifizieren. Ein IC-7300 kann ebenfalls als CP2102 erscheinen.

```bash
ls -l /dev/serial/by-id/
port=/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0
mpremote connect "$port" fs ls
```

Den Beispielpfad gegebenenfalls anpassen. Bei einem vorhandenen Keyer die Dateien vor Änderungen sichern. Bei einem leeren Board direkt mit der Ersteinrichtung fortfahren.

```bash
backup=$(mktemp -d "$HOME/esp-keyer-backup.XXXXXX")
echo "$backup"
mpremote connect "$port" fs cp :main.py "$backup/main.py"
mpremote connect "$port" fs cp :json_iambic.json "$backup/json_iambic.json"
```

Falls vorhanden auch wk_settings_a.json und wk_settings_b.json auf dieselbe Weise sichern. Bei einem Fehler erst die Sicherung prüfen.

## Ersteinrichtung auf einem leeren MicroPython-Dateisystem

Nur auf einem neuen Board die Beispielkonfiguration übertragen. Auf dem bestehenden Gerät die persönlichen Dateien beibehalten. Die Beispieltexte enthalten DL2DBG. Die erste Zeile ist eine JSON-Zeichenkette mit einem JSON-Objekt darin. Diese doppelte Kodierung wird von main.py erwartet.

```bash
mpremote connect "$port" fs cp ssd1306.py writer.py freesans20.py json_iambic.json :
```

## RAM-Test und dauerhaftes Update

```bash
mpremote connect "$port" run main.py
```

Startanzeige, beide Paddles, Menü und TX OFF prüfen. S schreibt auch im RAM-Test Einstellungen. Mit Strg+C beenden. Nach erfolgreichem Test nur das Startprogramm aktualisieren und zurücklesen.

```bash
check=$(mktemp)
mpremote connect "$port" fs cp main.py :main.py &&
mpremote connect "$port" fs cp :main.py "$check" &&
cmp main.py "$check" && echo "Kopie geprüft"
```

USB-Strom kurz trennen. Die Firmware startet jetzt selbständig. Für einen Rückweg im selben Terminal die gesicherte Version kopieren und erneut neu starten.

```bash
mpremote connect "$port" fs cp "$backup/main.py" :main.py
```

## Eigene CQ-Texte

Die gesicherte Konfiguration als Vorlage verwenden. Beispiel für eine neue lokale Datei, mit Platzhalter für das eigene Rufzeichen.

```bash
python - "$backup/json_iambic.json" <<'PY'
import json, sys
from pathlib import Path
cfg = json.loads(json.loads(Path(sys.argv[1]).read_text()))
call = "MEINCALL"
if call == "MEINCALL": raise SystemExit("Zuerst das eigene Rufzeichen eintragen")
cfg["cq_txt_liste"] = ["CQ CQ DE " + call + " " + call + " K", "TU 73"]
Path("cq-lokal.json").write_text(json.dumps(json.dumps(cfg)))
PY
```

Nach Kontrolle mit `mpremote connect "$port" fs cp cq-lokal.json :json_iambic.json` übertragen und neu starten. Zulässig sind A–Z, Ziffern, Leerzeichen und `/ ? . , =`. Andere Zeichen ersetzt die Textausgabe durch Fragezeichen.
