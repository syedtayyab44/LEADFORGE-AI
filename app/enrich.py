import httpx
from .config import get_settings

async def ai_categorize(company: str, snippet: str, requested_category: str) -> str:
    s = get_settings()
    prompt = ("Classify this business into one short industry category. Use only supplied evidence; "
              "if unclear return Uncategorized. Return only the category.\n"
              f"Requested category: {requested_category}\nCompany: {company}\nEvidence: {snippet[:1800]}")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            if s.ai_provider == "openai" and s.openai_api_key:
                r = await client.post("https://api.openai.com/v1/chat/completions",
                    headers={"Authorization":f"Bearer {s.openai_api_key}"},
                    json={"model":s.openai_model,"messages":[{"role":"user","content":prompt}],"temperature":0})
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"].strip()[:120]
            if s.ai_provider == "anthropic" and s.anthropic_api_key:
                r = await client.post("https://api.anthropic.com/v1/messages",
                    headers={"x-api-key":s.anthropic_api_key,"anthropic-version":"2023-06-01","content-type":"application/json"},
                    json={"model":s.anthropic_model,"max_tokens":60,"messages":[{"role":"user","content":prompt}]})
                r.raise_for_status()
                return r.json()["content"][0]["text"].strip()[:120]
            if s.ai_provider == "gemini" and s.gemini_api_key:
                r = await client.post(f"https://generativelanguage.googleapis.com/v1beta/models/{s.gemini_model}:generateContent",
                    params={"key":s.gemini_api_key}, json={"contents":[{"parts":[{"text":prompt}]}]})
                r.raise_for_status()
                return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()[:120]
    except Exception:
        pass
    return requested_category or "Uncategorized"
