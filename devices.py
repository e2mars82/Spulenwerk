"""Offline adapters. No device network access."""


def scale_net(value, gross, tare):
    if gross and (tare is None or value < tare):
        return None
    return value - tare if gross else value


def preview_esp(record):
    # /api/rolls returns grams, already net. No measurement identifier.
    return dict(nfc=record["id"], maker=record["maker"], material=record["material"],
                color=record["color"], spool=record["spoolType"],
                tare=round(record["spoolWeight"] * 1000),
                net=round(record["weight"] * 1000))


def printer_usage(result, lines, *, partial=False):
    # Partial amounts are allowed only after server-side printer validation.
    if (result != "Fertig" and not partial) or not lines:
        return None
    if len({item.roll for item in lines}) != len(lines):
        return None
    if any(not item.roll or not item.amount for item in lines):
        return None
    return {item.roll: item.amount for item in lines}
