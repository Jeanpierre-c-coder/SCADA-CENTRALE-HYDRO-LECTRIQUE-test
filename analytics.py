import numpy as np
import pandas as pd

from config import Config

DRIFT_THRESHOLD_PERCENT = 5.0


def compute_energy_kpi(df: pd.DataFrame) -> dict:
    """Calcule les KPI énergétiques sur un DataFrame."""
    if df.empty or "puissance" not in df.columns:
        return {}

    n = len(df)
    dt_h = Config.SCAN_TIME / 3600.0

    energie_kwh = df["puissance"].sum() * dt_h
    puissance_moy = df["puissance"].mean()
    puissance_max = df["puissance"].max()
    facteur_charge = puissance_moy / Config.limits.PUISSANCE_NOMINALE * 100.0
    rendement_moy = df["rendement"].mean() if "rendement" in df else 0.0

    return {
        "Énergie produite (kWh)": round(energie_kwh, 1),
        "Puissance moyenne (kW)": round(puissance_moy, 1),
        "Puissance max (kW)": round(puissance_max, 1),
        "Facteur de charge (%)": round(facteur_charge, 1),
        "Rendement moyen (%)": round(rendement_moy, 1),
        "Nb points enregistrés": n,
    }


def predict_maintenance(df: pd.DataFrame) -> dict:
    """Prédiction du temps restant avant maintenance basée sur la tendance des vibrations."""
    if len(df) < 20 or "vibration" not in df.columns:
        return {"statut": "Données insuffisantes", "heures_restantes": None}

    vib = df["vibration"].dropna().values
    x = np.arange(len(vib))

    try:
        coeffs = np.polyfit(x, vib, 1)
        slope = coeffs[0]
    except (np.linalg.LinAlgError, ValueError):
        return {"statut": "Calcul impossible", "heures_restantes": None}

    vib_actuelle = vib[-1]
    seuil_critique = Config.alarms.VIBRATION_HAUTE

    if slope <= 0 or vib_actuelle >= seuil_critique:
        if vib_actuelle >= seuil_critique:
            statut = "🔴 SEUIL DÉPASSÉ - Maintenance URGENTE"
            heures = 0
        else:
            statut = "🟢 Tendance stable ou décroissante"
            heures = None
    else:
        points_restants = (seuil_critique - vib_actuelle) / slope
        heures_restantes = points_restants * Config.SCAN_TIME / 3600.0
        if heures_restantes < 24:
            statut = "🔴 Maintenance dans < 24h"
        elif heures_restantes < 168:
            statut = "🟡 Maintenance dans la semaine"
        else:
            statut = "🟢 Prochain entretien dans longtemps"
        heures = round(heures_restantes, 1)

    return {
        "statut": statut,
        "heures_restantes": heures,
        "vibration_actuelle": round(vib_actuelle, 2),
        "tendance_par_h": round(slope * 3600 / Config.SCAN_TIME, 4) if slope > 0 else 0.0,
        "seuil_critique": seuil_critique,
    }


def detect_drift(df: pd.DataFrame, window: int = 50) -> dict:
    """Détecte une dérive de la puissance récente par rapport à l'historique."""
    if len(df) < window * 2 or "puissance" not in df.columns:
        return {"dérive_détectée": False, "message": "Données insuffisantes"}

    recent = df["puissance"].tail(window).mean()
    historic = df["puissance"].head(len(df) - window).mean()
    drift_pct = (recent - historic) / (historic + 1e-9) * 100.0

    return {
        "dérive_détectée": abs(drift_pct) > DRIFT_THRESHOLD_PERCENT,
        "drift_%": round(drift_pct, 1),
        "puissance_récente": round(recent, 1),
        "puissance_historique": round(historic, 1),
        "message": (
            f"⚠️ Dérive de {drift_pct:+.1f}% détectée"
            if abs(drift_pct) > DRIFT_THRESHOLD_PERCENT
            else "✅ Aucune dérive significative"
        ),
    }