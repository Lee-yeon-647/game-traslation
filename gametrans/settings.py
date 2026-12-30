import json
from dataclasses import asdict, dataclass

from .capture import Region
from .languages import DEFAULT_LANGUAGE, LANGUAGES
from .paths import SETTINGS_PATH


@dataclass
class Settings:
    language: str = DEFAULT_LANGUAGE
    region: Region | None = None
    engine: str = "nllb"


def load(path=SETTINGS_PATH):
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
        region = stored.get("region")
        language = stored.get("language")
        return Settings(
            language if language in LANGUAGES else DEFAULT_LANGUAGE,
            Region(**{name: int(size) for name, size in region.items()}) if region else None,
            "papago" if stored.get("engine") == "papago" else "nllb",
        )
    except (OSError, ValueError, TypeError, AttributeError, OverflowError, RecursionError):
        return Settings()


def save(settings, path=SETTINGS_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_text(json.dumps(asdict(settings)), encoding="utf-8")
    partial.replace(path)
