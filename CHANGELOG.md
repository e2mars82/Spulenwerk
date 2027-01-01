# Versionsverlauf von Spulenwerk

## 1.27.0

- Ab Waagenfirmware 7.2 koppelt „Waage + AMS“ beide Funktionen mit einer PIN und einem Geräteschlüssel.
- Bereits gekoppelte Waagen lassen sich separat für AMS freischalten. Die automatische Datenbankmigration belässt vorhandene Berechtigungen unverändert.
- Das Entfernen der gemeinsamen Kopplung beendet auch den AMS-Zugriff. Standalone-Terminals behalten ihre eigenen Zugänge.

## 1.26.1

- Papierkorb steht im Hauptmenü zwischen App herunterladen und Abmelden, mit Trennlinien oben und unten.
- Stummgeschaltete HMS-Regeln werden serverseitig vollständig von der Android-Benachrichtigungsschnittstelle ausgeschlossen, auch bei älteren Clients, die ausdrücklich stumme Meldungen anfragen. Dadurch können sie nicht als neue System- oder gespiegelte Uhrbenachrichtigung erscheinen.
- Die Glocke enthält getrennte Ansichten „Wichtige Meldungen“ und „Stumme HMS“. Stumme Einträge bleiben im Verlauf und zählen nicht zur Anzahl der ungelesenen wichtigen Meldungen. Lesen und Blättern sind getrennt möglich; „Alle löschen“ umfasst beide Verläufe.
- Normale HMS, offene Prüffälle, Druckerfehler, Druckabschlüsse und andere bestehende wichtige Meldungen bleiben erhalten. Die vorhandene Android-App 1.4.0 kann weiterverwendet werden.
- Linux-Dateirechte und Docker-Korrektur aus 1.25.1 sowie Dashboard und neuen Eingabefunktionen bleiben erhalten.

## 1.26.0

- Neuer Hauptreiter Dashboard mit allen eingerichteten Druckern: Live-Status, Druckvorschau, Auftrag, Fortschritt, Layerstand, Restlaufzeit und erwartetes Druckende.
- Materialverbrauch bisher und geplant aus der vorhandenen Layeranalyse; laufende und erwartete Materialkosten auf Grundlage des Kaufpreises und der Originalfüllung zugeordneter Spulen. Mehrmaterialdrucke und erkannte Spulenwechsel werden aufgeschlüsselt. Fehlende Zuordnungen oder Preise werden gekennzeichnet. Keine Stromkostenschätzung.
- Standard-Originalfüllung von 1.000 g bei neu angelegten Rollen, weiterhin frei änderbar.
- Autovervollständigung für zuvor verwendete Farbnamen ab zwei Zeichen, ohne die freie Eingabe einzuschränken.
- Docker-Leserechte und Linux-kompatible ZIP-Dateirechte aus 1.25.1 bleiben erhalten. Android-App 1.4.0 unverändert.

## 1.25.1

- Docker-Start korrigiert: Programmdateien sind für den nicht privilegierten Container-Benutzer lesbar.
- ZIP-Archiv enthält explizite Unix-Dateirechte (0644 für Dateien, 0755 für Verzeichnisse und Installationsskript).

## 1.25.0

- Neuer NFC-Statusfilter im Bestand: Alle NFC-Status, Mit NFC und Ohne NFC; kombinierbar mit Status, Hersteller, Material und Restgewicht.
- Spulen ohne NFC-Kennung erhalten über Foto oder Spulengrafik ein orangefarbenes 45°-Band „Ohne NFC“. Nach erfolgreicher Zuordnung verschwindet es.
- Direkte NFC-Zuordnung beim Anlegen und Bearbeiten: Auf NFC-fähigen Geräten erscheint statt eines leeren Eingabefelds „NFC-Tag zuweisen“. Nach dem Scan wird die Kennung angezeigt; erst Speichern verknüpft den Tag mit der Spule. Bereits vergebene Kennungen werden abgelehnt. Manuelle Eingabe bleibt möglich.
- Helles Design zusätzlich zum dunklen Design, pro Browser beziehungsweise App-WebView gespeichert. Einstellungen → Darstellung & Konto → Design.
- Kompaktes Hamburger-Menü mit Einstellungen, App herunterladen und Abmelden; vier ausklappbare Einstellungsgruppen.
- Android-App bleibt bei Version 1.4.0: Die neue Oberfläche und NFC-Zuordnung kommen vom Server, der vorhandene native NFC-Leser wird weiterverwendet.

