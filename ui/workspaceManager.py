from __future__ import annotations
import os
from functools import partial
from typing import Optional, Union

from .qt import *
from .llmProfiles import LlmProfilesDialog
from ..core.llmProfiles import loadLlmProfiles, saveLlmProfiles, saveWorkspaceProfile
from ..core.settings import settings
from ..core import workspace
from ..core.workspace import Workspace
from ..core.utils import replaceSpecialChars
from ..core.connectionManager import connectionManager
from .hostExecutor import hostExecutor

_workspaceCache = {}

def getWorkspace(name: str) -> Workspace:
    """Retrieve workspace from cache or load it."""
    if name in _workspaceCache:
        return _workspaceCache[name]

    ws = Workspace.load(name)
    _workspaceCache[name] = ws
    return ws

class WorkspaceManagerDialog(QDialog):
    """Dialog for listing, creating, and removing workspaces."""
    workspaceSwitchRequested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Workspace Manager")
        self.setMinimumSize(760, 500)
        
        self._blockSettingsSignals = False

        # 1. Left Panel (Workspace List)
        self.listWidget = QListWidget()

        self.newBtn = QPushButton("➕")
        self.newBtn.setAutoDefault(False)
        self.newBtn.clicked.connect(self._onNew)

        self.removeBtn = QPushButton("❌")
        self.removeBtn.setAutoDefault(False)
        self.removeBtn.clicked.connect(self._onRemove)

        self.openBtn = QPushButton("📁")
        self.openBtn.setAutoDefault(False)
        self.openBtn.clicked.connect(self._onOpenFolder)

        btnLayout = QHBoxLayout()
        btnLayout.addWidget(self.newBtn)
        btnLayout.addWidget(self.removeBtn)
        btnLayout.addWidget(self.openBtn)

        listPanel = QWidget()
        listLayout = QVBoxLayout(listPanel)
        listLayout.setContentsMargins(0, 0, 0, 0)
        listLayout.addWidget(QLabel("Available Workspaces:"))
        listLayout.addWidget(self.listWidget)
        listLayout.addLayout(btnLayout)

        # 2. Right Panel (Settings)
        self.settingsGroup = QGroupBox("Workspace Settings")
        self.settingsGroup.setEnabled(False)
        self.settingsLayout = QFormLayout(self.settingsGroup)
        self.settingsLayout.setRowWrapPolicy(QFormLayout.WrapLongRows)

        self.modulesPathEdit = QLineEdit()
        self.modulesPathEdit.setPlaceholderText("Path to modules folder...")
        self.modulesPathEdit.editingFinished.connect(partial(self._onLineEditChanged, "modulesPath", self.modulesPathEdit))
        
        modulesPathLayout = QHBoxLayout()
        modulesPathLayout.addWidget(self.modulesPathEdit)

        self.modulesPathBrowseBtn = QPushButton("...")
        self.modulesPathBrowseBtn.setAutoDefault(False)
        self.modulesPathBrowseBtn.clicked.connect(self._onBrowseModulesPath)

        modulesPathLayout.addWidget(self.modulesPathBrowseBtn)
        self.settingsLayout.addRow("Modules Path:", modulesPathLayout)

        self.moduleDependenciesList = QListWidget()
        self.moduleDependenciesList.setMaximumHeight(100)

        dependencyButtonsLayout = QHBoxLayout()
        for text, tooltip, callback in (
            ("➕", "Add dependency folder", self._onAddDependencyPath),
            ("❌", "Remove selected dependency folder", self._onRemoveDependencyPath),
            ("⬆️", "Move selected folder up in priority", partial(self._moveDependencyPath, -1)),
            ("⬇️", "Move selected folder down in priority", partial(self._moveDependencyPath, 1)),
        ):
            button = QPushButton(text)
            button.setAutoDefault(False)
            button.setToolTip(tooltip)
            button.clicked.connect(callback)
            dependencyButtonsLayout.addWidget(button)

        dependencyPathsLayout = QVBoxLayout()
        dependencyPathsLayout.addWidget(self.moduleDependenciesList)
        dependencyPathsLayout.addLayout(dependencyButtonsLayout)
        self.settingsLayout.addRow("Module Dependencies:", dependencyPathsLayout)

        self.scriptsPathEdit = QLineEdit()
        self.scriptsPathEdit.setPlaceholderText("Path to scripts folder...")
        self.scriptsPathEdit.editingFinished.connect(partial(self._onLineEditChanged, "scriptsPath", self.scriptsPathEdit))

        scriptsPathLayout = QHBoxLayout()
        scriptsPathLayout.addWidget(self.scriptsPathEdit)

        self.scriptsPathBrowseBtn = QPushButton("...")
        self.scriptsPathBrowseBtn.setAutoDefault(False)
        self.scriptsPathBrowseBtn.clicked.connect(self._onBrowseScriptsPath)

        scriptsPathLayout.addWidget(self.scriptsPathBrowseBtn)
        self.settingsLayout.addRow("Scripts Path:", scriptsPathLayout)

        self.vscodeEdit = QLineEdit()
        self.vscodeEdit.editingFinished.connect(partial(self._onLineEditChanged, "vscode", self.vscodeEdit))
        self.settingsLayout.addRow("VSCode Command:", self.vscodeEdit)

        self.trackHistoryCheck = QCheckBox()
        self.trackHistoryCheck.toggled.connect(partial(self._onSettingChanged, "trackHistory"))
        self.settingsLayout.addRow("Track History", self.trackHistoryCheck)

        self.persistContextCheck = QCheckBox()
        self.persistContextCheck.setToolTip("Keep variables between executions for interactive debugging.")
        self.persistContextCheck.toggled.connect(partial(self._onSettingChanged, "persistContext"))
        self.settingsLayout.addRow("Persist Context", self.persistContextCheck)

        self.llmProfileCombo = QComboBox()
        self.llmProfileCombo.currentIndexChanged.connect(self._onLlmProfileChanged)
        self.llmProfilesButton = QPushButton("Manage LLM Profiles...")
        self.llmProfilesButton.setToolTip("Edit LLM profiles shared by all workspaces")
        self.llmProfilesButton.clicked.connect(self._onEditLlmProfiles)
        llmProfileRow = QHBoxLayout()
        llmProfileRow.addWidget(self.llmProfileCombo, 1)
        llmProfileRow.addWidget(self.llmProfilesButton)
        self.settingsLayout.addRow("Active LLM Profile", llmProfileRow)

        self.autoSaveIntervalSpin = QSpinBox()
        self.autoSaveIntervalSpin.setRange(1, 60)
        self.autoSaveIntervalSpin.setSuffix(" min")
        self.autoSaveIntervalSpin.valueChanged.connect(partial(self._onSettingChanged, "autoSaveInterval"))
        self.settingsLayout.addRow("Auto-save Interval:", self.autoSaveIntervalSpin)

        # 3. Main Layout
        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.addWidget(listPanel)
        self.splitter.addWidget(self.settingsGroup)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 2)
        
        layout = QVBoxLayout(self)
        layout.addWidget(self.splitter)
        
        self.listWidget.itemSelectionChanged.connect(self._onSelectionChanged)
        self.refresh()

    def _onSelectionChanged(self):
        ws = self.selectedWorkspace()
        self.removeBtn.setEnabled(ws is not None and ws.name != "default")

        if not ws:
            self.settingsGroup.setEnabled(False)
            self.settingsGroup.setTitle("Workspace Settings")
            return

        self.settingsGroup.setEnabled(True)
        self.settingsGroup.setTitle(f"Settings: {ws.name}")

        self._blockSettingsSignals = True
        self.modulesPathEdit.setText(ws.settings.modulesPath)
        self._setDependencyPaths(ws.settings.moduleDependenciesPaths)
        self.scriptsPathEdit.setText(ws.settings.scriptsPath)
        self.vscodeEdit.setText(ws.settings.vscode)
        self.trackHistoryCheck.setChecked(ws.settings.trackHistory)
        self.persistContextCheck.setChecked(ws.settings.persistContext)
        self._refreshLlmProfileChoices(ws)
        self.autoSaveIntervalSpin.setValue(ws.settings.autoSaveInterval)
        self._blockSettingsSignals = False

    def _refreshLlmProfileChoices(self, ws: Workspace):
        """Load the shared choices and show this workspace's selection."""
        try:
            profiles = loadLlmProfiles()
        except (OSError, ValueError):
            profiles = {}

        with QSignalBlocker(self.llmProfileCombo):
            self.llmProfileCombo.clear()
            self.llmProfileCombo.addItem("Off", "")
            for name in profiles:
                self.llmProfileCombo.addItem(name, name)

            self.llmProfileCombo.setCurrentIndex(max(0, self.llmProfileCombo.findData(ws.settings.llmProfile)))

    def _setLlmProfile(self, ws: Workspace, name: str):
        """Save a workspace's choice and update the running workspace if applicable."""
        if name == ws.settings.llmProfile:
            return

        saveWorkspaceProfile(os.path.join(ws.folderPath(), "settings.json"), ws.settings.toDict(), name)
        ws.settings.llmProfile = name
        if ws.folderPath() == settings.workspacePath:
            settings.llmProfile = name

    def _onLlmProfileChanged(self):
        """Apply the selection to the workspace shown in the manager."""
        ws = self.selectedWorkspace()
        try:
            self._setLlmProfile(ws, self.llmProfileCombo.currentData())
        except OSError:
            QMessageBox.warning(self, "LLM Profiles", f"Could not save the active LLM profile for {ws.name}.")
            self._refreshLlmProfileChoices(ws)

    def _onEditLlmProfiles(self):
        """Edit shared profile definitions without changing valid workspace selections."""
        ws = self.selectedWorkspace()
        try:
            profiles = loadLlmProfiles()
        except (OSError, ValueError):
            QMessageBox.warning(self, "LLM Profiles", "Could not read the shared LLM profiles.")
            return

        dialog = LlmProfilesDialog(profiles, ws.settings.llmProfile, parent=self)
        if dialog.exec() != QDialog.Accepted or dialog.profiles == profiles:
            return

        try:
            saveLlmProfiles(dialog.profiles)
        except OSError:
            QMessageBox.warning(self, "LLM Profiles", "Could not save the shared LLM profiles.")
            return

        removed = profiles.keys() - dialog.profiles.keys()
        for cachedWs in _workspaceCache.values():
            if cachedWs.settings.llmProfile in removed:
                try:
                    self._setLlmProfile(cachedWs, "")
                except OSError:
                    QMessageBox.warning(self, "LLM Profiles", f"Could not clear the old LLM profile selection for {cachedWs.name}.")

        self._refreshLlmProfileChoices(ws)

    def _onSettingChanged(self, key, value):
        """Save a workspace setting and apply it if the workspace is active."""
        if self._blockSettingsSignals:
            return

        ws = self.selectedWorkspace()
        if not ws:
            return

        if getattr(ws.settings, key) == value:
            return

        setattr(ws.settings, key, value)
        if ws.folderPath() == settings.workspacePath:
            setattr(settings, key, value)
            if key == "persistContext":
                hostExecutor.resetContext()

        ws.save()

    def _onLineEditChanged(self, key, edit):
        ws = self.selectedWorkspace()
        value = edit.text().strip()
        if key == "modulesPath" and (not value or not os.path.exists(value)):
            value = os.path.join(ws.folderPath(), "modules")
            edit.setText(value)

        if key == "scriptsPath" and (not value or not os.path.exists(value)):
            value = os.path.join(ws.folderPath(), "scripts")
            edit.setText(value)

        self._onSettingChanged(key, value)

    def _onComboChanged(self, key, combo, _idx):
        self._onSettingChanged(key, combo.currentData())

    def _onBrowseModulesPath(self):
        ws = self.selectedWorkspace()
        if not ws:
            return

        startDir = self.modulesPathEdit.text() or ws.folderPath()
        path = QFileDialog.getExistingDirectory(self, "Select Modules Directory", startDir)
        if path:
            self.modulesPathEdit.setText(path)
            self._onSettingChanged("modulesPath", path)

    def _setDependencyPaths(self, paths):
        self.moduleDependenciesList.clear()
        self.moduleDependenciesList.addItems(paths)

    def _onAddDependencyPath(self):
        ws = self.selectedWorkspace()
        if not ws:
            return

        paths = list(ws.settings.moduleDependenciesPaths)
        startDir = paths[-1] if paths else ws.folderPath()
        path = QFileDialog.getExistingDirectory(self, "Select Module Dependency Directory", startDir)
        if path:
            path = os.path.normpath(path)
            if path not in paths:
                paths.append(path)
                self._onSettingChanged("moduleDependenciesPaths", paths)
                self._setDependencyPaths(paths)
                self.moduleDependenciesList.setCurrentRow(len(paths) - 1)

    def _onRemoveDependencyPath(self):
        ws = self.selectedWorkspace()
        row = self.moduleDependenciesList.currentRow()
        if not ws or row < 0:
            return

        paths = list(ws.settings.moduleDependenciesPaths)
        paths.pop(row)
        self._onSettingChanged("moduleDependenciesPaths", paths)
        self._setDependencyPaths(paths)
        if paths:
            self.moduleDependenciesList.setCurrentRow(min(row, len(paths) - 1))

    def _moveDependencyPath(self, offset):
        ws = self.selectedWorkspace()
        row = self.moduleDependenciesList.currentRow()
        targetRow = row + offset
        if not ws or row < 0 or targetRow < 0 or targetRow >= self.moduleDependenciesList.count():
            return

        paths = list(ws.settings.moduleDependenciesPaths)
        paths[row], paths[targetRow] = paths[targetRow], paths[row]
        self._onSettingChanged("moduleDependenciesPaths", paths)
        self._setDependencyPaths(paths)
        self.moduleDependenciesList.setCurrentRow(targetRow)

    def _onBrowseScriptsPath(self):
        ws = self.selectedWorkspace()
        if not ws:
            return

        startDir = self.scriptsPathEdit.text() or ws.folderPath()
        path = QFileDialog.getExistingDirectory(self, "Select Scripts Directory", startDir)
        if path:
            self.scriptsPathEdit.setText(path)
            self._onSettingChanged("scriptsPath", path)

    def refresh(self):
        self.listWidget.clear()

        for wsName in Workspace.list():
            ws = getWorkspace(wsName)
            item = QListWidgetItem(f"💼 {wsName}")
            item.setData(Qt.UserRole, ws)
            self.listWidget.addItem(item)

            if ws.folderPath() == settings.workspacePath:
                self.listWidget.setCurrentItem(item)

    def selectedWorkspace(self) -> Optional[Workspace]:
        item = self.listWidget.currentItem()
        if item:
            return item.data(Qt.UserRole)

    def _onNew(self):
        name, ok = QInputDialog.getText(self, "New Workspace", "Workspace Name:")
        if not ok or not name:
            return

        name = replaceSpecialChars(name.strip())
        if not name:
            QMessageBox.warning(self, "Workspace Manager", "Workspace name cannot be empty.")
            return

        if Workspace.exists(name):
            QMessageBox.warning(self, "Workspace Manager", f"Workspace '{name}' already exists.")
            return

        ws = Workspace(name)        
        ws.save()
        self.refresh()

    def _onRemove(self):
        ws = self.selectedWorkspace()
        if not ws:
            return

        res = QMessageBox.question(self, "Workspace Manager", 
                                   f"Are you sure you want to remove workspace '{ws.name}'?",
                                   QMessageBox.Yes | QMessageBox.No)
        if res != QMessageBox.Yes:
            return

        # Switch to default if we're deleting the active workspace
        if ws.folderPath() == settings.workspacePath:
            self.workspaceSwitchRequested.emit("default")

        if ws.delete():
            _workspaceCache.pop(ws.name, None)
            self.refresh()

    def _onOpenFolder(self):
        ws = self.selectedWorkspace()
        if ws:
            os.startfile(ws.folderPath())

