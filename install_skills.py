#!/usr/bin/env python3
"""Cross-platform installer for ForgeBot-OS v10.0.0 (all 7 skills + optional pip dependencies)."""
import argparse
import os
import shutil
import subprocess
import sys

__version__ = "10.0.0"

SKILLS = [
    "forgebot-orchestrator",
    "forgebot-build-mode-advisor",
    "forgebot-spec-architect",
    "forgebot-cad-studio",
    "forgebot-eda-architect",
    "forgebot-firmware-twin",
    "forgebot-manufacturing-qa",
]


def main():
    ap = argparse.ArgumentParser(description=f"Install all {len(SKILLS)} ForgeBot-OS v{__version__} skills.")
    ap.add_argument("target", nargs="?", default=os.path.expanduser("~/.gemini/antigravity/skills"), help="Destination skills folder")
    ap.add_argument("--install-deps", action="store_true", help="Also run pip install -r requirements.txt")
    args = ap.parse_args()

    repo_root = os.path.dirname(os.path.abspath(__file__))
    src_root = os.path.join(repo_root, "skills")
    target = os.path.abspath(args.target)
    os.makedirs(target, exist_ok=True)

    for s in SKILLS:
        src = os.path.join(src_root, s)
        if not os.path.isdir(src):
            raise FileNotFoundError(f"Expected skill folder not found: {src}")
        dst = os.path.join(target, s)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        print(f"  [INSTALLED] {s} -> {dst}")

    if args.install_deps:
        req = os.path.join(repo_root, "requirements.txt")
        if os.path.isfile(req):
            print(f"\nInstalling Python dependencies from {req}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req])

    print(f"\nForgeBot-OS v{__version__} ({len(SKILLS)}/{len(SKILLS)} skills) installed successfully!")


if __name__ == "__main__":
    main()
