from functools import partial

from .qt import *
from .utils import TaskWorker
from .. import ai
from ..ai.engine import Connection
from ..core.llmProfiles import DEFAULT_LLM_LANGUAGE


_PRESETS = {
    "DeepSeek": {"baseUrl": "https://api.deepseek.com", "model": "deepseek-flash", "keyEnv": "DEEPSEEK_API_KEY"},
    "OpenAI (GPT)": {"baseUrl": "https://api.openai.com/v1", "model": "gpt-5.4-mini", "keyEnv": "OPENAI_API_KEY"},
    "Claude": {"baseUrl": "https://api.anthropic.com/v1", "model": "claude-haiku-5-5", "keyEnv": "ANTHROPIC_API_KEY"},
    "OpenRouter": {"baseUrl": "https://openrouter.ai/api/v1", "model": "anthropic/claude-haiku-4.5",
                   "keyEnv": "OPENROUTER_API_KEY"},
    "Ollama": {"baseUrl": "http://127.0.0.1:11434/v1", "model": "", "keyEnv": ""},
    "Custom": {"baseUrl": "", "model": "", "keyEnv": ""},
}


class LlmProfilesDialog(QDialog):
    """Manage the shared catalog of named API profiles."""

    def __init__(self, profiles: dict, selected: str, parent=None):
        """Copy saved profiles so Cancel discards edits."""
        super().__init__(parent)
        self.setWindowTitle("LLM Profiles")
        self.setMinimumWidth(510)
        self.profiles = {name: profile.copy() for name, profile in profiles.items()}
        self._testedConnection = None

        self.profileCombo = QComboBox()
        self.profileCombo.currentIndexChanged.connect(self._loadProfile)
        addButton = QPushButton("➕ Add Profile")
        menu = QMenu(addButton)
        for preset in _PRESETS:
            action = menu.addAction(preset)
            action.triggered.connect(partial(self._addProfile, preset))

        addButton.setMenu(menu)
        self.removeButton = QPushButton("🗑️ Remove")
        self.removeButton.clicked.connect(self._removeProfile)

        profileRow = QHBoxLayout()
        profileRow.addWidget(self.profileCombo, 1)
        profileRow.addWidget(addButton)
        profileRow.addWidget(self.removeButton)

        layout = QFormLayout(self)
        layout.setRowWrapPolicy(QFormLayout.WrapLongRows)
        layout.addRow("Profile", profileRow)
        self.fields = {}
        for key, label, placeholder in (
            ("baseUrl", "Base URL", "https://openrouter.ai/api/v1"),
            ("model", "Model ID", "provider/model-name"),
            ("keyEnv", "API key environment variable", "OPENROUTER_API_KEY"),
            ("language", "Response language", DEFAULT_LLM_LANGUAGE),
        ):
            field = QLineEdit()
            field.setPlaceholderText(placeholder)
            field.textChanged.connect(partial(self._updateField, key))
            self.fields[key] = field
            layout.addRow(label, field)

        helpText = QLabel(
            'Changes to profiles apply to all workspaces. '
            'Find model IDs in the '
            '<a href="https://developers.openai.com/api/docs/models">OpenAI</a>, '
            '<a href="https://platform.claude.com/docs/en/models/overview">Claude</a>, '
            '<a href="https://api-docs.deepseek.com/">DeepSeek</a>, or '
            '<a href="https://openrouter.ai/models">OpenRouter</a> catalog. '
            'For local Ollama, use the model name from <code>ollama list</code>. '
            'On Windows, use Edit environment variables for your account to set the key, '
            'then restart Rig Builder. Enter the variable name here. '
            'Leave it blank for endpoints without authentication.'
        )
        helpText.setOpenExternalLinks(True)
        helpText.setWordWrap(True)
        layout.addRow(helpText)

        self.testButton = QPushButton("🔌 Test Connection")
        self.testButton.setAutoDefault(False)
        self.testButton.clicked.connect(self._test)
        self.statusLabel = QLabel()
        self.statusLabel.setWordWrap(True)
        self.statusLabel.setTextFormat(Qt.PlainText)
        layout.addRow(self.testButton, self.statusLabel)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("💾 Save")
        buttons.button(QDialogButtonBox.Cancel).setText("❌ Cancel")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self._refreshProfiles(selected)

    def selectedProfile(self) -> str:
        """Return the name of the profile being edited."""
        return self.profileCombo.currentText()

    def _refreshProfiles(self, selected: str):
        """Rebuild the profile selector and keep the requested selection."""
        with QSignalBlocker(self.profileCombo):
            self.profileCombo.clear()
            self.profileCombo.addItems(list(self.profiles))
            self.profileCombo.setCurrentIndex(max(0, self.profileCombo.findText(selected)))

        self._loadProfile()

    def _loadProfile(self):
        """Show the selected profile's fields."""
        profile = self.profiles.get(self.selectedProfile())
        for key, field in self.fields.items():
            with QSignalBlocker(field):
                field.setText(profile.get(key, "") if profile else "")
                field.setEnabled(profile is not None)

        self.removeButton.setEnabled(profile is not None)
        self.testButton.setEnabled(profile is not None and self._testedConnection is None)
        self.statusLabel.clear()

    def _addProfile(self, preset: str):
        """Create an editable profile from a template."""
        name, accepted = QInputDialog.getText(self, "Add LLM Profile", "Profile name", text=preset)
        name = name.strip()
        if not accepted or not name:
            return

        if name in self.profiles:
            QMessageBox.warning(self, "LLM Profiles", "A profile with this name already exists.")
            return

        self.profiles[name] = {**_PRESETS[preset], "language": DEFAULT_LLM_LANGUAGE}
        self._refreshProfiles(name)

    def _removeProfile(self):
        """Remove the selected profile from the pending configuration."""
        del self.profiles[self.selectedProfile()]
        self._refreshProfiles("")

    def _updateField(self, key: str, value: str):
        """Record an edited field and clear any previous test result."""
        self.profiles[self.selectedProfile()][key] = value.strip()
        self.statusLabel.clear()

    def _test(self):
        """Test the current values using a short prompt in the background."""
        self._testedConnection = Connection.fromProfile(self.profiles[self.selectedProfile()])
        self.testButton.setEnabled(False)
        self.statusLabel.setText("Testing connection...")
        worker = TaskWorker(self._testedConnection.test)
        worker.succeeded.connect(self._onTestResult)
        worker.failed.connect(self._onTestResult)
        worker.launch()

    def _onTestResult(self, result: str | Exception):
        """Show the result only if the selected profile still matches the test."""
        profile = self.profiles.get(self.selectedProfile())
        if profile and Connection.fromProfile(profile) == self._testedConnection:
            self.statusLabel.setText(ai.errorMessage(result) if isinstance(result, Exception) else result)

        self._testedConnection = None
        self.testButton.setEnabled(profile is not None)
