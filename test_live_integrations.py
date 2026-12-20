"""Live integration verification script for Hindsight + Groq when .env credentials are configured."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import Config
from backend.groq_service import GroqService
from backend.hindsight_service import HindsightService


def main() -> int:
    hs = HindsightService(
        base_url=Config.HINDSIGHT_BASE_URL,
        api_key=Config.HINDSIGHT_API_KEY,
        timeout=Config.HINDSIGHT_TIMEOUT,
    )
    groq = GroqService(
        api_key=Config.GROQ_API_KEY,
        model=Config.GROQ_MODEL,
        timeout=Config.GROQ_TIMEOUT,
    )

    print("=== DealMind Live Integration Check ===")
    print(f"Hindsight configured: {hs.is_configured()} ({hs.base_url})")
    print(f"Groq configured:      {groq.is_configured()} ({groq.model})")

    if not hs.is_configured() or not groq.is_configured():
        print("\nMissing credentials in .env. Please set GROQ_API_KEY and HINDSIGHT_API_KEY first.")
        return 1

    hs_conn = hs.test_connection()
    print("Hindsight connection:", hs_conn)
    groq_conn = groq.test_connection()
    print("Groq connection:     ", groq_conn)

    if not hs_conn.get("connected") or not groq_conn.get("connected"):
        return 1

    bank_id = "dealmind-live-smoke-rahul"
    print(f"\nRetaining Rahul's 3 interactions into isolated bank '{bank_id}'...")
    for idx, text in enumerate(
        [
            "My budget is ₹50,000. I am interested in the premium plan.",
            "I like the features, but the pricing is too high.",
            "I need a discount and want to discuss next week.",
        ],
        start=1,
    ):
        res = hs.retain_interaction(
            user_id=None,
            customer_id=999,
            bank_id=bank_id,
            customer_name="Rahul",
            company="ABC Technologies",
            content=text,
            context=f"smoke_test_{idx}",
        )
        print(f"  Retain {idx}:", res)

    recall_res = hs.recall_memories(
        user_id=None,
        customer_id=999,
        bank_id=bank_id,
        query="What do you remember about Rahul, his budget, objections, and next meeting?",
    )
    print("\nRecalled memories:", recall_res)

    hs.delete_customer_bank(bank_id)
    print(f"\nCleaned up smoke test bank '{bank_id}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
