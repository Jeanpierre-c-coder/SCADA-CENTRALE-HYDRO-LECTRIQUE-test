import time
from dataclasses import dataclass
from typing import Any, Dict

from pid import PID
from process import Turbine
from historian import Historian
from alarms import AlarmManager, AlarmLevel
from config import Config


class PLCMode:
    STOP = "STOP"
    RUN = "RUN"
    FAULT = "FAULT"


@dataclass
class Tag:
    name: str
    value: Any = 0.0
    unit: str = ""
    description: str = ""


class PLC:
    def __init__(self) -> None:
        self.pid = PID()
        self.turbine = Turbine()
        self.hist = Historian()
        self.alarm = AlarmManager()

        self.mode: str = PLCMode.STOP
        self.scan_count: int = 0
        self.last_scan_time: float = 0.0
        self.last_scan_duration_ms: float = 0.0

        self.tags: Dict[str, Tag] = {
            "SP": Tag("SP", 2000.0, "kW", "Consigne puissance"),
            "PV": Tag("PV", 0.0, "kW", "Puissance mesurée"),
            "VANNE": Tag("VANNE", 0.0, "%", "Ouverture vanne"),
            "DEBIT": Tag("DEBIT", 0.0, "m³/s", "Débit turbine"),
            "PUISSANCE": Tag("PUISSANCE", 0.0, "kW", "Puissance active"),
            "RENDEMENT": Tag("RENDEMENT", 0.0, "%", "Rendement turbine"),
            "TEMPERATURE": Tag("TEMPERATURE", 20.0, "°C", "Temp palier"),
            "VIBRATION": Tag("VIBRATION", 0.0, "mm/s", "Vibration RMS"),
            "VITESSE": Tag("VITESSE", 0.0, "%", "Vitesse rotation"),
            "USURE": Tag("USURE", 0.0, "%", "Usure cumulée"),
            "HEURES": Tag("HEURES", 0.0, "h", "Heures de service"),
            "ENERGIE": Tag("ENERGIE", 0.0, "kWh", "Énergie produite"),
        }

        self._energie_acc: float = 0.0

    def set_tag(self, name: str, value: Any) -> None:
        if name in self.tags:
            self.tags[name].value = value

    def get_tag(self, name: str) -> Any:
        return self.tags[name].value if name in self.tags else None

    def start(self) -> None:
        self.mode = PLCMode.RUN

    def stop(self) -> None:
        self.mode = PLCMode.STOP

    def reset_fault(self) -> None:
        if self.mode == PLCMode.FAULT:
            self.alarm.reset_all()
            self.mode = PLCMode.STOP

    def scan(self) -> bool:
        if self.mode != PLCMode.RUN:
            return False

        t_start = time.perf_counter()

        try:
            sp = self.get_tag("SP")
            pv = self.get_tag("PUISSANCE")

            vanne = self.pid.compute(sp, pv, dt=Config.SCAN_TIME)

            result = self.turbine.step(vanne, dt=Config.SCAN_TIME)

            self.set_tag("VANNE", vanne)
            self.set_tag("DEBIT", result["debit"])
            self.set_tag("PUISSANCE", result["puissance"])
            self.set_tag("PV", result["puissance"])
            self.set_tag("RENDEMENT", result["rendement"])
            self.set_tag("TEMPERATURE", result["temperature"])
            self.set_tag("VIBRATION", result["vibration"])
            self.set_tag("VITESSE", result["vitesse"])
            self.set_tag("USURE", result["usure"])
            self.set_tag("HEURES", result["heures"])

            self._energie_acc += result["puissance"] * Config.SCAN_TIME / 3600.0
            self.set_tag("ENERGIE", round(self._energie_acc, 2))

            self.alarm.check(
                {
                    "DEBIT": result["debit"],
                    "PUISSANCE": result["puissance"],
                    "TEMPERATURE": result["temperature"],
                    "VIBRATION": result["vibration"],
                }
            )

            crit = [e for e in self.alarm.active if e.level == AlarmLevel.CRITICAL and not e.acked]
            if crit:
                self.mode = PLCMode.FAULT

            self.hist.log(
                {
                    "debit": result["debit"],
                    "puissance": result["puissance"],
                    "vanne": vanne,
                    "rendement": result["rendement"],
                    "temperature": result["temperature"],
                    "vibration": result["vibration"],
                }
            )

            self.scan_count += 1
            self.last_scan_duration_ms = (time.perf_counter() - t_start) * 1000.0
            return True

        except Exception:
            self.mode = PLCMode.FAULT
            return False

    @property
    def snapshot(self) -> dict:
        return {k: round(v.value, 3) for k, v in self.tags.items()}
