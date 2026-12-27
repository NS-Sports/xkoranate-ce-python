import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QGridLayout, QLabel, QMessageBox,
                               QPlainTextEdit, QSpinBox, QWidget)

from ..ui.dialogs import (ask_file_name, ask_save_changes, open_file_dialog, parent_folder,
                          read_text_file, resolved_search_path)
from ..ui.fonts import monospace_font
from ..variant import toString
from .decider import parseMatchLine
from .pointsrow import pointsRowLayout
from .sortcriteriawidget import XkorSortCriteriaWidget
from .table import XkorTable
from .tablecolumn import standingsColumns
from .tablematch import XkorTableMatch


class XkorTableGenerator(QWidget):
    fileChanged = Signal(str)  # loaded a new file
    fileEdited = Signal(bool)  # changed the current file
    resultImportDirectoryChanged = Signal(str)
    tableDirectoryChanged = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)

        self.t = XkorTable()
        self.matchesList = []
        self.teamsList = []
        self.currentFileName = ""
        self.fileModified = False
        self.matchesModified = False

        self.dialog = QFileDialog(self, "Save table file", resolved_search_path("tables"),
                                  "XML files (*.xml)")
        self.dialog.setWindowModality(Qt.WindowModal)
        self.dialog.setDefaultSuffix("xml")

        self.importDialog = QFileDialog(self, "Import results file",
                                        resolved_search_path("resultsImport"), "Text files (*.txt)")
        self.importDialog.setWindowModality(Qt.WindowModal)
        self.importDialog.setAcceptMode(QFileDialog.AcceptOpen)

        self.pointsForWin = QSpinBox()
        self.pointsForDraw = QSpinBox()
        self.pointsForLoss = QSpinBox()
        self.pointsForOTWin = QSpinBox()
        self.pointsForSOWin = QSpinBox()
        self.pointsForOTLoss = QSpinBox()
        self.pointsForSOLoss = QSpinBox()
        for spin in (self.pointsForWin, self.pointsForDraw, self.pointsForLoss, self.pointsForOTWin,
                     self.pointsForSOWin, self.pointsForOTLoss, self.pointsForSOLoss):
            spin.valueChanged.connect(lambda: self.setFileModified())

        # each OT/SO box follows the plain win or loss box until the user sets
        # it themselves; only then does it become an override that's saved to
        # the file. So a league that just changes "points for win" to 2 gets
        # 2-point OT wins, not the stale 3 it was last showing.
        self.otPointsRows = [
            (self.pointsForOTWin, self.pointsForWin, "OTWin"),
            (self.pointsForSOWin, self.pointsForWin, "SOWin"),
            (self.pointsForOTLoss, self.pointsForLoss, "OTLoss"),
            (self.pointsForSOLoss, self.pointsForLoss, "SOLoss"),
        ]
        self.linkedOTPoints = set(spin for spin, _, _ in self.otPointsRows)
        self.syncingOTPoints = False
        for spin, base, _ in self.otPointsRows:
            spin.setToolTip("Follows the matching win/loss value until you "
                            "change it here.")
            spin.valueChanged.connect(
                lambda _value, spin=spin: self.unlinkOTPoints(spin))
            base.valueChanged.connect(self.syncLinkedOTPoints)

        self.columnWidth = QSpinBox()
        self.columnWidth.valueChanged.connect(lambda: self.setFileModified())

        self.scw = XkorSortCriteriaWidget()
        self.scw.listChanged.connect(lambda: self.setFileModified())

        self.showDraws = QCheckBox("Draws")
        self.showDraws.stateChanged.connect(lambda: self.setFileModified())
        self.showOvertime = QCheckBox("OT/SO breakdown")
        self.showOvertime.setToolTip("Adds OTW, SOW, OTL and SOL columns, "
                                     "splitting wins and losses by how they "
                                     "were decided.")
        self.showOvertime.stateChanged.connect(lambda: self.setFileModified())
        self.showResultsGrid = QCheckBox("Results grid")
        self.showResultsGrid.stateChanged.connect(lambda: self.setFileModified())
        # each box and the XkorTable property it shows
        self.showColumns = ((self.showDraws, "ShowDraws"), (self.showOvertime, "ShowOvertime"),
                            (self.showResultsGrid, "ShowResultsGrid"))

        self.goalName = QComboBox()
        self.goalName.addItem("Goals (G)", "G")
        self.goalName.addItem("Korfs (K)", "K")
        self.goalName.addItem("Points (P)", "P")
        self.goalName.addItem("Runs (R)", "R")
        # the themed QComboBox stylesheet's sizeHint() leaves no headroom past
        # the widest item's text width, so its right edge clips against the
        # dropdown arrow — force a little breathing room instead
        self.goalName.setMinimumContentsLength(10)
        self.goalName.currentIndexChanged.connect(lambda: self.setFileModified())

        self.matches = QPlainTextEdit()
        self.matches.textChanged.connect(lambda: self.setFileModified())
        self.matches.textChanged.connect(self.setMatchesModified)

        self.table = QPlainTextEdit()
        self.table.setFont(monospace_font())
        self.table.setReadOnly(True)

        pointsLayout = pointsRowLayout(self.pointsForWin, self.pointsForDraw, self.pointsForLoss)

        otPointsLayout = QGridLayout()
        otPointsLayout.addWidget(self.pointsForOTWin, 0, 0)
        otPointsLayout.addWidget(QLabel("OT loss:"), 0, 1)
        otPointsLayout.addWidget(self.pointsForOTLoss, 0, 2)
        otPointsLayout.setContentsMargins(0, 0, 0, 0)

        soPointsLayout = QGridLayout()
        soPointsLayout.addWidget(self.pointsForSOWin, 0, 0)
        soPointsLayout.addWidget(QLabel("SO loss:"), 0, 1)
        soPointsLayout.addWidget(self.pointsForSOLoss, 0, 2)
        soPointsLayout.setContentsMargins(0, 0, 0, 0)

        form = QFormLayout()
        form.addRow("Table sort rules:", self.scw)
        form.addRow("Points for win:", pointsLayout)
        form.addRow("Points for OT win:", otPointsLayout)
        form.addRow("Points for SO win:", soPointsLayout)
        form.addRow("Show columns:", self.showDraws)
        form.addRow("", self.showOvertime)
        form.addRow("", self.showResultsGrid)
        form.addRow("Goals are called:", self.goalName)
        form.addRow("Column width:", self.columnWidth)

        matchResultsLabel = QLabel("Match results:")

        layout = QGridLayout(self)
        layout.addWidget(matchResultsLabel, 0, 0, Qt.AlignTop)
        layout.addWidget(self.matches, 0, 1)
        layout.addLayout(form, 0, 2)
        layout.addWidget(self.table, 1, 0, 1, 3)  # rowspan = 3

        self.setFileModified(False)
        self.reset()

    def closeEvent(self, event):
        if self.okayToLoad():
            QWidget.closeEvent(self, event)
        else:
            event.ignore()

    def generateMatches(self):
        self.matchesList = []
        self.teamsList = []

        text = self.matches.toPlainText()

        for line in text.split("\n"):
            parsed = parseMatchLine(line)
            if parsed is not None:  # if we matched
                homeTeam, awayTeam, homeScore, awayScore, decider = parsed
                self.matchesList.append(
                    XkorTableMatch(homeTeam, awayTeam, homeScore, awayScore, decider))
                if homeTeam not in self.teamsList:
                    self.teamsList.append(homeTeam)
                if awayTeam not in self.teamsList:
                    self.teamsList.append(awayTeam)

    def generateTable(self):
        self.updateTable()
        self.t.generate()
        self.table.setPlainText(self.t.toText())
        self.matchesModified = False

    def generateTableColumns(self):
        nameWidth = 20
        for i in self.teamsList:
            if len(i) > nameWidth:
                nameWidth = len(i)
        teams = len(self.teamsList)
        # C++: int positionWidth = log10(teams) + 1; log10(0) is undefined
        # behaviour there — guard against it here
        positionWidth = int(math.log10(teams) + 1) if teams > 0 else 1
        goal = toString(self.goalName.itemData(self.goalName.currentIndex()))
        headings = {"played": "Pld", "wins": "W", "draws": "D", "losses": "L",
                    "otWins": "OTW", "soWins": "SOW", "otLosses": "OTL", "soLosses": "SOL",
                    "goalsFor": goal + "F", "goalsAgainst": goal + "A", "goalAverage": "Avg",
                    "goalDifference": goal + "D", "winPercent": "Win %", "winPercentPure": "Win %",
                    "winPercentNFL": "Win %", "points": "Pts"}

        return standingsColumns(
            self.scw.sortCriteria(), headings.get, "", nameWidth, positionWidth,
            self.columnWidth.value(), draws=self.showDraws.checkState() == Qt.Checked,
            overtime=self.showOvertime.checkState() == Qt.Checked,
            gridWidth=teams * 5 if self.showResultsGrid.checkState() == Qt.Checked else None)

    def importResults(self, filename=None):
        if filename is None:
            self.importDialog.setDirectory(resolved_search_path("resultsImport"))
            open_file_dialog(self.importDialog, self.importResults)
            return

        text = read_text_file(self, filename)
        if text is None:
            return
        self.matches.appendPlainText(text)
        self.generateTable()

        self.resultImportDirectoryChanged.emit(parent_folder(filename))

    def okayToLoad(self):
        """Whether the current file may be replaced: it's unmodified, or the
        user discarded the changes, or saved them. A cancelled or failed
        save counts as Cancel."""
        if self.fileModified:
            r = self.showUnsavedDialog()
            if r == QMessageBox.Save:
                return self.saveFile()
            if r == QMessageBox.Cancel:
                return False
        return True

    def openFile(self, filename=None):
        if filename is None:
            if self.okayToLoad():
                self.dialog.setAcceptMode(QFileDialog.AcceptOpen)
                self.dialog.setDirectory(resolved_search_path("tables"))
                open_file_dialog(self.dialog, self.openFile)
            return

        from ..xml.xmltablereader import XkorXmlTableReader
        r = XkorXmlTableReader(filename)
        if r.hasError():
            QMessageBox.critical(self, "xkoranate", r.error())
        else:
            self.t = r.table()

            self.matches.setPlainText(r.matches())
            self.pointsForWin.setValue(self.t.getPointsForWin())
            self.pointsForDraw.setValue(self.t.getPointsForDraw())
            self.pointsForLoss.setValue(self.t.getPointsForLoss())
            self.setOTPointsFromTable()
            self.columnWidth.setValue(self.t.getColumnWidth())
            self.scw.setSortCriteria(self.t.getSortCriteria())
            for box, name in self.showColumns:
                box.setCheckState(Qt.Checked if getattr(self.t, "get" + name)() else Qt.Unchecked)
            self.goalName.setCurrentIndex(
                self.goalName.findData(self.t.getGoalName()))

            self.generateTable()

            self.currentFileName = filename
            self.fileChanged.emit(filename)
            self.setFileModified(False)

            self.tableDirectoryChanged.emit(parent_folder(filename))

    def reset(self):
        if self.okayToLoad():
            self.t = XkorTable()
            self.matches.setPlainText("")
            self.pointsForWin.setValue(3)
            self.pointsForDraw.setValue(1)
            self.pointsForLoss.setValue(0)
            self.setOTPointsFromTable()  # a new table overrides nothing
            self.columnWidth.setValue(2)
            self.scw.setSortCriteria(self.scw.defaultSortCriteria())
            self.showDraws.setCheckState(Qt.Checked)
            self.showOvertime.setCheckState(Qt.Unchecked)
            self.showResultsGrid.setCheckState(Qt.Unchecked)
            self.goalName.setCurrentIndex(self.goalName.findData("G"))

            self.table.setPlainText("")

            self.matchesList = []
            self.teamsList = []
            self.matchesModified = False

            self.currentFileName = ""
            self.fileChanged.emit("")
            self.setFileModified(False)

    def saveFile(self, filename=""):
        """Save to filename, else to the current file, else ask where.
        Returns whether the file was saved."""
        if not filename:  # if no filename was specified
            if not self.currentFileName:  # still "Untitled"?
                return self.saveFileAs()
            filename = self.currentFileName

        self.updateTable()
        from ..xml.xmltablewriter import XkorXmlTableWriter
        try:
            XkorXmlTableWriter(filename, self.t)
        except OSError as e:
            QMessageBox.critical(self, "xkoranate", str(e))
            return False

        self.currentFileName = filename
        self.fileChanged.emit(filename)
        self.setFileModified(False)

        self.tableDirectoryChanged.emit(parent_folder(filename))
        return True

    def saveFileAs(self):
        """Ask where to save, then save there. Returns whether the file was
        saved: False if the user cancelled."""
        self.dialog.setAcceptMode(QFileDialog.AcceptSave)
        self.dialog.setDirectory(resolved_search_path("tables"))
        filename = ask_file_name(self.dialog)
        return bool(filename) and self.saveFile(filename)

    def setFileModified(self, isEdited=True):
        self.fileModified = isEdited
        self.fileEdited.emit(isEdited)

    def setMatchesModified(self):
        self.matchesModified = True

    def setOTPointsFromTable(self):
        """Load the OT/SO spin boxes from self.t, re-linking the ones it
        leaves unset so they resume following the win/loss boxes."""
        self.syncingOTPoints = True
        try:
            for spin, base, name in self.otPointsRows:
                value = getattr(self.t, "getRawPointsFor" + name)()
                if value is None:
                    self.linkedOTPoints.add(spin)
                    spin.setValue(base.value())
                else:
                    self.linkedOTPoints.discard(spin)
                    spin.setValue(value)
        finally:
            self.syncingOTPoints = False

    def showUnsavedDialog(self):
        return ask_save_changes(self, self.currentFileName)

    def syncLinkedOTPoints(self):
        """Pull every still-linked OT/SO box up to its win/loss box's value."""
        self.syncingOTPoints = True
        try:
            for spin, base, _ in self.otPointsRows:
                if spin in self.linkedOTPoints:
                    spin.setValue(base.value())
        finally:
            self.syncingOTPoints = False

    def unlinkOTPoints(self, spin):
        # only a change the user made counts as an override; the ones we make
        # ourselves while syncing or loading a file don't
        if not self.syncingOTPoints:
            self.linkedOTPoints.discard(spin)

    def updateTable(self):
        if self.matchesModified:
            self.generateMatches()
        self.t.setColumns(self.generateTableColumns())
        self.t.setMatches(self.matchesList)
        self.t.setPointsForWin(self.pointsForWin.value())
        self.t.setPointsForDraw(self.pointsForDraw.value())
        self.t.setPointsForLoss(self.pointsForLoss.value())
        for spin, _, name in self.otPointsRows:
            # a still-linked box isn't an override, so it goes back as None
            getattr(self.t, "setPointsFor" + name)(
                None if spin in self.linkedOTPoints else spin.value())
        self.t.setSortCriteria(self.scw.sortCriteria())
        self.t.setColumnWidth(self.columnWidth.value())
        self.t.setGoalName(toString(
            self.goalName.itemData(self.goalName.currentIndex())))
        for box, name in self.showColumns:
            getattr(self.t, "set" + name)(box.checkState() == Qt.Checked)
