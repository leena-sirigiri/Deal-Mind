"""Comprehensive automated tests for DealMind backend, memory isolation, and workflows."""

from types import SimpleNamespace
import pytest

from app import create_app
from backend.groq_service import GroqService
from backend.hindsight_service import HindsightService


class FakeHindsightSDK:
    """In-memory test double mirroring the official `hindsight_client.Hindsight` SDK contract."""

    def __init__(self, **_kwargs):
        self.banks = {}
        self.memories = {}  # bank_id -> list[SimpleNamespace]
        self.calls = []

    def create_bank(self, bank_id, name=None, mission=None, **_kwargs):
        self.calls.append(("create_bank", bank_id))
        self.banks[bank_id] = {"bank_id": bank_id, "name": name, "mission": mission}
        self.memories.setdefault(bank_id, [])
        return SimpleNamespace(bank_id=bank_id, name=name)

    def retain(self, bank_id, content, timestamp=None, context=None, metadata=None, tags=None, **_kwargs):
        self.calls.append(("retain", bank_id, content))
        self.memories.setdefault(bank_id, [])
        mem_id = f"mem-{len(self.memories[bank_id]) + 1}"
        self.memories[bank_id].append(
            SimpleNamespace(
                id=mem_id,
                text=content,
                type="world",
                fact_type="world",
                context=context or "",
                occurred_start=timestamp or "2026-12-20T10:00:00Z",
                mentioned_at=timestamp or "2026-12-20T10:00:00Z",
                updated_at=timestamp or "2026-12-20T10:00:00Z",
                entities=[],
                tags=tags or [],
                metadata=metadata or {},
            )
        )
        return SimpleNamespace(success=True, bank_id=bank_id, items_count=1, operation_id="op-1")

    def recall(self, bank_id, query, **_kwargs):
        self.calls.append(("recall", bank_id, query))
        # Strict bank isolation: only inspect memories inside `bank_id`
        results = list(self.memories.get(bank_id, []))
        return SimpleNamespace(results=results)

    def reflect(self, bank_id, query, **_kwargs):
        self.calls.append(("reflect", bank_id, query))
        items = self.memories.get(bank_id, [])
        summary = " | ".join(m.text for m in items)
        return SimpleNamespace(text=f"Reflection for {bank_id}: {summary}")

    def list_memories(self, bank_id, limit=100, **_kwargs):
        self.calls.append(("list_memories", bank_id))
        items = self.memories.get(bank_id, [])[:limit]
        return SimpleNamespace(items=items, total=len(items), limit=limit, offset=0)

    def delete_bank(self, bank_id):
        self.calls.append(("delete_bank", bank_id))
        self.banks.pop(bank_id, None)
        self.memories.pop(bank_id, None)
        return SimpleNamespace(success=True)

    def get_version(self):
        return SimpleNamespace(version="test-1.3.3")


class FakeGroqSDK:
    """Test double mirroring `groq.Groq` chat.completions.create."""

    def __init__(self, **_kwargs):
        self.prompts_seen = []
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create_completion)
        )

    def _create_completion(self, model, messages, **_kwargs):
        user_msg = messages[-1]["content"]
        system_msg = messages[0]["content"]
        self.prompts_seen.append({"model": model, "system": system_msg, "user": user_msg})

        if "Customer Intelligence Engine" in system_msg:
            content = """{
              "customer_interests": ["Premium Software Plan"],
              "pricing_objections": ["Concerned pricing is too high"],
              "important_requirements": ["Budget ₹50,000"],
              "previous_discussions": ["Requested discount and meeting next week"],
              "buying_signals": ["Wants to schedule next week discussion"],
              "recommended_next_steps": ["Present annual discount aligned to ₹50,000"],
              "executive_summary": "Rahul is interested in Premium Plan at ₹50,000 budget and requested a discount."
            }"""
        elif "Follow-Up Email Writer" in system_msg:
            content = """{
              "subject": "ABC Technologies: Premium Plan Options & Next Week Follow-up",
              "body": "Hi Rahul,\\n\\nFollowing up on your ₹50,000 budget and discount request for the Premium Plan, let's meet next week.\\n\\nBest,\\nDealMind"
            }"""
        else:
            content = f"Based on recalled memories:\n{user_msg.splitlines()[3] if len(user_msg.splitlines()) > 3 else 'Summary ready.'}"

        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=45),
        )


