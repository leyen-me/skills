#!/usr/bin/env python3
"""Validate a long-running prompt pack produced by create-long-running-prompt.

Usage:
    python check_pack.py long-run/v8-rust

Exit codes: 0 = no errors (warnings allowed), 1 = errors found.
Only the Python standard library is used.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REQUIRED_FILES = [
    "PROMPT.md",
    "PROJECT.md",
    "VERIFY.md",
    "ROLES.md",
    "STATE.md",
    "MEMORY.md",
    "DEVIATIONS.md",
]

STATE_KEYS = ["MILESTONE:", "NEXT:", "DONE:", "OPEN:", "DECISIONS:", "LAST COMMANDS:"]

PROJECT_SECTIONS = [
    "## Goal",
    "## Scope",
    "## Assumptions",
    "## Success criteria",
    "## Milestones",
    "## Risks",
]

PROMPT_SECTIONS = [
    "## Mission",
    "## Definition of done",
    "## Non-goals",
    "## The loop",
    "## Verification tiers",
    "## Rules",
    "## Handoff",
    "## Stop conditions",
]

VERIFY_SECTIONS = ["## What", "## Commands", "## Thresholds", "## Stop conditions"]

# Commands that are part of a normal POSIX shell / build environment.
BASE_TOOLS = {
    "test", "cd", "echo", "printf", "grep", "sort", "comm", "awk", "sed", "wc",
    "cat", "ls", "tee", "diff", "time", "nm", "head", "tail", "true", "false",
    "sh", "bash", "zsh", "which", "env", "mkdir", "rm", "cp", "mv", "touch",
    "find", "xargs", "tr", "uniq", "cut", "date", "sleep",
}

KNOWN_TOOL_WORDS = BASE_TOOLS | {
    "cargo", "rustc", "rustup", "make", "git", "cc", "clang", "gcc", "jq",
    "python", "python3", "node", "npm", "pnpm", "yarn", "go", "javac", "java",
    "dotnet", "cmake", "ninja", "bazel", "docker", "podman", "curl", "wget",
    "pytest", "tox", "uv", "poetry", "mypy", "ruff", "eslint", "tsc", "deno",
}


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, msg: str) -> None:
        self.errors.append(msg)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)

    def ok(self) -> bool:
        return not self.errors


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def segments(span: str) -> list[str]:
    """Split a shell command into simple commands on pipes and operators."""
    parts = re.split(r"\|\||&&|\||;", span)
    return [p.strip() for p in parts if p.strip()]


def command_words(span: str) -> list[str]:
    """First executable word of each simple command in a shell line."""
    words: list[str] = []
    for seg in segments(span):
        # Drop leading VAR=value assignments and sudo.
        toks = seg.split()
        while toks and ("=" in toks[0] and not toks[0].startswith("-")):
            toks = toks[1:]
        if toks and toks[0] == "sudo":
            toks = toks[1:]
        if toks:
            words.append(toks[0].split("/")[-1])
    return words


def backticked_commands(text: str) -> list[str]:
    """Return plausible shell commands found in inline code spans."""
    cmds: list[str] = []
    for span in re.findall(r"`([^`\n]+)`", text):
        span = span.strip()
        if not span or "\n" in span:
            continue
        words = command_words(span)
        if any(w in KNOWN_TOOL_WORDS for w in words):
            cmds.append(span)
    return cmds


def fenced_commands(text: str) -> list[str]:
    """First tokens of lines inside ``` code fences."""
    cmds: list[str] = []
    for block in re.findall(r"```[^\n]*\n(.*?)```", text, re.S):
        for line in block.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            first = line.split()[0].split("/")[-1]
            if first in KNOWN_TOOL_WORDS:
                cmds.append(line)
    return cmds


def toolchain_section(prompt: str) -> str:
    m = re.search(r"^##\s+Toolchain.*?$(.*?)(?=^##\s|\Z)", prompt, re.M | re.S)
    return m.group(1) if m else ""


def declared_tools(prompt: str) -> set[str]:
    section = toolchain_section(prompt)
    declared: set[str] = set()
    for cmd in backticked_commands(section):
        declared |= {w for w in command_words(cmd) if w in KNOWN_TOOL_WORDS}
    for cmd in fenced_commands(section):
        declared |= {w for w in command_words(cmd) if w in KNOWN_TOOL_WORDS}
    # Installing the Rust toolchain via rustup also provides rustc and cargo.
    if "rustup" in declared:
        declared |= {"rustc", "cargo"}
    if "cargo" in declared:
        declared.add("rustc")
    return declared


def check_required_files(root: Path, r: Report) -> None:
    for name in REQUIRED_FILES:
        if not (root / name).is_file():
            r.error(f"missing required file: {name}")

    contracts = sorted((root / "contracts").glob("CONTRACT-*.md"))
    if not contracts:
        r.error("missing contracts/CONTRACT-0.md")
    else:
        ids = [int(m.group(1)) for p in contracts if (m := re.search(r"CONTRACT-(\d+)", p.name))]
        if ids and 0 not in ids:
            r.error("contracts/CONTRACT-0.md is required (walking skeleton)")
        if ids and sorted(ids) != list(range(min(ids), max(ids) + 1)):
            r.warn(f"contract ids are not contiguous: {sorted(ids)}")


def check_state(root: Path, r: Report) -> None:
    p = root / "STATE.md"
    if not p.is_file():
        return
    text = read(p)
    for key in STATE_KEYS:
        if key not in text:
            r.error(f"STATE.md missing key: {key}")


def check_sections(root: Path, r: Report) -> None:
    checks = [
        ("PROJECT.md", PROJECT_SECTIONS),
        ("PROMPT.md", PROMPT_SECTIONS),
        ("VERIFY.md", VERIFY_SECTIONS),
    ]
    for filename, sections in checks:
        p = root / filename
        if not p.is_file():
            continue
        text = read(p)
        for section in sections:
            if section not in text:
                r.warn(f"{filename} missing section: {section}")


def check_commands(root: Path, r: Report) -> None:
    prompt_path = root / "PROMPT.md"
    if not prompt_path.is_file():
        return
    prompt = read(prompt_path)

    declared = declared_tools(prompt)
    used: dict[str, set[str]] = {}
    for md in root.rglob("*.md"):
        for cmd in backticked_commands(read(md)):
            for tool in command_words(cmd):
                if tool in KNOWN_TOOL_WORDS:
                    used.setdefault(tool, set()).add(md.name)

    for tool, files in sorted(used.items()):
        if tool in BASE_TOOLS or tool in declared:
            continue
        r.error(
            f"command dependency `{tool}` is used in {sorted(files)} "
            f"but not declared in PROMPT.md's Toolchain section"
        )


def check_crates(root: Path, r: Report) -> None:
    prompt_path = root / "PROMPT.md"
    if not prompt_path.is_file():
        return
    prompt = read(prompt_path)
    layout = set(re.findall(r"crates/([A-Za-z0-9_.-]+)/", prompt))
    if not layout:
        r.warn("PROMPT.md does not define a crates/ layout (fine for non-Rust projects)")
        return

    referenced: set[str] = set()
    for md in root.rglob("*.md"):
        text = read(md)
        for m in re.finditer(r"-p\s+([A-Za-z0-9_.-]+)", text):
            referenced.add(m.group(1))
        for m in re.finditer(r"--package[= ]+([A-Za-z0-9_.-]+)", text):
            referenced.add(m.group(1))

    missing = referenced - layout
    if missing:
        r.error(f"commands reference packages not in the crate layout: {sorted(missing)}")

    # Every crate directory mentioned in the layout should be referenced somewhere,
    # otherwise the layout describes vapor.
    unreferenced = layout - referenced
    if unreferenced:
        r.warn(f"crate directories never referenced by a command: {sorted(unreferenced)}")


def check_criteria(root: Path, r: Report) -> None:
    for contract in sorted((root / "contracts").glob("CONTRACT-*.md")):
        text = read(contract)
        if "## Criteria" not in text:
            r.error(f"{contract.name}: missing '## Criteria'")
            continue
        if "## Out of scope" not in text:
            r.warn(f"{contract.name}: missing '## Out of scope'")
        if "## Definition of done" not in text:
            r.error(f"{contract.name}: missing '## Definition of done'")

        rows = 0
        for line in text.splitlines():
            if not line.startswith("|"):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) < 2 or not re.match(r"^C\d+(\.\d+)?$", cells[0]):
                continue
            rows += 1
            if "`" not in line:
                r.error(f"{contract.name}: criterion {cells[0]} has no backticked command")
        if rows == 0:
            r.error(f"{contract.name}: no criteria rows found (expected C0.1, C1.1, ...)")


