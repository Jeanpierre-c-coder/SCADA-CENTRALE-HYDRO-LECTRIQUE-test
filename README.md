# ⚡ SCADA Hydro Pro v2.0

Simulateur industriel complet d'une centrale hydroélectrique.

## Architecture

```
hydro_scada_pro/
├── main.py         → Dashboard Streamlit SCADA
├── plc.py          → Automate PLC simulé (scan cycle, tags, modes)
├── process.py      → Modèle physique turbine (rendement Hill, thermique, usure)
├── pid.py          → PID industriel (anti-windup, mode manuel, filtre dérivée)
├── alarms.py       → Gestion alarmes (niveaux, ACK, RTN, historique)
├── historian.py    → Historien SQLite (requêtes, KPI, nettoyage auto)
├── synoptic.py     → Synoptique SVG animé style salle de contrôle
├── analytics.py    → KPI énergétiques + maintenance prédictive
├── config.py       → Configuration centralisée
└── requirements.txt
```

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
streamlit run main.py
```

## Fonctionnalités

### PLC simulé
- Scan cycle industriel avec compteur et durée
- Table de tags (SP, PV, VANNE, DEBIT, PUISSANCE, RENDEMENT, TEMP, VIB…)
- Modes RUN / STOP / FAULT avec gestion automatique

### Turbine réaliste
- Courbe de rendement Hill (BEP à 75% du débit nominal)
- Dynamique hydraulique et mécanique (constantes de temps)
- Modèle thermique des paliers
- Vibrations mécaniques
- Usure cumulée avec dégradation du rendement

### PID industriel
- Anti-windup (clamping sur l'intégrale)
- Dérivée filtrée sur la PV (pas sur l'erreur → évite les pics)
- Bumpless transfer manuel → auto
- Saturation de sortie configurable

### Alarmes
- 4 niveaux : INFO / WARNING / ALARM / CRITICAL
- Acquittement individuel ou groupé
- Retour à la normale (RTN) automatique
- Historique 500 événements
- Passage en FAULT si CRITICAL non acquittée

### Historian
- Base SQLite avec index
- Nettoyage automatique (100 000 lignes max)
- Export DataFrame pandas
- KPI sur fenêtre glissante

### Analytics
- KPI énergétiques : énergie produite, facteur de charge, rendement moyen
- Maintenance prédictive : régression sur vibrations, estimation heures restantes
- Détection de dérive de performance

### Synoptique
- SVG animé : flux eau, turbine, réseau HTA
- Couleurs dynamiques selon état process
- Indicateur de mode avec clignotement
