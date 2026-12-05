"""System pages integrated into the club settings, using native Plasma controls."""
import re
import shutil
from PySide6.QtCore import QProcess, QProcessEnvironment, QTimer
from PySide6.QtWidgets import QPushButton
from devices import Sheet, BrightnessSheet, SettingsChoice, label
from system_status import snapshot, gib
from i18n import tr

MODULES = {"display": "kcm_kscreen", "energy": "kcm_powerdevilprofilesconfig"}


def open_module(page, name):
    if page.client.preview:
        page.message.clear()
        return
    executable = shutil.which("systemsettings")
    if not executable:
        page.message.setText(tr("KDE-Systemeinstellungen fehlen. Bitte zuerst ein Systemupdate ausführen."))
        return
    started, _ = QProcess.startDetached(executable, [MODULES[name]])
    page.message.setText("" if started else tr("Die KDE-Einstellungen konnten nicht gestartet werden."))


class DisplaySheet(BrightnessSheet):
    def __init__(self, parent, client):
        super().__init__(parent, client)
        self.body.itemAt(0).layout().itemAt(0).widget().setText(tr("Bildschirm & Helligkeit"))
        self.advanced = QPushButton(tr("Anzeige einrichten …"))
        self.advanced.clicked.connect(lambda: open_module(self, "display"))
        self.body.insertWidget(1, self.advanced)
        self.controls.append(self.advanced)


