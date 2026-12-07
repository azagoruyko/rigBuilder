import os

from .settings import RIG_BUILDER_USER_PATH
from .utils import loadJson, saveJson


LLM_PROFILES_PATH = os.path.join(RIG_BUILDER_USER_PATH, "llmProfiles.json")
DEFAULT_LLM_LANGUAGE = "English"


def loadLlmProfiles() -> dict:
    """Read the shared catalog of model connections."""
    try:
        profiles = loadJson(LLM_PROFILES_PATH)
    except FileNotFoundError:
        return {}

    if not isinstance(profiles, dict):
        raise ValueError("Invalid shared LLM profiles file.")

    for profile in profiles.values():
        if not isinstance(profile, dict) or any(
            not isinstance(profile.get(field, ""), str)
            for field in ("baseUrl", "model", "keyEnv", "language")
        ):
            raise ValueError("Invalid shared LLM profile.")

    return profiles


def saveLlmProfiles(profiles: dict):
    """Save the catalog for all workspaces."""
    os.makedirs(os.path.dirname(LLM_PROFILES_PATH), exist_ok=True)
    saveJson(LLM_PROFILES_PATH, profiles)


def saveWorkspaceProfile(settingsPath: str, settingsData: dict, profileName: str):
    """Persist a workspace's profile selection without writing its module tree."""
    saveJson(settingsPath, {**settingsData, "llmProfile": profileName})
