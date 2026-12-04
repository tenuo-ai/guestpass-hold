#!/usr/bin/env python3
"""Sync action.yml (and README example pin) from upstream tenuo-ai/guestpass/actions/hold."""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
import yaml

VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?$")
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


def extract_inputs_block(upstream_text: str) -> str:
    """Return the raw `inputs:` section from upstream action.yml up to `runs:`."""
    lines = upstream_text.splitlines(keepends=True)
    start = None
    end = None
    for idx, line in enumerate(lines):
        if start is None and line.startswith("inputs:"):
            start = idx
        elif start is not None and re.match(r"^[A-Za-z_][A-Za-z0-9_-]*:", line):
            end = idx
            break
    if start is None or end is None:
        raise ValueError("could not locate `inputs:` followed by `runs:` in upstream action.yml")
    return "".join(lines[start:end]).rstrip("\n")


def extract_header_block(target_text: str) -> str:
    """Return everything in target action.yml before `inputs:`."""
    lines = target_text.splitlines(keepends=True)
    for idx, line in enumerate(lines):
        if line.startswith("inputs:"):
            header = "".join(lines[:idx]).rstrip("\n")
            # Remove any stale pre-release comment if present
            header_lines = [
                ln
                for ln in header.splitlines()
                if not ln.startswith("# Pre-release pin below")
                and not ln.startswith("# (which bundles Linux and macOS")
            ]
            return "\n".join(header_lines).rstrip("\n")
    raise ValueError("could not locate `inputs:` in target action.yml")


def build_runs_block(release_sha: str, version: str, input_keys: list[str]) -> str:
    with_lines = "\n".join(f"        {key}: ${{{{ inputs.{key} }}}}" for key in input_keys)
    return (
        "runs:\n"
        "  using: composite\n"
        "  steps:\n"
        f"    - uses: tenuo-ai/guestpass/actions/hold@{release_sha} # v{version}\n"
        "      with:\n"
        f"{with_lines}\n"
    )


def validate_action(action_text: str, release_sha: str, expected_keys: list[str]) -> None:
    action = yaml.safe_load(action_text)
    assert action.get("name"), "name missing"
    desc = str(action.get("description", "")).strip()
    assert 1 <= len(desc) <= 125, f"Marketplace description length {len(desc)} > 125"
    assert action.get("branding", {}).get("icon"), "branding.icon missing"
    assert action.get("branding", {}).get("color"), "branding.color missing"

    declared = list(action["inputs"].keys())
    steps = action["runs"]["steps"]
    assert len(steps) == 1, "expected single forwarding step"
    expected_uses = f"tenuo-ai/guestpass/actions/hold@{release_sha}"
    assert steps[0]["uses"] == expected_uses, f"unexpected uses: {steps[0]['uses']}"
    forwarded = list(steps[0]["with"].keys())
    assert declared == expected_keys, f"declared inputs mismatch: {declared} != {expected_keys}"
    assert forwarded == expected_keys, f"forwarded inputs mismatch: {forwarded} != {expected_keys}"


def update_readme(readme_path: pathlib.Path, version: str) -> None:
    text = readme_path.read_text(encoding="utf-8")
    updated = re.sub(
        r"(uses:\s*tenuo-ai/guestpass-hold@v)[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?",
        rf"\g<1>{version}",
        text,
    )
    assert "\u2014" not in updated and "\u2013" not in updated, "em/en dash in README.md"
    readme_path.write_text(updated, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", required=True)
    parser.add_argument("--release-sha", required=True)
    parser.add_argument("--upstream", required=True, type=pathlib.Path)
    parser.add_argument("--target", required=True, type=pathlib.Path)
    parser.add_argument("--readme", type=pathlib.Path)
    args = parser.parse_args()

    version = args.version.removeprefix("v")
    if not VERSION_RE.match(version):
        print(f"invalid version: {args.version!r}", file=sys.stderr)
        return 1
    if not SHA_RE.match(args.release_sha):
        print(f"invalid release SHA: {args.release_sha!r}", file=sys.stderr)
        return 1

    upstream_text = args.upstream.read_text(encoding="utf-8")
    upstream_yaml = yaml.safe_load(upstream_text)
    input_keys = list(upstream_yaml["inputs"].keys())
    if not input_keys:
        print("upstream action.yml defines no inputs", file=sys.stderr)
        return 1

    header = extract_header_block(args.target.read_text(encoding="utf-8"))
    inputs_block = extract_inputs_block(upstream_text)
    runs_block = build_runs_block(args.release_sha, version, input_keys)
    new_action = f"{header}\n{inputs_block}\n\n{runs_block}"

    validate_action(new_action, args.release_sha, input_keys)
    args.target.write_text(new_action, encoding="utf-8")

    if args.readme is not None and args.readme.exists():
        update_readme(args.readme, version)

    print(f"Synced {args.target} to v{version} ({args.release_sha}, {len(input_keys)} inputs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
