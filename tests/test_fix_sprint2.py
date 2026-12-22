"""Fix Sprint 2 regression tests: real firmware compile gate,
packaging assets, CI g++ step, and portable SKILL.md.

The headline test compiles the generated STM32H743 firmware with
the host's REAL g++ (-std=c++17 -Wall -Wextra -Werror) against the
repo CMSIS stub in tools/cmsis_stub/, whose register model mirrors
the H7 traps from the external audit (EXTI has PR1/IMR1/FTSR1 and
no bare PR; the watchdog is IWDG1 and there is no bare IWDG).
Skipped only when g++ is absent on the host.
"""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from forgebot_core.kicad4layer_engine import build_board_design
from forgebot_core.sim_to_real_exporter import (
    generate_stm32h7_firmware, write_day5_pack)
from forgebot_core.cad_urdf_exporter import export_urdf

ROOT = Path(__file__).resolve().parent.parent
STUB_DIR = ROOT / "tools" / "cmsis_stub"
GPP = shutil.which("g++")
needs_gpp = pytest.mark.skipif(GPP is None, reason="g++ not installed")


def _load_spec(robot):
    return json.loads((ROOT / "examples" / robot / "robot_spec.json")
                      .read_text(encoding="utf-8"))


def _firmware(robot):
    spec = _load_spec(robot)
    return generate_stm32h7_firmware(spec, build_board_design(spec))[
        "05_stm32h7_firmware.cpp"]


def _compile_cpp(tmp_path, cpp_text, name="fw.cpp"):
    src = tmp_path / name
    src.write_text(cpp_text, encoding="utf-8")
    proc = subprocess.run(
        [GPP, "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra",
         "-Werror", "-I", str(STUB_DIR), str(src)],
        capture_output=True, text=True, timeout=120)
    return proc


# ----------------------------------------------------------------------
# B2: real firmware compile + H7 register correctness
# ----------------------------------------------------------------------

@needs_gpp
@pytest.mark.parametrize("robot", ["humanoid_h2_1830", "rover_x9_amr"])
def test_generated_firmware_compiles_with_real_gpp(robot, tmp_path):
    proc = _compile_cpp(tmp_path, _firmware(robot))
    assert proc.returncode == 0, proc.stderr


def test_firmware_uses_h7_registers_only():
    fw = _firmware("humanoid_h2_1830")
    for token in ("EXTI->PR1", "EXTI->IMR1", "EXTI->FTSR1",
                  "SYSCFG->EXTICR", "IWDG1->KR", "IWDG1->PR",
                  "IWDG1->RLR", "EXTI0_IRQHandler",
                  "NVIC_EnableIRQ(EXTI0_IRQn)", "FDCAN1->TXBAR"):
        assert token in fw, token
    # Legacy H7-wrong names must be gone (PR1/IWDG1 contain them as
    # substrings, so check with the suffix stripped / word boundary).
    assert not re.search(r"EXTI->PR(?![0-9A-Za-z_])", fw)
    assert "EXTI15_10" not in fw
    assert "IWDG->" not in fw.replace("IWDG1->", "")


def test_fdcan_zero_torque_is_real_and_disables_gpio():
    fw = _firmware("humanoid_h2_1830")
    start = fw.index("static void fdcan_send_zero_torque(uint8_t can_id) {")
    end = fw.index("\n}", start)
    body = fw[start:end]
    assert "(void)can_id" not in body
    assert "GPIOC->BSRR" in body          # hardware disable pin first
    assert "FDCAN1->TXBAR" in body        # real TX request
    assert "tx_element[2] = 0u" in body   # zero torque payload words
    assert len(body) > 300


def test_setup_calls_real_inits():
    fw = _firmware("humanoid_h2_1830")
    setup_body = fw[fw.index("void setup()"):]
    for call in ("estop_exti_init();", "fdcan1_init();",
                 "watchdog_init_5ms();"):
        assert call in setup_body


