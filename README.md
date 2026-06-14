<p align="center">
  <br/>
  <img src="https://img.shields.io/badge/🦞-ONCHAIN--SENTINEL-ff4444?style=for-the-badge&labelColor=111" alt="onchain-sentinel"/>
  <br/><br/>
</p>

<h1 align="center">
  <pre>
 ██████╗ ███╗   ██╗ ██████╗██╗  ██╗ █████╗ ██╗███╗   ██╗
██╔═══██╗████╗  ██║██╔════╝██║  ██║██╔══██╗██║████╗  ██║
██║   ██║██╔██╗ ██║██║     ███████║███████║██║██╔██╗ ██║
██║   ██║██║╚██╗██║██║     ██╔══██║██╔══██║██║██║╚██╗██║
╚██████╔╝██║ ╚████║╚██████╗██║  ██║██║  ██║██║██║ ╚████║
 ╚═════╝ ╚═╝  ╚═══╝ ╚═════╝╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═╝  ╚═══╝
   ███████╗███████╗███╗   ██╗████████╗██╗███╗   ███████╗██╗
   ██╔════╝██╔════╝████╗  ██║╚══██╔══╝██║████╗  ██╔════╝██║
   ███████╗█████╗  ██╔██╗ ██║   ██║   ██║██╔██╗ █████╗  ██║
   ╚════██║██╔══╝  ██║╚██╗██║   ██║   ██║██║╚██╗██╔══╝  ██║
   ███████║███████╗██║ ╚████║   ██║   ██║██║ ╚████║   ██║
   ╚══════╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚═╝╚═╝  ╚═══╝   ╚═╝
  </pre>
</h1>

<p align="center">
  <strong>AI-powered on-chain monitoring agent for crypto security</strong>
  <br/>
  Real-time whale tracking • Rug pull detection • Token safety scanning • Portfolio risk analysis
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/License-MIT-00C853?style=flat-square" alt="License"/>
  <img src="https://img.shields.io/badge/PRs-Welcome-ff69b4?style=flat-square" alt="PRs Welcome"/>
  <img src="https://img.shields.io/github/stars/bayuuuu18/onchain-sentinel?style=flat-square&logo=github&color=yellow" alt="Stars"/>
  <img src="https://img.shields.io/github/forks/bayuuuu18/onchain-sentinel?style=flat-square&logo=github&color=blue" alt="Forks"/>
  <img src="https://img.shields.io/github/issues/bayuuuu18/onchain-sentinel?style=flat-square&logo=github&color=red" alt="Issues"/>
  <img src="https://img.shields.io/github/last-commit/bayuuuu18/onchain-sentinel?style=flat-square&logo=github&color=green" alt="Last Commit"/>
</p>

<p align="center">
  <a href="#-features">Features</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-quick-start">Quick Start</a> •
  <a href="#-usage">Usage</a> •
  <a href="#-use-cases">Use Cases</a> •
  <a href="#-contributing">Contributing</a>
</p>

---

## 📊 Overview

**OnChain Sentinel** is a powerful, open-source crypto monitoring agent that uses AI-driven heuristics to detect on-chain threats in real-time. Whether you're a DeFi degen, a project auditor, or a portfolio manager — Sentinel has you covered.

> **"Don't trust, verify — on-chain."**

### What Makes Sentinel Different?

| Feature | Manual Research | Other Tools | **OnChain Sentinel** |
|---|---|---|---|
| Whale Movement Alerts | ❌ Hours of scanning | ⚠️ Paid only | ✅ Free & Real-time |
| Rug Pull Detection | ❌ After the fact | ⚠️ Basic checks | ✅ 15+ Risk Indicators |
| Token Safety Scan | ❌ DYOR takes days | ⚠️ Limited chains | ✅ Multi-chain |
| Portfolio Risk | ❌ Spreadsheet hell | ⚠️ CEX only | ✅ DeFi-native |
| Open Source | ❌ | ❌ | ✅ 100% Free |

---

## 🚀 Features

### 🐋 Whale Alert System
- Monitor whale wallets in real-time via Etherscan / BSCScan APIs
- Track top holders, unusual transfers, and accumulation patterns
- Configurable thresholds for alerts (amount, token, wallet)
- Supports Ethereum, BSC, Polygon, and more

### 🔍 Token Scanner
- Scan newly deployed tokens within minutes of creation
- Automated contract analysis: ownership, minting, hidden functions
- Liquidity lock verification
- Honeypot detection simulation

### 🛡️ Rug Pull Detector
- **15+ risk indicators** scored and weighted for accuracy
- Contract ownership analysis
- Liquidity depth & lock status checks
- Holder distribution analysis (Gini coefficient)
- Anti-whale limits & max TX validation
- Hidden mint function detection
- Proxy contract detection
- Score-based rating: **Safe → Low Risk → Medium Risk → High Risk → Critical**

### 📈 Portfolio Risk Analyzer
- DeFi-native portfolio risk scoring
- Diversification analysis across chains & protocols
- Impermanent loss calculator
- Protocol risk tier classification
- Health factor monitoring for lending positions

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    ONCHAIN SENTINEL                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌────────────┐ │
│  │  Whale   │  │  Token   │  │   Rug    │  │ Portfolio  │ │
│  │  Alert   │  │ Scanner  │  │ Detector │  │    Risk    │ │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └─────┬──────┘ │
│       │              │              │              │        │
│       └──────────────┼──────────────┼──────────────┘        │
│                      │              │                        │
│              ┌───────▼──────────────▼───────┐               │
│              │        Utils / Config        │               │
│              │   Rate Limiter • API Client  │               │
│              └───────────────┬──────────────┘               │
│                              │                              │
│              ┌───────────────▼──────────────┐               │
│              │     External APIs Layer       │               │
│              │  Etherscan • BSCScan • DEX    │               │
│              │  APIs • CoinGecko • Web3 RPC  │               │
│              └──────────────────────────────┘               │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## ⚡ Quick Start

