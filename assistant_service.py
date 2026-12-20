"""AI Response Workflow orchestrating Customer Identification -> Hindsight -> SQLite -> Groq -> Retain."""

import json
import re
from typing import Any

from backend.db import get_db, row_to_dict, rows_to_dicts, utc_now_iso
from backend.prompts import (
    FOLLOWUP_SYSTEM_PROMPT,
    INTELLIGENCE_SYSTEM_PROMPT,
    SALES_ASSISTANT_SYSTEM_PROMPT,
    build_assistant_user_prompt,
    build_followup_user_prompt,
    build_intelligence_user_prompt,
)


def format_customer_context(customer: dict, deals: list[dict], interactions: list[dict]) -> str:
    """Format structured SQLite customer, deal, and recent interaction data for LLM prompts."""
    lines = [
        f"Customer Name: {customer['name']}",
        f"Company: {customer.get('company') or 'N/A'}",
        f"Email: {customer.get('email') or 'N/A'}",
        f"Phone: {customer.get('phone') or 'N/A'}",
        f"Budget: {customer.get('budget_currency', 'INR')} {customer.get('budget', 0):,.0f}",
        f"Deal Status: {customer.get('deal_status') or 'N/A'}",
        f"Recorded Requirements: {customer.get('requirements') or 'None recorded'}",
        f"Hindsight Bank ID: {customer['hindsight_bank_id']}",
    ]
    if deals:
        lines.append("\nActive/Recorded Deals:")
        for d in deals:
            lines.append(
                f"- {d['title']} | Stage: {d['stage']} | Value: ₹{d['value']:,.0f} | "
                f"Probability: {d['probability']}% | Expected Close: {d['expected_close_date'] or 'TBD'} | Notes: {d['notes'] or 'None'}"
            )
    if interactions:
        lines.append("\nSQLite Interaction Log (chronological):")
        for ix in interactions:
            retained_flag = "retained in Hindsight" if ix["hindsight_retained"] else f"status={ix['hindsight_status']}"
            lines.append(f"- [{ix['created_at']}] ({ix['channel']}, {retained_flag}) {ix['summary']}")
    return "\n".join(lines)


def format_memories_for_prompt(memories: list[dict]) -> str:
    """Format recalled Hindsight memories with types and timestamps."""
    if not memories:
        return ""
    lines = []
    for idx, m in enumerate(memories, start=1):
        ts = m.get("timestamp") or "timestamp unavailable"
        mtype = m.get("type") or "memory"
        ctx = m.get("context") or ""
        ctx_part = f" | context={ctx}" if ctx else ""
        lines.append(f"{idx}. [{mtype} | {ts}{ctx_part}] {m['text']}")
    return "\n".join(lines)


