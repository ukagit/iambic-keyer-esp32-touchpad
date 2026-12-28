# Entwicklung und Testprotokoll · Version 1.0

## Vom Paddle zum Zeichen

Die Hauptschleife in main.py liest die Touchflächen und die mechanischen Kontakte. Iambic merkt sich Paddle-Ereignisse und schaltet nacheinander zwischen Prüfung, Tastung und Elementpause. Modus B erfasst weitere Eingaben bereits während der Tastung. Ein praktischer Vergleich ist das gemeinsame Drücken beider Paddles mit anschließendem Loslassen während eines Elements.

PaddleDecoder erhält Beginn und Ende der selbst gegebenen Elemente. Nach etwa 1,9 Pauseneinheiten wird das Zeichen ausgewertet, nach 4,9 ein Leerzeichen ergänzt. Diese Schwellen dienen der Erkennung. Sie sind keine Sollwerte für die Sendepausen. Der Decoder wertet keine empfangenen Audiosignale aus.

ModeCommand verarbeitet die Zeichen im Menü. Im Normalbetrieb schreibt Ticker den laufenden Text auf das OLED und den seriellen Ausgang. Player gibt Speichertexte und akustische Antworten aus. TxGate gibt GPIO4 nur bei aktivierter Freigabe und angeforderter Tastung frei. Die Menüantworten bleiben lokal.

## Zeitmaß

Bei 50 Prozent Gewichtung und einem Verhältnis von 3,0 gilt für eine Einheit 1200 ms geteilt durch WPM. Bei 18 WPM ergeben sich rund 66,7 ms für einen Punkt und 200 ms für einen Strich. Die Pause zwischen Elementen beträgt eine Einheit, zwischen Buchstaben drei und zwischen Wörtern sieben.

Die manuelle Tastung berücksichtigt Gewichtung und Verhältnis und normiert auf das Referenzwort PARIS. Der automatische Player verwendet gerundete Millisekunden und das Standardverhältnis 3 zu 1. Bei abweichenden L- oder R-Werten kann CQ anders klingen als die manuelle Eingabe.

## Einstellungen und Dateien

main.py lädt json_iambic.json und übernimmt anschließend den gültigen Datensatz mit der höchsten laufenden Nummer aus wk_settings_a.json und wk_settings_b.json. S speichert Änderungen abwechselnd in den beiden Dateien und liest den geschriebenen Stand zur Kontrolle zurück. Bei identischen Einstellungen entfällt der Schreibvorgang. Die Dateinamen bleiben aus Kompatibilitätsgründen erhalten.

Gespeichert werden WPM, Modus, Verhältnis, Gewichtung, Tonfrequenz, Lautstärke, Tonstatus und Decoderansicht. Die TX-Freigabe startet immer aus. CQ-Texte und Touchschwelle kommen aus der Basisdatei. keyer.py und die älteren Demonstrationsprogramme sind keine Bestandteile des Startpfads.

## Entwicklungsstand

- 0.967 war der Stand der vorliegenden Repository-Kopie. Auf dem verwendeten Gerät lief bereits 0.976 mit großer Schrift und mechanischen Paddle-Eingängen.
- In den 0.99x-Versuchen wurden Bedienung, Decoder, Speicher, TX-Freigabe und Tune schrittweise erprobt. Die eigenständige 1.0 RC1 lief auf dem Referenzgerät. Für 1.0 wurde nur die Versionsanzeige angepasst.
- Die getrennten 1.1-RAM-Versuche zeigten, dass die direkte serielle Verbindung zu Fldigi möglich war. Beim Verbinden wurde GPIO0 jedoch als LOW gelesen. Außerdem war die Wiederaufnahme nach einem Paddle-Abbruch unzuverlässig. Die genaue elektrische Ursache wurde nicht nachgewiesen.
- Seit der Entscheidung für 1.0 bleibt der ESP32 ein eigenständiger Keyer. WinKeyer, PC-Bridge, Command K, Bluetooth, Bot und der frühere Zeitabgleich C sind nicht Teil des laufenden Programms. Der Pico mit Zephyr ist ein separates Projekt.

## Regressionstest

Im Projektordner auf dem PC ausführen. Das Verzeichnis tests enthält die 32 Tests für Version 1.0. Das ältere test_wpm_timing.py im Hauptverzeichnis ist davon unabhängig.

```bash
python3 -m unittest discover -s tests -v
```

Die Softwaretests decken unter anderem Menü, Timing, Decoder, gespeicherte Einstellungen und Freigabelogik ab. Die Prüfung am Gerät ergänzt sie.

| Schritt bei abgezogenem KEY | Erwartung |
|---|---|
| Kaltstart mit freien Paddles | DL2DBG 1.0, TX OFF |
| Touch und mechanisches Paddle einzeln prüfen | DIT und DAH, keine dauernde Wiederholung nach Loslassen |
| CQ wählen, starten und antippen | Text beginnt und bricht ab |
| W ändern, S geben und neu starten | Tempo bleibt, TX ist gesperrt |
| I und ein einzelnes E, dann I und erneut E | Nur bei Freigabe erscheint ein Tastimpuls am Ausgang |
| Bei Freigabe T öffnen, DAH starten, DIT stoppen | Träger stoppt. Bei erneutem Start endet er nach spätestens etwa fünf Sekunden in der laufenden Schleife |
