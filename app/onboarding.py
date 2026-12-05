"""Club setup assistant: name, logo, colour, website and language in a few steps.

Shown on the first start of a new installation and from Settings → Club. The
assistant only writes a draft into the club user's own folder. The fixed,
password-protected maintenance helper checks the draft and installs it as
/etc/saar-fighters/club.json; then the desktop restarts in the new design.
"""
import json
import os
from pathlib import Path
import shutil

from PySide6.QtCore import QProcess, QSize, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

import club_profile
import i18n
from notifications import NoticeLabel
from i18n import tr
import theme

HELPER = "/usr/local/libexec/saar-maintenance"
LOGO_TYPES = (".png", ".jpg", ".jpeg", ".gif", ".svg")
LOGO_LIMIT = 4 * 1024 * 1024
LANGUAGE_NAMES = {"en": "English", "de": "Deutsch"}


def colour_name(name):
    # Translated when called, so a language change in the assistant applies.
    return {"olive": tr("Olive"), "blue": tr("Blue"), "teal": tr("Teal"), "green": tr("Green"),
            "red": tr("Red"), "orange": tr("Orange"), "purple": tr("Purple"),
            "graphite": tr("Graphite")}.get(name, name)


def draft_dir(home=None):
    return Path(home or Path.home()) / ".local/state/kaderos/club-draft"


