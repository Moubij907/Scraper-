import re

# ── Search queries — edit this list to change what gets scraped ────────────────
SEARCHES = [
    "electrician in London",
    "electrician in Manchester",
]

MAX_LEADS_PER_SEARCH = 100
OUTPUT_FILE          = "all_leads.xlsx"
PARALLEL_TABS        = 5   # Increase to 8 on a fast machine

# ── Free API keys — sign up and paste here (leave blank to skip) ───────────────
HUNTER_API_KEY     = ""   # https://hunter.io  — 25 free/month
SNOV_CLIENT_ID     = ""   # https://snov.io    — 50 free/month
SNOV_CLIENT_SECRET = ""

# ── Email filtering ────────────────────────────────────────────────────────────
JUNK_PATTERNS = [
    'example', 'domain', 'sentry', 'wix', '@2x', '.png', '.jpg', '.gif',
    '.svg', 'icon', 'noreply', 'no-reply', 'privacy@', 'support@google',
    'wordpress', 'jquery', 'schema', 'email@', 'test@', 'user@', 'name@',
    'your@', 'info@example', 'hello@example', 'abuse@', 'postmaster@',
    'webmaster@', '.min.', 'cdn.', 'static.', 'assets.'
]

CONTACT_PATHS = [
    '/', '/contact', '/contact-us', '/contacts', '/get-in-touch',
    '/about', '/about-us', '/team', '/our-team', '/staff',
    '/reach-us', '/hire-us', '/enquiry', '/enquiries',
]

# Detects obfuscated emails like "info [at] domain [dot] com"
OBFUSCATED_EMAIL_RE = re.compile(
    r'([a-zA-Z0-9._%+\-]+)\s*[\[\({\s]?\s*(?:at|AT|@)\s*[\]\)}\s]?\s*'
    r'([a-zA-Z0-9.\-]+)\s*[\[\({\s]?\s*(?:dot|DOT|\.)\s*[\]\)}\s]?\s*'
    r'([a-zA-Z]{2,})',
    re.IGNORECASE,
)
