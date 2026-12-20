"""Standalone database initialization and sample data script."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import Config
from backend.db import init_db
from backend.hindsight_service import HindsightService
from scripts.seed_data import ensure_demo_account, seed_demo_data_for_user


def main() -> None:
    print(f"Initializing DealMind SQLite database at: {Config.DATABASE_PATH}")
    init_db(Config.DATABASE_PATH)
    user_id = ensure_demo_account(Config.DATABASE_PATH)
    hs = HindsightService(
        base_url=Config.HINDSIGHT_BASE_URL,
        api_key=Config.HINDSIGHT_API_KEY,
        timeout=Config.HINDSIGHT_TIMEOUT,
        db_path=Config.DATABASE_PATH,
    )
    result = seed_demo_data_for_user(
        user_id=user_id,
        db_path=Config.DATABASE_PATH,
        hindsight_service=hs if hs.is_configured() else None,
    )
    print(result["message"])
    if not hs.is_configured():
        print(
            "Note: HINDSIGHT_API_KEY is not configured yet, so interactions were stored in SQLite "
            "with hindsight_status='not_configured'. Set HINDSIGHT_API_KEY in .env and click "
            "'Sync Unretained to Hindsight' on the Hindsight Memory page once ready."
        )
    print("Demo login -> Email: demo@dealmind.ai | Password: DealMind@2026")


if __name__ == "__main__":
    main()
