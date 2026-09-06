#!/usr/bin/env python3
"""
Validate a Kaggriculture submission before uploading.

Accepts:
  submit/*.py            single-file agent
  submit/*.ipynb         notebook agent (validates cells tagged "agent")
  submission.tar.gz      packaged agent (validates main.py inside)

Gates: stdlib-only imports, agent(obs) exists, no network/file I/O,
size < 100 MiB. Optional --match runs a quick local game vs starter.

Usage:
  python scripts/validate_submit.py submit/kaggriculture-agent.ipynb
  python scripts/validate_submit.py submit/main.py --match
  python scripts/validate_submit.py submission.tar.gz --match --episodes 3
"""
import argparse
import ast
import json
import os
import sys
import tarfile
import tempfile

MAX_SIZE = 100 * 1024 * 1024
ALLOWED_MODULES = {"random"}
FORBIDDEN_CALLS = {
    "open", "input", "eval", "exec", "compile",
    "socket", "connect", "urlopen", "urlretrieve",
    "system", "popen", "check_output", "Popen",
    "call", "fork", "execv", "spawn",
}
FORBIDDEN_IMPORTS = {
    "socket", "urllib", "http", "requests", "subprocess",
    "os", "sys", "pathlib", "shutil", "glob", "io", "zipfile",
    "tarfile", "gzip", "pickle", "ctypes", "multiprocessing",
    "threading", "asyncio", "ftplib", "smtplib", "telnetlib",
}
AGENT_TAG = "agent"


def extract_source(path):
    """Return (source_text, display_label) for .py / .ipynb / .tar.gz inputs."""
    lower = path.lower()
    if lower.endswith(".py"):
        with open(path, "r", encoding="utf-8") as f:
            return f.read(), path
    if lower.endswith(".ipynb"):
        with open(path, "r", encoding="utf-8") as f:
            nb = json.load(f)
        parts = []
        for i, cell in enumerate(nb.get("cells", [])):
            if cell.get("cell_type") != "code":
                continue
            tags = cell.get("metadata", {}).get("tags", [])
            if AGENT_TAG in tags:
                parts.append(f"# --- notebook cell {i} ---\n")
                parts.append("".join(cell.get("source", [])))
        if not parts:
            raise ValueError(f"no cells tagged '{AGENT_TAG}' found in {path}")
        return "".join(parts), f"{path} (tagged '{AGENT_TAG}' cells)"
    if lower.endswith(".tar.gz") or lower.endswith(".tgz"):
        with tarfile.open(path, "r:gz") as bundle:
            names = bundle.getnames()
            if "main.py" not in names:
                raise ValueError(f"tar.gz has no main.py at root; got {names}")
            with tempfile.TemporaryDirectory() as td:
                bundle.extract("main.py", td)
                with open(os.path.join(td, "main.py"), "r", encoding="utf-8") as f:
                    return f.read(), f"{path} (main.py)"
    raise ValueError(f"unsupported input type: {path} (use .py, .ipynb, or .tar.gz)")


def check_imports(tree):
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mod = alias.name.split(".")[0]
                if mod not in ALLOWED_MODULES:
                    problems.append(f"line {node.lineno}: import {alias.name} (not allowed)")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module.split(".")[0] if node.module else ""
            if mod and mod not in ALLOWED_MODULES:
                problems.append(f"line {node.lineno}: from {node.module} import ... (not allowed)")
    return problems


def check_forbidden_calls(tree):
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = None
            if isinstance(fn, ast.Name):
                name = fn.id
            elif isinstance(fn, ast.Attribute):
                name = fn.attr
            if name and name in FORBIDDEN_CALLS:
                problems.append(f"line {node.lineno}: call to '{name}' (network/file I/O not allowed)")
    return problems


def check_agent_exists(tree):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "agent":
            args = [a.arg for a in node.args.args]
            if len(args) == 1:
                return []
            return [f"agent() must take exactly one arg (obs), got {args}"]
    return ["no agent(obs) function found"]


def check_source(src):
    problems = []
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    problems += check_imports(tree)
    problems += check_forbidden_calls(tree)
    problems += check_agent_exists(tree)
    return problems


def validate(path, with_match=False, episodes=1):
    problems = []
    size = os.path.getsize(path)
    if size > MAX_SIZE:
        problems.append(f"file too large: {size / 1e6:.1f} MiB (max {MAX_SIZE / 1e6:.0f} MiB)")

    try:
        src, label = extract_source(path)
    except (OSError, ValueError, json.JSONDecodeError, tarfile.TarError) as e:
        problems.append(f"cannot read input: {e}")
        return problems

    problems += check_source(src)

    if with_match:
        problems += run_local_match(src, label, episodes)

    return problems


def run_local_match(src, label, episodes=1):
    try:
        from kaggle_environments import make
    except ImportError:
        return ["--match requires kaggle-environments (pip install kaggle-environments)"]

    problems = []
    try:
        ns = {}
        exec(compile(src, label, "exec"), ns)
        agent_fn = ns.get("agent")
        if agent_fn is None:
            return ["agent(obs) not found in extracted source"]
        for i in range(episodes):
            env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": i}, debug=True)
            env.run([agent_fn, "starter"])
            r0 = env.steps[-1][0].reward
            r1 = env.steps[-1][1].reward
            print(f"  match {i} (seed {i}): ${r0:.0f} vs starter ${r1:.0f} -> {'WIN' if r0 > r1 else 'LOSS' if r1 > r0 else 'TIE'}")
            if r0 is None:
                problems.append(f"match {i}: agent returned invalid action (no reward)")
                break
    except Exception as e:
        problems.append(f"match failed: {e}")
    return problems


def main():
    ap = argparse.ArgumentParser(description="Gate a Kaggriculture submission.")
    ap.add_argument("path", default="submit/kaggriculture-agent.ipynb", nargs="?")
    ap.add_argument("--match", action="store_true", help="run local game(s) vs starter")
    ap.add_argument("--episodes", type=int, default=1)
    args = ap.parse_args()

    problems = validate(args.path, with_match=args.match, episodes=args.episodes)

    if problems:
        print(f"BLOCKED: {args.path}")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print(f"OK: {args.path} ({os.path.getsize(args.path) / 1024:.1f} KiB) is safe to submit")
    sys.exit(0)


if __name__ == "__main__":
    main()