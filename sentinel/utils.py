"""
OnChain Sentinel — Shared Utilities

Common helpers used across all sentinel modules: API clients,
rate limiting, formatting, address validation, and logging.
"""

import os
import sys
import time
import json
import logging
import re
from typing import Optional, Dict, Any, List
from datetime import datetime

try:
    import requests
except ImportError:
    requests = None

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configure and return the sentinel logger."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    logger = logging.getLogger("sentinel")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        fmt = logging.Formatter(
            "[%(asctime)s] %(levelname)-8s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    logger.setLevel(log_level)
    return logger


logger = setup_logging()

# ---------------------------------------------------------------------------
# Address helpers
# ---------------------------------------------------------------------------

ETH_ADDRESS_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")


def is_valid_address(address: str) -> bool:
    """Check if a string is a valid Ethereum-style address."""
    return bool(ETH_ADDRESS_RE.match(address))


def checksum_address(address: str) -> str:
    """Return a checksummed address (simple implementation).

    For full EIP-55 compliance, use web3's to_checksum_address.
    """
    if not is_valid_address(address):
        raise ValueError(f"Invalid address: {address}")
    return address  # APIs accept lowercase; web3 handles checksumming


# ---------------------------------------------------------------------------
# Rate-limited HTTP client
# ---------------------------------------------------------------------------

class APIClient:
    """Simple HTTP client with built-in rate limiting and retry."""

    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        rate_limit: float = 0.25,  # seconds between requests
        max_retries: int = 3,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.rate_limit = rate_limit
        self.max_retries = max_retries
        self._last_request = 0.0

    def _wait_for_rate_limit(self):
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self._last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self._last_request = time.time()

    def get(
        self,
        endpoint: str = "",
        params: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Make a GET request with rate limiting and retries.

        Args:
            endpoint: URL path appended to base_url.
            params: Query parameters.

        Returns:
            Parsed JSON response.

        Raises:
            RuntimeError: After exhausting retries.
        """
        if requests is None:
            raise RuntimeError("requests library not installed. Run: pip install requests")

        url = f"{self.base_url}/{endpoint}".rstrip("/")
        params = params or {}
        if self.api_key:
            params.setdefault("apikey", self.api_key)

        for attempt in range(1, self.max_retries + 1):
            self._wait_for_rate_limit()
            try:
                resp = requests.get(url, params=params, timeout=30)
                resp.raise_for_status()
                return resp.json()
            except requests.exceptions.RequestException as exc:
                logger.warning(
                    "Request failed (attempt %d/%d): %s",
                    attempt, self.max_retries, exc,
                )
                if attempt == self.max_retries:
                    raise RuntimeError(
                        f"API request failed after {self.max_retries} attempts: {exc}"
                    ) from exc
                time.sleep(2 ** attempt)
        return {}


# ---------------------------------------------------------------------------
# Etherscan-family helpers
# ---------------------------------------------------------------------------

def get_etherscan_client(chain: str = "eth") -> APIClient:
    """Return an APIClient for the requested Etherscan-family explorer.

    Args:
        chain: One of 'eth', 'bsc', 'polygon', 'arbitrum', 'base'.

    Returns:
        Configured APIClient instance.
    """
    chain = chain.lower()
    configs = {
        "eth":      ("https://api.etherscan.io/api",       "ETHERSCAN_API_KEY"),
        "bsc":      ("https://api.bscscan.com/api",        "BSCSCAN_API_KEY"),
        "polygon":  ("https://api.polygonscan.com/api",    "POLYGONSCAN_API_KEY"),
        "arbitrum": ("https://api.arbiscan.io/api",        "ARBITRUMSCAN_API_KEY"),
        "base":     ("https://api.basescan.org/api",       "BASESCAN_API_KEY"),
    }

    if chain not in configs:
        raise ValueError(f"Unsupported chain: {chain}. Choose from {list(configs.keys())}")

    base_url, env_key = configs[chain]
    api_key = os.environ.get(env_key, os.environ.get("ETHERSCAN_API_KEY", ""))
    if not api_key:
        logger.warning("No API key found for %s. Set %s in your .env file.", chain, env_key)

    return APIClient(base_url=base_url, api_key=api_key)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def wei_to_eth(wei: int) -> float:
    """Convert wei to ETH."""
    return wei / 1e18


def format_usd(value: float) -> str:
    """Format a number as USD."""
    if value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"${value / 1_000:.2f}K"
    return f"${value:,.2f}"


def format_token_amount(amount: float, decimals: int = 18) -> str:
    """Format a token amount with appropriate precision."""
    if amount == 0:
        return "0"
    if amount < 0.000001:
        return f"{amount:.2e}"
    if amount < 1:
        return f"{amount:.6f}"
    if amount < 1_000_000:
        return f"{amount:,.2f}"
    return f"{amount:,.0f}"


def short_address(address: str) -> str:
    """Return shortened address like 0xAbCd...1234."""
    if len(address) < 10:
        return address
    return f"{address[:6]}...{address[-4:]}"


def timestamp_to_str(ts: int) -> str:
    """Convert Unix timestamp to human-readable string."""
    return datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S UTC")


# ---------------------------------------------------------------------------
# Risk helpers
# ---------------------------------------------------------------------------

def risk_label(score: float) -> str:
    """Convert a 0-100 risk score to a human label."""
    if score <= 15:
        return "🟢 SAFE"
    elif score <= 35:
        return "🟡 LOW RISK"
    elif score <= 55:
        return "🟠 MEDIUM RISK"
    elif score <= 75:
        return "🔴 HIGH RISK"
    else:
        return "💀 CRITICAL"


def print_banner(title: str):
    """Print a formatted banner to stdout."""
    width = 60
    print("\n" + "=" * width)
    print(f"  {title}")
    print("=" * width + "\n")


def save_json(data: Any, filepath: str):
    """Save data to a JSON file."""
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2, default=str)
    logger.info("Results saved to %s", filepath)


def load_json(filepath: str) -> Any:
    """Load data from a JSON file."""
    with open(filepath, "r") as f:
        return json.load(f)
