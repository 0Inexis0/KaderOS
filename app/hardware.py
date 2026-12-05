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
        network = tr("Network: unknown")
    elif net.get("state", 0) >= 50:
        network = (tr("Wi-Fi connected") if net.get("type") == "802-11-wireless"
                   else tr("Cable connected") if net.get("type") == "802-3-ethernet"
                   else tr("Network connected"))
    elif net.get("state") == 40:
        network = tr("Network connecting …")
    else:
        network = tr("Not connected")
    if bt.get("error"):
        bluetooth = tr("Bluetooth: unknown")
    elif not bt.get("available"):
        bluetooth = tr("Bluetooth: no adapter")
    elif not bt.get("powered"):
        bluetooth = tr("Bluetooth off")
    else:
        count = sum(bool(d.get("connected")) for d in bt.get("devices", []))
        bluetooth = tr("Bluetooth: {0} connected", count) if count else tr("Bluetooth: not connected")
    if power.get("error"):
        charger, battery = tr("Charger: unknown"), tr("Battery: unknown")
    else:
        plugged = power.get("plugged")
        charger = (tr("Charger connected") if plugged is True else
                   tr("Charger disconnected") if plugged is False else tr("Charger: unknown"))
        pct = power.get("percentage")
        if pct is None:
            battery = tr("No battery found")
        else:
            state = {1: tr("charging"), 2: tr("discharging"), 4: "voll", 5: tr("Charging paused"),
                     6: tr("Discharging paused")}.get(power.get("state"), "")
            battery = tr("Battery {0} %", round(pct)) + (f" · {state}" if state else "")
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
        return tr("That took too long. Please check the device and try again.")
    if "Authentication" in name or "Secrets" in name:
        return tr("Sign-in failed. Please check the password or pairing code.")
    if any(word in name for word in ("NotAuthorized", "AccessDenied", "PermissionDenied")):
        return tr("Permission missing. Please ask your club administrator.")
    if "NotReady" in name:
        return tr("The wireless adapter is not ready. Please switch it on and try again.")
    if "Canceled" in name or "Rejected" in name:
        return tr("The connection was cancelled.")
    if "NotAvailable" in name or "UnknownObject" in name:
        return tr("The device is no longer reachable. Please search again.")
    if isinstance(error, ValueError):
        return str(error)
    return tr("That did not work. Please check the connection and device and try again.")
