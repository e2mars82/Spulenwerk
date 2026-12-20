# Versionsverlauf von Spulenwerk

## 1.14.0

- Auf Touchscreens wechselt eine Wischgeste zwischen Bestand und AMS. Beide Ansichten unterstützen mehrere Materialien per Checkbox.
- Belegte AMS-Fächer zeigen die Restmenge mit direktem Zugriff auf die Spulendetails.
- Die Live-Ansicht zeigt das vergrößerbare Vorschaubild aus der Druckdatei, sofern vorhanden.
- Der Verbrauch wird erst bei Druckende gebucht. Bei Abbruch oder Fehler zählen die abgeschlossenen Schichten, sofern sich der Verbrauch eindeutig zuordnen lässt.

## 1.13.0

- AMS zeigt einen ausgewählten Drucker mit Live-Status. Bei vorhandener FTPS-Druckdatei erscheinen virtuelle Verbrauchswerte je Layer, Filament und Fach. Eine manuelle Zuordnung für den laufenden Auftrag ist möglich.
- Material, Farbe und Hersteller lassen sich im aktiven Bestand kombinieren. Die Trennlinie in der AMS-Ansicht und im Fachdialog ist verschiebbar.
- Prüffälle lassen sich zurückstellen, wieder öffnen oder ohne Bestandsänderung abschließen.
- Die obere Navigation enthält Bestand und AMS. Das Dropdown-Menü zeigt Symbole und enthält die Historie unter Einstellungen.

## 1.12.1

- Die Hauptnavigation zeigt Bestand, AMS und Historie. Unter Menü → Einstellungen findest du Geräte, Daten, Spulentypen und ebenfalls die Historie. Papierkorb und Abmelden sind direkt im Menü erreichbar.

## 1.12.0

- Zwei Spulen nebeneinander auf dem Handy. Kennzahlen und Filter lassen sich getrennt einklappen. Das Gerät merkt sich die Ansicht.
- Der AMS-Fachdialog zeigt links Hersteller, Farbe und passende Spulen, rechts die gefilterte Auswahl und die Fachbelegung. Ziehen funktioniert in beide Richtungen.
- NFC-Scans im geöffneten Fachdialog ordnen die aktive Spule direkt zu. Unbekannte oder archivierte Tags ändern die Belegung nicht.

## 1.11.3

- Reparaturmodus und Portprüfung aus dem Installationsskript entfernt. Die Versionsabfrage liest die installierte Datei direkt im Container.
- Der Waagendienst startet einmal beim Serverstart. Bei einem Konflikt bleibt die Weboberfläche verfügbar.

## 1.11.2

- Ein belegter TCP-Port 8443 blockiert den Start der Weboberfläche nicht mehr. Der Waagendienst meldet den Konflikt unter Geräte und versucht den Start alle 30 Sekunden erneut.
- Der Installer kann ältere Installationen mit diesem Startfehler über `--repair` ohne Waagendienst starten. Nach Freigabe des Ports aktiviert `--enable-scales` den Dienst wieder.

## 1.11.1

- Das Spulenwerk-Symbol erscheint im Browser-Tab.
- Pro Drucker stehen bis zu vier AMS-HT-Einheiten nebeneinander. Weitere Einheiten folgen in der nächsten Zeile.

## 1.11.0

- Eigener AMS-Reiter mit farbigen Fächern je Drucker, AMS HT und externen Spulen.
- Aktive Rollen suchen und per Drag-and-drop oder Antippen zuordnen. Über das Stiftsymbol lassen sich Zuordnungen bearbeiten oder lösen.
- Schutz vor Doppelbelegung, laufenden Drucken und versehentlichen Änderungen an Fächern mit geplantem Verbrauch.

## 1.10.0

- Automatische Suche nach Bambu-Druckern beim Einrichten und Bearbeiten eines Profils. Der Server empfängt 45 Sekunden lang lokale Geräteankündigungen über UDP.
- Übernahme von Name, Modell, IP und Seriennummer nach Auswahl. Abgleich mit dem TLS-Zertifikat vor der MQTT-Anmeldung.
- Manuelle Einrichtung und gespeicherte Druckerprofile bleiben verfügbar.

## 1.9.1

- Der Druckerassistent kann die Seriennummer über das TLS-Zertifikat der angegebenen Drucker-IP auslesen. Die Erkennung sendet keinen LAN-Zugangscode.
- Bei erfolgreicher Erkennung prüft Spulenwerk das gemerkte Zertifikat bereits vor der ersten MQTT-Anmeldung. Eine manuelle Eingabe bleibt möglich.

## 1.9.0

- Optionale parallele Live-Überwachung mit MQTT/TLS, automatischem Wiederverbinden und ausschließlich lesendem Druckerzugriff.
- Druckstatus, Restzeit, Temperaturen, AMS-Fächer und externe Spulen im Gerätebereich.
- Spulen je Drucker zuordnen, einmalige Slicer-Mengen oder optionale AMS-Schätzungen buchen und unklare Abschlüsse in der Historie prüfen.

## 1.8.1

- Die Webansicht zeigt Gewichte einschließlich Nettogesamtbestand und Live-Wägungen in ganzen Gramm. Die Summe wird erst nach dem Addieren gerundet.
- Unveränderte Gewichtsfelder behalten beim Speichern die ursprüngliche Milligrammgenauigkeit. Preise und Filamentdurchmesser behalten ihre Nachkommastellen.

## 1.8.0

