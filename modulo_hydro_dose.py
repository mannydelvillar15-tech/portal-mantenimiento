"""
Energy & Control — Módulo Streamlit de Control Químico Multi-Sistema (EC-Hydro + EC-Dose)
Archivo: modulo_hydro_dose.py

Arquitectura Multi-Sistema:
  Cada equipo o sistema de la planta (Caldera, Chiller / Torre de Enfriamiento,
  Cisternas / Pretratamiento, etc.) cuenta con su propia combinación independiente:
      Baliza Padre (B3P-UNI-XXX) + EC-Hydro (EC-HYDRO-XXX) + EC-Dose (EC-DOSE-XXX)
  Todos operan en paralelo y se registran en el portal desde:
      ➕ Activo/Área -> 📡 Balizas (asociando cada EC-Hydro y EC-Dose a su Baliza Padre).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st


PERFILES_CANALES = {
    "Torre / Chiller": {
        "ch1": "CH1 — Biocida (Control ORP / Biofilm)",
        "ch2": "CH2 — Inhibidor Corrosión / Antiincrustante (LPR + LSI)",
        "ch3": "CH3 — Válvula de Purga (Control Conductividad)",
        "ec_lim": 1800.0,
        "orp_min": 250.0,
    },
    "Caldera": {
        "ch1": "CH1 — Alcalinizante / Secuestrante (Control pH)",
        "ch2": "CH2 — Aminas Filmantes / Inhibidor (LPR + LSI)",
        "ch3": "CH3 — Purga de Superficie / Fondo (Control EC)",
        "ec_lim": 3500.0,
        "orp_min": 150.0,
    },
    "Cisternas / Pretratamiento": {
        "ch1": "CH1 — Hipoclorito / Cloración (Cisterna Cruda)",
        "ch2": "CH2 — Bisulfito / Decloración (Control ORP)",
        "ch3": "CH3 — Antiincrustante Sílice (Proporcional a Caudal)",
        "ec_lim": 1200.0,
        "orp_min": 220.0,
    },
}

SISTEMAS_DEMO = [
    {
        "sistema_key": "B3P-UNI-TOR01",
        "nombre": "Torre de Enfriamiento / Chiller #1",
        "area": "Servicios Industriales",
        "baliza_padre": "B3P-UNI-TOR01",
        "hydro_id": "EC-HYDRO-001",
        "dose_id": "EC-DOSE-001",
        "perfil_tipo": "Torre / Chiller",
        "seed": 101,
    },
    {
        "sistema_key": "B3P-UNI-CAL01",
        "nombre": "Caldera de Vapor 150 BHP",
        "area": "Cuarto de Calderas",
        "baliza_padre": "B3P-UNI-CAL01",
        "hydro_id": "EC-HYDRO-002",
        "dose_id": "EC-DOSE-002",
        "perfil_tipo": "Caldera",
        "seed": 202,
    },
    {
        "sistema_key": "B3P-UNI-CIS01",
        "nombre": "Pretratamiento Pozo → Cisterna Cruda / Limpia",
        "area": "Planta de Agua",
        "baliza_padre": "B3P-UNI-CIS01",
        "hydro_id": "EC-HYDRO-003",
        "dose_id": "EC-DOSE-003",
        "perfil_tipo": "Cisternas / Pretratamiento",
        "seed": 303,
    },
]


def _to_float(val, default=np.nan):
    try:
        if val is None or val == "":
            return default
        return float(val)
    except Exception:
        return default


def _inferir_perfil_tipo(texto: str) -> str:
    t = (texto or "").lower()
    if any(k in t for k in ("caldera", "boiler", "vapor")):
        return "Caldera"
    if any(k in t for k in ("cisterna", "pozo", "pretrat", "cruda", "osmosis", "bwt")):
        return "Cisternas / Pretratamiento"
    return "Torre / Chiller"


def descubrir_sistemas_registrados(db_module) -> list[dict]:
    """
    Lee las balizas registradas en el portal (➕ Activo/Área -> 📡 Balizas) y agrupa
    automáticamente cada combinación independiente (Baliza Padre + EC-Hydro + EC-Dose).
    """
    if db_module is None:
        return []
    try:
        balizas = db_module.get_balizas_config(solo_activas=True)
    except Exception:
        return []

    if not balizas:
        return []

    by_id = {str(b.get("baliza_id") or "").strip().upper(): b for b in balizas}
    grupos: dict[str, dict] = {}

    for b in balizas:
        bid = str(b.get("baliza_id") or "").strip().upper()
        perf = str(b.get("perfil_equipo") or "").lower()
        mhw = str(b.get("modo_hardware") or "").lower()
        es_hydro = bid.startswith("EC-HYDRO") or perf == "ec_hydro" or mhw == "ec_hydro"
        es_dose = bid.startswith("EC-DOSE") or perf == "ec_dose" or mhw == "ec_dose"
        if not (es_hydro or es_dose):
            continue

        padre_id = str(b.get("baliza_padre_id") or "").strip().upper()
        clave = padre_id if (padre_id and padre_id in by_id) else f"IND-{b.get('area', 'PLANTA')}-{b.get('equipo', bid)}"
        ref = by_id.get(padre_id, b)

        if clave not in grupos:
            grupos[clave] = {
                "sistema_key": clave,
                "nombre": ref.get("equipo") or b.get("equipo") or clave,
                "area": ref.get("area") or b.get("area") or "Planta",
                "baliza_padre": padre_id if padre_id else "Independiente",
                "hydro_id": None,
                "dose_id": None,
                "perfil_tipo": _inferir_perfil_tipo(f"{ref.get('equipo', '')} {ref.get('area', '')} {ref.get('sala', '')}"),
                "seed": abs(hash(clave)) % 10000,
            }

        if es_hydro:
            grupos[clave]["hydro_id"] = bid
        if es_dose:
            grupos[clave]["dose_id"] = bid
            grupos[clave]["dose_config"] = b.get("dose_config") or {}

    return list(grupos.values())


def generar_datos_demo_sistema(sistema: dict, dias: int = 7) -> pd.DataFrame:
    """Genera serie histórica realista para un sistema específico (Torre/Chiller, Caldera o Cisternas)."""
    idx = pd.date_range(end=pd.Timestamp.now(), periods=dias * 24, freq="h")
    n = len(idx)
    rng = np.random.default_rng(int(sistema.get("seed", 101)))
    perfil = sistema["perfil_tipo"]
    p_cfg = PERFILES_CANALES[perfil]

    if perfil == "Caldera":
        ph = 10.7 + 0.25 * np.sin(np.linspace(0, 4 * np.pi, n)) + rng.normal(0, 0.05, n)
        ec = 2600 + 650 * np.sin(np.linspace(0, 3 * np.pi, n)) + rng.normal(0, 45, n)
        orp = 190 + rng.normal(0, 12, n)
        temp_c = 42.0 + rng.normal(0, 1.2, n)
        lsi = 0.25 + 0.45 * np.sin(np.linspace(0, 4 * np.pi, n))
        corr_mpy = 1.15 + 0.75 * np.clip(-lsi, 0, None) + rng.normal(0, 0.08, n)
    elif perfil == "Cisternas / Pretratamiento":
        ph = 7.2 + 0.18 * np.sin(np.linspace(0, 5 * np.pi, n)) + rng.normal(0, 0.04, n)
        ec = 740 + 90 * np.sin(np.linspace(0, 3 * np.pi, n)) + rng.normal(0, 15, n)
        orp = 260 + 55 * np.sin(np.linspace(0, 4 * np.pi, n)) + rng.normal(0, 10, n)
        temp_c = 26.5 + rng.normal(0, 0.6, n)
        lsi = -0.15 + 0.35 * np.sin(np.linspace(0, 4 * np.pi, n))
        corr_mpy = 0.95 + rng.normal(0, 0.07, n)
    else:  # Torre / Chiller
        ph = 7.8 + 0.55 * np.sin(np.linspace(0, 4 * np.pi, n)) + rng.normal(0, 0.05, n)
        ec = 1450 + 420 * np.sin(np.linspace(0, 3 * np.pi, n)) + rng.normal(0, 30, n)
        orp = 290 - 70 * np.sin(np.linspace(0, 3 * np.pi, n)) + rng.normal(0, 10, n)
        temp_c = 31.0 + 1.8 * np.sin(np.linspace(0, 6 * np.pi, n)) + rng.normal(0, 0.4, n)
        lsi = -0.10 + 0.72 * np.sin(np.linspace(0, 4 * np.pi, n))
        corr_mpy = 1.35 + 1.10 * np.clip(-lsi, 0, None) + rng.normal(0, 0.09, n)

    pitting = np.clip(np.round(14 + corr_mpy * 12 + rng.normal(0, 3, n)), 0, 255).astype(int)
    tds = ec * 0.65
    ch1_ml = np.cumsum(np.where(orp < p_cfg["orp_min"], 18.0, 2.0)) % 450
    ch2_ml = np.cumsum(np.where((corr_mpy > 2.0) | (lsi < -0.5) | (lsi > 0.5), 14.0, 3.0)) % 380
    ch3_ml = np.cumsum(np.where(ec > p_cfg["ec_lim"], 25.0, 0.0)) % 500

    return pd.DataFrame({
        "ts_min": idx,
        "ph": ph,
        "orp_mv": orp,
        "ec_us_cm": ec,
        "tds_ppm": tds,
        "temp_c": temp_c,
        "lsi": lsi,
        "probe_health": np.full(n, 94),
        "corr_mpy": np.clip(corr_mpy, 0.1, 20.0),
        "pitting_index": pitting,
        "dose_ch1_ml": np.round(ch1_ml).astype(int),
        "dose_ch2_ml": np.round(ch2_ml).astype(int),
        "dose_ch3_ml": np.round(ch3_ml).astype(int),
        "flow_l_min": 42.0 + rng.normal(0, 2.5, n),
        "flow_ok": np.ones(n, dtype=bool),
        "tanks_ok": ["1/1/1"] * n,
        "modo_control": ["AUTO_HYDRO"] * n,
        "salidas_activas": np.where(corr_mpy > 2.0, "CH2", np.where(ec > p_cfg["ec_lim"], "CH3", "NINGUNO")),
        "hydro_id": [sistema.get("hydro_id") or "EC-HYDRO"] * n,
        "dose_id": [sistema.get("dose_id") or "EC-DOSE"] * n,
        "vin_24v": 24.15 + rng.normal(0, 0.04, n),
    })


def cargar_datos_sistema(db_module, sistema: dict, dias: int, usar_demo: bool = False) -> tuple[pd.DataFrame, str]:
    """Carga únicamente las tramas reales del par EC-Hydro + EC-Dose. Solo simula si usar_demo=True."""
    if usar_demo:
        return generar_datos_demo_sistema(sistema, dias), "SIMULACIÓN MULTI-SISTEMA"
    if db_module is None:
        return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin conexión)"

    ids_objetivo = {x for x in (sistema.get("hydro_id"), sistema.get("dose_id")) if x}
    if not ids_objetivo:
        return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin nodos vinculados)"

    try:
        rows = db_module.get_telemetria_export(baliza_id=None, limite=min(5000, dias * 240))
        parsed = []
        for t in (rows or []):
            bid = str(t.get("baliza_id") or "").strip().upper()
            if bid not in ids_objetivo:
                continue

            mb = t.get("modbus_data") or {}
            if not isinstance(mb, dict):
                mb = {}

            dosis_str = str(mb.get("Dosis Hoy CH1/CH2/CH3 (mL)") or "")
            d_parts = [p.strip() for p in dosis_str.split("/")] if "/" in dosis_str else []
            c1 = _to_float(d_parts[0], np.nan) if len(d_parts) == 3 else np.nan
            c2 = _to_float(d_parts[1], np.nan) if len(d_parts) == 3 else np.nan
            c3 = _to_float(d_parts[2], np.nan) if len(d_parts) == 3 else np.nan
            ph_h_raw = str(mb.get("Salud Sonda pH") or "").replace("%", "").strip()
            ts_val = t.get("recibido_en") or t.get("timestamp")

            parsed.append({
                "ts_min": pd.to_datetime(ts_val, errors="coerce"),
                "ph": _to_float(mb.get("pH")),
                "orp_mv": _to_float(mb.get("ORP (mV)")),
                "ec_us_cm": _to_float(mb.get("Conductividad (uS/cm)")),
                "tds_ppm": _to_float(mb.get("TDS (ppm)")),
                "temp_c": _to_float(t.get("pt100_1")),
                "lsi": _to_float(mb.get("LSI")),
                "probe_health": _to_float(ph_h_raw),
                "corr_mpy": _to_float(mb.get("Corrosion LPR (mpy)")),
                "pitting_index": _to_float(mb.get("Indice Picadura")),
                "dose_ch1_ml": c1,
                "dose_ch2_ml": c2,
                "dose_ch3_ml": c3,
                "flow_l_min": _to_float(mb.get("Caudal (L/min)")),
                "flow_ok": mb.get("Flujo OK") if "Flujo OK" in mb else None,
                "tanks_ok": mb.get("Tanques OK (1/2/3)"),
                "modo_control": mb.get("Modo Control"),
                "salidas_activas": mb.get("Salidas Activas"),
                "hydro_id": sistema.get("hydro_id"),
                "dose_id": sistema.get("dose_id"),
                "vin_24v": _to_float(mb.get("Alimentacion (V)")),
            })

        if not parsed:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin tramas recibidas aún)"

        df = pd.DataFrame(parsed).dropna(subset=["ts_min"])
        if df.empty:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin tramas recibidas aún)"

        df["ts_min"] = df["ts_min"].dt.floor("min")
        desde = pd.Timestamp.now(tz=df["ts_min"].dt.tz) - pd.Timedelta(days=dias)
        df = df[df["ts_min"] >= desde]
        if df.empty:
            return pd.DataFrame(), "BASE DE DATOS EN VIVO (sin datos en esta ventana)"

        agg = df.groupby("ts_min", as_index=False).agg({
            "ph": "max", "orp_mv": "max", "ec_us_cm": "max", "tds_ppm": "max",
            "temp_c": "max", "lsi": "max", "probe_health": "max",
            "corr_mpy": "max", "pitting_index": "max",
            "dose_ch1_ml": "max", "dose_ch2_ml": "max", "dose_ch3_ml": "max",
            "flow_l_min": "max", "flow_ok": "last", "tanks_ok": "last",
            "modo_control": "last", "salidas_activas": "last",
            "hydro_id": "last", "dose_id": "last", "vin_24v": "max",
        }).sort_values("ts_min")
        return agg, "BASE DE DATOS EN VIVO"
    except Exception as exc:
        st.warning(f"No se pudo cargar telemetría de {sistema['nombre']} ({exc}).")
        return pd.DataFrame(), "BASE DE DATOS EN VIVO (error de lectura)"


def render_hydro_dose_tab(db_module=None) -> None:
    st.subheader("🧪 Control Químico Multi-Sistema — EC-Hydro + EC-Dose")

    sistemas_reales = descubrir_sistemas_registrados(db_module)
    hay_reales = len(sistemas_reales) > 0

    c_top1, c_top2, c_top3 = st.columns([1.8, 1.0, 1.0], vertical_alignment="bottom")
    with c_top3:
        modo_demo = st.toggle("Modo Simulación", value=(not hay_reales), key="hd_modo_demo")

    sistemas = SISTEMAS_DEMO if modo_demo else sistemas_reales
    if not sistemas:
        st.info(
            "Aún no hay combinaciones **Baliza + EC-Hydro + EC-Dose** registradas en la base de datos. "
            "Créalas en **➕ Activo/Área → 📡 Balizas** asociando cada `EC-Hydro` y `EC-Dose` a su **Baliza Padre** "
            "(Caldera, Chiller/Torre o Cisternas), o activa **Modo Simulación** para ver los 3 sistemas operando en paralelo."
        )
        return

    with c_top2:
        dias = st.selectbox("Ventana de análisis", [1, 7, 14], index=1, format_func=lambda d: f"{d} día(s)", key="hd_dias_sel")

    # 1. RESUMEN GLOBAL EN PARALELO DE TODOS LOS SISTEMAS DE LA PLANTA
    resumen_rows = []
    cache_dfs = {}
    for sis in sistemas:
        df_s, orig_s = cargar_datos_sistema(db_module, sis, dias, usar_demo=modo_demo)
        cache_dfs[sis["sistema_key"]] = (df_s, orig_s)
        if df_s.empty:
            resumen_rows.append({
                "Sistema / Equipo": sis["nombre"],
                "Baliza Padre": sis["baliza_padre"],
                "EC-Hydro": sis["hydro_id"] or "—",
                "EC-Dose": sis["dose_id"] or "—",
                "pH": "—",
                "LSI": "—",
                "Corrosión LPR": "—",
                "Salidas Activas": "—",
                "Estado": "⚪ Sin datos",
            })
            continue

        u = df_s.iloc[-1]
        lsi_u = float(u["lsi"]) if pd.notna(u["lsi"]) else 0.0
        corr_u = float(u["corr_mpy"]) if pd.notna(u["corr_mpy"]) else 0.0
        orp_u = float(u["orp_mv"]) if pd.notna(u["orp_mv"]) else 0.0
        p_c = PERFILES_CANALES[sis["perfil_tipo"]]

        if str(u.get("modo_control") or "") == "FAIL_SAFE":
            est_lbl = "🛑 FAIL-SAFE"
        elif corr_u >= 2.0 or lsi_u < -0.5:
            est_lbl = "⚠️ Corrosión"
        elif lsi_u > 0.5:
            est_lbl = "⚠️ Incrustación"
        elif orp_u < p_c["orp_min"]:
            est_lbl = "⚠️ Biofilm"
        else:
            est_lbl = "🟢 Estable"

        resumen_rows.append({
            "Sistema / Equipo": sis["nombre"],
            "Baliza Padre": sis["baliza_padre"],
            "EC-Hydro": sis["hydro_id"] or "—",
            "EC-Dose": sis["dose_id"] or "—",
            "pH": f"{float(u['ph']):.2f}" if pd.notna(u["ph"]) else "—",
            "LSI": f"{lsi_u:+.2f}",
            "Corrosión LPR": f"{corr_u:.2f} mpy",
            "Salidas Activas": str(u.get("salidas_activas") or "NINGUNO"),
            "Estado": est_lbl,
        })

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**🏭 Vista Global de Sistemas Químicos en Paralelo ({len(sistemas)} equipos independientes)**")
        st.dataframe(pd.DataFrame(resumen_rows), use_container_width=True, hide_index=True)

    # 2. SELECTOR DEL SISTEMA ESPECÍFICO PARA DETALLE Y GRÁFICAS
    with c_top1:
        etiquetas = {s["sistema_key"]: f"{s['nombre']} ({s['baliza_padre']})" for s in sistemas}
        sel_key = st.selectbox(
            "Inspeccionar Sistema / Equipo",
            [s["sistema_key"] for s in sistemas],
            format_func=lambda k: etiquetas[k],
            key="hd_sistema_sel",
        )

    sis_sel = next(s for s in sistemas if s["sistema_key"] == sel_key)
    df, origen = cache_dfs[sel_key]
    p_cfg = PERFILES_CANALES[sis_sel["perfil_tipo"]]

    st.caption(
        f"Sistema activo: **{sis_sel['nombre']}** • Área: **{sis_sel['area']}** • "
        f"Baliza: `{sis_sel['baliza_padre']}` • Hydro: `{sis_sel['hydro_id'] or 'N/A'}` • "
        f"Dose: `{sis_sel['dose_id'] or 'N/A'}` • Origen: **{origen}**"
    )

    if df.empty:
        empty_hd = [
            ("pH / LSI", "—", "pH", "Sin datos recibidos aún", "#94a3b8"),
            ("ORP (Biofilm/Algas)", "—", "mV", f"Mínimo: {p_cfg['orp_min']:.0f} mV", "#94a3b8"),
            ("Conductividad / TDS", "—", "µS/cm", "Sin lecturas EC-Hydro", "#94a3b8"),
            ("Corrosión LPR", "—", "mpy", "Sin lecturas EC-Dose", "#94a3b8"),
            ("Dosis Hoy (CH1/CH2/CH3)", "—", "mL", "Sin datos recibidos aún", "#94a3b8"),
        ]
        cards_html_empty_hd = "".join(
            f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
            f'border-radius:12px; padding:14px 14px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
            f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px; line-height:1.25;">{lbl}</div>'
            f'<div style="color:#94a3b8; font-size:1.38rem; font-weight:800; line-height:1.15; white-space:nowrap;">'
            f'{val} <span style="font-size:0.82rem; font-weight:600; color:#94a3b8;">{unit}</span></div>'
            f'<div style="color:#64748b; font-size:0.75rem; font-weight:600; margin-top:6px; line-height:1.25;">{sub}</div>'
            f'</div>'
            for lbl, val, unit, sub, col in empty_hd
        )
        st.markdown(
            f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(175px, 1fr)); '
            f'gap:12px; margin:8px 0 14px 0;">{cards_html_empty_hd}</div>',
            unsafe_allow_html=True,
        )
        st.info(f"Sin datos recibidos aún para **{sis_sel['nombre']}**. Cuando sus nodos envíen tramas aparecerán aquí en vivo, o activa **Modo Simulación** para previsualizar.")
        return

    ult = df.iloc[-1]
    ph_v = float(ult["ph"]) if pd.notna(ult["ph"]) else 7.0
    orp_v = float(ult["orp_mv"]) if pd.notna(ult["orp_mv"]) else 0.0
    ec_v = float(ult["ec_us_cm"]) if pd.notna(ult["ec_us_cm"]) else 0.0
    tds_v = float(ult["tds_ppm"]) if pd.notna(ult["tds_ppm"]) else ec_v * 0.65
    lsi_v = float(ult["lsi"]) if pd.notna(ult["lsi"]) else 0.0
    corr_v = float(ult["corr_mpy"]) if pd.notna(ult["corr_mpy"]) else 0.0
    pit_v = int(ult["pitting_index"]) if pd.notna(ult["pitting_index"]) else 0
    health_v = int(ult["probe_health"]) if pd.notna(ult["probe_health"]) else 100
    ch1_v = int(ult["dose_ch1_ml"]) if pd.notna(ult["dose_ch1_ml"]) else 0
    ch2_v = int(ult["dose_ch2_ml"]) if pd.notna(ult["dose_ch2_ml"]) else 0
    ch3_v = int(ult["dose_ch3_ml"]) if pd.notna(ult["dose_ch3_ml"]) else 0

    modo_ctrl = str(ult.get("modo_control") or "AUTO_HYDRO")
    salidas_act = str(ult.get("salidas_activas") or "NINGUNO")
    tanks_str = str(ult.get("tanks_ok") or "1/1/1")
    flow_ok = bool(ult["flow_ok"]) if pd.notna(ult["flow_ok"]) else True

    # 5 Tarjetas KPI responsivas (sin truncamiento "..." en ningún ancho de pantalla)
    lsi_lbl = "Corrosiva" if lsi_v < -0.5 else ("Incrustante" if lsi_v > 0.5 else "Equilibrada")
    lsi_col = "#dc2626" if lsi_v < -0.5 else ("#d97706" if lsi_v > 0.5 else "#16a34a")
    orp_col = "#d97706" if orp_v < p_cfg["orp_min"] else "#16a34a"
    ec_col = "#dc2626" if ec_v > p_cfg["ec_lim"] else "#0284c7"
    corr_col = "#dc2626" if corr_v >= 2.0 else "#0284c7"
    mode_col = "#dc2626" if modo_ctrl == "FAIL_SAFE" else "#0284c7"

    kpi_cards_hd = [
        ("pH / LSI", f"{ph_v:.2f}", "pH", f"LSI {lsi_v:+.2f} ({lsi_lbl})", lsi_col),
        ("ORP (Biofilm/Algas)", f"{orp_v:.0f}", "mV", f"Mínimo: {p_cfg['orp_min']:.0f} mV", orp_col),
        ("Conductividad / TDS", f"{ec_v:,.0f}", "µS/cm", f"TDS: {tds_v:,.0f} ppm", ec_col),
        ("Corrosión LPR", f"{corr_v:.2f}", "mpy", f"Picadura (Pitting): {pit_v}", corr_col),
        ("Dosis Hoy (CH1/CH2/CH3)", f"{ch1_v}/{ch2_v}/{ch3_v}", "mL", f"Modo: {modo_ctrl}", mode_col),
    ]
    cards_html_hd = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:14px 14px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px; line-height:1.25;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.38rem; font-weight:800; line-height:1.15; white-space:nowrap;">'
        f'{val} <span style="font-size:0.82rem; font-weight:600; color:#475569;">{unit}</span></div>'
        f'<div style="color:#059669; font-size:0.75rem; font-weight:600; margin-top:6px; line-height:1.25;">{sub}</div>'
        f'</div>'
        for lbl, val, unit, sub, col in kpi_cards_hd
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(175px, 1fr)); '
        f'gap:12px; margin:8px 0 14px 0;">{cards_html_hd}</div>',
        unsafe_allow_html=True,
    )

    # Gráfica 1: LSI vs LPR
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        fig1 = make_subplots(specs=[[{"secondary_y": True}]])
        fig1.add_trace(
            go.Scatter(x=df["ts_min"], y=df["lsi"], name="Índice Langelier (LSI)", line=dict(color="#0284c7", width=2.4)),
            secondary_y=False,
        )
        fig1.add_trace(
            go.Scatter(x=df["ts_min"], y=df["corr_mpy"], name="Corrosión Física LPR (mpy)", line=dict(color="#dc2626", width=2.2)),
            secondary_y=True,
        )
        fig1.add_hline(y=-0.5, line_dash="dash", line_color="#dc2626", annotation_text="LSI -0.5 (Corrosión)", secondary_y=False)
        fig1.add_hline(y=0.5, line_dash="dash", line_color="#d97706", annotation_text="LSI +0.5 (Incrustación)", secondary_y=False)
        fig1.add_hline(y=2.0, line_dash="dot", line_color="#991b1b", annotation_text="Límite LPR 2.0 mpy", secondary_y=True)
        fig1.update_layout(
            title=dict(text=f"Equilibrio Químico (LSI) vs Corrosión Real (LPR) — {sis_sel['nombre']}", font=dict(color="#0f294a", size=15)),
            plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
            font=dict(color="#334155"), legend=dict(orientation="h", y=1.12),
            height=350, margin=dict(l=50, r=50, t=65, b=35),
        )
        fig1.update_xaxes(gridcolor="#e2e8f0")
        fig1.update_yaxes(title_text="LSI", gridcolor="#e2e8f0", secondary_y=False)
        fig1.update_yaxes(title_text="Corrosión (mpy)", showgrid=False, secondary_y=True)
        st.plotly_chart(fig1, use_container_width=True)

    # Gráficas 2 y 3: ORP/pH y Conductividad/Purga
    cg1, cg2 = st.columns(2)
    with cg1:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            fig2 = make_subplots(specs=[[{"secondary_y": True}]])
            fig2.add_trace(go.Scatter(x=df["ts_min"], y=df["orp_mv"], name="ORP (mV)", line=dict(color="#16a34a", width=2.2)), secondary_y=False)
            fig2.add_trace(go.Scatter(x=df["ts_min"], y=df["ph"], name="pH", line=dict(color="#4f46e5", width=2.0)), secondary_y=True)
            fig2.add_hline(y=p_cfg["orp_min"], line_dash="dash", line_color="#d97706", annotation_text="Riesgo Biofilm", secondary_y=False)
            fig2.update_layout(
                title=dict(text="Control Microbiológico (ORP) y pH", font=dict(color="#0f294a", size=14)),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                font=dict(color="#334155"), legend=dict(orientation="h", y=1.14),
                height=300, margin=dict(l=45, r=45, t=60, b=35),
            )
            fig2.update_xaxes(gridcolor="#e2e8f0")
            fig2.update_yaxes(title_text="ORP (mV)", gridcolor="#e2e8f0", secondary_y=False)
            fig2.update_yaxes(title_text="pH", showgrid=False, secondary_y=True)
            st.plotly_chart(fig2, use_container_width=True)

    with cg2:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            fig3 = go.Figure()
            fig3.add_trace(go.Scatter(x=df["ts_min"], y=df["ec_us_cm"], name="Conductividad (µS/cm)", line=dict(color="#0ea5e9", width=2.3), fill="tozeroy", fillcolor="rgba(14, 165, 233, 0.10)"))
            fig3.add_hline(y=p_cfg["ec_lim"], line_dash="dash", line_color="#dc2626", annotation_text=f"Purga ({p_cfg['ec_lim']:.0f} µS/cm)")
            fig3.update_layout(
                title=dict(text="Conductividad y Umbral de Purga", font=dict(color="#0f294a", size=14)),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                font=dict(color="#334155"), height=300,
                yaxis=dict(title="µS/cm", gridcolor="#e2e8f0"),
                xaxis=dict(gridcolor="#e2e8f0"),
                margin=dict(l=45, r=20, t=55, b=35),
            )
            st.plotly_chart(fig3, use_container_width=True)

    # Tabla de Canales de Dosificación y Enclavamientos Fail-Safe (respeta canales configurados en EC-Dose)
    dcfg = sis_sel.get("dose_config") or {}
    t_parts = tanks_str.split("/") if "/" in tanks_str else ["1", "1", "1"]
    t_ok = [p.strip() == "1" for p in t_parts] if len(t_parts) == 3 else [True, True, True]
    canales_def = [
        ("CH1", dcfg.get("ch1_activo", True), dcfg.get("ch1_funcion") or p_cfg["ch1"], ch1_v, t_ok[0]),
        ("CH2", dcfg.get("ch2_activo", True), dcfg.get("ch2_funcion") or p_cfg["ch2"], ch2_v, t_ok[1]),
        ("CH3", dcfg.get("ch3_activo", True), dcfg.get("ch3_funcion") or p_cfg["ch3"], ch3_v, t_ok[2]),
    ]
    filas_canales = []
    for tag_c, activo_c, func_c, dosis_c, tank_c in canales_def:
        if not activo_c:
            filas_canales.append({
                "Canal": f"{tag_c} — {func_c}",
                "Estado": "⚫ Deshabilitado",
                "Dosis Hoy (mL)": "—",
                "Tanque 100 L": "No asignado",
            })
        else:
            filas_canales.append({
                "Canal": f"{tag_c} — {func_c}",
                "Estado": "🟢 ACTIVO" if tag_c in salidas_act else "⚪ Reposo",
                "Dosis Hoy (mL)": dosis_c,
                "Tanque 100 L": "🟢 OK" if tank_c else "🔴 Nivel Bajo",
            })
    df_canales = pd.DataFrame(filas_canales)
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**⚙️ Salidas y Seguridad Fail-Safe — {sis_sel['nombre']}**")
        st.dataframe(df_canales, use_container_width=True, hide_index=True)
        s1, s2, s3, s4 = st.columns(4)
        s1.caption(f"💧 **Flow Switch:** {'🟢 Flujo OK' if flow_ok else '🔴 Sin Flujo'}")
        s2.caption(f"🧪 **Salud Sonda pH:** {'🟢' if health_v >= 70 else '🔴'} {health_v}%")
        s3.caption(f"🔗 **Nodos:** `{sis_sel['hydro_id'] or '—'}` → `{sis_sel['dose_id'] or '—'}`")
        s4.caption(f"⚡ **Fuente 24 V DC:** `{float(ult['vin_24v']) if pd.notna(ult['vin_24v']) else 24.0:.2f} V`")
