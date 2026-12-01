"""Frozen dev/test gold split, its integrity hash and the score-once test guard.

Prompt and configuration work may only look at dev results. The test subset is
hashed over its manifest entries and source text, so a change to membership,
labels or text is detected. Each configuration may be scored on test only once.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .store import encode
from .trace import digest, stamp

SPLITS_FILE = "splits.json"
SCORE_LOG = "test_score_log.jsonl"
SPLIT_NAMES = ("dev", "test")
RELEASE_SPLIT_SHA256 = "6779a7bea0aea20beb9988d04a82e726e25dc2768690501f0b9e0b540482a6f5"


def stratum(document: dict) -> str:
    if document.get("label_uncertain"):
        return "uncertain"
    if document["relevant"]:
        return "certain_positive"
    return "hard_negative" if document.get("hard_negative") else "easy_negative"


def test_subset_sha256(manifest: dict, test_ids, directory: Path) -> str:
    """Hash every test manifest entry together with the bytes of its source text."""
    wanted = set(test_ids)
    entries = [d for d in manifest["documents"] if d["id"] in wanted]
    missing = wanted - {d["id"] for d in entries}
    if missing:
        raise ValueError(f"Test documents missing from manifest: {sorted(missing)}")
    payload = [
        {"entry": d, "text_sha256": hashlib.sha256((directory / d["text_file"]).read_bytes()).hexdigest()}
        for d in sorted(entries, key=lambda d: d["id"])
    ]
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def load(directory: Path) -> dict | None:
    path = Path(directory) / SPLITS_FILE
    return json.loads(path.read_text()) if path.is_file() else None


def verify(manifest: dict, directory: Path, splits: dict) -> None:
    """Refuse a test subset that changed after the freeze, or an unassigned document."""
    dev, test = set(splits["dev_ids"]), set(splits["test_ids"])
    if dev & test:
        raise ValueError(f"Documents in both splits: {sorted(dev & test)}")
    documents = {d["id"] for d in manifest["documents"]}
    if documents != dev | test:
        raise ValueError(
            f"Every gold document needs exactly one split. Unassigned: {sorted(documents - dev - test)}; "
            f"unknown: {sorted((dev | test) - documents)}"
        )
    actual = test_subset_sha256(manifest, test, directory)
    if actual != splits["test_manifest_sha256"]:
        raise ValueError(
            "Frozen test split changed after the freeze: "
            f"expected {splits['test_manifest_sha256']}, found {actual}"
        )


def release_partitions(directory, documents):
    raw = (directory / "splits.json").read_bytes()
    if digest(raw) != RELEASE_SPLIT_SHA256:
        raise ValueError("Frozen split hash mismatch")
    split = json.loads(raw)
    dev, test = set(split["dev"]), set(split["test"])
    by_id = {d["id"]: d for d in documents}
    if dev & test or set(by_id) != dev | test or len(by_id) != len(documents):
        raise ValueError("Split membership differs from the gold manifest")
    locked = [by_id[key] for key in sorted(test)]
    if digest(json.dumps(locked, sort_keys=True, separators=(",", ":"))) != split["test_records_sha256"]:
        raise ValueError("Frozen test labels or source identities changed")
    return split


def select(manifest: dict, directory: Path, split: str | None) -> list[dict]:
    """Return the documents to score. Any recorded split is integrity-checked first."""
    splits = load(directory)
    if splits is not None and "test_records_sha256" in splits:
        archived = release_partitions(directory, manifest["documents"])
        splits = {f"{side}_ids": archived[side] for side in SPLIT_NAMES}
    elif splits is not None:
        verify(manifest, directory, splits)
    if split is None:
        return manifest["documents"]
    if split not in SPLIT_NAMES:
        raise ValueError(f"Unknown split: {split}")
    if splits is None:
        raise ValueError(f"{SPLITS_FILE} is required to score a named split")
    chosen = set(splits[f"{split}_ids"])
    return [d for d in manifest["documents"] if d["id"] in chosen]


def fingerprint(extractor: str, model: str, prompt_hashes: dict, settings: dict, aliases: dict) -> str:
    """Identity of what is being scored: changing any of these is a new configuration."""
    payload = {"extractor": extractor}
    if extractor == "llm":
        payload.update(model=model, prompt_hashes=prompt_hashes, settings=settings, aliases=aliases)
    return hashlib.sha256(encode(payload).encode()).hexdigest()


def score_log(directory: Path) -> list[dict]:
    path = Path(directory) / SCORE_LOG
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def guard_test_scoring(directory: Path, key: str, provider_mode: str, cassette_sha256: str | None) -> None:
    """Allow one live scoring per configuration; replaying its own recording is not a new look."""
    for entry in score_log(directory):
        if entry["fingerprint"] != key:
            continue
        if provider_mode == "replay" and cassette_sha256 and entry.get("cassette_sha256") == cassette_sha256:
            return
        raise ValueError(
            f"This configuration was already scored on the test split in run {entry['run_id']}. "
            "Test is scored once per final configuration."
        )


def record_test_score(directory: Path, key: str, report: dict) -> None:
    entry = {
        "fingerprint": key, "run_id": report["run_id"], "recorded": stamp(),
        "extractor": report["extractor"], "model": report["model"],
        "prompt_version": report.get("prompt_version"),
        "cassette_sha256": report.get("cassette_sha256"),
        "provider_mode": report.get("provider_mode"),
    }
    with (Path(directory) / SCORE_LOG).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, sort_keys=True) + "\n")
