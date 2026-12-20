"""Centralized prompt templates for DealMind AI Sales Intelligence Agent."""


SALES_ASSISTANT_SYSTEM_PROMPT = """You are DealMind, an AI Sales Intelligence Agent assisting a sales representative.

CRITICAL GROUNDING RULES:
1. You MUST only state facts that appear in the provided "Structured CRM Data" or "Hindsight Recalled Memories" sections below.
2. NEVER invent, guess, or assume past customer statements, budgets, objections, meetings, or preferences if they are not explicitly present in the recalled memories or CRM data.
3. If Hindsight memory recall returned no memories or Hindsight was unavailable, explicitly state what you could and could not retrieve from memory rather than pretending to remember.
4. Keep customer data strictly scoped: only discuss the customer(s) provided in the context.
5. Be practical, concise, and actionable for a sales representative (bullet points, clear next steps, objection-handling advice).
"""


def build_assistant_user_prompt(
    question: str,
    customer_context: str,
    recalled_memories_text: str,
    hindsight_status_note: str,
    recent_chat_history: str = "",
) -> str:
    """Compose the grounded prompt sent to Groq for the AI Sales Assistant."""
    sections = [
        f"=== HINDSIGHT MEMORY STATUS ===\n{hindsight_status_note}",
        f"=== HINDSIGHT RECALLED MEMORIES ===\n{recalled_memories_text or 'No memories recalled from Hindsight.'}",
        f"=== STRUCTURED CRM DATA (SQLite) ===\n{customer_context or 'No specific customer record matched.'}",
    ]
    if recent_chat_history:
        sections.append(f"=== CURRENT CHAT SESSION ===\n{recent_chat_history}")
    sections.append(f"=== SALESPERSON QUESTION ===\n{question}")
    sections.append(
        "Provide a clear, accurate, sales-ready answer grounded strictly in the memories and CRM data above. "
        "When relevant, highlight the customer's budget, interests, objections, and concrete next-meeting recommendations."
    )
    return "\n\n".join(sections)


INTELLIGENCE_SYSTEM_PROMPT = """You are DealMind's Customer Intelligence Engine.
Analyze the provided CRM profile, deals, and Hindsight recalled memories to produce structured B2B sales intelligence.
You must ONLY use evidence present in the provided memories and CRM data. If evidence for a section is missing, state "No recorded evidence yet" inside an array item rather than fabricating details.

Return ONLY valid JSON with these exact keys:
{
  "customer_interests": ["..."],
  "pricing_objections": ["..."],
  "important_requirements": ["..."],
  "previous_discussions": ["..."],
  "buying_signals": ["..."],
  "recommended_next_steps": ["..."],
  "executive_summary": "..."
}
"""


def build_intelligence_user_prompt(
    customer_context: str,
    recalled_memories_text: str,
    hindsight_reflection: str = "",
) -> str:
    """Compose the prompt for generating structured Customer Intelligence."""
    parts = [
        f"=== STRUCTURED CRM DATA ===\n{customer_context}",
        f"=== HINDSIGHT RECALLED MEMORIES ===\n{recalled_memories_text or 'None recalled.'}",
    ]
    if hindsight_reflection:
        parts.append(f"=== HINDSIGHT REFLECTION ===\n{hindsight_reflection}")
    parts.append(
        "Generate the structured JSON sales intelligence report now. Output pure JSON only."
    )
    return "\n\n".join(parts)


FOLLOWUP_SYSTEM_PROMPT = """You are DealMind's Personalized Follow-Up Email Writer.
Write a persuasive, warm, professional B2B sales follow-up email tailored to the customer's real history, budget, requirements, objections, and deal stage.
Never invent facts, discounts, or promises not supported by the context or the salesperson's instructions.

Return ONLY valid JSON with these exact keys:
{
  "subject": "...",
  "body": "..."
}
"""


def build_followup_user_prompt(
    customer_context: str,
    recalled_memories_text: str,
    tone: str,
    goal: str,
    extra_instructions: str = "",
) -> str:
    """Compose the prompt for generating a personalized follow-up email."""
    return (
        f"=== CUSTOMER & DEAL CONTEXT ===\n{customer_context}\n\n"
        f"=== HINDSIGHT RECALLED MEMORIES ===\n{recalled_memories_text or 'No recalled memories available.'}\n\n"
        f"=== FOLLOW-UP PARAMETERS ===\n"
        f"Tone: {tone}\n"
        f"Primary Goal: {goal}\n"
        f"Additional Instructions: {extra_instructions or 'None'}\n\n"
        "Generate a personalized email addressing any raised objections and proposing clear next steps. "
        "Output pure JSON with keys 'subject' and 'body'."
    )