class WorkspaceWidget(QWidget):
    """UI Widget for workspace selection and management."""
    workspaceChanged = Signal(object) # Workspace
    aboutToChangeWorkspace = Signal()
    updateRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self._currentWorkspace = None

        self.combo = QComboBox()
        self.combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.combo.currentIndexChanged.connect(self._onComboChanged)

        self.manageBtn = QPushButton("⚙️")
        self.manageBtn.setToolTip("Manage Workspaces")
        self.manageBtn.clicked.connect(self._onManage)

        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        layout.addWidget(self.combo)
        layout.addWidget(self.manageBtn)
        self.setLayout(layout)
        self.refreshWorkspaces()

    def currentWorkspace(self) -> Optional[Workspace]:
        """Get current workspace."""
        return self._currentWorkspace

    def refreshWorkspaces(self):
        """Update the combo box from workspace list."""
        self.combo.blockSignals(True)
        self.combo.clear()

        for i, wsName in enumerate(Workspace.list()):
            ws = getWorkspace(wsName)
            self.combo.addItem(f"💼 {wsName}", ws)
            if ws.folderPath() == settings.workspacePath:
                self.combo.setCurrentIndex(i)
                
        self.combo.blockSignals(False)

    def switchWorkspace(self, name: str):
        """Switch to workspace."""
        self.aboutToChangeWorkspace.emit()

        ws = getWorkspace(name)
        ws.activate()
        self._currentWorkspace = ws

        self.workspaceChanged.emit(ws)

    def _onComboChanged(self, index: int):
        ws = self.combo.itemData(index)
        self.switchWorkspace(ws.name)

    def _onManage(self):
        dialog = WorkspaceManagerDialog(parent=self)
        dialog.workspaceSwitchRequested.connect(self.switchWorkspace)
        dialog.exec()

        self.refreshWorkspaces()
        self.updateRequested.emit()
