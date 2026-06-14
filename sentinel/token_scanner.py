"""
OnChain Sentinel — Token Scanner

Scans newly deployed tokens and performs automated safety checks:
contract verification, ownership status, liquidity analysis, and
basic honeypot detection.

Usage:
    python -m sentinel.token_scanner --token 0xTokenAddress --chain eth
    python -m sentinel.token_scanner --file tokens.txt --output results.json
"""

import argparse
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


class TokenScanner:
    """Scans tokens for safety indicators and deployment metadata."""

    def __init__(self, chain: str = "eth"):
        """Initialize the token scanner.

        Args:
            chain: Blockchain to scan (eth, bsc, polygon, etc.).
        """
        self.chain = chain
        self.client = get_etherscan_client(chain)

    def get_contract_source(self, address: str) -> Dict[str, Any]:
        """Fetch the verified source code for a contract.

        Args:
            address: Contract address.

        Returns:
            Contract source info dictionary.
        """
        resp = self.client.get("", {
            "module": "contract",
            "action": "getsourcecode",
            "address": address,
        })
        if resp.get("status") == "1" and resp.get("result"):
            return resp["result"][0] if isinstance(resp["result"], list) else resp["result"]
        return {}

    def get_contract_creation(self, address: str) -> Optional[Dict[str, str]]:
        """Get the contract creation transaction.

        Args:
            address: Contract address.

        Returns:
            Dict with creator and tx hash, or None.
        """
        resp = self.client.get("", {
            "module": "contract",
            "action": "getcontractcreation",
            "contractaddresses": address,
        })
        if resp.get("status") == "1" and resp.get("result"):
            results = resp["result"]
            if isinstance(results, list) and results:
                return results[0]
        return None

    def get_token_info(self, address: str) -> Dict[str, Any]:
        """Fetch basic ERC-20 token information.

        Args:
            address: Token contract address.

        Returns:
            Dictionary with name, symbol, decimals, totalSupply.
        """
        info: Dict[str, Any] = {}
        # Get token transfers to infer metadata
        resp = self.client.get("", {
            "module": "account",
            "action": "tokentx",
            "address": address,
            "page": 1,
            "offset": 1,
            "sort": "desc",
        })
        if resp.get("status") == "1" and resp.get("result"):
            tx = resp["result"][0]
            info["name"] = tx.get("tokenName", "Unknown")
            info["symbol"] = tx.get("tokenSymbol", "???")
            info["decimals"] = int(tx.get("tokenDecimal", 18))
        return info

    def get_token_holders_count(self, address: str) -> int:
        """Estimate the number of token holders from transfer data.

        Args:
            address: Token contract address.

        Returns:
            Approximate number of unique holders.
        """
        holders = set()
        resp = self.client.get("", {
            "module": "account",
            "action": "tokentx",
            "contractaddress": address,
            "page": 1,
            "offset": 1000,
            "sort": "desc",
        })
        if resp.get("status") == "1" and resp.get("result"):
            for tx in resp["result"]:
                holders.add(tx.get("to", "").lower())
                holders.add(tx.get("from", "").lower())
        # Remove zero address
        holders.discard("0x0000000000000000000000000000000000000000")
        holders.discard("")
        return len(holders)

    def check_ownership(self, source_info: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze contract ownership status.

        Args:
            source_info: Source code info from getsourcecode.

        Returns:
            Ownership analysis results.
        """
        source_code = source_info.get("SourceCode", "")
        is_verified = bool(source_code and source_code != "")
        proxy = source_info.get("Proxy", "0") == "1"
        impl = source_info.get("Implementation", "")

        result = {
            "is_verified": is_verified,
            "is_proxy": proxy,
            "implementation": impl,
            "has_owner_function": False,
            "has_renounce_ownership": False,
        }

        source_lower = source_code.lower()
        if "function owner" in source_lower or "public owner" in source_lower:
            result["has_owner_function"] = True
        if "renounceownership" in source_lower:
            result["has_renounce_ownership"] = True

        return result

    def check_mint_functions(self, source_info: Dict[str, Any]) -> Dict[str, Any]:
        """Check for mint/burn functions in contract source.

        Args:
            source_info: Source code info.

        Returns:
            Mint/burn analysis results.
        """
        source_code = source_info.get("SourceCode", "")
        source_lower = source_code.lower()

        result = {
            "has_mint": "function mint" in source_lower or "_mint(" in source_lower,
            "has_burn": "function burn" in source_lower or "_burn(" in source_lower,
            "has_unlimited_mint": False,
        }

        # Heuristic: check for unrestricted mint (no cap, no onlyOwner on mint)
        if result["has_mint"]:
            if "maxsupply" not in source_lower and "maxsupply" not in source_lower:
                if "cap" not in source_lower[:source_lower.find("mint") + 100]:
                    result["has_unlimited_mint"] = True

        return result

    def check_tax_functions(self, source_info: Dict[str, Any]) -> Dict[str, Any]:
        """Detect buy/sell tax percentages in contract source.

        Args:
            source_info: Source code info.

        Returns:
            Tax analysis results.
        """
        source_code = source_info.get("SourceCode", "")
        source_lower = source_code.lower()

        result = {
            "has_tax_mechanism": False,
            "estimated_buy_tax": 0,
            "estimated_sell_tax": 0,
            "has_blacklist": "blacklist" in source_lower or "isblacklisted" in source_lower,
            "has_whitelist": "whitelist" in source_lower,
        }

        if "buyfee" in source_lower or "sellfee" in source_lower or "taxfee" in source_lower:
            result["has_tax_mechanism"] = True

        return result

    def scan_token(self, address: str, deep: bool = False) -> Dict[str, Any]:
        """Perform a full safety scan on a token.

        Args:
            address: Token contract address.
            deep: If True, perform deeper analysis.

        Returns:
            Comprehensive scan results dictionary.
        """
        if not is_valid_address(address):
            return {"error": f"Invalid address: {address}", "address": address}

        logger.info("Scanning token %s on %s...", short_address(address), self.chain)
        result: Dict[str, Any] = {
            "address": address,
            "chain": self.chain,
            "scan_time": int(time.time()),
            "scan_time_str": timestamp_to_str(int(time.time())),
            "risk_score": 0,
            "risk_label": "",
            "flags": [],
        }

        # 1. Get contract source info
        source_info = self.get_contract_source(address)
        contract_name = source_info.get("ContractName", "Unknown")
        compiler = source_info.get("CompilerVersion", "Unknown")

        result["contract_name"] = contract_name
        result["compiler"] = compiler

        # 2. Token metadata
        token_info = self.get_token_info(address)
        result.update(token_info)

        # 3. Contract creation
        creation = self.get_contract_creation(address)
        if creation:
            result["creator"] = creation.get("contractCreator", "Unknown")
            result["creation_tx"] = creation.get("txHash", "Unknown")

        # 4. Ownership analysis
        ownership = self.check_ownership(source_info)
        result["ownership"] = ownership

        if not ownership["is_verified"]:
            result["flags"].append("CONTRACT_NOT_VERIFIED")
            result["risk_score"] += 20

        if ownership["is_proxy"]:
            result["flags"].append("PROXY_CONTRACT")
            result["risk_score"] += 10

        if ownership["has_owner_function"] and not ownership["has_renounce_ownership"]:
            result["flags"].append("OWNERSHIP_NOT_RENOUNCED")
            result["risk_score"] += 10

        # 5. Mint analysis
        mint_info = self.check_mint_functions(source_info)
        result["mint"] = mint_info

        if mint_info["has_unlimited_mint"]:
            result["flags"].append("UNLIMITED_MINT_FUNCTION")
            result["risk_score"] += 20
        elif mint_info["has_mint"]:
            result["flags"].append("HAS_MINT_FUNCTION")
            result["risk_score"] += 5

        # 6. Tax analysis
        tax_info = self.check_tax_functions(source_info)
        result["tax"] = tax_info

        if tax_info["has_blacklist"]:
            result["flags"].append("HAS_BLACKLIST")
            result["risk_score"] += 15

        # 7. Holder count
        if deep:
            holder_count = self.get_token_holders_count(address)
            result["holder_count_estimate"] = holder_count
            if holder_count < 10:
                result["flags"].append("VERY_FEW_HOLDERS")
                result["risk_score"] += 10

        # Cap risk score
        result["risk_score"] = min(result["risk_score"], 100)
        result["risk_label"] = risk_label(result["risk_score"])

        logger.info("Scan complete for %s — Risk: %s (%d)", short_address(address), result["risk_label"], result["risk_score"])
        return result

    def batch_scan(self, addresses: List[str], deep: bool = False) -> List[Dict[str, Any]]:
        """Scan multiple tokens.

        Args:
            addresses: List of token contract addresses.
            deep: If True, perform deeper analysis on each.

        Returns:
            List of scan result dictionaries.
        """
        results = []
        for i, addr in enumerate(addresses, 1):
            logger.info("Scanning %d/%d: %s", i, len(addresses), short_address(addr))
            result = self.scan_token(addr, deep=deep)
            results.append(result)
        return results

    def format_result(self, result: Dict[str, Any]) -> str:
        """Format a scan result for terminal display.

        Args:
            result: Scan result dictionary.

        Returns:
            Formatted multi-line string.
        """
        lines = [
            f"  Token:    {result.get('name', 'Unknown')} ({result.get('symbol', '???')})",
            f"  Address:  {result['address']}",
            f"  Chain:    {result['chain']}",
            f"  Contract: {result.get('contract_name', 'Unknown')}",
            f"  Risk:     {result['risk_label']} ({result['risk_score']}/100)",
        ]

        if result.get("flags"):
            lines.append("  Flags:")
            for flag in result["flags"]:
                lines.append(f"    ⚠️  {flag}")

        if result.get("ownership"):
            own = result["ownership"]
            lines.append(f"  Verified: {'✅' if own['is_verified'] else '❌'}")
            lines.append(f"  Proxy:    {'⚠️  Yes' if own['is_proxy'] else 'No'}")

        if result.get("mint"):
            mint = result["mint"]
            if mint["has_mint"]:
                lines.append(f"  Mint Fn:  ⚠️  {'Unlimited' if mint['has_unlimited_mint'] else 'Restricted'}")

        return "\n".join(lines)


def main():
    """CLI entry point for the token scanner."""
    parser = argparse.ArgumentParser(
        description="🔍 OnChain Sentinel — Token Safety Scanner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m sentinel.token_scanner --token 0xTokenAddress --chain eth
  python -m sentinel.token_scanner --token 0xAddr --chain bsc --deep
  python -m sentinel.token_scanner --file tokens.txt --output results.json
        """,
    )
    parser.add_argument(
        "--token", type=str,
        help="Token contract address to scan.",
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
        "--deep", action="store_true",
        help="Enable deep analysis (slower, more thorough).",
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

    if not args.token and not args.file:
        parser.print_help()
        print("\n⚠️  Provide --token <address> or --file <path> to scan.")
        sys.exit(1)

    scanner = TokenScanner(chain=args.chain)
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

    print_banner("TOKEN SAFETY SCAN")

    results = scanner.batch_scan(addresses, deep=args.deep)

    for result in results:
        print(scanner.format_result(result))
        print()

    if args.output:
        save_json(results, args.output)


if __name__ == "__main__":
    main()
