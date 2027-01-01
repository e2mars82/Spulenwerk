# Spulenwerk

**Lokale Filamentverwaltung für den 3D-Druck · Version 1.27.0 Alpha**

Wische im **Bestand** nach links zu **AMS** und weiter zum **Dashboard**; nach rechts geht es zurück. Bei geöffneten Menüs und Dialogen bleibt der Reiter aktiv. In beiden Ansichten kannst du im Materialfilter mehrere Materialien gleichzeitig ankreuzen.

Unter **Bestand → Filter → Restgewicht** setzt der linke Griff die Untergrenze und der rechte die Obergrenze. Der Bereich gilt für die angezeigten vollen Gramm einschließlich beider Grenzen. Gleiche Werte filtern nach einem einzelnen Gewicht. Entferne das Häkchen, um den Filter zurückzusetzen und auch Spulen über 1.000 g oder mit unbekanntem Gewicht zu sehen. Über **Sortierung** lässt sich die Restmenge aufsteigend oder absteigend sortieren. 

**Neu in Version 1.26.0:** Der dritte Hauptreiter **Dashboard** zeigt alle eingerichteten Drucker mit Live-Status, Druckvorschau (falls verfügbar), Auftragsname, Fortschritt, Layern sowie Restlaufzeit und Fertigstellungszeit. In jeder Karte stehen Materialverbrauch und Materialkosten bisher und laut Gesamtplan. Die Kosten werden je zugeordneter Spule als Verbrauch × Kaufpreis ÷ Originalfüllung berechnet. Erkannte Spulenwechsel werden berücksichtigt, fehlende Preise oder Mengen klar angezeigt. Nicht live überwachte Drucker werden als manuell beziehungsweise offline gekennzeichnet. Das Dashboard sendet keine Drucker-Steuerbefehle und bucht keinen zusätzlichen Filamentverbrauch. Strom wird nicht berechnet.

Beim Anlegen einer Rolle ist die **Originalfüllung mit 1.000 g** vorbelegt und kann überschrieben werden. Das aktuelle Restgewicht bleibt eine unabhängige Eingabe. Im Feld **Farbname** erscheinen nach zwei eingegebenen Zeichen passende Namen bereits genutzter Farben; neue Farbnamen bleiben frei eingebbar.

**Menü ab 1.25.0:** Rechts oben findest du nur **Einstellungen**, **App herunterladen**, **Papierkorb** und **Abmelden**. Die Einstellungen enthalten vier aufklappbare Gruppen:
- **Darstellung & Konto**: Design (Hell/Dunkel), Mein Konto.
- **Spulen & Bestand**: Spulen, Spulentypen und Historie.
- **Geräte & Diagnose**: Geräte und MQTT-Log.
- **Daten & Verwaltung**: Daten und für Administratoren Administrationseinstellungen.

**NFC-Zuordnung und Filter:** Bestand → Filter → NFC-Status trennt Rollen mit und ohne Tag; Rollen ohne Tag tragen das orangefarbene Diagonalband „Ohne NFC“. Öffne eine vorhandene Rolle über **Bearbeiten** und tippe bei leerer NFC-Kennung auf **NFC-Tag zuweisen**. Halte den Tag ans Android-Handy, prüfe die angezeigte Kennung und bestätige mit **Speichern**. Dabei wird keine neue Rolle angelegt. Eine bereits vergebene Kennung kann nicht doppelt zugeordnet werden. Manuelle Eingabe bleibt möglich; direkter Browser-Scan erfordert Web NFC und vertrauenswürdiges HTTPS.

