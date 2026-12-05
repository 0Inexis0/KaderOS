#!/usr/bin/env python3
"""Apply a reversible Firefox rendering workaround without touching profiles."""
import json
import os
from pathlib import Path
import sys
import tempfile

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text


def configure(root=Path("/")):
    if (root / "etc/saar-live").exists():
        return False
    policy = root / "usr/lib/firefox/distribution/policies.json"
    if policy.resolve() != policy.absolute():
        raise RuntimeError(tr("Unexpected link in the Firefox policy path"))
    original = policy.read_bytes() if policy.exists() else b'{"policies": {}}\n'
    data = json.loads(original)
    if not isinstance(data, dict) or not isinstance(data.get("policies", {}), dict):
        raise RuntimeError(tr("Invalid Firefox policy; the existing file stays unchanged."))
    policies = data.setdefault("policies", {})
    if policies.get("HardwareAcceleration") is False:
        return False
    backup = policy.with_name("policies.before-stability.json")
    if backup.is_symlink():
        raise RuntimeError(tr("Invalid backup path"))
    policy.parent.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        backup.write_bytes(original)
        backup.chmod(0o644)
    policies["HardwareAcceleration"] = False
    fd, name = tempfile.mkstemp(prefix=".saar-policy-", dir=policy.parent)
    staged = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        staged.chmod(0o644)
        os.replace(staged, policy)
    finally:
        staged.unlink(missing_ok=True)
    print(tr("Firefox: software rendering prepared. Takes effect after a full browser restart."))
    return True


if __name__ == "__main__":
    if sys.argv[1:] or os.geteuid() != 0:
        raise SystemExit(tr("Only start through the system update."))
    configure()
