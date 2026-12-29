"""Settings, read once from the environment."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./scamtrap.db")
# Key for the evidence chain. It lives outside the database, so someone who can
# edit rows still cannot recompute valid hashes.
DEFAULT_KEY = "demo-key-change-me"
EVIDENCE_KEY = os.getenv("EVIDENCE_KEY", DEFAULT_KEY)
# Demo mode enables the tamper/reset endpoints and accepts simulated phone
# numbers starting with 5, which Indian mobile numbers never do.
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"
# "offline" = built-in templates, "claude" = Claude writes the replies.
ENGINE = os.getenv("SCAMTRAP_ENGINE", "offline").lower()
MODEL = os.getenv("SCAMTRAP_MODEL", "claude-opus-5-6")
