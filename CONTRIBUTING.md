# Contributing to OnChain Sentinel

First off, thanks for taking the time to contribute! 🎉

## How Can I Contribute?

### 🐛 Reporting Bugs
- Use GitHub Issues
- Include steps to reproduce
- Include Python version and OS
- Attach relevant logs

### 💡 Suggesting Features
- Open a GitHub Issue with the `enhancement` label
- Describe the use case clearly
- Explain why it would benefit other users

### 🔧 Pull Requests

1. **Fork** the repo
2. **Create** a feature branch: `git checkout -b feature/my-feature`
3. **Commit** your changes: `git commit -m 'Add my feature'`
4. **Push** to your branch: `git push origin feature/my-feature`
5. **Open** a Pull Request

### Code Style
- Follow PEP 8
- Add docstrings to all public functions
- Include type hints
- Write meaningful commit messages

### Adding a New Module

```python
"""
Module docstring explaining purpose.
"""

import argparse
from sentinel.utils import logger, get_etherscan_client

def my_function():
    """Docstring with Args, Returns, Raises."""
    pass

def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="My module")
    args = parser.parse_args()
    # ...

if __name__ == "__main__":
    main()
```

### Testing
- Test your changes against real API responses (use testnet data)
- Ensure existing functionality isn't broken

## Questions?

Open a GitHub Discussion — we're happy to help!
