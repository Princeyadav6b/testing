#!/usr/bin/env python3
"""Top-level CLI wrapper for ForgeBot-OS v10.0.0 (`forgebot`)."""
import os
import subprocess
import sys

__version__ = "10.0.0"


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    runner = os.path.join(repo_root, "skills", "forgebot-orchestrator", "scripts", "run_forgebot.py")
    if len(sys.argv) > 1 and sys.argv[1] in ("--version", "-V"):
        print(f"ForgeBot-OS v{__version__}")
        return
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        cmd = [sys.executable, runner] + sys.argv[2:]
    else:
        cmd = [sys.executable, runner] + sys.argv[1:]
    raise SystemExit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