def check_estimate_anchor(root: Path, r: Report) -> None:
    p = root / "PROJECT.md"
    if not p.is_file():
        return
    text = read(p)
    if not re.search(r"(Reference|参考实现|锚点)", text, re.I):
        r.error("PROJECT.md has no estimate anchor (reference implementation) — see skill step 3")
    if not re.search(r"(OPTIMISTIC|乐观|Ratio|倍)", text, re.I):
        r.warn("PROJECT.md does not state a ratio/verdict against the reference estimate")


def check_human_gates(root: Path, r: Report) -> None:
    p = root / "PROMPT.md"
    if not p.is_file():
        return
    text = read(p)
    if not re.search(r"(Human gates|人工闸门|人工确认)", text, re.I):
        r.error("PROMPT.md has no human gates (skeleton / freeze / parity)")
    gates = len(re.findall(r"(停止并报告|human gate|人工闸门|stop for review)", text, re.I))
    if gates < 3:
        r.warn(f"only {gates} human-gate stop points found; expected at least 3")


def check_evaluator_independence(root: Path, r: Report) -> None:
    roles = root / "ROLES.md"
    prompt = root / "PROMPT.md"
    if not roles.is_file() or not prompt.is_file():
        return
    rtext = read(roles).lower()
    ptext = read(prompt).lower()
    if "fresh" not in rtext and "独立上下文" not in rtext and "新会话" not in rtext:
        r.error("ROLES.md does not require the evaluator to run in a fresh/independent context")
    if re.search(r"同时扮演|simultaneously play", ptext):
        r.error("PROMPT.md tells one agent to play generator and evaluator simultaneously")


