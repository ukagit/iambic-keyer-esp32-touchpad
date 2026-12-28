# DL2DBG · Iambic Keyer 1.0 für ESP32

Ein eigenständiger CW-Keyer mit Touchflächen, mechanischem Paddle und OLED. Beim Üben zeigt das Display die selbst gegebenen Zeichen an. Im Funkbetrieb tastet GPIO4 über einen Optokoppler den KEY-Eingang. Nach dem Einschalten ist der Ausgang gesperrt.

![Keyer im Gehäuse](keyer_dose.jpg)

[Installation und Sicherung](INSTALLATION.md) · [Technik und Entwicklung](TECHNIK.md) · [Frühere Anleitung](README-legacy.md)

## Die ersten fünf Minuten

1. Funkgerät ausschalten und KEY-Leitung abziehen. Paddles beim Start loslassen. Auf dem OLED erscheinen kurz **DL2DBG 1.0** und **TX OFF**.
2. DIT und DAH einzeln geben. Dann `... --- ...` mit Zeichenpausen morsen. Auf dem OLED und am seriellen Ausgang erscheint SOS.
3. Fehlt der Mithörton, Command antippen und **O** geben. Bei Lautstärke 0 mit **V** und DAH erhöhen. Die mitgelieferte Beispielkonfiguration startet mit ausgeschaltetem Mithörton.
4. Zum Üben mit 18 WPM Command antippen und **W** morsen. Mit DIT und DAH das Tempo einstellen. Command erneut antippen. Zum dauerhaften Speichern Command antippen und **S** morsen.
5. Vor dem ersten QSO den Ausgang am Optokoppler prüfen. Erst dann das Funkgerät anschließen. Mit Command und **I** den Ausgang freigeben. Ein weiteres **I** im Command-Menü sperrt ihn wieder.

**TX ON** gibt den Ausgang frei. Ein Dauerton zum Abstimmen entsteht erst mit Tune und DAH. Die Anzeige zeigt den Softwarezustand, keine Messung am Ausgang.

## Zwei Tasten, zwei Menüs

**WPM** durchläuft bei vorhandenen Texten die Ansichten Normal → CQ → Tempo → Normal. In CQ blättert DAH zum nächsten Text. DIT startet den angezeigten Text nach dem Loslassen. Ein Paddle-Druck bricht die Ausgabe ab. Im Tempomenü verringert DIT die Geschwindigkeit und DAH erhöht sie. Ohne gespeicherte Texte öffnet die Taste direkt das Tempomenü.

**Command** im Leerlauf kurz berühren, loslassen und auf die Menüanzeige warten. Dann den Befehl als Morsezeichen geben. Bei Einstellwerten ändert jeder einzelne Druck auf DIT oder DAH den Wert um eine Stufe. Command beendet die Einstellung. Nach etwa zehn Sekunden ohne Bedienung schließt das Menü.

| Befehl | Morse | Funktion |
|---|---|---|
| A / B | `.-` / `-...` | Iambic A oder B wählen |
| M | `--` | Aktuellen Modus ausgeben |
| W | `.--` | 10 bis 50 WPM |
| F | `..-.` | Mithörton von 200 bis 1500 Hz in 10-Hz-Schritten |
| V | `...-` | Lautstärke von 0 bis 30 |
| O | `---` | Mithörton ein oder aus |
| L | `.-..` | Gewichtung von 10 bis 90 Prozent |
| R | `.-.` | Verhältnis DAH zu DIT von 1,3 bis 6,0 in Schritten von 0,1 |
| H | `....` | Nur Gewichtung und Verhältnis auf 50 Prozent und 3,0 zurücksetzen |
| D | `-..` | Unbekannte Zeichen als Muster mit & oder nur als & anzeigen |
| / | `-..-.` | Übersicht einblenden |
| I | `..` | TX freigeben oder sperren |
| T | `-` | Tune öffnen, nur bei TX ON |
| S | `...` | Einstellungen speichern, Rückmeldung SAVE OK oder SAVE ERROR |
| X | `-..-` | Menü verlassen |

**Wert abfragen** — Im Command-Menü zuerst `?` (`..--..`) geben, eine Zeichenpause lassen und danach M, W, F, V, L, R, O, D oder I morsen. Beispiel `?I` fragt die TX-Freigabe ab, ohne sie zu ändern.

**Tune** — Nach T beide Paddles loslassen. Bei `T OFF DAH=start` startet DAH den Träger. Er bleibt nach dem Loslassen aktiv. DIT stoppt ihn, Command verlässt Tune. Die laufende Software beendet den Träger nach fünf Sekunden. Diese Zeitbegrenzung schützt nicht bei einem Programmstillstand. Bei unerwarteter Dauertastung KEY trennen. Nach Tune die allgemeine Freigabe mit `?I` prüfen.

## Anschlüsse der Version 1.0

| Funktion | GPIO | Hinweis |
|---|---|---|
| Touch DIT / DAH | 32 / 33 | Berührung bei Messwert kleiner oder gleich threshold_key |
| Mechanisch DIT / DAH | 0 / 2 | Interner Pull-up, Kontakte gegen GND |
| Command / WPM | 27 / 14 | Touch, feste Schwelle 201 |
| OLED SCL / SDA | 18 / 19 | SSD1306, 128 × 32, I²C 1, 400 kHz |
| Mithörton | 12 | PWM |
| KEY | 4 | Aktiv HIGH, über Optokoppler |

[Verdrahtung des ursprünglichen Aufbaus](verdrahtung.png) · [Optokoppler](optocopler.jpg). Für die mechanischen Paddles gilt die Tabelle oben. GPIO25 und GPIO26 sind in Version 1.0 nicht vorgesehen.

## Wenn etwas nicht funktioniert

| Beobachtung | Prüfung |
|---|---|
| Fortlaufende Punkte | KEY trennen. Fldigi und serielle Programme schließen. Mechanisches Paddle abziehen und GPIO0 prüfen. Beim Versuchsaufbau wurde dieser Eingang beim Öffnen des Ports LOW. |
| Kein Ton, aber Text sichtbar | Mit ?O und ?V den Tonstatus und die Lautstärke prüfen. |
| Ton hörbar, keine Tastung | ?I prüfen, dann GPIO4 und Optokoppler bei abgezogenem KEY messen. |
| Falsches Rufzeichen im CQ | Vor der ersten Aussendung die Texte in json_iambic.json anpassen. |
| Display bleibt leer | SCL und SDA sowie ssd1306.py prüfen. Fehlende Schriftmodule führen zur kleinen Standardschrift. |

Der ESP32 arbeitet nach dem Start ohne PC. Der separate WinKeyer ist für einen Raspberry Pi Pico mit Zephyr geplant. Die experimentellen USB-Betriebsarten gehören nicht zu dieser Version.
