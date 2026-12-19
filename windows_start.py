"""Lokaler Start mit Browser und optionalem Selbsttest."""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
import socket
from ipaddress import IPv4Address

import uvicorn


def phone_address():
    import scales
    choices=sorted({ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if scales.private(ip)})
    print("Private IPv4-Adressen dieses PCs:", ", ".join(choices))
    address=os.getenv("PHONE_IP") or (choices[0] if len(choices)==1 else input("WLAN-/LAN-IP des PCs: ").strip())
    if not scales.private(str(IPv4Address(address))):
        raise SystemExit("Nur private LAN-Adressen erlaubt.")
    return address


def create_phone_cert(address,folder):
    """Create an optional, local certificate. No trust store is modified."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from datetime import datetime,timezone,timedelta
    if any((folder/f).exists() for f in ("handy.crt","handy.key","Spulenwerk-CA.cer")):
        raise SystemExit("Vorhandene Zertifikate werden nicht überschrieben.")
    now=datetime.now(timezone.utc)
    issuer=x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,"Spulenwerk lokal "+address)])
    ca=ec.generate_private_key(ec.SECP256R1())
    key=ec.generate_private_key(ec.SECP256R1())
    def base(public):
        return (x509.CertificateBuilder().issuer_name(issuer).serial_number(x509.random_serial_number())
                .public_key(public).not_valid_before(now-timedelta(minutes=10))
                .not_valid_after(now+timedelta(days=365))
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(public),False))
    root=(base(ca.public_key()).subject_name(issuer)
          .add_extension(x509.BasicConstraints(ca=True,path_length=0),True)
          .add_extension(x509.KeyUsage(False,False,False,False,False,True,True,False,False),True)
          .sign(ca,hashes.SHA256()))
    leaf=(base(key.public_key()).subject_name(x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME,address)]))
          .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()),False)
          .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
          .add_extension(x509.SubjectAlternativeName([x509.IPAddress(IPv4Address(address))]),False)
          .add_extension(x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.SERVER_AUTH]),False)
          .sign(ca,hashes.SHA256()))
    # The signing key only lives in memory. Only the server key is stored.
    (folder/"handy.key").write_bytes(key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
    (folder/"handy.crt").write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    (folder/"Spulenwerk-CA.cer").write_bytes(root.public_bytes(serialization.Encoding.DER))
    print("Nur data/Spulenwerk-CA.cer auf das Handy übertragen.")
    print("SHA-256", root.fingerprint(hashes.SHA256()).hex(":"))


def run(test, phone=False):
    import main
    port = int(os.getenv("PORT", "8080"))
    host=phone_address() if phone else "127.0.0.1"
    tls={}
    if phone:
        db=main.DB
        if not db.exists():
            raise SystemExit("Bitte zuerst Start-Spulenwerk.bat starten und das Passwort festlegen.")
        with main.database() as conn:
            if not conn.execute("SELECT 1 FROM account").fetchone():
                raise SystemExit("Zuerst das Passwort lokal festlegen.")
        cert,key=(db.parent/name for name in ("handy.crt","handy.key"))
        if "--https" in sys.argv and not (cert.exists() or key.exists()):
            create_phone_cert(host,db.parent)
        if cert.exists() or key.exists():
            if not cert.is_file() or not key.is_file():
                raise SystemExit("handy.crt und handy.key werden gemeinsam benötigt.")
            tls=dict(ssl_certfile=str(cert),ssl_keyfile=str(key))
        else:
            print("HTTP ohne Verschlüsselung. Nur im vertrauenswürdigen Heimnetz verwenden.")
            print("Für Web NFC auf Android vertrauenswürdiges HTTPS einrichten. Siehe README.")
    url = f"{'https' if tls else 'http'}://{host}:{port}"
    server = uvicorn.Server(uvicorn.Config(main.app, host=host, port=port, access_log=False, **tls))
    ready = threading.Event()

    def open_site():
        while not server.started and not server.should_exit:
            time.sleep(.1)
        if not server.started:
            return
        if test:
            try:
                with urllib.request.urlopen(url + "/health", timeout=5) as res:
                    assert json.load(res)["version"] == main.VERSION
                with urllib.request.urlopen(url, timeout=5) as res:
                    assert b"Spulenwerk" in res.read()
                main.link.discover()
                ready.set()
            finally:
                server.should_exit = True
        else:
            webbrowser.open(url)

    print(f"Spulenwerk {main.VERSION} | {url} | Zum Beenden Strg+C", flush=True)
    threading.Thread(target=open_site, daemon=True).start()
    server.run()
    if test:
        if not ready.is_set():
            raise SystemExit(1)
        print("WebUI, TLS-PSK-Dienst und UDP-Suche gestartet. Selbsttest OK.")


if __name__ == "__main__":
    if "--test" in sys.argv:
        with tempfile.TemporaryDirectory() as folder:
            os.environ["DATA_DIR"] = folder
            run(True)
    else:
        run(False, "--phone" in sys.argv or "--https" in sys.argv)
