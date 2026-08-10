def determine_pitch_type(has_website: bool) -> str:
    return "Website Build" if not has_website else "Marketing / More Leads"


def compute_lead_score(has_website: bool, website_issues: str, rating: str | None, review_count: str | None) -> int:
    score = 0.0

    if not has_website:
        score += 40
    elif website_issues not in ("Looks solid", "Could not check", "N/A"):
        score += 20

    try:
        rc = int(str(review_count).replace(",", "")) if review_count else 0
    except ValueError:
        rc = 0
    score += min(rc, 100) / 5

    try:
        r = float(rating) if rating else 0.0
    except ValueError:
        r = 0.0
    score += r * 4

    return round(min(score, 100))