@pytest.fixture()
def app_ctx(tmp_path):
    db_file = str(tmp_path / "test_dealmind.db")
    fake_hs_sdk = FakeHindsightSDK()
    fake_groq_sdk = FakeGroqSDK()

    hs_service = HindsightService(
        base_url="https://api.hindsight.vectorize.io",
        api_key="test-hs-key",
        db_path=db_file,
        client_factory=lambda **_kw: fake_hs_sdk,
    )
    groq_service = GroqService(
        api_key="test-groq-key",
        model="llama-3.3-70b-versatile",
        client_factory=lambda **_kw: fake_groq_sdk,
    )

    app = create_app(
        test_config={
            "TESTING": True,
            "DATABASE_PATH": db_file,
            "SECRET_KEY": "test-secret",
        },
        hindsight_service=hs_service,
        groq_service=groq_service,
    )
    client = app.test_client()
    return app, client, fake_hs_sdk, fake_groq_sdk


def register_and_login(client, email="rep@dealmind.ai"):
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Rep",
            "email": email,
            "password": "StrongPassword123",
            "company": "DealMind",
            "role": "AE",
            "seed_demo": False,
        },
    )
    assert res.status_code == 201
    return res.get_json()["user"]


def test_auth_registration_login_logout_and_protection(app_ctx):
    _, client, _, _ = app_ctx

    # Protected API rejects unauthenticated access
    assert client.get("/api/customers").status_code == 401
    assert client.get("/").status_code == 302

    # Register
    user = register_and_login(client, "alice@dealmind.ai")
    assert user["email"] == "alice@dealmind.ai"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Alice 2", "email": "alice@dealmind.ai", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Logout clears session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@dealmind.ai", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@dealmind.ai", "password": "StrongPassword123"},
    )
    assert good_login.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_customer_deal_dashboard_calculations(app_ctx):
    _, client, _, _ = app_ctx
    register_and_login(client)

    c1 = client.post(
        "/api/customers",
        json={
            "name": "Rahul Sharma",
            "company": "ABC Technologies",
            "email": "rahul@abctech.in",
            "budget": 50000,
            "deal_status": "Negotiation",
            "requirements": "Premium Software Plan",
        },
    ).get_json()["customer"]

    c2 = client.post(
        "/api/customers",
        json={"name": "Arjun Mehta", "company": "MediPulse", "budget": 120000, "deal_status": "Won"},
    ).get_json()["customer"]

    # Edit customer
    upd = client.put(f"/api/customers/{c1['id']}", json={"phone": "+91 98765 43210"})
    assert upd.status_code == 200
    assert upd.get_json()["customer"]["phone"] == "+91 98765 43210"

    # Create deals: 1 active, 1 won, 1 lost
    d1 = client.post(
        "/api/deals",
        json={"title": "ABC Premium", "customer_id": c1["id"], "value": 50000, "stage": "Negotiation", "probability": 80},
    )
    assert d1.status_code == 201
    client.post(
        "/api/deals",
        json={"title": "MediPulse Annual", "customer_id": c2["id"], "value": 120000, "stage": "Won", "probability": 100},
    )
    client.post(
        "/api/deals",
        json={"title": "Old Lost Deal", "customer_id": c2["id"], "value": 30000, "stage": "Lost", "probability": 0},
    )

    dash = client.get("/api/dashboard").get_json()["metrics"]
    assert dash["total_customers"] == 2
    assert dash["active_deals"] == 1
    assert dash["won_deals"] == 1
    assert dash["lost_deals"] == 1
    assert dash["total_pipeline_value"] == 50000.0
    assert dash["won_value"] == 120000.0
    assert dash["win_rate"] == 50.0


