from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Set
from enum import Enum
import operator
from collections import deque

from config import Config


class AlarmLevel(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ALARM = "ALARM"
    CRITICAL = "CRITICAL"


class Operator(str, Enum):
    GT = ">"
    LT = "<"
    GE = ">="
    LE = "<="
    EQ = "=="


LEVELS: Dict[AlarmLevel, int] = {
    AlarmLevel.INFO: 0,
    AlarmLevel.WARNING: 1,
    AlarmLevel.ALARM: 2,
    AlarmLevel.CRITICAL: 3,
}

COLORS: Dict[AlarmLevel, str] = {
    AlarmLevel.INFO: "🔵",
    AlarmLevel.WARNING: "🟡",
    AlarmLevel.ALARM: "🔴",
    AlarmLevel.CRITICAL: "💀",
}

OPS = {
    Operator.GT: operator.gt,
    Operator.LT: operator.lt,
    Operator.GE: operator.ge,
    Operator.LE: operator.le,
    Operator.EQ: operator.eq,
}


@dataclass(frozen=True)
class AlarmRule:
    """Règle d'alarme : associe un tag, un seuil et un niveau."""
    tag: str                     # Identifiant unique de la règle (ex: "DEBIT_HAUT")
    tag_name: str                # Nom du tag dans le PLC (ex: "DEBIT")
    message: str
    threshold: float
    operator: Operator
    level: AlarmLevel


@dataclass
class AlarmEvent:
    tag: str
    message: str
    level: AlarmLevel
    value: float
    timestamp: datetime = field(default_factory=datetime.now)
    acked: bool = False
    rtn: bool = False            # Return To Normal
    ack_time: Optional[datetime] = None

    @property
    def age_seconds(self) -> float:
        return (datetime.now() - self.timestamp).total_seconds()

    def ack(self) -> None:
        self.acked = True
        self.ack_time = datetime.now()

    def __str__(self) -> str:
        icon = COLORS.get(self.level, "⚪")
        ack_str = " [ACK]" if self.acked else " [NON ACK]"
        rtn_str = " ✅RTN" if self.rtn else ""
        return (
            f"{icon} [{self.timestamp.strftime('%H:%M:%S')}] "
            f"[{self.level}] {self.message} "
            f"(val={self.value}){ack_str}{rtn_str}"
        )


class AlarmManager:
    """
    Gestion des alarmes : détection, acquittement, historique.
    """

    def __init__(self) -> None:
        self.active: List[AlarmEvent] = []
        self._history: deque = deque(maxlen=500)   # FIFO limitée
        self._active_tags: Set[str] = set()

        # Règles issues de la configuration
        self._rules: List[AlarmRule] = [
            AlarmRule("DEBIT_HAUT", "DEBIT", "Débit haut",
                      Config.alarms.DEBIT_HAUT, Operator.GT, AlarmLevel.ALARM),
            AlarmRule("DEBIT_BAS", "DEBIT", "Débit trop bas (éco)",
                      Config.alarms.DEBIT_BAS, Operator.LT, AlarmLevel.WARNING),
            AlarmRule("PUISSANCE_HAUTE", "PUISSANCE", "Surcharge turbine",
                      Config.alarms.PUISSANCE_HAUTE, Operator.GT, AlarmLevel.ALARM),
            AlarmRule("TEMP_PALIER", "TEMPERATURE", "Température palier haute",
                      Config.alarms.TEMP_HAUTE, Operator.GT, AlarmLevel.CRITICAL),
            AlarmRule("VIBRATION", "VIBRATION", "Vibrations excessives",
                      Config.alarms.VIBRATION_HAUTE, Operator.GT, AlarmLevel.WARNING),
        ]

    def _raise(self, tag: str, message: str, level: AlarmLevel, value: float) -> None:
        """Déclenche une alarme si elle n'est pas déjà active."""
        if tag in self._active_tags:
            return
        evt = AlarmEvent(tag=tag, message=message, level=level, value=round(value, 2))
        self.active.append(evt)
        self._history.append(evt)
        self._active_tags.add(tag)

    def _clear(self, tag: str) -> None:
        """Remet à zéro une alarme active (RTN)."""
        if tag not in self._active_tags:
            return
        for evt in self.active:
            if evt.tag == tag:
                evt.rtn = True
                break
        self.active = [e for e in self.active if e.tag != tag]
        self._active_tags.discard(tag)

    def check(self, measurements: Dict[str, float]) -> None:
        """
        Évalue toutes les règles à partir des mesures actuelles.
        measurements: dict {nom_tag: valeur}
        """
        for rule in self._rules:
            value = measurements.get(rule.tag_name)
            if value is None:
                continue  # tag non disponible
            op = OPS[rule.operator]
            triggered = op(value, rule.threshold)
            if triggered:
                self._raise(rule.tag, f"{rule.message} ({value:.2f})", rule.level, value)
            else:
                self._clear(rule.tag)

    def ack_all(self) -> None:
        for evt in self.active:
            evt.ack()

    def ack_by_tag(self, tag: str) -> None:
        for evt in self.active:
            if evt.tag == tag:
                evt.ack()

    def reset_all(self) -> None:
        self.active.clear()
        self._active_tags.clear()

    @property
    def history(self) -> List[AlarmEvent]:
        """Retourne l'historique sous forme de liste (lecture seule)."""
        return list(self._history)

    @property
    def unacked_count(self) -> int:
        return sum(1 for e in self.active if not e.acked)

    @property
    def highest_level(self) -> Optional[AlarmLevel]:
        if not self.active:
            return None
        return max(self.active, key=lambda e: LEVELS[e.level]).level

    @property
    def summary(self) -> Dict[str, int]:
        counts = {lvl.value: 0 for lvl in AlarmLevel}
        for evt in self.active:
            counts[evt.level.value] += 1
        return counts