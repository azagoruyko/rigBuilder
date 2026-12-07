from collections.abc import Callable
from functools import partial

from . import diff_description, diff_summary, doc_generator
from .engine import completionForProfile, errorMessage
from ..core.settings import settings


_COMMANDS = {
    "diff_description": diff_description.run,
    "diff_summary": diff_summary.run,
    "doc_generator": doc_generator.run,
}


def task(command: str, inputText: str) -> Callable[[], str]:
    """Prepare a background AI job using the active profile."""
    runner = _COMMANDS[command]
    return partial(runner, inputText, completionForProfile(settings.llmProfile))
