param(
 [string]$Tools="$env:TEMP\spulenwerk-sdk35\android-15",
 [string]$Platform="$env:TEMP\spulenwerk-sdk35\android-35\android.jar",
 [string]$Jdk="C:\Program Files\Java\jdk-22"
)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$env:JAVA_HOME=$Jdk
$env:Path="$Jdk\bin;$env:Path"
function Check-BuildStep { if ($LASTEXITCODE -ne 0) {throw "Build fehlgeschlagen: $LASTEXITCODE"} }
$dir="build\"+[Guid]::NewGuid().ToString()
New-Item -ItemType Directory "$dir\classes","$dir\dex" -Force | Out-Null
if(Test-Path test\TagIdTest.java){
& "$Jdk\bin\javac.exe" -encoding UTF-8 -d $dir src\TagId.java test\TagIdTest.java
Check-BuildStep
& "$Jdk\bin\java.exe" -cp $dir de.spulenwerk.nfc.TagIdTest
Check-BuildStep
}
& "$Tools\aapt.exe" package -f -M AndroidManifest.xml -S res -J "$dir/classes" -m -I $Platform -F "$dir\base.apk"
Check-BuildStep
& "$Jdk\bin\javac.exe" -encoding UTF-8 --release 8 -classpath $Platform -d "$dir\classes" "$dir/classes/de/spulenwerk/nfc/R.java" src/MainActivity.java src/ServerProbe.java src\TagId.java src\PhotoProvider.java src\AlertService.java
Check-BuildStep
& "$Jdk\bin\jar.exe" cf "$dir\app.jar" -C "$dir\classes" .
Check-BuildStep
& "$Jdk\bin\java.exe" -cp "$Tools\lib\d8.jar" com.android.tools.r8.D8 --min-api 26 --lib $Platform --output "$dir\dex" "$dir\app.jar"
Check-BuildStep
Push-Location "$dir\dex"
try { & "$Tools\aapt.exe" add ..\base.apk classes.dex; Check-BuildStep } finally {Pop-Location}
& "$Tools\zipalign.exe" -f 4 "$dir\base.apk" "$dir\aligned.apk"
Check-BuildStep
$keys="$env:USERPROFILE\.spulenwerk-android"
New-Item -ItemType Directory -Force $keys | Out-Null
if (!(Test-Path "$keys\local.p12")) {
 if (Test-Path "$keys\local.pass") {throw 'Signaturschlüssel fehlt'}
 $bytes=New-Object byte[] 32
 [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
 [IO.File]::WriteAllText("$keys\local.pass",[Convert]::ToBase64String($bytes))
 & "$Jdk\bin\keytool.exe" -genkeypair -alias spulenwerk -keyalg RSA -keysize 3072 -validity 10000 -dname "CN=Spulenwerk Lokal" -keystore "$keys\local.p12" -storepass:file "$keys\local.pass"
 Check-BuildStep
}
$apk="Spulenwerk-NFC-1.3.1.apk"
& "$Jdk\bin\java.exe" -jar "$Tools\lib\apksigner.jar" sign --ks "$keys\local.p12" --ks-pass "file:$keys\local.pass" --out $apk "$dir\aligned.apk"
Check-BuildStep
& "$Jdk\bin\java.exe" -jar "$Tools\lib\apksigner.jar" verify --verbose --print-certs $apk
Check-BuildStep
& "$Tools\aapt.exe" dump badging $apk | Select-Object -First 10
if(Test-Path ..\Filamentverwaltung\main.py){Copy-Item -LiteralPath $apk -Destination ..\Filamentverwaltung\}
