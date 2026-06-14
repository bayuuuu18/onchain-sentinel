"""
OnChain Sentinel — Portfolio Risk Analyzer

DeFi-native portfolio risk analysis. Evaluates wallet holdings across
multiple chains, assesses diversification, protocol risk tiers, and
generates an overall risk score.

Usage:
    python -m sentinel.portfolio_risk --wallets 0xWallet1,0xWallet2
    python -m sentinel.portfolio_risk --wallets 0xWallet --format markdown --output report.md
"""

import argparse
import json
import sys
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

from sentinel.utils import (
    logger,
    print_banner,
    is_valid_address,
    short_address,
    wei_to_eth,
    format_usd,
    format_token_amount,
    timestamp_to_str,
    risk_label,
    get_etherscan_client,
    save_json,
)


# ---------------------------------------------------------------------------
# Protocol risk tiers (curated — extend as needed)
# ---------------------------------------------------------------------------

PROTOCOL_RISK_TIERS = {
    # Tier 1: Blue chip — lowest risk
    "tier1": {
        "protocols": ["aave", "compound", "maker", "uniswap", "lido", "curve"],
        "label": "Blue Chip",
        "risk_weight": 0.1,
        "color": "🟢",
    },
    # Tier 2: Established
    "tier2": {
        "protocols": ["convex", "yearn", "balancer", "sushiswap", "1inch", "rocket-pool", "frax"],
        "label": "Established",
        "risk_weight": 0.3,
        "color": "🟡",
    },
    # Tier 3: Growing
    "tier3": {
        "protocols": ["gmx", "radiant", "pendle", "eigenlayer", "ethena"],
        "label": "Growing",
        "risk_weight": 0.5,
        "color": "🟠",
    },
    # Tier 4: Experimental
    "tier4": {
        "protocols": [],
        "label": "Experimental",
        "risk_weight": 0.8,
        "color": "🔴",
    },
}


