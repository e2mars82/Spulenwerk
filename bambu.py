"""Local status monitoring. Only pushall may be sent to the request topic."""
import hashlib
import json
import logging
import re
import socket
import ssl
import time
from ipaddress import IPv4Address, IPv4Network
from typing import Literal

import paho.mqtt.client as mqtt
from cryptography import x509
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class PrinterAddress(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    ip: IPv4Address

    @field_validator("ip")
    @classmethod
    def private_only(cls, value):
        if not any(value in network for network in LAN):
            raise ValueError("LAN-IP erforderlich")
        return value


class Printer(PrinterAddress):
    name: str = Field(min_length=1, max_length=70)
    model: str = Field(min_length=1, max_length=50)
    firmware: str = Field(default="", max_length=50)
    feed: Literal["Extern", "AMS", "AMS Lite", "AMS 2 Pro", "AMS HT", "Kombiniert"]
    serial: str = Field(pattern=r"^[a-zA-Z0-9]{6,32}$")
    detected_pin: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    code: SecretStr | None = None
    test: bool = True
    monitor: bool = False

class ConnectionFailure(Exception):
    pass


def device_tls():
    # First contact uses trust on first use. Check the stored pin before CONNECT.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def identify(address: PrinterAddress):
    """Read the certificate of the selected LAN host without sending MQTT credentials."""
    ip = str(address.ip)
    try:
        with socket.create_connection((ip,8883),timeout=4) as raw:
            with device_tls().wrap_socket(raw,server_hostname=ip) as tls:
                der = tls.getpeercert(binary_form=True)
    except OSError as exc:
        raise ConnectionFailure("Drucker nicht erreichbar. IP und Port 8883 prüfen oder Seriennummer eingeben.") from exc
    try:
        cert = x509.load_der_x509_certificate(der)
        names = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
        if len(names)==1:
            match = re.fullmatch(r"([A-Z0-9]{6,32})(?:\.BAMBULAB\.COM)?",names[0].value.upper())
            if match and any(c.isdigit() for c in match[1]):
                return dict(serial=match[1],detected_pin=hashlib.sha256(der).hexdigest())
    except ValueError:
        pass
    raise ConnectionFailure("Keine eindeutige Seriennummer im Zertifikat. Bitte manuell eingeben.")


def read_status(ip, serial, code, pin, *, stop=None, receive=None, log_message=None, pushall=False):
    topic = f"device/{serial}/report"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, reconnect_on_failure=False)
    client.connect_timeout = 4
    client.username_pw_set("bblp", code)
    client.tls_set_context(device_tls())
    result = {}
    subscribed = False
    failure = None
    fingerprint = None

    def opened(client, userdata, sock):
        nonlocal fingerprint
        fingerprint = hashlib.sha256(sock.getpeercert(binary_form=True)).hexdigest()
        if pin and fingerprint != pin:
            sock.close()
            raise ConnectionFailure("Zertifikat geändert. Geräteidentität und IP prüfen.")

    def connected(client, userdata, flags, reason, properties):
        nonlocal failure
        if reason.is_failure:
            failure = "MQTT-Anmeldung abgelehnt. LAN-Zugangscode und lokalen Zugriff prüfen."
        else:
            client.subscribe(topic)

    def accepted(client, userdata, mid, reasons, properties):
        nonlocal subscribed, failure
        if not reasons or reasons[0].is_failure:
            failure = "Statuskanal abgelehnt. Seriennummer und Zugriffsrechte prüfen."
        elif not subscribed:
            subscribed = True
            if receive:
                receive({},fingerprint)
            if pushall:
                request_status(client)

    def request_status(client):
        if not subscribed or (stop and stop.is_set()):
            return
        payload=json.dumps({"pushing":{"sequence_id":"0","command":"pushall",
                                      "version":1,"push_target":1}},separators=(",",":"))
        sent=client.publish(f"device/{serial}/request",payload,qos=0,retain=False)
        if sent.rc!=mqtt.MQTT_ERR_SUCCESS:
            logging.warning("MQTT pushall konnte nicht gesendet werden. Warte auf Statusberichte.")

    def message(client, userdata, msg):
        if msg.topic != topic:
            return
        if log_message:
            log_message(msg)
        if msg.retain or len(msg.payload)>1048576:
            return
        try:
            data = json.loads(msg.payload)
        except (ValueError, UnicodeError):
            return
        report = data.get("print") if isinstance(data, dict) else None
        if not isinstance(report, dict) or not report:
            return
        result["received"] = True
        if receive:
            if receive(report,fingerprint) is True:
                request_status(client)
        else:
            import printer_watch
            printer_watch.merge(result,report)

    client.on_socket_open = opened
    client.on_connect = connected
    client.on_subscribe = accepted
    client.on_message = message
    try:
        client.connect(ip, 8883, keepalive=20)
        deadline = time.monotonic() + 7
        while (receive and subscribed) or time.monotonic() < deadline:
            if stop and stop.is_set():
                break
            rc = client.loop(timeout=0.3)
            if failure:
                raise ConnectionFailure(failure)
            if rc != mqtt.MQTT_ERR_SUCCESS:
                raise ConnectionFailure("MQTT-Verbindung unterbrochen. LAN-Zugriff prüfen.")
            if not receive and subscribed and "gcode_state" in result:
                break
        if not subscribed:
            raise ConnectionFailure("Keine MQTT-Bestätigung. Lokalen Zugriff prüfen.")
        return result, fingerprint
    except ssl.SSLError:
        raise ConnectionFailure("TLS-Verbindung fehlgeschlagen. IP und Firmware prüfen.") from None
    except OSError:
        raise ConnectionFailure("Drucker nicht erreichbar. IP, Netzwerk und Port 8883 prüfen.") from None
    finally:
        if client.socket() and client.socket().fileno() >= 0:
            client.disconnect()
