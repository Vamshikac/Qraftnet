"""Read original Attention Robots exports for retrospective BALLADEER research."""
import csv
from dataclasses import dataclass, field
import json
import math
from pathlib import Path

from qraftnet.evaluation.eeg_baseline import assessment_target

TASK = "AttentionRobotsDesktop"
SCHEMA = "balladeer-attention-robots-blocks-v1"
BLOCK_PREFIXES = ("velocidadTrabajoBloque", "omisionBloque", "comisionBloque")
BLOCKS = tuple(f"{prefix}{block}" for prefix in BLOCK_PREFIXES for block in range(1, 5))
HITS = tuple(f"aciertosBloque{block}" for block in range(1, 5))
MAX_BOTS = tuple(f"maxBots[{row}]" for row in range(14))


@dataclass(frozen=True)
class ResearchRow:
    participant: str = field(repr=False)
    target: int
    blocks: tuple = field(repr=False)
    hits: tuple | None = field(repr=False)
    max_bots: tuple = field(repr=False)


def read_summary(path: Path):
    """Read the one-row export. Validation errors carry no source values."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError
            row = next(reader)
            if next(reader, None) is not None or None in row:
                raise ValueError

        speed = tuple(float(row[key]) for key in BLOCKS[:4])
        errors = tuple(int(row[key]) for key in BLOCKS[4:])
        present = [key in row for key in HITS]
        if any(present) and not all(present):
            raise ValueError
        hits = tuple(int(row[key]) for key in HITS) if all(present) else None
        max_bots = json.loads(row["maxBots"])
        if (not isinstance(max_bots, list) or len(max_bots) != 14
                or any(type(value) is not int or not 0 <= value <= 47 for value in max_bots)):
            raise ValueError
        if (any(not math.isfinite(value) or value < 0 for value in speed)
                or any(value < 0 for value in errors + (hits or ()))):
            raise ValueError
    except (OSError, UnicodeError, csv.Error, KeyError, ValueError, TypeError, StopIteration):
        raise ValueError("invalid original Attention Robots summary") from None
    return speed + errors, hits, tuple(max_bots)


def read_cohort(root: Path):
    """Return one eligible summary per participant under the audited criteria."""
    root = root.resolve()
    repo = Path(__file__).resolve().parents[3]
    if root.is_relative_to(repo):
        raise ValueError("dataset must be outside the repository")
    demographics = root / "users_demographics.json"
    if not demographics.resolve().is_relative_to(root):
        raise ValueError("demographics path escapes the dataset")
    with demographics.open(encoding="utf-8-sig") as handle:
        metadata = json.load(handle)
    participants = {item["user"]: item for item in metadata}
    if len(participants) != len(metadata):
        raise ValueError("duplicate demographics keys")

    seen = set()
    rows = []
    for path in sorted(root.glob(f"*/{TASK}/*/*GAME_DATA*.csv")):
        participant = path.relative_to(root).parts[0]
        if not path.resolve().is_relative_to(root) or participant in seen:
            raise ValueError("ambiguous participant summary or external path")
        seen.add(participant)
        blocks, hits, max_bots = read_summary(path)
        data = participants[participant]
        target = assessment_target(data["diagnosed"])
        age = data.get("age")
        if target is not None and type(age) in (int, float) and 6 <= age <= 18:
            rows.append(ResearchRow(participant, target, blocks, hits, max_bots))
    return rows