## 1.24.0

- Administration mit serverweiten HMS-Regeln, Kommentaren und normaler oder stummer Anzeige pro Fehlercode.
- Android 1.4.0 mit eigenem leisem Benachrichtigungskanal für HMS und ausklappbarer Beschreibung.
- „Alle löschen“ leert nach Bestätigung den gesamten persönlichen Benachrichtigungsverlauf einschließlich älterer Seiten. Offene Prüffälle bleiben erhalten.

## 1.23.10

- Beim Start eines neuen Drucks und bei „Erneut drucken“ fordert die Live-Überwachung den Gesamtstatus erneut an, auch bei gleicher Auftragskennung. Beim P1P gilt ein Mindestabstand von fünf Minuten.
- Leere MQTT-Felder löschen keine bekannten Dateinamen mehr. Später eintreffende Pfade und Druckplatten werden bei der Zuordnung und beim Verbuchen geprüft.

## 1.23.9

- Android 1.3.1 prüft die Erreichbarkeit von Spulenwerk beim Start, bei Rückkehr in die App und bei einem Netzwechsel. Das Offline-Bild erscheint auch bei aktivem Mobilfunk, wenn der Server nicht erreichbar ist.
- Bei einer Unterbrechung prüft die App im Vordergrund alle 15 Sekunden erneut. Eine geladene Ansicht bleibt dabei im Hintergrund erhalten.

## 1.23.8

- Android 1.3.0 zeigt bei fehlgeschlagenem Verbindungsaufbau eine lokal gespeicherte Illustration der gebrochenen Filamentrolle. Erneut verbinden oder die Serveradresse direkt anpassen.
- Am Seitenanfang nach unten ziehen und loslassen, um die gesamte Webansicht neu zu laden. Auch auf der Fehlerseite möglich.
- Die neue APK ist nach der Anmeldung über das Menü verfügbar.

## 1.23.7

- Die Kennzahl Lagerwert summiert die anteiligen Kaufpreise der aktiven Rollen anhand der gebuchten Restmenge. Bei fehlenden Angaben zeigt sie an, wie viele Rollen berücksichtigt sind.

## 1.23.6

- Die Bestandskacheln zeigen bei zugeordneten Spulen den Druckernamen und das AMS-Fach oder den externen Eingang. Die Anzeige folgt der gespeicherten Zuordnung auch bei ausgeschaltetem Drucker.

## 1.23.5

- Die Live-Überwachung fordert beim Start nach Bestätigung des MQTT-Statuskanals pro Drucker einmalig den Gesamtstatus mit `pushall` an. Bei schnellen Wiederverbindungen werden Anfragen für fünf Minuten begrenzt.
- Auch nachgereichte Druckdaten können den G-Code-Abruf und die Verbrauchsberechnung auslösen. Ohne Antwort bleiben laufende Statusmeldungen nutzbar.

## 1.23.4

- Ein laufender Druck kann nach einem Serverneustart den Verbrauch pro Layer, die Druckvorschau und die Layergrafik aus dem Datenverzeichnis wiederherstellen.
- Bei passender Auftrags-ID und Layerzahl kann der Server den zuvor ermittelten Druckdateipfad für den erneuten FTPS-Abruf nutzen. Auch unveränderte Statusberichte lösen fällige Wiederholungsversuche aus.

## 1.23.3

- Wiederkehrende Hinweise mit HMS 05000500-00010031 werden pro Drucker zusammengefasst, bis der Code für 24 Stunden ausgeblieben ist. Andere HMS-Codes behalten ihre bisherigen Meldezeiten.
- Unter Geräte kann dieser einzelne Hinweis für Glocke und Android stummgeschaltet und wieder aktiviert werden. Das MQTT-Protokoll bleibt vollständig.