def test_cmsis_stub_models_h7_traps():
    header = (STUB_DIR / "stm32h7xx.h").read_text(encoding="utf-8")
    assert "PR1" in header and "IMR1" in header and "FTSR1" in header
    assert "#define IWDG1" in header
    assert "#define IWDG " not in header and "#define IWDG(" not in header
    assert "FDCAN_GlobalTypeDef" in header
    assert "SYSCFG_TypeDef" in header


def test_firmware_parity_audit_still_passes(tmp_path):
    spec = _load_spec("humanoid_h2_1830")
    _, audit = write_day5_pack(spec, tmp_path, export_urdf(spec))
    assert audit["passed"] is True
    assert audit["safety_guards"]["passed"] is True


@needs_gpp
def test_committed_pipeline_firmware_compiles():
    committed = ROOT / "examples/humanoid_h2_1830/pipeline_out" / \
        "05_sim_twin" / "05_stm32h7_firmware.cpp"
    assert committed.is_file()
    proc = subprocess.run(
        [GPP, "-std=c++17", "-fsyntax-only", "-Wall", "-Wextra",
         "-Werror", "-I", str(STUB_DIR), str(committed)],
        capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr


# ----------------------------------------------------------------------
# Packaging assets + CI
# ----------------------------------------------------------------------

def test_manifest_includes_non_python_assets():
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    assert "recursive-include references *.md" in manifest
    assert "recursive-include examples *.json" in manifest
    assert "recursive-include skills *.md" in manifest
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "include-package-data = true" in pyproject


def test_ci_runs_real_gpp_firmware_check():
    text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "g++ -std=c++17 -fsyntax-only" in text
    assert "-Wall -Wextra -Werror" in text
    assert "tools/cmsis_stub" in text
    assert "firmware" in text.lower()


# ----------------------------------------------------------------------
# SKILL.md portability + README stage names
# ----------------------------------------------------------------------

def _frontmatter(text):
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    return text[4:end]


def test_skill_md_frontmatter_strict_and_portable():
    text = (ROOT / "skills/forgebot-orchestrator/SKILL.md").read_text(
        encoding="utf-8")
    fm = _frontmatter(text)
    lines = [l for l in fm.splitlines() if l.strip()]
    # Every top-level value with a colon inside must be quoted.
    for line in lines:
        if line.startswith(" ") or line.startswith("-"):
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if ": " in value:
            assert value.startswith('"') and value.endswith('"'), line
    desc = next(l for l in lines if l.startswith("description:"))
    assert desc.startswith('description: "')
    assert "11.0.0" in fm
    for banned in ("google:show_file", "ask_question"):
        assert banned not in text
    lower = text.lower()
    for hinglish in ("bhai", "seedha", "karke"):
        assert hinglish not in lower


def test_skill_md_synced_with_v11_surface():
    text = (ROOT / "skills/forgebot-orchestrator/SKILL.md").read_text(
        encoding="utf-8")
    for tool in ("forgebot_doctor", "forgebot_list_examples",
                 "forgebot_run_pipeline", "forgebot_audit_rules",
                 "forgebot_generate_bom", "forgebot_generate_dashboard",
                 "forgebot_audit_pcb_power", "forgebot_install_agent"):
        assert tool in text
    for token in ("v11.0.0", "08_COTS_Wiring_Guide.md",
                  "00_ForgeBot_Master_Dashboard.html",
                  "01 · Interactive Anatomy", "07 · Multi-Vendor BOM"):
        assert token in text
    for robot in ("humanoid_h2_1830", "rover_x9_amr", "cobot_6x_pro",
                  "quadruped_q4_dog"):
        assert robot in text


def test_readme_uses_clean_stage_names_no_day_jargon():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "Day " not in text
    for stage in ("01 · Interactive Anatomy", "02 · Mechanical CAD",
                  "03 · 4-Layer PCB", "04 · Physics",
                  "05 · Sim-to-Real", "06 · Hardware Rules",
                  "07 · Multi-Vendor BOM"):
        assert stage in text
    # Safety warning survives the rename (no overclaim revival).
    assert "DO NOT fabricate" in text
    assert "0 DRC violations" not in text
