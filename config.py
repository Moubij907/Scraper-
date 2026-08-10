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

# ── Website issue checks ────────────────────────────────────────────────────────
WEBSITE_CHECK_TIMEOUT_MS = 10000   # timeout for homepage fetch when checking website issues
SLOW_SITE_THRESHOLD_SEC  = 3.0     # load time above this counts as a "slow site" issue
ANALYTICS_MARKERS = ['gtag', 'googletagmanager', 'google-analytics', 'fbq(']

# ── Company Profile enrichment ───────────────────────────────────────────────────
ENABLE_COMPANY_PROFILE = True       # set False to skip profile scraping for faster runs
SERVICE_PATHS = ['/services', '/our-services', '/products', '/what-we-do']
SOCIAL_DOMAINS = {
    "facebook":  ["facebook.com"],
    "instagram": ["instagram.com"],
    "linkedin":  ["linkedin.com/company"],
    "twitter":   ["twitter.com", "x.com"],
    "tiktok":    ["tiktok.com"],
}

# ── Rich Company Profile enrichment ─────────────────────────────────────────────
ENABLE_RICH_PROFILE      = True    # review snippets, photo count, years-in-business estimate
REVIEW_SNIPPET_COUNT     = 3
REVIEW_SNIPPET_MAX_CHARS = 120

# ── Email recovery via social pages (no-website leads) ──────────────────────────
# Best-effort — Facebook/Instagram block headless browsers often, so expect gaps.
ENABLE_SOCIAL_EMAIL_RECOVERY = False
SOCIAL_LOOKUP_DELAY_SEC      = 2.5   # pause between lookup attempts to reduce blocking
SOCIAL_LOOKUP_MAX_RETRIES    = 2
SOCIAL_SEARCH_ENGINE_URL     = "https://duckduckgo.com/html/?q="

# ── Website "what needs updating" summary ───────────────────────────────────────
ENABLE_UPDATE_SUMMARY = True

# ── AI-generated outreach pitch ──────────────────────────────────────────────────
ENABLE_AI_PITCH  = False           # calls the Anthropic API per lead — set ANTHROPIC_API_KEY to use
AI_PITCH_MODEL   = "claude-sonnet-5"
AI_PITCH_TIMEOUT = 15
