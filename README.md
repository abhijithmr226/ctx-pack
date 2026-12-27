# ctx-pack

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Zero-brightgreen.svg)](#)
[![GitHub stars](https://img.shields.io/github/stars/abhijithmr226/ctx-pack?style=social)](https://github.com/abhijithmr226/ctx-pack)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

**Pack any codebase into a clean, token-budgeted, secret-safe Markdown or XML prompt** for **Claude, ChatGPT, Gemini, and Cursor** — with zero dependencies.

## Features
- **Secret-Safe by Default** — automatically skips `.env`, `*.pem`, `*.key`, `id_rsa`, `credentials.json`, and redacts leaked **Anthropic, OpenAI, GitHub, AWS, and private keys** before anything touches your clipboard.
- **Smart Filtering** — respects `.gitignore`, ignores `node_modules`, `.git`, build folders, lockfiles, and binary/media files.
- **Markdown & XML Output** — switch between clean Markdown (`-f md`) or Claude-preferred XML (`-f xml`).
- **Token Budget & Stats** — estimate tokens per file (`--stats`) and cap total size (`--max-tokens 40000`).
- **One-Command Clipboard (`--copy`)** — works on Windows (`clip`), macOS (`pbcopy`), and Linux (`xclip` / `wl-copy`).
- **Zero External Dependencies** — pure Python 3.9+ standard library.

## Quick Start

```bash
git clone https://github.com/abhijithmr226/ctx-pack.git
cd ctx-pack

# Pack a repo as Markdown and write to file
python -m ctx_pack.cli . -o context.md --stats

# Pack only Python & TypeScript as Claude XML and copy to clipboard
python -m ctx_pack.cli /path/to/repo -f xml --ext py,ts --max-tokens 50000 --copy
```

### Optional editable install
```bash
pip install -e .
ctx-pack . --stats --copy
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```

## Contributing & Support
- Contributions (new secret patterns, tokenizer integrations, custom ignore rules) are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
- If `ctx-pack` saves you time prompting LLMs, please leave a **star**!
