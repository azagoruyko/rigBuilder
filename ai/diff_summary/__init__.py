from pathlib import Path

PROMPT = Path(__file__).with_name("prompt.md").read_text(encoding="utf-8").strip()


def run(inputText: str, complete) -> str:
    """Draft a commit message from the supplied diff."""
    return complete(PROMPT, f"Analyze this diff:\n\n{inputText}")
