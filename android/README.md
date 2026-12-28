# Spulenwerk NFC 1.4.0 für Android

Die App zeigt die Spulenwerk-Website in einer Android-WebView an. Sie benötigt ein NFC-fähiges Android-Gerät ab Android 8, eine aktuelle System-WebView und Netzwerkzugriff auf den Server. NFC wird nur im Vordergrund gelesen. Die App schreibt keine Chips.

## Erste Einrichtung

1. Spulenwerk 1.19.0 mit dem bisherigen Datenordner starten. Unter Windows nach der lokalen Kontoeinrichtung Start-Spulenwerk-HTTPS.bat verwenden. Bei lokaler Zertifizierungsstelle die öffentliche Spulenwerk-CA.cer nach Prüfung des Fingerabdrucks auf Android als CA installieren. Siehe Server-README. Keine privaten Schlüssel übertragen.
2. Im Handy-Browser anmelden, unter **Menü → App herunterladen** die APK herunterladen und öffnen. Falls Android nachfragt, Installation aus dieser Quelle nur für diesen Vorgang erlauben. App starten.
3. Über **⋮ → Servereinstellungen** die angezeigte WLAN-Adresse einschließlich Protokoll und Port eingeben, etwa `https://192.168.1.20:8080`. Kein localhost und keine Pfadangabe. Die App merkt sich die Adresse. Bei Docker die von außen erreichbare Adresse verwenden. Für einen Test mit Start-Spulenwerk-Handy.bat ist auch HTTP mit privater IPv4 möglich, sofern der Server HTTP anbietet. HTTP überträgt Passwort und Bestand im Klartext.
4. In der Webansicht anmelden. NFC einschalten und bei **NFC bereit** die Spule ruhig an die NFC-Antenne des entsperrten Handys halten. Es ist kein Scan-Button erforderlich. Bekannte IDs öffnen die Spule. Unbekannte IDs füllen die Neuanlage vor. Bei einem offenen Dialog fragt Spulenwerk vor dem Wechsel nach.
5. Bei Verbindungsfehlern Adresse, WLAN und Zertifikat prüfen, dann **Neu laden**. Backups und CSV-Downloads am PC über den normalen Browser durchführen.

### Android-Benachrichtigungen

**HMS-Regeln ab Spulenwerk 1.24.0.** Unter Menü → Einstellungen → Daten & Verwaltung → Administrationseinstellungen → HMS-Benachrichtigungen → Regeln verwalten kannst du pro Code eine Kurzbeschreibung hinterlegen und „Normal“ oder „Stumm“ wählen. Gib den Code zum Beispiel als 05000500-00010031 ein oder übernimm einen bekannten Code. Die Regel gilt für alle Konten. Drucker und persönliche Verläufe bleiben getrennt. Ab Spulenwerk 1.26.1 erscheinen „Stumm“-Einträge ausschließlich in der Glocke unter **Stumme HMS**. Der Server sendet sie nicht an den Android-Benachrichtigungsdienst, auch wenn eine ältere App stumme Hinweise explizit anfragt. Sie können damit keine neuen Handy- oder gespiegelten Uhrbenachrichtigungen auslösen. Stumme Meldungen zählen nicht zum wichtigen Glockenzähler; der Verlauf bleibt aufrufbar. Die vorhandene Android-App 1.4.0 muss dafür nicht neu installiert werden. Die Beschreibung in der Glocke gilt auch für vorhandene Meldungen, auf dem Handy gilt die Regel für neue Vorfälle. Eine vollständige Ausblendung am einzelnen Drucker hat Vorrang.

**Glocke → Alle löschen.** Nach Bestätigung werden alle bisherigen Einträge des eigenen Kontos einschließlich der älteren Seiten entfernt. Später eingegangene Meldungen und offene Prüffälle bleiben erhalten. Die Aktion ändert den Verlauf in Spulenwerk und entfernt keine bereits zugestellten Android-Meldungen aus der Statusleiste.

**Android 1.3.1.** Die App prüft beim Öffnen, bei der Rückkehr in den Vordergrund und bei einem Netzwechsel den Server über `/health`. Dieser Pfad muss auch über einen vorgeschalteten Proxy erreichbar sein. Bei ausbleibender Antwort erscheint nach etwa fünf Sekunden die Offline-Seite. Während die App sichtbar ist, versucht sie es nach 15 Sekunden wieder. Funktioniert der Zugriff über Mobilfunk oder VPN, bleibt die Ansicht nutzbar.

**Seite neu laden.** Am oberen Seitenrand nach unten ziehen und bei „Loslassen zum Neuladen“ loslassen. Die gesamte Seite wird neu geladen. Nicht gespeicherte Eingaben können verloren gehen. Bei fehlgeschlagenem Verbindungsaufbau erscheint eine gebrochene Filamentrolle. Über „Erneut versuchen“ lässt sich die Verbindung neu aufbauen. Unter „Servereinstellungen“ kannst du die Adresse ändern.

