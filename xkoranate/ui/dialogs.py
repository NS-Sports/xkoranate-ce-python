"""Shared QMessageBox construction. Several screens pop an "xkoranate"-branded
confirmation dialog (unsaved changes, destructive re-scorination, etc.); this
gives them one place to build it consistently instead of each hand-rolling
the brand icon pixmap and modality flags."""

import os

from PySide6.QtCore import QDir, QFileInfo, Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QMessageBox,
                               QPlainTextEdit, QStyle, QVBoxLayout)

from .. import theme
from ..paths import iconsDir
from .fonts import monospace_font


def resolved_search_path(prefix):
    """Resolve a QDir.setSearchPaths() prefix (e.g. "events") to a real
    absolute directory, falling back to the home directory.

    QFileDialog's own model resolves a "prefix:/" search-path string fine,
    but the native platform dialog (the default on Windows) is handed that
    string unresolved as its starting folder — Windows then tries to open
    "prefix:" as if it were a URL scheme and pops "you can't open this
    location using this program." Passing a real path avoids that lookup
    entirely."""
    d = QDir(f"{prefix}:/")
    return d.absolutePath() if d.exists() else QDir.homePath()


def open_file_dialog(dialog, slot):
    """Show dialog without waiting for it, like QFileDialog::open(receiver,
    member): slot gets the chosen file, and is disconnected once the dialog
    closes, so a later use of the same dialog never reaches it."""
    dialog.fileSelected.connect(slot)

    def disconnectOnClose():
        dialog.fileSelected.disconnect(slot)
        dialog.finished.disconnect(disconnectOnClose)

    dialog.finished.connect(disconnectOnClose)
    dialog.open()


def ask_file_name(dialog):
    """Show dialog and wait for it. Returns the chosen file, or "" if the
    user cancelled."""
    if not dialog.exec():
        return ""
    files = dialog.selectedFiles()
    return files[0] if files else ""


def parent_folder(filename):
    """The canonical path of the folder holding filename, as remembered for
    the next file dialog."""
    path = QDir(filename)
    path.cdUp()
    return path.canonicalPath()


def read_text_file(parent, filename):
    """The text of a file the user picked, or None once they've been told it
    can't be read. Files that aren't UTF-8 are taken as Windows-1252, which
    is what older Windows programs save."""
    try:
        with open(filename, "rb") as f:
            data = f.read()
    except OSError as e:
        QMessageBox.critical(parent, "xkoranate", "Could not read ‘%s’: %s" % (filename, e.strerror))
        return None
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if "\0" not in text:  # UTF-16 or not text at all
            return text
    QMessageBox.critical(parent, "xkoranate",
                         "Could not read ‘%s’: save it as UTF-8 text and try again" % filename)
    return None


def brand_pixmap(widget, size=None):
    """The xkoranate icon, scaled for use as a QMessageBox.setIconPixmap()."""
    iconSize = size or widget.style().pixelMetric(QStyle.PM_MessageBoxIconSize)
    return (QPixmap(os.path.join(iconsDir(), "xkoranate.png"))
            .scaled(iconSize, iconSize, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


def message_box(parent, text, buttons, informativeText="", icon=QMessageBox.NoIcon,
                defaultButton=None, escapeButton=None, destructiveButton=None):
    """Build (but don't exec()) an "xkoranate"-branded QMessageBox. Passing
    icon=QMessageBox.NoIcon (the default) uses the brand icon in place of a
    generic system one; pass e.g. QMessageBox.Warning to get that instead.

    destructiveButton names the button (e.g. QMessageBox.Discard, or Ok when
    "Ok" means "yes, lose my data") that should read as a warning rather than
    the app's positive accent colour — so "discard my changes" never looks
    like the safe, recommended choice. Cancel/Close, if present, are recoloured
    to a neutral grey for the same reason: backing out isn't the accent action
    either."""
    box = QMessageBox(icon, "xkoranate", text, buttons, parent)
    if icon == QMessageBox.NoIcon:
        box.setIconPixmap(brand_pixmap(parent))
    if informativeText:
        box.setInformativeText(informativeText)
    if defaultButton is not None:
        box.setDefaultButton(defaultButton)
    if escapeButton is not None:
        box.setEscapeButton(escapeButton)
    box.setWindowModality(Qt.WindowModal)

    dangerBtn = box.button(destructiveButton) if destructiveButton is not None else None
    if dangerBtn is not None:
        dangerBtn.setStyleSheet(
            "QPushButton { color: %s; border-color: %s; }" % (theme.danger(), theme.danger()))

    for role in (QMessageBox.Cancel, QMessageBox.Close):
        neutralBtn = box.button(role)
        if neutralBtn is not None and neutralBtn is not dangerBtn:
            # qdarktheme fills whichever button is QMessageBox.setDefaultButton()
            # with the accent colour (its QPushButton:default rule) — override
            # background/border too, not just text colour, so a
            # defaultButton=Cancel/Close never reads as the accent action
            neutralBtn.setStyleSheet(
                "QPushButton { background: transparent; border: 1px solid %s; color: %s; }"
                % (theme.muted(), theme.muted()))

    return box


def confirm(parent, text, informativeText, accept=QMessageBox.Ok, icon=QMessageBox.NoIcon,
            destructive=False, discardText=""):
    """Ask an accept-or-Cancel question, with Cancel as the default and escape
    button. Returns whether the user chose accept; destructive styles accept
    as a warning. discardText makes accept a destructive Discard button with
    that label (macOS would call it "Don't Save")."""
    if discardText:
        accept, destructive = QMessageBox.Discard, True
    box = message_box(
        parent, text, accept | QMessageBox.Cancel,
        informativeText=informativeText, icon=icon,
        defaultButton=QMessageBox.Cancel, escapeButton=QMessageBox.Cancel,
        destructiveButton=accept if destructive else None)
    if discardText:
        box.button(accept).setText(discardText)
    return box.exec() == accept


def ask_save_changes(parent, fileName):
    """Ask whether to save the changes to fileName ("" when untitled).
    Returns QMessageBox.Save, Discard or Cancel."""
    displayFileName = "untitled" if not fileName else QFileInfo(fileName).fileName()
    warning = message_box(
        parent, "Do you want to save the changes you made to “%s”?" % displayFileName,
        QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
        informativeText="Your changes will be lost if you don’t save them.",
        destructiveButton=QMessageBox.Discard)
    return warning.exec()


def text_preview_dialog(parent, title, text):
    """Show read-only text (a schedule, odds, etc.) in its own modal dialog.
    Never reuse a results/output text widget for this — overwriting it
    leaves no way back to whatever it was showing before short of navigating
    away and back."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setWindowModality(Qt.WindowModal)
    dialog.resize(560, 420)

    preview = QPlainTextEdit(text)
    preview.setReadOnly(True)
    preview.setFont(monospace_font())

    buttons = QDialogButtonBox(QDialogButtonBox.Close)
    buttons.rejected.connect(dialog.reject)
    buttons.accepted.connect(dialog.accept)

    layout = QVBoxLayout(dialog)
    layout.addWidget(preview, 1)
    layout.addWidget(buttons)

    dialog.exec()
