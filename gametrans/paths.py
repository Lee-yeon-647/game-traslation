import os
from pathlib import Path

# AppData는 일부 실행 환경에서 앱별로 분리되어 보이므로 홈 폴더를 쓴다.
DATA_DIR = Path(os.environ.get("GAMETRANS_HOME") or Path.home() / ".game-translation")
MODEL_DIR = DATA_DIR / "models"
SETTINGS_PATH = DATA_DIR / "settings.json"
