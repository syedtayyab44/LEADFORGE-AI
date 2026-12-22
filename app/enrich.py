async def ai_categorize(company: str, snippet: str, requested_category: str) -> str:
    """Keep categorization keyless and evidence-safe.

    The search result title/snippet are not enough to justify an AI-generated
    industry label, so the user-selected category is retained as the category.
    """
    return (requested_category or "Uncategorized").strip()[:120]
