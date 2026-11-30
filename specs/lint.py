"""Validate pre-implementation specs: schema, anti-boilerplate, purity, and links."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import TypedDict

import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SPECS_ROOT = REPO_ROOT / "specs"
BOILERPLATE = frozenset(
    {"n/a", "na", "none", "tbd", "todo", "not applicable", "placeholder"}
)
INV_DEF_RE = re.compile(r"\*\*(INV-[A-Z]+-[0-9]{2,})\b")
IMPL_PATH_RE = re.compile(
    r"(?:^|[\s`'\"])(?:api|web|dify-agent|dify-agent-runtime|e2e)/[A-Za-z0-9_./-]+"
)


class FailureModeEntry(TypedDict):
    condition: str
    contract: str


class RejectedAlternativeEntry(TypedDict):
    option: str
    why_rejected: str


class RequirementFrontmatter(TypedDict):
    id: str
    capability: str
    tier: str
    status: str
    domain_entities: list[str]
    invariants: list[str]
    failure_modes: list[FailureModeEntry]
    rejected_alternatives: list[RejectedAlternativeEntry]
    non_goals: list[str]
    acceptance: dict[str, str]


def _split_frontmatter(text: str, path: Path) -> RequirementFrontmatter:
    lines = text.splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        raise ValueError(f"{path}: missing YAML frontmatter")
    end_idx = next(
        (idx for idx, line in enumerate(lines[1:], start=1) if line.strip() == "---"),
        None,
    )
    if end_idx is None:
        raise ValueError(f"{path}: unterminated YAML frontmatter")
    loaded: object = yaml.safe_load("\n".join(lines[1:end_idx]))
    if not isinstance(loaded, dict):
        raise TypeError(f"{path}: frontmatter must be a YAML mapping")
    return loaded  # type: ignore[return-value]


def _check_not_boilerplate(value: str, context: str) -> None:
    normalized = value.strip().lower()
    if normalized in BOILERPLATE:
        raise ValueError(f"{context}: boilerplate value {value!r} is not allowed")


def _check_spec_target(target: str, context: str) -> None:
    rel_path = target.split("#", 1)[0]
    if not rel_path.startswith("specs/"):
        raise ValueError(f"{context}: target must live under specs/, got {rel_path!r}")
    resolved = REPO_ROOT / rel_path
    if not resolved.exists():
        raise ValueError(f"{context}: referenced path does not exist: {rel_path}")


def _check_no_implementation_refs(text: str, path: Path) -> None:
    match = IMPL_PATH_RE.search(text)
    if match is not None:
        raise ValueError(
            f"{path}: pre-implementation spec must not reference code paths ({match.group(0).strip()!r})"
        )


def _collect_invariants() -> set[str]:
    invariants: set[str] = set()
    for path in sorted((SPECS_ROOT / "invariants").glob("*.md")):
        content = path.read_text(encoding="utf-8")
        _check_no_implementation_refs(content, path)
        invariants.update(INV_DEF_RE.findall(content))
    return invariants


def validate_index() -> None:
    index_path = SPECS_ROOT / "index.yaml"
    content = index_path.read_text(encoding="utf-8")
    _check_no_implementation_refs(content, index_path)
    data: object = yaml.safe_load(content)
    if not isinstance(data, dict) or not isinstance(data.get("capabilities"), dict):
        raise TypeError(f"{index_path}: must contain a 'capabilities' mapping")

    for name, entry in data["capabilities"].items():
        if entry.get("tier") not in {"A", "B", "C"}:
            raise ValueError(f"{index_path}#{name}: invalid tier {entry.get('tier')!r}")
        for key in ("spec", "invariants", "model", "vectors"):
            if key in entry:
                _check_spec_target(entry[key], f"{index_path}#{name}.{key}")


def validate_capabilities(known_invariants: set[str]) -> list[str]:
    schema: object = yaml.safe_load(
        (SPECS_ROOT / "schema" / "requirement.schema.json").read_text(encoding="utf-8")
    )
    assert isinstance(schema, dict)
    validated_ids: list[str] = []

    for path in sorted((SPECS_ROOT / "capabilities").glob("*.md")):
        content = path.read_text(encoding="utf-8")
        _check_no_implementation_refs(content, path)
        meta = _split_frontmatter(content, path)
        jsonschema.validate(instance=meta, schema=schema)

        for inv_id in meta["invariants"]:
            if inv_id not in known_invariants:
                raise ValueError(
                    f"{path}: unknown invariant {inv_id!r} (not defined in specs/invariants/)"
                )

        for item in meta["failure_modes"]:
            _check_not_boilerplate(item["condition"], f"{path}#failure_modes.condition")
            _check_not_boilerplate(item["contract"], f"{path}#failure_modes.contract")

        for item in meta["rejected_alternatives"]:
            _check_not_boilerplate(
                item["option"], f"{path}#rejected_alternatives.option"
            )
            _check_not_boilerplate(
                item["why_rejected"], f"{path}#rejected_alternatives.why_rejected"
            )

        for item in meta["non_goals"]:
            _check_not_boilerplate(item, f"{path}#non_goals")

        for kind, target in meta["acceptance"].items():
            _check_spec_target(target, f"{path}#acceptance.{kind}")

        validated_ids.append(meta["id"])

    return validated_ids


def main() -> int:
    validate_index()
    known_invariants = _collect_invariants()
    req_ids = validate_capabilities(known_invariants)
    print(
        f"specs/lint.py OK: {len(req_ids)} requirement(s), {len(known_invariants)} invariant(s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