def write_draft(values, logo=None, home=None):
    """Write the draft that `saar-maintenance apply-club` installs."""
    folder = draft_dir(home)
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True, mode=0o700)
    data = {"version": 1, "name": values["name"], "header": values["name"].upper(),
            "website": values.get("website", ""), "language": values["language"],
            "theme": values["theme"], "features": sorted(values.get("features", ["slideshow"])),
            "logo": "", "onboarding_pending": False}
    if logo:
        logo = Path(logo)
        suffix = logo.suffix.lower()
        if suffix not in LOGO_TYPES or logo.stat().st_size > LOGO_LIMIT:
            raise ValueError(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB."))
        name = "logo" + (".jpg" if suffix == ".jpeg" else suffix)
        shutil.copyfile(logo, folder / name)
        data["logo"] = name
    # The same validation as on the system side, so mistakes show up here.
    club_profile.parse(data, folder)
    (folder / "club.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return folder


def big_label(text, size=15, bold=False):
    widget = QLabel(text)
    widget.setWordWrap(True)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setStyleSheet(f"font-size: {size}px;" + (" font-weight: 700;" if bold else ""))
    return widget


class ClubSetup(QDialog):
    """Five short steps; every step can be changed again later in the settings."""

    def __init__(self, parent=None, preview=False, profile=None):
        super().__init__(parent)
        self.preview = preview
        current = profile or club_profile.load()
        fresh = current.legacy or current.onboarding_pending
        self.values = {"language": i18n.language(),
                       "name": "" if fresh else current.name,
                       "website": "" if current.legacy else current.website,
                       "theme": club_profile.DEFAULT_THEME if current.legacy else current.theme,
                       "features": sorted(current.features - {"rocket_launch"}) or ["slideshow"]}
        self.logo = None if current.legacy else current.logo
        self.step = 0
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.finished.connect(self.applied)
        self.process.errorOccurred.connect(self.apply_error)
        self.setObjectName("clubSetup")
        self.setModal(True)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.holder = QWidget()
        outer.addWidget(self.holder)
        self.build()

    # Building the pages again after a language change translates everything.
    def build(self):
        if self.holder.layout() is not None:
            QWidget().setLayout(self.holder.layout())
        self.setWindowTitle(tr("Set up your club"))
        body = QVBoxLayout(self.holder)
        body.setContentsMargins(48, 36, 48, 28)
        body.setSpacing(16)
        self.progress = big_label("", 13)
        body.addWidget(self.progress)
        self.message = big_label("", 14)
        self.pages = QStackedWidget()
        for page in (self.language_page(), self.name_page(), self.logo_page(),
                     self.colour_page(), self.website_page(), self.summary_page()):
            self.pages.addWidget(page)
        body.addWidget(self.pages, 1)
        body.addWidget(self.message)
        row = QHBoxLayout()
        self.back = QPushButton(tr("Back"))
        self.back.clicked.connect(lambda: self.go(self.step - 1))
        self.later = QPushButton(tr("Later"))
        self.later.setToolTip(tr("Use KaderOS without club details for now. Settings → Club starts this again."))
        self.later.clicked.connect(self.reject)
        self.next = QPushButton(tr("Next"))
        self.next.setObjectName("confirm")
        self.next.clicked.connect(self.forward)
        for button in (self.back, self.later, self.next):
            button.setAutoDefault(False)
            button.setMinimumHeight(48)
            button.setMinimumWidth(130)
        row.addWidget(self.back)
        row.addStretch()
        row.addWidget(self.later)
        row.addWidget(self.next)
        body.addLayout(row)
        self.go(self.step)

    def page(self, title, explanation, *widgets):
        widget = QWidget()
        box = QVBoxLayout(widget)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(14)
        box.addWidget(big_label(title, 28, True))
        box.addWidget(big_label(explanation, 16))
        box.addSpacing(8)
        for item in widgets:
            if isinstance(item, QHBoxLayout | QGridLayout | QVBoxLayout):
                box.addLayout(item)
            else:
                box.addWidget(item)
        box.addStretch()
        return widget

    def language_page(self):
        row = QHBoxLayout()
        self.language_buttons = {}
        for code, name in LANGUAGE_NAMES.items():
            button = QPushButton(name)
            button.setCheckable(True)
            button.setChecked(code == self.values["language"])
            button.setMinimumSize(QSize(200, 72))
            button.setStyleSheet("font-size: 20px;")
            button.clicked.connect(lambda checked=False, chosen=code: self.choose_language(chosen))
            self.language_buttons[code] = button
            row.addWidget(button)
        row.addStretch()
        return self.page(tr("Welcome to KaderOS"),
                         tr("This computer becomes your club's computer. First choose the language."), row)

    def name_page(self):
        self.name = QLineEdit(self.values["name"])
        self.name.setMaxLength(80)
        self.name.setPlaceholderText(tr("For example: TSV Musterstadt 1890 e.V."))
        self.name.setMinimumHeight(52)
        self.name.setStyleSheet("font-size: 20px; padding: 6px 12px;")
        self.name.returnPressed.connect(self.forward)
        return self.page(tr("What is your club called?"),
                         tr("The name is shown at the top of the home screen."), self.name)

    def logo_page(self):
        self.logo_preview = QLabel()
        self.logo_preview.setFixedSize(160, 160)
        self.logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_preview.setStyleSheet("border: 1px solid #59644e; border-radius: 12px;")
        choose = QPushButton(tr("Choose logo …"))
        choose.setMinimumHeight(48)
        choose.clicked.connect(self.choose_logo)
        remove = QPushButton(tr("No logo"))
        remove.setMinimumHeight(48)
        remove.clicked.connect(lambda: self.set_logo(None))
        row = QHBoxLayout()
        row.addWidget(self.logo_preview)
        buttons = QVBoxLayout()
        buttons.addWidget(choose)
        buttons.addWidget(remove)
        buttons.addStretch()
        row.addLayout(buttons)
        row.addStretch()
        self.set_logo(self.logo)
        return self.page(tr("Do you have a logo?"),
                         tr("Optional. A PNG, JPG, GIF or SVG file, for example from a USB stick."), row)

    def colour_page(self):
        grid = QGridLayout()
        grid.setSpacing(12)
        self.theme_buttons = {}
        for index, name in enumerate(club_profile.THEMES):
            button = QPushButton(colour_name(name))
            button.setCheckable(True)
            button.setMinimumSize(QSize(150, 64))
            sample, text = theme.shift("#46513d", name), theme.shift("#f1f4eb", name)
            button.setStyleSheet(theme.EXACT + f"QPushButton {{background: {sample}; color: {text}; font-size: 16px;"
                                 f"border: 3px solid {sample}; border-radius: 10px;}}"
                                 f"QPushButton:checked {{border-color: #f1f4eb;}}")
            button.clicked.connect(lambda checked=False, chosen=name: self.choose_theme(chosen))
            self.theme_buttons[name] = button
            grid.addWidget(button, index // 4, index % 4)
        self.choose_theme(self.values["theme"])
        return self.page(tr("Which colour fits your club?"),
                         tr("The whole desktop takes on this colour. Olive is the original design."), grid)

    def website_page(self):
        self.website = QLineEdit(self.values["website"])
        self.website.setMaxLength(300)
        self.website.setPlaceholderText("www.example.org")
        self.website.setMinimumHeight(52)
        self.website.setStyleSheet("font-size: 20px; padding: 6px 12px;")
        self.website.returnPressed.connect(self.forward)
        return self.page(tr("Does your club have a website?"),
                         tr("Optional. It gets its own tile under Apps."), self.website)

    def summary_page(self):
        self.summary = big_label("", 17)
        return self.page(tr("All set"),
                         tr("Finishing asks for the maintenance password. The home screen then restarts "
                            "in your club's design."), self.summary)

    def choose_language(self, code):
        self.values["language"] = code
        i18n.set_language(code)
        self.build()

    def choose_theme(self, name):
        self.values["theme"] = name
        for key, button in self.theme_buttons.items():
            button.setChecked(key == name)

    def choose_logo(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Choose logo"), str(Path.home()),
                                              tr("Images") + " (*.png *.jpg *.jpeg *.gif *.svg)")
        if path:
            self.set_logo(Path(path))

    def set_logo(self, path):
        image = QPixmap(str(path)) if path else QPixmap()
        if path and (image.isNull() or Path(path).stat().st_size > LOGO_LIMIT):
            self.message.setText(tr("The logo must be a PNG, JPG, GIF or SVG file of at most 4 MB."))
            return
        self.logo = Path(path) if path else None
        self.message.setText("")
        if image.isNull():
            self.logo_preview.setText(tr("No logo"))
            self.logo_preview.setPixmap(QPixmap())
        else:
            self.logo_preview.setPixmap(image.scaled(150, 150, Qt.AspectRatioMode.KeepAspectRatio,
                                                     Qt.TransformationMode.SmoothTransformation))

    def collect(self):
        self.values["name"] = " ".join(self.name.text().split())
        self.values["website"] = self.website.text().strip()

    def go(self, step):
        if hasattr(self, "website"):
            self.collect()
        self.step = max(0, min(step, self.pages.count() - 1))
        self.pages.setCurrentIndex(self.step)
        self.progress.setText(tr("Step {0} of {1}", self.step + 1, self.pages.count()))
        self.back.setVisible(self.step > 0)
        self.next.setText(tr("Finish") if self.step == self.pages.count() - 1 else tr("Next"))
        if self.step == self.pages.count() - 1:
            colour = colour_name(self.values["theme"])
            self.summary.setText("\n".join((
                tr("Club: {0}", self.values["name"]),
                tr("Language: {0}", LANGUAGE_NAMES[self.values["language"]]),
                tr("Colour: {0}", colour),
                tr("Logo: {0}", self.logo.name if self.logo else tr("none")),
                tr("Website: {0}", self.values["website"] or tr("none")))))
        if self.step == 1:
            self.name.setFocus()

    def forward(self):
        self.collect()
        if self.step == 1 and not self.values["name"]:
            self.message.setText(tr("Please enter the club name."))
            return
        self.message.setText("")
        if self.step < self.pages.count() - 1:
            self.go(self.step + 1)
        else:
            self.finish()

    def finish(self):
        if self.preview:
            self.message.setText(tr("Preview: nothing was changed."))
            return
        try:
            write_draft(self.values, self.logo)
        except (OSError, ValueError) as error:
            self.message.setText(str(error))
            return
        self.set_busy(True)
        self.message.setText(tr("Waiting for the maintenance password …"))
        self.process.start("pkexec", [HELPER, "apply-club"])

    def set_busy(self, busy):
        for button in (self.back, self.later, self.next):
            button.setEnabled(not busy)

    def applied(self, code, exit_status):
        self.set_busy(False)
        if code == 0 and exit_status == QProcess.ExitStatus.NormalExit:
            self.message.setText(tr("Saved. The home screen restarts …"))
            self.accept()
            # The session service starts the home screen again in the new design.
            app = QApplication.instance()
            if app is not None and os.environ.get("KADEROS_NO_RESTART") != "1":
                app.exit(0)
        elif code in (126, 127):
            self.message.setText(tr("Change not authorized or cancelled."))
        else:
            output = bytes(self.process.readAll()).decode(errors="replace").strip().splitlines()
            self.message.setText(tr("Saving failed: {0}", output[-1] if output else code))

    def apply_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.set_busy(False)
            self.message.setText(tr("The maintenance manager could not be started."))

    def reject(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        # Leaving keeps the old language of the running desktop.
        i18n.set_language(club_profile.load().language)
        super().reject()


class ClubPage(QDialog):
    """Settings → Club: shows the club details and starts the assistant."""

    def __init__(self, parent=None, preview=False):
        super().__init__(parent)
        self.preview = preview
        profile = club_profile.load()
        layout = QVBoxLayout(self)
        self.summary = big_label("", 15)
        if profile.legacy:
            self.summary.setText(tr("This computer uses the built-in Saar-Fighters design. "
                                    "Set it up for another club to choose name, logo and colour yourself."))
        else:
            self.summary.setText("\n".join((
                tr("Club: {0}", profile.name or tr("not set up yet")),
                tr("Language: {0}", LANGUAGE_NAMES.get(profile.language, profile.language)),
                tr("Colour: {0}", colour_name(profile.theme)),
                tr("Website: {0}", profile.website or tr("none")))))
        layout.addWidget(self.summary)
        self.change = QPushButton(tr("Set up for another club") if profile.legacy else tr("Change club details"))
        self.change.setObjectName("confirm")
        self.change.clicked.connect(self.start)
        layout.addWidget(self.change)
        self.message = NoticeLabel()
        layout.addWidget(self.message)
        self.back = QPushButton(tr("Back"))
        self.back.clicked.connect(self.reject)
        layout.addWidget(self.back)

    def start(self):
        setup = ClubSetup(self.window(), self.preview)
        setup.resize(self.window().size())
        setup.exec()
