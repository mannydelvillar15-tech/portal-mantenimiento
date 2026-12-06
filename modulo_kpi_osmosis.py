"""
Energy & Control — Módulo Streamlit de KPIs de Ósmosis Inversa (BWT OSMOLINE PW-S 310)
Archivo: modulo_kpi_osmosis.py (Adaptado 100% al esquema y tema Claro Industrial de app.py)

Integración en app.py (3 pasos):
1. Al inicio de app.py:
       import modulo_kpi_osmosis
2. En SECCIONES_MENU:
       "💧 KPIs Ósmosis BWT",
3. En render_dashboard() (al final de la cadena elif seccion_activa == ...):
       elif seccion_activa == "💧 KPIs Ósmosis BWT":
           modulo_kpi_osmosis.render_kpi_osmosis_tab(db)
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st


# ============================================================================
# 1. FUNCIONES FÍSICAS (VISCOSIDAD DEL AGUA Y NORMALIZACIÓN ΔP A 20 °C)
# ============================================================================

def water_viscosity_mpas(temp_c: float) -> float:
    """Viscosidad dinámica del agua (mPa·s) entre 2 °C y 95 °C (fórmula de Vogel)."""
    t = max(2.0, min(95.0, float(temp_c)))
    return 0.02414 * (10.0 ** (247.8 / (t + 133.15)))


def normalize_dp_20c(dp_bar: float, temp_c: float) -> float:
    """Normaliza ΔP a 20 °C para separar el efecto térmico del ensuciamiento real."""
    if pd.isna(dp_bar) or pd.isna(temp_c):
        return np.nan
    mu_ref = water_viscosity_mpas(20.0)
    mu_act = max(0.2, water_viscosity_mpas(temp_c))
    return float(dp_bar) * (mu_ref / mu_act)


def _to_float(val):
    try:
        if val is None or val == "":
            return np.nan
        return float(val)
    except Exception:
        return np.nan


# ============================================================================
# 2. SIMULADOR CALIBRADO BWT OSMOLINE PW-S 310 (MODO DEMO / PRUEBAS)
# ============================================================================

def generar_datos_demo_bwt(dias: int = 14) -> pd.DataFrame:
    """Simula operación de BWT OSMOLINE PW-S 310 con ensuciamiento progresivo y 1 ciclo SIP 82 °C."""
    idx = pd.date_range(end=pd.Timestamp.now(), periods=dias * 24, freq="h")
    n = len(idx)
    rng = np.random.default_rng(42)

    temp_c = 18.0 + 2.5 * np.sin(np.linspace(0, 6 * np.pi, n)) + rng.normal(0, 0.3, n)
    dp_base = np.linspace(0.65, 1.12, n) + rng.normal(0, 0.015, n)

    mu_20 = water_viscosity_mpas(20.0)
    dp_meas = np.array([dp_base[i] * (water_viscosity_mpas(temp_c[i]) / mu_20) for i in range(n)])

    q_perm_lh = np.linspace(1380, 1210, n) + rng.normal(0, 18, n)
    q_feed_lh = q_perm_lh / (0.80 - np.linspace(0, 0.035, n)) + rng.normal(0, 12, n)
    kw_skid = 3.2 + 1.45 * (dp_meas - 0.65) + rng.normal(0, 0.06, n)

    en_sip = np.zeros(n, dtype=bool)
    if n > 62:
        sip_slice = slice(n - 60, n - 58)
        en_sip[sip_slice] = True
        temp_c[sip_slice] = 82.0
        kw_skid[sip_slice] = 16.8

    return pd.DataFrame({
        "ts_min": idx,
        "kw_skid": kw_skid,
        "dp_bar": dp_meas,
        "p_hp_bar": 13.6 + dp_meas,
        "p_lp_bar": 13.6,
        "temp_c": temp_c,
        "q_perm_lh": q_perm_lh,
        "q_feed_lh": q_feed_lh,
        "fouling_mbar_dia": np.linspace(12.0, 34.5, n),
        "dias_cip": np.clip(np.round((1.20 - dp_base) / 0.034), 0, 99).astype(int),
        "diag_edge": np.where(
            en_sip, "SANITIZACION TERMICA (85 C)",
            np.where(dp_base >= 1.05, "FOULING (Advertencia dP)", "OK")
        ),
        "en_sip_85c": en_sip,
    })


# ============================================================================
# 3. CARGA UNIFICADA DESDE database.py (FUNCIONA EN SQLITE Y SUPABASE)
# ============================================================================

def cargar_datos_desde_db(db_module, dias: int, usar_demo: bool = False) -> tuple[pd.DataFrame, str]:
    """Lee telemetría real usando db.get_telemetria_export(). Solo simula si usar_demo=True."""
    if usar_demo:
        return generar_datos_demo_bwt(dias), "SIMULACIÓN BWT"
    if db_module is None:
        return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin conexión)"

    try:
        rows = db_module.get_telemetria_export(baliza_id=None, limite=min(5000, dias * 200))
        if not rows:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin tramas recibidas aún)"

        parsed = []
        for t in rows:
            bid = str(t.get("baliza_id") or "").upper()
            perf = str(t.get("perfil_equipo") or "").lower()
            if not (bid.startswith(("B3P-UNI", "EC-DIFF", "EC-FLOW")) or perf in ("ec_diff", "ec_flow", "osmosis")):
                continue

            mb = t.get("modbus_data") or {}
            if not isinstance(mb, dict):
                mb = {}

            ts_val = t.get("recibido_en") or t.get("timestamp")
            parsed.append({
                "ts_min": pd.to_datetime(ts_val, errors="coerce"),
                "kw_skid": _to_float(t.get("potencia_kw")),
                "temp_c": _to_float(t.get("pt100_1")),
                "dp_bar": _to_float(mb.get("Delta P (bar)")),
                "p_hp_bar": _to_float(mb.get("Presion Entrada HP (bar)")),
                "p_lp_bar": _to_float(mb.get("Presion Salida LP (bar)")),
                "fouling_mbar_dia": _to_float(mb.get("Tasa Ensuciamiento (mbar/dia)")),
                "dias_cip": _to_float(mb.get("Dias a CIP / Cambio")),
                "diag_edge": mb.get("Diagnostico Edge") or "OK",
                "q_perm_lh": _to_float(
                    mb.get("Caudal Permeado (L/h)")
                    or mb.get("Q_permeado_lh")
                    or mb.get("Caudal (L/h)")
                ),
                "q_feed_lh": _to_float(
                    mb.get("Caudal Alimentacion (L/h)")
                    or mb.get("Q_alimentacion_lh")
                ),
                "en_sip_85c": (str(t.get("estado") or "").upper() == "SANITIZANDO")
                              or (_to_float(t.get("pt100_1")) >= 75.0),
            })

        if not parsed:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin tramas de Ósmosis aún)"

        df = pd.DataFrame(parsed).dropna(subset=["ts_min"])
        if df.empty:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin tramas recibidas aún)"

        df["ts_min"] = df["ts_min"].dt.floor("min")
        desde = pd.Timestamp.now(tz=df["ts_min"].dt.tz) - pd.Timedelta(days=dias)
        df = df[df["ts_min"] >= desde]
        if df.empty:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin datos en esta ventana)"

        agg = df.groupby("ts_min", as_index=False).agg({
            "kw_skid": "max",
            "dp_bar": "max",
            "p_hp_bar": "max",
            "p_lp_bar": "max",
            "temp_c": "max",
            "fouling_mbar_dia": "max",
            "dias_cip": "min",
            "diag_edge": "last",
            "q_perm_lh": "max",
            "q_feed_lh": "max",
            "en_sip_85c": "any",
        }).sort_values("ts_min")
        agg["dias_cip"] = agg["dias_cip"].fillna(99).astype(int)
        return agg, "BASE DE DATOS EN VIVO"
    except Exception as exc:
        st.warning(f"No se pudo cargar telemetría real ({exc}).")
        return pd.DataFrame(), "BASE DE DATOS EN VIVO (error de lectura)"


# ============================================================================
# 4. INTERFAZ PRINCIPAL STREAMLIT (TEMA CLARO INDUSTRIAL PULIDO DE app.py)
# ============================================================================

def render_kpi_osmosis_tab(db_module=None) -> None:
    st.subheader("💧 KPIs de Eficiencia y Salud de Membranas — BWT OSMOLINE PW-S 310")

    c1, c2, c3, c4 = st.columns([1.0, 1.0, 1.5, 1.0], vertical_alignment="bottom")
    with c1:
        dias = st.selectbox("Ventana de análisis", [7, 14, 30], index=1, key="osm_dias")
    with c2:
        tarifa_kwh = st.number_input("Tarifa (€/kWh)", value=0.14, step=0.01, format="%.2f", key="osm_tarifa")
    with c3:
        excluir_sip = st.toggle("Excluir ciclos SIP 80–85 °C del KPI kWh/m³", value=True, key="osm_sip")
    with c4:
        modo_demo = st.toggle("Modo Simulación", value=(db_module is None), key="osm_demo")

    df, origen = cargar_datos_desde_db(db_module, dias, usar_demo=modo_demo)
    st.caption(f"Origen de datos: **{origen}** • Registros analizados: **{len(df)}**")

    if df.empty:
        empty_cards = [
            ("Energía Específica", "—", "kWh/m³", "Sin datos recibidos aún", "#94a3b8"),
            ("Recuperación (WCF)", "—", "%", "Objetivo BWT: 75–85 %", "#94a3b8"),
            ("ΔP Normalizada (20 °C)", "—", "bar", "Sin lecturas EC-Diff", "#94a3b8"),
            ("Fouling Rate", "—", "mbar/día", "Sin lecturas EC-Diff", "#94a3b8"),
            ("Días Estimados a CIP", "—", "días", "Umbral CIP: 1.20 bar", "#94a3b8"),
        ]
        cards_html_empty = "".join(
            f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
            f'border-radius:12px; padding:14px 14px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
            f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px; line-height:1.25;">{lbl}</div>'
            f'<div style="color:#94a3b8; font-size:1.45rem; font-weight:800; line-height:1.15; white-space:nowrap;">'
            f'{val} <span style="font-size:0.86rem; font-weight:600; color:#94a3b8;">{unit}</span></div>'
            f'<div style="color:#64748b; font-size:0.75rem; font-weight:600; margin-top:6px; line-height:1.25;">{sub}</div>'
            f'</div>'
            for lbl, val, unit, sub, col in empty_cards
        )
        st.markdown(
            f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(175px, 1fr)); '
            f'gap:12px; margin:8px 0 14px 0;">{cards_html_empty}</div>',
            unsafe_allow_html=True,
        )
        st.info("Sin datos recibidos aún desde los equipos de Ósmosis BWT. Cuando una baliza o nodo envíe tramas aparecerán aquí automáticamente, o activa **Modo Simulación** para previsualizar el panel.")
        return

    df = df.copy()
    df["dp_norm_20c"] = [normalize_dp_20c(dp, t) for dp, t in zip(df["dp_bar"], df["temp_c"])]
    df["q_perm_m3h"] = df["q_perm_lh"] / 1000.0
    df["wcf_pct"] = np.where(df["q_feed_lh"] > 0, (df["q_perm_lh"] / df["q_feed_lh"]) * 100.0, np.nan)
    df["sec_kwh_m3"] = np.where(df["q_perm_m3h"] > 0.05, df["kw_skid"] / df["q_perm_m3h"], np.nan)

    df_prod = df[~df["en_sip_85c"].fillna(False)] if excluir_sip else df
    ult = df_prod.iloc[-1] if not df_prod.empty else df.iloc[-1]

    sec_actual = float(ult["sec_kwh_m3"]) if pd.notna(ult["sec_kwh_m3"]) else 0.0
    wcf_actual = float(ult["wcf_pct"]) if pd.notna(ult["wcf_pct"]) else 0.0
    dp_norm_act = float(ult["dp_norm_20c"]) if pd.notna(ult["dp_norm_20c"]) else 0.0
    dp_meas_act = float(ult["dp_bar"]) if pd.notna(ult["dp_bar"]) else 0.0
    temp_act = float(ult["temp_c"]) if pd.notna(ult["temp_c"]) else 20.0
    fouling_act = float(ult["fouling_mbar_dia"]) if pd.notna(ult["fouling_mbar_dia"]) else 0.0
    dias_cip = int(ult["dias_cip"]) if pd.notna(ult["dias_cip"]) else 99
    costo_m3 = sec_actual * tarifa_kwh

    # Banner de diagnóstico Edge AI (EC-Diff)
    diag = str(ult.get("diag_edge") or "OK")
    if any(k in diag.upper() for k in ("ROTURA", "SOBREPRESION", "CIP")):
        st.error(f"🚨 Alerta EC-Diff activa: {diag}")
    elif "FOULING" in diag.upper():
        st.warning(f"⚠️ Advertencia EC-Diff: {diag} — Planificar limpieza CIP en ~{dias_cip} días.")
    elif "SANITIZACION" in diag.upper():
        st.info(f"🔥 Proceso térmico en curso: {diag}")

    # Tarjetas KPI responsivas (sin truncamiento "..." en ningún ancho de pantalla)
    wcf_col = "#16a34a" if 75.0 <= wcf_actual <= 85.0 else "#d97706"
    foul_col = "#d97706" if fouling_act > 25.0 else "#0284c7"
    cip_col = "#dc2626" if dias_cip <= 5 else "#0284c7"
    kpi_cards_osm = [
        ("Energía Específica", f"{sec_actual:.2f}", "kWh/m³", f"Costo: {costo_m3:.2f} €/m³", "#0284c7"),
        ("Recuperación (WCF)", f"{wcf_actual:.1f}", "%", "Objetivo BWT: 75–85 %", wcf_col),
        ("ΔP Normalizada (20 °C)", f"{dp_norm_act:.2f}", "bar", f"Medida: {dp_meas_act:.2f} bar @ {temp_act:.1f} °C", "#0284c7"),
        ("Fouling Rate", f"{fouling_act:.1f}", "mbar/día", "Tendencia compensada por T°", foul_col),
        ("Días Estimados a CIP", f"{dias_cip}", "días", "Umbral CIP: 1.20 bar", cip_col),
    ]
    cards_html_osm = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:14px 14px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px; line-height:1.25;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.45rem; font-weight:800; line-height:1.15; white-space:nowrap;">'
        f'{val} <span style="font-size:0.86rem; font-weight:600; color:#475569;">{unit}</span></div>'
        f'<div style="color:#059669; font-size:0.75rem; font-weight:600; margin-top:6px; line-height:1.25;">{sub}</div>'
        f'</div>'
        for lbl, val, unit, sub, col in kpi_cards_osm
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(175px, 1fr)); '
        f'gap:12px; margin:8px 0 14px 0;">{cards_html_osm}</div>',
        unsafe_allow_html=True,
    )

    # Gráfica 1: Correlación ΔP Normalizada vs Consumo Específico (kWh/m³)
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        fig1 = make_subplots(specs=[[{"secondary_y": True}]])
        fig1.add_trace(
            go.Scatter(
                x=df_prod["ts_min"], y=df_prod["dp_norm_20c"],
                name="ΔP Normalizada 20 °C (bar)",
                line=dict(color="#0284c7", width=2.5),
            ),
            secondary_y=False,
        )
        fig1.add_trace(
            go.Scatter(
                x=df_prod["ts_min"], y=df_prod["sec_kwh_m3"],
                name="SEC (kWh/m³)",
                line=dict(color="#ea580c", width=2.2),
            ),
            secondary_y=True,
        )
        fig1.add_hline(
            y=1.20, line_dash="dash", line_color="#dc2626",
            annotation_text="Límite CIP (1.20 bar)", secondary_y=False
        )
        fig1.update_layout(
            title=dict(text="Impacto del Ensuciamiento (ΔP Normalizada) sobre el Consumo Energético (kWh/m³)", font=dict(color="#0f294a", size=15)),
            plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
            font=dict(color="#334155"),
            legend=dict(orientation="h", y=1.12),
            height=380, margin=dict(l=50, r=50, t=65, b=35),
        )
        fig1.update_xaxes(gridcolor="#e2e8f0")
        fig1.update_yaxes(title_text="ΔP Normalizada (bar)", gridcolor="#e2e8f0", secondary_y=False)
        fig1.update_yaxes(title_text="Energía Específica (kWh/m³)", showgrid=False, secondary_y=True)
        st.plotly_chart(fig1, use_container_width=True)

    # Gráficas 2 y 3: Recuperación (WCF %) y Fouling Rate
    c_g1, c_g2 = st.columns(2)
    with c_g1:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(
                x=df_prod["ts_min"], y=df_prod["wcf_pct"],
                name="Recuperación WCF (%)",
                line=dict(color="#16a34a", width=2.3),
                fill="tozeroy", fillcolor="rgba(22, 163, 74, 0.12)",
            ))
            fig2.add_hline(y=75.0, line_dash="dash", line_color="#d97706", annotation_text="Mínimo BWT (75 %)")
            fig2.add_hline(y=85.0, line_dash="dot", line_color="#dc2626", annotation_text="Riesgo Sílice (85 %)")
            fig2.update_layout(
                title=dict(text="Recuperación de Ósmosis (WCF %)", font=dict(color="#0f294a", size=14)),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                font=dict(color="#334155"), height=320,
                yaxis=dict(range=[65, 92], gridcolor="#e2e8f0"),
                xaxis=dict(gridcolor="#e2e8f0"),
                margin=dict(l=45, r=20, t=50, b=35),
            )
            st.plotly_chart(fig2, use_container_width=True)

    with c_g2:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(
                x=df_prod["ts_min"], y=df_prod["fouling_mbar_dia"],
                name="Fouling Rate (mbar/día)",
                line=dict(color="#4f46e5", width=2.3),
            ))
            fig3.add_hline(y=25.0, line_dash="dash", line_color="#d97706", annotation_text="Ensuciamiento Acelerado")
            fig3.update_layout(
                title=dict(text="Tasa de Ensuciamiento (Fouling Rate)", font=dict(color="#0f294a", size=14)),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                font=dict(color="#334155"), height=320,
                yaxis=dict(title="mbar / día", gridcolor="#e2e8f0"),
                xaxis=dict(gridcolor="#e2e8f0"),
                margin=dict(l=45, r=20, t=50, b=35),
            )
            st.plotly_chart(fig3, use_container_width=True)
