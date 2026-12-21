"""Check registry. Each check: (SiteContext) -> Result. Import the modules so they register."""
from collections.abc import Callable
from dataclasses import dataclass

from app.audit.context import SiteContext


@dataclass
class Result:
    earned: float | None  # 0..1, or None for N/A
    evidence: str = ""
    status: str = "scored"  # scored|na|error

    @staticmethod
    def na(why: str) -> "Result":
        return Result(None, why, "na")

    @staticmethod
    def frac(num: int, den: int, evidence: str) -> "Result":
        return Result.na(evidence) if den == 0 else Result(num / den, evidence)


REGISTRY: dict[str, Callable[[SiteContext], Result]] = {}


def check(check_id: str):
    def deco(fn):
        REGISTRY[check_id] = fn
        return fn
    return deco


from app.audit.checks import access, agent, machine, render, schema, structure, trust  # noqa: E402,F401
