#!/usr/bin/env python3
"""Install one portable skill without overwriting existing files or changing host settings."""
import argparse
import json
from pathlib import Path
import shutil

NAME = "ares-site-onboarding"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=["codex", "claude-code", "generic"], required=True)
    parser.add_argument("--scope", choices=["user", "project"], default="user")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--root", type=Path, help="Explicit skills directory, overrides host default")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]
    if not (source / "SKILL.md").is_file():
        parser.error("SKILL.md missing from source package")
    if args.root:
        target_root = args.root.expanduser().resolve()
    else:
        if args.target == "generic":
            parser.error("generic target requires --root; no harness-specific default is assumed")
        if args.scope == "project":
            if not args.project or not args.project.expanduser().is_dir():
                parser.error("project scope requires an existing --project directory")
            base = args.project.expanduser().resolve()
        else:
            base = Path.home()
        host_dir = ".agents" if args.target == "codex" else ".claude"
        target_root = base / host_dir / "skills"
    destination = target_root / NAME
    if destination.exists() or destination.is_symlink():
        parser.error("destination already exists; no files changed")
    if destination.is_relative_to(source):
        parser.error("destination cannot be inside the source skill")
    if any(p.is_symlink() for p in source.rglob("*")):
        parser.error("source package contains symlinks; refusing implicit external file copies")
    if not args.dry_run:
        target_root.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    print(json.dumps({"target": args.target, "destination": str(destination), "installed": not args.dry_run}, ensure_ascii=False))


if __name__ == "__main__":
    main()
