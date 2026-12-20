"""Realistic sample dataset seeder for DealMind (including the Rahul hackathon demo scenario)."""

from datetime import datetime, timedelta, timezone
from backend.db import get_connection, init_db, utc_now_iso
from backend.auth import hash_password


def make_bank_id(user_id: int, customer_id: int) -> str:
    """Create a deterministic, customer-isolated Hindsight bank identifier."""
    return f"dealmind-u{user_id}-c{customer_id}"


def seed_demo_data_for_user(
    user_id: int,
    db_path: str | None = None,
    hindsight_service=None,
) -> dict:
    """Populate realistic customers, interactions, deals, and follow-ups for a user."""
    conn = get_connection(db_path)
    now = datetime.now(timezone.utc).replace(microsecond=0)

    def ts(days_offset: int = 0, hours_offset: int = 0) -> str:
        return (now + timedelta(days=days_offset, hours=hours_offset)).isoformat()

    created_customers = []
    retained_count = 0

    try:
        existing = conn.execute(
            "SELECT COUNT(*) AS cnt FROM customers WHERE user_id = ?", (user_id,)
        ).fetchone()["cnt"]
        if existing > 0:
            return {"seeded": False, "message": "User already has customer records."}

        sample_customers = [
            {
                "name": "Rahul Sharma",
                "email": "rahul.sharma@abctech.in",
                "company": "ABC Technologies",
                "phone": "+91 98765 43210",
                "budget": 50000.0,
                "budget_currency": "INR",
                "requirements": "Premium Software Plan with CRM automation, team analytics, and role-based access.",
                "deal_status": "Negotiation",
                "interactions": [
                    (
                        "Discovery Call",
                        "Rahul works at ABC Technologies. My budget is ₹50,000. I am interested in the premium software plan.",
                        -5,
                    ),
                    (
                        "Product Demo",
                        "Rahul likes the software features, especially automated workflow tracking, but is concerned that the pricing is too high for Q1.",
                        -3,
                    ),
                    (
                        "Follow-up Call",
                        "Rahul requested a discount on the annual premium plan and wants another meeting next week to finalize.",
                        -1,
                    ),
                ],
                "deals": [
                    {
                        "title": "ABC Technologies – Premium Annual License",
                        "value": 50000.0,
                        "stage": "Negotiation",
                        "expected_close_date": (now + timedelta(days=7)).strftime("%Y-%m-%d"),
                        "probability": 75,
                        "notes": "Requested 10-15% volume/annual discount. Next review meeting scheduled next week.",
                    }
                ],
                "followups": [
                    {
                        "subject": "ABC Technologies: Custom Premium Plan Proposal & Next Week Review",
                        "message": "Hi Rahul,\n\nThank you for sharing your feedback on our Premium Software Plan. I am putting together an annual discount option aligned with your ₹50,000 budget and would love to walk through it with you next week.\n\nBest regards,\nDealMind Sales Team",
                        "due_date": (now + timedelta(days=2)).strftime("%Y-%m-%d"),
                        "status": "Pending",
                    }
                ],
            },
            {
                "name": "Priya Nair",
                "email": "priya.nair@finbridge.io",
                "company": "FinBridge Analytics",
                "phone": "+91 98201 11445",
                "budget": 180000.0,
                "budget_currency": "INR",
                "requirements": "Enterprise multi-region deployment with SSO, SOC2 audit logs, and API webhooks.",
                "deal_status": "Proposal",
                "interactions": [
                    (
                        "Technical Scoping",
                        "Priya from FinBridge Analytics needs SSO (SAML 2.0) and immutable audit logs for 45 seats. Budget approved up to ₹1,80,000.",
                        -6,
                    ),
                    (
                        "Security Review",
                        "Priya confirmed security questionnaire passed; awaiting legal review of MSA before signing.",
                        -2,
                    ),
                ],
                "deals": [
                    {
                        "title": "FinBridge – Enterprise 45-Seat Rollout",
                        "value": 180000.0,
                        "stage": "Proposal",
                        "expected_close_date": (now + timedelta(days=12)).strftime("%Y-%m-%d"),
                        "probability": 65,
                        "notes": "Security passed; legal reviewing MSA.",
                    }
                ],
                "followups": [
                    {
                        "subject": "FinBridge Analytics – MSA Review & Onboarding Timeline",
                        "message": "Hi Priya,\n\nChecking in on your legal team's review of the MSA so we can reserve your SSO onboarding slot.\n\nBest regards,\nDealMind Sales Team",
                        "due_date": (now + timedelta(days=3)).strftime("%Y-%m-%d"),
                        "status": "Pending",
                    }
                ],
            },
            {
                "name": "Arjun Mehta",
                "email": "arjun@medipulsehealth.com",
                "company": "MediPulse Health",
                "phone": "+91 99104 77820",
                "budget": 120000.0,
                "budget_currency": "INR",
                "requirements": "HIPAA-ready patient intake workflows and automated WhatsApp/email reminders.",
                "deal_status": "Won",
                "interactions": [
                    (
                        "Executive Closing Call",
                        "Arjun signed the ₹1,20,000 annual agreement for MediPulse Health after verifying automated reminder templates.",
                        -10,
                    )
                ],
                "deals": [
                    {
                        "title": "MediPulse – Clinic Automation Suite",
                        "value": 120000.0,
                        "stage": "Won",
                        "expected_close_date": (now - timedelta(days=8)).strftime("%Y-%m-%d"),
                        "probability": 100,
                        "notes": "Closed won! Kickoff completed.",
                    }
                ],
                "followups": [],
            },
            {
                "name": "Sneha Kulkarni",
                "email": "sneha@retailspark.co",
                "company": "RetailSpark Commerce",
                "phone": "+91 97654 22319",
                "budget": 75000.0,
                "budget_currency": "INR",
                "requirements": "Inventory forecasting integration with Shopify and ERP connectors.",
                "deal_status": "Qualified",
                "interactions": [
                    (
                        "Intro Call",
                        "Sneha wants real-time Shopify sync for 3 warehouses. Budget is ₹75,000/year. Main objection is migration downtime.",
                        -4,
                    )
                ],
                "deals": [
                    {
                        "title": "RetailSpark – Omnichannel Sync Plan",
                        "value": 75000.0,
                        "stage": "Qualified",
                        "expected_close_date": (now + timedelta(days=18)).strftime("%Y-%m-%d"),
                        "probability": 45,
                        "notes": "Needs zero-downtime migration assurance.",
                    }
                ],
                "followups": [
                    {
                        "subject": "Zero-Downtime Shopify Migration Plan for RetailSpark",
                        "message": "Hi Sneha,\n\nAttached is our staged migration checklist showing how RetailSpark can connect all 3 warehouses without interrupting orders.\n\nBest regards,\nDealMind Sales Team",
                        "due_date": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
                        "status": "Pending",
                    }
                ],
            },
            {
                "name": "Vikram Desai",
                "email": "vikram@logifleet.in",
                "company": "LogiFleet Logistics",
                "phone": "+91 98112 66401",
                "budget": 40000.0,
                "budget_currency": "INR",
                "requirements": "Fleet dispatch dashboard and driver mobile alerts.",
                "deal_status": "Lost",
                "interactions": [
                    (
                        "Post-Mortem Call",
                        "Vikram decided to defer purchase until next fiscal year due to budget freeze at LogiFleet.",
                        -14,
                    )
                ],
                "deals": [
                    {
                        "title": "LogiFleet – Dispatch Tracker",
                        "value": 40000.0,
                        "stage": "Lost",
                        "expected_close_date": (now - timedelta(days=12)).strftime("%Y-%m-%d"),
                        "probability": 0,
                        "notes": "Lost due to Q4 budget freeze; revisit next quarter.",
                    }
                ],
                "followups": [],
            },
        ]

        for item in sample_customers:
            temp_bank = f"pending-{user_id}-{item['name'].lower().replace(' ', '-')}-{now.timestamp()}"
            cur = conn.execute(
                """
                INSERT INTO customers (
                    user_id, name, email, company, phone, budget, budget_currency,
                    requirements, deal_status, hindsight_bank_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    item["name"],
                    item["email"],
                    item["company"],
                    item["phone"],
                    item["budget"],
                    item["budget_currency"],
                    item["requirements"],
                    item["deal_status"],
                    temp_bank,
                    ts(-7),
                    utc_now_iso(),
                ),
            )
            customer_id = cur.lastrowid
            bank_id = make_bank_id(user_id, customer_id)
            conn.execute(
                "UPDATE customers SET hindsight_bank_id = ? WHERE id = ?",
                (bank_id, customer_id),
            )

            created_customers.append((customer_id, bank_id, item))

            for deal in item["deals"]:
                conn.execute(
                    """
                    INSERT INTO deals (
                        user_id, customer_id, title, value, stage,
                        expected_close_date, probability, notes, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        customer_id,
                        deal["title"],
                        deal["value"],
                        deal["stage"],
                        deal["expected_close_date"],
                        deal["probability"],
                        deal["notes"],
                        ts(-5),
                        utc_now_iso(),
                    ),
                )

            for fu in item["followups"]:
                conn.execute(
                    """
                    INSERT INTO followups (
                        user_id, customer_id, subject, message, due_date, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        customer_id,
                        fu["subject"],
                        fu["message"],
                        fu["due_date"],
                        fu["status"],
                        ts(-1),
                        utc_now_iso(),
                    ),
                )

            for channel, summary, day_offset in item["interactions"]:
                created_ts = ts(day_offset)
                retained = 0
                status = "not_configured"
                err = ""
                if hindsight_service is not None and hindsight_service.is_configured():
                    res = hindsight_service.retain_interaction(
                        user_id=user_id,
                        customer_id=customer_id,
                        bank_id=bank_id,
                        customer_name=item["name"],
                        company=item["company"],
                        content=summary,
                        context=f"sales_{channel.lower().replace(' ', '_')}",
                        timestamp=created_ts,
                    )
                    if res["success"]:
                        retained = 1
                        status = "retained"
                        retained_count += 1
                    else:
                        status = "failed"
                        err = res.get("error", "")

                conn.execute(
                    """
                    INSERT INTO interactions (
                        user_id, customer_id, channel, summary,
                        hindsight_retained, hindsight_status, hindsight_error, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        customer_id,
                        channel,
                        summary,
                        retained,
                        status,
                        err,
                        created_ts,
                    ),
                )

        conn.commit()
        return {
            "seeded": True,
            "customers_created": len(created_customers),
            "hindsight_retained": retained_count,
            "message": f"Seeded {len(created_customers)} sample customers with deals, interactions, and follow-ups.",
        }
    finally:
        conn.close()


def ensure_demo_account(db_path: str | None = None) -> int:
    """Ensure a default demo sales representative user exists and return its ID."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id FROM users WHERE email = ?", ("demo@dealmind.ai",)
        ).fetchone()
        if row:
            return row["id"]
        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, company, role, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Aarav Kapoor",
                "demo@dealmind.ai",
                hash_password("DealMind@2026"),
                "DealMind AI Corp",
                "Senior Account Executive",
                utc_now_iso(),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()
