# Spulenwerk

**Lokale Filamentverwaltung für den 3D-Druck · Version 1.14.0**

Wische im **Bestand** nach links zu **AMS** und dort nach rechts zurück. Bei geöffneten Menüs und Dialogen bleibt der Reiter aktiv. In beiden Ansichten kannst du im Materialfilter mehrere Materialien gleichzeitig ankreuzen. Unter **Menü → Einstellungen** findest du Geräte, Daten, Spulen, Spulentypen und die Historie. **Papierkorb** und **Abmelden** stehen direkt im Menü.

[Aktuelle Filamentverwaltung.zip herunterladen](https://github.com/e2mars82/Spulenwerk/releases/latest/download/Filamentverwaltung.zip) · [Alle Versionen](https://github.com/e2mars82/Spulenwerk/releases)

Im Reiter **AMS** kannst du ein Fach antippen und in der Android-App direkt den NFC-Tag der Spule scannen. Alternativ nach Hersteller und Farbe filtern und die Spule zum Fach ziehen. Die Zuordnung bleibt in Spulenwerk. Der Drucker erhält keine Befehle.

Wie viel Filament ist noch auf der Spule und wo liegt sie? Spulenwerk verwaltet einzelne Rollen im Heimnetz. Beim Scannen einer NFC-Kennung öffnet sich die passende Spule mit Foto, Restgewicht und Lagerort. Für einen unbekannten Tag öffnet sich die Neuanlage mit vorausgefüllter Kennung.

Der Server läuft mit Docker oder direkt unter Windows. Du kannst sofort mit dem Bestand beginnen und die [ESP32-Filamentwaage](https://github.com/e2mars82/Filament-Waage) später koppeln. Die Daten bleiben auf deinem Server.

## Was Spulenwerk übernimmt

| Bereich | Funktionen |
|---|---|
| Bestand | Nach Hersteller, Material und Farbe suchen, Restmengen prüfen und Warnschwellen setzen |
| Spulen | Leergewichte je Spulentyp hinterlegen, Fotos aufnehmen, mehrere Spulen archivieren, löschen oder wiederherstellen |
| Waagen | Gekoppelte Waage auswählen, Tara setzen, wiegen und Nettogewicht übernehmen |
| NFC | Android-App mit integriertem Leser, auf dem iPhone vorbereitete NFC-Links öffnen |
| Bambu Lab | A1, A1 mini, P1S und H2C lokal überwachen, Restzeit und Temperaturen verfolgen und Spulen den AMS-Fächern zuordnen |
| Daten | Buchungen nachverfolgen, Bestand als CSV exportieren und die SQLite-Datenbank mit Fotos sichern |

Unter **Geräte → Drucker einrichten** startet automatisch eine 45 Sekunden lange Suche nach Geräteankündigungen im Heimnetz. Den gewünschten Drucker auswählen, die angezeigte IP und Seriennummer am Gerät prüfen und den LAN-Code für die MQTT-Anmeldung eintragen. Die Suche selbst braucht keinen Code. Bleibt die Liste leer, kannst du die IP manuell eingeben und **Seriennummer erkennen** wählen. Unter **Bearbeiten** kannst du eine geänderte IP für ein vorhandenes Profil übernehmen.

Im dritten Schritt **Live-Überwachung automatisch starten** wählen. Bambu Cloud kann aktiv bleiben, sofern die Firmware lokale Verbindungen zulässt. Spulenwerk sendet keine Druckerbefehle. Es liest den Status per MQTT und die aktuelle Druckdatei per FTPS.

Unter **AMS** den Drucker auswählen. Bei eindeutig erkannter Druckdatei erscheinen Gesamtplan, virtueller Verbrauch und aktuelle Layer-Menge je Filament. **Layer und Fächer** zeigt einzelne Schichten und erlaubt die Zuordnung der Slicer-Filamente zu AMS-Fächern für diesen Auftrag. Enthält die Druckdatei ein Vorschaubild der gewählten Druckplatte, erscheint es in der Live-Ansicht. Tippe darauf, um es zu vergrößern. Unter jedem belegten AMS-Fach öffnet die Restmenge die Spulendetails im Bestand.

Während des Drucks und in Pausen zeigt Spulenwerk die Restmenge nach den abgeschlossenen Schichten vorläufig an. Erst am Ende wird gebucht. Bei Erfolg hat ein passender Slicer-Plan Vorrang vor der G-Code-Berechnung. Bei Abbruch oder Fehler berücksichtigt Spulenwerk nur abgeschlossene Schichten. Alternativ kann die aktivierte AMS-Schätzung greifen. Fehlen verlässliche Daten, bleibt ein Prüffall offen.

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

Melde dich auf dem Android-Handy im Browser an und wähle **Daten → Android-App herunterladen (APK)**. Öffne die App, trage über **⋮ → Servereinstellungen** die Serveradresse ein und halte einen Tag an das entsperrte Handy. Auf dem iPhone kannst du einen vorbereiteten Spulenwerk-Link auf einem NFC-Tag öffnen.

## Sichern und aktualisieren

Sichere vor einem Update unter **Daten** die Datenbank und zusätzlich die Datei `printer.key`, sofern vorhanden. Sie enthält den Schlüssel für die Gerätezugänge und ist in der SQLite-Sicherung nicht enthalten. Unter Docker findest du die Datei in `/data`, unter Windows im Ordner `data`. Bewahre beides vertraulich auf.

Bei einer Docker-Installation aus einem Git-Klon aktualisierst du im bisherigen Projektordner mit `git pull --ff-only` und anschließend `docker compose up -d --build`. Behalte das bestehende Volume und den Compose-Projektnamen bei.

[Handbuch](HANDBUCH.md) · [Android-App und Build-Anleitung](android/README.md) · [Versionsverlauf](CHANGELOG.md)
