"""Read-only, short-lived Bambu LAN MQTT connection."""
import hashlib
import json
import ssl
import time
from ipaddress import IPv4Address, IPv4Network
from typing import Literal

import paho.mqtt.client as mqtt
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

LAN = tuple(map(IPv4Network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


class Printer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=70)
    model: str = Field(min_length=1, max_length=50)
    firmware: str = Field(default="", max_length=50)
    feed: Literal["Extern", "AMS", "AMS Lite", "AMS 2 Pro", "AMS HT", "Kombiniert"]
    ip: IPv4Address
    serial: str = Field(pattern=r"^[a-zA-Z0-9]{6,32}$")
    code: SecretStr | None = None
    test: bool = True

    @field_validator("ip")
    @classmethod
    def private_only(cls, value):
        if not any(value in network for network in LAN):
            raise ValueError("LAN-IP erforderlich")
        return value


class ConnectionFailure(Exception):
    pass


def read_status(ip, serial, code, pin):
    topic = f"device/{serial}/report"
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, reconnect_on_failure=False)
    client.connect_timeout = 4
    client.username_pw_set("bblp", code)
    # Device certificates are local. Pin the first authenticated connection.
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    client.tls_set_context(context)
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
        else:
            subscribed = True

    def message(client, userdata, msg):
        if msg.topic != topic:
            return
        try:
            data = json.loads(msg.payload)
        except (ValueError, UnicodeError):
            return
        report = data.get("print") if isinstance(data, dict) else None
        if not isinstance(report, dict) or not report:
            return
        result["received"] = True
        for key in ("gcode_state", "subtask_name", "mc_percent", "nozzle_temper", "bed_temper"):
            value = report.get(key)
            if isinstance(value, (str, int, float)):
                result[key] = str(value)[:100]

    client.on_socket_open = opened
    client.on_connect = connected
    client.on_subscribe = accepted
    client.on_message = message
    try:
        client.connect(ip, 8883, keepalive=20)
        deadline = time.monotonic() + 7
        while time.monotonic() < deadline:
            rc = client.loop(timeout=0.3)
            if failure:
                raise ConnectionFailure(failure)
            if rc != mqtt.MQTT_ERR_SUCCESS:
                raise ConnectionFailure("MQTT-Verbindung unterbrochen. LAN-Zugriff prüfen.")
            if subscribed and "gcode_state" in result:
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