class AssistantService:
    """Coordinates SQLite CRM context, Hindsight long-term memory, and Groq inference."""

    def __init__(self, hindsight_service, groq_service):
        self.hindsight = hindsight_service
        self.groq = groq_service

    def identify_customer(
        self,
        user_id: int,
        question: str,
        explicit_customer_id: int | None = None,
    ) -> tuple[dict | None, list[dict]]:
        """Identify the target customer from explicit ID or name/company mentions in question."""
        db = get_db()
        all_customers = rows_to_dicts(
            db.execute(
                "SELECT * FROM customers WHERE user_id = ? ORDER BY updated_at DESC",
                (user_id,),
            ).fetchall()
        )
        if explicit_customer_id:
            for c in all_customers:
                if c["id"] == int(explicit_customer_id):
                    return c, all_customers
            return None, all_customers

        q_lower = question.lower()
        # Match full name, first name, or company name carefully (word boundary).
        best_match = None
        best_score = 0
        for c in all_customers:
            score = 0
            name = (c["name"] or "").strip().lower()
            company = (c["company"] or "").strip().lower()
            if name and re.search(rf"\b{re.escape(name)}\b", q_lower):
                score += 10
            else:
                for token in name.split():
                    if len(token) >= 3 and re.search(rf"\b{re.escape(token)}\b", q_lower):
                        score += 5
            if company and len(company) >= 3 and re.search(rf"\b{re.escape(company)}\b", q_lower):
                score += 6
            if score > best_score:
                best_score = score
                best_match = c

        return best_match, all_customers

    def _get_customer_bundle(self, user_id: int, customer_id: int) -> tuple[dict | None, list[dict], list[dict]]:
        db = get_db()
        customer = row_to_dict(
            db.execute(
                "SELECT * FROM customers WHERE id = ? AND user_id = ?",
                (customer_id, user_id),
            ).fetchone()
        )
        if not customer:
            return None, [], []
        deals = rows_to_dicts(
            db.execute(
                "SELECT * FROM deals WHERE customer_id = ? AND user_id = ? ORDER BY updated_at DESC",
                (customer_id, user_id),
            ).fetchall()
        )
        interactions = rows_to_dicts(
            db.execute(
                "SELECT * FROM interactions WHERE customer_id = ? AND user_id = ? ORDER BY created_at ASC",
                (customer_id, user_id),
            ).fetchall()
        )
        return customer, deals, interactions

    def _should_retain_chat_turn(self, question: str) -> bool:
        """Retain chat turns only when the salesperson provides new customer information/updates."""
        q = question.strip().lower()
        if not q or q.endswith("?"):
            return False
        question_starters = (
            "what ", "which ", "who ", "when ", "where ", "why ", "how ",
            "tell me", "summarize", "generate", "draft", "write ", "list ", "show ",
        )
        if q.startswith(question_starters):
            return False
        # Declarative update patterns
        update_markers = (
            "budget", "interested", "objection", "concern", "discount", "meeting",
            "requested", "wants ", "prefers ", "mentioned", "called", "emailed",
            "decided", "approved", "timeline", "agreed", "note:", "update:",
        )
        return any(marker in q for marker in update_markers)

    def answer_question(
        self,
        user_id: int,
        question: str,
        session_id: str,
        customer_id: int | None = None,
        retain_update: bool = False,
    ) -> dict[str, Any]:
        """Execute the 9-step AI Sales Assistant workflow."""
        db = get_db()
        question = (question or "").strip()
        if not question:
            return {"success": False, "error": "Question cannot be empty."}

        # Step 2: Identify relevant customer
        target_customer, all_customers = self.identify_customer(user_id, question, customer_id)

        recalled_memories: list[dict] = []
        hindsight_status_notes: list[str] = []
        used_bank_id = ""
        customer_context = ""

        if target_customer:
            # Step 3 & 4: Strictly isolated recall from ONLY this customer's bank + SQLite data
            _, deals, interactions = self._get_customer_bundle(user_id, target_customer["id"])
            customer_context = format_customer_context(target_customer, deals, interactions)
            used_bank_id = target_customer["hindsight_bank_id"]

            recall_res = self.hindsight.recall_memories(
                user_id=user_id,
                customer_id=target_customer["id"],
                bank_id=used_bank_id,
                query=question,
                budget="mid",
            )
            if recall_res["success"]:
                recalled_memories = recall_res["memories"]
                hindsight_status_notes.append(
                    f"Hindsight recall succeeded on isolated bank '{used_bank_id}': {len(recalled_memories)} memory item(s) retrieved."
                )
            else:
                hindsight_status_notes.append(
                    f"Hindsight recall unavailable ({recall_res.get('error', 'unknown error')}). Do NOT claim memories were retrieved from Hindsight."
                )
        else:
            # Portfolio-wide query (e.g., "Which customers need follow-up?")
            # Query each customer's own isolated bank individually and aggregate cleanly.
            context_blocks = []
            followups = rows_to_dicts(
                db.execute(
                    """
                    SELECT f.*, c.name AS customer_name, c.company
                    FROM followups f
                    JOIN customers c ON c.id = f.customer_id
                    WHERE f.user_id = ? AND f.status = 'Pending'
                    ORDER BY f.due_date ASC
                    """,
                    (user_id,),
                ).fetchall()
            )
            if followups:
                fu_lines = ["Pending Scheduled Follow-ups:"]
                for fu in followups:
                    fu_lines.append(
                        f"- {fu['customer_name']} ({fu['company']}) | Due: {fu['due_date']} | Subject: {fu['subject']}"
                    )
                context_blocks.append("\n".join(fu_lines))

            active_customers = [
                c for c in all_customers if c.get("deal_status") not in ("Won", "Lost")
            ][:6]
            for c in active_customers:
                _, c_deals, c_interactions = self._get_customer_bundle(user_id, c["id"])
                context_blocks.append(format_customer_context(c, c_deals, c_interactions))
                r_res = self.hindsight.recall_memories(
                    user_id=user_id,
                    customer_id=c["id"],
                    bank_id=c["hindsight_bank_id"],
                    query=question,
                    budget="low",
                    max_tokens=1024,
                )
                if r_res["success"] and r_res["memories"]:
                    for mem in r_res["memories"][:3]:
                        mem["customer_name"] = c["name"]
                        recalled_memories.append(mem)

            customer_context = "\n\n---\n\n".join(context_blocks) if context_blocks else "No customers in CRM yet."
            hindsight_status_notes.append(
                f"Portfolio query across {len(active_customers)} isolated customer banks: {len(recalled_memories)} memory item(s) recalled."
            )

        # Fetch recent turns in this session (never leaking other sessions)
        recent_turns = rows_to_dicts(
            db.execute(
                """
                SELECT role, content FROM chat_messages
                WHERE user_id = ? AND session_id = ?
                ORDER BY id DESC LIMIT 6
                """,
                (user_id, session_id),
            ).fetchall()
        )
        recent_turns.reverse()
        recent_chat_text = "\n".join(
            f"{t['role'].upper()}: {t['content']}" for t in recent_turns
        )

        # Step 5 & 6: Build contextual prompt and call Groq
        recalled_text = format_memories_for_prompt(recalled_memories)
        user_prompt = build_assistant_user_prompt(
            question=question,
            customer_context=customer_context,
            recalled_memories_text=recalled_text,
            hindsight_status_note=" ".join(hindsight_status_notes),
            recent_chat_history=recent_chat_text,
        )

        groq_res = self.groq.chat_completion(
            system_prompt=SALES_ASSISTANT_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.25,
            max_tokens=1200,
        )

        if not groq_res["success"]:
            return {
                "success": False,
                "error": groq_res.get("error", "Groq generation failed."),
                "recalled_memories": recalled_memories,
                "memory_used": len(recalled_memories) > 0,
                "hindsight_status": " ".join(hindsight_status_notes),
                "bank_id": used_bank_id,
                "customer": target_customer,
            }

        answer_text = groq_res["content"]
        now_ts = utc_now_iso()

        # Step 8: Persist chat messages
        db.execute(
            """
            INSERT INTO chat_messages (
                user_id, customer_id, session_id, role, content,
                used_memories_json, memory_used, hindsight_bank_id, created_at
            ) VALUES (?, ?, ?, 'user', ?, '[]', 0, ?, ?)
            """,
            (
                user_id,
                target_customer["id"] if target_customer else None,
                session_id,
                question,
                used_bank_id,
                now_ts,
            ),
        )
        db.execute(
            """
            INSERT INTO chat_messages (
                user_id, customer_id, session_id, role, content,
                used_memories_json, memory_used, hindsight_bank_id, created_at
            ) VALUES (?, ?, ?, 'assistant', ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                target_customer["id"] if target_customer else None,
                session_id,
                answer_text,
                json.dumps(recalled_memories),
                1 if recalled_memories else 0,
                used_bank_id,
                utc_now_iso(),
            ),
        )

        # Step 9: Retain new meaningful customer facts in Hindsight if provided
        retained_new_fact = False
        if target_customer and (retain_update or self._should_retain_chat_turn(question)):
            r_res = self.hindsight.retain_interaction(
                user_id=user_id,
                customer_id=target_customer["id"],
                bank_id=used_bank_id,
                customer_name=target_customer["name"],
                company=target_customer.get("company", ""),
                content=question,
                context="ai_assistant_update",
                timestamp=now_ts,
            )
            retained_new_fact = bool(r_res.get("success"))
            if retained_new_fact:
                db.execute(
                    """
                    INSERT INTO interactions (
                        user_id, customer_id, channel, summary,
                        hindsight_retained, hindsight_status, hindsight_error, created_at
                    ) VALUES (?, ?, 'AI Chat', ?, 1, 'retained', '', ?)
                    """,
                    (user_id, target_customer["id"], question, now_ts),
                )

        db.commit()

        return {
            "success": True,
            "answer": answer_text,
            "customer": target_customer,
            "bank_id": used_bank_id,
            "memory_used": len(recalled_memories) > 0,
            "recalled_memories": recalled_memories,
            "hindsight_status": " ".join(hindsight_status_notes),
            "retained_new_fact": retained_new_fact,
            "model": groq_res.get("model"),
            "latency_ms": groq_res.get("latency_ms"),
        }

    def generate_customer_intelligence(self, user_id: int, customer_id: int) -> dict[str, Any]:
        """Generate structured Customer Intelligence using SQLite + Hindsight recall/reflect + Groq."""
        customer, deals, interactions = self._get_customer_bundle(user_id, customer_id)
        if not customer:
            return {"success": False, "error": "Customer not found."}

        bank_id = customer["hindsight_bank_id"]
        recall_res = self.hindsight.recall_memories(
            user_id=user_id,
            customer_id=customer_id,
            bank_id=bank_id,
            query=(
                f"What are {customer['name']}'s product interests, budget, requirements, "
                f"pricing objections, past discussions, buying signals, and next steps?"
            ),
            budget="high",
        )
        recalled_memories = recall_res.get("memories", [])

        reflect_text = ""
        if recall_res.get("success") and recalled_memories:
            reflect_res = self.hindsight.reflect_memories(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                query=f"Summarize {customer['name']}'s deal readiness, objections, and recommended next actions.",
                budget="low",
            )
            if reflect_res.get("success"):
                reflect_text = reflect_res.get("text", "")

        customer_context = format_customer_context(customer, deals, interactions)
        recalled_text = format_memories_for_prompt(recalled_memories)
        user_prompt = build_intelligence_user_prompt(
            customer_context=customer_context,
            recalled_memories_text=recalled_text,
            hindsight_reflection=reflect_text,
        )

        groq_res = self.groq.generate_json_completion(
            system_prompt=INTELLIGENCE_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.2,
            max_tokens=1400,
        )
        if not groq_res["success"]:
            return {
                "success": False,
                "error": groq_res.get("error", "Failed to generate intelligence."),
                "recalled_memories": recalled_memories,
                "hindsight_success": recall_res.get("success", False),
                "hindsight_error": recall_res.get("error", ""),
            }

        return {
            "success": True,
            "customer": customer,
            "bank_id": bank_id,
            "intelligence": groq_res["data"],
            "recalled_memories": recalled_memories,
            "hindsight_reflection": reflect_text,
            "hindsight_success": recall_res.get("success", False),
            "hindsight_error": recall_res.get("error", ""),
            "memory_used": len(recalled_memories) > 0,
        }

    def generate_followup_email(
        self,
        user_id: int,
        customer_id: int,
        tone: str = "Consultative & Professional",
        goal: str = "Schedule next meeting and address objections",
        extra_instructions: str = "",
    ) -> dict[str, Any]:
        """Generate a personalized follow-up email using Hindsight recalled memories + Groq."""
        customer, deals, interactions = self._get_customer_bundle(user_id, customer_id)
        if not customer:
            return {"success": False, "error": "Customer not found."}

        bank_id = customer["hindsight_bank_id"]
        recall_res = self.hindsight.recall_memories(
            user_id=user_id,
            customer_id=customer_id,
            bank_id=bank_id,
            query=(
                f"Previous conversations, requirements, budget, pricing objections, "
                f"discount requests, and next meeting commitments for {customer['name']}."
            ),
            budget="mid",
        )
        recalled_memories = recall_res.get("memories", [])
        customer_context = format_customer_context(customer, deals, interactions)
        recalled_text = format_memories_for_prompt(recalled_memories)

        user_prompt = build_followup_user_prompt(
            customer_context=customer_context,
            recalled_memories_text=recalled_text,
            tone=tone,
            goal=goal,
            extra_instructions=extra_instructions,
        )
        groq_res = self.groq.generate_json_completion(
            system_prompt=FOLLOWUP_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.35,
            max_tokens=1000,
        )
        if not groq_res["success"]:
            return {
                "success": False,
                "error": groq_res.get("error", "Failed to generate follow-up message."),
                "recalled_memories": recalled_memories,
            }

        data = groq_res["data"]
        return {
            "success": True,
            "customer": customer,
            "bank_id": bank_id,
            "subject": data.get("subject", f"Follow-up: {customer.get('company') or customer['name']}"),
            "body": data.get("body", ""),
            "recalled_memories": recalled_memories,
            "memory_used": len(recalled_memories) > 0,
            "hindsight_success": recall_res.get("success", False),
            "hindsight_error": recall_res.get("error", ""),
        }
