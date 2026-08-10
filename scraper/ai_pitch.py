import os

from config import AI_PITCH_MODEL, AI_PITCH_TIMEOUT

_PROMPT_TEMPLATE = """You are writing a short, personalized cold-outreach pitch to a local business.
Pitch type: {pitch_type}
Company profile (JSON): {profile_json}

Write no more than 3 sentences. Be specific to what's in the profile (name, category, or an
observation about their online presence) rather than generic. No greeting, no signature —
just the pitch body."""


async def generate_ai_pitch(company_profile_json: str, pitch_type: str) -> str:
    """Best-effort: returns "" if ANTHROPIC_API_KEY isn't set or the call fails/times out."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        return ""

    try:
        import anthropic
    except ImportError:
        return ""

    try:
        client = anthropic.AsyncAnthropic(api_key=api_key)
        response = await client.messages.create(
            model=AI_PITCH_MODEL,
            max_tokens=200,
            timeout=AI_PITCH_TIMEOUT,
            messages=[{
                "role": "user",
                "content": _PROMPT_TEMPLATE.format(pitch_type=pitch_type, profile_json=company_profile_json),
            }],
        )
        return response.content[0].text.strip()
    except Exception:
        return ""
