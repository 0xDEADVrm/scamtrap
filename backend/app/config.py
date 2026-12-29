"""Settings, read once from the environment."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./scamtrap.db")
# Key for the evidence chain. It lives outside the database, so someone who can
# edit rows still cannot recompute valid hashes.
DEFAULT_KEY = "demo-key-change-me"
EVIDENCE_KEY = os.getenv("EVIDENCE_KEY", DEFAULT_KEY)
# Demo mode enables the tamper and reset endpoints.
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"
# Accept made-up phone numbers starting with 5, which Indian mobile numbers never do.
TEST_NUMBERS = os.getenv("TEST_NUMBERS", str(DEMO_MODE)).lower() == "true"
# Set when the dashboard is served over HTTPS, so the sign-in cookie is never sent without it.
HTTPS = os.getenv("HTTPS", "false").lower() == "true"
# Live chat. Without a token the Telegram connection stays off.
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_API = os.getenv("TELEGRAM_API", "https://api.telegram.org")
# Seconds to wait before answering, so a burst of messages gets one reply.
REPLY_DELAY = float(os.getenv("REPLY_DELAY", "3"))
# "offline" = built-in templates, "claude" = Claude chooses the next move.
ENGINE = os.getenv("SCAMTRAP_ENGINE", "offline").lower()
MODEL = os.getenv("SCAMTRAP_MODEL", "claude-opus-5-6")
