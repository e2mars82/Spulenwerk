# Spulenwerk – lokale Filamentverwaltung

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

## Navigation und AMS ab 1.14.0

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

**AMS** zeigt den ausgewählten Drucker. Die Auswahlliste zeigt auch den Druckstatus. Beim ersten Öffnen hat ein laufender Druck Vorrang. Die Auswahl und Spaltenbreiten bleiben auf dem Gerät gespeichert. Ziehe die Trennlinie, verwende die Pfeiltasten oder setze die Breite mit einem Doppelklick zurück. Auf kleinen Bildschirmen stehen die Hauptbereiche untereinander. Die aktive Spulenliste lässt sich nach Material, Farbe und Hersteller sowie per Textsuche einschränken.

### Virtueller Verbrauch

Enthält die Druckdatei ein Vorschaubild der gewählten Druckplatte, erscheint es in der Live-Ansicht. Tippe darauf, um es zu vergrößern. Tippe unter einem belegten AMS-Fach auf die Spule oder die Restmenge. Die Details öffnen sich über der AMS-Ansicht. Beim Schließen bleiben Druckerauswahl und Filter erhalten.

Die Spulendetails zeigen den gebuchten Bestand als Anteil der Originalfüllung. „Verbraucht“ ist die Differenz zur Originalfüllung und berücksichtigt auch Wiegungen und Korrekturen. Der laufende Druck erscheint separat mit dem geschätzten Verbrauch und der virtuellen Restmenge. Unter **Letzte Drucke** stehen bis zu fünf gebuchte Drucke mit dem Verbrauch dieser Spule. Die vollständige Historie und die Fotoverwaltung kannst du darunter aufklappen.

1. Unter **Menü → Einstellungen → Geräte & Diagnose → Geräte** die Live-Überwachung des Druckers einschalten. Der Server benötigt lokalen MQTT-Zugriff und Zugriff auf implizites FTPS über TCP 990 und den passiven Datenkanal. Er nutzt den hinterlegten LAN-Code erst nach Abgleich mit dem MQTT-Zertifikat.
2. Spulenwerk vergleicht den gemeldeten Datei- oder Auftragsnamen mit dem Hauptverzeichnis und `/cache`. Es berücksichtigt kodierte Leerzeichen, Pluszeichen, Punkte und Unterstriche und fordert den Originalnamen des Treffers an. Es liest G-Code oder eine geslicte 3MF-Datei mit eindeutig erkennbarer Druckplatte. Temporäre Dateien werden nach der Analyse geschlossen und entfernt. Das Downloadlimit liegt bei 256 MiB, die entpackte G-Code-Datei darf maximal 512 MiB groß sein. Bei fehlender eindeutiger Datei, abweichender Layerzahl oder blockiertem Zugriff erscheint ein Hinweis.
3. **Bisher** summiert abgeschlossene Layer. **Dieser Layer** ist der Bedarf der gesamten aktuellen Schicht. **Gesamtplan** umfasst den ganzen Auftrag. Nach Abschluss zählt auch der letzte Layer. Kleine Mengen unter einem Gramm erscheinen in Milligramm. Die Anzeige folgt den gemeldeten Layerwechseln und holt übersprungene Meldungen über die kumulierten Werte nach.
4. **Layer und Fächer** zeigt Verbrauch und Durchschnitt bis zu einer beliebigen Schicht. T0, T1 usw. sind Filamente des Slicers. Fehlt die Zuordnung des Druckers, kann Spulenwerk bei nur einem Filament das aktive Fach verwenden. Mehrdeutige Zuordnungen hier manuell setzen. Diese Zuordnung gilt für die Anzeige und die G-Code-Buchung des aktuellen Auftrags.

Die Berechnung verteilt das vom Slicer angegebene Filamentgewicht anhand der Extrusionswege. Sie berücksichtigt Werkzeugwechsel, Rückzüge, relative und absolute Extrusion sowie Positionsrücksetzungen. Ohne Gewichtsangabe dienen Durchmesser und Dichte als Grundlage. Fehlende Angaben werden mit 1,75 mm und Materialrichtwerten ergänzt, bei unbekanntem Material mit 1,24 g/cm³. Spülvorgänge, Startsequenzen und druckerspezifische Makros können die Schätzung beeinflussen.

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

### Prüffälle

Unter **Prüfen** die vorgeschlagenen Spulen und Verbrauchsmengen kontrollieren. Fehlende Angaben ergänzen. **Geprüft – alles okay** zieht die angezeigten Mengen gemeinsam ab und schließt den Fall. Schlägt eine Buchung fehl, bleibt der gesamte Fall offen.

Beim Anlegen oder Bearbeiten einer Spule ein Foto auswählen, **Pipette** aktivieren und auf das Filament tippen. Der HEX-Wert lässt sich erneut auswählen oder zurücksetzen. Erst **Speichern** übernimmt die Änderung. Der Farbname bleibt frei einstellbar.

**Überspringen** nimmt den Eintrag aus der offenen Liste. Unter **Menü → Einstellungen → Historie** lässt er sich erneut prüfen oder über **Zurück zu offenen Fällen** wieder aufnehmen. **Ohne Buchung abschließen** erledigt den Eintrag nach Bestätigung endgültig. In beiden Fällen bleibt das Gewicht unverändert.

## Bestand und AMS auf dem Handy ab 1.12.0

Im **Bestand** blenden **Kennzahlen** und **Filter** die beiden Bereiche unabhängig ein und aus. Die Auswahl bleibt auf dem Gerät gespeichert. Eingeklappte Filter wirken weiter. Auf schmalen Bildschirmen stehen zwei Spulen nebeneinander.

Unter **AMS** ohne vorausgewählte Spule das gewünschte Fach antippen. Links Hersteller und Farbe wählen. Rechts erscheint die gefilterte Liste. Spule auswählen und speichern oder den Farbkreis direkt ins Fach ziehen. Zum Lösen die belegte Spule zurück nach links ziehen. Ziehen speichert sofort.

In der Android-App bei geöffnetem Fachdialog den NFC-Tag ans Handy halten. Die aktive Spule wird auch bei eingeklappten oder abweichenden Filtern sofort zugeordnet und ersetzt die bisherige Belegung des Fachs. Ein unbekannter oder archivierter Tag ändert nichts. Nach dem Schließen des Fachdialogs öffnet ein Scan wieder die normale Spulenansicht.

## AMS-Übersicht ab 1.11.0