class EnergySheet(Sheet):
    PROFILES = (
        (tr("Energiesparen"), "power-saver", tr("Weniger Energieverbrauch, längere Akkulaufzeit.")),
        (tr("Ausgeglichen"), "balanced", tr("Eine ausgewogene Mischung aus Leistung und Energieverbrauch.")),
        (tr("Leistung"), "performance", tr("Mehr Leistung bei höherem Energieverbrauch.")),
    )

    def __init__(self, parent, client):
        super().__init__(parent, client, tr("Energie & Leistung"), "")
        self.profile = SettingsChoice(self.PROFILES)
        self.profile.setAccessibleName(tr("Linux-Leistungsprofil"))
        self.body.addWidget(self.profile)
        self.availability = label("")
        self.body.addWidget(self.availability)
        self.advanced = QPushButton(tr("Standby einstellen …"))
        self.advanced.clicked.connect(lambda: open_module(self, "energy"))
        self.body.addWidget(self.advanced)
        self.body.addStretch()
        self.controls = [self.profile, self.advanced]
        self.available = set()
        self.active = None
        self.phase = None
        self.pending_profile = None
        self.process = QProcess(self)
        environment = QProcessEnvironment.systemEnvironment()
        environment.insert("LC_ALL", "C")
        self.process.setProcessEnvironment(environment)
        self.process.finished.connect(self.completed)
        self.process.errorOccurred.connect(self.failed)
        self.timeout = QTimer(self)
        self.timeout.setSingleShot(True)
        self.timeout.timeout.connect(self.process.kill)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(10000)
        self.refresh_timer.timeout.connect(self.load)
        self.finished.connect(self.refresh_timer.stop)
        self.profile.currentIndexChanged.connect(self.apply)
        self.load()
        self.refresh_timer.start()

    def run(self, phase, arguments):
        self.phase = phase
        self.working(True)
        self.timeout.start(10000)
        self.process.start("powerprofilesctl", arguments)

    def load(self):
        if self.busy or self.closed:
            return
        if self.client.preview:
            self.available = {key for _, key, _ in self.PROFILES}
            self.show_active(self.active or "balanced")
        else:
            self.run("list", ["list"])

    def show_active(self, key):
        if key not in self.available:
            self.unavailable(tr("Das aktuelle Leistungsprofil konnte nicht gelesen werden."))
            return
        self.active = key
        self.working(False)
        self.profile.blockSignals(True)
        self.profile.setCurrentIndex(self.profile.findData(key))
        self.profile.blockSignals(False)
        for index, (_, profile, _) in enumerate(self.PROFILES):
            self.profile.group.button(index).setEnabled(profile in self.available)
        self.availability.setText(tr("Leistung wird von diesem Rechner nicht angeboten.") if "performance" not in self.available else "")
        self.availability.setVisible(bool(self.availability.text()))
        self.message.clear()

    def apply(self, *_):
        key = self.profile.currentData()
        if self.busy or key not in self.available:
            return
        if self.client.preview:
            self.show_active(key)
            return
        self.pending_profile = key
        self.message.setText(tr("Leistungsprofil wird geändert …"))
        self.run("set", ["set", key])

    def completed(self, code, status):
        self.timeout.stop()
        if self.closed:
            return
        output = bytes(self.process.readAllStandardOutput()).decode("utf-8", errors="replace").strip()
        detail = bytes(self.process.readAllStandardError()).decode("utf-8", errors="replace").strip()
        if code or status != QProcess.ExitStatus.NormalExit:
            if self.phase == "set" and self.active:
                self.show_active(self.active)
                self.message.setText(tr("Leistungsprofil konnte nicht geändert werden. ") + detail[:250])
            else:
                self.unavailable(tr("Linux-Energieverwaltung ist nicht erreichbar. Bitte Systemupdate und Energiedienst prüfen."))
            return
        if self.phase == "list":
            self.available = set(re.findall(r"(?m)^\s*\*?\s*(power-saver|balanced|performance):\s*$", output))
            if not self.available:
                self.unavailable(tr("Dieser Rechner bietet keine unterstützten Leistungsprofile an."))
                return
            self.run("get", ["get"])
        elif self.phase == "set":
            self.run("verify", ["get"])
        else:
            self.show_active(output)
            if self.phase == "verify" and output != self.pending_profile:
                self.message.setText(tr("Das angeforderte Profil ist nicht aktiv. Aktuell: ") + self.profile.currentText())

    def unavailable(self, message):
        self.working(False, message)
        self.profile.setEnabled(False)
        self.profile.blockSignals(True)
        self.profile.group.setExclusive(False)
        for button in self.profile.group.buttons():
            button.setChecked(False)
        self.profile.group.setExclusive(True)
        self.profile.blockSignals(False)
        self.active = None

    def failed(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.timeout.stop()
            self.unavailable(tr("Linux-Leistungsprofile fehlen. Bitte ein Systemupdate ausführen (power-profiles-daemon)."))


class SystemSheet(Sheet):
    def __init__(self, parent, client):
        super().__init__(parent, client, tr("Systeminformationen"), "")
        self.info = label("")
        self.body.addWidget(self.info)
        self.body.addStretch()
        self.timer = QTimer(self)
        self.timer.setInterval(10000)
        self.timer.timeout.connect(self.refresh)
        self.finished.connect(self.timer.stop)
        self.timer.start()
        self.refresh()

    def refresh(self):
        data = snapshot() if not self.client.preview else {"version": tr("Vorschau"), "kernel": tr("Linux (Beispiel)"), "architecture": "x86_64", "memory_used": 2 * 1024**3, "memory_total": 4 * 1024**3, "disk_free": 20 * 1024**3, "disk_total": 32 * 1024**3, "last_update": tr("Beispiel: heute, 10:30")}
        self.info.setText(tr("Oberflächenstand: {0}\n\nKernel: {1}\nArchitektur: {2}\n\nArbeitsspeicher: {3} von {4} belegt\n\nSystemlaufwerk: {5} von {6} frei\n\nLetztes erfolgreiches Systemupdate:\n{7}", data['version'], data['kernel'], data['architecture'], gib(data['memory_used']), gib(data['memory_total']), gib(data['disk_free']), gib(data['disk_total']), data['last_update']))
        if hasattr(self, "soft_info"):
            values = dict(data, memory=tr("{0} von {1} belegt", gib(data['memory_used']), gib(data['memory_total'])),
                          disk=tr("{0} von {1} frei", gib(data['disk_free']), gib(data['disk_total'])))
            for key, widget in self.soft_info.items():
                widget.setText(str(values[key]))
