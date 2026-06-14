"""
OnChain Sentinel — Rug Pull Detector

Advanced rug pull detection with a multi-factor scoring system.
Analyzes contract code, liquidity, holder distribution, and
transaction patterns to generate a risk score (0-100).

Risk Levels:
    0-15:   🟢 SAFE
    16-35:  🟡 LOW RISK
    36-55:  🟠 MEDIUM RISK
    56-75:  🔴 HIGH RISK
    76-100: 💀 CRITICAL

Usage:
    python -m sentinel.rug_detector --token 0xTokenAddress
    python -m sentinel.rug_detector --token 0xAddr --verbose --format json
    python -m sentinel.rug_detector --file tokens.txt --output report.json
"""

import argparse
import json
import sys
import time
from typing import List, Dict, Any, Optional

from sentinel.utils import (
    logger,
    print_banner,
    is_valid_address,
    short_address,
    wei_to_eth,
    format_usd,
    timestamp_to_str,
    risk_label,
    get_etherscan_client,
    save_json,
)


class RugDetector:
    """Multi-factor rug pull detection engine."""

    # Risk score weights for each indicator
    WEIGHTS = {
        "contract_not_verified": 20,
        "proxy_contract": 10,
        "has_mint_function": 15,
        "unlimited_mint": 25,
        "has_blacklist": 15,
        "ownership_not_renounced": 12,
        "liquidity_low": 15,
        "liquidity_not_locked": 18,
        "few_holders": 10,
        "single_holder_dominance": 15,
        "high_buy_tax": 10,
        "high_sell_tax": 10,
        "honeypot_signals": 25,
        "recent_deployment": 5,
        "self_destruct": 20,
        "external_call_risk": 5,
    }

    def __init__(self, chain: str = "eth"):
        """Initialize the rug detector.

        Args:
            chain: Blockchain to analyze.
        """
        self.chain = chain
        self.client = get_etherscan_client(chain)

    def get_contract_info(self, address: str) -> Dict[str, Any]:
        """Fetch contract source and metadata.

        Args:
            address: Contract address.

        Returns:
            Contract info dictionary.
        """
        resp = self.client.get("", {
            "module": "contract",
            "action": "getsourcecode",
            "address": address,
        })
        if resp.get("status") == "1" and resp.get("result"):
            result = resp["result"]
            return result[0] if isinstance(result, list) else result
        return {}

    def get_balance(self, address: str) -> float:
        """Get native token balance.

        Args:
            address: Wallet address.

        Returns:
            Balance in native token.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "balance",
            "address": address,
            "tag": "latest",
        })
        if resp.get("status") == "1":
            return wei_to_eth(int(resp["result"]))
        return 0.0

    def get_transactions(self, address: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Fetch recent transactions.

        Args:
            address: Contract address.
            limit: Max transactions to fetch.

        Returns:
            List of transaction dicts.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "txlist",
            "address": address,
            "page": 1,
            "offset": limit,
            "sort": "desc",
        })
        if resp.get("status") == "1":
            return resp.get("result", [])
        return []

    def get_token_transfers(self, address: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """Fetch ERC-20 token transfers.

        Args:
            address: Token contract address.
            limit: Max transfers to fetch.

        Returns:
            List of transfer dicts.
        """
        resp = self.client.get("", {
            "module": "account",
            "action": "tokentx",
            "contractaddress": address,
            "page": 1,
            "offset": limit,
            "sort": "desc",
        })
        if resp.get("status") == "1":
            return resp.get("result", [])
        return []

    def analyze_contract_source(self, contract_info: Dict[str, Any]) -> Dict[str, Any]:
        """Perform deep analysis on contract source code.

        Args:
            contract_info: Info from getsourcecode.

        Returns:
            Analysis results dictionary.
        """
        source_code = contract_info.get("SourceCode", "")
        source_lower = source_code.lower()
        is_verified = bool(source_code and len(source_code) > 10)

        analysis = {
            "is_verified": is_verified,
            "is_proxy": contract_info.get("Proxy", "0") == "1",
            "implementation": contract_info.get("Implementation", ""),
            "contract_name": contract_info.get("ContractName", "Unknown"),
            "compiler": contract_info.get("CompilerVersion", "Unknown"),
        }

        # Mint detection
        analysis["has_mint"] = "function mint" in source_lower or "_mint(" in source_lower
        analysis["unlimited_mint"] = False
        if analysis["has_mint"]:
            # Check if there's a cap/maxSupply constraint
            mint_idx = source_lower.find("mint")
            context = source_lower[max(0, mint_idx - 200):mint_idx + 200]
            if "cap" not in context and "maxsupply" not in context and "maxsupply" not in context:
                analysis["unlimited_mint"] = True

        # Ownership
        analysis["has_owner"] = "owner" in source_lower and ("onlyowner" in source_lower or "public owner" in source_lower)
        analysis["has_renounce"] = "renounceownership" in source_lower

        # Blacklist/whitelist
        analysis["has_blacklist"] = any(kw in source_lower for kw in [
            "blacklist", "isblacklisted", "banned", "isbanned", "blocked"
        ])
        analysis["has_whitelist"] = "whitelist" in source_lower

        # Self-destruct
        analysis["self_destruct"] = "selfdestruct" in source_lower or "suicide" in source_lower

        # External calls (delegatecall risk)
        analysis["external_calls"] = "delegatecall" in source_lower

        # Hidden transfer restrictions
        analysis["hidden_transfer_fee"] = any(kw in source_lower for kw in [
            "transferfee", "taxfee", "buyfee", "sellfee", "_taxrate", "feewallet"
        ])

        # Anti-bot / anti-snipe (sometimes used for manipulation)
        analysis["anti_bot"] = "antibot" in source_lower or "antisniper" in source_lower

        return analysis

    def analyze_holders(self, transfers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze token holder distribution from transfer data.

        Args:
            transfers: List of ERC-20 transfer dicts.

        Returns:
            Holder analysis dictionary.
        """
        if not transfers:
            return {"holder_count": 0, "top_holder_pct": 0, "single_dominant": True}

        # Reconstruct balances from recent transfers
        balances: Dict[str, int] = {}
        for tx in transfers:
            to_addr = tx.get("to", "").lower()
            from_addr = tx.get("from", "").lower()
            value = int(tx.get("value", 0))

            if to_addr and to_addr != "0x0000000000000000000000000000000000000000":
                balances[to_addr] = balances.get(to_addr, 0) + value
            if from_addr and from_addr != "0x0000000000000000000000000000000000000000":
                balances[from_addr] = balances.get(from_addr, 0) - value

        # Remove zero/negative balances
        balances = {k: v for k, v in balances.items() if v > 0}

        if not balances:
            return {"holder_count": 0, "top_holder_pct": 0, "single_dominant": True}

        total_supply = sum(balances.values())
        sorted_holders = sorted(balances.items(), key=lambda x: x[1], reverse=True)

        # Top holder percentage
        top_holder_pct = (sorted_holders[0][1] / total_supply * 100) if total_supply > 0 else 0
        top5_pct = sum(v for _, v in sorted_holders[:5]) / total_supply * 100 if total_supply > 0 else 0

        return {
            "holder_count": len(balances),
            "top_holder_pct": round(top_holder_pct, 2),
            "top5_holder_pct": round(top5_pct, 2),
            "single_dominant": top_holder_pct > 50,
        }

    def detect_honeypot_signals(self, contract_info: Dict[str, Any]) -> Dict[str, Any]:
        """Detect common honeypot patterns.

        Args:
            contract_info: Contract source info.

        Returns:
            Honeypot detection results.
        """
        source_code = contract_info.get("SourceCode", "")
        source_lower = source_code.lower()

        signals = {
            "is_honeypot": False,
            "signals": [],
            "confidence": 0,
        }

        # High transfer tax (>10%)
        # Look for hardcoded tax values
        import re
        tax_matches = re.findall(r'(?:fee|tax|rate)\s*=\s*(\d+)', source_lower)
        for match in tax_matches:
            val = int(match)
            if val > 10:  # > 10% tax
                signals["signals"].append(f"HIGH_TAX_{val}PCT")
                signals["confidence"] += 30

        # Blacklist + no renounce = potential honeypot
        has_blacklist = any(kw in source_lower for kw in ["blacklist", "isblacklisted", "banned"])
        has_renounce = "renounceownership" in source_lower

        if has_blacklist and not has_renounce:
            signals["signals"].append("BLACKLIST_NO_RENOUNCE")
            signals["confidence"] += 25

        # Hidden approve max
        if "approve" in source_lower and "_allowed" in source_lower:
            # Check if there's a max approval exploit pattern
            pass

        # Max transaction amount = 0 trap
        if "maxtxamount" in source_lower or "maxtransactionamount" in source_lower:
            signals["signals"].append("MAX_TX_LIMIT_EXISTS")

        signals["is_honeypot"] = signals["confidence"] >= 50
        return signals

    def analyze_token(self, address: str) -> Dict[str, Any]:
        """Run full rug pull analysis on a token.

        Args:
            address: Token contract address.

        Returns:
            Comprehensive analysis report.
        """
        if not is_valid_address(address):
            return {"error": f"Invalid address: {address}", "address": address}

        logger.info("Analyzing %s for rug pull indicators...", short_address(address))

        report: Dict[str, Any] = {
            "address": address,
            "chain": self.chain,
            "analysis_time": timestamp_to_str(int(time.time())),
            "total_risk_score": 0,
            "risk_level": "",
            "indicators": {},
            "flags": [],
            "recommendations": [],
        }

        # 1. Contract source analysis
        contract_info = self.get_contract_info(address)
        source_analysis = self.analyze_contract_source(contract_info)
        report["contract"] = source_analysis

        risk_score = 0

        # Score: verification
        if not source_analysis["is_verified"]:
            risk_score += self.WEIGHTS["contract_not_verified"]
            report["flags"].append("⚠️  CONTRACT NOT VERIFIED — Cannot fully audit")

        # Score: proxy
        if source_analysis["is_proxy"]:
            risk_score += self.WEIGHTS["proxy_contract"]
            report["flags"].append("⚠️  PROXY CONTRACT — Logic can be changed")

        # Score: mint
        if source_analysis["unlimited_mint"]:
            risk_score += self.WEIGHTS["unlimited_mint"]
            report["flags"].append("🚨 UNLIMITED MINT — Owner can mint tokens at will")
        elif source_analysis["has_mint"]:
            risk_score += self.WEIGHTS["has_mint_function"]
            report["flags"].append("⚠️  MINT FUNCTION EXISTS — Check restrictions")

        # Score: blacklist
        if source_analysis["has_blacklist"]:
            risk_score += self.WEIGHTS["has_blacklist"]
            report["flags"].append("⚠️  BLACKLIST FUNCTION — Owner can block addresses")

        # Score: ownership
        if source_analysis["has_owner"] and not source_analysis["has_renounce"]:
            risk_score += self.WEIGHTS["ownership_not_renounced"]
            report["flags"].append("⚠️  OWNERSHIP NOT RENOUNCED")

        # Score: self-destruct
        if source_analysis["self_destruct"]:
            risk_score += self.WEIGHTS["self_destruct"]
            report["flags"].append("🚨 SELF-DESTRUCT FUNCTION — Contract can be destroyed")

        # Score: external calls
        if source_analysis["external_calls"]:
            risk_score += self.WEIGHTS["external_call_risk"]
            report["flags"].append("⚠️  DELEGATECALL — External code execution risk")

        # 2. Honeypot detection
        honeypot = self.detect_honeypot_signals(contract_info)
        report["honeypot"] = honeypot
        if honeypot["is_honeypot"]:
            risk_score += self.WEIGHTS["honeypot_signals"]
            report["flags"].append("🚨 POTENTIAL HONEYPOT DETECTED")
            report["flags"].extend(f"   → {s}" for s in honeypot["signals"])

        # 3. Holder analysis
        transfers = self.get_token_transfers(address)
        holder_analysis = self.analyze_holders(transfers)
        report["holders"] = holder_analysis

        if holder_analysis["holder_count"] < 10:
            risk_score += self.WEIGHTS["few_holders"]
            report["flags"].append(f"⚠️  VERY FEW HOLDERS ({holder_analysis['holder_count']})")

        if holder_analysis.get("single_dominant"):
            risk_score += self.WEIGHTS["single_holder_dominance"]
            report["flags"].append(
                f"⚠️  SINGLE HOLDER DOMINATES ({holder_analysis.get('top_holder_pct', 0):.1f}%)"
            )

        # 4. Balance check (proxy for liquidity)
        balance = self.get_balance(address)
        if balance < 1.0:  # Less than 1 ETH/BNB
            risk_score += self.WEIGHTS["liquidity_low"]
            report["flags"].append(f"⚠️  LOW CONTRACT BALANCE ({balance:.4f})")

        # Cap the score
        report["total_risk_score"] = min(risk_score, 100)
        report["risk_level"] = risk_label(report["total_risk_score"])

        # Generate recommendations
        if report["total_risk_score"] > 50:
            report["recommendations"].append("DO NOT INVEST without thorough manual review")
        if not source_analysis["is_verified"]:
            report["recommendations"].append("Verify contract source before investing")
        if source_analysis["unlimited_mint"]:
            report["recommendations"].append("Unlimited mint = inflation risk. Avoid.")
        if honeypot["is_honeypot"]:
            report["recommendations"].append("Honeypot signals detected — likely a scam")
        if holder_analysis.get("single_dominant"):
            report["recommendations"].append("Single holder dominance = dump risk")

        logger.info(
            "Analysis complete — %s (%d/100)",
            report["risk_level"], report["total_risk_score"],
        )
        return report

    def format_report(self, report: Dict[str, Any]) -> str:
        """Format an analysis report for terminal display.

        Args:
            report: Analysis report dictionary.

        Returns:
            Formatted multi-line string.
        """
        lines = [
            f"  Token:      {report['address']}",
            f"  Chain:      {report['chain']}",
            f"  Contract:   {report.get('contract', {}).get('contract_name', 'Unknown')}",
            f"  Verified:   {'✅' if report.get('contract', {}).get('is_verified') else '❌'}",
            "",
            f"  RISK SCORE: {report['total_risk_score']}/100  {report['risk_level']}",
            "",
        ]

        if report.get("flags"):
            lines.append("  FLAGS:")
            for flag in report["flags"]:
                lines.append(f"    {flag}")
            lines.append("")

        if report.get("holders"):
            h = report["holders"]
            lines.append(f"  Holders:    {h.get('holder_count', 'Unknown')}")
            lines.append(f"  Top Holder: {h.get('top_holder_pct', 0):.1f}%")
            lines.append("")

        if report.get("recommendations"):
            lines.append("  RECOMMENDATIONS:")
            for rec in report["recommendations"]:
                lines.append(f"    💡 {rec}")
            lines.append("")

        return "\n".join(lines)