def check_report_schema(root: Path, r: Report) -> None:
    """Fields compared with jq must exist in the frozen report schema in PROMPT.md."""
    prompt_path = root / "PROMPT.md"
    if not prompt_path.is_file():
        return
    prompt = read(prompt_path)
    blocks = [b for b in re.findall(r"\{[^{}]*\}", prompt, re.S) if '"suite"' in b and '"total"' in b]
    if not blocks:
        r.warn("PROMPT.md has no frozen report JSON schema block")
        return
    fields: set[str] = set()
    for block in blocks:
        fields |= set(re.findall(r"\"([a-zA-Z_][a-zA-Z0-9_]*)\"", block))
    if not fields:
        return

    for md in root.rglob("*.md"):
        for span in re.findall(r"`([^`\n]*)`", read(md)):
            if "jq" not in span:
                continue
            filt = span.split("jq", 1)[1]
            filt = re.sub(r"\[[^\]]*\]", "", filt)
            filt = re.sub(r"\([^)]*\)", "", filt)
            for name in re.findall(r"(?<![\w./])\.([a-zA-Z_][a-zA-Z0-9_]*)", filt):
                if name not in fields:
                    r.error(
                        f"{md.name}: jq compares top-level `.{name}` but it is not in the "
                        f"report schema declared in PROMPT.md (fields: {sorted(fields)})"
                    )