def test_rahul_hindsight_retain_recall_and_customer_isolation(app_ctx):
    _, client, fake_hs, fake_groq = app_ctx
    register_and_login(client)

    rahul = client.post(
        "/api/customers",
        json={"name": "Rahul", "company": "ABC Technologies", "budget": 50000},
    ).get_json()["customer"]

    priya = client.post(
        "/api/customers",
        json={"name": "Priya", "company": "FinBridge", "budget": 180000},
    ).get_json()["customer"]

    # Retain 3 interactions for Rahul
    interactions = [
        "Rahul works at ABC Technologies. He is interested in our premium software plan. His budget is ₹50,000.",
        "Rahul likes the software features but is concerned about the pricing.",
        "Rahul requested a discount and wants another meeting next week.",
    ]
    for text in interactions:
        res = client.post(
            f"/api/customers/{rahul['id']}/interactions",
            json={"channel": "Call", "summary": text},
        )
        assert res.status_code == 201
        assert res.get_json()["interaction"]["hindsight_retained"] == 1

    # Retain secret budget info strictly in Priya's bank
    client.post(
        f"/api/customers/{priya['id']}/interactions",
        json={"channel": "Call", "summary": "Priya secret compliance deal worth ₹9,99,999 with SAML SSO."},
    )

    # Fresh chat session asks about Rahul
    chat_res = client.post(
        "/api/assistant/chat",
        json={
            "question": "What do you remember about Rahul, and what should I discuss next?",
            "session_id": "fresh-demo-session-1",
        },
    )
    assert chat_res.status_code == 200
    payload = chat_res.get_json()

    assert payload["memory_used"] is True
    assert payload["bank_id"] == rahul["hindsight_bank_id"]
    recalled_texts = " ".join(m["text"] for m in payload["recalled_memories"])

    # All 3 Rahul memories recalled, ZERO Priya memories leaked!
    assert "₹50,000" in recalled_texts
    assert "pricing" in recalled_texts
    assert "discount" in recalled_texts
    assert "9,99,999" not in recalled_texts
    assert "Priya" not in recalled_texts

    # Verify Groq prompt received Rahul's recalled memories and NOT Priya's
    last_prompt = fake_groq.prompts_seen[-1]["user"]
    assert "₹50,000" in last_prompt
    assert "discount" in last_prompt
    assert "9,99,999" not in last_prompt

    # Verify Hindsight activity log recorded real retain and recall operations
    overview = client.get("/api/memory/overview").get_json()
    assert overview["stats"]["total_retains"] >= 4
    assert overview["stats"]["total_recalls"] >= 1


def test_intelligence_and_followup_generation(app_ctx):
    _, client, _, _ = app_ctx
    register_and_login(client)

    rahul = client.post(
        "/api/customers",
        json={"name": "Rahul", "company": "ABC Technologies", "budget": 50000},
    ).get_json()["customer"]

    client.post(
        "/api/memory/retain",
        json={
            "customer_id": rahul["id"],
            "content": "Rahul needs a discount on the premium plan and wants a meeting next week.",
        },
    )

    intel_res = client.post(f"/api/assistant/intelligence/{rahul['id']}")
    assert intel_res.status_code == 200
    intel_json = intel_res.get_json()
    assert intel_json["memory_used"] is True
    assert "pricing_objections" in intel_json["intelligence"]

    fu_gen = client.post(
        "/api/followups/generate",
        json={"customer_id": rahul["id"], "tone": "Professional", "goal": "Schedule next week"},
    )
    assert fu_gen.status_code == 200
    fu_data = fu_gen.get_json()
    assert "Rahul" in fu_data["body"]

    saved_fu = client.post(
        "/api/followups",
        json={
            "customer_id": rahul["id"],
            "subject": fu_data["subject"],
            "message": fu_data["body"],
            "due_date": "2026-12-27",
        },
    )
    assert saved_fu.status_code == 201
    fu_id = saved_fu.get_json()["followup"]["id"]

    mark_sent = client.put(f"/api/followups/{fu_id}", json={"status": "Sent"})
    assert mark_sent.status_code == 200
    assert mark_sent.get_json()["followup"]["status"] == "Sent"


def test_honest_behavior_when_hindsight_unconfigured(tmp_path):
    """Verify DealMind never fakes Hindsight memory when credentials are missing."""
    db_file = str(tmp_path / "unconfigured.db")
    hs_unconfigured = HindsightService(
        base_url="https://api.hindsight.vectorize.io",
        api_key="your_hindsight_api_key_here",
        db_path=db_file,
    )
    groq_unconfigured = GroqService(api_key="your_groq_api_key_here")
    app = create_app(
        test_config={"TESTING": True, "DATABASE_PATH": db_file, "SECRET_KEY": "test"},
        hindsight_service=hs_unconfigured,
        groq_service=groq_unconfigured,
    )
    client = app.test_client()
    register_and_login(client)

    cust = client.post("/api/customers", json={"name": "Rahul", "company": "ABC"}).get_json()["customer"]
    ix = client.post(
        f"/api/customers/{cust['id']}/interactions",
        json={"channel": "Call", "summary": "Budget is ₹50,000."},
    ).get_json()["interaction"]

    assert ix["hindsight_retained"] == 0
    assert ix["hindsight_status"] == "not_configured"