Nach der Anmeldung unter **Menü → App herunterladen** die signierte APK 1.4.0 installieren. In der App anmelden, **⋮ → Benachrichtigungen einschalten** wählen und die [Android-Berechtigung](https://developer.android.com/develop/ui/views/notifications/notification-permission) erlauben. Die dauerhafte Statusmeldung zeigt den Verbindungszustand. Die App hält eine Anfrage an Spulenwerk offen. Der Server meldet Änderungen direkt über diese Verbindung. Dafür ist kein externer Push-Dienst eingerichtet.

**HMS 05000500-00010031.** Seit 1.23.3 fasst Spulenwerk diesen möglichen Studio-Kompatibilitätshinweis pro Drucker zusammen, bis zwei HMS-Listen ohne den Code mindestens 24 Stunden auseinanderliegen und der Code dazwischen nicht auftritt. Unter Einstellungen → Geräte kannst du am jeweiligen Drucker nur diesen Code stummschalten oder wieder melden lassen. Das gilt für Glocke und Android. Bestehende Einträge lassen sich über den Papierkorb entfernen. Die MQTT-Daten bleiben unverändert.

**Andere HMS-Hinweise.** Ab Serverversion 1.23.2 erhält jeder aktive HMS-Code eines Druckers eine eigene Meldung. Auftragswechsel, andere Druckerfehler, fehlende HMS-Daten und erneute Verbindungsversuche lösen keine Wiederholung aus. Ein Code gilt als behoben, wenn er in zwei ausdrücklich gemeldeten HMS-Listen mit mindestens zwei Minuten Abstand fehlt und dazwischen nicht wieder auftritt. Andere Codes meldet der Server sofort. Android 1.2.2 merkt sich bereits angezeigte HMS-Hinweise auch bei einem Neustart des Benachrichtigungsdienstes.

**Verbindungsprobleme.** Spulenwerk führt pro Drucker eine Meldung je Ausfall. Weitere Verbindungsversuche und die Bestätigung des MQTT-Abonnements ändern sie nicht. Erst ein neuer Statusbericht des Druckers beendet die Störung. Fällt der Drucker danach wieder aus, erhält die App eine neue Meldung. Die App 1.2.2 speichert die zuletzt gemeldete Ausfallkennung je Server und Drucker. Dadurch bleibt dieselbe Warnung auch nach einem Neustart des Benachrichtigungsdienstes stumm.

Ab Spulenwerk 1.21.1 meldet die App ab Version 1.2.0 auch **Druck fertig** mit Drucker und Auftragsname. Dafür muss die Live-Überwachung den laufenden Auftrag und dessen Abschluss (`FINISH`) erfassen. Der Server hält die Meldung pro Drucker bis zum nächsten Druckstart, höchstens zwölf Stunden, bereit. Sie erscheint auch dann, wenn noch eine Buchung zu prüfen ist. Die vorhandene App nutzt dafür den Benachrichtigungskanal **Aktion erforderlich**. Bei aktiver Verbindung steht in der Statusleiste **Drucker und Buchungen werden überwacht**.

Druckfehler, HMS-Hinweise, Pausen, Verbindungsfehler und offene Buchungen erscheinen als eigene Meldungen. Antippen öffnet den Drucker unter AMS oder die Prüffälle. Für laufende Druckmeldungen die Live-Überwachung am jeweiligen Drucker einschalten. Ohne Live-Überwachung ist nur der zuletzt abgerufene Stand bekannt. Nach einer Unterbrechung werden noch aktive Hinweise nachgeladen. Kurze Ereignisse während einer Unterbrechung können fehlen.

Das Telefon muss den Server erreichen können. Android kann die Verbindung bei Energiesparmaßnahmen unterbrechen. Abmelden, Serverwechsel oder eine abgelaufene Sitzung beenden die Überwachung. Nach der nächsten Anmeldung bei Bedarf wieder einschalten. Über **⋮ → Benachrichtigungen ausschalten** lässt sich der Dienst beenden.

## Fotos

Nach einem NFC-Scan zeigt die App das neueste Spulenbild. Unter **Details** kannst du mit **Foto aufnehmen** die Kamera starten oder mit **Bild auswählen** ein vorhandenes Foto hochladen. Im Editor wird das Bild beim Speichern der Spule mitgesendet. Oben rechts findest du unter **⋮** auch **Neu laden**.

## Kennungen

Die App liest NDEF-Links mit #nfc= und FS1-/FS2-Text. Alte Waagen-Tags im Rohformat werden auf NFC-A-Typ-2-Chips mit 7-Byte-UID ab Seite 4 gelesen. Bei anderen Tags verwendet die App die von Android gemeldete UID in derselben Schreibweise wie die Waage. Geschützte Chips und wechselnde Kennungen können die Zuordnung verhindern. Eine gelesene URL wird nie als Server übernommen. Die App liest keine proprietären Materialdaten aus.

## Lokaler Build

PowerShell im App-Ordner öffnen. JDK 22 und Android SDK 35 mit Build-Tools 35.0.0 verwenden. Bei installiertem Standard-SDK die Pfade anpassen.

```powershell
.\build.ps1 -Tools "$env:LOCALAPPDATA\Android\Sdk\build-tools\35.0.0" -Platform "$env:LOCALAPPDATA\Android\Sdk\platforms\android-35\android.jar" -Jdk "C:\Program Files\Java\jdk-22"
```

Der Build erstellt die APK und verifiziert ihre Signatur. Den Ordner `%USERPROFILE%\.spulenwerk-android` mit privatem Signaturschlüssel und Passwort vertraulich sichern. Für Updates denselben Schlüssel verwenden und versionCode im Manifest erhöhen. Schlüssel und Passwort gehören nicht ins ZIP.
