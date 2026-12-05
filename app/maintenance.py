#!/usr/bin/env python3
"""Maintenance pages and a standalone rescue window, independent of Home."""
import json
from pathlib import Path
import re
import subprocess
import sys
if Path(__file__).resolve().parent.name != "app":
    # Standalone rescue copy in /usr/local/libexec: use the installed desktop modules.
    sys.path.append("/opt/saar-fighters/app")
from notifications import NoticeLabel  # noqa: E402
from PySide6.QtCore import QProcess, Qt, QTimer, QRectF
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox,
                              QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout, QCheckBox)
from i18n import tr
import theme

HELPER = "/usr/local/libexec/saar-maintenance"
RUSTDESK = ["flatpak", "run", "com.rustdesk.RustDesk"]
PAIRING_URL = re.compile(r"https://login\.tailscale\.com/a/[A-Za-z0-9]+")


def qr_code(text):
    """A QR code image of the pairing link, or None if qrencode is missing."""
    try:
        result = subprocess.run(["qrencode", "-t", "PNG", "-s", "6", "-m", "2", "-o", "-", text],
                                capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    image = QPixmap()
    return image if result.returncode == 0 and image.loadFromData(result.stdout, "PNG") else None


class RemoteToggle(QCheckBox):
    def __init__(self):
        super().__init__()
        self.setFixedSize(52, 32)
        self.setAccessibleName(tr("Remote support on the local network"))
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def hitButton(self, position):
        return self.rect().contains(position)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(1.0 if self.isEnabled() else 0.4)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.qcolor("#c3d6a2" if self.isChecked() else "#46513d"))
        painter.drawRoundedRect(QRectF(2, 2, 48, 28), 14, 14)
        painter.setBrush(theme.qcolor("#f4f7ed"))
        painter.drawEllipse(QRectF(25 if self.isChecked() else 5, 5, 22, 22))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(theme.qcolor("#eeece1"), 1))
            painter.drawRoundedRect(QRectF(0.5, 2, 51, 28), 14, 14)


class MaintenanceLabel(QLabel):
    def setText(self, text):
        super().setText(text)
        self.setVisible(bool(text))

    def clear(self):
        self.setText("")


