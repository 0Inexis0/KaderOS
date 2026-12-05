#!/usr/bin/env python3
"""German, native installer. Destructive operations require two confirmations."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "app"))
from installer.core import disks
from main import STYLE
from devices import label
from PySide6.QtCore import QLocale, QProcess, QTimer, QSize, Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QHBoxLayout, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget)

try:  # Messages in the club's language; English if that is unavailable.
    sys.path.append(str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.append("/opt/saar-fighters/app")
    from i18n import tr
except Exception:  # noqa: BLE001 - messages must never stop maintenance
    def tr(text, *values):
        return text.format(*values) if values else text


class Installer(QWidget):
    def __init__(self, preview=False):
        super().__init__()
        self.preview = preview
        self.running = False
        self.done = False
        self.buffer = b""
        self.setWindowTitle("Saar-Fighters OS installieren")
        self.resize(880, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(8)
        layout.addWidget(label("Saar-Fighters OS installieren", "font-size: 28px; font-weight: 750;"))
        layout.addWidget(label(tr("A fresh installation for your club laptop. Programs and desktop are included on the USB stick.")))
        self.warning = label(tr("All data on the selected drive will be erased. Other drives are not changed."), "color: #ffc38a; font-weight: 600;")
        layout.addWidget(self.warning)
        self.list = QListWidget()
        self.list.setAccessibleName(tr("Drive for the installation"))
        self.list.currentItemChanged.connect(self.validate)
        layout.addWidget(self.list, 1)
        self.refresh = QPushButton("Laufwerke neu suchen")
        self.refresh.clicked.connect(self.load)
        layout.addWidget(self.refresh)
        layout.addWidget(label(tr("Password for the maintenance account"), "font-weight: 700;"))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setPlaceholderText("Mindestens 10 Zeichen")
        self.repeat = QLineEdit()
        self.repeat.setEchoMode(QLineEdit.EchoMode.Password)
        self.repeat.setPlaceholderText("Passwort wiederholen")
        password_row = QHBoxLayout()
        for field in (self.password, self.repeat):
            field.setMaxLength(128)
            field.textChanged.connect(self.validate)
            password_row.addWidget(field)
        layout.addLayout(password_row)
        layout.addWidget(label(tr("This password is needed for updates. Normal club use starts automatically without login."), "color: #b9b8a7;"))
        self.erase = QCheckBox(tr("I confirm: all data on the selected drive may be erased."))
        self.erase.toggled.connect(self.validate)
        layout.addWidget(self.erase)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        layout.addWidget(self.progress)
        self.message = label()
        layout.addWidget(self.message)
        row = QHBoxLayout()
        self.back = QPushButton(tr("Back to trying it out"))
        self.back.clicked.connect(self.close)
        row.addWidget(self.back)
        self.install = QPushButton("Jetzt installieren")
        self.install.setObjectName("confirm")
        self.install.clicked.connect(self.begin)
        row.addWidget(self.install)
        self.reboot = QPushButton("Neu starten")
        self.reboot.clicked.connect(lambda: QProcess.startDetached("systemctl", ["reboot"]) if not self.preview else None)
        self.reboot.hide()
        row.addWidget(self.reboot)
        layout.addLayout(row)
        self.process = QProcess(self)
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed_start)
        self.inputs = (self.list, self.refresh, self.password, self.repeat, self.erase)
        self.load()
        self.refresh.setFocus()

    def load(self):
        self.list.clear()
        self.erase.setChecked(False)
        try:
            available = ([{"path": "/dev/example", "size": 128000000000, "model": "Beispiellaufwerk",
                           "serial": "VORSCHAU", "identity": "preview"}] if self.preview else disks())
            for disk in available:
                text = f'{disk["model"]} · {disk["size"] / 1e9:.0f} GB · {disk["path"]}'
                if disk["serial"]:
                    text += f'\nSeriennummer: {disk["serial"]}'
                item = QListWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, disk)
                item.setSizeHint(QSize(0, 64))
                self.list.addItem(item)
            self.list.setCurrentRow(-1)
            self.message.setText(tr("Please choose the target drive deliberately.") if available else
                tr("No free drive from 32 GB found. The USB stick and drives in use are hidden."))
        except Exception:
            self.message.setText(tr("The drives could not be read. Please search again."))
        if self.preview:
            self.message.setText(tr("Preview: nothing is written to any drive."))
        self.validate()

    def validate(self, *_):
        valid = (self.list.currentItem() is not None and self.erase.isChecked()
                 and 10 <= len(self.password.text()) <= 128 and self.password.text() == self.repeat.text()
                 and not any(c in self.password.text() for c in "\n\r\0"))
        self.install.setEnabled(bool(valid) and not self.running and not self.done)

    def begin(self):
        if not self.install.isEnabled():
            return
        disk = self.list.currentItem().data(Qt.ItemDataRole.UserRole)
        confirm = QMessageBox(QMessageBox.Icon.Warning, tr("Erase the drive permanently?"),
            tr("{0} · {1} GB\n{2}\nSerial number: {3}\n\nAll existing files and operating systems on it will be erased. This cannot be undone.", disk["model"], format(disk["size"] / 1e9, '.0f'), disk["path"], disk["serial"] or tr("not specified")), parent=self)
        confirm.setTextFormat(Qt.TextFormat.PlainText)
        yes = confirm.addButton(tr("Erase drive and install"), QMessageBox.ButtonRole.DestructiveRole)
        no = confirm.addButton(tr("Cancel"), QMessageBox.ButtonRole.RejectRole)
        confirm.setDefaultButton(no)
        confirm.exec()
        if confirm.clickedButton() != yes:
            return
        if self.preview:
            self.message.setText(tr("Preview: confirmation checked. Nothing was installed."))
            return
        self.request = {"disk": disk["path"], "identity": disk["identity"],
                        "confirm_erase": disk["identity"], "admin_password": self.password.text()}
        self.password.clear()
        self.repeat.clear()
        self.running = True
        for control in (*self.inputs, self.back, self.install):
            control.setEnabled(False)
        self.message.setText(tr("Starting the installation … Please keep the charger connected."))
        self.process.started.connect(self.send_request)
        self.process.start("sudo", ["-n", "/usr/local/libexec/saar-install"])

    def send_request(self):
        self.process.write((json.dumps(self.request) + "\n").encode())
        self.request.clear()
        self.process.closeWriteChannel()

    def read(self):
        self.buffer += bytes(self.process.readAllStandardOutput())
        while b"\n" in self.buffer:
            line, self.buffer = self.buffer.split(b"\n", 1)
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if "error" in event:
                self.message.setText(event["error"])
            if "percent" in event:
                self.progress.setValue(event["percent"])
                self.message.setText(event["message"])

    def finished(self, code, status):
        self.read()
        self.running = False
        self.done = code == 0 and status == QProcess.ExitStatus.NormalExit and self.progress.value() == 100
        self.back.setEnabled(True)
        if self.done:
            self.reboot.show()
            self.message.setText(tr("Done! Remove the USB stick when restarting. The maintenance account is called “wartung”."))
        else:
            self.message.setText(self.message.text() + tr("\nInstallation not completed. Please start from the USB stick again."))

    def failed_start(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.running = False
            getattr(self, "request", {}).clear()
            self.message.setText(tr("The installer could not be started. Please start from the USB stick again."))
            self.back.setEnabled(True)

    def closeEvent(self, event):
        if self.running:
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv[:1])
    QLocale.setDefault(QLocale("de_DE"))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE + "QWidget { background-color: #25281f; } QProgressBar { border: none; border-radius: 7px; text-align: center; min-height: 24px; } QProgressBar::chunk { background: #a5a77a; } QCheckBox { color: #ffc38a; }")
    preview = "--preview" in sys.argv
    if not preview and not Path("/etc/saar-live").exists():
        QMessageBox.information(None, "Installation", tr("Please start the computer from the KaderOS USB stick."))
        return 1
    window = Installer(preview)
    window.showMaximized() if not preview else window.show()
    result = app.exec()
    import shiboken6
    shiboken6.delete(window)
    return result


if __name__ == "__main__":
    sys.exit(main())
