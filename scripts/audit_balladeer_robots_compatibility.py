"""Audit exported Attention Robots summaries without printing participant-level data."""
import argparse
from collections import Counter
import csv
from decimal import Decimal, InvalidOperation
from itertools import combinations
import json
from pathlib import Path
from statistics import median


FIELDS = ("velocidadTrabajoBloque", "omisionBloque", "comisionBloque", "aciertosBloque")
TOLERANCE = Decimal("0.001")
POSITIONS = tuple(range(14))
ALL_TRIPLETS = tuple(combinations(POSITIONS, 3))
ORDERED_PLANS = tuple(combinations(POSITIONS, 12))


def read_summary(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        row = next(reader)
        if len(set(reader.fieldnames)) != len(reader.fieldnames) or next(reader, None) is not None or None in row:
            raise ValueError("invalid_row_or_header")
    groups = {}
    for field in FIELDS:
        names = [f"{field}{i}" for i in range(1, 5)]
        if field == FIELDS[-1] and not any(name in row for name in names):
            continue
        cast = Decimal if field == FIELDS[0] else int
        values = [cast(row[name]) for name in names]
        if any((isinstance(value, Decimal) and not value.is_finite()) or value < 0 for value in values):
            raise ValueError("invalid_metric")
        groups[field] = values
    positions = json.loads(row["maxBots"])
    if (not isinstance(positions, list) or len(positions) != 14
            or any(type(value) is not int or not 0 <= value <= 47 for value in positions)):
        raise ValueError("invalid_maxbots")
    return groups, positions, tuple(sorted(reader.fieldnames))


def triplet_evidence(records):
    """Test unscaled row sums and literal three-row means as distinct hypotheses."""
    results = {}
    reference = ((2, 3, 4), (5, 6, 7), (8, 9, 10), (11, 12, 13))
    residual = max(abs(value * 3 - sum(bots[i - 1] for i in triplet)) / 3
                   for speed, bots in records for value, triplet in zip(speed, reference))
    results["mean_reference_plan"] = {"one_based_positions": reference, "max_absolute_residual": float(residual),
                                     "match_tolerance": float(TOLERANCE)}
    for metric, scale in (("mean", 3), ("sum", 1)):
        full = Counter()
        partial = Counter()
        block_any = Counter()
        coincidental = 0
        near_thirds = 0
        for speed, bots in records:
            near_thirds += sum(abs(3 * value - round(3 * value)) <= 3 * TOLERANCE for value in speed)
            sums = {triplet: sum(bots[i] for i in triplet) for triplet in ALL_TRIPLETS}
            matching = [
                {triplet for triplet, total in sums.items() if abs(value * scale - total) <= TOLERANCE * scale}
                for value in speed
            ]
            block_any.update(i + 1 for i, matches in enumerate(matching) if matches)
            coincidental += all(matching)
            for plan in ORDERED_PLANS:
                count = sum(plan[3 * i:3 * (i + 1)] in matching[i] for i in range(4))
                if count:
                    partial[plan] += count
                if count == 4:
                    full[plan] += 1
        contiguous = {
            str(start + 1): full[POSITIONS[start:start + 12]] for start in range(3)
        }
        best_total = max(partial.values(), default=0)
        results[metric] = {
            "four_matching_in_contiguous_windows_by_start_row": contiguous,
            "best_full_matches_using_one_fixed_ordered_plan": max(full.values(), default=0),
            "ordered_plans_with_any_full_match": len(full),
            "best_block_matches_using_one_fixed_ordered_plan": best_total,
            "number_of_best_block_match_plans": sum(partial.get(plan, 0) == best_total for plan in ORDERED_PLANS),
            "any_triplet_matches_per_block": {str(i): block_any[i] for i in range(1, 5)},
            "all_blocks_match_some_triplet_independently": coincidental,
        }
        if metric == "mean":
            results["exported_block_values_within_tolerance_of_a_multiple_of_one_third"] = near_thirds
    return results


def _field_stats(groups):
    return {
        key: [{"available": len(column), "min": float(min(column)), "median": float(median(column)),
               "max": float(max(column)), "zeros": sum(value == 0 for value in column)}
              for column in zip(*series)]
        for key, series in groups.items() if series
    }


def audit(root):
    people = json.loads((root / "users_demographics.json").read_text(encoding="utf-8-sig"))
    labels = {entry["user"]: entry["diagnosed"] for entry in people}
    files = sorted(root.glob("*/AttentionRobotsDesktop/**/*_GAME_DATA*.csv"))
    people_seen, hits_seen = set(), set()
    schemas, errors = Counter(), Counter()
    samples = {name: [] for name in FIELDS}
    triples, maxbots = [], []
    for path in files:
        try:
            groups, positions, schema = read_summary(path)
        except (OSError, UnicodeError, csv.Error, KeyError, TypeError, ValueError, InvalidOperation, StopIteration):
            errors["unreadable_or_invalid_summary"] += 1
            continue
        identity = path.relative_to(root).parts[0]
        people_seen.add(identity)
        if FIELDS[-1] in groups:
            hits_seen.add(identity)
        schemas[schema] += 1
        for key, values in groups.items():
            samples[key].append(values)
        triples.append((groups[FIELDS[0]], positions))
        maxbots.extend(positions)
    if not triples:
        raise ValueError("No valid Attention Robots summaries")
    return {
        "files_scanned": len(files),
        "valid_summaries": len(triples),
        "errors": dict(errors),
        "unique_participants": len(people_seen),
        "schema_counts": [{"files": count, "fields": list(schema)} for schema, count in sorted(schemas.items())],
        "assessment_support": dict(Counter(labels.get(key, "missing") for key in people_seen)),
        "assessment_support_with_hits": dict(Counter(labels.get(key, "missing") for key in hits_seen)),
        "numeric_fields": _field_stats(samples),
        "maxbots": {"entries": len(maxbots), "min": min(maxbots), "max": max(maxbots),
                    "zeros": maxbots.count(0)},
        "triplet_hypotheses": triplet_evidence(triples),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(audit(args.dataset), indent=2, allow_nan=False))
    except (OSError, UnicodeError, KeyError, ValueError):
        parser.exit(2, "Unable to read the extracted BALLADEER release or no valid summaries found.\n")


if __name__ == "__main__":
    main()