## 1.23.2

- HMS-Hinweise werden pro Drucker und Fehlercode gespeichert. Dieselbe aktive Warnung bleibt auch nach Druckwechsel, Verbindungsabbruch und kurzem Aussetzen des Codes derselbe Vorgang.
- Zwei bestätigende HMS-Listen ohne den Code im Abstand von mindestens zwei Minuten beenden den Vorgang. Ein anderer Code wird sofort gemeldet.
- Android 1.2.2 verhindert wiederholte Hinweise beim Neustart des Benachrichtigungsdienstes. Bestehende Verlaufsdaten bleiben erhalten.

## 1.23.1

- Einzelne Benachrichtigungen lassen sich im Glockenmenü durch Wischen in beide Richtungen oder über das Papierkorbsymbol löschen.
- Der Ungelesen-Zähler aktualisiert sich sofort. Erneute App-Abrufe derselben aktiven Meldung stellen gelöschte Einträge nicht wieder her.

## 1.23.0

- Die Glocke neben dem Menü öffnet den persönlichen Verlauf der an die Android-App ausgegebenen Meldungen mit Zeitstempel und Ungelesen-Zähler.
- Einträge führen zum Drucker oder zu den offenen Prüffällen. Einzelne Meldungen oder alle bisherigen Einträge lassen sich als gelesen markieren.

## 1.22.1

- Das ESP32-S3-Terminal kann EX1 und EX2 am H2C in der Übersicht und beim NFC-Scan anzeigen und unabhängig von den AMS-Fächern belegen.
- Externe Plätze liefern Farbe, Verbrauch und Restgewicht. Auch nach einer Verbindungsunterbrechung bleiben die zuletzt gemeldeten Eingänge verfügbar.
- Webansicht und Terminal erkennen den H2C auch bei vorangestelltem Herstellernamen.

## 1.22.0

- Android 1.2.1 merkt sich den zuletzt gemeldeten Ausfall je Server und Drucker auch nach einem Neustart des Benachrichtigungsdienstes.
- Ein zusammenhängender Verbindungsausfall erzeugt je Drucker eine einzige Warnung. Erst ein neuer Druckerbericht beendet den Ausfall.
- Gekoppelte AMS-Terminals können auch ohne NFC-Tag die eigene Druckerübersicht abrufen. Sie enthält AMS- und HT-Fächer, Farben, Belegung, Druckstatus, Verbrauch und virtuelle Restmengen.
- Bei Verbindungsverlust bleiben die zuletzt bekannten AMS-Fächer und die gespeicherten Zuordnungen verfügbar. Die vorhandenen Geräteschlüssel bleiben erhalten.

## 1.21.1

- Android erhält bei erfolgreichem Druckabschluss eine Meldung mit Drucker und Auftragsname. Antippen öffnet die AMS-Ansicht des Druckers.
- Wiederholte FINISH-Meldungen für denselben Auftrag erzeugen keinen weiteren Eintrag. Der letzte Abschluss bleibt bis zum nächsten Druckstart oder maximal zwölf Stunden abrufbar.
- Die vorhandene Android-App 1.2.0 bleibt kompatibel.

## 1.21.0

- Eigenständige AMS-Terminals unter Einstellungen → Geräte mit Kopplung, Gerätename, letztem Kontakt und Zugriffsentzug pro Konto.
- NFC-Suche und bestätigte Zuordnung zu AMS und AMS HT über die vorhandene ESP32-S3-Firmware.
- Übernahme vorhandener Terminalschlüssel aus der Variante 1.20.4-ams.1. Die Waagensteuerung und der Bestandsabgleich bleiben von den Terminals getrennt.

## 1.20.4

- Die AMS-Grafik enthält Fach, Material, Füllstand, Spulen-ID, Restgewicht und den Hinweis „Virtuell“. Darunter steht nur noch der Verbrauch.
- Die Zuordnung öffnet sich oben im Fach, die Spulendetails über ID oder Restgewicht.

## 1.20.3