def check_suites(root: Path, r: Report) -> None:
    """Every --suite used must be listed with a committed manifest path."""
    all_text = "\n".join(read(p) for p in root.rglob("*.md"))
    used = set(re.findall(r"--suite[= ]+([A-Za-z0-9_.-]+)", all_text))
    if not used:
        return

    verify = root / "VERIFY.md"
    if not verify.is_file():
        return
    rows: list[tuple[str, str]] = []
    for line in read(verify).splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 3 and "`" in cells[0]:
            rows.append((cells[0].strip("` "), " ".join(cells[1:])))

    for suite in sorted(used):
        match = [row for row in rows if row[0] == suite]
        if not match:
            r.error(f"suite `{suite}` is used but not defined in VERIFY.md's suite table")
        elif not re.search(r"(\.toml|\.json|manifest|清单)", match[0][1], re.I):
            r.error(f"suite `{suite}` has no committed manifest/provenance in VERIFY.md")


def check_gates(root: Path, r: Report) -> None:
    for contract in sorted((root / "contracts").glob("CONTRACT-*.md")):
        if not re.search(r"(Gate|闸门)", read(contract), re.I):
            r.error(f"{contract.name}: no exit gate declared (add `Gate: <id>`)")


def check_portable_probes(root: Path, r: Report) -> None:
    bad = re.compile(r"\b(cmp|diff|od|xxd|md5|shasum|stat)\s+--version\b")
    prompt = root / "PROMPT.md"
    if prompt.is_file() and bad.search(read(prompt)):
        r.error("PROMPT.md probes a BSD tool with `--version`; use `command -v <tool>` instead")


def check_flag_definitions(root: Path, r: Report) -> None:
    """Project-specific flags must be documented in a Runner/CLI contract section."""
    generic = {
        "--release", "--workspace", "--quiet", "--version", "--help", "--no-deps",
        "--format-version", "--exact", "--lib", "--test", "--all", "--package",
        "--manifest-path", "--offline", "--locked", "--jobs", "--jobs=1",
        "-q", "-p", "-v", "-h",
    }
    prompt_path = root / "PROMPT.md"
    verify_path = root / "VERIFY.md"
    if not prompt_path.is_file() or not verify_path.is_file():
        return

    used: dict[str, set[str]] = {}
    for md in root.rglob("*.md"):
        for span in re.findall(r"`([^`\n]*)`", read(md)):
            if not re.search(r"\b(cargo|make|git|\./|bash|sh)\b", span):
                continue
            for flag in re.findall(r"(?<!\w)(--[a-z][a-z0-9-]+)", span):
                if flag in generic:
                    continue
                used.setdefault(flag, set()).add(md.name)

    if not used:
        return

    verify = read(verify_path)
    m = re.search(r"^##\s+(Runner|CLI).*?$(.*?)(?=^##\s|\Z)", verify, re.M | re.S | re.I)
    if not m:
        r.error(
            "VERIFY.md has no '## Runner' / '## CLI' contract section; "
            f"custom flags are undocumented: {sorted(used)}"
        )
        return
    section = m.group(2)
    for flag, files in sorted(used.items()):
        if flag not in section:
            r.error(f"flag `{flag}` is used in {sorted(files)} but not defined in VERIFY.md's Runner/CLI contract")


def check_initial_state(root: Path, r: Report) -> None:
    prompt = root / "PROMPT.md"
    if prompt.is_file() and not re.search(r"(初始状态|Initial state)", read(prompt), re.I):
        r.error("PROMPT.md has no 'Initial state' section (empty repo vs existing repo)")


def check_suite_sizes(root: Path, r: Report) -> None:
    """Each suite's declared case count must be asserted by a command."""
    verify = root / "VERIFY.md"
    if not verify.is_file():
        return
    all_text = "\n".join(read(p) for p in root.rglob("*.md"))
    for line in read(verify).splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3 or "`" not in cells[0]:
            continue
        suite = cells[0].strip("` ")
        if not re.match(r"^[a-z0-9_.-]+$", suite):
            continue
        m = re.search(r"\b(\d+)\b", cells[2])
        if not m:
            continue
        n = m.group(1)
        if not re.search(rf"\.total\s*==\s*{n}\b", all_text):
            r.error(f"suite `{suite}` declares {n} cases but no command asserts `.total == {n}`")


