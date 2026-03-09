"""
Configuration centralisée SCADA Hydro
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PhysicsConfig:
    GRAVITE: float = 9.81
    RHO: int = 1000


@dataclass(frozen=True)
class TurbineConfig:
    DEBIT_MAX: float = 5.0
    CHUTE_NETTE: float = 100.0
    RENDEMENT_MAX: float = 0.92
    INERTIE_TURBINE: float = 0.15


@dataclass(frozen=True)
class LimitsConfig:
    PUISSANCE_NOMINALE: float = 4500
    PUISSANCE_MAX: float = 5000
    DEBIT_MIN: float = 0.1
    TEMP_MAX_PALIER: float = 80.0


@dataclass(frozen=True)
class PIDConfig:
    KP: float = 2.5
    KI: float = 0.4
    KD: float = 0.15
    INTEGRAL_MAX: float = 200.0
    INTEGRAL_MIN: float = -200.0


@dataclass(frozen=True)
class AlarmConfig:
    DEBIT_HAUT: float = 4.8
    DEBIT_BAS: float = 0.05
    PUISSANCE_HAUTE: float = 4800.0
    TEMP_HAUTE: float = 75.0
    VIBRATION_HAUTE: float = 8.5


@dataclass(frozen=True)
class HistorianConfig:
    DB_PATH: str = "historian.db"
    DB_MAX_ROWS: int = 100_000


class Config:
    physics = PhysicsConfig()
    turbine = TurbineConfig()
    limits = LimitsConfig()
    pid = PIDConfig()
    alarms = AlarmConfig()
    historian = HistorianConfig()

    SCAN_TIME: int = 1
    HEURES_MAINTENANCE: int = 8760

    # Backwards-compatible top-level aliases (legacy code expects these)
    # Physics
    GRAVITE = physics.GRAVITE
    RHO = physics.RHO

    # Turbine / process
    DEBIT_MAX = turbine.DEBIT_MAX
    CHUTE_NETTE = turbine.CHUTE_NETTE
    RENDEMENT_MAX = turbine.RENDEMENT_MAX
    INERTIE_TURBINE = turbine.INERTIE_TURBINE

    # Limits
    PUISSANCE_NOMINALE = limits.PUISSANCE_NOMINALE
    PUISSANCE_MAX = limits.PUISSANCE_MAX
    DEBIT_MIN = limits.DEBIT_MIN
    TEMP_MAX_PALIER = limits.TEMP_MAX_PALIER

    # PID (legacy flat names)
    KP = pid.KP
    KI = pid.KI
    KD = pid.KD
    INTEGRAL_MAX = pid.INTEGRAL_MAX
    INTEGRAL_MIN = pid.INTEGRAL_MIN

    # Alarms (legacy flat names)
    DEBIT_HAUT = alarms.DEBIT_HAUT
    DEBIT_BAS = alarms.DEBIT_BAS
    PUISSANCE_HAUTE = alarms.PUISSANCE_HAUTE
    TEMP_HAUTE = alarms.TEMP_HAUTE
    VIBRATION_HAUTE = alarms.VIBRATION_HAUTE

    # Also provide alternate names used in UI
    ALARM_TEMP_HAUTE = alarms.TEMP_HAUTE
    ALARM_VIBRATION_HAUTE = alarms.VIBRATION_HAUTE

    # Historian compatibility
    DB_PATH = historian.DB_PATH
    DB_MAX_ROWS = historian.DB_MAX_ROWS
