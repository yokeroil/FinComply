from dataclasses import dataclass
from typing import Optional, Callable

SUPERVISOR_REQUIRED_CLASSES = {2, 3, 4, 9, 12, 13, 19}


@dataclass
class ClassifierResult:
    exception_class_id: int
    class_name: str
    rule_citation: str
    field: str
    expected: str
    actual: str
    severity: str
    authorization_tier: str


@dataclass
class ClassificationContext:
    oms_snapshot: dict
    security_master_symbols: set
    nbbo_snapshot: dict
    submission_history: list[str]  # list of known event_ids
    order_lifecycle: dict  # event_id -> list of sequence numbers
    clock_drift_ms: float = 0.0

    def get_oms(self, key: str, default=None):
        return self.oms_snapshot.get(key, default)


CLASSIFIERS: dict[int, Callable] = {}


def classifier(class_id: int):
    def decorator(fn: Callable):
        CLASSIFIERS[class_id] = fn
        return fn
    return decorator


def get_authorization_tier(class_id: int) -> str:
    return "SUPERVISOR_REQUIRED" if class_id in SUPERVISOR_REQUIRED_CLASSES else "PLAYBOOK_ELIGIBLE"
