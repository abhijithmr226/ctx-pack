"""Zero-dependency CLI that packs repositories into clean Markdown or XML for LLMs."""
from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from . import __version__

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv",
    "dist", "build", "target", ".next", ".nuxt", "coverage", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", "vendor",
}
SKIP_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".svg",
    ".mp4", ".mkv", ".mov", ".avi", ".mp3", ".wav", ".flac", ".ogg",
    ".zip", ".tar", ".gz", ".7z", ".rar", ".pdf", ".woff", ".woff2",
    ".ttf", ".otf", ".eot", ".exe", ".dll", ".so", ".dylib", ".pyc",
    ".db", ".sqlite", ".sqlite3", ".lock", ".bin", ".class", ".o",
}
SKIP_FILES = {
    ".env", ".env.local", ".env.production", "package-lock.json",
    "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "bun.lockb",
    "id_rsa", "id_ed25519", "credentials.json",
}
SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("ANTHROPIC_KEY", re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,}")),
    ("OPENAI_KEY", re.compile(r"sk-(?:proj-)?[A-Za-z0-9_\-]{20,}")),
    ("GITHUB_TOKEN", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("AWS_ACCESS_KEY", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]


def estimate_tokens(text: str) -> int:
    """Fast heuristic (~4 characters per token)."""
    return max(1, (len(text) + 3) // 4) if text else 0


def redact_secrets(text: str) -> Tuple[str, int]:
    hits = 0
    for label, pat in SECRET_PATTERNS:
        text, n = pat.subn(f"[REDACTED_{label}]", text)
        hits += n
    return text, hits


def load_gitignore(root: Path) -> List[str]:
    gi = root / ".gitignore"
    if not gi.exists():
        return []
    pats: List[str] = []
    for line in gi.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and not s.startswith("!"):
            pats.append(s.rstrip("/"))
    return pats


def is_ignored(rel_path: str, name: str, patterns: List[str]) -> bool:
    for p in patterns:
        if fnmatch.fnmatch(rel_path, p) or fnmatch.fnmatch(name, p):
            return True
        if fnmatch.fnmatch(rel_path, f"*/{p}") or rel_path.startswith(p + "/"):
            return True
    return False


def is_binary_file(fp: Path) -> bool:
    try:
        chunk = fp.read_bytes()[:2048]
        return b"\x00" in chunk
    except OSError:
        return True


def collect_files(root: Path, include_exts: Optional[List[str]] = None, max_file_bytes: int = 250_000) -> List[Path]:
    patterns = load_gitignore(root)
    files: List[Path] = []
    ext_filter = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in include_exts} if include_exts else None
    for fp in sorted(root.rglob("*")):
        if not fp.is_file():
            continue
        rel = fp.relative_to(root)
        if any(part in SKIP_DIRS for part in rel.parts[:-1]):
            continue
        if fp.name.lower() in SKIP_FILES or fp.name.startswith(".env."):
            continue
        if fp.suffix.lower() in SKIP_EXTS or fp.suffix.lower() in {".pem", ".key", ".p12"}:
            continue
        if ext_filter and fp.suffix.lower() not in ext_filter:
            continue
        if is_ignored(rel.as_posix(), fp.name, patterns):
            continue
        try:
            if fp.stat().st_size > max_file_bytes:
                continue
        except OSError:
            continue
        if is_binary_file(fp):
            continue
        files.append(fp)
    return files


def build_bundle(
    root: Path,
    fmt: str = "md",
    include_exts: Optional[List[str]] = None,
    max_tokens: Optional[int] = None,
    redact: bool = True,
) -> Tuple[str, Dict[str, int], int, int]:
    files = collect_files(root, include_exts=include_exts)
    token_map: Dict[str, int] = {}
    total_tokens = 0
    total_redactions = 0
    chunks: List[str] = []

    tree_lines = [fp.relative_to(root).as_posix() for fp in files]
    if fmt == "xml":
        chunks.append(f'<repository name="{root.name}">')
        chunks.append("  <tree>\n" + "\n".join(f"    {t}" for t in tree_lines) + "\n  </tree>")
    else:
        chunks.append(f"# Repository Context: `{root.name}`\n")
        chunks.append("## File Tree\n```text\n" + "\n".join(tree_lines) + "\n```\n")

    for fp in files:
        rel = fp.relative_to(root).as_posix()
        try:
            content = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if redact:
            content, r_count = redact_secrets(content)
            total_redactions += r_count
        tok = estimate_tokens(content)
        if max_tokens is not None and total_tokens + tok > max_tokens:
            continue
        token_map[rel] = tok
        total_tokens += tok
        lang = fp.suffix.lstrip(".").lower() or "text"
        if fmt == "xml":
            chunks.append(f'  <file path="{rel}" tokens="{tok}">\n{content}\n  </file>')
        else:
            chunks.append(f"## `{rel}` (~{tok:,} tokens)\n```{lang}\n{content}\n```\n")

    if fmt == "xml":
        chunks.append("</repository>")
    return "\n".join(chunks), token_map, total_tokens, total_redactions


def copy_to_clipboard(text: str) -> bool:
    for cmd in (["clip"], ["pbcopy"], ["xclip", "-selection", "clipboard"], ["wl-copy"]):
        try:
            subprocess.run(cmd, input=text.encode("utf-8"), check=True)
            return True
        except (FileNotFoundError, subprocess.SubprocessError):
            continue
    return False


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ctx-pack",
        description="Pack a codebase into a secret-safe, token-budgeted Markdown or XML prompt for LLMs.",
    )
    parser.add_argument("path", nargs="?", default=".", help="Directory to pack (default: .)")
    parser.add_argument("-f", "--format", choices=["md", "xml"], default="md", help="Output format (md or xml)")
    parser.add_argument("-o", "--output", help="Write packed context to file instead of stdout")
    parser.add_argument("--ext", help="Comma-separated extensions to include (e.g. py,ts,md)")
    parser.add_argument("--max-tokens", type=int, help="Maximum approximate token budget")
    parser.add_argument("--no-redact", action="store_true", help="Disable automatic secret redaction")
    parser.add_argument("--copy", action="store_true", help="Copy output to clipboard")
    parser.add_argument("--stats", action="store_true", help="Print per-file token summary to stderr")
    parser.add_argument("--version", action="version", version=f"ctx-pack {__version__}")
    args = parser.parse_args(argv)

    root = Path(args.path).resolve()
    if not root.is_dir():
        print(f"Error: '{root}' is not a directory.", file=sys.stderr)
        return 1

    exts = [e.strip() for e in args.ext.split(",") if e.strip()] if args.ext else None
    bundle, tok_map, total_tok, redactions = build_bundle(
        root, fmt=args.format, include_exts=exts, max_tokens=args.max_tokens, redact=not args.no_redact
    )

    if args.output:
        Path(args.output).write_text(bundle, encoding="utf-8")
        print(f"Wrote {args.output} ({len(tok_map)} files, ~{total_tok:,} tokens, {redactions} secret(s) redacted)", file=sys.stderr)
    elif args.copy:
        ok = copy_to_clipboard(bundle)
        print(f"{'Copied to clipboard' if ok else 'Clipboard unavailable'} ({len(tok_map)} files, ~{total_tok:,} tokens, {redactions} secret(s) redacted)", file=sys.stderr)
    else:
        print(bundle)

    if args.stats:
        print(f"\nToken Breakdown ({len(tok_map)} files, ~{total_tok:,} total tokens, {redactions} redacted):", file=sys.stderr)
        for rel, tok in sorted(tok_map.items(), key=lambda kv: kv[1], reverse=True)[:15]:
            print(f"  {tok:>7,}  {rel}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