def check_calibration(root: Path, r: Report) -> None:
    verify = root / "VERIFY.md"
    if not verify.is_file():
        return
    text = read(verify)
    for m in re.finditer(r"(校准|calibration)", text, re.I):
        window = text[m.start():m.start() + 1200]
        if "TBD" in window:
            r.error("VERIFY.md calibration table still contains TBD; gate the milestone on filling it")
            return


def check_producers(root: Path, r: Report) -> None:
    """Files under tests/ or host/ used by commands must be created by a criterion."""
    prompt = root / "PROMPT.md"
    if not prompt.is_file():
        return
    layout = read(prompt)
    contracts = "\n".join(read(p) for p in sorted((root / "contracts").glob("CONTRACT-*.md")))
    producers = re.compile(r"(创建|create|write|generate|生成|写入)", re.I)

    used: set[str] = set()
    for md in root.rglob("*.md"):
        for span in re.findall(r"`([^`\n]*)`", read(md)):
            if not re.search(r"\b(cargo|make|git|\./|bash|sh|node)\b", span):
                continue
            for path in re.findall(r"\b((?:tests|host)/[A-Za-z0-9_./-]+\.[A-Za-z0-9]+)", span):
                used.add(path)

    for path in sorted(used):
        if path in layout:
            continue
        produced = any(
            path in line and producers.search(line)
            for line in contracts.splitlines()
        )
        if not produced:
            r.error(f"`{path}` is used by a command but no criterion creates it")


def check_unpinned_inputs(root: Path, r: Report) -> None:
    """A gate must not rest on a TBD oracle path, commit, or artifact."""
    checked = []
    for name in ("PROMPT.md", "STATE.md", "PROJECT.md"):
        p = root / name
        if p.is_file():
            checked.append(p)
    checked.extend(sorted((root / "contracts").glob("CONTRACT-*.md")))
    checked.extend([root / "VERIFY.md"])

    for p in checked:
        if not p.is_file():
            continue
        for lineno, line in enumerate(read(p).splitlines(), 1):
            if "TBD" not in line:
                continue
            is_gate = bool(re.match(r"\s*\|\s*C\d", line)) or "Gate:" in line
            is_input = bool(re.search(r"(path|repo|commit|digest|dump|oracle).{0,40}TBD", line, re.I))
            is_input = is_input or bool(re.search(r"TBD.{0,40}(path|repo|commit|digest|dump|oracle)", line, re.I))
            if is_gate or is_input:
                r.error(
                    f"{p.name}:{lineno}: gate/input depends on TBD — pin it or make "
                    f"'pin the oracle' an explicit milestone before any build"
                )


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    root = Path(sys.argv[1]).resolve()
    if not root.is_dir():
        print(f"not a directory: {root}")
        return 2

    r = Report()
    check_required_files(root, r)
    check_state(root, r)
    check_sections(root, r)
    check_commands(root, r)
    check_crates(root, r)
    check_criteria(root, r)
    check_estimate_anchor(root, r)
    check_human_gates(root, r)
    check_evaluator_independence(root, r)
    check_report_schema(root, r)
    check_suites(root, r)
    check_suite_sizes(root, r)
    check_calibration(root, r)
    check_producers(root, r)
    check_unpinned_inputs(root, r)
    check_gates(root, r)
    check_portable_probes(root, r)
    check_flag_definitions(root, r)
    check_initial_state(root, r)

    print(f"Pack: {root}")
    for w in r.warnings:
        print(f"WARN  {w}")
    for e in r.errors:
        print(f"ERROR {e}")

    if r.ok():
        print(f"\nOK: 0 errors, {len(r.warnings)} warnings")
        return 0
    print(f"\nFAILED: {len(r.errors)} errors, {len(r.warnings)} warnings")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