def main():
    """CLI entry point for the rug detector."""
    parser = argparse.ArgumentParser(
        description="🛡️ OnChain Sentinel — Rug Pull Detector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m sentinel.rug_detector --token 0xTokenAddress
  python -m sentinel.rug_detector --token 0xAddr --verbose --format json
  python -m sentinel.rug_detector --file tokens.txt --output report.json
        """,
    )
    parser.add_argument(
        "--token", type=str,
        help="Token contract address to analyze.",
    )
    parser.add_argument(
        "--file", type=str,
        help="File containing token addresses (one per line).",
    )
    parser.add_argument(
        "--chain", type=str, default="eth",
        choices=["eth", "bsc", "polygon", "arbitrum", "base"],
        help="Blockchain (default: eth).",
    )
    parser.add_argument(
        "--format", type=str, choices=["text", "json"], default="text",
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

    if not args.token and not args.file:
        parser.print_help()
        print("\n⚠️  Provide --token <address> or --file <path> to analyze.")
        sys.exit(1)

    detector = RugDetector(chain=args.chain)
    addresses = []

    if args.token:
        addresses.append(args.token)
    elif args.file:
        try:
            with open(args.file, "r") as f:
                for line in f:
                    addr = line.strip()
                    if addr and is_valid_address(addr):
                        addresses.append(addr)
        except FileNotFoundError:
            logger.error("File not found: %s", args.file)
            sys.exit(1)

    print_banner("RUG PULL DETECTION REPORT")

    reports = []
    for addr in addresses:
        report = detector.analyze_token(addr)
        reports.append(report)

        if args.format == "json":
            print(json.dumps(report, indent=2, default=str))
        else:
            print(detector.format_report(report))
            print("-" * 60)

    if args.output:
        data = reports if len(reports) > 1 else reports[0]
        save_json(data, args.output)


if __name__ == "__main__":
    main()
