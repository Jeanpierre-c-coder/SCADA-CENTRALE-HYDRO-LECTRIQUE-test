from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

from config import Config


def clamp(value: float, vmin: float, vmax: float) -> float:
    return max(vmin, min(vmax, value))


@dataclass
class PID:
    Kp: float = 2.5
    Ki: float = 0.4
    Kd: float = 0.15
    output_min: float = 0.0
    output_max: float = 100.0

    def __post_init__(self) -> None:
        self.integral: float = 0.0
        self.prev_error: float = 0.0
        self.prev_pv: float = 0.0
        self.output: float = 0.0
        self.auto_mode: bool = True
        self.manual_output: float = 0.0
        self.deriv_filter: float = 0.1
        self.filtered_deriv: float = 0.0

        # Load PID settings from Config if available (support multiple naming styles)
        try:
            cfg = Config.pid
            self.Kp = getattr(cfg, "KP", getattr(cfg, "Kp", self.Kp))
            self.Ki = getattr(cfg, "KI", getattr(cfg, "Ki", self.Ki))
            self.Kd = getattr(cfg, "KD", getattr(cfg, "Kd", self.Kd))
            self.output_min = getattr(cfg, "OUTPUT_MIN", getattr(cfg, "output_min", self.output_min))
            self.output_max = getattr(cfg, "OUTPUT_MAX", getattr(cfg, "output_max", self.output_max))
        except Exception:
            pass

    def compute(self, sp: float, pv: float, dt: float = 1.0) -> float:
        if dt <= 0:
            return self.output

        if not self.auto_mode:
            self.output = clamp(self.manual_output, self.output_min, self.output_max)
            self.integral = self.output / (self.Ki + 1e-9)
            self.prev_error = sp - pv
            self.prev_pv = pv
            return self.output

        error = sp - pv

        P = self.Kp * error

        self.integral += error * dt
        self.integral = clamp(
            self.integral,
            getattr(Config.pid, "INTEGRAL_MIN", -1e9),
            getattr(Config.pid, "INTEGRAL_MAX", 1e9),
        )
        I = self.Ki * self.integral

        raw_deriv = -(pv - self.prev_pv) / dt
        self.filtered_deriv = (
            self.deriv_filter * raw_deriv
            + (1.0 - self.deriv_filter) * self.filtered_deriv
        )
        D = self.Kd * self.filtered_deriv

        raw_output = P + I + D

        if raw_output > self.output_max:
            self.output = self.output_max
            self.integral -= error * dt
        elif raw_output < self.output_min:
            self.output = self.output_min
            self.integral -= error * dt
        else:
            self.output = raw_output

        self.prev_error = error
        self.prev_pv = pv
        return self.output

    def set_manual(self, value: float) -> None:
        self.auto_mode = False
        self.manual_output = clamp(value, self.output_min, self.output_max)

    def set_auto(self) -> None:
        self.auto_mode = True

    def reset(self) -> None:
        self.integral = 0.0
        self.prev_error = 0.0
        self.filtered_deriv = 0.0
        self.output = 0.0

    @property
    def status(self) -> Dict[str, float | str]:
        return {
            "mode": "AUTO" if self.auto_mode else "MANUEL",
            "Kp": self.Kp,
            "Ki": self.Ki,
            "Kd": self.Kd,
            "integral": round(self.integral, 2),
            "output": round(self.output, 2),
        }
