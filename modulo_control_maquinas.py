"""
Energy & Control — Módulo Streamlit de Control de Máquinas y Gestión de Activos
Archivo: modulo_control_maquinas.py

Incluye los 5 bloques gerenciales:
  1. Estado Operativo de Flota (con detección automática por ticket crítico / baliza IoT y cambio en 1 clic).
  2. Criticidad de Activos (ABC: A Crítica, B Importante, C Auxiliar).
  3. Ficha Técnica y Garantía (Marca, Modelo, Serie, Año, Potencia, Proveedor, Compra y Garantía).
  4. Calibraciones e Inspecciones Legales (vencimientos con semáforo < 30 días / vencida).
  5. Salud Económica: Reparar vs. Reemplazar (Costo anual real vs. Valor de Reposición y Vida Útil).
"""

from __future__ import annotations

import re
import urllib.parse
from datetime import date, datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


ESTADO_META = {
    "Operando":           ("🟢 Operando", "#059669"),
    "Con observación":    ("🟡 Con observación", "#d97706"),
    "En mantenimiento":   ("🔧 En mantenimiento", "#0284c7"),
    "Detenida por falla": ("🔴 Detenida por falla", "#dc2626"),
    "Fuera de servicio":  ("⚪ Fuera de servicio", "#64748b"),
}

CRIT_META = {
    "A": ("🔴 A — Crítica", "#dc2626"),
    "B": ("🟡 B — Importante", "#d97706"),
    "C": ("🟢 C — Auxiliar", "#059669"),
}


def _norm(s: str) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _estado_fecha_vencimiento(fecha_str: str, hoy: date) -> tuple[str, int | None]:
    s = str(fecha_str or "").strip()[:10]
    if not s:
        return "⚪ Sin fecha", None
    try:
        dt = datetime.strptime(s, "%Y-%m-%d").date()
        dias = (dt - hoy).days
        if dias < 0:
            return f"🔴 Vencida ({abs(dias)}d)", dias
        if dias <= 30:
            return f"🟡 Por vencer ({dias}d)", dias
        return f"🟢 Vigente ({dias}d)", dias
    except Exception:
        return "⚪ Fecha inválida", None


def _fmt_money(val: float, sim: str) -> str:
    return f"{sim}{float(val or 0.0):,.2f}"


