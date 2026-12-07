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
    can_edit: bool = False,
    user: dict | None = None,
) -> None:
    st.subheader("🏭 Control de Máquinas y Gestión de Activos")

    if st.session_state.get("cm_feedback_msg"):
        st.success(st.session_state.pop("cm_feedback_msg"))
    if st.session_state.get("cm_error_msg"):
        st.error(st.session_state.pop("cm_error_msg"))

    hoy = date.today()
    cfg = db_module.get_config()
    matriz = db_module.get_matriz_solicitudes()
    anios_disp = db_module.get_anios_disponibles(matriz)
    base_areas = list((cfg.get("equiposPorArea") or {}).keys())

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

    # Pre-agrupar fallas por equipo/código
    ht_anio = logic_module.calcular_horas_totales("Todos", sel_anio)

    flota = []
    cal_vencidas_tot = 0
    cal_por_vencer_tot = 0
    gar_por_vencer_tot = 0

    for area_nom, eqs_list in (cfg.get("equiposPorArea") or {}).items():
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
            mtbf_eq = round(ht_anio / n_av, 1) if n_av > 0 else float(ht_anio)
            disp_eq = round(max(0.0, ((ht_anio - hrs_par) / ht_anio) * 100.0), 2) if ht_anio > 0 else 100.0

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
            if flota_filt:
                est_counts = {e: sum(1 for m in flota_filt if m["estado"] == e) for e in db_module.ESTADOS_MAQUINA}
                labels_e = [k for k, v in est_counts.items() if v > 0]
                vals_e = [v for v in est_counts.values() if v > 0]
                cols_e = [ESTADO_META[k][1] for k in labels_e]
                fig_est = go.Figure(data=[go.Pie(
                    labels=labels_e,
                    values=vals_e,
                    hole=0.60,
                    marker=dict(colors=cols_e, line=dict(color="#ffffff", width=2)),
                    textinfo="value+percent",
                )])
                fig_est.update_layout(
                    title=dict(text="<b>Estado Operativo de Flota (En Vivo)</b>", font=dict(color="#0f294a", size=14)),
                    paper_bgcolor="rgba(0,0,0,0)",
                    height=300,
                    margin=dict(l=12, r=12, t=48, b=44),
                    legend=dict(orientation="h", yanchor="top", y=-0.04, xanchor="center", x=0.5, font=dict(size=10.5)),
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
            if flota_filt:
                areas_vis = sorted(list({m["area"] for m in flota_filt}))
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
                        marker_color=crit_col,
                    ))
                fig_abc.update_layout(
                    title=dict(text="<b>Criticidad de Activos (ABC) por Área</b>", font=dict(color="#0f294a", size=14)),
                    barmode="stack",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="#f8fafc",
                    height=300,
                    margin=dict(l=32, r=16, t=68, b=36),
                    xaxis=dict(showgrid=False),
                    yaxis=dict(title="Equipos", showgrid=True, gridcolor="#e2e8f0", dtick=1),
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5, font=dict(size=11)),
                )
                st.plotly_chart(fig_abc, use_container_width=True)
            else:
                st.info("Sin datos de criticidad para graficar.")

    # =========================================================================
    # 5. TABLA MAESTRA DE FLOTA + CAMBIO RÁPIDO DE ESTADO (1 CLIC)
    # =========================================================================
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**📋 Estado Operativo, Criticidad y Salud de Flota ({len(flota_filt)} equipos)**")
        if flota_filt:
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

            b_ex1, b_ex2 = st.columns([1.4, 2.2], vertical_alignment="center")
            if charts_module is not None:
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
            fig_econ = go.Figure(go.Bar(
                x=df_plot_e["% Reposición"],
                y=df_plot_e["Máquina"],
                orientation="h",
                marker_color=bar_cols_e,
                text=[f"{v:.1f}%" for v in df_plot_e["% Reposición"]],
                textposition="outside",
            ))
            fig_econ.add_vline(x=50.0, line_dash="dash", line_color="#dc2626", annotation_text="Umbral Reemplazo (50%)")
            fig_econ.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                height=max(240, min(380, 90 + len(df_plot_e) * 32)),
                margin=dict(l=20, r=60, t=24, b=32),
                xaxis=dict(range=[0, max(65.0, float(df_plot_e["% Reposición"].max()) * 1.2)], title="% del Valor de Reposición consumido en Mantenimiento", showgrid=True, gridcolor="#e2e8f0"),
                yaxis=dict(title=""),
            )
            st.plotly_chart(fig_econ, use_container_width=True)
            st.dataframe(df_econ, use_container_width=True, hide_index=True)
        else:
            st.info(
                "💡 Configura el **Valor de Reposición** en la ficha de cualquier máquina abajo para activar el análisis automático de **Reparar vs. Reemplazar**."
            )

    # =========================================================================
    # 7. EXPEDIENTE COMPLETO POR MÁQUINA (FICHA, GARANTÍA, CALIBRACIONES, CONFIABILIDAD)
    # =========================================================================
    if not flota:
        return

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**🔎 Expediente Técnico, Garantía, Calibraciones y Confiabilidad por Máquina**")

        flota_by_key = {m["equipo_key"]: m for m in flota}
        keys_opts = [m["equipo_key"] for m in (flota_filt if flota_filt else flota)]
        sel_ekey = st.selectbox(
            "Seleccionar máquina para gestionar su expediente",
            keys_opts,
            format_func=lambda k: f"🏭 {flota_by_key[k]['equipo']} ({flota_by_key[k]['codigo_equipo'] or 'Sin cód.'}) — {flota_by_key[k]['area']} • {flota_by_key[k]['estado_lbl']}",
            key="cm_exp_ekey",
        )
        m_sel = flota_by_key[sel_ekey]
        slug_k = re.sub(r"[^a-zA-Z0-9_]", "_", sel_ekey)

        tab_ficha, tab_cal, tab_conf, tab_qr = st.tabs([
            "📋 Ficha Técnica, Criticidad y Garantía",
            "📏 Calibraciones e Inspecciones Legales",
            "📊 Confiabilidad, Costos y Telemetría",
            "🏷️ Hoja de Vida y Código QR",
        ])

        with tab_ficha:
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

        with tab_cal:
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

        with tab_conf:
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

        with tab_qr:
            st.markdown(
                f"Accede al historial completo de documentos, planos, repuestos vinculados y genera la **Etiqueta QR** "
                f"para **{m_sel['equipo']}** en el Centro de Autonomía."
            )
            if st.button("🏷️ Abrir Hoja de Vida y Código QR de esta Máquina", type="primary", key=f"btn_cm_go_qr_{slug_k}"):
                st.session_state["hv_area_qr"] = m_sel["area"]
                st.session_state["hv_eq_qr"] = m_sel["equipo"]
                st.session_state["hv_cod_qr"] = m_sel["codigo_equipo"]
                st.session_state.seccion_activa = "🤖 Centro de Autonomía"
                st.rerun()