- Farbige Füllstände im AMS zeigen den Restanteil der Originalfüllung nach Abzug des virtuellen Verbrauchs.
- Die Verbrauchsanzeige am Fach entfällt, wenn der Wert auf null Gramm gerundet wird.
- Aktive Spulen zeigen das erste hochgeladene Foto als Miniatur mit Farbpunkt.

## 1.20.2

- Die eingeklappte AMS-Live-Ansicht zeigt unter den Verbrauchswerten die Restlaufzeit und die voraussichtliche Uhrzeit der Fertigstellung.

## 1.20.1

- Die AMS-Live-Ansicht zeigt den vollständigen Druckdateipfad und den Grund für die Zuordnung zum MQTT-Auftrag.
- Bei gleichnamigen Dateien in `/` und `/cache` prüft Spulenwerk den gemeldeten Pfad, die Layerzahl im G-Code und die tatsächlich erkannten Layer.
- Bei mehrdeutigen Treffern helfen verfügbare FTPS-Änderungszeiten und der Abstand zum Druckstart bei der manuellen Auswahl.

## 1.20.0

- Persönliches MQTT-Log mit Zeitstempeln, einzeln aufklappbaren Nachrichten, Druckerfilter und automatischer Aktualisierung unter Einstellungen → Log.
- Die eingeklappte AMS-Liveansicht zeigt Druckvorschau, Layergrafik, Layerstand sowie bisherigen und geplanten Filamentverbrauch.
- Auf breiten Bildschirmen stehen Drucker links und aktive Spulen rechts. Die Trennlinie bleibt verschiebbar.
- In den Spulendetails steht hinter Korrektur die Aktion „Manueller Verbrauch buchen“. Die Eingabe akzeptiert Komma und Punkt und zeigt den verbleibenden Bestand vor der Buchung.
- Die Druckerkamera, das Abrufintervall und die Abhängigkeit von PyAV wurden entfernt. Druckvorschau, Layergrafik und Spulenfotos bleiben verfügbar.

## 1.19.1

- Bei fehlenden Dateinamen in der kurzen FTPS-Liste prüft Spulenwerk zusätzlich die ausführliche Liste in / und /cache.
- Bei abweichendem Drucktitel können Benutzer eine auf dem eigenen Drucker gefundene 3MF- oder G-Code-Datei direkt in der AMS-Ansicht auswählen. Die Zuordnung gilt für den laufenden Auftrag und berücksichtigt die gemeldete Layerzahl.

## 1.19.0

- Persönliche Bestände, NFC-Kennungen, Fotos, Spulentypen, Exporte, Sicherungen und Papierkörbe. Beim ersten Start übernimmt das älteste Administratorkonto die bisherigen gemeinsamen Daten.
- Eigene Drucker, AMS-Zuordnungen, Waagen, Kameraansichten, Buchungen und Prüffälle pro Konto. Auch Benutzer können ihre Geräte selbst einrichten.
- Benutzername und Passwort unter Mein Konto ändern. Administratoren verwalten Rollen und Kontostatus. Änderungen fremder Anmeldedaten sind gesperrt.
- Android-App 1.2.0 mit optionaler Hintergrundverbindung und Benachrichtigungen für Druckerprobleme und offene Prüffälle. Direkter Download unter Einstellungen.
- G-Code-Gesamtverbrauch beim aktiven Auftrag gespeichert. Automatische Buchung nach bestätigtem Abschluss auch bei zurückgesetzten Auftragsfeldern und eindeutig zuordenbaren Verbindungsunterbrechungen.

## 1.18.0

- Benutzerverwaltung mit Administratoren und Benutzern, Passwortwechsel und Sitzungsentzug. Bisherige Zugänge heißen nach dem Update admin und behalten ihr Passwort.
- Anmeldung für 30 Tage ab dem letzten Besuch, zweistündige IP-Sperre nach fünf Fehlversuchen und Anmeldeprotokoll in den Administrationseinstellungen.
- Einklappbare AMS-Liveansicht mit Restlaufzeit, Fertigstellungszeit, optionalen Kamerabildern und einer Grafik des aktuellen G-Code-Layers.
- Verbrauch pro Spule in Gramm und Aufteilung auf Ersatzspulen bei erkanntem Leerwechsel.

