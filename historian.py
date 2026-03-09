import sqlite3
from datetime import datetime, timedelta
from typing import Optional, List
import pandas as pd
from config import Config


class Historian:
    """Historien de process basé SQLite."""

    def __init__(self, db_path: str = Config.DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Crée les tables et index si nécessaire."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS process_data (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts        TEXT    NOT NULL,
                    debit     REAL,
                    puissance REAL,
                    vanne     REAL,
                    rendement REAL,
                    temperature REAL,
                    vibration REAL
                );
                CREATE INDEX IF NOT EXISTS idx_ts ON process_data(ts);

                CREATE TABLE IF NOT EXISTS alarms_log (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts        TEXT    NOT NULL,
                    tag       TEXT,
                    message   TEXT,
                    level     TEXT,
                    value     REAL,
                    acked     INTEGER DEFAULT 0,
                    rtn       INTEGER DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_alarms_ts ON alarms_log(ts);

                CREATE TABLE IF NOT EXISTS kpi_daily (
                    date        TEXT PRIMARY KEY,
                    energie_kwh REAL,
                    debit_moyen REAL,
                    puissance_max REAL,
                    taux_dispo  REAL
                );
            """)

    def log(self, data: dict):
        """Enregistre un point de mesure."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO process_data
                   (ts, debit, puissance, vanne, rendement, temperature, vibration)
                   VALUES (?,?,?,?,?,?,?)""",
                (
                    datetime.now().isoformat(timespec="seconds"),
                    data.get("debit"),
                    data.get("puissance"),
                    data.get("vanne"),
                    data.get("rendement"),
                    data.get("temperature"),
                    data.get("vibration"),
                ),
            )
        self._auto_cleanup()

    def log_alarm(self, tag: str, message: str, level: str, value: float,
                  acked: bool = False, rtn: bool = False):
        """Enregistre un événement d'alarme."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO alarms_log (ts, tag, message, level, value, acked, rtn)
                   VALUES (?,?,?,?,?,?,?)""",
                (datetime.now().isoformat(), tag, message, level, value,
                 int(acked), int(rtn)),
            )

    def _auto_cleanup(self):
        """Supprime les anciennes lignes si la table dépasse DB_MAX_ROWS."""
        with sqlite3.connect(self.db_path) as conn:
            count = conn.execute("SELECT COUNT(*) FROM process_data").fetchone()[0]
            if count > Config.DB_MAX_ROWS:
                excess = count - Config.DB_MAX_ROWS
                conn.execute(
                    f"DELETE FROM process_data WHERE id IN "
                    f"(SELECT id FROM process_data ORDER BY id ASC LIMIT {excess})"
                )

    def get_last_n(self, n: int = 300) -> pd.DataFrame:
        """Retourne les n derniers enregistrements."""
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql(
                f"SELECT * FROM process_data ORDER BY id DESC LIMIT {n}",
                conn,
            )
        if df.empty:
            return df
        df = df.iloc[::-1].reset_index(drop=True)
        df["ts"] = pd.to_datetime(df["ts"])
        return df

    def get_range(self, minutes: int = 60) -> pd.DataFrame:
        """Retourne les données des 'minutes' dernières minutes."""
        since = (datetime.now() - timedelta(minutes=minutes)).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql(
                "SELECT * FROM process_data WHERE ts >= ? ORDER BY ts",
                conn,
                params=(since,),
            )
        if not df.empty:
            df["ts"] = pd.to_datetime(df["ts"])
        return df

    def get_alarm_history(self, limit: int = 500) -> pd.DataFrame:
        """Retourne l'historique des alarmes."""
        with sqlite3.connect(self.db_path) as conn:
            df = pd.read_sql(
                f"SELECT * FROM alarms_log ORDER BY ts DESC LIMIT {limit}",
                conn,
            )
        if not df.empty:
            df["ts"] = pd.to_datetime(df["ts"])
        return df

    def compute_kpi(self) -> dict:
        """Calcule les KPI sur les dernières 24h."""
        df = self.get_range(minutes=1440)
        if df.empty or "puissance" not in df.columns:
            return {"energie_kwh": 0, "debit_moyen": 0, "puissance_max": 0, "facteur_charge": 0}

        energie = df["puissance"].mean() * len(df) * Config.SCAN_TIME / 3600
        return {
            "energie_kwh":    round(energie, 1),
            "debit_moyen":    round(df["debit"].mean(), 3) if "debit" in df else 0,
            "puissance_max":  round(df["puissance"].max(), 1),
            "puissance_moy":  round(df["puissance"].mean(), 1),
            "facteur_charge": round(df["puissance"].mean() / Config.PUISSANCE_NOMINALE * 100, 1),
            "temp_max":       round(df["temperature"].max(), 1) if "temperature" in df else 0,
        }

    def count(self) -> int:
        with sqlite3.connect(self.db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM process_data").fetchone()[0]