#!/usr/bin/env python3
"""Cross-platform installer for ForgeBot-OS v6.0 skills."""
import os, shutil, sys

SKILLS = ["forgebot-orchestrator", "forgebot-spec-architect", "forgebot-cad-studio", "forgebot-eda-architect", "forgebot-firmware-twin"]

def main():
    src_root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.gemini/antigravity/skills")
    os.makedirs(target, exist_ok=True)
    for s in SKILLS:
        dst = os.path.join(target, s)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(os.path.join(src_root, s), dst)
        print(f"  [INSTALLED] {s} -> {dst}")
    print(f"\nForgeBot-OS v6.0 ({len(SKILLS)} skills) installed successfully!")

if __name__ == "__main__":
    main()