## 1.17.2

- Die Live-Ansichten in AMS und Geräte zeigen bei unterstützten MQTT-Meldungen die aktive Düse, das aktuelle Fach und die Wege der H2C-Filamentweiche.
- Bei widersprüchlichen Meldungen von Weiche und Extruder bleibt die automatische Zuordnung offen. Die G-Code-Auswertung berücksichtigt auch die kombinierte AMS- und Fachkennung aus dem Feld `mapping`.

## 1.17.1

- Spulenwerk berücksichtigt die getrennten AMS- und Fachnummern aus der Druckermeldung. Ein vom vorherigen Auftrag übernommenes Fach wird für die automatische G-Code-Zuordnung ignoriert.
- Bei Einfarbdrucken werden widersprüchliche Fachangaben unter „Layer und Fächer“ sichtbar. Das Fach lässt sich für den Auftrag manuell festlegen.
- Vorbereitende Extrusion vor dem ersten Werkzeugbefehl und der ersten Schicht wird dem ersten verwendeten Werkzeug zugerechnet.

## 1.17.0

- Die Suche im Hauptverzeichnis und in `/cache` wartet den Druckbeginn nach dem Homing ab. Sie berücksichtigt gemeldete Dateipfade, lange Namen, URL-Kodierung, Unicode und abweichende Trennzeichen. Der Download verwendet den Originalnamen.
- In AMS lässt sich die Druckdatei erneut abrufen. Ist keine passende Datei über FTPS sichtbar, kann die geslicte 3MF- oder G-Code-Datei dem laufenden Auftrag direkt zugeordnet werden.

## 1.16.1

- Im Bestand lässt sich das Restgewicht mit zwei Schiebereglern von 0 bis 1.000 g filtern. Die Sortierung unterstützt beide Richtungen.

## 1.16.0

- Nach einem späten Einstieg oder einer Verbindungsunterbrechung kann Spulenwerk bei bestätigtem Druckabschluss den vollständigen G-Code-Verbrauch je Spule abbuchen. Die Historie kennzeichnet diese Schätzung.
- Unter „Prüfen“ lassen sich Verbrauch und beteiligte Spulen prüfen und ergänzen. „Geprüft – alles okay“ bucht alle angezeigten Mengen gemeinsam und schließt den Fall.
- Die Pipette übernimmt Farben aus gespeicherten oder neu ausgewählten Spulenfotos in das HEX-Feld.

## 1.15.1

- Bei erfolgreichem Druckende bestätigt AMS die automatische Abbuchung mit Gesamtmenge, Quelle und Verbrauch pro Spule. Bei einem Prüffall erscheint der Grund.
- Bei kurzen Drucken wartet Spulenwerk bis zu acht Sekunden auf die laufende Dateiauswertung. Erst mit der Fertigmeldung übermittelte Fachzuordnungen können berücksichtigt werden.
- Schwankende AMS-Prozentwerte sperren die Prozent-Schätzung, lassen eine eindeutige G-Code-Buchung aber zu. Auch unmittelbar nach einem Abbruch wird der nächste Druckstart erkannt.

## 1.15.0

- Die Spulendetails zeigen Hersteller, Material, Farbmuster mit HEX-Wert, Spulentyp, Lagerort, Kaufdatum, Preis und Notizen.
- Ein Füllbalken vergleicht den gebuchten Bestand mit der Originalfüllung. Der virtuelle Verbrauch des laufenden Drucks erscheint separat neben Drucker, AMS und Fach.
- Die kompakte Liste zeigt den Verbrauch der Spule bei den letzten fünf gebuchten Drucken. Die gesamte Historie und die Fotoverwaltung lassen sich aufklappen.

## 1.14.1

- Ein Tipp auf die Spule unter einem AMS-Fach öffnet die Details als Overlay. Nach dem Schließen bleibt die AMS-Ansicht mit dem gewählten Drucker erhalten.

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