### Prerequisites
- Python 3.9+
- API keys (free tier works): [Etherscan](https://etherscan.io/apis), [BSCScan](https://bscscan.com/apis)

### Installation

```bash
# Clone the repo
git clone https://github.com/bayuuuu18/onchain-sentinel.git
cd onchain-sentinel

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys
```

### First Run

```bash
# Scan a token for safety
python -m sentinel.token_scanner --token 0xTokenAddress --chain eth

# Check for rug pull risks
python -m sentinel.rug_detector --token 0xTokenAddress

# Monitor whale movements
python -m sentinel.whale_alert --watch 0xWhaleAddress --threshold 100

# Analyze portfolio risk
python -m sentinel.portfolio_risk --wallets 0xWallet1,0xWallet2
```

---

## 🔧 Usage

### Whale Alert Monitor

```bash
# Watch a single whale wallet
python -m sentinel.whale_alert --watch 0xWhaleAddress --threshold 50

# Watch multiple wallets with Telegram alerts
python -m sentinel.whale_alert --watch 0xWallet1,0xWallet2 --telegram

# One-time scan of recent whale activity
python -m sentinel.whale_alert --scan --hours 24 --min-value 100
```

### Token Safety Scanner

```bash
# Quick scan
python -m sentinel.token_scanner --token 0xTokenAddress --chain eth

# Deep scan with all checks
python -m sentinel.token_scanner --token 0xTokenAddress --chain bsc --deep

# Batch scan from file
python -m sentinel.token_scanner --file tokens.txt --chain eth --output results.json
```

### Rug Pull Detector

```bash
# Analyze a single token
python -m sentinel.rug_detector --token 0xTokenAddress

# Full report with verbose output
python -m sentinel.rug_detector --token 0xTokenAddress --verbose --format json

# Scan multiple tokens
python -m sentinel.rug_detector --file tokens.txt --output report.json
```

### Portfolio Risk Analysis

```bash
# Analyze single wallet
python -m sentinel.portfolio_risk --wallets 0xYourWallet

# Multi-wallet analysis with historical data
python -m sentinel.portfolio_risk --wallets 0xW1,0xW2 --history 30d

# Export report
python -m sentinel.portfolio_risk --wallets 0xWallet --format markdown --output report.md
```

---

## 🎯 Use Cases

### For DeFi Traders
- **Snipe new tokens safely** — scan before you ape in
- **Get whale alerts** — know when smart money moves
- **Portfolio health checks** — catch risky positions early

### For Project Auditors
- **Automated first-pass audit** — 15+ rug indicators scored
- **Batch scanning** — screen hundreds of tokens quickly
- **Export reports** — JSON/Markdown output for documentation

### For Portfolio Managers
- **Risk scoring** — quantify DeFi exposure by protocol and chain
- **Diversification analysis** — avoid over-concentration
- **IL calculations** — track impermanent loss across LP positions

### For Researchers
- **On-chain intelligence** — aggregate data for market analysis
- **Whale behavior tracking** — identify accumulation patterns
- **Token safety datasets** — build ML models on rug/safe labels

---

## 📸 Screenshots

<p align="center">
  <em>CLI output examples — coming soon</em>
</p>

<p align="center">
  <img src="docs/screenshots/whale-alert.png" width="600" alt="Whale Alert Demo"/>
  <br/>
  <em>Whale Alert — Real-time monitoring</em>
</p>

<p align="center">
  <img src="docs/screenshots/rug-detector.png" width="600" alt="Rug Detector Demo"/>
  <br/>
  <em>Rug Detector — Risk scoring breakdown</em>
</p>

---

## ⚙️ Configuration

All configuration is managed through `.env` and `config.py`.

| Variable | Description | Required |
|---|---|---|
| `ETHERSCAN_API_KEY` | Etherscan API key (free) | ✅ |
| `BSCSCAN_API_KEY` | BSCScan API key (free) | Optional |
| `POLYGONSCAN_API_KEY` | PolygonScan API key (free) | Optional |
| `WHALE_THRESHOLD_ETH` | Min ETH value for whale alerts | Default: 100 |
| `TELEGRAM_BOT_TOKEN` | Telegram bot for notifications | Optional |
| `TELEGRAM_CHAT_ID` | Telegram chat for notifications | Optional |

---

## 🤝 Contributing

We love contributions! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

**Ways to contribute:**
- 🐛 Report bugs
- 💡 Suggest features
- 🔧 Submit PRs
- 📖 Improve documentation
- 🧪 Add tests

---

## 📜 License

MIT License — see [LICENSE](LICENSE) for details.

---

## 🙏 Acknowledgments

- [Etherscan](https://etherscan.io) for their generous free API
- [Web3.py](https://web3py.readthedocs.io) for Ethereum interaction
- The open-source crypto security community

---

## ⭐ Star History

<p align="center">
  <a href="https://star-history.com/#bayuuuu18/onchain-sentinel&Date">
    <img src="https://api.star-history.com/svg?repos=bayuuuu18/onchain-sentinel&type=Date" width="600" alt="Star History"/>
  </a>
</p>

---

<p align="center">
  <strong>Built with 🦞 by <a href="https://github.com/bayuuuu18">bayuuuu18</a></strong>
  <br/>
  <sub>If you find this useful, give it a ⭐ — it helps more than you think!</sub>
</p>
