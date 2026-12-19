"""Shared access to the Golden Dataset.

Both the deterministic demo pipelines and the evaluation harness read the same
file.  Live pipelines never receive these labels; only ``MOCK_MODE`` uses the
``mock`` hints to reproduce a stable demo.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .config import GOLDEN_DATASET_PATH


@lru_cache(maxsize=4)
def load_golden_dataset(path: str | Path = GOLDEN_DATASET_PATH) -> dict[str, Any]:
    dataset_path = Path(path)
    with dataset_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    cases = payload.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"Golden dataset at {dataset_path} has no cases")
    seen: set[str] = set()
    for case in cases:
        case_id = case.get("id")
        if not case_id or case_id in seen:
            raise ValueError(f"Golden dataset contains a missing or duplicate case id: {case_id!r}")
        seen.add(case_id)
        if case.get("category") not in {"contradiction", "risk_gap", "decoy"}:
            raise ValueError(f"Case {case_id} has an invalid category")
        if not case.get("citations"):
            raise ValueError(f"Case {case_id} must include at least one citation")
    return payload


def golden_cases() -> list[dict[str, Any]]:
    return list(load_golden_dataset()["cases"])


def issue_cases() -> list[dict[str, Any]]:
    return [case for case in golden_cases() if case.get("expected_issue")]


def decoy_cases() -> list[dict[str, Any]]:
    return [case for case in golden_cases() if case.get("category") == "decoy"]