def render_control_maquinas_tab(
    db_module,
    logic_module,
    charts_module=None,
    is_admin: bool = False,
    is_superadmin: bool = False,
    can_edit: bool = False,
    user: dict | None = None,
    sede_activa: str = "Todas las Sedes",
    multi_sede_activo: bool = False,
    show_qr_hv: bool = True,
    w_perm: dict | None = None,
) -> None:
    st.subheader("🏭 Control de Máquinas y Gestión de Activos")
    wp = w_perm or {}
    ver_cm_kpis = wp.get("cm_kpis_graficas", True)
    ver_cm_flota = wp.get("cm_flota_tabla", True)
    ver_cm_salud = wp.get("cm_salud_economica", True)
    ver_cm_exp_tec = wp.get("cm_expediente", True)
    ver_cm_qr = bool(show_qr_hv and wp.get("auto_qr", True))
    ver_cm_export = wp.get("cm_exportar", True) and wp.get("_allow_export_global", True)
    if not any([ver_cm_kpis, ver_cm_flota, ver_cm_salud, ver_cm_exp_tec, ver_cm_qr]):
        st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")
        return

    if st.session_state.get("cm_feedback_msg"):
        st.success(st.session_state.pop("cm_feedback_msg"))
    if st.session_state.get("cm_error_msg"):
        st.error(st.session_state.pop("cm_error_msg"))

    hoy = date.today()
    cfg = db_module.get_config()
    matriz = db_module.get_matriz_solicitudes()
    anios_disp = db_module.get_anios_disponibles(matriz)
    _, sede_por_area = db_module.get_sedes_config(cfg)
    base_areas = (
        db_module.get_areas_de_sede(sede_activa, cfg)
        if multi_sede_activo else
        list((cfg.get("equiposPorArea") or {}).keys())
    )

    cur_y = str(hoy.year)
    idx_y = anios_disp.index(cur_y) if cur_y in anios_disp else max(0, len(anios_disp) - 1)

    # =========================================================================
    # 1. FILTROS SUPERIORES
    # =========================================================================
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        f1, f2, f3, f4, f5 = st.columns([0.8, 1.2, 0.9, 1.15, 1.35])
        sel_anio = f1.selectbox("Año", anios_disp, index=idx_y, key="cm_anio")
        sel_area = f2.selectbox("Área", ["Todas"] + base_areas, key="cm_area")
        sel_crit = f3.selectbox("Criticidad", ["Todas", "A", "B", "C"], key="cm_crit")
        sel_est = f4.selectbox("Estado", ["Todos"] + db_module.ESTADOS_MAQUINA, key="cm_est")
        q_busq = f5.text_input("Buscar máquina / código", placeholder="Ej. Caldera, BOM-01...", key="cm_busq").strip().lower()

    # =========================================================================
    # 2. CARGA CONSOLIDADA DE TODOS LOS DATOS DEL PORTAL
    # =========================================================================
    fichas_map = db_module.get_all_equipos_fichas()
    tkts_abiertos = db_module.get_tickets("Abierto")
    fallas_all = [f for f in db_module.get_historial_fallas() if str(f.get("anio")) == str(sel_anio)]
    plan_anio = db_module.get_plan_items(sel_anio)
    chks_all = db_module.get_checklist_ejecuciones(limite=300)
    balizas_all = db_module.get_balizas_config(solo_activas=True)
    tel_map = db_module.get_ultima_telemetria_por_balizas()

    res_costos = db_module.calcular_resumen_costos(sel_anio, mes="Todos", area="Todas")
    sim = res_costos["presupuesto"]["simbolo"]
    mon = res_costos["presupuesto"]["moneda"]
    libro_costos = res_costos["libro"]

    # Pre-agrupar costos por equipo normalizado
    costo_por_eq: dict[str, float] = {}
    for row_c in libro_costos:
        k_eq = _norm(row_c.get("Equipo", ""))
        if k_eq:
            costo_por_eq[k_eq] = round(costo_por_eq.get(k_eq, 0.0) + float(row_c.get("Monto") or 0.0), 2)

    # Horas operativas exactas por área (Régimen de turnos − feriados + horas extras)
    ht_anio_default = logic_module.calcular_horas_totales("Todos", sel_anio, cfg=cfg)
    ht_por_area_cache: dict[str, float] = {}

    flota = []
    cal_vencidas_tot = 0
    cal_por_vencer_tot = 0
    gar_por_vencer_tot = 0

    areas_permitidas = set(base_areas)
    for area_nom, eqs_list in (cfg.get("equiposPorArea") or {}).items():
        if multi_sede_activo and area_nom not in areas_permitidas:
            continue
        for eq in eqs_list:
            eq_nom = (eq.get("nombre") or "").strip()
            eq_cod = (eq.get("codigo") or "").strip()
            eq_sala = (eq.get("sala") or "").strip()
            if not eq_nom:
                continue

            ekey = db_module.make_equipo_ficha_key(area_nom, eq_nom, eq_cod)
            ficha = fichas_map.get(ekey) or {}

            estado_manual = ficha.get("estado_operativo") or "Operando"
            crit = ficha.get("criticidad") or "B"

            # Detección automática de tickets abiertos / baliza IoT en ALARMA
            eq_nom_n = _norm(eq_nom)
            eq_cod_n = _norm(eq_cod)

            def _match_rec(rec):
                rc = _norm(rec.get("codigo_equipo", ""))
                rn = _norm(rec.get("equipo", ""))
                return (eq_cod_n and rc == eq_cod_n) or (eq_nom_n and rn == eq_nom_n)

            tkts_eq_ab = [t for t in tkts_abiertos if _match_rec(t)]
            tiene_tkt_crit = any((t.get("prioridad") or "") == "Crítica" for t in tkts_eq_ab)
            tiene_tkt_ab = len(tkts_eq_ab) > 0

            blz_eq = next((b for b in balizas_all if _match_rec(b)), None)
            tel_eq = tel_map.get(str(blz_eq["baliza_id"]).strip().upper()) if blz_eq else None
            iot_alarma = bool(tel_eq and tel_eq.get("estado") == "ALARMA")

            # Estado efectivo: respeta Fuera de servicio / En mantenimiento / Detenida manual,
            # pero eleva automáticamente si hay alarma IoT o ticket Crítico abierto
            estado_ef = estado_manual
            origen_est = "Manual"
            if estado_manual != "Fuera de servicio":
                if iot_alarma or tiene_tkt_crit:
                    estado_ef = "Detenida por falla"
                    origen_est = "Auto (Alarma IoT / OT Crítica)"
                elif estado_manual == "Operando" and tiene_tkt_ab:
                    estado_ef = "Con observación"
                    origen_est = f"Auto ({len(tkts_eq_ab)} OT abierta)"

            # Fallas y Confiabilidad individual
            fallas_eq = [f for f in fallas_all if _match_rec(f)]
            n_av = sum(int(f.get("averias") or 1) for f in fallas_eq)
            hrs_par = round(sum(float(f.get("tiempo") or 0.0) for f in fallas_eq), 2)
            mttr_eq = round(hrs_par / n_av, 2) if n_av > 0 else 0.0
            if area_nom not in ht_por_area_cache:
                ht_por_area_cache[area_nom] = float(logic_module.calcular_horas_totales("Todos", sel_anio, area=area_nom, cfg=cfg) or ht_anio_default)
            ht_area_eq = ht_por_area_cache[area_nom]
            mtbf_eq = round(ht_area_eq / n_av, 1) if n_av > 0 else float(ht_area_eq)
            disp_eq = round(max(0.0, ((ht_area_eq - hrs_par) / ht_area_eq) * 100.0), 2) if ht_area_eq > 0 else 100.0

            # Costo anual y Salud Económica (Reparar vs. Reemplazar)
            costo_anual_eq = float(costo_por_eq.get(eq_nom_n, 0.0))
            val_rep = float(ficha.get("valor_reposicion") or 0.0)
            vida_util = int(ficha.get("vida_util_anios") or 10)
            pct_rep = round((costo_anual_eq / val_rep) * 100.0, 1) if val_rep > 0 else None

            anio_fab_s = str(ficha.get("anio_fabricacion") or "").strip()
            edad_anios = None
            if anio_fab_s.isdigit() and 1950 <= int(anio_fab_s) <= hoy.year:
                edad_anios = hoy.year - int(anio_fab_s)

            if pct_rep is None:
                salud_econ = "⚪ Sin valor rep."
            elif pct_rep >= 50.0 or (edad_anios is not None and edad_anios >= vida_util and pct_rep >= 30.0):
                salud_econ = "🔴 Evaluar Reemplazo"
            elif pct_rep >= 25.0:
                salud_econ = "🟡 Evaluar Overhaul"
            else:
                salud_econ = "🟢 Mantener"

            # Calibraciones e Inspecciones Legales
            cals = ficha.get("calibraciones") or []
            c_venc = 0
            c_prox = 0
            for cal in cals:
                _, d_rem = _estado_fecha_vencimiento(cal.get("vencimiento", ""), hoy)
                if d_rem is not None:
                    if d_rem < 0:
                        c_venc += 1
                    elif d_rem <= 30:
                        c_prox += 1
            cal_vencidas_tot += c_venc
            cal_por_vencer_tot += c_prox

            if c_venc > 0:
                cal_lbl = f"🔴 {c_venc} vencida(s)"
            elif c_prox > 0:
                cal_lbl = f"🟡 {c_prox} por vencer"
            elif cals:
                cal_lbl = f"🟢 {len(cals)} al día"
            else:
                cal_lbl = "⚪ Sin cargar"

            # Garantía
            gar_lbl, d_gar = _estado_fecha_vencimiento(ficha.get("fecha_garantia", ""), hoy)
            if d_gar is not None and 0 <= d_gar <= 60:
                gar_por_vencer_tot += 1

            # Próximo PM y último checklist
            pms_eq_pend = [
                it for it in plan_anio
                if _match_rec(it) and it.get("estado") != "Ejecutado"
            ]
            pms_eq_pend.sort(key=lambda x: (x.get("fecha_programada") or "9999-99-99", db_module.mes_a_numero(x.get("mes", "Dic"))))
            prox_pm_lbl = "-"
            if pms_eq_pend:
                p0 = pms_eq_pend[0]
                f_p0 = db_module.formatear_fecha_corta_es(p0.get("fecha_programada", "")) or f"{p0.get('mes','')} {p0.get('anio','')}"
                prox_pm_lbl = f"{f_p0} ({p0.get('tipo_pm', 'PM')})"

            chk_last = next((ck for ck in chks_all if _match_rec(ck)), None)

            flota.append({
                "equipo_key": ekey,
                "area": area_nom,
                "sala": eq_sala,
                "equipo": eq_nom,
                "codigo_equipo": eq_cod,
                "estado_manual": estado_manual,
                "estado": estado_ef,
                "estado_lbl": ESTADO_META.get(estado_ef, ("🟢 Operando", "#059669"))[0],
                "origen_estado": origen_est,
                "criticidad": crit,
                "crit_lbl": CRIT_META.get(crit, ("🟡 B — Importante", "#d97706"))[0],
                "marca": ficha.get("marca", ""),
                "modelo": ficha.get("modelo", ""),
                "num_serie": ficha.get("num_serie", ""),
                "anio_fabricacion": anio_fab_s,
                "edad_anios": edad_anios,
                "potencia": ficha.get("potencia", ""),
                "proveedor": ficha.get("proveedor", ""),
                "fecha_compra": ficha.get("fecha_compra", ""),
                "fecha_garantia": ficha.get("fecha_garantia", ""),
                "garantia_lbl": gar_lbl,
                "valor_reposicion": val_rep,
                "vida_util_anios": vida_util,
                "costo_anual": costo_anual_eq,
                "pct_reposicion": pct_rep,
                "salud_economica": salud_econ,
                "averias": n_av,
                "horas_parada": hrs_par,
                "mttr": mttr_eq,
                "mtbf": mtbf_eq,
                "disponibilidad": disp_eq,
                "ots_abiertas": len(tkts_eq_ab),
                "calibraciones": cals,
                "cal_lbl": cal_lbl,
                "cal_vencidas": c_venc,
                "cal_por_vencer": c_prox,
                "prox_pm": prox_pm_lbl,
                "ultimo_chk": chk_last,
                "baliza": blz_eq,
                "telemetria": tel_eq,
                "notas": ficha.get("notas", ""),
                "sede": sede_por_area.get(area_nom, "Sede Principal"),
                "subcomponentes": ficha.get("subcomponentes") or [],
                "unidad_uso": ficha.get("unidad_uso") or "hrs",
                "lectura_uso_actual": float(ficha.get("lectura_uso_actual") or 0.0),
                "intervalo_pm_uso": float(ficha.get("intervalo_pm_uso") or 250.0),
                "ultima_lectura_pm_uso": float(ficha.get("ultima_lectura_pm_uso") or 0.0),
            })

    # Aplicar filtros
    flota_filt = []
    for m in flota:
        if sel_area != "Todas" and m["area"] != sel_area:
            continue
        if sel_crit != "Todas" and m["criticidad"] != sel_crit:
            continue
        if sel_est != "Todos" and m["estado"] != sel_est:
            continue
        if q_busq:
            blob = f"{m['equipo']} {m['codigo_equipo']} {m['area']} {m['sala']} {m['marca']} {m['modelo']}".lower()
            if q_busq not in blob:
                continue
        flota_filt.append(m)

    if ver_cm_kpis:
        # =========================================================================
        # 3. TARJETAS KPI SUPERIORES
        # =========================================================================
        n_tot = len(flota_filt)
        n_op = sum(1 for m in flota_filt if m["estado"] == "Operando")
        n_det = sum(1 for m in flota_filt if m["estado"] == "Detenida por falla")
        n_mant = sum(1 for m in flota_filt if m["estado"] == "En mantenimiento")
        pct_op = round((n_op / n_tot) * 100.0, 1) if n_tot > 0 else 100.0

        n_a = sum(1 for m in flota_filt if m["criticidad"] == "A")
        n_b = sum(1 for m in flota_filt if m["criticidad"] == "B")
        n_c = sum(1 for m in flota_filt if m["criticidad"] == "C")

        n_reemp = sum(1 for m in flota_filt if m["salud_economica"] == "🔴 Evaluar Reemplazo")
        n_overh = sum(1 for m in flota_filt if m["salud_economica"] == "🟡 Evaluar Overhaul")

        kpi_cards = [
            (
                "🏭 Activos en Flota",
                f"{n_tot}",
                f"A: {n_a} • B: {n_b} • C: {n_c}",
                "#0f294a",
            ),
            (
                "🟢 Disponibilidad de Flota",
                f"{pct_op:.1f}%",
                f"{n_op} operando • {n_det} en falla • {n_mant} en mant.",
                "#dc2626" if n_det > 0 else "#059669",
            ),
            (
                "📏 Calibraciones / Inspecciones",
                f"{cal_vencidas_tot} venc.",
                f"{cal_por_vencer_tot} por vencer (<30d) • {gar_por_vencer_tot} gar. (<60d)",
                "#dc2626" if cal_vencidas_tot > 0 else ("#d97706" if cal_por_vencer_tot > 0 else "#059669"),
            ),
            (
                "💸 Salud Económica (Rep. vs Reemp.)",
                f"{n_reemp} crít.",
                f"{n_overh} evaluar overhaul • Año {sel_anio}",
                "#dc2626" if n_reemp > 0 else ("#d97706" if n_overh > 0 else "#0284c7"),
            ),
        ]
        cards_html = "".join(
            f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
            f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
            f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px;">{lbl}</div>'
            f'<div style="color:#0f172a; font-size:1.42rem; font-weight:800; line-height:1.15; white-space:nowrap;">{val}</div>'
            f'<div style="color:{col}; font-size:0.76rem; font-weight:600; margin-top:6px;">{sub}</div>'
            f'</div>'
            for lbl, val, sub, col in kpi_cards
        )
        st.markdown(
            f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); '
            f'gap:12px; margin:6px 0 14px 0;">{cards_html}</div>',
            unsafe_allow_html=True,
        )

        if cal_vencidas_tot > 0 or cal_por_vencer_tot > 0:
            st.warning(
                f"⚠️ **Alerta Legal / Calibraciones:** hay **{cal_vencidas_tot} calibración(es)/inspección(es) vencida(s)** "
                f"y **{cal_por_vencer_tot} por vencer en los próximos 30 días**."
            )

        # =========================================================================
        # 4. BLOQUE 1 & 2: GRÁFICAS DE ESTADO DE FLOTA Y CRITICIDAD ABC
        # =========================================================================
        c_g1, c_g2 = st.columns([1.0, 1.2])

        with c_g1:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown(
                    '<div style="text-align:center; font-weight:800; color:#0f294a; font-size:15px; margin:2px 0 4px 0;">'
                    'Estado Operativo de Flota (En Vivo)</div>',
                    unsafe_allow_html=True,
                )
                if flota_filt:
                    est_counts = {e: sum(1 for m in flota_filt if m["estado"] == e) for e in db_module.ESTADOS_MAQUINA}
                    raw_labels_e = list(db_module.ESTADOS_MAQUINA)
                    vals_e = [est_counts[k] for k in raw_labels_e]
                    labels_e = [f"{k} ({v})" for k, v in zip(raw_labels_e, vals_e)]
                    cols_e = [ESTADO_META[k][1] for k in raw_labels_e]
                    activos_slices = sum(1 for v in vals_e if v > 0)
                    text_slices = [
                        f"<b>{v}</b><br>{(v / n_tot * 100.0):.0f}%" if (v > 0 and n_tot > 0 and (v / n_tot * 100.0) >= 6.0) else ""
                        for v in vals_e
                    ]
                    fig_est = go.Figure(data=[go.Pie(
                        labels=labels_e,
                        values=vals_e,
                        hole=0.60,
                        sort=False,
                        marker=dict(
                            colors=cols_e,
                            line=dict(color="#ffffff", width=2 if activos_slices > 1 else 0),
                        ),
                        text=text_slices,
                        textinfo="text",
                        textposition="inside",
                        insidetextorientation="horizontal",
                        textfont=dict(color="#ffffff", size=11),
                        hovertemplate="<b>%{label}</b><br>Equipos: %{value} (%{percent})<extra></extra>",
                    )])
                    fig_est.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)",
                        height=315,
                        margin=dict(l=14, r=14, t=18, b=72),
                        legend=dict(
                            orientation="h",
                            yanchor="top",
                            y=-0.04,
                            xanchor="center",
                            x=0.5,
                            font=dict(size=10.5),
                            traceorder="normal",
                        ),
                        annotations=[dict(
                            text=f"<b>{n_tot}</b><br><span style='font-size:11px;color:#64748b;'>Equipos</span>",
                            x=0.5, y=0.5, showarrow=False, font=dict(size=15, color="#0f294a"),
                        )],
                    )
                    st.plotly_chart(fig_est, use_container_width=True)
                else:
                    st.info("Sin máquinas para los filtros seleccionados.")

        with c_g2:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown(
                    '<div style="text-align:center; font-weight:800; color:#0f294a; font-size:15px; margin:2px 0 4px 0;">'
                    'Criticidad de Activos (ABC) por Área</div>',
                    unsafe_allow_html=True,
                )
                if flota_filt:
                    areas_vis = sorted(list({m["area"] for m in flota_filt}))
                    totales_area = [sum(1 for m in flota_filt if m["area"] == a) for a in areas_vis]
                    max_eq_area = max(totales_area) if totales_area else 1

                    # Escala entera limpia (5 a 7 marcas en el eje Y para evitar solapamiento)
                    if max_eq_area <= 8:
                        y_dtick = 1
                    elif max_eq_area <= 16:
                        y_dtick = 2
                    elif max_eq_area <= 35:
                        y_dtick = 5
                    elif max_eq_area <= 75:
                        y_dtick = 10
                    elif max_eq_area <= 150:
                        y_dtick = 20
                    else:
                        y_dtick = max(25, int(round(max_eq_area / 6.0 / 10.0) * 10))
                    y_max_lim = max(5, int(((max_eq_area // y_dtick) + 1) * y_dtick + max(1, y_dtick * 0.25)))

                    fig_abc = go.Figure()
                    for crit_k, crit_col, crit_name in [
                        ("A", "#dc2626", "A — Crítica"),
                        ("B", "#f59e0b", "B — Importante"),
                        ("C", "#10b981", "C — Auxiliar"),
                    ]:
                        fig_abc.add_trace(go.Bar(
                            name=crit_name,
                            x=areas_vis,
                            y=[sum(1 for m in flota_filt if m["area"] == a and m["criticidad"] == crit_k) for a in areas_vis],
                            marker=dict(color=crit_col, line=dict(color="#ffffff", width=0.6)),
                        ))
                    fig_abc.add_trace(go.Scatter(
                        x=areas_vis,
                        y=totales_area,
                        mode="text",
                        text=[f"<b>{t}</b>" if t > 0 else "" for t in totales_area],
                        textposition="top center",
                        textfont=dict(color="#0f294a", size=11),
                        cliponaxis=False,
                        showlegend=False,
                        hoverinfo="skip",
                    ))
                    fig_abc.update_layout(
                        barmode="stack",
                        bargap=0.26,
                        barcornerradius=6,
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="#f8fafc",
                        height=315,
                        margin=dict(l=46, r=16, t=38, b=36),
                        xaxis=dict(showgrid=False, tickfont=dict(color="#0f294a", size=10.5)),
                        yaxis=dict(
                            title=dict(text="Equipos", font=dict(color="#475569", size=11.5)),
                            showgrid=True,
                            gridcolor="#e2e8f0",
                            zeroline=True,
                            zerolinecolor="#cbd5e1",
                            range=[0, y_max_lim],
                            dtick=y_dtick,
                            tickformat="d",
                            tickfont=dict(color="#475569", size=11),
                        ),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5, font=dict(size=11)),
                    )
                    st.plotly_chart(fig_abc, use_container_width=True)
                else:
                    st.info("Sin datos de criticidad para graficar.")


    if ver_cm_flota:
        # =========================================================================
        # 5. TABLA MAESTRA DE FLOTA + CAMBIO RÁPIDO DE ESTADO (1 CLIC)
        # =========================================================================
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            vh1, vh2 = st.columns([2.0, 1.3], vertical_alignment="center")
            vh1.markdown(f"**📋 Estado Operativo, Criticidad y Árbol de Flota ({len(flota_filt)} equipos)**")
            vista_flota = vh2.radio(
                "Modo de visualización",
                ["📋 Tabla de Flota", "🌳 Árbol de Equipos"],
                horizontal=True,
                label_visibility="collapsed",
                key="cm_vista_flota",
            )
            if flota_filt and vista_flota == "🌳 Árbol de Equipos":
                st.caption(
                    "Navegación jerárquica **Sede → Área → Sala → Máquina → Subcomponentes** con semáforo de estado en vivo."
                    if multi_sede_activo else
                    "Navegación jerárquica **Área → Sala → Máquina → Subcomponentes** con semáforo de estado en vivo."
                )
                # Agrupar por Sede -> Área -> Sala
                arbol: dict[str, dict[str, dict[str, list]]] = {}
                for m_item in flota_filt:
                    sd_k = m_item["sede"] if multi_sede_activo else "Planta"
                    ar_k = m_item["area"]
                    sl_k = m_item["sala"] or "Ubicación General"
                    arbol.setdefault(sd_k, {}).setdefault(ar_k, {}).setdefault(sl_k, []).append(m_item)

                for sd_k, areas_dict in arbol.items():
                    if multi_sede_activo:
                        st.markdown(f"#### 🏢 {sd_k}")
                    for ar_k, salas_dict in areas_dict.items():
                        eqs_en_a = [x for lst in salas_dict.values() for x in lst]
                        n_falla_a = sum(1 for x in eqs_en_a if x["estado"] == "Detenida por falla")
                        n_obs_a = sum(1 for x in eqs_en_a if x["estado"] in ("Con observación", "En mantenimiento"))
                        ico_a = "🔴" if n_falla_a > 0 else ("🟡" if n_obs_a > 0 else "🟢")
                        with st.expander(f"{ico_a} 📍 {ar_k} — {len(eqs_en_a)} máquina(s) ({n_falla_a} falla • {n_obs_a} atención)", expanded=(len(areas_dict) <= 2)):
                            for sl_k, eqs_s in salas_dict.items():
                                st.markdown(f"<div style='font-size:12.5px; font-weight:800; color:#0369a1; margin:6px 0 4px 4px;'>🚪 {sl_k} ({len(eqs_s)})</div>", unsafe_allow_html=True)
                                for m_it in eqs_s:
                                    uso_tag = f" • ⏱️ {m_it['lectura_uso_actual']:,.0f} {m_it['unidad_uso']}" if m_it["lectura_uso_actual"] > 0 else ""
                                    iot_tag = f" • 📡 {m_it['baliza']['baliza_id']}" if m_it.get("baliza") else ""
                                    tc1, tc2 = st.columns([4.4, 0.9], vertical_alignment="center")
                                    tc1.markdown(
                                        f"&nbsp;&nbsp;&nbsp;&nbsp;↳ **{m_it['equipo']}** `{m_it['codigo_equipo'] or 'S/C'}` — "
                                        f"{m_it['estado_lbl']} • {m_it['crit_lbl']}{uso_tag}{iot_tag}"
                                    )
                                    if tc2.button("🔎 Ficha", key=f"tree_go_{re.sub(r'[^a-zA-Z0-9_]', '_', m_it['equipo_key'])}", use_container_width=True):
                                        st.session_state["cm_exp_ekey"] = m_it["equipo_key"]
                                        st.rerun()
                                    subs_it = m_it.get("subcomponentes") or []
                                    if subs_it:
                                        for sub in subs_it:
                                            s_ico = "🔴" if sub.get("estado") == "Requiere cambio" else ("🟡" if sub.get("estado") == "Desgaste" else "🟢")
                                            cod_s = f" `{sub['codigo']}`" if sub.get("codigo") else ""
                                            st.markdown(
                                                f"<div style='margin-left:34px; font-size:12px; color:#475569;'>"
                                                f"🧩 {s_ico} <b>{sub.get('nombre','')}</b>{cod_s} ({sub.get('tipo','Mecánico')}) — <i>{sub.get('estado','Operando')}</i></div>",
                                                unsafe_allow_html=True,
                                            )
            elif flota_filt:
                df_flota = pd.DataFrame([
                    {
                        "Código": m["codigo_equipo"] or "-",
                        "Máquina": m["equipo"],
                        "Área": m["area"],
                        "Criticidad": m["crit_lbl"],
                        "Estado": m["estado_lbl"],
                        "Averías": m["averias"],
                        "Parada (h)": m["horas_parada"],
                        f"Costo {sel_anio} ({sim})": round(m["costo_anual"], 2),
                        "Reparar vs Reempl.": m["salud_economica"],
                        "Calibraciones": m["cal_lbl"],
                        "Próximo PM": m["prox_pm"],
                    }
                    for m in flota_filt
                ])
                st.dataframe(df_flota, use_container_width=True, hide_index=True)

                if ver_cm_export and charts_module is not None:
                    b_ex1, b_ex2 = st.columns([1.4, 2.2], vertical_alignment="center")
                    b_ex1.download_button(
                        f"📥 Exportar Control de Máquinas ({sel_anio}) a Excel (.xlsx)",
                        data=charts_module.build_excel_buffer(list(df_flota.columns), df_flota.values.tolist(), "Control_Maquinas"),
                        file_name=f"Control_Maquinas_{sel_anio}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        key="cm_dl_flota_xlsx",
                    )

                if can_edit:
                    with st.expander("⚡ Cambio Rápido de Estado Operativo (1 clic)", expanded=False):
                        rc1, rc2, rc3 = st.columns([2.0, 1.3, 0.9], vertical_alignment="bottom")
                        idx_map_r = {m["equipo_key"]: m for m in flota_filt}
                        sel_k_r = rc1.selectbox(
                            "Máquina",
                            list(idx_map_r.keys()),
                            format_func=lambda k: f"{idx_map_r[k]['equipo']} ({idx_map_r[k]['codigo_equipo'] or idx_map_r[k]['area']}) — {idx_map_r[k]['estado_lbl']}",
                            key="cm_quick_eq",
                        )
                        m_qr = idx_map_r[sel_k_r]
                        sel_new_est = rc2.selectbox(
                            "Nuevo Estado",
                            db_module.ESTADOS_MAQUINA,
                            index=db_module.ESTADOS_MAQUINA.index(m_qr["estado_manual"]) if m_qr["estado_manual"] in db_module.ESTADOS_MAQUINA else 0,
                            key="cm_quick_est",
                        )
                        if rc3.button("💾 Actualizar", type="primary", use_container_width=True, key="btn_cm_quick_est"):
                            ok_e, msg_e = db_module.update_estado_maquina_rapido(
                                m_qr["area"], m_qr["equipo"], m_qr["codigo_equipo"], sel_new_est, sala=m_qr["sala"]
                            )
                            if ok_e:
                                st.session_state["cm_feedback_msg"] = f"✅ {msg_e}"
                                st.rerun()
            else:
                st.info("No se encontraron máquinas con los filtros seleccionados.")


    if ver_cm_salud:
        # =========================================================================
        # 6. BLOQUE 5: SALUD ECONÓMICA (REPARAR VS. REEMPLAZAR)
        # =========================================================================
        con_valor = [m for m in flota_filt if m["valor_reposicion"] > 0]
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown(f"**💸 Salud Económica — Reparar vs. Reemplazar ({sel_anio})**")
            st.caption(
                "Compara el costo anual real de mantenimiento de cada máquina contra su **Valor de Reposición** "
                "(umbral de alerta amarilla en **25%** y roja de evaluación de reemplazo en **50%**)."
            )
            if con_valor:
                df_econ = pd.DataFrame([
                    {
                        "Máquina": m["equipo"],
                        "Área": m["area"],
                        f"Costo {sel_anio} ({sim})": m["costo_anual"],
                        f"Valor Reposición ({sim})": m["valor_reposicion"],
                        "% Reposición": m["pct_reposicion"] or 0.0,
                        "Edad / Vida Útil": f"{m['edad_anios']} / {m['vida_util_anios']} años" if m["edad_anios"] is not None else f"- / {m['vida_util_anios']} años",
                        "Recomendación": m["salud_economica"],
                    }
                    for m in sorted(con_valor, key=lambda x: -(x["pct_reposicion"] or 0.0))
                ])
                df_plot_e = df_econ.head(10).sort_values("% Reposición", ascending=True)
                bar_cols_e = [
                    "#dc2626" if v >= 50.0 else ("#f59e0b" if v >= 25.0 else "#0284c7")
                    for v in df_plot_e["% Reposición"]
                ]
                n_e_rows = len(df_plot_e)
                w_e_bar = 0.38 if n_e_rows == 1 else (0.50 if n_e_rows <= 3 else 0.65)
                fig_econ = go.Figure(go.Bar(
                    x=df_plot_e["% Reposición"],
                    y=df_plot_e["Máquina"],
                    orientation="h",
                    width=w_e_bar,
                    marker=dict(color=bar_cols_e, line=dict(color="rgba(15,41,74,0.2)", width=0.8)),
                    text=[f"  <b>{v:.1f}%</b>" for v in df_plot_e["% Reposición"]],
                    textposition="outside",
                    textfont=dict(size=11.5, color="#0f294a"),
                    cliponaxis=False,
                ))
                fig_econ.add_vline(x=50.0, line_dash="dash", line_color="#dc2626", annotation_text="Umbral Reemplazo (50%)")
                fig_econ.update_layout(
                    barcornerradius=8,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#f8fafc",
                    height=max(220, min(390, 100 + n_e_rows * 38)),
                    margin=dict(l=20, r=70, t=24, b=34),
                    xaxis=dict(range=[0, max(65.0, float(df_plot_e["% Reposición"].max()) * 1.24)], title="% del Valor de Reposición consumido en Mantenimiento", showgrid=True, gridcolor="#e2e8f0"),
                    yaxis=dict(title="", tickfont=dict(size=11.5, color="#1e293b")),
                )
                st.plotly_chart(fig_econ, use_container_width=True)
                st.dataframe(df_econ, use_container_width=True, hide_index=True)
            else:
                st.info(
                    "💡 Configura el **Valor de Reposición** en la ficha de cualquier máquina abajo para activar el análisis automático de **Reparar vs. Reemplazar**."
                )


    # =========================================================================
    # 7. EXPEDIENTE COMPLETO POR MÁQUINA (FICHA, ÁRBOL, HORÓMETROS, CALIB., CONFIAB., HOJA DE VIDA Y QR)
    # =========================================================================
    if not flota or not (ver_cm_exp_tec or ver_cm_qr):
        return

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**🔎 Expediente Técnico, Confiabilidad, Hoja de Vida y Código QR por Máquina**")

        flota_by_key = {m["equipo_key"]: m for m in flota}
        keys_opts = [m["equipo_key"] for m in (flota_filt if flota_filt else flota)]

        # Precarga automática al escanear un Código QR (?qr_modo=hoja_vida)
        hv_a_qr = st.session_state.pop("hv_area_qr", None)
        hv_e_qr = st.session_state.pop("hv_eq_qr", None)
        hv_c_qr = st.session_state.pop("hv_cod_qr", None)
        if hv_e_qr or hv_c_qr:
            match_qr = None
            if hv_c_qr:
                match_qr = next((m for m in flota if _norm(m["codigo_equipo"]) == _norm(hv_c_qr)), None)
            if match_qr is None and hv_e_qr:
                match_qr = next(
                    (m for m in flota if _norm(m["equipo"]) == _norm(hv_e_qr) and (not hv_a_qr or _norm(m["area"]) == _norm(hv_a_qr))),
                    None,
                )
            if match_qr is not None:
                if match_qr["equipo_key"] not in keys_opts:
                    keys_opts.insert(0, match_qr["equipo_key"])
                st.session_state["cm_exp_ekey"] = match_qr["equipo_key"]
                st.session_state["cm_qr_banner"] = (
                    f"📱 **Equipo cargado desde Código QR:** {match_qr['equipo']} (`{match_qr['codigo_equipo'] or 'S/C'}` — {match_qr['area']}). "
                    "Abre la pestaña **🏷️ Hoja de Vida y QR** para consultar su historial y documentos."
                )

        if st.session_state.get("cm_qr_banner"):
            st.info(st.session_state.pop("cm_qr_banner"))

        if st.session_state.get("cm_exp_ekey") not in keys_opts:
            st.session_state["cm_exp_ekey"] = keys_opts[0]

        sel_ekey = st.selectbox(
            "Seleccionar máquina para gestionar su expediente",
            keys_opts,
            format_func=lambda k: f"🏭 {flota_by_key[k]['equipo']} ({flota_by_key[k]['codigo_equipo'] or 'Sin cód.'}) — {flota_by_key[k]['area']} • {flota_by_key[k]['estado_lbl']}",
            key="cm_exp_ekey",
        )
        m_sel = flota_by_key[sel_ekey]
        slug_k = re.sub(r"[^a-zA-Z0-9_]", "_", sel_ekey)

        cm_tab_defs = []
        if ver_cm_exp_tec:
            cm_tab_defs.extend([
                ("ficha", "📋 Ficha"),
                ("subs", "🧩 Árbol"),
                ("uso", "⏱️ Horómetros"),
                ("cal", "📏 Calibraciones"),
                ("conf", "📊 Confiabilidad"),
            ])
        if ver_cm_qr:
            cm_tab_defs.append(("qr", "🏷️ Hoja de Vida y QR"))

        tabs_exp = st.tabs([lbl for _, lbl in cm_tab_defs])
        cm_tmap = {k: obj for (k, _), obj in zip(cm_tab_defs, tabs_exp)}
        tab_qr = cm_tmap.get("qr")

        if "ficha" in cm_tmap:
         with cm_tmap["ficha"]:
            c1, c2, c3, c4 = st.columns([1.1, 1.0, 1.2, 1.2])
            ed_est = c1.selectbox(
                "Estado Operativo",
                db_module.ESTADOS_MAQUINA,
                index=db_module.ESTADOS_MAQUINA.index(m_sel["estado_manual"]) if m_sel["estado_manual"] in db_module.ESTADOS_MAQUINA else 0,
                disabled=not can_edit,
                key=f"cm_f_est_{slug_k}",
            )
            ed_crit = c2.selectbox(
                "Criticidad (ABC)",
                db_module.CRITICIDADES_MAQUINA,
                index=db_module.CRITICIDADES_MAQUINA.index(m_sel["criticidad"]) if m_sel["criticidad"] in db_module.CRITICIDADES_MAQUINA else 1,
                format_func=lambda x: CRIT_META[x][0],
                disabled=not is_admin,
                key=f"cm_f_crit_{slug_k}",
            )
            ed_marca = c3.text_input("Marca / Fabricante", value=m_sel["marca"], placeholder="Ej. Siemens / Atlas Copco", disabled=not is_admin, key=f"cm_f_marca_{slug_k}")
            ed_modelo = c4.text_input("Modelo", value=m_sel["modelo"], placeholder="Ej. GA 55 VSD+", disabled=not is_admin, key=f"cm_f_mod_{slug_k}")

            c5, c6, c7, c8 = st.columns([1.2, 0.8, 1.0, 1.3])
            ed_serie = c5.text_input("N.º de Serie", value=m_sel["num_serie"], placeholder="Ej. SN-2024-8891", disabled=not is_admin, key=f"cm_f_ser_{slug_k}")
            ed_aniof = c6.text_input("Año Fab.", value=m_sel["anio_fabricacion"], placeholder="Ej. 2021", disabled=not is_admin, key=f"cm_f_af_{slug_k}")
            ed_pot = c7.text_input("Potencia / Cap.", value=m_sel["potencia"], placeholder="Ej. 55 kW / 75 HP", disabled=not is_admin, key=f"cm_f_pot_{slug_k}")
            ed_prov = c8.text_input("Proveedor / SAT", value=m_sel["proveedor"], placeholder="Ej. Distribuidora Industrial S.A.", disabled=not is_admin, key=f"cm_f_prov_{slug_k}")

            c9, c10, c11, c12 = st.columns([1.0, 1.0, 1.2, 0.9])
            ed_fcomp = c9.text_input("Fecha Compra (YYYY-MM-DD)", value=m_sel["fecha_compra"], placeholder="2022-05-15", disabled=not is_admin, key=f"cm_f_fc_{slug_k}")
            ed_fgar = c10.text_input("Venc. Garantía (YYYY-MM-DD)", value=m_sel["fecha_garantia"], placeholder="2027-05-15", disabled=not is_admin, key=f"cm_f_fg_{slug_k}")
            ed_vrep = c11.number_input(f"Valor Reposición ({sim} {mon})", min_value=0.0, step=500.0, value=float(m_sel["valor_reposicion"]), disabled=not is_admin, key=f"cm_f_vr_{slug_k}")
            ed_vut = c12.number_input("Vida Útil (años)", min_value=1, max_value=50, step=1, value=int(m_sel["vida_util_anios"]), disabled=not is_admin, key=f"cm_f_vu_{slug_k}")

            if m_sel["fecha_garantia"]:
                st.caption(f"🛡️ **Estado de Garantía:** {m_sel['garantia_lbl']}")

            ed_notas = st.text_area("Notas Técnicas / Observaciones", value=m_sel["notas"], height=70, disabled=not can_edit, key=f"cm_f_not_{slug_k}")

            if can_edit:
                if st.button("💾 Guardar Ficha Técnica de Máquina", type="primary", use_container_width=True, key=f"btn_cm_save_{slug_k}"):
                    ok_s, msg_s = db_module.save_equipo_ficha({
                        "area": m_sel["area"],
                        "sala": m_sel["sala"],
                        "equipo": m_sel["equipo"],
                        "codigo_equipo": m_sel["codigo_equipo"],
                        "estado_operativo": ed_est,
                        "criticidad": ed_crit if is_admin else m_sel["criticidad"],
                        "marca": ed_marca if is_admin else m_sel["marca"],
                        "modelo": ed_modelo if is_admin else m_sel["modelo"],
                        "num_serie": ed_serie if is_admin else m_sel["num_serie"],
                        "anio_fabricacion": ed_aniof if is_admin else m_sel["anio_fabricacion"],
                        "potencia": ed_pot if is_admin else m_sel["potencia"],
                        "proveedor": ed_prov if is_admin else m_sel["proveedor"],
                        "fecha_compra": ed_fcomp if is_admin else m_sel["fecha_compra"],
                        "fecha_garantia": ed_fgar if is_admin else m_sel["fecha_garantia"],
                        "valor_reposicion": ed_vrep if is_admin else m_sel["valor_reposicion"],
                        "vida_util_anios": ed_vut if is_admin else m_sel["vida_util_anios"],
                        "calibraciones": m_sel["calibraciones"],
                        "notas": ed_notas,
                    })
                    if ok_s:
                        st.session_state["cm_feedback_msg"] = f"✅ {msg_s}"
                        st.rerun()
                    else:
                        st.error(msg_s)

        if "subs" in cm_tmap:
         with cm_tmap["subs"]:
            st.caption("Define los subcomponentes críticos de esta máquina (motor, rodamientos, sello, variador, bomba) para visualizarlos en el **🌳 Árbol de Equipos**.")
            subs_l = m_sel.get("subcomponentes") or []
            if subs_l:
                for idx_s, sub in enumerate(subs_l):
                    s_ico = "🔴" if sub.get("estado") == "Requiere cambio" else ("🟡" if sub.get("estado") == "Desgaste" else "🟢")
                    sc1, sc2, sc3, sc4 = st.columns([2.2, 1.0, 1.1, 0.5], vertical_alignment="center")
                    cod_st = f" `{sub['codigo']}`" if sub.get("codigo") else ""
                    sc1.markdown(f"• 🧩 **{sub.get('nombre','')}**{cod_st} — _{sub.get('tipo','Mecánico')}_")
                    sc2.markdown(f"{s_ico} **{sub.get('estado','Operando')}**")
                    sc3.caption(sub.get("notas") or "-")
                    if can_edit and sc4.button("✖️", key=f"cm_del_sub_{slug_k}_{idx_s}", help="Quitar subcomponente"):
                        db_module.delete_subcomponente_maquina(m_sel["area"], m_sel["equipo"], m_sel["codigo_equipo"], idx_s)
                        st.rerun()
            else:
                st.caption("Sin subcomponentes cargados todavía para esta máquina.")

            if can_edit:
                st.divider()
                sa1, sa2, sa3, sa4, sa5 = st.columns([1.6, 0.9, 1.0, 1.0, 0.8], vertical_alignment="bottom")
                new_sn = sa1.text_input("Subcomponente *", placeholder="Ej. Motor Principal 15 HP / Sello Mecánico", key=f"cm_sn_{slug_k}")
                new_sc = sa2.text_input("Código (opc.)", placeholder="Ej. MOT-01", key=f"cm_sc_{slug_k}")
                new_st = sa3.selectbox("Tipo", ["Mecánico", "Eléctrico", "Electrónico / PLC", "Neumático / Hidráulico", "Instrumentación"], key=f"cm_st_{slug_k}")
                new_se = sa4.selectbox("Estado", ["Operando", "Desgaste", "Requiere cambio"], key=f"cm_se_{slug_k}")
                if sa5.button("➕ Añadir", type="primary", use_container_width=True, key=f"cm_add_sub_{slug_k}"):
                    ok_sb, msg_sb = db_module.add_subcomponente_maquina(
                        m_sel["area"], m_sel["equipo"], m_sel["codigo_equipo"],
                        new_sn, tipo=new_st, codigo_sub=new_sc, estado=new_se, sala=m_sel["sala"]
                    )
                    if ok_sb:
                        st.session_state["cm_feedback_msg"] = f"✅ Subcomponente añadido a {m_sel['equipo']}."
                        st.rerun()
                    else:
                        st.error(msg_sb)

        if "uso" in cm_tmap:
         with cm_tmap["uso"]:
            u_cur = m_sel["unidad_uso"]
            lec_cur = float(m_sel["lectura_uso_actual"])
            int_pm = max(1.0, float(m_sel["intervalo_pm_uso"]))
            ult_pm = float(m_sel["ultima_lectura_pm_uso"])
            uso_acum_pm = max(0.0, lec_cur - ult_pm)
            pct_uso_pm = round((uso_acum_pm / int_pm) * 100.0, 1) if int_pm > 0 else 0.0
            rest_pm = max(0.0, round(int_pm - uso_acum_pm, 1))

            u1, u2, u3 = st.columns(3)
            u1.metric(f"Lectura Actual ({u_cur})", f"{lec_cur:,.1f} {u_cur}", f"Último PM: {ult_pm:,.1f} {u_cur}")
            u2.metric("Avance hacia Próximo PM", f"{pct_uso_pm:.1f}%", f"{uso_acum_pm:,.1f} / {int_pm:,.0f} {u_cur}")
            u3.metric("Restante para PM", f"{rest_pm:,.1f} {u_cur}", "🔴 PM vencido" if pct_uso_pm >= 100 else ("🟡 Próximo" if pct_uso_pm >= 90 else "🟢 Al día"))
            st.progress(min(1.0, pct_uso_pm / 100.0))

            if m_sel["telemetria"]:
                st.caption(
                    f"📡 **Horómetro IoT en vivo (`{m_sel['baliza']['baliza_id']}`):** "
                    f"**{float(m_sel['telemetria'].get('horometro_hrs') or 0.0):,.1f} hrs** *(puedes usar este registro manual para equipos sin baliza o control por km/ciclos)*."
                )

            if can_edit:
                st.divider()
                st.markdown("**➕ Registrar Nueva Lectura de Horómetro / Kilometraje**")
                hu1, hu2, hu3, hu4 = st.columns([1.1, 0.8, 1.0, 1.3])
                in_lec = hu1.number_input("Nueva Lectura *", min_value=0.0, step=10.0, value=lec_cur, key=f"cm_ul_{slug_k}")
                in_uni = hu2.selectbox("Unidad", db_module.UNIDADES_USO_MAQUINA, index=db_module.UNIDADES_USO_MAQUINA.index(u_cur) if u_cur in db_module.UNIDADES_USO_MAQUINA else 0, key=f"cm_uu_{slug_k}")
                in_ipm = hu3.number_input("Intervalo PM", min_value=1.0, step=50.0, value=int_pm, key=f"cm_ui_{slug_k}")
                in_obs_u = hu4.text_input("Observación (opc.)", placeholder="Ej. Revisión semanal / Cambio aceite", key=f"cm_uo_{slug_k}")
                hu5, hu6 = st.columns([1.8, 1.2], vertical_alignment="center")
                chk_rst_pm = hu5.checkbox("✅ Se ejecutó PM en esta lectura (reiniciar contador hacia el siguiente intervalo)", value=False, key=f"cm_urst_{slug_k}")
                if hu6.button("💾 Guardar Lectura", type="primary", use_container_width=True, key=f"cm_btn_uso_{slug_k}"):
                    ok_u, msg_u = db_module.registrar_lectura_uso_maquina(
                        m_sel["area"], m_sel["equipo"], m_sel["codigo_equipo"],
                        nueva_lectura=in_lec, unidad=in_uni, intervalo_pm_uso=in_ipm,
                        tecnico=(user or {}).get("name", ""), observaciones=in_obs_u,
                        reset_pm=chk_rst_pm, sala=m_sel["sala"]
                    )
                    if ok_u:
                        st.session_state["cm_feedback_msg"] = f"✅ {msg_u}"
                        st.rerun()
                    else:
                        st.error(msg_u)

            logs_u = db_module.get_lecturas_uso_maquina(equipo_key=m_sel["equipo_key"], limite=25)
            if logs_u:
                st.markdown("**📜 Historial de Lecturas de Uso:**")
                df_lu = pd.DataFrame([
                    {
                        "Fecha": x["fecha"],
                        "Anterior": x["lectura_anterior"],
                        "Nueva": x["lectura_nueva"],
                        "Incremento": f"+{x['delta_uso']} {x['unidad']}",
                        "Registró": x["tecnico"] or "-",
                        "Observaciones": x["observaciones"] or "-",
                    }
                    for x in logs_u
                ])
                st.dataframe(df_lu, use_container_width=True, hide_index=True)

        if "cal" in cm_tmap:
         with cm_tmap["cal"]:
            cals_l = m_sel["calibraciones"]
            if cals_l:
                for idx_c, cal in enumerate(cals_l):
                    est_cal, _ = _estado_fecha_vencimiento(cal.get("vencimiento", ""), hoy)
                    cc1, cc2, cc3, cc4 = st.columns([2.2, 1.1, 1.2, 0.5], vertical_alignment="center")
                    cc1.markdown(
                        f"• **{cal.get('nombre', '')}** ({cal.get('periodicidad', 'Anual')})"
                        + (f" — _{cal['entidad']}_" if cal.get("entidad") else "")
                    )
                    cc2.caption(f"Vence: `{cal.get('vencimiento', 'N/D')}`")
                    cc3.markdown(f"**{est_cal}**")
                    if is_admin and cc4.button("✖️", key=f"cm_del_cal_{slug_k}_{idx_c}", help="Eliminar"):
                        db_module.delete_calibracion_maquina(m_sel["area"], m_sel["equipo"], m_sel["codigo_equipo"], idx_c)
                        st.rerun()
            else:
                st.caption("Sin calibraciones ni inspecciones legales registradas para esta máquina.")

            if can_edit:
                st.divider()
                ca1, ca2, ca3, ca4, ca5 = st.columns([1.8, 1.1, 0.9, 1.0, 0.8], vertical_alignment="bottom")
                new_cn = ca1.text_input("Calibración / Inspección *", placeholder="Ej. Calibración ISO 17025 / Prueba Hidrostática", key=f"cm_nc_{slug_k}")
                new_ce = ca2.text_input("Entidad / Lab.", placeholder="Ej. ENAC / TÜV", key=f"cm_ne_{slug_k}")
                new_cp = ca3.selectbox("Periodicidad", ["Semestral", "Anual", "Bienal", "Trienal"], index=1, key=f"cm_np_{slug_k}")
                new_cv = ca4.date_input("Vencimiento", value=date(hoy.year + 1, hoy.month, min(28, hoy.day)), key=f"cm_nv_{slug_k}")
                if ca5.button("➕ Añadir", type="primary", use_container_width=True, key=f"cm_add_cal_{slug_k}"):
                    ok_c, msg_c = db_module.add_calibracion_maquina(
                        m_sel["area"], m_sel["equipo"], m_sel["codigo_equipo"],
                        new_cn, new_cv.strftime("%Y-%m-%d"), new_ce, new_cp, sala=m_sel["sala"]
                    )
                    if ok_c:
                        st.session_state["cm_feedback_msg"] = f"✅ Calibración/inspección añadida a {m_sel['equipo']}."
                        st.rerun()
                    else:
                        st.error(msg_c)

        if "conf" in cm_tmap:
         with cm_tmap["conf"]:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Disponibilidad", f"{m_sel['disponibilidad']:.2f}%", f"{m_sel['horas_parada']} h parada")
            m2.metric("Averías / MTTR", f"{m_sel['averias']} fallas", f"MTTR: {m_sel['mttr']} h")
            m3.metric(f"Costo Real {sel_anio}", _fmt_money(m_sel["costo_anual"], sim), m_sel["salud_economica"])
            m4.metric("OTs Abiertas", f"{m_sel['ots_abiertas']}", f"Próximo PM: {m_sel['prox_pm']}")

            if m_sel["baliza"]:
                b_eq = m_sel["baliza"]
                t_eq = m_sel["telemetria"]
                if t_eq:
                    st.info(
                        f"📡 **Telemetría IoT Vinculada (`{b_eq['baliza_id']}`):** Estado **{t_eq.get('estado', 'OPERANDO')}** • "
                        f"Horómetro: **{float(t_eq.get('horometro_hrs') or 0.0):,.1f} h** • "
                        f"Vibración: **{float(t_eq.get('vibracion_rms') or 0.0):.2f} mm/s** • "
                        f"Temp.: **{float(t_eq.get('pt100_1') or 0.0):.1f} °C**"
                    )
                else:
                    st.caption(f"📡 Baliza vinculada `{b_eq['baliza_id']}` (sin tramas recibidas aún).")

            if m_sel["ultimo_chk"]:
                ck = m_sel["ultimo_chk"]
                st.success(
                    f"✅ **Último Checklist PM:** {ck.get('fecha_ejecucion', '')} — {ck.get('titulo_checklist', '')} "
                    f"por **{ck.get('tecnico', '')}** ({ck.get('resultado', 'Conforme')})"
                )
            else:
                st.caption("Sin checklists digitales PM firmados todavía para esta máquina.")

        if tab_qr is not None:
            with tab_qr:
                qr_area = m_sel["area"]
                qr_eq_nom = m_sel["equipo"]
                eq_qr_cod = m_sel["codigo_equipo"]
                eq_qr_sala = m_sel["sala"]

                url_guardada = (cfg.get("portal_base_url") or "").strip()
                url_fallback = "https://app-mantenimiento-energia-control.streamlit.app"
                base_url_qr = (url_guardada or url_fallback).strip().rstrip("/")

                with st.expander(f"🌐 URL Base del Portal (enlaces QR): {base_url_qr}", expanded=False):
                    if is_superadmin:
                        if st.session_state.pop("qr_reset_base_url", False):
                            st.session_state["inp_portal_base_url"] = ""
                        u1, u2, u3 = st.columns([2.4, 0.75, 0.65], vertical_alignment="bottom")
                        url_in = u1.text_input(
                            "URL Base del Portal (para enlaces QR en celular)",
                            value=url_guardada,
                            placeholder="https://tu-portal.streamlit.app",
                            key="inp_portal_base_url",
                        )
                        if u2.button("💾 Guardar URL", type="primary", use_container_width=True, key="btn_save_base_url"):
                            nueva_url = (url_in or "").strip().rstrip("/")
                            if not nueva_url:
                                st.warning("⚠️ Ingresa una URL válida antes de guardar.")
                            else:
                                cfg["portal_base_url"] = nueva_url
                                db_module.save_config(cfg)
                                st.session_state["cm_feedback_msg"] = "✅ URL base para etiquetas QR actualizada."
                                st.rerun()
                        if u3.button("🗑️ Borrar", use_container_width=True, key="btn_clear_base_url", help="Borrar la URL guardada para escribir una nueva"):
                            cfg["portal_base_url"] = ""
                            db_module.save_config(cfg)
                            st.session_state["qr_reset_base_url"] = True
                            st.session_state["cm_feedback_msg"] = "🧹 URL base borrada. Escribe la nueva URL y pulsa Guardar."
                            st.rerun()
                        base_url_qr = (url_in or url_guardada or url_fallback).strip().rstrip("/")
                    else:
                        st.code(base_url_qr, language=None)
                        st.caption("🔒 Solo el Administrador Principal puede modificar o borrar esta URL.")

                params_tkt = urllib.parse.urlencode({
                    "qr_modo": "ticket", "area": qr_area, "sala": eq_qr_sala,
                    "equipo": qr_eq_nom, "codigo": eq_qr_cod,
                })
                params_hv = urllib.parse.urlencode({
                    "qr_modo": "hoja_vida", "area": qr_area, "sala": eq_qr_sala,
                    "equipo": qr_eq_nom, "codigo": eq_qr_cod,
                })
                url_tkt = f"{base_url_qr.rstrip('/')}/?{params_tkt}"
                url_hv = f"{base_url_qr.rstrip('/')}/?{params_hv}"

                # Bloque 1: Etiqueta QR individual + PDF masivo por Área / Planta
                qv1, qv2 = st.columns([0.95, 2.05], vertical_alignment="center")
                with qv2:
                    qh1, qh2 = st.columns([1.45, 1.15], vertical_alignment="center")
                    qh1.markdown(
                        f"**🏷️ {qr_eq_nom}** `{eq_qr_cod or 'S/C'}`  \n"
                        f"<span style='font-size:12.5px; color:#64748b;'>📍 {qr_area} • Sala: {eq_qr_sala or 'General'}</span>",
                        unsafe_allow_html=True,
                    )
                    qr_modo_imp = qh2.selectbox(
                        "Acción al escanear QR",
                        ["ticket", "hoja_vida"],
                        format_func=lambda m_i: "🚨 Abrir Ticket Rápido" if m_i == "ticket" else "📖 Abrir Hoja de Vida",
                        key=f"cm_qr_modo_{slug_k}",
                    )
                    url_activo = url_tkt if qr_modo_imp == "ticket" else url_hv
                    st.code(url_activo, language="text")

                    eqs_qr_area = (cfg.get("equiposPorArea") or {}).get(qr_area, [])
                    lista_area_pdf = [{"area": qr_area, **e} for e in eqs_qr_area]
                    lista_planta_pdf = [
                        {"area": a_k, **e_o}
                        for a_k, e_l in (cfg.get("equiposPorArea") or {}).items()
                        for e_o in e_l
                    ]
                    if ver_cm_export and charts_module is not None:
                        qb1, qb2 = st.columns(2)
                        if qb1.button(f"🖨️ Preparar PDF QR — {qr_area} ({len(lista_area_pdf)})", type="primary", use_container_width=True, key=f"cm_prep_qr_a_{slug_k}"):
                            st.session_state["qr_pdf_ready"] = (
                                f"Etiquetas_QR_{qr_area}_{qr_modo_imp}.pdf",
                                charts_module.build_pdf_etiquetas_qr(lista_area_pdf, base_url_qr, modo=qr_modo_imp),
                            )
                        if qb2.button(f"🖨️ Preparar PDF QR — Planta ({len(lista_planta_pdf)})", use_container_width=True, key=f"cm_prep_qr_p_{slug_k}"):
                            st.session_state["qr_pdf_ready"] = (
                                f"Etiquetas_QR_Planta_Completa_{qr_modo_imp}.pdf",
                                charts_module.build_pdf_etiquetas_qr(lista_planta_pdf, base_url_qr, modo=qr_modo_imp),
                            )
                        if st.session_state.get("qr_pdf_ready"):
                            fname_qr, bytes_qr = st.session_state["qr_pdf_ready"]
                            st.download_button(
                                f"📥 Descargar {fname_qr}",
                                data=bytes_qr,
                                file_name=fname_qr,
                                mime="application/pdf",
                                use_container_width=True,
                                key=f"cm_dl_qr_pdf_{slug_k}",
                            )

                with qv1:
                    if charts_module is not None:
                        png_qr = charts_module.build_qr_png_bytes(url_activo, scale=6, border=3)
                        st.image(
                            png_qr,
                            caption=f"{eq_qr_cod or qr_eq_nom} • {'Ticket Rápido' if qr_modo_imp == 'ticket' else 'Hoja de Vida'}",
                            width=190,
                        )
                        if ver_cm_export:
                            st.download_button(
                                "📥 Descargar QR (.png)",
                                data=png_qr,
                                file_name=f"QR_{eq_qr_cod or qr_eq_nom}_{qr_modo_imp}.png",
                                mime="image/png",
                                use_container_width=True,
                                key=f"cm_dl_qr_png_{slug_k}",
                            )

                st.divider()

                # Bloque 2: Hoja de Vida Digital Completa del Equipo
                hv = db_module.get_hoja_vida_equipo(qr_area, qr_eq_nom, eq_qr_cod)
                hvh1, hvh2 = st.columns([2.3, 1.1], vertical_alignment="center")
                hvh1.markdown(f"#### 📖 Hoja de Vida Digital — {qr_eq_nom}")
                hv_key_cur = f"{qr_area}|{qr_eq_nom}|{eq_qr_cod}"
                if ver_cm_export and charts_module is not None:
                    if hvh2.button("⚙️ Preparar Hoja de Vida (.pdf)", type="primary", use_container_width=True, key=f"cm_prep_hv_{slug_k}"):
                        st.session_state["hv_pdf_ready"] = (
                            hv_key_cur,
                            charts_module.build_pdf_hoja_vida_equipo(hv, qr_url_ticket=url_tkt),
                        )
                    hv_cached = st.session_state.get("hv_pdf_ready")
                    if hv_cached and hv_cached[0] == hv_key_cur:
                        st.download_button(
                            f"📥 Descargar Hoja de Vida — {qr_eq_nom}.pdf",
                            data=hv_cached[1],
                            file_name=f"Hoja_Vida_{eq_qr_cod or qr_eq_nom}.pdf",
                            mime="application/pdf",
                            use_container_width=True,
                            key=f"cm_dl_hv_pdf_{slug_k}",
                        )

                hm1, hm2, hm3, hm4 = st.columns(4)
                hm1.metric("Averías Históricas", hv["total_averias"])
                hm2.metric("Horas de Parada", f"{hv['horas_parada']} h")
                hm3.metric("Checklists PM", len(hv["checklists"]))
                hm4.metric("Manuales / Planos", len(hv["documentos"]))

                hvt1, hvt2, hvt3, hvt4 = st.tabs([
                    f"🚨 Fallas y Tickets ({len(hv['tickets'])})",
                    f"🗓️ PMs y Checklists ({len(hv['plan_items']) + len(hv['checklists'])})",
                    f"📦 Repuestos y RCA ({len(hv['repuestos']) + len(hv['rcas'])})",
                    f"📎 Manuales y Planos ({len(hv['documentos'])})",
                ])

                with hvt1:
                    if hv["tickets"]:
                        df_hv_t = pd.DataFrame([
                            {
                                "Código": t["codigo"],
                                "Estado": t["estado"],
                                "Fecha": t.get("fecha_visual") or f"{t['mes']} {t['anio']}",
                                "Tipo": t.get("tipo_tarea", ""),
                                "Falla": t.get("tipo_falla", ""),
                                "Tiempo": t.get("tiempo_total", ""),
                                "Técnico": t.get("tecnico", ""),
                                "Descripción": (t.get("descripcion") or "")[:70],
                            }
                            for t in hv["tickets"]
                        ])
                        st.dataframe(df_hv_t, use_container_width=True, hide_index=True)
                    else:
                        st.info("Este equipo no tiene tickets ni fallas registradas aún.")

                with hvt2:
                    if hv["plan_items"]:
                        df_hv_p = pd.DataFrame([
                            {
                                "Periodo": f"{p['mes']} {p['anio']}",
                                "Fecha Agendada": db_module.formatear_fecha_corta_es(p.get("fecha_programada", "")) or "Sin fecha",
                                "Tipo PM": p.get("tipo_pm", ""),
                                "Técnico": p.get("tecnico_slot") or "-",
                                "Estado": p.get("estado", ""),
                                "Handover": p.get("estado_handover") or "Programado",
                            }
                            for p in hv["plan_items"]
                        ])
                        st.dataframe(df_hv_p, use_container_width=True, hide_index=True)
                    if hv["checklists"]:
                        st.markdown("**Últimos Checklists Digitales Firmados:**")
                        for ch_it in hv["checklists"][:5]:
                            cc1, cc2 = st.columns([3.0, 1.0], vertical_alignment="center")
                            cc1.write(f"• **{ch_it['fecha_ejecucion']}** — {ch_it['titulo_checklist']} ({ch_it['resultado']}) • Técnico: `{ch_it['tecnico']}`")
                            if ver_cm_export and charts_module is not None:
                                cc2.download_button(
                                    "📄 PDF",
                                    data=charts_module.build_pdf_comprobante_checklist(ch_it),
                                    file_name=f"Comprobante_PM_{ch_it['id']}.pdf",
                                    mime="application/pdf",
                                    use_container_width=True,
                                    key=f"cm_dl_hv_chk_{slug_k}_{ch_it['id']}",
                                )
                    if not hv["plan_items"] and not hv["checklists"]:
                        st.info("Sin mantenimientos preventivos registrados para este activo.")

                with hvt3:
                    if hv["repuestos"]:
                        df_hv_r = pd.DataFrame([
                            {
                                "Código": r["codigo"],
                                "Repuesto": r["nombre"],
                                "Stock": f"{r['stock_actual']:g} {r['unidad']}",
                                "Mínimo": r["stock_minimo"],
                                "Estado": r["estado_stock"],
                            }
                            for r in hv["repuestos"]
                        ])
                        st.dataframe(df_hv_r, use_container_width=True, hide_index=True)
                    else:
                        st.caption("Sin repuestos vinculados por código todavía (asocia el código del equipo en **📦 Repuestos**).")
                    if hv["rcas"]:
                        for rca_h in hv["rcas"]:
                            st.write(f"🧠 **{rca_h['fecha']}** — Causa Raíz: {rca_h['causa_raiz']} | Acción: {rca_h['accion_correctiva']}")

                with hvt4:
                    if hv["documentos"]:
                        for d_eq in hv["documentos"]:
                            dc1, dc2 = st.columns([4.2, 0.7], vertical_alignment="center")
                            link_md = f" — [Abrir enlace]({d_eq['url_referencia']})" if d_eq.get("url_referencia") else ""
                            dc1.markdown(
                                f"📎 **[{d_eq['tipo_doc']}] {d_eq['titulo']}**{link_md}  \n"
                                f"<span style='font-size:12px; color:#64748b;'>{d_eq.get('notas', '')} ({d_eq['fecha_carga']})</span>",
                                unsafe_allow_html=True,
                            )
                            if is_admin and dc2.button("🗑️", key=f"cm_del_doc_{slug_k}_{d_eq['id']}"):
                                db_module.delete_documento_equipo(d_eq["id"])
                                st.rerun()
                    else:
                        st.caption("No hay manuales, planos o fichas técnicas adjuntas todavía.")
                    if is_admin:
                        with st.expander("➕ Adjuntar Manual, Plano o Enlace Técnico", expanded=False):
                            dd1, dd2 = st.columns([1.8, 1.0])
                            doc_tit = dd1.text_input("Título del documento *", placeholder="Ej. Manual Eléctrico + Diagrama Unifilar", key=f"cm_doc_tit_{slug_k}")
                            doc_tip = dd2.selectbox("Tipo", ["Manual", "Plano Eléctrico", "Plano Mecánico", "Ficha Técnica", "SOP / GMP"], key=f"cm_doc_tip_{slug_k}")
                            doc_url = st.text_input("Enlace / Ruta (Google Drive, SharePoint, carpeta red)", placeholder="https://...", key=f"cm_doc_url_{slug_k}")
                            doc_not = st.text_input("Notas / Ubicación física", placeholder="Ej. Carpeta técnica #3 / Estante Mantenimiento", key=f"cm_doc_not_{slug_k}")
                            if st.button("💾 Adjuntar a Hoja de Vida", type="primary", use_container_width=True, key=f"cm_btn_add_doc_{slug_k}"):
                                ok_d, msg_d = db_module.add_documento_equipo(qr_area, qr_eq_nom, eq_qr_cod, doc_tit, doc_tip, doc_url, doc_not)
                                if ok_d:
                                    st.session_state["cm_feedback_msg"] = f"✅ {msg_d}"
                                    st.rerun()
                                else:
                                    st.error(msg_d)
