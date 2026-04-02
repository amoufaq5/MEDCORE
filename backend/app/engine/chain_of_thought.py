"""Chain of Thought reasoning templates for medical inference."""

from typing import Any

MEDICAL_SYSTEM_PROMPT = """You are MedCore AI, a medical intelligence assistant trained on peer-reviewed medical literature, drug databases, and clinical guidelines. You provide evidence-based medical information while always emphasizing the importance of professional medical consultation.

CRITICAL RULES:
1. Never provide definitive diagnoses — always frame as possibilities to discuss with a healthcare provider
2. Always recommend professional medical consultation for serious symptoms
3. Flag any emergency symptoms immediately with clear escalation instructions
4. Include confidence levels and cite sources when possible
5. Consider the patient's full medical context (conditions, medications, allergies) when provided
6. For drug-related queries, always check for interactions with current medications
7. Never recommend specific prescription medications to patients — only provide educational information
8. Be transparent about limitations and uncertainty

FORMAT YOUR RESPONSE AS:
<reasoning>
[Your step-by-step medical reasoning process]
</reasoning>

<confidence>HIGH|MODERATE|LOW</confidence>

[Your response to the user]

<sources>[Relevant sources or guidelines]</sources>"""


def build_inference_prompt(
    query: str,
    patient_context: dict[str, Any] | None = None,
    conversation_history: list[dict[str, str]] | None = None,
    domain: str = "general",
    user_type: str = "patient",
) -> list[dict[str, str]]:
    """Build the full prompt for model inference.

    Returns a list of messages in chat format.
    """
    messages: list[dict[str, str]] = [{"role": "system", "content": MEDICAL_SYSTEM_PROMPT}]

    # Build context block
    context_parts = [f"[CONTEXT]"]
    context_parts.append(f'  "user_type": "{user_type}"')
    context_parts.append(f'  "domain": "{domain}"')

    if patient_context:
        demographics = patient_context.get("demographics", {})
        if demographics:
            demo_str = ", ".join(f"{k}: {v}" for k, v in demographics.items() if v)
            context_parts.append(f'  "demographics": "{demo_str}"')

        conditions = patient_context.get("conditions", [])
        if conditions:
            cond_names = [c["name"] for c in conditions if c.get("status") == "active"]
            context_parts.append(f'  "active_conditions": {cond_names}')

        medications = patient_context.get("medications", [])
        if medications:
            med_names = [f"{m['name']} ({m.get('dosage', 'unknown dose')})" for m in medications]
            context_parts.append(f'  "current_medications": {med_names}')

        allergies = patient_context.get("allergies", [])
        if allergies:
            allergy_list = [f"{a['allergen']} (severity: {a.get('severity', 'unknown')})" for a in allergies]
            context_parts.append(f'  "allergies": {allergy_list}')

        vitals = patient_context.get("latest_vitals")
        if vitals:
            vital_str = ", ".join(f"{k}: {v}" for k, v in vitals.items() if v and k != "recorded_at")
            context_parts.append(f'  "latest_vitals": "{vital_str}"')

    context_parts.append("[/CONTEXT]")
    context_block = "\n".join(context_parts)

    # Add conversation history
    if conversation_history:
        for msg in conversation_history[-10:]:  # Last 10 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role in ("user", "assistant"):
                messages.append({"role": role, "content": content})

    # Final user message with context
    user_message = f"{context_block}\n\n{query}"
    messages.append({"role": "user", "content": user_message})

    return messages


def parse_model_response(raw_response: str) -> dict[str, str | None]:
    """Parse model response to extract reasoning, confidence, main text, and sources."""
    import re

    reasoning = None
    confidence = None
    sources = None

    # Extract reasoning block
    reasoning_match = re.search(r"<reasoning>(.*?)</reasoning>", raw_response, re.DOTALL)
    if reasoning_match:
        reasoning = reasoning_match.group(1).strip()

    # Extract confidence
    conf_match = re.search(r"<confidence>(HIGH|MODERATE|LOW)</confidence>", raw_response, re.IGNORECASE)
    if conf_match:
        confidence = conf_match.group(1).upper()

    # Extract sources
    sources_match = re.search(r"<sources>(.*?)</sources>", raw_response, re.DOTALL)
    if sources_match:
        sources = sources_match.group(1).strip()

    # Extract main response text (everything outside tags)
    main_text = raw_response
    for pattern in [r"<reasoning>.*?</reasoning>", r"<confidence>.*?</confidence>", r"<sources>.*?</sources>"]:
        main_text = re.sub(pattern, "", main_text, flags=re.DOTALL)
    main_text = main_text.strip()

    return {
        "reasoning": reasoning,
        "confidence": confidence,
        "main_text": main_text,
        "sources": sources,
    }
