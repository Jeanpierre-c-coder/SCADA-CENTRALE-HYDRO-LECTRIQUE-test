"""
Modèle physique turbine hydro amélioré
- Dynamique du premier ordre
- Rendement variable selon point de fonctionnement (courbe Hill)
- Température paliers (thermique)
- Vibrations mécaniques (état de santé)
- Usure cumulée
- Bruit de mesure simulé
"""

import math
import numpy as np
from config import Config

# Pour la reproductibilité (optionnel)
np.random.seed(42)


class Turbine:
    def __init__(self):
        # Variables d'état
        self.debit = 0.0
        self.puissance = 0.0
        self.vitesse = 0.0              # normalisée 0-1

        # Santé équipement
        self.temperature_palier = 20.0  # °C
        self.vibration = 0.2            # mm/s RMS
        self.usure = 0.0                # 0 à 1
        self.heures_service = 0.0

        # Paramètres dynamiques
        self.tau_hydraulique = 2.0      # s
        self.tau_mecanique = 3.5        # s
        self.tau_thermique = 120.0      # s

        # Niveaux de bruit
        self.noise_debit = 0.015
        self.noise_puissance = 5.0
        self.noise_temp = 0.3
        self.noise_vib = 0.1

    def _rendement_optimal(self, debit_norm: float) -> float:
        """Courbe de rendement Hill (gaussienne autour du BEP)."""
        bep = 0.75
        sigma = 0.25
        rendement = Config.RENDEMENT_MAX * math.exp(
            -0.5 * ((debit_norm - bep) / sigma) ** 2
        )
        # Dégradation liée à l'usure
        rendement *= (1.0 - 0.15 * self.usure)
        return max(0.3, rendement)

    def step(self, vanne: float, dt: float = 1.0) -> dict:
        """
        Avance d'un pas de simulation.
        vanne : ouverture vanne 0-100%
        dt    : pas de temps en secondes
        """
        ouverture = max(0.0, min(100.0, vanne)) / 100.0

        # Débit : dynamique du premier ordre + bruit
        debit_cible = Config.DEBIT_MAX * ouverture
        alpha_debit = dt / self.tau_hydraulique
        self.debit += alpha_debit * (debit_cible - self.debit)
        self.debit = max(0.0, self.debit)
        debit_mesure = self.debit + np.random.normal(0, self.noise_debit)

        # Rendement selon point de fonctionnement
        debit_norm = self.debit / Config.DEBIT_MAX if Config.DEBIT_MAX > 0 else 0
        rendement = self._rendement_optimal(debit_norm)

        # Puissance hydraulique puis électrique
        puissance_hydraulique = (
            Config.RHO * Config.GRAVITE * self.debit * Config.CHUTE_NETTE
        ) / 1000  # kW

        puissance_cible = puissance_hydraulique * rendement

        # Dynamique mécanique
        alpha_meca = dt / self.tau_mecanique
        self.puissance += alpha_meca * (puissance_cible - self.puissance)
        self.puissance = max(0.0, self.puissance)
        puissance_mesure = self.puissance + np.random.normal(0, self.noise_puissance)

        # Vitesse de rotation (normalisée)
        vitesse_cible = ouverture ** 0.8
        self.vitesse += 0.1 * (vitesse_cible - self.vitesse)

        # Température palier (modèle thermique)
        temp_amb = 20.0
        temp_cible = temp_amb + 55.0 * (self.puissance / Config.PUISSANCE_NOMINALE)
        temp_cible += 10.0 * self.usure   # usure → moins de dissipation
        alpha_therm = dt / self.tau_thermique
        self.temperature_palier += alpha_therm * (temp_cible - self.temperature_palier)
        temp_mesure = self.temperature_palier + np.random.normal(0, self.noise_temp)

        # Vibrations
        vib_base = 0.2 + 4.0 * (self.puissance / Config.PUISSANCE_MAX)
        vib_usure = 5.0 * self.usure ** 2
        self.vibration = vib_base + vib_usure + abs(np.random.normal(0, self.noise_vib))

        # Usure cumulée
        charge_relative = self.puissance / Config.PUISSANCE_NOMINALE
        taux_usure = 1e-7 * charge_relative * dt
        self.usure = min(1.0, self.usure + taux_usure)
        self.heures_service += dt / 3600.0

        return {
            "debit":        round(debit_mesure, 3),
            "puissance":    round(puissance_mesure, 1),
            "rendement":    round(rendement * 100, 1),
            "temperature":  round(temp_mesure, 1),
            "vibration":    round(self.vibration, 2),
            "vitesse":      round(self.vitesse * 100, 1),
            "usure":        round(self.usure * 100, 2),
            "heures":       round(self.heures_service, 1),
        }

    @property
    def etat_sante(self) -> str:
        if self.usure < 0.3:
            return "BON"
        elif self.usure < 0.6:
            return "SURVEILLER"
        elif self.usure < 0.85:
            return "DÉGRADÉ"
        return "CRITIQUE"