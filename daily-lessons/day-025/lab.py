#!/usr/bin/env python3
"""Session 025: deterministic preference-data quality audit (Python standard library only)."""
from __future__ import annotations

import argparse
import collections
import json
import random
import statistics

SEED = 25025
ANNOTATORS = ("ann_expert", "ann_generalist", "ann_new")
PREFERENCE_LABELS = ("A", "B", "tie")
ALLOWED_VERDICTS = set(PREFERENCE_LABELS) | {"abstain"}


def build_synthetic_dataset(seed: int = SEED):
    """Create controlled pairwise judgments with source groups and mirrored order."""
    rng = random.Random(seed)
    rows = []
    prompt_meta = {}
    accuracies = {"ann_expert": 0.96, "ann_generalist": 0.90, "ann_new": 0.85}

    # Twelve source groups, five prompts per source, three annotators, two orders.
    for source_index in range(12):
        source_id = f"source_{source_index:02d}"
        for prompt_index in range(5):
            prompt_id = f"p_{source_index:02d}_{prompt_index:02d}"
            gold_winner = rng.choice(("candidate_0", "candidate_1"))
            panel_winner = (
                gold_winner if rng.random() < 0.92
                else ("candidate_1" if gold_winner == "candidate_0" else "candidate_0")
            )
            prompt_meta[prompt_id] = {
                "source_id": source_id,
                "gold_winner": gold_winner,
                "prompt": f"Explain the interpretation of synthetic trace {prompt_id}.",
            }

            for annotator_id, accuracy in accuracies.items():
                if rng.random() < 0.05:
                    semantic_choice = "tie"
                else:
                    semantic_choice = (
                        panel_winner if rng.random() < accuracy
                        else ("candidate_1" if panel_winner == "candidate_0" else "candidate_0")
                    )

                # orientation 0: candidate_0 first; orientation 1: order is reversed.
                for orientation in (0, 1):
                    draw = rng.random()
                    if draw < 0.02:
                        verdict = "abstain"  # Cannot judge; not the same as a tie.
                    elif draw < 0.14:
                        verdict = "A"  # Controlled left-hand-slot preference.
                    elif semantic_choice == "tie":
                        verdict = "tie"
                    else:
                        left_candidate = "candidate_0" if orientation == 0 else "candidate_1"
                        verdict = "A" if semantic_choice == left_candidate else "B"

                    rows.append({
                        "prompt_id": prompt_id,
                        "source_id": source_id,
                        "annotator_id": annotator_id,
                        "orientation": orientation,
                        "candidate_A": "candidate_0" if orientation == 0 else "candidate_1",
                        "candidate_B": "candidate_1" if orientation == 0 else "candidate_0",
                        "verdict": verdict,
                        "confidence": round(rng.uniform(0.72, 0.99), 3),
                        "rubric_version": "rubric-v1.0",
                    })
    return rows, prompt_meta


def validate_rows(rows: list[dict]) -> list[str]:
    errors = []
    seen = set()
    required = {
        "prompt_id", "source_id", "annotator_id", "orientation",
        "candidate_A", "candidate_B", "verdict", "confidence", "rubric_version",
    }
    for index, row in enumerate(rows):
        missing = required - row.keys()
        if missing:
            errors.append(f"row {index}: missing fields {sorted(missing)}")
            continue

        key = (row["prompt_id"], row["annotator_id"], row["orientation"])
        if key in seen:
            errors.append(f"row {index}: duplicate annotation key {key}")
        seen.add(key)

        if row["orientation"] not in (0, 1):
            errors.append(f"row {index}: orientation must be 0 or 1")
        if row["verdict"] not in ALLOWED_VERDICTS:
            errors.append(f"row {index}: invalid verdict {row['verdict']}")
        if row["candidate_A"] == row["candidate_B"]:
            errors.append(f"row {index}: candidates must be distinct")
        try:
            confidence = float(row["confidence"])
            if not 0.0 <= confidence <= 1.0:
                errors.append(f"row {index}: confidence outside [0, 1]")
        except (TypeError, ValueError):
            errors.append(f"row {index}: confidence must be numeric")
    return errors


