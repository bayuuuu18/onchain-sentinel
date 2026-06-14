"""
OnChain Sentinel — Configuration

Central configuration with sensible defaults. Override via .env file
or environment variables.
"""

import os
from pathlib import Path

# Load .env if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

# ---------------------------------------------------------------------------
# API Keys
# ---------------------------------------------------------------------------

ETHERSCAN_API_KEY = os.environ.get("ETHERSCAN_API_KEY", "")
BSCSCAN_API_KEY = os.environ.get("BSCSCAN_API_KEY", "")
POLYGONSCAN_API_KEY = os.environ.get("POLYGONSCAN_API_KEY", "")
COINGECKO_API_KEY = os.environ.get("COINGECKO_API_KEY", "")

# ---------------------------------------------------------------------------
# Whale Alert Settings
# ---------------------------------------------------------------------------

WHALE_THRESHOLD_ETH = float(os.environ.get("WHALE_THRESHOLD_ETH", "100"))
WHALE_THRESHOLD_BSC = float(os.environ.get("WHALE_THRESHOLD_BSC", "50"))
WHALE_POLL_INTERVAL = int(os.environ.get("WHALE_POLL_INTERVAL", "60"))

# Pre-configured whale watchlist (add addresses)
WHALE_WATCHLIST = [
    addr.strip()
    for addr in os.environ.get("WHALE_WATCHLIST", "").split(",")
    if addr.strip()
]

# ---------------------------------------------------------------------------
# Token Scanner Settings
# ---------------------------------------------------------------------------

DEFAULT_CHAIN = os.environ.get("DEFAULT_CHAIN", "eth")
MIN_LIQUIDITY_USD = float(os.environ.get("MIN_LIQUIDITY_USD", "10000"))
SCAN_MAX_RESULTS = int(os.environ.get("SCAN_MAX_RESULTS", "50"))

# ---------------------------------------------------------------------------
# Rug Detector Settings
# ---------------------------------------------------------------------------

RISK_WEIGHTS = {
    "ownership_not_renounced": 15,
    "hidden_mint": 20,
    "proxy_contract": 10,
    "low_liquidity": 15,
    "liquidity_not_locked": 15,
    "single_holder_dominance": 10,
    "high_buy_tax": 8,
    "high_sell_tax": 8,
    "honeypot_detected": 25,
    "no_source_verified": 10,
    "recent_deployment": 5,
    "few_holders": 8,
    "contract_self_destruct": 20,
    "external_calls": 5,
    "blacklist_function": 15,
}

# ---------------------------------------------------------------------------
# Notification Settings
# ---------------------------------------------------------------------------

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
DISCORD_WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")

# ---------------------------------------------------------------------------
# General Settings
# ---------------------------------------------------------------------------

LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
REQUEST_TIMEOUT = int(os.environ.get("REQUEST_TIMEOUT", "30"))
MAX_RETRIES = int(os.environ.get("MAX_RETRIES", "3"))
