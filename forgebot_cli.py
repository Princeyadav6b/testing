#!/usr/bin/env python3
"""Thin root wrapper for the unified ForgeBot-OS CLI.

Equivalent to ``python3 -m forgebot_core.cli`` and to the installed
``forgebot`` console script (see pyproject.toml).
"""

from forgebot_core.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
