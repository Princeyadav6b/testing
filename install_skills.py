#!/usr/bin/env python3
"""
Universal Installer for Robot Architect Studio (all 4 coordinated skills).
Default target: ~/.gemini/config/skills/ (Google Antigravity global skills folder).
"""
import argparse
import os
import shutil

SKILLS = [
    "robot-architect-pipeline",
    "robot-designer",
    "robot-blueprint-viewer",
    "robot-circuit-architect",
]

def main():
    parser = argparse.ArgumentParser(description="Install Robot Architect Studio skills.")
    parser.add_argument(
        "--target",
        default=os.path.join(os.path.expanduser("~"), ".gemini", "config", "skills"),
        help="Destination skills directory (default: ~/.gemini/config/skills)",
    )
    args = parser.parse_args()
    repo_skills = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")
    os.makedirs(args.target, exist_ok=True)

    for name in SKILLS:
        src = os.path.join(repo_skills, name)
        dst = os.path.join(args.target, name)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        print(f"  [OK] Installed {name} -> {dst}")

    print("\nAll 4 Robot Architect Studio skills installed successfully!")
    print("Restart or refresh your AI agent (Antigravity / Claude / Cursor) to start building robots.")

if __name__ == "__main__":
    main()
