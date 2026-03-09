def draw_synoptic(debit=0.0, puissance=0.0, vanne=0.0, temperature=0.0, vibration=0.0, mode=None):
    """Return a simple SVG-based synoptic as HTML string.

    This lightweight implementation is intended to replace an external
    `synoptic` dependency when running the Streamlit app locally. It
    produces a compact SVG that displays a few numeric indicators.
    """
    mode_str = str(mode)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 800 240">
  <style>
    .title {{ fill:#58a6ff; font: 18px sans-serif; }}
    .label {{ fill:#e6edf3; font: 14px monospace; }}
    .value {{ fill:#f0883e; font: 20px monospace; font-weight:700; }}
    .box {{ fill:#0d1117; stroke:#30363d; stroke-width:1; rx:8; }}
  </style>
  <rect x="0" y="0" width="800" height="240" class="box" />
  <text x="20" y="30" class="title">Synoptique - Process</text>

  <text x="20" y="70" class="label">Débit (m³/s)</text>
  <text x="200" y="70" class="value">{debit:.3f}</text>

  <text x="20" y="110" class="label">Puissance (kW)</text>
  <text x="200" y="110" class="value">{puissance:.0f}</text>

  <text x="20" y="150" class="label">Vanne (%)</text>
  <text x="200" y="150" class="value">{vanne:.1f}</text>

  <text x="420" y="70" class="label">Température (°C)</text>
  <text x="620" y="70" class="value">{temperature:.1f}</text>

  <text x="420" y="110" class="label">Vibration (mm/s)</text>
  <text x="620" y="110" class="value">{vibration:.2f}</text>

  <text x="420" y="150" class="label">Mode</text>
  <text x="620" y="150" class="value">{mode_str}</text>

</svg>'''
    # Return as HTML fragment
    return svg
