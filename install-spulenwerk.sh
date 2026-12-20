#!/usr/bin/env bash
# Neuestes Spulenwerk-Paket herunterladen, entpacken und mit Docker Compose starten.
set -euo pipefail
umask 022
[[ $# == 0 ]] || { echo "Aufruf: bash install-spulenwerk.sh" >&2; exit 2; }
python=${PYTHON:-python3}
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

# Ohne eigene Freigabe das aktuelle GitHub-Release verwenden.
fetch() {
  curl --fail --silent --show-error --proto '=https' --proto-redir '=https' \
    --connect-timeout 15 --max-time 300 --retry 3 "$@"
}
if [[ -z ${SPULENWERK_SHARE_URL:-} ]]; then
  version="aus dem aktuellen GitHub-Release"
  fetch --location -o "$tmp/release.zip" https://github.com/e2mars82/Spulenwerk/releases/latest/download/Filamentverwaltung.zip
else
  [[ $SPULENWERK_SHARE_URL =~ ^(https://[^/?#]+)/index.php/s/([a-zA-Z0-9_-]+)/?$ ]] || {
    echo "Ungültige Nextcloud-Freigabe." >&2
    exit 1
  }
  dav="${BASH_REMATCH[1]}/public.php/webdav/"
  token=${BASH_REMATCH[2]}
echo "Suche die neueste Spulenwerk-Version …"
fetch --user "$token:" -X PROPFIND -H 'Depth: 1' -o "$tmp/list.xml" "$dav"
version=$("$python" - "$tmp/list.xml" <<'PY'
import re, sys, xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit
versions = []
for node in ET.parse(sys.argv[1]).iterfind(".//{DAV:}response/{DAV:}href"):
    name = unquote(urlsplit(node.text or "").path).split("/")[-1]
    match = re.fullmatch(r"Spulenwerk-([0-9]+\.[0-9]+\.[0-9]+)\.zip", name)
    if match:
        versions.append(match[1])
if not versions:
    sys.exit("Keine Spulenwerk-Versionsdatei in der Freigabe gefunden.")
print(max(versions, key=lambda v: tuple(map(int, v.split(".")))))
PY
)
  fetch --user "$token:" -o "$tmp/release.zip" "${dav}Spulenwerk-$version.zip"
fi
echo "Entpacke Spulenwerk $version …"
"$python" - "$tmp" <<'PY'
import shutil, sys, zipfile
from pathlib import Path
folder = Path(sys.argv[1])
archive = folder / "release.zip"
out = folder / "source"
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    prefix = next((p for p in ("Spulenwerk/", "") if p+"main.py" in names), None)
    if prefix is None or sum(i.file_size for i in z.infolist()) > 512*1024*1024:
        sys.exit("Unerwartetes ZIP-Format oder Paket zu groß.")
    for item in z.infolist():
        if not item.filename.startswith(prefix) or item.is_dir():
            continue
        parts = item.filename[len(prefix):].split("/")
        if any(p in ("", ".", "..", ".env") or "\\" in p or ":" in p for p in parts):
            sys.exit("Unzulässiger Archivpfad.")
        dest = out.joinpath(*parts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with z.open(item) as src, dest.open("xb") as target:
            shutil.copyfileobj(src, target)
PY

echo "Baue und starte Spulenwerk $version …"
(
  cd "$tmp/source"
  # Projekt und Datenvolume bleiben unabhängig vom temporären Verzeichnis gleich.
  export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-spulenwerk}"
  docker compose up -d --build
)