1. Unter **Geräte** den Drucker und die Filamentzuführung einrichten. Im Reiter **AMS** erscheinen die gemeldeten Einheiten je Drucker. Ohne Meldung dient die konfigurierte Zuführung als Vorgabe.
2. Die Fachfarbe stammt aus der Druckermeldung. Fehlt sie, zeigt das Fach die Farbe der zugeordneten Spule. Der Punkt neben der Spulennummer zeigt immer die Bestandsfarbe. Bei ausgeschalteter Überwachung aktualisiert **Status abrufen** die Anzeige manuell.
3. Aktive Spule suchen und auf das Fach ziehen oder nacheinander Spule und Fach antippen. Ein Wechsel innerhalb eines Druckers gibt das bisherige Fach frei. Zum Wechsel zwischen Druckern zuerst die alte Zuordnung über den Stift lösen.
4. Bei einem laufenden Druck bleiben die Zuordnungen gesperrt. Fächer mit geplanten Gramm unter **Spulen zuordnen** bearbeiten. Änderungen gelten nur in Spulenwerk. Die Spule selbst am Drucker einlegen.

## Automatische Druckersuche ab 1.10.0

1. **Geräte → Drucker einrichten** öffnen. Spulenwerk wartet 45 Sekunden auf SSDP-Ankündigungen der Drucker. Gleichzeitig geöffnete Assistenten teilen sich das Suchfenster. **Erneut suchen** startet nach Ablauf einen neuen Durchlauf.
2. Den gewünschten Drucker auswählen. Name, Modell, Seriennummer und IP werden vorgeschlagen. Die tatsächliche Filamentzuführung auswählen. Bereits eingerichtete Drucker sind markiert. Über **Bearbeiten** lässt sich eine neue IP für die gespeicherte Seriennummer übernehmen.
3. IP und Seriennummer direkt am Drucker vergleichen. Geräteankündigungen sind nicht authentifiziert. **Weiter** vergleicht die ausgewählte Seriennummer vor dem Speichern mit dem Druckerzertifikat. Bei einem Widerspruch Adresse und Gerät prüfen.
4. Für den lokalen MQTT-Zugriff den LAN-Code des Druckers eintragen. Das Speichern und die Aktivierung der Überwachung erfolgen erst nach Bestätigung. Durch die Suche allein wird kein Drucker eingerichtet.

Die Suche empfängt nur Ankündigungen am Spulenwerk-Server. Sie benötigt keinen LAN-Code. Für MQTT über TLS muss sich Spulenwerk auch beim reinen Lesen anmelden. Die Cloud-Verbindung kann bestehen bleiben, soweit die Firmware lokalen Zugriff zulässt. Ein Mitschnitt der verschlüsselten Verbindung liefert keine lesbaren Druckberichte.

