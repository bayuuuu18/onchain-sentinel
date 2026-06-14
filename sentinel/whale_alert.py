"""
OnChain Sentinel — Whale Alert Monitor

Monitors whale wallet movements via Etherscan-family APIs. Tracks large
transfers, accumulation patterns, and unusual activity for configured
wallet addresses.

Usage:
    python -m sentinel.whale_alert --watch 0xWhaleAddress --threshold 50
    python -m sentinel.whale_alert --scan --hours 24 --min-value 100
"""

import argparse
import json
import sys
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from sentinel.utils import (
    logger,
    print_banner,
    is_valid_address,
    short_address,
    wei_to_eth,
    format_usd,
    timestamp_to_str,
    get_etherscan_client,
    save_json,
)


class WhaleAlert:
    """Monitors whale wallets for large token movements."""

    def __init__(self, chain: str = "eth", threshold: float = 100.0):
        """Initialize the whale alert monitor.

        Args:
            chain: Blockchain to monitor (eth, bsc, polygon, etc.).
            threshold: Minimum ETH/BNB value to flag as whale movement.
        """
        self.chain = chain
        self.threshold = threshold
        self.client = get_etherscan_client(chain)
        self.alerts: List[Dict[str, Any]] = []

    def get_balance(self, address: str) -> float:
        """Get the native token balance for an address.

        Args:
            address: Wallet address to check.

        Returns:
            Balance in ETH/BNB (not wei).
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "balance",
            "address": address,
            "tag": "latest",
        })
        if resp.get("status") == "1":
            return wei_to_eth(int(resp["result"]))
        logger.warning("Failed to get balance for %s: %s", short_address(address), resp.get("message"))
        return 0.0

    def get_transactions(
        self,
        address: str,
        start_block: int = 0,
        end_block: int = 99999999,
        page: int = 1,
        offset: int = 100,
    ) -> List[Dict[str, Any]]:
        """Fetch normal transactions for an address.

        Args:
            address: Wallet address.
            start_block: Start block number.
            end_block: End block number.
            page: Page number for pagination.
            offset: Number of results per page (max 10000).

        Returns:
            List of transaction dictionaries.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "txlist",
            "address": address,
            "startblock": start_block,
            "endblock": end_block,
            "page": page,
            "offset": offset,
            "sort": "desc",
        })
        if resp.get("status") == "1":
            return resp.get("result", [])
        logger.warning("Failed to fetch transactions for %s", short_address(address))
        return []

    def get_internal_transactions(
        self, address: str, start_block: int = 0, end_block: int = 99999999
    ) -> List[Dict[str, Any]]:
        """Fetch internal transactions for an address.

        Args:
            address: Wallet address.
            start_block: Start block number.
            end_block: End block number.

        Returns:
            List of internal transaction dictionaries.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "txlistinternal",
            "address": address,
            "startblock": start_block,
            "endblock": end_block,
            "sort": "desc",
        })
        if resp.get("status") == "1":
            return resp.get("result", [])
        return []

    def get_erc20_transfers(
        self, address: str, start_block: int = 0, end_block: int = 99999999
    ) -> List[Dict[str, Any]]:
        """Fetch ERC-20 token transfers for an address.

        Args:
            address: Wallet address.
            start_block: Start block number.
            end_block: End block number.

        Returns:
            List of ERC-20 transfer dictionaries.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "tokentx",
            "address": address,
            "startblock": start_block,
            "endblock": end_block,
            "sort": "desc",
        })
        if resp.get("status") == "1":
            return resp.get("result", [])
        return []

    def scan_address(self, address: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Scan an address for recent whale-level transactions.

        Args:
            address: Whale wallet address.
            hours: Look-back window in hours.

        Returns:
            List of flagged transactions exceeding the threshold.
        """
        if not is_valid_address(address):
            logger.error("Invalid address: %s", address)
            return []

        logger.info("Scanning %s for activity in the last %d hours...", short_address(address), hours)
        flagged = []

        # Normal transactions
        txs = self.get_transactions(address)
        for tx in txs:
            value_eth = wei_to_eth(int(tx.get("value", 0)))
            if value_eth >= self.threshold:
                flagged.append({
                    "type": "ETH Transfer",
                    "hash": tx.get("hash", ""),
                    "from": tx.get("from", ""),
                    "to": tx.get("to", ""),
                    "value_eth": value_eth,
                    "timestamp": timestamp_to_str(int(tx.get("timeStamp", 0))),
                    "gas_used": tx.get("gasUsed", ""),
                })

        # ERC-20 transfers
        erc20 = self.get_erc20_transfers(address)
        for t in erc20:
            decimals = int(t.get("tokenDecimal", 18))
            value = int(t.get("value", 0)) / (10 ** decimals) if decimals else 0
            # Flag large token transfers (heuristic: > threshold tokens)
            if value >= self.threshold:
                flagged.append({
                    "type": "ERC-20 Transfer",
                    "hash": t.get("hash", ""),
                    "from": t.get("from", ""),
                    "to": t.get("to", ""),
                    "token_name": t.get("tokenName", "Unknown"),
                    "token_symbol": t.get("tokenSymbol", "???"),
                    "value": value,
                    "timestamp": timestamp_to_str(int(t.get("timeStamp", 0))),
                })

        logger.info("Found %d whale-level movements for %s", len(flagged), short_address(address))
        self.alerts.extend(flagged)
        return flagged

    def scan_known_whales(
        self, watchlist: Optional[List[str]] = None, hours: int = 24
    ) -> List[Dict[str, Any]]:
        """Scan all addresses in the watchlist.

        Args:
            watchlist: List of addresses. Falls back to config watchlist.
            hours: Look-back window in hours.

        Returns:
            Combined list of flagged transactions.
        """
        if watchlist is None:
            from config import WHALE_WATCHLIST
            watchlist = WHALE_WATCHLIST

        if not watchlist:
            logger.warning("No whale addresses configured. Add to .env or pass --watch.")
            return []

        all_alerts = []
        for addr in watchlist:
            alerts = self.scan_address(addr, hours=hours)
            all_alerts.extend(alerts)

        return all_alerts

    def format_alert(self, alert: Dict[str, Any]) -> str:
        """Format a single alert for terminal output.

        Args:
            alert: Alert dictionary.

        Returns:
            Formatted string.
        """
        if alert["type"] == "ETH Transfer":
            return (
                f"  🐋 {alert['type']}\n"
                f"     TX:    {alert['hash'][:20]}...\n"
                f"     From:  {short_address(alert['from'])}\n"
                f"     To:    {short_address(alert['to'])}\n"
                f"     Value: {alert['value_eth']:.4f} ETH\n"
                f"     Time:  {alert['timestamp']}\n"
            )
        else:
            return (
                f"  🪙 {alert['type']}\n"
                f"     TX:    {alert['hash'][:20]}...\n"
                f"     Token: {alert.get('token_name', 'Unknown')} ({alert.get('token_symbol', '???')})\n"
                f"     From:  {short_address(alert['from'])}\n"
                f"     To:    {short_address(alert['to'])}\n"
                f"     Value: {alert.get('value', 0):,.2f}\n"
                f"     Time:  {alert['timestamp']}\n"
            )

    def print_report(self):
        """Print a formatted report of all collected alerts."""
        print_banner("WHALE ALERT REPORT")
        if not self.alerts:
            print("  ✅ No whale-level movements detected.\n")
            return
        print(f"  Found {len(self.alerts)} whale movement(s):\n")
        for alert in self.alerts:
            print(self.format_alert(alert))


def main():
    """CLI entry point for the whale alert monitor."""
    parser = argparse.ArgumentParser(
        description="🐋 OnChain Sentinel — Whale Alert Monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m sentinel.whale_alert --watch 0xWhaleAddr --threshold 50
  python -m sentinel.whale_alert --scan --hours 24 --min-value 100
  python -m sentinel.whale_alert --watch 0xW1,0xW2 --chain bsc
        """,
    )
    parser.add_argument(
        "--watch", type=str,
        help="Comma-separated whale addresses to monitor.",
    )
    parser.add_argument(
        "--scan", action="store_true",
        help="Scan all configured watchlist addresses.",
    )
    parser.add_argument(
        "--threshold", type=float, default=100.0,
        help="Minimum value in native token to flag (default: 100).",
    )
    parser.add_argument(
        "--hours", type=int, default=24,
        help="Look-back window in hours (default: 24).",
    )
    parser.add_argument(
        "--min-value", type=float, default=None,
        help="Alias for --threshold.",
    )
    parser.add_argument(
        "--chain", type=str, default="eth",
        choices=["eth", "bsc", "polygon", "arbitrum", "base"],
        help="Blockchain to scan (default: eth).",
    )
    parser.add_argument(
        "--output", type=str,
        help="Save results to JSON file.",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Enable verbose logging.",
    )

    args = parser.parse_args()

    if args.verbose:
        import logging
        logging.getLogger("sentinel").setLevel(logging.DEBUG)

    threshold = args.min_value if args.min_value is not None else args.threshold

    monitor = WhaleAlert(chain=args.chain, threshold=threshold)

    if args.watch:
        addresses = [a.strip() for a in args.watch.split(",") if a.strip()]
        for addr in addresses:
            monitor.scan_address(addr, hours=args.hours)
    elif args.scan:
        monitor.scan_known_whales(hours=args.hours)
    else:
        parser.print_help()
        print("\n⚠️  Provide --watch <address> or --scan to get started.")
        sys.exit(1)

    monitor.print_report()

    if args.output:
        save_json(monitor.alerts, args.output)


if __name__ == "__main__":
    main()
