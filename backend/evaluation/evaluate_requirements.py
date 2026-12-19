from datetime import datetime
import json
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.timezone import CAMPUS_TIMEZONE
from app.services.ai_evaluation import evaluate_mock_requirement_outputs


if __name__ == "__main__":
    result = evaluate_mock_requirement_outputs(
        datetime(2026, 12, 19, 10, 0, tzinfo=CAMPUS_TIMEZONE)
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))