**Wenn kein Gerät erscheint**, prüfe, ob Server und Drucker im selben Heimnetz sind und eingehende UDP-Meldungen auf Port 2021 und 1990 den Server erreichen. WLAN-Client-Isolation, getrennte VLANs, Docker-Netzwerke oder ein bereits belegter Port können die Erkennung verhindern. Die mitgelieferte Compose-Konfiguration nutzt das Host-Netzwerk. Die manuelle IP-Eingabe und die Erkennung per Zertifikat bleiben verfügbar. [Technische Hinweise zur Geräteerkennung](https://github.com/voska/bambu/blob/main/docs/protocol.md#discovery)

## Bambu Lab im Cloud-Betrieb ab 1.9.0

Spulenwerk kann mehrere Drucker gleichzeitig über ihr lokales Netzwerk beobachten. Es liest den MQTT-Statuskanal und nutzt für die Layeranalyse FTPS. Spulenwerk sendet nur die Statusanfrage `pushall` und benötigt kein Bambu-Kontopasswort. Der LAN-Code selbst kann weitergehende Rechte haben. Den Code vertraulich behandeln. Ob der Drucker während der Cloud-Verbindung lokale Meldungen liefert, hängt von Modell und Firmware ab.

1. Vor dem Update Datenbank und `printer.key` sichern. Den Server mit demselben Datenordner oder Docker-Volume aktualisieren. Nur eine Serverinstanz verwenden.
2. Am Drucker die Cloud-Verbindung beibehalten und **LAN Only** ausgeschaltet lassen. Für Spulenwerk ist kein Entwicklermodus vorgesehen. Den LAN-Zugangscode am Drucker ablesen. Der Server benötigt Zugriff auf TCP 8883 im Heimnetz.
3. Unter **Geräte → Drucker einrichten** oder **Bearbeiten** das Modell und die tatsächliche Zuführung wählen. Im dritten Schritt **Live-Überwachung automatisch starten** aktivieren. Vorhandene Profile bleiben bis zur Aktivierung im Einzelabruf. Bei der ersten Verbindung die Geräteadresse sorgfältig prüfen.
4. Nach **Live · Nur Lesen** auf Statusmeldungen warten. Unter **Spulen zuordnen** jedes belegte Fach mit einer aktiven Rolle verbinden. Bei einem Spulenwechsel die Zuordnung vor dem nächsten Druck prüfen. Die Anzeige liest ausschließlich eingehende Meldungen. Bei einzelnen Firmwareständen erscheinen Teilinformationen erst bei der nächsten Änderung.

| Modell | Zuordnung |
|---|---|
| A1 und A1 mini | Externe Spule oder die gemeldeten Fächer des AMS Lite |
| P1S | Externe Spule oder AMS mit getrennten Fachnummern für mehrere Einheiten |
| H2C | Zwei externe Positionen sowie die vom Drucker gemeldeten AMS- und AMS-HT-Fächer. Die Zuordnung beider Extruder vor dem Druck prüfen. |

Der Server verbindet sich nach einem Neustart automatisch mit aktivierten Profilen und versucht bei Unterbrechungen erneut eine Verbindung. Der Browser muss dafür nicht geöffnet bleiben. Unter **Geräte** erscheinen gemeldeter Druckname, Fortschritt, Restzeit in Minuten, Düsen- und Betttemperatur sowie die gemeldete AMS-Belegung.

### Verbrauch nach Druckende

- **Einmaliger Slicer-Plan** – Vor dem nächsten Druck den exakten gemeldeten Drucknamen und die Slicer-Schätzung in ganzen Gramm für alle verwendeten Fächer eintragen. Der Plan gilt nur für den nächsten beobachteten Start. Ein übereinstimmender, vollständig beobachteter Druck mit erfolgreichem Abschluss bucht die geplanten Mengen ab. Dieser Weg funktioniert auch ohne AMS-Reststände.
- **Optionale AMS-Schätzung** – Ohne Plan kann Spulenwerk bei aktivierter Option den Rückgang der gemeldeten Restprozente mit der Originalfüllung multiplizieren. Bei einer 1.000-g-Spule ergeben 65 auf 62 Prozent geschätzte 30 g. Die Spule muss bereits bei der Zuordnung eine eindeutige gemeldete RFID-Kennung haben. Fehlende, steigende oder auf null fallende Reststände sowie unklare Fachwechsel erlauben keine verlässliche Schätzung. Das gilt auch für Drucker, die kein aktives Fach melden.
- **Prüffall** – Fehlen eindeutige Angaben zum Auftrag oder zum Verbrauch, erfolgt kein automatischer Abzug. Unter **Historie** den Vorgang prüfen und den tatsächlichen Bestand bei Bedarf mit der Waage korrigieren. Ohne Start- und Endmeldung kann ein ganzer Druck unerkannt bleiben.

Die Quellen **Slicer** und **AMS** in der Historie kennzeichnen Schätzwerte. Ein direkt gemessener Verbrauch pro Rolle steht im lokalen Statuskanal nicht zuverlässig zur Verfügung. Beim Wechsel der Spule oder des Druckauftrags gespeicherte Pläne prüfen. Bei laufendem Druck ist die Zuordnung gesperrt.

## Papierkorb und Waagenabgleich ab 1.8.0

Über die Kästchen im **Papierkorb** einzelne Spulen oder **Alle auswählen** markieren. Oben erscheinen **Wiederherstellen**, **Endgültig löschen** und **Auswahl aufheben**. Die Auswahl wird gemeinsam bestätigt. **Papierkorb leeren** erscheint nur ohne Auswahl.

Wiederhergestellte Spulen gelangen mit Fotos und Buchungen zurück in den Bestand oder ins Archiv. Eine inzwischen belegte Tag-ID bleibt bei der aktuellen Spule. Bei mehrfach ausgewählter freier Tag-ID erhält sie die zuletzt gelöschte ausgewählte Spule. Die Bestätigung nennt alle Nummern, die ohne Tag zurückkehren. Bei Bedarf abbrechen und die gewünschte Spule zuerst einzeln wiederherstellen.

Spulenwerk vergleicht bei den Statusmeldungen der gekoppelten Waage den Stand des synchronisierbaren Bestands. Bei Abweichungen fordert der Server über die bestehende Fernsteuerung einen neuen Abruf an. Eine schreibbereite Waage mit Firmware 6.5 muss damit normalerweise nicht bis zur nächsten regulären Prüfung warten. Lokale ausstehende Änderungen und manuelle Befehle haben Vorrang. Ein neuer Versuch erfolgt bei weiterhin gemeldetem Rückstand frühestens nach acht Sekunden.

Nach einem vollständigen Bestandsabruf merkt sich Spulenwerk pro Waage die Vergleichswerte. Reine Gewichtsänderungen können bei zwischenzeitlichen Änderungen an anderen Spulen übernommen werden. Bei widersprüchlichen Änderungen an derselben Spule oder unklarer Zuordnung bleibt der Versionsschutz aktiv. Vor dem Update Datenbank und Schlüssel sichern und offene Wiegungen abschließen. Beim Serverstart wird die Datenbank automatisch erweitert.

## Mehrfachauswahl ab 1.7.0

Im **Bestand** oben nach Hersteller und Material filtern oder in der Sortierung **Hersteller A–Z** bzw. **Hersteller Z–A** wählen. Einzelne Spulen am Kästchen neben dem Hersteller markieren. **Alle Treffer** wählt sämtliche Treffer des aktuellen Filters aus, auch weiter unten auf der Seite.

Mit **Archivieren** bleiben die Tag-IDs reserviert. Unter **Status → Archiv** lassen sich mehrere Spulen wieder **Aktivieren**. **Löschen** verschiebt die Auswahl in den Papierkorb und gibt die Tag-IDs frei. Für das endgültige Löschen den Papierkorb öffnen.

Die Auswahl bleibt beim Sortieren bestehen. Ausgefilterte oder zwischenzeitlich geänderte Spulen verlieren ihre Markierung. Die angezeigte Anzahl vor dem Bestätigen prüfen. Bei einem Konflikt während der Ausführung wird die gesamte Aktion zurückgenommen.

## Spulenfotos und Android-Download ab 1.6.0

Den Server mit dem bisherigen Datenordner aktualisieren. Vorher Datenbank und printer.key sichern. Beim Windows-Start wird Pillow automatisch installiert. Docker mit `docker compose up -d --build` im bisherigen Projekt aktualisieren. Die Datei Spulenwerk-NFC-1.1.0.apk gehört neben main.py und darf nicht im öffentlichen static-Ordner liegen.

Auf dem Android-Handy im Browser anmelden und unter **Menü → App herunterladen** die signierte Version 1.4.0 speichern. Die Adresse `/api/android.apk` verlangt auch beim Direktaufruf eine gültige Sitzung. Die App hat oben rechts das Menü **⋮ → Neu laden / Servereinstellungen**.

Unter **Details → Foto aufnehmen** oder **Bild auswählen** wird das neue Foto direkt gespeichert. Beim Anlegen und Bearbeiten wird es erst zusammen mit der Spule gespeichert. Pro Spule sind bis zu zehn Aufnahmen möglich. Das neueste Bild erscheint im Bestand und nach dem NFC-Scan. In den Details lassen sich weitere Bilder über die Miniaturen anzeigen und das ausgewählte Foto einzeln löschen.

Die Weboberfläche verkleinert die Aufnahme vor der Übertragung. Der Server prüft sie und speichert JPEGs mit maximal 1600 Pixeln Kantenlänge sowie eine kleinere Vorschau in SQLite. Die Bilder sind in der SQLite-Sicherung enthalten und bleiben beim Verschieben in den Papierkorb erhalten. Das endgültige Löschen der Spule entfernt auch ihre Bilder. Die Waage erhält keine Fotos. Für einen vorgeschalteten Proxy Uploads von mindestens 5 MB erlauben.

## Papierkorb und Android-App ab 1.5.0

Vor dem Update die SQLite-Sicherung und den Schlüssel printer.key sichern. Den bisherigen Datenordner weiterverwenden. Die Migration erfolgt beim nächsten Serverstart.

Mit **Details → Spule löschen** verschiebst du eine aktive oder archivierte Spule in den Papierkorb. Ihre Tag-ID ist sofort wieder frei. Die Spule entfällt beim nächsten erfolgreichen Waagenabgleich und im CSV-Export. Der physische Chip bleibt unverändert. **Archivieren** behält die Tag-ID.

**Papierkorb → Wiederherstellen** bringt eine Spule samt Buchungen in ihren bisherigen Bereich zurück. Bei neu vergebener Kennung steht **Ohne Tag wiederherstellen** zur Verfügung. **Endgültig löschen** entfernt eine einzelne Spule, **Papierkorb leeren** alle angezeigten Spulen nach Bestätigung. Ihre Buchungen werden entfernt, die Anteile anderer Rollen in gemeinsamen Druckaufträgen bleiben bestehen. Stammdaten wie Hersteller und Material sowie frühere Sicherungen bleiben erhalten.

Die Android-App **Spulenwerk NFC** liest bei geöffneter App direkt über Android und verwendet die Weboberfläche des konfigurierten Servers. Die [Anleitung im Android-Ordner](android/README.md) beschreibt die Einrichtung. Für das iPhone bleibt der bisherige NDEF-Link verfügbar.

## NFC am Handy ab Spulenwerk 1.4.0 und Waage 6.5

Ein NFC-Tag mit einem Spulenwerk-Link öffnet eine Rolle auf Android und ab iPhone XS. Das Handy braucht Zugang zum Server im Heimnetz. Bekannte Kennungen zeigen die Rolle, unbekannte öffnen den vorausgefüllten Rolleneditor. Erst Speichern legt eine Rolle an. Bereits von der Waage mit Hersteller und Material „Unbekannt“ angelegte Rollen öffnen sich direkt zum Bearbeiten. Der Link funktioniert auch nach der Anmeldung.

### Windows für das Handy einrichten

1. Datenbank, printer.key und SD-Karte sichern. Den bisherigen Server beenden und die neuen Dateien im selben Projektordner installieren. Beim ersten Start einmal mit Start-Spulenwerk.bat lokal das Passwort festlegen und den Server danach beenden. Den Ordner data behalten.
2. Für den direkten Scan in Android Chrome **Start-Spulenwerk-HTTPS.bat** verwenden. Bei mehreren Netzwerkkarten die private IPv4-Adresse des PCs im WLAN wählen. Eine feste IP oder DHCP-Reservierung verwenden. Die Konsole zeigt die Adresse an. Nur im eigenen LAN freigeben. Die Waage verwendet weiterhin den separaten Geräteport 8443.
3. Beim ersten HTTPS-Start entstehen unter data das Serverzertifikat handy.crt, der private Serverschlüssel handy.key und das öffentliche Vertrauenszertifikat Spulenwerk-CA.cer. Der Signaturschlüssel der lokalen CA wird nicht gespeichert. Nur **Spulenwerk-CA.cer** über einen vertrauenswürdigen Weg auf das Handy übertragen. Niemals eine .key-Datei weitergeben. Vor der Installation den SHA-256-Fingerabdruck mit der Ausgabe auf dem PC vergleichen. Ein CA-Zertifikat verändert das Vertrauen des Geräts. Nur das selbst erzeugte Zertifikat installieren und nach Ende der Nutzung entfernen.
4. Unter Android in den Sicherheitseinstellungen die Installation eines CA-Zertifikats wählen. Auf dem iPhone das Profil installieren und [das Vertrauen für SSL aktivieren](https://support.apple.com/de-de/102390). Die Adresse aus der Konsole am Handy öffnen und prüfen, dass keine Zertifikatswarnung erscheint. Auch der PC-Browser benötigt Vertrauen, falls er diese URL verwendet. Es wird kein Zertifikat automatisch installiert. Die erzeugten Zertifikate gelten ein Jahr für die gewählte IP. Bei Adressänderung oder Ablauf die drei Zertifikatsdateien separat sichern und aus data verschieben, das alte Vertrauen entfernen und neu einrichten.
5. Alternativ einen vorhandenen vertrauenswürdigen HTTPS-Reverse-Proxy verwenden, auch mit Docker. **Start-Spulenwerk-Handy.bat** bindet ebenfalls an die LAN-Adresse. Ohne vorhandene Zertifikate verwendet diese Variante unverschlüsseltes HTTP, einschließlich Anmeldung. Direkter Web-NFC-Zugriff erfordert HTTPS. Die normale Start-Spulenwerk.bat bleibt auf den PC beschränkt.

### Vorhandene und neue Tags

- **Vorhandene FS1-/FS2-Tags** – Zuerst Firmware 6.5 installieren. Spulenwerk über die dauerhaft vom Handy erreichbare URL öffnen. Unter Geräte die gekoppelte Waage auswählen, Rolle mit Tag auflegen und den Abgleich abwarten. Unter Spule und NFC auf **Handy-Link schreiben** tippen. Vor der Bestätigung Kennung und URL prüfen. Nur eigene beschreibbare Tags verwenden. Die Umstellung ersetzt die bisherigen Tag-Daten. Die Rollenkennung bleibt erhalten, die übrigen Angaben stehen in der Datenbank. Den Tag bis zur erfolgreichen Rückmeldung am Leser lassen. Bei einem Abbruch die Kennung prüfen. Ältere Waagen-Firmware vor der Benutzung solcher Tags aktualisieren.
- **Android** – Im Bestand **NFC scannen → Scan starten** wählen. NFC aktivieren und den Zugriff erlauben. Bei einem unterstützten NDEF-Tag wird der Spulenwerk-Link oder, soweit verfügbar, die Seriennummer als UID ausgewertet. Für einen neuen leeren Tag über **NFC scannen → Neuen Tag vorbereiten** einen eigenen Link erzeugen. Android kann ihn bei unterstützten leeren NDEF-Tags über **Auf leeren Tag schreiben** speichern. Dieses Schreiben überschreibt keine vorhandene NDEF-Nachricht.
- **iPhone und Android** – Einen vorbereiteten Tag bei aktivem Bildschirm ans Handy halten und die Meldung antippen. Auf dem iPhone findet der Scan außerhalb des Browsers statt. Leere Tags über Waage, Android oder eine NFC-Schreib-App vorbereiten. Den Link einer bereits zugeordneten Rolle gibt es unter **Details → Handy-Link**. In einer Schreib-App eine einzelne URL als ersten NDEF-Eintrag speichern, keinen Text. Für Rollen ohne Kennung zuerst eine eindeutige NFC-Kennung im Editor vergeben.
- **Grenzen** – Die Waage unterstützt kurze NDEF-URL-Einträge auf kompatiblen NTAG21x mit höchstens 144 Nutzbytes. Der Link enthält nur die Kennung und keinen Zugangsschlüssel. Die aktuelle Serveradresse einschließlich Protokoll und Port muss für alle Handys erreichbar bleiben. Bei einer Änderung die Links neu schreiben. NFC-Kennungen sind keine Zugangsberechtigung. Der Tag ist kein Beleg für die Identität des Nutzers.

Plattformhinweise von [Chrome](https://developer.chrome.com/docs/capabilities/nfc), [Android](https://developer.android.com/develop/connectivity/nfc/nfc) und [Apple](https://developer.apple.com/documentation/corenfc/adding-support-for-background-tag-reading).

## Auswahl und Spulentypen ab 1.3.0

Die obere Navigation bleibt beim Scrollen sichtbar. Im Bestand bleiben zusätzlich Kennzahlen, Suche und Filter oben. Auf sehr niedrigen Bildschirmen kann der Filterbereich separat gescrollt werden.

Im Rolleneditor enthalten **Hersteller** und **Material** auch frühere Produktangaben, archivierte Rollen, Produkte ohne NFC und die von Waagen empfangenen eigenen Listen. **＋ Neu eingeben** erlaubt weitere Namen.

Unter **Spulentypen** Namen und Leergewicht in Gramm anlegen, bearbeiten oder ungenutzte Typen löschen. Mindestens ein Typ bleibt für das Waagenprotokoll erforderlich. Die Auswahl im Rolleneditor übernimmt das Leergewicht. Eine spätere Änderung des Standardwerts aktualisiert zugeordnete Rollen mit dem bisherigen Standardwert oder unbekannter Tara. Individuell abweichende Werte bleiben erhalten. Die Nettobestände ändern sich dabei nicht.

Beim Update werden bestehende Spulentypen aus dem bisherigen Katalog und ergänzend aus allen Rollen übernommen. Die Waagen holen die zentrale Liste beim nächsten Abgleich ab, normalerweise innerhalb von 30 Sekunden. Alternativ unter **Geräte** die Waage auswählen und **Bestand synchronisieren** drücken. Firmware 6.4 bietet bei mehr als sechs Typen zusätzliche Seiten am Touchscreen. Im gekoppelten Betrieb erfolgt die Verwaltung der Spulentypen auf dem Server. Im lokalen Betrieb bleibt die Verwaltung auf der Waage verfügbar.

## Automatische Aktualisierung ab 1.2.2

Nach der Anmeldung prüft der aktive Tab alle drei Sekunden per AJAX den Serverstand. Änderungen aus anderen Sitzungen und von synchronisierten Waagen erscheinen ohne Neuladen. Bei unveränderten Daten liefert der Server nur HTTP 204. Beim Zurückkehren in den Tab wird sofort geprüft. Nach Verbindungsfehlern versucht es die Anwendung automatisch erneut.

Suche, Filter, Sortierung, Waagenauswahl und offene Formulare bleiben erhalten. Die Live-Abfragen der Waagen und Drucker laufen unabhängig. Ohne laufende Überwachung aktualisiert **Status abrufen** den Druckerstatus.

## Waagen fernsteuern mit Spulenwerk 1.2.0 und Firmware 6.3

1. Datenbank, printer.key und SD-Karte sichern. Die bisherige Instanz beenden. Im selben Projektordner aktualisieren und die BAT-Datei neu starten oder das bestehende Compose-Projekt neu bauen. Das Datenverzeichnis und den Schlüssel beibehalten.
2. Auf einer Waage mit passender min_spiffs-Partitionierung ab Firmware 5.9 die Datei firmware-v6.3.bin in den OTA-Einstellungen der Waagen-WebUI hochladen. Beim Neustart die Plattform leer lassen. Kopplungen aus 6.1 und 6.2 bleiben erhalten.
3. **Geräte → Filamentwaagen → Gekoppelte Waage** öffnen. Bei mehreren Geräten die Kennung wählen und über **Umbenennen** einen eindeutigen Namen vergeben. Eine einzelne Waage ist vorausgewählt. Bei Bedarf über **Display wecken** prüfen, welches Gerät ausgewählt ist.
4. Leere Plattform mit **Tara setzen** nullen. Rolle auflegen und den Tag am Leser belassen. **Wiegen** fordert eine neue Messreihe an. Die Live-Anzeige aktualisiert sich auch ohne Klick. **Nettogewicht speichern** übernimmt nach Bestätigung das gemessene Bruttogewicht abzüglich des hinterlegten Spulenleergewichts. Die Firmware prüft Tag, Revision und eine Abweichung von höchstens 3 g vom bestätigten Wert. Währenddessen die Rolle liegen lassen. Die Rückmeldung zum Abgleich abwarten. Dieselbe Messung nicht zusätzlich als Korrektur eintragen.
5. Unter **Spule und NFC** lassen sich der hinterlegte Spulentyp samt Leergewicht zuweisen und die gespeicherten Rollendaten auf den passenden Tag schreiben. Die Zuweisung ändert das Nettogewicht erst bei einer erneuten Buchung. NFC-Schreiben ist eine separate Aktion und überschreibt die bisherigen Tag-Daten. Die Firmware kann bei der Erkennung unbekannter Tags wie bisher selbst eine Rolle anlegen.
6. **Uhrzeit, Anzeige und Sensor** bietet Zeitabgleich, Display-Wecken, Abschaltzeit, Nachkommastellen, Status-LED und HX711-Kalibrierfaktor. Nur bekannte Kalibrierwerte eintragen. WLAN, Touchkalibrierung, LED-Farben und Firmwareupdates bleiben über den Link zur Waagen-WebUI erreichbar.

Der Server liefert in jeder Antwort auf die Geräteabfrage UTC-Millisekunden. Die Waage setzt die Uhr bei der ersten Antwort, anschließend spätestens alle 15 Minuten bei bestehender Verbindung, bei größerer Abweichung oder auf Anforderung. Die Serveruhr muss stimmen. Eine Internetverbindung ist dafür nicht erforderlich. Ohne Verbindung läuft die Uhr bis zum Neustart weiter. Im lokalen Modus verwendet die Waage NTP.

Die Firmware ruft über den bestehenden Geräteport PUT /v1/control auf. Die Geräteidentität wird über den individuellen TLS-Schlüssel bestimmt. Der Server hält nur den letzten Live-Status und maximal einen einmalig auslieferbaren Auftrag je Waage im Arbeitsspeicher. Nicht abgeholte Aufträge verfallen nach sieben Sekunden. Nach acht Sekunden ohne Status wird die Fernsteuerung gesperrt. Bei fehlender Bestätigung vor einem neuen Befehl den aktuellen Zustand prüfen. Zeitüberschreitungen schließen eine bereits erfolgte Ausführung nicht aus.

## Entkoppeln ab Spulenwerk 1.1.1 und Waage 6.2

In der Waagen-WebUI unter Einstellungen → Filamentverwaltung auf **Von Spulenwerk entkoppeln** klicken und bestätigen. Der Geräteport nimmt über die bestehende TLS-PSK-Verbindung DELETE /v1/pairing an. Er entfernt ausschließlich den Zugang des authentifizierten Geräts einschließlich seiner Kopie des Erstimports. Rollen und Buchungen bleiben bestehen. Die Waage startet mit ihrem letzten synchronisierten SD-Bestand lokal neu. Bei rein lokaler Trennung unter Geräte den alten Zugang separat entziehen.

## Windows-Start ohne Docker

1. ZIP vollständig entpacken und **Start-Spulenwerk.bat** doppelklicken. Python 3.13 mit TLS-PSK wird benötigt. Beim ersten Start werden die Pakete aus requirements.txt per Internet in die lokale .venv installiert. Bereits eingerichtete Installationen starten ohne Paketdownload.
2. Der Browser öffnet [Spulenwerk](http://127.0.0.1:8080). Beim ersten Start ein Passwort setzen. Die WebUI ist beim BAT-Start nur auf dem PC erreichbar. Der separate Waagendienst nutzt das Heimnetz. Falls Windows nachfragt, den Zugriff nur im privaten Heimnetz erlauben.
3. Das Fenster während der Nutzung geöffnet lassen. Zum Beenden Strg+C drücken. Der Ordner data neben der BAT-Datei enthält die lokale Datenbank und nach der ersten Gerätekonfiguration auch printer.key. Vor einem Umzug beides bei beendetem Programm sichern. Ein Docker-Volume wird nicht automatisch übernommen.

Mit `Start-Spulenwerk.bat --test` in der Eingabeaufforderung startet ein kurzer Selbsttest mit temporärer Datenbank ohne Browser. Bei belegtem Port 8080 vor dem Start in derselben Eingabeaufforderung `set PORT=8081` ausführen. Die Geräteports bleiben fest.

Die aktuelle Versionsnummer steht in main.py, im Seitenkopf und unter /health. Änderungen sind in [CHANGELOG.md](CHANGELOG.md) dokumentiert.

## ESP32-Waagen ab Firmware 6.1

Vor dem Update die Datenbank und die Datei /data/printer.key separat sichern. Der Schlüssel schützt sowohl Druckerzugänge als auch die individuellen Waagenschlüssel. Die SQLite-Sicherung allein enthält diesen Schlüssel nicht. Im bestehenden Compose-Projekt mit demselben Volume aktualisieren. Nicht parallel eine zweite Instanz mit eigenem Datenverzeichnis starten.

Die Compose-Datei verwendet für den UDP-Broadcast das Host-Netzwerk eines Linux-Hosts. Das benötigt keine privilegierten Container. In Docker Desktop ist Host Networking gesondert zu aktivieren und die Weitergabe von LAN-Broadcasts vor Ort zu prüfen. Falls die Suche dort nicht funktioniert, den Dienst nativ auf dem LAN-Host mit Python 3.13 und TLS-PSK betreiben. Dazu SCALES=1 als Umgebungsvariable setzen und im Projektordner `python -m uvicorn main:app --host 0.0.0.0 --port 8080 --no-access-log` mit einem Prozess ausführen. DATA_DIR auf das bestehende Datenverzeichnis setzen. Ohne SCALES=1 bleibt der Waagendienst beim nativen Start aus. [Docker Host Networking](https://docs.docker.com/engine/network/drivers/host/) und [Python TLS-PSK](https://docs.python.org/3/library/ssl.html#ssl.SSLContext.set_psk_server_callback).

Nur im vertrauenswürdigen LAN betreiben. Firewall auf lokale Geräte beschränken, keine Portweiterleitung. Beide Geräte müssen im selben IPv4-Broadcastnetz liegen, ohne WLAN-Client-Isolation. Dem Server eine feste IP oder DHCP-Reservierung geben.

| Ziel | Verbindung | Zweck |
|---|---|---|
| Spulenwerk | TCP 8080 oder PORT | WebUI |
| Spulenwerk | UDP 42100 | Suche während des Pairings |
| Waage | TCP 443 | HTTPS mit einmaligem Zertifikat für die Kopplung |
| Spulenwerk | TCP 8443 | Bestand über TLS 1.2 mit eigenem PSK je Waage |

Die vorhandene Admin-WebUI verwendet HTTP. Die einmalige PIN deshalb direkt auf dem Server über localhost oder über einen vertrauenswürdigen HTTPS-Reverse-Proxy eingeben. Der dauerhafte Schlüssel erscheint nie im Browser. Den Zugang zur HTTP-WebUI der Waage ebenfalls auf vertrauenswürdige Geräte beschränken.

1. Auf der Waage unter Einstellungen → Filamentverwaltung → Mit Spulenwerk koppeln und hier unter Geräte → Pairing starten wählen. Beide Zeitfenster laufen fünf Minuten. Der Server lauscht nur während der Suche. Die Waage sendet einen öffentlichen Zertifikat-Fingerabdruck, keine Geheimnisse.
2. Die vier SHA-256-Blöcke exakt mit dem LCD vergleichen. Nur bei Übereinstimmung die LCD-PIN eingeben und Koppeln und synchronisieren wählen. Spulenwerk prüft das Zertifikat vor dem Senden und erzeugt eine zufällige Geräte-ID und einen eigenen 256-Bit-Schlüssel. Die Serveradresse ergibt sich aus der HTTPS-Verbindung.
3. Nach dem Neustart den Erstimport unter Geräte prüfen, dann Bestand öffnen. Nach erneuter Kopplung den alten Zugang entziehen. Das Sperren löscht keine Rollen. Bei ausgeschalteter oder gesperrter Verbindung auf der Waage gegebenenfalls wieder lokal wählen.

Beim ersten Kontakt meldet der Server 204. Die Waage liefert den SD-Bestand und eigene Listen. Neue NFC-IDs werden importiert. Bei identischen NFC-IDs hat standardmäßig Spulenwerk Vorrang. Alternativ im Pairing-Formular die Waage auswählen. Das gilt nur für den ersten Abgleich. Bei Spulentypen übernimmt der Erstimport nur unbekannte Namen. Bestehende Typen werden ausschließlich in Spulenwerk verwaltet. Archivierte Rollen bleiben geschützt. Die ursprüngliche Übertragung bleibt in scales.first_import bis zum Entzug des Zugangs gespeichert.

Unter **Geräte → Daten für die Waage ansehen** zeigt die Vorschau alle aktiven NFC-Rollen mit bekanntem Nettogewicht. Neue Rollen von der Waage erhalten 1,75 mm. Die ursprüngliche Füllmenge bleibt unbekannt. Löschen auf der Waage archiviert die Rolle in Spulenwerk.

| Firmwarefeld | Bedeutung |
|---|---|
| id | Kennung aus FS1/FS2 oder ersatzweise UID- plus Chip-ID. Die Firmware sendet keine zweite separate Hardware-UID. |
| maker, material, color | Hersteller, Material und HEX-Farbe |
| weight, previous | Aktuelles und vorheriges Nettogewicht in Gramm. Intern nutzt Spulenwerk Milligramm. |
| spoolWeight, spoolType | Leergewicht und Spulentyp. Bei unbekannter Tara erhält die Waage 0 g. Vor dem Wiegen prüfen. |
| spools, makers, materials | Spulenarten mit Tara sowie eigene Hersteller- und Materiallisten. Im Rolleneditor als Vorschläge verfügbar. |

Farbname, Durchmesser, Kaufpreis, Kaufdatum, Originalfüllung, Warnschwelle, Lagerort, Notizen und Historie bleiben auf dem Server. Der Abgleich schreibt keine NFC-Tags.

GET und PUT verwenden /v1/inventory mit ETag und maximal 12288 Bytes JSON für den gesamten synchronisierbaren Bestand. Die Waage prüft etwa alle 30 Sekunden, Änderungen sendet sie zeitnah. Fehler 412 sperrt einen veralteten Schreibvorgang. In diesem Fall /inventory.pending sichern, den JSON-Teil nach den ersten drei Zeilen mit dem Server vergleichen und Änderungen dort nachtragen. Erst nach Klärung die Datei bei ausgeschalteter Waage entfernen. Bei 413 Bestand verkleinern, bei 422 ungültige Daten korrigieren. Die Server- und SD-Sicherung aufbewahren.

## Start

Docker mit Compose v2 und Linux-Containern verwenden. ZIP vollständig entpacken und im Ordner mit compose.yaml ausführen.

```sh
docker compose up -d --build
docker compose ps
```

[WebUI öffnen](http://localhost:8080). Im Heimnetz die IP des Docker-Hosts anstelle von localhost verwenden. Beim ersten Aufruf sofort das Administratorkonto einrichten. Der erste Besucher richtet den Zugang ein. Nur im vertrauenswürdigen Heimnetz bereitstellen. Standardmäßig ist Port 8080 auf allen Host-Schnittstellen veröffentlicht. HTTP ist unverschlüsselt. Beim Host-Netzwerk den Zugriff über die Host-Firewall begrenzen. Keine Internetfreigabe. Sitzungen laufen nach 30 Tagen ohne Besuch ab.

Für einen anderen Port die Datei .env.example als .env kopieren und PORT ändern. Beim ersten Build werden Basisimage und Pakete heruntergeladen. Im laufenden Betrieb braucht die App keine Cloud. Fehler mit `docker compose logs filament` prüfen. Zum Anhalten `docker compose stop` verwenden. Das benannte Volume bestand enthält /data/bestand.sqlite. Bei Updates denselben Compose-Projektnamen beibehalten, vorher sichern und den Startbefehl wiederholen. Keine Volumes löschen. Migrationen erfolgen beim Start über PRAGMA user_version.

## Arbeiten mit Rollen

1. Unter Bestand eine Rolle anlegen. Hersteller, Material, Farbname, Farbwert und Durchmesser bestimmen das Produkt. Jede physische Rolle erhält eine eigene Nummer. NFC ist optional und eindeutig. Bei Änderung der Produktdaten wird nur die bearbeitete Rolle neu zugeordnet.
2. Originalfüllung und aktuellen Rest jeweils ohne Spule in Gramm angeben. Ein leeres Feld bedeutet unbekannt, 0 bedeutet leer. Der Gesamtbestand zählt bekannte Nettogewichte aktiver Rollen. Als Startwert für die Warnschwelle sind 100 g voreingestellt.
3. Über Verbrauch buchen eine Menge abziehen. Über Details → Korrektur den neuen absoluten Nettobestand setzen und den Grund festhalten. Über Details lässt sich die Rolle auch archivieren. Zum Reaktivieren den Statusfilter Archiv wählen.
4. Unter Historie stehen alle Buchungen mit Uhrzeit, Ereignis-ID und Bestand danach. Bei Prüffällen das Ereignis aufklappen, die beteiligten Rollen nachprüfen und den Bestand korrigieren. Mit „Geprüft – alles okay“ alle betroffenen Rollen gemeinsam buchen. Ein widersprüchlicher Auftrag wird insgesamt zurückgestellt.
5. Die Kosten pro Verbrauch ergeben sich aus dem Kaufpreis und der Originalfüllung, gerundet auf Cent. Bei unbekannten Angaben bleiben sie offen.

## Sicherung und Wiederherstellung

Unter **Daten** lässt sich eine persönliche SQLite-Sicherung herunterladen. Sie enthält nur das eigene Konto mit Passwortprüfwert, Bestand und Geräten. Anmeldesitzungen und Sicherheitsprotokolle sind ausgeschlossen. Für eine Gesamtsicherung den Server stoppen und das gesamte Datenverzeichnis einschließlich printer.key sichern. CSV ist nur ein Rollenexport mit Gewichten in mg, Preis in Cent und Durchmesser in mm.

**Eine persönliche Sicherung niemals über eine Mehrbenutzerdatenbank spielen.** Sie ersetzt den gesamten Serverbestand durch ein einzelnes Konto. Die folgenden Schritte sind ausschließlich für eine vollständige Serversicherung vorgesehen. Zuerst den aktuellen Stand separat sichern. Die gewünschte vertrauenswürdige Sicherung als bestand.sqlite neben compose.yaml ablegen. Die folgenden Befehle ersetzen die Datenbank im vorhandenen Volume. Vor dem Kopieren den Dienst stoppen. Bei einem Fehler abbrechen.

```sh
docker compose stop filament
docker compose run --rm --no-deps -v "./bestand.sqlite:/restore.sqlite:ro" filament python -c "import sqlite3; src=sqlite3.connect('file:/restore.sqlite?mode=ro', uri=True); assert src.execute('PRAGMA integrity_check').fetchone()[0]=='ok'; src.execute('SELECT id FROM rolls'); src.execute('SELECT digest FROM account'); src.backup(sqlite3.connect('/data/bestand.sqlite'))"
docker compose up -d
```

Mit dem Passwort aus der Sicherung anmelden und Rollen sowie Historie prüfen. Die lokale Kopie der Sicherung danach sicher verwahren.

## Geräte und Ausbaustand

### Bambu-Lab-Drucker manuell einrichten

Bei einem Update zuerst eine Sicherung erstellen. Im bestehenden Compose-Projekt die Programmdateien ersetzen und `docker compose up -d --build` ausführen. Die Migration ergänzt die Druckertabelle. Bestehende Rollen bleiben erhalten.

1. **Geräte → Drucker einrichten** öffnen. Anzeigenamen, Modell und Filamentzuführung festlegen. Das Modellfeld erlaubt freie Eingaben. Die Firmware ist optional.
2. Die private Drucker-IP eintragen und **Seriennummer erkennen** wählen. Bei leerem Feld erfolgt die Erkennung über **Weiter**. Dazu liest der Server nur das TLS-Zertifikat an der angegebenen IP auf Port 8883, ohne den LAN-Code zu senden. Die Seriennummer mit dem Gerät vergleichen. Bei Bedarf manuell eintragen. Der LAN-Zugangscode ist das Passwort für die lokale MQTT-Anmeldung und kann bei unveränderter Verbindung im gespeicherten Profil leer bleiben. Die Menüführung hängt von Modell und Firmware ab. Die Adresse muss für den Container erreichbar sein. Unterstützt werden private IPv4-Netze (10/8, 172.16/12, 192.168/16). Eine DHCP-Reservierung im Router hilft bei wechselnden IP-Adressen.
3. Adresse am Gerät kontrollieren und speichern. Bei automatischer Erkennung muss das Zertifikat mit dem bei der Erkennung gelesenen übereinstimmen. Bei manueller Einrichtung vertraut die erste Verbindung dem vorgefundenen Zertifikat. Nur in einem vertrauenswürdigen Netz einrichten. Für den Transport vom Browser zur WebUI bei Bedarf HTTPS per Reverse-Proxy bereitstellen. Auf der Verbindung vom Backend zum Drucker wird MQTT über TLS auf Port 8883 verwendet. Der Fingerabdruck wird nach erfolgreicher Anmeldung und Kanalbestätigung gespeichert. Bei Zertifikatswechsel blockiert die App erneute Anmeldungen. Erst die Ursache prüfen und gegebenenfalls das Profil entfernen und neu einrichten.
4. Bei ausgeschaltetem Drucker den Test abwählen. Später über **Status abrufen** prüfen. Jede Abfrage stellt kurz eine Verbindung her. Der Zeitstempel bezeichnet die letzte Abfrage. Status, Auftrag, Fortschritt, Düsen- und Betttemperatur erscheinen nur, wenn der Drucker sie während der Abfrage meldet. Bei erfolgreicher Anmeldung ohne Druckbericht Seriennummer und lokale Zugriffsrechte kontrollieren. Einige Modelle liefern nur Änderungen. Bei fehlender Verbindung Netzwerk, Firewall, Firmware und LAN-Freigabe prüfen.
5. Für weitere Drucker den Assistenten erneut aufrufen. Unter **Bearbeiten** kann der bisherige Code durch ein leeres Eingabefeld beibehalten werden. Bei neuer IP ohne gespeicherten Fingerabdruck ist er erneut erforderlich. Für eine andere Seriennummer ein neues Profil anlegen.

Der LAN-Code wird mit Fernet verschlüsselt. Der Schlüssel liegt separat im Volume unter /data/printer.key. Die SQLite-Sicherung enthält die Profile und verschlüsselten Codes, aber keinen Schlüssel. Nach Wiederherstellung in einem frischen Volume den LAN-Code jedes Druckers erneut eingeben. Das Volume und die Sicherungen vor fremdem Zugriff schützen.

Spulenwerk abonniert ausschließlich den Statuskanal `device/<Seriennummer>/report`. Die Konfiguration erfolgt manuell. Zur automatischen Überwachung und Buchung siehe den Abschnitt am Anfang des Handbuchs. Protokollreferenz [OpenBambuAPI](https://github.com/Doridian/OpenBambuAPI/blob/main/mqtt.md).

## HTTP-API

Gleicher Ursprung wie die WebUI. JSON senden, Sitzungscookie behalten und bei Änderungen den Header `X-Filament: 1` setzen. Alle Gewichte der internen API sind ganzzahlige Milligramm, Preise in Cent.

| Methode und Pfad | Funktion |
|---|---|
| GET /health | Erreichbarkeit |
| POST /api/printers/identify | Seriennummer aus dem Zertifikat an der angegebenen privaten IP ermitteln |
| GET /api/printers/live | Letzte Statusmeldungen der überwachten Drucker |
| POST /api/printers/discovery | 45 Sekunden Empfang von Druckerankündigungen starten |
| GET /api/printers/discovery | Gefundene Drucker und verbleibende Zeit anzeigen |
| PUT /api/printers/{id}/slot | Einzelnes Fach ändern (revision, slot, roll als Spulennummer oder null). Mit roll gleich null und zusätzlichem Feld nfc wird die aktive Spule per Tag zugeordnet. |
| PUT /api/printers/{id}/mapping | Fächer, optionalen Slicer-Plan in ganzen Gramm und AMS-Schätzung speichern |
| GET /api/auth | Ersteinrichtung und Anmeldestatus |
| POST /api/auth | username, password und setup (Boolean) für Ersteinrichtung oder Anmeldung |
| POST /api/password | Eigene Anmeldedaten mit current, username und optionalem password ändern |
| GET /api/admin/access | Anmeldeprotokoll und IP-Sperren |
| GET, POST /api/admin/users | Konten anzeigen und anlegen |
| PUT, DELETE /api/admin/users/{id} | Konto ändern oder löschen |
| POST /api/logout | Sitzung löschen |
| GET /api/state | Rollen, Ereignisse, Druckerprofile und revision. Optional since mit der letzten revision übergeben, bei unverändertem Stand HTTP 204. |
| GET /api/scales | Kopplungsfenster, Geräte, letzte Meldung und Größe des Bestands |
| GET /api/scales/inventory | Vorschau der Daten im Waagenformat in Gramm |
| GET /api/scales/{device}/control | Live-Status, Rückmeldung und Spulenarten |
| POST /api/scales/{device}/control | Auftrag mit aktueller Startkennung an die ausgewählte Waage |
| PUT /api/scales/{device}/label | Anzeigenamen setzen |
| POST /api/scales/discover | Suche für fünf Minuten starten |
| POST /api/scales/approve | fingerprint, pin und priority (server oder scale) bestätigen |
| DELETE /api/scales/{device} | Geräteschlüssel sperren |
| POST /api/printers | Drucker anlegen mit name, model, feed, ip, serial, code und optional firmware, test |
| PUT /api/printers/{id} | Profil bearbeiten, Seriennummer bleibt fest |
| POST /api/printers/{id}/status | MQTT-Bericht abfragen, Ergebnis in report oder error |
| DELETE /api/printers/{id} | Lokales Profil entfernen |
| POST /api/rolls | Rolle anlegen, siehe NewRoll in main.py |
| POST /api/spools | Spulentyp mit name und tare in Milligramm anlegen |
| PUT /api/spools/{id} | Typ mit name, tare und version ändern |
| DELETE /api/spools/{id}?version=… | Ungenutzten Typ entfernen |
| PUT /api/rolls/{id} | Stammdaten mit version und archived aktualisieren, ohne net |
| DELETE /api/rolls/{id}?version=… | In den Papierkorb verschieben und Kennung freigeben |
| POST /api/trash/{id}/restore?version=… | Wiederherstellen, optional mit without_tag=true |
| DELETE /api/trash?revision=… | Papierkorb leeren, optional mit rid auf eine Spule beschränken |
| POST /api/trash/bulk | Auswahl mit ids, revision und action (restore oder purge) verarbeiten. Bei restore optional without_tag mit den bestätigten Spulennummern |
| POST /api/events | Buchung oder Prüffall anlegen |
| POST /api/events/review | Prüffall bestätigen und buchen, zurückstellen, wieder öffnen oder ohne Buchung schließen |
| GET /api/printers/{pid}/layer/{layer}?token=… | Virtueller Verbrauch für die gewünschte Schicht |
| PUT /api/printers/{pid}/tools | Filamentzuordnung für die laufende Schätzung |
| GET /api/export | Rollen-CSV |
| GET /api/backup | Persönlicher SQLite-Snapshot |
| GET /api/notifications | Aktive Hinweise, optional mit since auf Änderungen warten |

Beispiel für einen simulierten Abschluss mit 42 g. Für Wiederholungsmeldungen dieselbe ID und denselben Inhalt verwenden. Ein neuer Druck derselben Datei braucht eine neue ID.

```json
{"id":"druck-001","kind":"Druck","title":"Gehäuse","result":"Fertig","lines":[{"roll":1,"amount":42000,"slot":"AMS 1 / 2"}]}
```