class PortfolioRisk:
    """DeFi portfolio risk analyzer."""

    def __init__(self, chains: Optional[List[str]] = None):
        """Initialize the portfolio risk analyzer.

        Args:
            chains: List of chains to analyze. Defaults to ['eth'].
        """
        self.chains = chains or ["eth"]
        self.clients = {chain: get_etherscan_client(chain) for chain in self.chains}

    def get_eth_balance(self, wallet: str, chain: str = "eth") -> Dict[str, Any]:
        """Get native token balance for a wallet.

        Args:
            wallet: Wallet address.
            chain: Blockchain name.

        Returns:
            Balance info dictionary.
        """
        client = self.clients.get(chain) or get_etherscan_client(chain)
        resp = client.get("", {
            "module": "account",
            "action": "balance",
            "address": wallet,
            "tag": "latest",
        })
        if resp.get("status") == "1":
            balance_wei = int(resp["result"])
            return {
                "token": chain.upper() if chain != "eth" else "ETH",
                "balance": wei_to_eth(balance_wei),
                "balance_wei": balance_wei,
            }
        return {"token": "ETH", "balance": 0.0, "balance_wei": 0}

    def get_erc20_balances(self, wallet: str, chain: str = "eth") -> List[Dict[str, Any]]:
        """Get all ERC-20 token balances for a wallet.

        Note: Uses tokentx to discover tokens, then checks latest balance.

        Args:
            wallet: Wallet address.
            chain: Blockchain name.

        Returns:
            List of token balance dictionaries.
        """
        client = self.clients.get(chain) or get_etherscan_client(chain)
        resp = client.get("", {
            "module": "account",
            "action": "tokentx",
            "address": wallet,
            "page": 1,
            "offset": 500,
            "sort": "desc",
        })

        if resp.get("status") != "1":
            return []

        # Discover unique tokens
        tokens: Dict[str, Dict[str, Any]] = {}
        for tx in resp.get("result", []):
            contract = tx.get("contractAddress", "").lower()
            if contract and contract not in tokens:
                tokens[contract] = {
                    "contract": contract,
                    "name": tx.get("tokenName", "Unknown"),
                    "symbol": tx.get("tokenSymbol", "???"),
                    "decimals": int(tx.get("tokenDecimal", 18)),
                    "latest_transfer_value": 0,
                }

        return list(tokens.values())

    def get_recent_transactions(self, wallet: str, chain: str = "eth", days: int = 30) -> List[Dict[str, Any]]:
        """Fetch recent transactions for activity analysis.

        Args:
            wallet: Wallet address.
            chain: Blockchain name.
            days: Number of days to look back.

        Returns:
            List of transaction dictionaries.
        """
        client = self.clients.get(chain) or get_etherscan_client(chain)
        resp = client.get("", {
            "module": "account",
            "action": "txlist",
            "address": wallet,
            "startblock": 0,
            "endblock": 99999999,
            "page": 1,
            "offset": 100,
            "sort": "desc",
        })

        if resp.get("status") != "1":
            return []

        cutoff = int(time.time()) - (days * 86400)
        return [tx for tx in resp.get("result", []) if int(tx.get("timeStamp", 0)) >= cutoff]

    def classify_protocol(self, contract_address: str) -> Dict[str, Any]:
        """Classify a contract into a protocol risk tier.

        Args:
            contract_address: Contract address.

        Returns:
            Protocol classification dictionary.
        """
        # In production, this would use a mapping database or API.
        # For now, return unknown/experimental.
        for tier_key, tier_info in PROTOCOL_RISK_TIERS.items():
            # Would match against known contract addresses
            pass

        return {
            "protocol": "unknown",
            "tier": "tier4",
            "label": "Unknown",
            "risk_weight": 0.8,
            "color": "🔴",
        }

    def calculate_diversification(self, holdings: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate portfolio diversification metrics.

        Args:
            holdings: List of holding dictionaries.

        Returns:
            Diversification analysis.
        """
        if not holdings:
            return {
                "score": 0,
                "rating": "No Holdings",
                "token_count": 0,
                "concentration_risk": "N/A",
            }

        total_value = sum(h.get("estimated_value_usd", 0) for h in holdings)

        if total_value == 0:
            return {
                "score": 50,
                "rating": "Unknown",
                "token_count": len(holdings),
                "concentration_risk": "Unknown",
            }

        # Calculate HHI (Herfindahl-Hirschman Index) for concentration
        hhi = 0
        for h in holdings:
            share = h.get("estimated_value_usd", 0) / total_value if total_value > 0 else 0
            hhi += share ** 2

        # Convert HHI to diversification score (0-100, higher = more diversified)
        # HHI ranges from 1/n (perfectly diversified) to 1 (single asset)
        div_score = max(0, min(100, int((1 - hhi) * 100)))

        if div_score >= 80:
            rating = "🟢 Well Diversified"
        elif div_score >= 60:
            rating = "🟡 Moderate"
        elif div_score >= 40:
            rating = "🟠 Concentrated"
        else:
            rating = "🔴 Highly Concentrated"

        return {
            "score": div_score,
            "rating": rating,
            "token_count": len(holdings),
            "hhi": round(hhi, 4),
            "concentration_risk": "High" if hhi > 0.25 else "Medium" if hhi > 0.15 else "Low",
        }

    def analyze_wallet(self, wallet: str, chain: str = "eth") -> Dict[str, Any]:
        """Perform full portfolio risk analysis on a wallet.

        Args:
            wallet: Wallet address.
            chain: Primary chain.

        Returns:
            Portfolio risk analysis report.
        """
        if not is_valid_address(wallet):
            return {"error": f"Invalid address: {wallet}", "wallet": wallet}

        logger.info("Analyzing portfolio risk for %s on %s...", short_address(wallet), chain)

        report: Dict[str, Any] = {
            "wallet": wallet,
            "chain": chain,
            "analysis_time": timestamp_to_str(int(time.time())),
            "overall_risk_score": 0,
            "risk_level": "",
            "holdings": [],
            "activity": {},
            "diversification": {},
            "flags": [],
            "recommendations": [],
        }

        # 1. Native token balance
        native = self.get_eth_balance(wallet, chain)
        report["native_balance"] = native

        # 2. ERC-20 holdings
        tokens = self.get_erc20_balances(wallet, chain)
        report["token_count"] = len(tokens)

        # 3. Recent activity
        recent_txs = self.get_recent_transactions(wallet, chain, days=30)
        report["activity"] = {
            "tx_count_30d": len(recent_txs),
            "unique_contracts_30d": len(set(
                tx.get("to", "").lower() for tx in recent_txs if tx.get("to")
            )),
        }

        # 4. Diversification
        # For each token, estimate a holding entry
        holdings = []
        for token in tokens[:20]:  # Limit to top 20 for analysis
            holding = {
                "token": token["symbol"],
                "name": token["name"],
                "contract": token["contract"],
                "estimated_value_usd": 0,  # Would need price API
            }
            # Classify protocol risk
            protocol_info = self.classify_protocol(token["contract"])
            holding["protocol_risk"] = protocol_info
            holdings.append(holding)

        report["holdings"] = holdings
        report["diversification"] = self.calculate_diversification(holdings)

        # 5. Risk scoring
        risk_score = 0

        # Activity-based risk
        if report["activity"]["tx_count_30d"] > 100:
            report["flags"].append("HIGH_ACTIVITY — Many transactions (possible bot/MEV)")
            risk_score += 10

        # Diversification risk
        div = report["diversification"]
        if div["score"] < 40:
            risk_score += 15
            report["flags"].append(f"CONCENTRATED PORTFOLIO (diversification: {div['score']}/100)")

        # Token count risk (very few = risky, very many = scattered)
        if report["token_count"] > 50:
            report["flags"].append("MANY TOKENS — Possible dust/spam tokens")
            risk_score += 5
        elif report["token_count"] == 0 and native.get("balance", 0) < 0.01:
            report["flags"].append("EMPTY WALLET")
            risk_score += 0  # Not a risk per se

        # Unknown protocol exposure
        unknown_count = sum(1 for h in holdings if h.get("protocol_risk", {}).get("tier") == "tier4")
        if unknown_count > 5:
            risk_score += unknown_count * 2
            report["flags"].append(f"{unknown_count} UNKNOWN PROTOCOL INTERACTIONS")

        # Recommendations
        if div["score"] < 50:
            report["recommendations"].append("Diversify across more tokens/protocols")
        if unknown_count > 3:
            report["recommendations"].append("Review interactions with unknown protocols")
        if report["activity"]["tx_count_30d"] > 200:
            report["recommendations"].append("High activity — review for MEV/bot exposure")
        report["recommendations"].append("Consider hardware wallet for large holdings")

        report["overall_risk_score"] = min(risk_score, 100)
        report["risk_level"] = risk_label(report["overall_risk_score"])

        logger.info("Portfolio analysis complete — %s", report["risk_level"])
        return report

    def analyze_multi_wallet(self, wallets: List[str]) -> List[Dict[str, Any]]:
        """Analyze multiple wallets.

        Args:
            wallets: List of wallet addresses.

        Returns:
            List of analysis reports.
        """
        reports = []
        for wallet in wallets:
            report = self.analyze_wallet(wallet)
            reports.append(report)
        return reports

    def format_report(self, report: Dict[str, Any]) -> str:
        """Format a portfolio risk report for terminal display.

        Args:
            report: Analysis report dictionary.

        Returns:
            Formatted multi-line string.
        """
        lines = [
            f"  Wallet:         {report['wallet']}",
            f"  Chain:          {report['chain']}",
            f"  Native Balance: {report.get('native_balance', {}).get('balance', 0):.4f} {report.get('native_balance', {}).get('token', 'ETH')}",
            f"  Token Holdings: {report.get('token_count', 0)} tokens",
            "",
            f"  OVERALL RISK:   {report['risk_level']} ({report['overall_risk_score']}/100)",
            "",
        ]

        # Diversification
        div = report.get("diversification", {})
        if div:
            lines.extend([
                f"  Diversification: {div.get('rating', 'N/A')} (score: {div.get('score', 0)}/100)",
                f"  Concentration:   {div.get('concentration_risk', 'N/A')}",
                "",
            ])

        # Activity
        activity = report.get("activity", {})
        if activity:
            lines.extend([
                f"  30-Day Activity:",
                f"    Transactions:     {activity.get('tx_count_30d', 0)}",
                f"    Unique Contracts: {activity.get('unique_contracts_30d', 0)}",
                "",
            ])

        # Flags
        if report.get("flags"):
            lines.append("  FLAGS:")
            for flag in report["flags"]:
                lines.append(f"    ⚠️  {flag}")
            lines.append("")

        # Recommendations
        if report.get("recommendations"):
            lines.append("  RECOMMENDATIONS:")
            for rec in report["recommendations"]:
                lines.append(f"    💡 {rec}")
            lines.append("")

        return "\n".join(lines)

    def format_markdown(self, report: Dict[str, Any]) -> str:
        """Format a portfolio risk report as Markdown.

        Args:
            report: Analysis report dictionary.

        Returns:
            Markdown formatted string.
        """
        lines = [
            f"# Portfolio Risk Report",
            f"",
            f"**Wallet:** `{report['wallet']}`",
            f"**Chain:** {report['chain']}",
            f"**Analysis Time:** {report.get('analysis_time', '')}",
            f"",
            f"## Risk Summary",
            f"",
            f"| Metric | Value |",
            f"|---|---|",
            f"| Overall Risk | {report['risk_level']} ({report['overall_risk_score']}/100) |",
            f"| Native Balance | {report.get('native_balance', {}).get('balance', 0):.4f} ETH |",
            f"| Token Holdings | {report.get('token_count', 0)} |",
            f"",
        ]

        div = report.get("diversification", {})
        if div:
            lines.extend([
                f"## Diversification",
                f"",
                f"- **Score:** {div.get('score', 0)}/100",
                f"- **Rating:** {div.get('rating', 'N/A')}",
                f"- **Concentration Risk:** {div.get('concentration_risk', 'N/A')}",
                f"",
            ])

        if report.get("flags"):
            lines.append("## ⚠️ Flags\n")
            for flag in report["flags"]:
                lines.append(f"- {flag}")
            lines.append("")

        if report.get("recommendations"):
            lines.append("## 💡 Recommendations\n")
            for rec in report["recommendations"]:
                lines.append(f"- {rec}")
            lines.append("")

        return "\n".join(lines)


def main():
    """CLI entry point for the portfolio risk analyzer."""
    parser = argparse.ArgumentParser(
        description="📈 OnChain Sentinel — Portfolio Risk Analyzer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m sentinel.portfolio_risk --wallets 0xYourWallet
  python -m sentinel.portfolio_risk --wallets 0xW1,0xW2 --history 30d
  python -m sentinel.portfolio_risk --wallets 0xW --format markdown --output report.md
        """,
    )
    parser.add_argument(
        "--wallets", type=str, required=True,
        help="Comma-separated wallet addresses.",
    )
    parser.add_argument(
        "--chain", type=str, default="eth",
        choices=["eth", "bsc", "polygon", "arbitrum", "base"],
        help="Primary blockchain (default: eth).",
    )
    parser.add_argument(
        "--history", type=str, default="30d",
        help="Analysis history window (e.g., 30d, 7d).",
    )
    parser.add_argument(
        "--format", type=str, choices=["text", "json", "markdown"], default="text",
        help="Output format (default: text).",
    )
    parser.add_argument(
        "--output", type=str,
        help="Save results to file.",
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Enable verbose logging.",
    )

    args = parser.parse_args()

    if args.verbose:
        import logging
        logging.getLogger("sentinel").setLevel(logging.DEBUG)

    wallets = [w.strip() for w in args.wallets.split(",") if w.strip()]
    if not wallets:
        parser.print_help()
        sys.exit(1)

    analyzer = PortfolioRisk(chains=[args.chain])
    reports = analyzer.analyze_multi_wallet(wallets)

    print_banner("PORTFOLIO RISK ANALYSIS")

    output_data = []
    for report in reports:
        if args.format == "json":
            print(json.dumps(report, indent=2, default=str))
        elif args.format == "markdown":
            print(analyzer.format_markdown(report))
        else:
            print(analyzer.format_report(report))
            print("-" * 60)
        output_data.append(report)

    if args.output:
        if args.format == "markdown":
            with open(args.output, "w") as f:
                for report in output_data:
                    f.write(analyzer.format_markdown(report))
                    f.write("\n---\n\n")
            logger.info("Markdown report saved to %s", args.output)
        else:
            data = output_data if len(output_data) > 1 else output_data[0]
            save_json(data, args.output)


if __name__ == "__main__":
    main()
