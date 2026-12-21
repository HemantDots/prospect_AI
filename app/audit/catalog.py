from pathlib import Path

import yaml

CATALOG: dict = yaml.safe_load((Path(__file__).parent / "catalog.yaml").read_text())
CHECKS: dict[str, dict] = {c["id"]: c for c in CATALOG["checks"]}
RETRIEVAL_BOTS: list[str] = CATALOG["retrieval_bots"]
TRAINING_BOTS: list[str] = CATALOG["training_bots"]
assert sum(c["weight"] for c in CATALOG["checks"]) == 100, "catalog weights must sum to 100"
