"""One-time generator for eval/gold/splits.json. Kept for provenance.

Run once before any model measurement. It refuses to overwrite an existing split.
Assignment uses manifest strata and source-overlap groups only, with a fixed seed.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

from deal_agent.splits import SPLITS_FILE, stratum, test_subset_sha256

GOLD = Path(__file__).resolve().parent
SEED = 20261110
TARGET_TEST_FRACTION = 0.44
TRIALS = 200_000

# Documents from one source, or one arrangement with the same evidence pattern,
# stay in one split so that test text does not leak into dev by near-duplication.
GROUPS = {
    "amd_openai_2025": ["amd_openai_chips_2025", "amd_openai_warrant_2025"],
    "amd_anthropic_2026_release": ["amd_anthropic_equity_2026", "amd_anthropic_chips_2026"],
    "nscale_s1_2026": ["nscale_anthropic_2026", "nscale_microsoft_2026", "nscale_nvidia_warrants"],
    "amazon_anthropic_notes": ["amazon_anthropic_2023", "amazon_anthropic_2024"],
}


def main():
    target = GOLD / SPLITS_FILE
    if target.exists():
        raise SystemExit(f"{target} already exists; the split is frozen.")
    manifest = json.loads((GOLD / "manifest.json").read_text())
    by_id = {d["id"]: d for d in manifest["documents"]}
    grouped = {member for members in GROUPS.values() for member in members}
    groups = [members for members in GROUPS.values()]
    groups += [[d["id"]] for d in manifest["documents"] if d["id"] not in grouped]
    totals = Counter(stratum(d) for d in manifest["documents"])
    documents = len(manifest["documents"])

    def cost(test_ids):
        counts = Counter(stratum(by_id[i]) for i in test_ids)
        return sum((counts[s] / totals[s] - TARGET_TEST_FRACTION) ** 2 for s in totals)

    def valid(test_ids):
        if not 0.40 <= len(test_ids) / documents <= 0.50:
            return False
        test = Counter(stratum(by_id[i]) for i in test_ids)
        return all(0 < test[s] < totals[s] for s in totals)

    rng = random.Random(SEED)
    best, best_cost = None, float("inf")
    for _ in range(TRIALS):
        test_ids = [i for group in groups if rng.random() < TARGET_TEST_FRACTION for i in group]
        if valid(test_ids):
            value = cost(test_ids)
            if value < best_cost:
                best, best_cost = test_ids, value
    if best is None:
        raise SystemExit("No valid split found")

    test_ids = sorted(best)
    dev_ids = sorted(set(by_id) - set(best))
    counts = {name: dict(Counter(stratum(by_id[i]) for i in ids))
              for name, ids in (("dev", dev_ids), ("test", test_ids))}
    target.write_text(json.dumps({
        "version": 1,
        "frozen_on": "2026-11-10",
        "method": ("Seeded search over source-overlap groups for the assignment closest to a "
                   f"{TARGET_TEST_FRACTION:.0%} test share in every stratum. Made before any model run. "
                   "Uses manifest strata and groups only."),
        "seed": SEED,
        "trials": TRIALS,
        "policy": ("Prompt and configuration tuning may only look at dev results. Test is scored once "
                   "per final configuration. New gold documents join dev only. Editing a test label, "
                   "or its text, fails the integrity hash."),
        "groups": GROUPS,
        "documents_at_freeze": documents,
        "test_fraction_at_freeze": round(len(test_ids) / documents, 4),
        "strata_at_freeze": counts,
        "dev_ids": dev_ids,
        "test_ids": test_ids,
        "test_manifest_sha256": test_subset_sha256(manifest, test_ids, GOLD),
    }, indent=2) + "\n")
    print(json.dumps({"dev": len(dev_ids), "test": len(test_ids), "strata": counts}, indent=2))


if __name__ == "__main__":
    main()