def text_label(text, size=14):
    widget = MaintenanceLabel()
    widget.setText(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    widget.setStyleSheet(f"font-size: {size}px;")
    return widget


class MaintenancePage(QDialog):
    def __init__(self, parent=None, preview=False, section="remote"):
        super().__init__(parent)
        self.preview, self.section = preview, section
        self.busy, self.closed = False, False
        self.snapshot = {}
        self.action_name = None
        self.setWindowTitle(tr("Remote support") if section == "remote" else tr("Recovery"))
        body = QVBoxLayout(self)
        body.setSpacing(14)
        body.addWidget(text_label(self.windowTitle(), 26))
        explanation = (tr("Allows SSH access on the same Wi-Fi or LAN.")
                       if section == "remote" else
                       tr("Restore the previous desktop. Personal files are kept."))
        body.addWidget(text_label(explanation))
        self.summary = text_label(tr("Loading status …"), 20)
        if section != "remote":
            body.addWidget(self.summary)
        self.details = text_label("")
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.details)
        self.notice = text_label("", 12)
        body.addWidget(self.notice)
        row = QHBoxLayout()
        self.action = RemoteToggle() if section == "remote" else QPushButton(tr("Restore previous desktop"))
        self.action.setEnabled(False)
        self.reload = QPushButton(tr("Refresh"))
        if section == "remote":
            row.addWidget(self.summary, 1)
            row.addWidget(self.action)
            self.reload.hide()
            self.notice.hide()
        else:
            row.addWidget(self.action, 1)
        row.addWidget(self.reload)
        body.addLayout(row)
        self.internet = None
        self.pairing_url = ""
        if section == "remote":
            self.build_internet(body)
        self.message = NoticeLabel()
        body.addWidget(self.message)
        self.output = QPlainTextEdit()
        self.output.setMaximumBlockCount(2000)
        self.output.setReadOnly(True)
        self.output.setMaximumHeight(125)
        self.output.hide()
        body.addWidget(self.output)
        body.addStretch()
        self.back = QPushButton(tr("Back"))
        self.back.clicked.connect(self.reject)
        body.addWidget(self.back)
        for button in (self.back, self.action, self.reload):
            if isinstance(button, QPushButton):
                button.setAutoDefault(False)
        self.reader = QProcess(self)
        self.reader.finished.connect(self.read_status)
        self.reader.errorOccurred.connect(self.status_error)
        self.worker = QProcess(self)
        self.worker.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.worker.readyReadStandardOutput.connect(self.read_output)
        self.worker.finished.connect(self.completed)
        self.worker.errorOccurred.connect(self.action_error)
        self.action.clicked.connect(self.begin)
        self.reload.clicked.connect(self.refresh)
        self.timer = QTimer(self)
        self.timer.setInterval(5000)
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        self.refresh()

    def build_internet(self, body):
        """Help over the internet (Tailscale) and screen help (RustDesk)."""
        body.addWidget(text_label(tr("Help over the internet"), 20))
        body.addWidget(text_label(tr("Your maintainer can help from anywhere. Press the button, send the link "
                                     "or QR code to your maintainer and wait until they have accepted it.")))
        row = QHBoxLayout()
        self.internet = text_label(tr("Off"), 16)
        row.addWidget(self.internet, 1)
        self.internet_action = QPushButton(tr("Request help"))
        self.internet_action.setAutoDefault(False)
        self.internet_action.setEnabled(False)
        self.internet_action.clicked.connect(self.begin_internet)
        row.addWidget(self.internet_action)
        self.screen_help = QPushButton(tr("Screen help"))
        self.screen_help.setAutoDefault(False)
        self.screen_help.setToolTip(tr("Opens RustDesk. Tell your maintainer the ID and password shown there."))
        self.screen_help.clicked.connect(self.start_screen_help)
        row.addWidget(self.screen_help)
        body.addLayout(row)
        self.link = text_label("")
        self.link.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.link)
        self.qr = QLabel()
        self.qr.setAccessibleName(tr("QR code of the link for your maintainer"))
        self.qr.hide()
        body.addWidget(self.qr, 0, Qt.AlignmentFlag.AlignLeft)

    def show_internet(self, data):
        internet = data.get("internet", {})
        state = internet.get("state")
        self.internet_action.setEnabled(not data.get("live", False) and internet.get("installed", False))
        self.internet_action.setText(tr("Stop help") if internet.get("paired") else tr("Request help"))
        url = internet.get("url") or (self.pairing_url if internet.get("paired") and state != "Running" else "")
        if not internet.get("installed", False):
            self.internet.setText(tr("Not set up yet. Please run the system update first."))
        elif not internet.get("paired"):
            self.internet.setText(tr("Off"))
        elif state == "Running":
            addresses = ", ".join(internet.get("addresses", []))
            self.internet.setText(tr("Connected as {0} ({1})", internet.get("name", ""), addresses))
        elif url:
            self.internet.setText(tr("Waiting for your maintainer"))
        else:
            self.internet.setText(tr("Starting …"))
        if url != self.link.text():
            self.link.setText(url)
            image = qr_code(url) if url else None
            self.qr.setVisible(image is not None)
            if image is not None:
                self.qr.setPixmap(image)

    def begin_internet(self):
        paired = self.snapshot.get("internet", {}).get("paired")
        if paired:
            answer = QMessageBox.question(self, tr("Stop help over the internet?"),
                tr("Your maintainer can then no longer connect over the internet. You can request help again at any time."),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.action_name = "remote-unpair" if paired else "remote-pair"
        self.begin()

    def start_screen_help(self):
        if self.preview:
            self.message.setText(tr("Preview: RustDesk is not started."))
        elif not QProcess.startDetached(RUSTDESK[0], RUSTDESK[1:]):
            self.message.setText(tr("RustDesk could not be started. Please run the system update first."))

    def refresh(self):
        if self.busy or self.closed or self.reader.state() != QProcess.ProcessState.NotRunning:
            return
        if self.preview:
            self.show_status({"ssh": {"state": "active", "disabled": False, "addresses": ["192.168.1.42"]},
                              "internet": {"installed": True, "paired": False},
                              "surface": {"current": "a" * 40, "previous": "b" * 40,
                                          "available": True, "backup_id": "c" * 64}, "live": False})
        else:
            self.reader.start(HELPER, ["status"])

    def status_error(self, error):
        if error == QProcess.ProcessError.FailedToStart and not self.closed:
            self.summary.setText(tr("Maintenance not available yet"))
            self.details.setText(tr("Please run a system update first and open the settings again."))
            self.action.setEnabled(False)

    def read_status(self, code, exit_status):
        if self.closed or self.busy:
            return
        try:
            if code != 0 or exit_status != QProcess.ExitStatus.NormalExit:
                raise ValueError()
            self.show_status(json.loads(bytes(self.reader.readAllStandardOutput())))
        except (ValueError, TypeError, KeyError):
            self.summary.setText(tr("Status could not be read"))
            self.action.setEnabled(False)

    def show_status(self, data):
        self.snapshot = data
        live = data.get("live", False)
        if self.section == "remote":
            ssh = data.get("ssh", {})
            active = ssh.get("state") == "active"
            self.summary.setText(tr("Active") if active else
                                 tr("Switched off") if ssh.get("state") in ("inactive", "failed") or ssh.get("disabled") else
                                 tr("SSH status unknown"))
            addresses = ssh.get("addresses", [])
            self.details.setText("\n".join(tr("{0} · port 2222", ip) for ip in addresses)
                                 if active and addresses else "")
            self.action_name = "disable-ssh" if active else "enable-ssh"
            self.action.setChecked(active)
            self.action.setEnabled(not live and ssh.get("installed", True) and ssh.get("state") != "unknown")
            if not ssh.get("installed", True):
                self.summary.setText(tr("Not set up yet"))
                self.details.setText(tr("Please run the system update first."))
            elif not ssh.get("has_key", True) and not active:
                self.summary.setText(tr("Off: no maintainer key on this computer"))
                self.action.setEnabled(False)
            self.show_internet(data)
        else:
            surface = data.get("surface", {})
            short = lambda value: value[:12] if len(value) == 40 else value
            self.summary.setText(tr("Backup available") if surface.get("available") else tr("No restore available"))
            self.details.setText(tr("Current desktop: {0}\nBacked-up desktop: {1}", short(surface.get('current', tr('Unknown'))), short(surface.get('previous', tr('None')))))
            self.notice.setText(surface.get("reason") or "")
            self.action_name = "restore"
            self.action.setEnabled(bool(surface.get("available")) and not live)
        if live:
            self.notice.setText(tr("This feature is only available on the installed computer."))
            self.notice.show()
        if hasattr(self, "soft_details_group"):
            self.soft_details_group.setVisible(bool(self.details.text()))

    def working(self, busy):
        self.busy = busy
        self.back.setEnabled(not busy)
        self.reload.setEnabled(not busy)
        self.action.setEnabled(not busy)
        if self.internet is not None:
            self.internet_action.setEnabled(not busy)

    def begin(self):
        internet = self.action_name in ("remote-pair", "remote-unpair")
        if self.busy or not (internet or self.action.isEnabled()):
            return
        if self.preview:
            self.show_status(self.snapshot)
            self.message.clear()
            return
        if self.section == "remote" and not internet:
            # Only display the confirmed state, including while authorization is pending.
            self.action.setChecked(self.snapshot.get("ssh", {}).get("state") == "active")
        if self.action_name == "restore":
            answer = QMessageBox.question(self, tr("Restore desktop?"),
                tr("The current desktop is replaced by the backup shown. A restart is needed afterwards.\n\nPersonal data and system packages are kept. Restore now?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Cancel)
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.working(True)
        self.message.setText(tr("Waiting for the maintenance password / change running …"))
        self.output.clear()
        self.output.setVisible(self.section != "remote")
        args = [HELPER, self.action_name]
        if self.action_name == "restore":
            args.append(self.snapshot.get("surface", {}).get("backup_id", ""))
        self.worker.start("pkexec", args)

    def read_output(self):
        text = bytes(self.worker.readAllStandardOutput()).decode(errors="replace")
        found = PAIRING_URL.search(text)
        if found:
            self.pairing_url = found.group(0)
        self.output.appendPlainText(text)

    def completed(self, code, exit_status):
        self.working(False)
        if code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
            self.message.setText(tr("Desktop restored. Please restart the computer.")
                                 if self.action_name == "restore" else tr("Remote support changed."))
            if self.action_name == "remote-unpair":
                self.pairing_url = ""
        elif code in (126, 127):
            self.message.setText(tr("Change not authorized or cancelled."))
        else:
            self.message.setText(tr("Change failed. See the output for details."))
            self.output.show()
        if code == 0 and self.section == "remote":
            self.message.clear()
        self.action.setEnabled(False)
        self.refresh()

    def action_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.working(False)
            self.message.setText(tr("The maintenance manager could not be started."))
            self.action.setEnabled(False)

    def reject(self):
        if self.busy:
            return
        self.closed = True
        self.timer.stop()
        if self.reader.state() != QProcess.ProcessState.NotRunning:
            self.reader.kill()
            self.reader.waitForFinished(500)
        super().reject()

    def closeEvent(self, event):
        if self.busy:
            event.ignore()
        else:
            self.reject()
            event.accept()


class MaintenanceWindow(QDialog):
    def __init__(self, preview=False):
        super().__init__()
        self.setWindowTitle(tr("KaderOS maintenance"))
        self.resize(760, 540)
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        self.pages = []
        for section, title in (("recovery", tr("Recovery")), ("remote", tr("Remote support"))):
            page = MaintenancePage(self, preview, section)
            page.setWindowFlags(Qt.WindowType.Widget)
            page.back.hide()
            self.pages.append(page)
            tabs.addTab(page, title)
        layout.addWidget(tabs)

    def reject(self):
        if any(page.busy for page in self.pages):
            return
        for page in self.pages:
            page.reject()
        super().reject()

    def closeEvent(self, event):
        if any(page.busy for page in self.pages):
            event.ignore()
        else:
            self.reject()
            event.accept()


def main():
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    theme.install()
    app.setStyleSheet("QDialog,QWidget {background:#25281f;color:#eeece1;font-size:14px;}"
                      "QPushButton {padding:10px;background:#3c4430;border-radius:6px;}"
                      "QPushButton:disabled {color:#929382;}")
    window = MaintenanceWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