def cohen_kappa(a: list[str | None], b: list[str | None]) -> float:
    """Cohen's kappa for two raters; None is missing/abstained."""
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if not pairs:
        return float("nan")
    n = len(pairs)
    observed = sum(x == y for x, y in pairs) / n
    count_a = collections.Counter(x for x, _ in pairs)
    count_b = collections.Counter(y for _, y in pairs)
    expected = sum(count_a[label] * count_b[label] for label in PREFERENCE_LABELS) / (n * n)
    return (observed - expected) / (1.0 - expected) if expected < 1.0 else 1.0


def krippendorff_alpha_nominal(units: list[list[str | None]]) -> float:
    """Nominal Krippendorff alpha with missing ratings and any number of raters."""
    category_counts = collections.Counter()
    observed_numerator = 0
    observed_denominator = 0

    for unit in units:
        values = [value for value in unit if value is not None]
        count = len(values)
        if count < 2:
            continue
        per_category = collections.Counter(values)
        observed_numerator += sum(n * (count - n) for n in per_category.values())
        observed_denominator += count * (count - 1)
        category_counts.update(values)

    total = sum(category_counts.values())
    if observed_denominator == 0 or total < 2:
        return float("nan")

    observed_disagreement = observed_numerator / observed_denominator
    expected_disagreement = sum(
        category_counts[label] * (total - category_counts[label])
        for label in PREFERENCE_LABELS
    ) / (total * (total - 1))

    return (
        1.0 - observed_disagreement / expected_disagreement
        if expected_disagreement > 0 else 1.0
    )


def split_by_source(prompt_meta: dict, seed: int = SEED):
    """Keep every prompt from one source group in exactly one split."""
    sources = sorted({meta["source_id"] for meta in prompt_meta.values()})
    random.Random(seed).shuffle(sources)
    source_splits = {
        "train": set(sources[:8]),
        "validation": set(sources[8:10]),
        "test": set(sources[10:]),
    }
    prompt_splits = {
        prompt_id: split_name
        for split_name, source_ids in source_splits.items()
        for prompt_id, meta in prompt_meta.items()
        if meta["source_id"] in source_ids
    }
    return source_splits, prompt_splits


def detect_preference_cycle(edges: dict[str, set[str]]) -> bool:
    """Detect a directed cycle in a graph of pairwise wins."""
    visiting, visited = set(), set()

    def visit(node):
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        for neighbor in edges.get(node, set()):
            if visit(neighbor):
                return True
        visiting.remove(node)
        visited.add(node)
        return False

    return any(visit(node) for node in edges if node not in visited)