- Mehrfachauswahl im Papierkorb mit gemeinsamer Wiederherstellung und endgültigem Löschen. Die Bestätigung nennt Spulen mit bereits belegter Tag-ID.
- Automatischer Abruf bei abweichendem Waagenbestand über den vorhandenen Steuerkanal.
- Unabhängige Wiegungen bei parallelen Änderungen übernehmen und erneute Übertragungen nach verlorener Bestätigung erkennen.

## 1.7.0

- Mehrere Spulen einzeln oder über alle aktuellen Treffer auswählen, gemeinsam archivieren, aktivieren oder in den Papierkorb verschieben.
- Herstellerfilter und alphabetische Sortierung in beide Richtungen.
- Gemeinsame Versionsprüfung und Speicherung der Auswahl in einer Datenbanktransaktion.

## 1.6.0

- Fotos pro Spule mit Kamera, Bildauswahl, Galerie und Vorschau im Bestand sowie nach dem NFC-Scan.
- Fotos und Vorschaubilder in der SQLite-Sicherung, automatische Entfernung beim endgültigen Löschen.
- Signierte Android-App 1.1.0 im angemeldeten Bereich unter Daten. Drei-Punkte-Menü, Kamera und Galerie in der App.

## 1.5.0

- Papierkorb für aktive und archivierte Spulen, sofortige Freigabe der NFC-Kennung und Wiederherstellung mit oder ohne Tag.
- Einzelnes oder gemeinsames endgültiges Löschen mit Bestätigung und Prüfung auf zwischenzeitliche Änderungen. Gelöschte Rollennummern werden nicht erneut vergeben.
- Android-Begleitapp 1.0.0 mit nativem NFC-Leser und eingebetteter Weboberfläche.

## 1.4.0

- NDEF-Links öffnen vorhandene Rollen oder die Neuanlage mit Kennung, auch nach einer Anmeldung.
- Direkter Web-NFC-Scan und Schreiben auf leere NDEF-Tags für unterstützte Android-Browser.
- Handy-Link auf vorhandenen Tags über Waage 6.5 schreiben. Die Umstellung ist separat zu bestätigen.
- Optionale Windows-Startdateien für Heimnetz und HTTPS. Der bisherige lokale Start bleibt erhalten.

## 1.3.1

- „Bearbeiten“ öffnet den Rolleneditor direkt auf jeder Rollenkarte im Bestand und im Archiv.

## 1.3.0

- Fixierte Navigation auf allen Seiten. Im Bestand bleiben Überschrift, Kennzahlen, Suche, Filter und Sortierung sichtbar.
- Hersteller und Materialien aus allen gespeicherten Produkten und übernommenen Waagenlisten stehen bei der Rollenpflege zur Auswahl.
- Spulentypen zentral mit Leergewicht verwalten und an alle gekoppelten Waagen verteilen. Migration 7 übernimmt vorhandene Typen.

## 1.2.2

- Die WebUI prüft alle drei Sekunden den Datenstand und übernimmt Änderungen an Rollen, Historie, Prüffällen und gespeicherten Druckerdaten.
- Filter, offene Eingaben und die ausgewählte Waage bleiben erhalten. Datenbankmigration 6 ergänzt die Änderungserkennung.

## 1.2.1

- Abschnitt „Manuelle Buchungen“ mit manueller Wiegung und Drucksimulation aus der Geräteansicht entfernt. Die Rollenverwaltung und bisherige Buchungen bleiben erhalten.

## 1.2.0

- Waagen ab Firmware 6.3 einzeln auswählen, benennen und über ihre bestehende TLS-PSK-Kopplung steuern.
- Live-Anzeige für Brutto, Netto, NFC, Akkustand, Firmware und Uhrzeit. Getrennte Aufträge für Tara, Messung, Rollenbestand und NFC-Schreibzugriff.
- Spulentyp, Anzeige, LED, Kalibrierfaktor und sofortigen Bestandsabgleich vom Server aus steuern.
- Die gekoppelte Waage erhält die UTC-Systemzeit des Servers. Die lokale Anzeige rechnet in MEZ oder MESZ um.
- Datenbankmigration 5 ergänzt die Anzeigenamen. Bestehende Geräteschlüssel bleiben erhalten.

## 1.1.1

- Eine Waage ab Firmware 6.2 kann ihren eigenen Zugang über den TLS-Geräteport widerrufen. Rollen und Buchungen bleiben erhalten.
- Der Integrationstest prüft die Ablehnung fremder Zielpfade, den Rollenerhalt und die Sperre des alten Schlüssels.

## 1.1.0

Erste explizit nummerierte Serverversion. Die Versionsnummer der ESP32-Firmware wird unabhängig davon geführt.

- Windows-Start mit eigener Python-Umgebung, Browserstart und optionalem Selbsttest.
- Vorhandenes Pairing für Waagen mit Firmware 6.1 um die Auswahl des Vorrangs beim Erstimport ergänzt.
- Vorschau der synchronisierbaren NFC-Rollen, Gewichte, Auswahllisten, Datenmenge und Fehlerstatus.
- Vorheriges Gewicht nach Buchungen auf dem Server aktualisiert. Der Import setzt die unbekannte Originalfüllmenge nicht mehr auf das Restgewicht.
- SQLite-Migration 4 für den Waagenstatus, den Erstimport und die Gewichtshistorie.

## Früherer Stand ohne Versionsnummer

- Rollenverwaltung, Historie, lokale Anmeldung, CSV-Export und Sicherung.
- Assistent für Bambu-Lab-Drucker, MQTT-Statusabfrage und manuelle Verbrauchsbuchung.
- ESP32-Pairing mit Fingerabdruck, PIN, individuellem Geräteschlüssel und bidirektionalem Bestandsabgleich.
