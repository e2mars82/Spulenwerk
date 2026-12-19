# Spulenwerk NFC 1.1.0 für Android

Die App zeigt die Spulenwerk-Website in einer Android-WebView an. Sie benötigt ein NFC-fähiges Android-Gerät ab Android 8, eine aktuelle System-WebView und Netzwerkzugriff auf den Server. Sie arbeitet nur im Vordergrund und schreibt keine Chips.

## Erste Einrichtung

1. Spulenwerk 1.6.0 mit dem bisherigen Datenordner starten. Unter Windows nach der lokalen Kontoeinrichtung Start-Spulenwerk-HTTPS.bat verwenden. Bei lokaler Zertifizierungsstelle die öffentliche Spulenwerk-CA.cer nach Prüfung des Fingerabdrucks auf Android als CA installieren. Siehe Server-README. Keine privaten Schlüssel übertragen.
2. Im Handy-Browser anmelden, unter **Daten** die APK herunterladen und öffnen. Falls Android nachfragt, Installation aus dieser Quelle nur für diesen Vorgang erlauben. App starten.
3. Über **⋮ → Servereinstellungen** die angezeigte WLAN-Adresse einschließlich Protokoll und Port eingeben, etwa `https://192.168.1.20:8080`. Kein localhost und keine Pfadangabe. Die App merkt sich die Adresse. Bei Docker die von außen erreichbare Adresse verwenden. Für einen Test mit Start-Spulenwerk-Handy.bat ist auch HTTP mit privater IPv4 möglich, sofern der Server HTTP anbietet. HTTP überträgt Passwort und Bestand im Klartext.
4. In der Webansicht anmelden. NFC einschalten und bei **NFC bereit** die Spule ruhig an die NFC-Antenne des entsperrten Handys halten. Es ist kein Scan-Button erforderlich. Bekannte IDs öffnen die Spule. Unbekannte IDs füllen die Neuanlage vor. Bei einem offenen Dialog fragt Spulenwerk vor dem Wechsel nach.
5. Bei Verbindungsfehlern Adresse, WLAN und Zertifikat prüfen, dann **Neu laden**. Backups und CSV-Downloads am PC über den normalen Browser durchführen.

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
