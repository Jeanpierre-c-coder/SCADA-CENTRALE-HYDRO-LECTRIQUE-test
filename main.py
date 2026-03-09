"""
SCADA Hydro - Interface principale Streamlit
Dashboard industriel complet avec auto-refresh
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time

from plc import PLC, PLCMode
from synoptic import draw_synoptic
from analytics import compute_energy_kpi, predict_maintenance, detect_drift
from config import Config

# ────────────────────────────────────────
# Configuration page
# ────────────────────────────────────────
st.set_page_config(
    page_title="SCADA Hydro Pro",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ────────────────────────────────────────
# CSS industriel
# ────────────────────────────────────────
st.markdown("""
<style>
  /* Fond sombre industriel */
  .stApp { background-color: #0d1117; color: #e6edf3; }
  .stSidebar { background-color: #161b22; }

  /* Métriques personnalisées */
  div[data-testid="metric-container"] {
    background: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 12px;
  }
  div[data-testid="metric-container"] label { color: #8b949e !important; }

  /* Titres */
  h1, h2, h3 { color: #58a6ff !important; font-family: 'Courier New', monospace; }

  /* Boutons */
  .stButton>button {
    background: #1f6feb;
    color: white;
    border: none;
    border-radius: 6px;
    font-weight: bold;
  }
  .stButton>button:hover { background: #388bfd; }

  /* Alarmes */
  .alarm-critical { background:#3d0000; border:1px solid #f44336; border-radius:6px; padding:6px 10px; margin:3px 0; }
  .alarm-alarm    { background:#2d1b00; border:1px solid #ff9800; border-radius:6px; padding:6px 10px; margin:3px 0; }
  .alarm-warning  { background:#1b2d00; border:1px solid #ffc107; border-radius:6px; padding:6px 10px; margin:3px 0; }
</style>
""", unsafe_allow_html=True)


# ────────────────────────────────────────
# Session state : PLC persistant entre refresh
# ────────────────────────────────────────
if "plc" not in st.session_state:
    st.session_state.plc = PLC()
    st.session_state.scan_count = 0

plc: PLC = st.session_state.plc


# ────────────────────────────────────────
# SIDEBAR - Commandes opérateur
# ────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ COMMANDES OPÉRATEUR")
    st.markdown("---")

    # Mode automate
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("▶ DÉMARRER", use_container_width=True):
            plc.start()
    with col_b:
        if st.button("⏹ ARRÊTER", use_container_width=True):
            plc.stop()

    if plc.mode == PLCMode.FAULT:
        if st.button("🔄 RESET FAULT", use_container_width=True):
            plc.reset_fault()

    # Indicateur mode
    mode_colors = {"RUN": "🟢", "STOP": "⚫", "FAULT": "🔴"}
    st.markdown(f"**Mode automate :** {mode_colors.get(plc.mode, '⚪')} `{plc.mode}`")
    st.markdown("---")

    # Consigne
    st.markdown("### 🎯 Consigne puissance")
    sp = st.slider("SP (kW)", 0, Config.PUISSANCE_MAX, int(plc.get_tag("SP")), step=50)
    plc.set_tag("SP", float(sp))

    st.markdown("---")

    # PID manuel/auto
    st.markdown("### 🔧 Régulateur PID")
    pid_mode = st.radio("Mode PID", ["AUTO", "MANUEL"], index=0 if plc.pid.auto_mode else 1)
    if pid_mode == "AUTO":
        plc.pid.set_auto()
    else:
        manual_vanne = st.slider("Vanne manuelle (%)", 0, 100, int(plc.get_tag("VANNE")))
        plc.pid.set_manual(float(manual_vanne))

    with st.expander("Paramètres PID"):
        plc.pid.Kp = st.number_input("Kp", 0.0, 20.0, plc.pid.Kp, 0.1)
        plc.pid.Ki = st.number_input("Ki", 0.0, 5.0,  plc.pid.Ki, 0.05)
        plc.pid.Kd = st.number_input("Kd", 0.0, 2.0,  plc.pid.Kd, 0.01)

    st.markdown("---")

    # Acquittement alarmes
    st.markdown("### 🔔 Alarmes")
    if plc.alarm.unacked_count > 0:
        if st.button(f"✅ ACK TOUTES ({plc.alarm.unacked_count})", use_container_width=True):
            plc.alarm.ack_all()

    # Auto-refresh
    st.markdown("---")
    auto_refresh = st.checkbox("⏱ Auto-refresh (1s)", value=False)
    nb_cycles = st.number_input("Cycles par refresh", 1, 20, 1)


# ────────────────────────────────────────
# EXÉCUTION CYCLES PLC
# ────────────────────────────────────────
if auto_refresh or st.button("⚡ CYCLE PLC MANUEL", use_container_width=False):
    for _ in range(nb_cycles):
        plc.scan()
    st.rerun()


# ────────────────────────────────────────
# HEADER
# ────────────────────────────────────────
st.markdown("# ⚡ SCADA — CENTRALE HYDROÉLECTRIQUE")
st.markdown(f"**Scans :** `{plc.scan_count}` | "
            f"**Dernière durée :** `{plc.last_scan_duration_ms:.1f} ms` | "
            f"**Historian :** `{plc.hist.count():,} points`")
st.markdown("---")


# ────────────────────────────────────────
# MÉTRIQUES PRINCIPALES
# ────────────────────────────────────────
snap = plc.snapshot
col1, col2, col3, col4, col5, col6 = st.columns(6)

col1.metric("⚡ Puissance",  f"{snap['PUISSANCE']:.0f} kW",  f"SP: {snap['SP']:.0f}")
col2.metric("💧 Débit",      f"{snap['DEBIT']:.3f} m³/s")
col3.metric("🔧 Vanne",      f"{snap['VANNE']:.1f} %")
col4.metric("♻️ Rendement",  f"{snap['RENDEMENT']:.1f} %")
col5.metric("🌡 Température",f"{snap['TEMPERATURE']:.1f} °C")
col6.metric("📳 Vibration",  f"{snap['VIBRATION']:.2f} mm/s")

st.markdown("---")


# ────────────────────────────────────────
# SYNOPTIQUE
# ────────────────────────────────────────
st.markdown("### 🗺 Synoptique process")
svg_html = draw_synoptic(
    debit=snap["DEBIT"],
    puissance=snap["PUISSANCE"],
    vanne=snap["VANNE"],
    temperature=snap["TEMPERATURE"],
    vibration=snap["VIBRATION"],
    mode=plc.mode,
)
st.components.v1.html(svg_html, height=320)
st.markdown("---")


# ────────────────────────────────────────
# GRAPHIQUES TEMPS RÉEL
# ────────────────────────────────────────
st.markdown("### 📈 Tendances process")
df = plc.hist.get_last_n(300)

if not df.empty:
    tab1, tab2, tab3 = st.tabs(["Puissance & Consigne", "Débit & Vanne", "État mécanique"])

    with tab1:
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=df["ts"], y=df["puissance"],
            name="Puissance (kW)", line=dict(color="#58a6ff", width=2)
        ))
        # Ligne consigne (constante)
        fig.add_hline(
            y=snap["SP"], line_dash="dash", line_color="#f0883e",
            annotation_text=f"Consigne {snap['SP']:.0f} kW"
        )
        fig.add_hline(
            y=Config.PUISSANCE_MAX, line_dash="dot", line_color="#f44336",
            annotation_text="Max"
        )
        fig.update_layout(
            template="plotly_dark", height=300,
            margin=dict(t=20, b=20, l=40, r=20),
            showlegend=True
        )
        st.plotly_chart(fig, use_container_width=True)

    with tab2:
        fig2 = make_subplots(specs=[[{"secondary_y": True}]])
        fig2.add_trace(go.Scatter(
            x=df["ts"], y=df["debit"],
            name="Débit (m³/s)", line=dict(color="#3fb950")
        ), secondary_y=False)
        fig2.add_trace(go.Scatter(
            x=df["ts"], y=df["vanne"],
            name="Vanne (%)", line=dict(color="#d29922", dash="dot")
        ), secondary_y=True)
        fig2.update_layout(template="plotly_dark", height=300, margin=dict(t=20,b=20))
        st.plotly_chart(fig2, use_container_width=True)

    with tab3:
        fig3 = make_subplots(rows=2, cols=1, shared_xaxes=True,
                              subplot_titles=("Température (°C)", "Vibration (mm/s)"))
        fig3.add_trace(go.Scatter(
            x=df["ts"], y=df["temperature"],
            name="Température", line=dict(color="#ff7b72")
        ), row=1, col=1)
        fig3.add_hline(y=Config.ALARM_TEMP_HAUTE, line_dash="dash",
                       line_color="#f44336", row=1, col=1)
        fig3.add_trace(go.Scatter(
            x=df["ts"], y=df["vibration"],
            name="Vibration", line=dict(color="#ffa657")
        ), row=2, col=1)
        fig3.add_hline(y=Config.ALARM_VIBRATION_HAUTE, line_dash="dash",
                       line_color="#f44336", row=2, col=1)
        fig3.update_layout(template="plotly_dark", height=350,
                           margin=dict(t=30, b=20), showlegend=False)
        st.plotly_chart(fig3, use_container_width=True)

st.markdown("---")


# ────────────────────────────────────────
# KPI ÉNERGÉTIQUES + MAINTENANCE
# ────────────────────────────────────────
kpi_col, maint_col = st.columns(2)

with kpi_col:
    st.markdown("### 📊 KPI Énergétiques (session)")
    if not df.empty:
        kpis = compute_energy_kpi(df)
        for k, v in kpis.items():
            st.markdown(f"- **{k}** : `{v}`")
        # Jauge facteur de charge
        fc = kpis.get("Facteur de charge (%)", 0)
        fig_gauge = go.Figure(go.Indicator(
            mode="gauge+number",
            value=fc,
            title={"text": "Facteur de charge (%)"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar":  {"color": "#58a6ff"},
                "steps": [
                    {"range": [0, 50],  "color": "#21262d"},
                    {"range": [50, 85], "color": "#1c3a2a"},
                    {"range": [85,100], "color": "#3d1a1a"},
                ],
                "threshold": {
                    "line": {"color": "#f44336", "width": 3},
                    "thickness": 0.75,
                    "value": 95,
                }
            }
        ))
        fig_gauge.update_layout(
            template="plotly_dark", height=220,
            margin=dict(t=30, b=10, l=10, r=10)
        )
        st.plotly_chart(fig_gauge, use_container_width=True)

with maint_col:
    st.markdown("### 🔩 Maintenance prédictive")
    if not df.empty and len(df) >= 20:
        pred = predict_maintenance(df)
        st.markdown(f"**Statut :** {pred['statut']}")
        if pred["heures_restantes"] is not None:
            st.markdown(f"**Heures estimées avant maintenance :** `{pred['heures_restantes']} h`")
        st.markdown(f"**Vibration actuelle :** `{pred['vibration_actuelle']} mm/s` "
                    f"(seuil: `{pred['seuil_critique']} mm/s`)")
        st.markdown(f"**Tendance :** `{pred['tendance_par_h']:+.4f} mm/s par heure`")

        drift = detect_drift(df)
        st.markdown("---")
        st.markdown(f"**Dérive performance :** {drift['message']}")
        if drift["dérive_détectée"]:
            st.markdown(f"Puissance récente: `{drift['puissance_récente']} kW` "
                        f"vs historique: `{drift['puissance_historique']} kW`")

        # Santé turbine
        sante = plc.turbine.etat_sante
        sante_emoji = {"BON":"🟢","SURVEILLER":"🟡","DÉGRADÉ":"🟠","CRITIQUE":"🔴"}.get(sante,"⚪")
        st.markdown(f"**État santé turbine :** {sante_emoji} `{sante}`")
        st.markdown(f"**Usure cumulée :** `{snap['USURE']:.2f}%` | "
                    f"**Heures service :** `{snap['HEURES']:.1f} h`")
    else:
        st.info("Lancez des cycles PLC pour générer des données.")

st.markdown("---")


# ────────────────────────────────────────
# PANNEAU ALARMES
# ────────────────────────────────────────
st.markdown("### 🚨 Gestion des alarmes")
summary = plc.alarm.summary

alarm_col1, alarm_col2, alarm_col3, alarm_col4 = st.columns(4)
alarm_col1.metric("💀 CRITICAL", summary.get("CRITICAL", 0))
alarm_col2.metric("🔴 ALARM",    summary.get("ALARM", 0))
alarm_col3.metric("🟡 WARNING",  summary.get("WARNING", 0))
alarm_col4.metric("🔵 INFO",     summary.get("INFO", 0))

if plc.alarm.active:
    st.markdown("**Alarmes actives :**")
    for evt in sorted(plc.alarm.active, key=lambda e: e.timestamp, reverse=True):
        css_class = {
            "CRITICAL": "alarm-critical",
            "ALARM":    "alarm-alarm",
            "WARNING":  "alarm-warning",
        }.get(evt.level, "")
        ack_str = "✅ ACK" if evt.acked else "⚠️ NON ACK"
        st.markdown(
            f'<div class="{css_class}">'
            f'{str(evt)} — {ack_str}'
            f'</div>',
            unsafe_allow_html=True,
        )
else:
    st.success("✅ Aucune alarme active")

if plc.alarm.history:
    with st.expander(f"📋 Historique alarmes ({len(plc.alarm.history)} événements)"):
        for evt in reversed(plc.alarm.history[-50:]):
            st.markdown(f"- {str(evt)}")


# ────────────────────────────────────────
# AUTO-REFRESH
# ────────────────────────────────────────
if auto_refresh and plc.mode == PLCMode.RUN:
    time.sleep(1)
    st.rerun()
