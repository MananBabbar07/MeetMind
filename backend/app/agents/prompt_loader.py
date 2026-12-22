from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_prompt(prompt_name: str, version: str = "v1") -> tuple[str, str]:
    filename = f"{prompt_name}_{version}.txt"
    path = PROMPTS_DIR / filename
    return path.read_text(encoding="utf-8").strip(), f"{prompt_name}_{version}"
