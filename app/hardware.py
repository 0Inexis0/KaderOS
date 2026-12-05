"""Pure presentation/validation rules, shared by the UI and device worker."""
from i18n import tr


def security_mode(flags, wpa, rsn):
    modes = wpa | rsn
    if modes & 0x100:
        return "wpa-psk"
    if modes & 0x400:
        return "sae"
    if modes & 0x200:
        return "enterprise"
    if modes & (0x800 | 0x1000):
        return "owe"
    return "unsupported" if flags & 1 else "open"


def status_labels(status):
    net = status.get("network", {})
    bt = status.get("bluetooth", {})
    power = status.get("power", {})
    if net.get("error"):
        network = tr("Netzwerk: unbekannt")
    elif net.get("state", 0) >= 50:
        network = (tr("WLAN verbunden") if net.get("type") == "802-11-wireless"
                   else tr("Kabel verbunden") if net.get("type") == "802-3-ethernet"
                   else tr("Netzwerk verbunden"))
    elif net.get("state") == 40:
        network = tr("Netzwerk verbindet …")
    else:
        network = tr("Nicht verbunden")
    if bt.get("error"):
        bluetooth = tr("Bluetooth: unbekannt")
    elif not bt.get("available"):
        bluetooth = tr("Bluetooth: kein Adapter")
    elif not bt.get("powered"):
        bluetooth = tr("Bluetooth aus")
    else:
        count = sum(bool(d.get("connected")) for d in bt.get("devices", []))
        bluetooth = tr("Bluetooth: {0} verbunden", count) if count else tr("Bluetooth: nicht verbunden")
    if power.get("error"):
        charger, battery = tr("Netzteil: unbekannt"), tr("Akku: unbekannt")
    else:
        plugged = power.get("plugged")
        charger = (tr("Netzteil verbunden") if plugged is True else
                   tr("Netzteil getrennt") if plugged is False else tr("Netzteil: unbekannt"))
        pct = power.get("percentage")
        if pct is None:
            battery = tr("Kein Akku erkannt")
        else:
            state = {1: tr("lädt"), 2: tr("entlädt"), 4: "voll", 5: tr("Laden pausiert"),
                     6: tr("Entladen pausiert")}.get(power.get("state"), "")
            battery = tr("Akku {0} %", round(pct)) + (f" · {state}" if state else "")
    return network, bluetooth, charger, battery


def wifi_password_valid(mode, password):
    if mode == "wpa-psk":
        return 8 <= len(password) <= 63 or (
            len(password) == 64 and all(c in "0123456789abcdefABCDEF" for c in password))
    if mode == "sae":
        return 1 <= len(password) <= 63
    return mode in ("open", "owe")


def friendly_error(error, operation=""):
    name = getattr(error, "type", "")
    if isinstance(error, TimeoutError):
        return tr("Das hat zu lange gedauert. Bitte das Gerät prüfen und erneut versuchen.")
    if "Authentication" in name or "Secrets" in name:
        return tr("Anmeldung fehlgeschlagen. Bitte Passwort oder Kopplungscode prüfen.")
    if any(word in name for word in ("NotAuthorized", "AccessDenied", "PermissionDenied")):
        return tr("Die Freigabe fehlt. Bitte die Vereinsadministration fragen.")
    if "NotReady" in name:
        return tr("Der Funkadapter ist nicht bereit. Bitte einschalten und erneut versuchen.")
    if "Canceled" in name or "Rejected" in name:
        return tr("Die Verbindung wurde abgebrochen.")
    if "NotAvailable" in name or "UnknownObject" in name:
        return tr("Das Gerät ist nicht mehr erreichbar. Bitte erneut suchen.")
    if isinstance(error, ValueError):
        return str(error)
    return tr("Das hat nicht geklappt. Bitte Verbindung und Gerät prüfen und erneut versuchen.")