def audit_dataset(rows: list[dict], prompt_meta: dict):
    errors = validate_rows(rows)
    if errors:
        raise ValueError("Dataset validation failed:\n" + "\n".join(errors))

    by_orientation = {
        0: collections.defaultdict(dict),
        1: collections.defaultdict(dict),
    }
    for row in rows:
        by_orientation[row["orientation"]][row["prompt_id"]][row["annotator_id"]] = row

    original, swapped = by_orientation[0], by_orientation[1]
    prompt_ids = sorted(prompt_meta)

    # Abstention is missing data for agreement; a tie is a real preference label.
    units = [
        [
            None if original[pid][annotator]["verdict"] == "abstain"
            else original[pid][annotator]["verdict"]
            for annotator in ANNOTATORS
        ]
        for pid in prompt_ids
    ]

    pair_matches = [
        unit[i] == unit[j]
        for unit in units
        for i in range(len(unit))
        for j in range(i + 1, len(unit))
        if unit[i] is not None and unit[j] is not None
    ]
    raw_agreement = sum(pair_matches) / len(pair_matches)

    kappa = cohen_kappa(
        [unit[0] for unit in units],
        [unit[1] for unit in units],
    )
    alpha = krippendorff_alpha_nominal(units)

    majority_correct = []
    adjudication_count = 0
    for prompt_id in prompt_ids:
        ratings = [original[prompt_id][annotator] for annotator in ANNOTATORS]
        votes = [r["verdict"] for r in ratings if r["verdict"] != "abstain"]
        counts = collections.Counter(votes)
        if not counts:
            adjudication_count += 1
            continue

        top_label, top_count = counts.most_common(1)[0]
        strict_majority = (
            top_count >= 2 and list(counts.values()).count(top_count) == 1
        )
        mean_confidence = statistics.mean(r["confidence"] for r in ratings)

        if not strict_majority or mean_confidence < 0.82:
            adjudication_count += 1

        if strict_majority and top_label in ("A", "B"):
            first = ratings[0]
            selected = (
                first["candidate_A"] if top_label == "A" else first["candidate_B"]
            )
            majority_correct.append(
                selected == prompt_meta[prompt_id]["gold_winner"]
            )

    # Mirrored-order audit: does the same semantic candidate remain preferred?
    semantic_consistent = 0
    same_slot = 0
    mirror_pairs = 0
    for prompt_id in prompt_ids:
        for annotator in ANNOTATORS:
            left = original[prompt_id][annotator]
            right = swapped[prompt_id][annotator]
            if left["verdict"] not in ("A", "B") or right["verdict"] not in ("A", "B"):
                continue

            semantic_left = (
                left["candidate_A"] if left["verdict"] == "A" else left["candidate_B"]
            )
            semantic_right = (
                right["candidate_A"] if right["verdict"] == "A" else right["candidate_B"]
            )
            mirror_pairs += 1
            semantic_consistent += semantic_left == semantic_right
            same_slot += left["verdict"] == right["verdict"]

    source_splits, prompt_splits = split_by_source(prompt_meta)
    source_overlap = bool(
        (source_splits["train"] & source_splits["validation"])
        | (source_splits["train"] & source_splits["test"])
        | (source_splits["validation"] & source_splits["test"])
    )

    return {
        "annotation_rows": len(rows),
        "prompt_groups": len(prompt_meta),
        "source_groups": sum(len(ids) for ids in source_splits.values()),
        "raw_pairwise_agreement": raw_agreement,
        "cohen_kappa_expert_vs_generalist": kappa,
        "krippendorff_alpha_nominal": alpha,
        "majority_accuracy_vs_synthetic_gold": sum(majority_correct) / len(majority_correct),
        "majority_scored_prompts": len(majority_correct),
        "adjudication_rate": adjudication_count / len(prompt_ids),
        "tie_rate": sum(r["verdict"] == "tie" for r in rows) / len(rows),
        "abstention_rate": sum(r["verdict"] == "abstain" for r in rows) / len(rows),
        "mirror_semantic_consistency": semantic_consistent / mirror_pairs,
        "mirror_same_slot_rate_position_bias_proxy": same_slot / mirror_pairs,
        "mirror_pairs_scored": mirror_pairs,
        "split_prompt_counts": dict(collections.Counter(prompt_splits.values())),
        "split_source_counts": {name: len(ids) for name, ids in source_splits.items()},
        "source_overlap": source_overlap,
        "split_sources": {name: sorted(ids) for name, ids in source_splits.items()},
    }


def run_self_tests(rows, prompt_meta, result):
    assert len(rows) == 360
    assert len(prompt_meta) == 60
    assert not validate_rows(rows)
    assert result["split_prompt_counts"] == {"train": 40, "validation": 10, "test": 10}
    assert not result["source_overlap"]
    assert result["mirror_pairs_scored"] > 100
    assert 0.0 <= result["tie_rate"] <= 1.0
    assert 0.0 <= result["abstention_rate"] <= 1.0
    assert detect_preference_cycle({"A": {"B"}, "B": {"C"}, "C": {"A"}})

    malformed = [dict(rows[0], verdict="maybe")]
    assert any("invalid verdict" in error for error in validate_rows(malformed))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()

    rows, prompt_meta = build_synthetic_dataset(args.seed)
    result = audit_dataset(rows, prompt_meta)
    run_self_tests(rows, prompt_meta, result)
    result["seed"] = args.seed
    result["preference_cycle_demo_detected"] = detect_preference_cycle(
        {"A": {"B"}, "B": {"C"}, "C": {"A"}}
    )
    result["self_tests"] = "PASS"
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