[Stabile Filamentverwaltung.zip herunterladen](https://github.com/e2mars82/Spulenwerk/releases/latest/download/Filamentverwaltung.zip) · [Alpha 1.27.0](https://github.com/e2mars82/Spulenwerk/releases/tag/v1.27.0) · [Alle Versionen](https://github.com/e2mars82/Spulenwerk/releases)

## Einblicke in Spulenwerk

Oberfläche von Spulenwerk **1.26.1** als Orientierung. Die folgenden Screenshots zeigen die echte Weboberfläche mit ausschließlich fiktiven Beispielspulen, simulierten Druckern und Beispielvorschauen. Keine persönlichen Daten. Das helle und dunkle Design sind umschaltbar.

### Weboberfläche

**Filamentbestand** – NFC-Statusfilter, diagonale Kennzeichnung für Spulen ohne NFC, Material- und Gewichtsfilter.

![Weboberfläche: Filamentbestand](docs/screenshots/web-bestand.png)

**AMS-Ansicht** – Belegung der Fächer, Farben, Füllstände und Zuordnung der aktiven Rollen.

![Weboberfläche: AMS-Ansicht](docs/screenshots/web-ams.png)

**Dashboard** – alle Drucker mit Status, Auftragsvorschau, Fortschritt, Layerstand, Restlaufzeit und Materialverbrauch sowie Materialkosten. Fehlende Preise und Zuordnungen bleiben sichtbar; Stromkosten werden nicht geschätzt.

![Weboberfläche: Dashboard](docs/screenshots/web-dashboard.png)

### Android-App (1.4.0)

Die mobile Darstellung der serverseitigen Weboberfläche im App-Format; die Screenshots zeigen nicht den nativen NFC-Leser oder das Android-Benachrichtigungsfenster.

<p align="center">
  <img src="docs/screenshots/app-bestand.png" alt="Mobile App-Ansicht: Filamentbestand" width="285">
  <img src="docs/screenshots/app-ams.png" alt="Mobile App-Ansicht: AMS-Belegung" width="285">
  <img src="docs/screenshots/app-dashboard.png" alt="Mobile Dashboard-Druckerkarte" width="285">
</p>


Im Reiter **AMS** kannst du ein Fach antippen und in der Android-App direkt den NFC-Tag der Spule scannen. Alternativ nach Hersteller und Farbe filtern und die Spule zum Fach ziehen. Die Zuordnung bleibt in Spulenwerk. Die Zuordnung ändert keine Druckereinstellungen.

Wie viel Filament ist noch auf der Spule und wo liegt sie? Spulenwerk verwaltet einzelne Rollen im Heimnetz. Beim Scannen einer NFC-Kennung öffnet sich die passende Spule mit Foto, Restgewicht und Lagerort. Für einen unbekannten Tag öffnet sich die Neuanlage mit vorausgefüllter Kennung.

Der Server läuft mit Docker oder direkt unter Windows. Du kannst sofort mit dem Bestand beginnen und die [ESP32-Filamentwaage](https://github.com/e2mars82/Filament-Waage) später koppeln. Die Daten bleiben auf deinem Server.

## Was Spulenwerk übernimmt

| Bereich | Funktionen |
|---|---|
| Bestand | Nach Hersteller, Material und Farbe suchen, Restmengen prüfen und Warnschwellen setzen |
| Spulen | Leergewichte je Spulentyp hinterlegen, Fotos aufnehmen, mehrere Spulen archivieren, löschen oder wiederherstellen |
| AMS-Terminals | NFC-Spulen direkt am Terminal einem AMS-Fach zuordnen |
| Waagen | Gekoppelte Waage auswählen, Tara setzen, wiegen und Nettogewicht übernehmen |
| NFC | Android-App mit integriertem Leser, auf dem iPhone vorbereitete NFC-Links öffnen |
| Bambu Lab | A1, A1 mini, P1S und H2C lokal überwachen, Restzeit und Temperaturen verfolgen und Spulen den AMS-Fächern zuordnen |
| Daten | Buchungen nachverfolgen, Bestand als CSV exportieren und die SQLite-Datenbank mit Fotos sichern |

Unter **Geräte → Drucker einrichten** startet automatisch eine 45 Sekunden lange Suche nach Geräteankündigungen im Heimnetz. Den gewünschten Drucker auswählen, die angezeigte IP und Seriennummer am Gerät prüfen und den LAN-Code für die MQTT-Anmeldung eintragen. Die Suche selbst braucht keinen Code. Bleibt die Liste leer, kannst du die IP manuell eingeben und **Seriennummer erkennen** wählen. Unter **Bearbeiten** kannst du eine geänderte IP für ein vorhandenes Profil übernehmen.

Im dritten Schritt **Live-Überwachung automatisch starten** wählen. Bambu Cloud kann aktiv bleiben, sofern die Firmware lokale Verbindungen zulässt. Spulenwerk sendet nur die Statusanfrage `pushall`. Es liest den Status per MQTT und die aktuelle Druckdatei per FTPS.

Unter **AMS** den Drucker auswählen. Bei eindeutig erkannter Druckdatei erscheinen Gesamtplan, virtueller Verbrauch und aktuelle Layer-Menge je Filament. **Layer und Fächer** zeigt einzelne Schichten und erlaubt die Zuordnung der Slicer-Filamente zu AMS-Fächern für diesen Auftrag. Enthält die Druckdatei ein Vorschaubild der gewählten Druckplatte, erscheint es in der Live-Ansicht. Tippe darauf, um es zu vergrößern. Tippe unter einem belegten AMS-Fach auf die Spule oder die Restmenge. Die Details öffnen sich über der AMS-Ansicht. Beim Schließen bleiben Druckerauswahl und Filter erhalten.

Die Spulendetails zeigen den gebuchten Bestand als Anteil der Originalfüllung. „Verbraucht“ ist die Differenz zur Originalfüllung und berücksichtigt auch Wiegungen und Korrekturen. Der laufende Druck erscheint separat mit dem geschätzten Verbrauch und der virtuellen Restmenge. Unter **Letzte Drucke** stehen bis zu fünf gebuchte Drucke mit dem Verbrauch dieser Spule. Die vollständige Historie und die Fotoverwaltung kannst du darunter aufklappen.

### Manuellen Verbrauch buchen

Öffne eine aktive Spule und wähle hinter **Korrektur** die Schaltfläche **Manueller Verbrauch buchen**. Gib die verbrauchte Menge in Gramm ein, zum Beispiel `14` oder `14,7`. Der Dialog zeigt vor der Bestätigung den neuen Restbestand. Mit **Verbindlich buchen** wird der Verbrauch abgezogen und in der Historie erfasst. **Korrektur** setzt dagegen den absoluten Restbestand. Bei einem bereits automatisch abgerechneten Druck würde eine weitere Buchung die Menge erneut abziehen.

### Konten und Anmeldung

Bei der Ersteinrichtung erhält das erste Konto Administratorrechte. Beim Update von 1.18.0 übernimmt das älteste vorhandene Administratorkonto den bisher gemeinsamen Bestand, alle Geräte, Fotos und Buchungen. Die frühere Datenbank enthält keine zuverlässige Zuordnung zu einzelnen Personen. Alle anderen Konten beginnen mit leerem Bestand und dem Spulentyp Standard. Bei älteren Installationen mit einem gemeinsamen Passwort heißt das übernommene Konto **admin**.

**Menü → Einstellungen → Darstellung & Konto → Mein Konto** öffnet die persönlichen Anmeldedaten. Für eine Umbenennung den neuen Namen und das aktuelle Passwort eingeben und die beiden Felder für das neue Passwort leer lassen. Der Bestand bleibt erhalten. Anschließend auf allen Geräten neu anmelden.

Jedes Konto verwaltet eigene Spulen, NFC-Tags, Fotos, Spulentypen, Papierkorb, Buchungen und Geräte. Auch AMS, Waagenabgleich und Benachrichtigungen sind getrennt. Dieselbe Tag-ID kann in verschiedenen Konten vorkommen. Ein bestimmter Drucker kann jeweils einem Konto zugeordnet sein. Beim Wechsel eine Waage zuerst entkoppeln und den bisherigen lokalen Bestand auf der Waage sichern und entfernen, damit er beim Koppeln nicht erneut importiert wird.

Unter **Menü → Einstellungen → Daten & Verwaltung → Administrationseinstellungen** können Administratoren Konten anlegen, deaktivieren, Rollen ändern und das Anmeldeprotokoll lesen. Anmeldedaten bestehender Konten kann nur die jeweilige Person ändern. Konten mit Geräten oder Spulen lassen sich deaktivieren. Die Trennung gilt innerhalb der Anwendung. Wer direkt auf die Serverdateien zugreifen kann, kann die gemeinsame Datenbank lesen.

Ein Sitzungscookie pro Browser bleibt bis 30 Tage nach dem letzten Besuch gültig, auch über Serverneustarts hinweg. Auf gemeinsam genutzten Rechnern abmelden. Für verschlüsselte Übertragung HTTPS verwenden. Der Browser erhält bei HTTPS ein Secure-Cookie.

Nach fünf aufeinanderfolgenden Fehlversuchen sperrt Spulenwerk neue Anmeldungen von dieser IP für zwei Stunden. Eine erfolgreiche Anmeldung setzt den Zähler zurück. Hinter derselben IP sind mehrere Nutzer gemeinsam betroffen. Bei einem Reverse-Proxy nur die eigenen Proxy-Adressen in [Uvicorn](https://www.uvicorn.org/settings/) als vertrauenswürdig konfigurieren. Die Administration zeigt aktive Sperren und die letzten 2.000 Ereignisse mit Zeitpunkt, IP-Adresse und Beschreibung.

### Benachrichtigungsverlauf

Die Glocke neben **Menü** zeigt die Zahl der ungelesenen Meldungen deines Kontos. Öffne eine Meldung, um zum Drucker oder den offenen Prüffällen zu gelangen. **Alle als gelesen markieren** lässt den Verlauf und die Buchungen unverändert. **Ältere anzeigen** lädt die nächsten 30 Meldungen.

Wische eine Meldung nach links oder rechts oder tippe auf das Papierkorbsymbol daneben, um sie aus deinem Verlauf zu löschen. Kurzes Schieben bricht den Vorgang ab. Eine laufende Störung bleibt bis zu einer Änderung ausgeblendet. Offene Prüffälle und Buchungen bleiben erhalten.

Der Verlauf beginnt mit Version 1.23.0. Spulenwerk speichert die Meldungen, die der Server beim Abruf durch die App zurückgibt. Wiederholte Abrufe derselben aktiven Meldung erzeugen keinen weiteren Eintrag. Der Zeitstempel gibt den ersten Versand an. Ob Android die Meldung tatsächlich angezeigt hat, erfährt der Server nicht.

### Android-Benachrichtigungen

**HMS-Regeln ab Spulenwerk 1.24.0.** Unter Menü → Einstellungen → Daten & Verwaltung → Administrationseinstellungen → HMS-Benachrichtigungen → Regeln verwalten kannst du pro Code eine Kurzbeschreibung hinterlegen und „Normal“ oder „Stumm“ wählen. Gib den Code zum Beispiel als 05000500-00010031 ein oder übernimm einen bekannten Code. Die Regel gilt für alle Konten. Drucker und persönliche Verläufe bleiben getrennt. Ab Spulenwerk 1.26.1 erscheinen „Stumm“-Einträge ausschließlich in der Glocke unter **Stumme HMS**. Der Server sendet sie nicht an den Android-Benachrichtigungsdienst, auch wenn eine ältere App stumme Hinweise explizit anfragt. Sie können damit keine neuen Handy- oder gespiegelten Uhrbenachrichtigungen auslösen. Stumme Meldungen zählen nicht zum wichtigen Glockenzähler; der Verlauf bleibt aufrufbar. Die vorhandene Android-App 1.4.0 muss dafür nicht neu installiert werden. Die Beschreibung in der Glocke gilt auch für vorhandene Meldungen, auf dem Handy gilt die Regel für neue Vorfälle. Eine vollständige Ausblendung am einzelnen Drucker hat Vorrang.

**Glocke → Alle löschen.** Nach Bestätigung werden alle bisherigen Einträge des eigenen Kontos einschließlich der älteren Seiten entfernt. Später eingegangene Meldungen und offene Prüffälle bleiben erhalten. Die Aktion ändert den Verlauf in Spulenwerk und entfernt keine bereits zugestellten Android-Meldungen aus der Statusleiste.

**Android 1.3.1.** Die App prüft beim Öffnen, bei der Rückkehr in den Vordergrund und bei einem Netzwechsel den Server über `/health`. Dieser Pfad muss auch über einen vorgeschalteten Proxy erreichbar sein. Bei ausbleibender Antwort erscheint nach etwa fünf Sekunden die Offline-Seite. Während die App sichtbar ist, versucht sie es nach 15 Sekunden wieder. Funktioniert der Zugriff über Mobilfunk oder VPN, bleibt die Ansicht nutzbar.

**Seite neu laden.** Am oberen Seitenrand nach unten ziehen und bei „Loslassen zum Neuladen“ loslassen. Die gesamte Seite wird neu geladen. Nicht gespeicherte Eingaben können verloren gehen. Bei fehlgeschlagenem Verbindungsaufbau erscheint eine gebrochene Filamentrolle. Über „Erneut versuchen“ lässt sich die Verbindung neu aufbauen. Unter „Servereinstellungen“ kannst du die Adresse ändern.

Nach der Anmeldung unter **Menü → App herunterladen** die signierte APK 1.4.0 installieren. In der App anmelden, **⋮ → Benachrichtigungen einschalten** wählen und die [Android-Berechtigung](https://developer.android.com/develop/ui/views/notifications/notification-permission) erlauben. Die dauerhafte Statusmeldung zeigt den Verbindungszustand. Die App hält eine Anfrage an Spulenwerk offen. Der Server meldet Änderungen direkt über diese Verbindung. Dafür ist kein externer Push-Dienst eingerichtet.

**HMS 05000500-00010031.** Seit 1.23.3 fasst Spulenwerk diesen möglichen Studio-Kompatibilitätshinweis pro Drucker zusammen, bis zwei HMS-Listen ohne den Code mindestens 24 Stunden auseinanderliegen und der Code dazwischen nicht auftritt. Unter Einstellungen → Geräte & Diagnose → Geräte kannst du am jeweiligen Drucker nur diesen Code stummschalten oder wieder melden lassen. Das gilt für Glocke und Android. Bestehende Einträge lassen sich über den Papierkorb entfernen. Die MQTT-Daten bleiben unverändert.

**Andere HMS-Hinweise.** Ab Serverversion 1.23.2 erhält jeder aktive HMS-Code eines Druckers eine eigene Meldung. Auftragswechsel, andere Druckerfehler, fehlende HMS-Daten und erneute Verbindungsversuche lösen keine Wiederholung aus. Ein Code gilt als behoben, wenn er in zwei ausdrücklich gemeldeten HMS-Listen mit mindestens zwei Minuten Abstand fehlt und dazwischen nicht wieder auftritt. Andere Codes meldet der Server sofort. Android 1.2.2 merkt sich bereits angezeigte HMS-Hinweise auch bei einem Neustart des Benachrichtigungsdienstes.

**Verbindungsprobleme.** Spulenwerk führt pro Drucker eine Meldung je Ausfall. Weitere Verbindungsversuche und die Bestätigung des MQTT-Abonnements ändern sie nicht. Erst ein neuer Statusbericht des Druckers beendet die Störung. Fällt der Drucker danach wieder aus, erhält die App eine neue Meldung. Die App 1.2.2 speichert die zuletzt gemeldete Ausfallkennung je Server und Drucker. Dadurch bleibt dieselbe Warnung auch nach einem Neustart des Benachrichtigungsdienstes stumm.

Ab Spulenwerk 1.21.1 meldet die App ab Version 1.2.0 auch **Druck fertig** mit Drucker und Auftragsname. Dafür muss die Live-Überwachung den laufenden Auftrag und dessen Abschluss (`FINISH`) erfassen. Der Server hält die Meldung pro Drucker bis zum nächsten Druckstart, höchstens zwölf Stunden, bereit. Sie erscheint auch dann, wenn noch eine Buchung zu prüfen ist. Die vorhandene App nutzt dafür den Benachrichtigungskanal **Aktion erforderlich**. Bei aktiver Verbindung steht in der Statusleiste **Drucker und Buchungen werden überwacht**.

Druckfehler, HMS-Hinweise, Pausen, Verbindungsfehler und offene Buchungen erscheinen als eigene Meldungen. Antippen öffnet den Drucker unter AMS oder die Prüffälle. Für laufende Druckmeldungen die Live-Überwachung am jeweiligen Drucker einschalten. Ohne Live-Überwachung ist nur der zuletzt abgerufene Stand bekannt. Nach einer Unterbrechung werden noch aktive Hinweise nachgeladen. Kurze Ereignisse während einer Unterbrechung können fehlen.

Das Telefon muss den Server erreichen können. Android kann die Verbindung bei Energiesparmaßnahmen unterbrechen. Abmelden, Serverwechsel oder eine abgelaufene Sitzung beenden die Überwachung. Nach der nächsten Anmeldung bei Bedarf wieder einschalten. Über **⋮ → Benachrichtigungen ausschalten** lässt sich der Dienst beenden.

### MQTT-Protokoll

**Menü → Einstellungen → Log → MQTT-Log** zeigt die Nachrichten der eigenen Drucker mit Empfangszeit, Druckername und Meldungstyp. Die Liste lässt sich nach Drucker filtern. Beim Aufklappen erscheinen Thema, QoS, Größe und Inhalt. Die erste Seite lädt alle drei Sekunden nach, solange keine Nachricht geöffnet ist. Pro Seite werden 50 Meldungen angezeigt.

Spulenwerk protokolliert die empfangenen Nachrichten des abonnierten Kanals `device/<Seriennummer>/report`, einschließlich anderer Meldungen als Druckstatus. Bei laufender Live-Überwachung geschieht dies kontinuierlich, sonst während einer manuellen Statusabfrage. Frühere oder während einer Trennung gesendete Nachrichten lassen sich nicht nachträglich abrufen. Bekannte Zugangsfelder werden ausgeblendet. JSON-Nachrichten über 1 MiB werden kompakt gespeichert. Binärdaten erscheinen als Base64. Vor dem Teilen den Inhalt auf private Angaben prüfen.

Die Daten bleiben bei einem Neustart erhalten. Standardmäßig werden die letzten 10.000 Nachrichten je Drucker gespeichert. In der Docker-Datei `.env` lässt sich `MQTT_LOG_LIMIT` anpassen. Mit `0` wächst das Protokoll unbegrenzt. Beim Entfernen eines Druckers werden seine Meldungen gelöscht. Persönliche Sicherungen enthalten keine MQTT-Protokolle.

### Druckeransicht unter AMS

Tippe in der AMS-Grafik oben auf das Fach, um die Zuordnung zu ändern. Über die Spulen-ID oder das Restgewicht öffnest du die Details. „Virtuell“ kennzeichnet die berechnete Restmenge vor der Buchung. Der farbige Füllstand im AMS zeigt den Rest in Prozent der Originalfüllung. Während des Drucks zieht Spulenwerk den bisherigen virtuellen Verbrauch vom Bestand ab. Bei fehlender Originalfüllung entfällt die Prozentanzeige. Die Verbrauchszeile erscheint erst ab einem gerundeten Gramm. In der Liste aktiver Spulen erscheint das erste Foto mit einem Farbpunkt oder das Spulensymbol, falls kein Bild verfügbar ist.

**Lagerwert im Bestand.** Die Kennzahl addiert für alle aktiven Rollen den Kaufpreis multipliziert mit dem Anteil der gebuchten Restmenge an der Originalfüllung. Der Wert je Spule ist auf den Kaufpreis begrenzt. Die Summe wird auf Cent gerundet. Bei fehlendem Kaufpreis, unbekanntem Restgewicht oder fehlender bzw. ungültiger Originalfüllung bleibt die Rolle unberücksichtigt. Filter ändern den Gesamtwert nicht. Laufende Drucke zählen erst nach der Buchung.

**MQTT-Status beim Start.** Seit 1.23.5 abonniert die Live-Überwachung pro Drucker ausschließlich `device/<Seriennummer>/report`. Sobald das Abonnement bestätigt ist, fordert Spulenwerk mit `pushall` auf `device/<Seriennummer>/request` einmalig den Gesamtstatus an. Das gilt auch für Drucke, die während der Serverpause begonnen haben. Bei schnellen Wiederverbindungen innerhalb von fünf Minuten wird die Anfrage im laufenden Überwachungsdienst nicht wiederholt. Es gibt keine periodischen Abfragen oder Drucksteuerung.

**Erneut drucken.** Seit 1.23.10 löst der Wechsel vom abgeschlossenen oder vorbereiteten Auftrag zum laufenden Druck erneut `pushall` aus. Das gilt auch bei unveränderter Auftragskennung. Pause und Fortsetzen lösen keine Abfrage aus. Beim P1P bleibt ein Mindestabstand von fünf Minuten. Eine interne Datei wie `Metadata/plate_1.gcode` bezeichnet die Druckplatte innerhalb der 3MF-Datei. Fehlt der äußere Pfad, vergleicht Spulenwerk Dateinamen und Layerzahlen in `/` und `/cache`. Bleibt die Auswahl mehrdeutig, nutze „Druckdatei auswählen“.

Welche Felder der Drucker liefert, hängt von der Firmware ab. Auch ohne Antwort werden normale Statusmeldungen weiter verarbeitet. Bei laufendem Druck prüft Spulenwerk den Zwischenspeicher und lädt bei Bedarf die Datei per FTPS über die konfigurierte IP und den LAN-Code. Der Verbrauch wird aus G-Code und Layerstand berechnet. Unter **Einstellungen → Log → MQTT-Log** sind die eingehenden Meldungen sichtbar. Eine Anfrage allein bestätigt keinen erfolgreichen Abruf.

**Neustart während des Drucks.** Ab 1.23.4 speichert Spulenwerk die ausgewerteten Layerdaten mit den Zeichenpfaden und der verfügbaren Vorschau im Datenverzeichnis des laufenden Auftrags. Die Originaldatei wird nicht dauerhaft abgelegt. Nach Abschluss oder Abbruch wird der Zwischenspeicher entfernt. Bei einem Neustart müssen das Datenvolume erhalten bleiben und die neuen Druckermeldungen zum Auftrag passen. Für den aktuellen Verbrauch ist die aktuelle Layernummer erforderlich. Bei älteren Aufträgen ohne Zwischenspeicher versucht der Server die Datei erneut zu laden. Bei Bedarf in der Live-Ansicht „G-Code erneut abrufen“ oder „Druckdatei auswählen“ verwenden.

Auf breiten Bildschirmen steht links der ausgewählte Drucker und rechts die Liste aktiver Spulen. Die Trennlinie ist verschiebbar. Auf dem Handy steht der Drucker oberhalb der Spulen. Bei eingeklappter Live-Ansicht zeigt ein laufender Druck die Jobvorschau, die aktuelle Layergrafik, den Layerstand und den bisherigen sowie geplanten Verbrauch, soweit die Druckdatei ausgewertet ist. Sobald der Drucker eine Restlaufzeit meldet, erscheinen darunter die verbleibende Zeit und die voraussichtliche Uhrzeit der Fertigstellung. Bei einer Druckpause steht dort „Pausiert“.

Spulenwerk speichert die ausgewerteten G-Code-Gesamtmengen beim laufenden Auftrag. Bei einem bestätigten erfolgreichen Abschluss kann es nach einer Unterbrechung darauf zurückgreifen, wenn Auftrag, Fächer und Spulen eindeutig sind. Zurückgesetzte leere Abschlussfelder ersetzen die zuletzt gemeldeten Auftragsdaten nicht. Bei Widersprüchen bleibt die Buchung zur Prüfung offen.

Die Live-Ansicht lässt sich pro Drucker einklappen. Restlaufzeit und geschätztes Ende basieren auf der letzten Zeitmeldung des Druckers. Die vergrößerbare Grafik zeigt die geplanten Extrusionswege des aktuellen Layers, sobald die Druckdatei ausgewertet ist. Die genaue Position der Düse innerhalb des Layers ist unbekannt.

Unter jeder zugewiesenen Spule steht der bisherige Verbrauch in Gramm. Meldet der Drucker eine leere Spule und anschließend ein anderes Fach mit gleichem Material, verteilt Spulenwerk den Verbrauch auf die zugeordneten Rollen. Der gespeicherte Restbestand der ersten Rolle bestimmt den Anteil bis zum Wechsel. Die Ersatzrolle trägt den übrigen Verbrauch. Das ist eine Schätzung. Bei uneindeutiger Aufteilung ist eine Prüfung erforderlich.

**H2C mit elektronischer Weiche.** Bei aktiver Live-Überwachung zeigt Spulenwerk unter AMS und Geräte die vom Drucker gemeldete Filamentquelle. Die aktive Düse bestimmt, welcher Eingang der Weiche relevant ist. Beide Eingänge können gleichzeitig belegt sein. Eine geladene Spule kann auch während einer Pause angezeigt werden. Die Anzeige hängt von den MQTT-Feldern `device.extruder` und `device.fila_switch` ab. Bei abweichenden Angaben die Zuordnung vor der Buchung prüfen.

**Zuordnung prüfen.** Unter **AMS → Layer und Fächer** zeigt Spulenwerk die Werkzeugnummer aus dem G-Code, die Zuordnung des Druckers und das gemeldete aktive Fach, soweit verfügbar. T0 kann auch über das zweite AMS oder ein HT versorgt werden. Bei widersprüchlichen Angaben zu einem einzelnen Filament bleibt die automatische G-Code-Zuordnung offen. Wähle das tatsächlich verwendete Fach und bestätige mit **Zuordnung übernehmen**.

**Druckdatei erkennen.** Öffne unter AMS die Live-Ansicht des Druckers. Dort siehst du nach der Auswertung den Dateipfad und den Grund für die Auswahl. Ein per MQTT gemeldeter vollständiger Pfad unterscheidet das Hauptverzeichnis von `/cache`. Ein Pfad wie `Metadata/plate_1.gcode` bezeichnet dagegen die Platte innerhalb der 3MF-Datei.

Bei bis zu sechs gleich gut passenden Namen vergleicht Spulenwerk die gemeldete Gesamtzahl der Layer mit den G-Code-Daten. Eine vorhandene Layerangabe im Dateikopf muss zur Auswertung passen. Bleiben mehrere Treffer oder lässt sich eine der Dateien nicht prüfen, öffne **Druckdatei auswählen**. Soweit der Drucker die Angaben liefert, helfen Änderungszeit und Abstand zum Druckstart bei der Wahl. Der Start kann auch anhand des Statuswechsels geschätzt sein. Das Datum allein löst keine automatische Auswahl aus, weil du eine ältere Datei erneut drucken kannst.

**Direktstart am Drucker.** Spulenwerk wartet bis zum Druckbeginn nach dem Homing und sucht die Datei über FTPS in `/` und `/cache`. Unter **AMS → G-Code erneut abrufen** lässt sich die Suche wiederholen. Titel und Dateiname können voneinander abweichen. Wenn Spulenwerk die Druckdateien auflisten kann und keine eindeutige Zuordnung findet, öffnet **Datei vom Drucker wählen** eine durchsuchbare Liste. Die tatsächlich gedruckte Datei markieren und **Für diesen Druck laden** drücken. Alternativ über **Lokale Druckdatei auswählen** die geslicte 3MF- oder G-Code-Datei vom Handy oder PC zuordnen. Spulenwerk prüft die gemeldete Layerzahl, sofern verfügbar. Die gleiche Layerzahl allein beweist keine Übereinstimmung. Bei mehreren Druckplatten muss der Drucker die richtige Platte melden. Die ausgewählte Datei bestimmt den Verbrauch für diesen Auftrag.

Während des Drucks und in Pausen zeigt Spulenwerk die Restmenge nach den abgeschlossenen Schichten vorläufig an. Wenn der Drucker den erfolgreichen Abschluss meldet, bucht der Server den vollständigen Verbrauch automatisch je zugeordneter Spule ab. Die App darf dabei geschlossen sein. Bei einem späten Einstieg oder einer Verbindungsunterbrechung genügt ein erkannter laufender Auftrag mit bestätigtem Abschluss, vollständiger G-Code-Auswertung und eindeutiger Spulenzuordnung. Die Historie kennzeichnet die Schätzung. Einzelne übersprungene Objekte und abweichende Spülmengen können den tatsächlichen Verbrauch verändern. Unter **AMS** erscheinen beim Abschluss die gebuchten Mengen oder der Grund für eine ausstehende Prüfung. Die Buchung bleibt in der Historie sichtbar. Bei vollständig beobachteten, erfolgreichen Drucken hat ein passender Slicer-Plan Vorrang vor der G-Code-Berechnung. Bei Abbruch oder Fehler berücksichtigt Spulenwerk nur abgeschlossene Schichten. Alternativ kann die aktivierte AMS-Schätzung greifen. Fehlen verlässliche Daten, bleibt ein Prüffall offen.

Unter **Prüfen** die vorgeschlagenen Spulen und Verbrauchsmengen kontrollieren. Fehlende Angaben ergänzen. **Geprüft – alles okay** zieht die angezeigten Mengen gemeinsam ab und schließt den Fall. Schlägt eine Buchung fehl, bleibt der gesamte Fall offen.

Beim Anlegen oder Bearbeiten einer Spule ein Foto auswählen, **Pipette** aktivieren und auf das Filament tippen. Der HEX-Wert lässt sich erneut auswählen oder zurücksetzen. Erst **Speichern** übernimmt die Änderung. Der Farbname bleibt frei einstellbar.

Offene Prüffälle kannst du überspringen, in der Historie wieder aufnehmen oder ohne Buchung abschließen.

Unter **Spulen zuordnen** kannst du für den nächsten Druck Slicer-Mengen eintragen oder die AMS-Schätzung aktivieren. Nach erfolgreichem Druck bucht Spulenwerk nur eindeutig zugeordnete Mengen ab. Unklare Abschlüsse landen als Prüffälle in der Historie. Einzelheiten und Grenzen stehen im [Handbuch](HANDBUCH.md).

## Spulenwerk aus dem aktuellen Release bauen und starten

Unter Linux mit Bash, Python 3, curl und Docker Compose v2 ausführen.

```bash
bash install-spulenwerk.sh
```

Das Skript lädt `Filamentverwaltung.zip` aus dem neuesten GitHub-Release, entpackt es und führt `docker compose up -d --build` aus. Compose baut das Image und startet oder aktualisiert den Container im Hintergrund. Das Projekt heißt standardmäßig `spulenwerk`. Wenn deine Installation einen anderen Projektnamen verwendet, setze `COMPOSE_PROJECT_NAME` auf diesen Namen, damit das bisherige Datenvolume verwendet wird.

Mit `SPULENWERK_SHARE_URL` kannst du eine eigene Nextcloud-Ordnerfreigabe im Format `https://cloud.example.org/index.php/s/FREIGABE` angeben. Dann verwendet das Skript die höchste Version mit dem Dateinamen `Spulenwerk-X.Y.Z.zip` aus diesem Ordner.

Beim Beenden löscht das Skript seinen temporären Ordner samt ZIP und entpackten Dateien, auch bei Fehlern. Den Containerstatus kannst du mit `docker ps` prüfen.

## Schnellstart mit Docker

Du brauchst einen Linux-Host mit Docker und Compose v2. Die mitgelieferte Konfiguration verwendet das Host-Netzwerk für die Waagensuche. Beschränke den Zugriff vor dem ersten Start auf dein vertrauenswürdiges Heimnetz. Der erste Besucher legt das gemeinsame Passwort fest.

```sh
git clone https://github.com/e2mars82/Spulenwerk.git
cd Spulenwerk
docker compose up -d --build
docker compose ps
```

1. Öffne auf dem Server [http://localhost:8080](http://localhost:8080). Von einem anderen Gerät aus ersetzt du `localhost` durch die IP-Adresse des Servers.
2. Lege ein Passwort mit mindestens zehn Zeichen fest.
3. Öffne **Bestand → Rolle anlegen** und trage Hersteller, Material und Restgewicht ein. Wenn du das Gewicht noch nicht kennst, lass das Feld leer.

Für einen anderen Webport kopierst du `.env.example` nach `.env` und änderst `PORT`. Die Weboberfläche verwendet standardmäßig HTTP. Nutze für HTTPS einen vertrauenswürdigen Reverse-Proxy. Richte keine Portweiterleitung ins Internet ein.

Mit `docker compose logs filament` prüfst du den Start. Mit `docker compose stop` beendest du den Dienst. Die Daten liegen im Docker-Volume `bestand`.

## Windows ohne Docker

Installiere Python 3.13 mit TLS-PSK-Unterstützung. Lade das Repository über **Code → Download ZIP** herunter und entpacke es vollständig. Starte zuerst `Start-Spulenwerk.bat`. Beim ersten Start werden die benötigten Pakete installiert und der Browser geöffnet. Lege dein Passwort fest und beende den Server mit **Strg+C**, bevor du die Startvariante wechselst.

| Datei | Verwendung |
|---|---|
| [Start-Spulenwerk.bat](Start-Spulenwerk.bat) | Weboberfläche nur auf dem PC |
| [Start-Spulenwerk-HTTPS.bat](Start-Spulenwerk-HTTPS.bat) | Smartphone im WLAN mit lokalem Zertifikat. Beachte die Zertifikatsanleitung im [Handbuch](HANDBUCH.md). |
| [Start-Spulenwerk-Handy.bat](Start-Spulenwerk-Handy.bat) | WLAN-Zugriff über die angezeigte Adresse. Ohne Zertifikat werden auch Anmeldedaten unverschlüsselt übertragen. |

## Waage und integriertes AMS-Terminal koppeln

Ab Spulenwerk 1.27.0 und Waagenfirmware 7.2 genügt ein gemeinsamer Zugang. Vor dem Serverupdate das Datenverzeichnis einschließlich bestand.sqlite und printer.key sichern. Das bisherige Datenvolume weiterverwenden. Der Geräteservice muss eingeschaltet sein (SCALES=1).

1. Bei SD-Karten-Betrieb eine lesbare microSD-Karte einsetzen (ab Waagenfirmware 7.3 ist Serverbetrieb ohne SD möglich), die Plattform leeren und auf dem Waagendisplay **Spulenwerk → Koppeln und neu starten** wählen. Alternativ das Pairing in der WebUI der Waage starten.
2. Im selben lokalen Netz in Spulenwerk **Geräte → Filamentwaagen → Pairing starten** wählen. Innerhalb von fünf Minuten den Fingerabdruck bei **Waage + AMS** mit dem Display vergleichen. Nur bei Übereinstimmung die achtstellige PIN eingeben und den Vorrang für den Erstabgleich festlegen.
3. **Waage + AMS koppeln und synchronisieren** bestätigen. Nach dem Neustart den Erstimport abwarten. Die Waage erscheint mit derselben Geräte-ID auch unter **AMS-Terminals**. Auf dem Touchscreen **AMS-Terminal** öffnen und das Fach wählen.

Bereits gekoppelte Waagen behalten ihren Schlüssel. Nach dem Firmwareupdate unter **Geräte → Filamentwaagen** einmal **AMS aktivieren** wählen. Das erneute Pairing entfällt. Alte separate AMS-Zugänge lassen sich anschließend unter AMS-Terminals entfernen. **AMS deaktivieren** sperrt nur die Fachverwaltung. **Zugriff entziehen** bei der Waage sperrt beide Funktionen des gemeinsamen Zugangs. Eigenständige Terminals werden weiterhin separat gekoppelt.

## Eigenständiges AMS-Terminal koppeln

Spulenwerk 1.21.0 unterstützt das ESP32-S3-AMS-Terminal mit PN532. Jedes Konto hat eine eigene Terminalliste. Vor dem Update das Datenverzeichnis einschließlich `bestand.sqlite` und `printer.key` sichern. Die vorhandenen Terminalschlüssel der Variante 1.20.4-ams.1 werden beim Start übernommen. In Docker im bisherigen Compose-Projekt mit demselben Volume `docker compose up -d --build` ausführen.

1. Terminal und Server im selben lokalen IPv4-Netz verbinden. Der Gerätedienst benötigt `SCALES=1` auch ohne Waage. Die Firmware nutzt UDP 42100 zum Server, TCP 443 zum Terminal beim Koppeln und TCP 8443 zum Server für die anschließenden Anfragen.
2. Im gewünschten Konto **Einstellungen → Geräte & Diagnose → Geräte → AMS-Terminals → Terminal koppeln** wählen. Am Gerät **Koppeln** antippen. Die Suche läuft bis zu fünf Minuten.
3. Den vollständigen Fingerabdruck mit dem Display vergleichen. Bei Übereinstimmung die achtstellige PIN eingeben und **AMS-Terminal koppeln** bestätigen. Nach dem Neustart kann das Terminal unter **Geräte** umbenannt werden.
4. Eine aktive Spule mit hinterlegter NFC-Kennung scannen. Drucker, AMS oder AMS HT und Fach wählen. Belegung kontrollieren und **Speichern** antippen. Die Änderung gilt für Spulenwerk. Der Drucker erhält keinen Schreibbefehl. Während eines Drucks bleibt die Zuordnung gesperrt.

**Externe Eingänge ab 1.22.1.** Am H2C stehen EX1 (`ext0`) und EX2 (`ext1`) auf der Terminalseite **Extern** nach den AMS- und HT-Fächern. Die Webansicht nennt sie **Extern 1** und **Extern 2**. Beide Plätze sind unabhängig von AMS 1 Fach 1 (`0:0`). Scanne die Spule, wähle den Drucker und den externen Platz und bestätige mit **Speichern**. Bei anderen Modellen zeigt das Terminal extern konfigurierte, gemeldete oder bereits belegte Eingänge. Eine bestehende Kopplung bleibt erhalten.

**Übersicht ohne Tag.** Das gekoppelte Terminal kann alle 15 Sekunden die Belegung abrufen. Spulenwerk verwendet vorhandene Druckerberichte und die Live-Auswertung. Bei einem Ausfall bleiben die zuletzt bekannten Fächer sichtbar. Gewicht und Verbrauch werden beim Abruf nicht gebucht. Nach einem Update bleibt die Kopplung erhalten.

**Geräteschnittstelle.** Über TLS-PSK liefert `PUT /v1/ams/lookup` mit `{"overview":true}` das Feld `roll` mit dem Wert `null` und das Array `printers`. Mit `{"nfc":"R11"}` enthält `roll` die aktive Spule des Kontos. Unbekannte oder archivierte Tags liefern HTTP 404. Pro Drucker enthalten `keys` alle Fächer, `mapping.slots` die Belegung und `colors` die Farben. `amounts` enthält je zugewiesener Spule `used` und `remaining` in Milligramm. Unbekannte Werte sind `null`. Der virtuelle Rest berücksichtigt bereits verteilte Rollenwechsel. Bei `offline` ist der gespeicherte Bestand maßgeblich. Ohne Live-Überwachung gilt der letzte manuell empfangene Status. Änderungen erfolgen ausschließlich über die bestehende Zuordnung mit `PUT /v1/ams/slot`.

Der letzte Kontakt zeigt den Zeitpunkt der letzten Anfrage. **Zugriff entziehen** sperrt nur dieses Terminal. Bei geänderter Server-IP das Terminal neu koppeln und den alten Eintrag entfernen.

## Filamentwaage und Firmware

Das separate Projekt [Filament-Waage](https://github.com/e2mars82/Filament-Waage) enthält die ESP32-Firmware, die [Verdrahtung](https://github.com/e2mars82/Filament-Waage/blob/main/Verdrahtung.pdf) und die [Anleitung zum Firmware-Update](https://github.com/e2mars82/Filament-Waage#webui-einstellungen-und-ota).

**Prüfe vor der Installation die [Firmware-Version](https://github.com/e2mars82/Filament-Waage/blob/main/include/Config.h).** Die Kopplung setzt mindestens Version 6.1 voraus, die Fernsteuerung 6.3 und das Schreiben von Handy-Links 6.5. Die [GitHub-Veröffentlichung V5.8](https://github.com/e2mars82/Filament-Waage/releases/tag/V5.8) unterstützt die Kopplung noch nicht.

### Waage verbinden

1. Sichere die SD-Karte der Waage und den Bestand. Verbinde Waage und Server mit demselben lokalen IPv4-Netz. Reserviere dem Server im Router eine feste Adresse.
2. Öffne in Spulenwerk **Geräte → Pairing starten** und auf der Waage **Einstellungen → Filamentverwaltung → Mit Spulenwerk koppeln**.
3. Vergleiche den Fingerabdruck mit dem Display der Waage. Bei Übereinstimmung gib die angezeigte PIN lokal am Server oder über HTTPS ein.
4. Wähle, welche Seite beim ersten Abgleich für bereits bekannte Tag-IDs Vorrang hat. Standardmäßig ist das Spulenwerk. Bestätige mit **Koppeln und synchronisieren**.
5. Prüfe unter **Geräte → Daten für die Waage ansehen** die übertragenen Spulen. Für die Waage berücksichtigt Spulenwerk aktive Rollen mit NFC-Kennung und bekanntem Nettogewicht.

Die Suche verwendet UDP 42100 am Server, die Kopplung TCP 443 an der Waage und der laufende Abgleich TCP 8443 am Server. Fotos und Notizen bleiben auf dem Server.

## Smartphone und NFC

Melde dich auf dem Android-Handy im Browser an und wähle **Menü → App herunterladen**. Öffne die App, trage über **⋮ → Servereinstellungen** die Serveradresse ein und halte einen Tag an das entsperrte Handy. Auf dem iPhone kannst du einen vorbereiteten Spulenwerk-Link auf einem NFC-Tag öffnen.

## Sichern und aktualisieren

Sichere vor dem Update bei gestopptem Server das gesamte Datenverzeichnis mit `bestand.sqlite` und gegebenenfalls `printer.key`. Der Download unter **Daten** enthält nur das eigene Konto. Die Schlüsseldatei separat aufbewahren. Sie enthält den Schlüssel für die Gerätezugänge und ist in der SQLite-Sicherung nicht enthalten. Unter Docker findest du die Datei in `/data`, unter Windows im Ordner `data`. Bewahre beides vertraulich auf.

Bei einer Docker-Installation aus einem Git-Klon aktualisierst du im bisherigen Projektordner mit `git pull --ff-only` und anschließend `docker compose up -d --build`. Behalte das bestehende Volume und den Compose-Projektnamen bei.

[Handbuch](HANDBUCH.md) · [Android-App und Build-Anleitung](android/README.md) · [Versionsverlauf](CHANGELOG.md)
