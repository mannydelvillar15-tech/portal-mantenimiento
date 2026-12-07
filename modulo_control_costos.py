"""
Energy & Control — Módulo Streamlit de Control de Costos y Presupuesto de Mantenimiento
Archivo: modulo_control_costos.py
"""

from __future__ import annotations

from datetime import date, datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _fmt_money(val: float, simbolo: str) -> str:
    return f"{simbolo}{float(val or 0.0):,.2f}"


def render_control_costos_tab(
    db_module,
    logic_module,
    charts_module=None,
    is_admin: bool = False,
    can_edit: bool = False,
    user: dict | None = None,
) -> None:
    st.subheader("💰 Control de Costos y Presupuesto de Mantenimiento")

    if st.session_state.get("cc_feedback_msg"):
        st.success(st.session_state.pop("cc_feedback_msg"))
    if st.session_state.get("cc_error_msg"):
        st.error(st.session_state.pop("cc_error_msg"))

    cfg = db_module.get_config()
    matriz = db_module.get_matriz_solicitudes()
    anios_disp = db_module.get_anios_disponibles(matriz)
    base_areas = list((cfg.get("equiposPorArea") or {}).keys())

    hoy = date.today()
    cur_y = str(hoy.year)
    idx_y = anios_disp.index(cur_y) if cur_y in anios_disp else max(0, len(anios_disp) - 1)

    # =========================================================================
    # 1. FILTROS SUPERIORES
    # =========================================================================
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        f1, f2, f3 = st.columns([0.9, 1.0, 1.3])
        sel_anio = f1.selectbox("Año", anios_disp, index=idx_y, key="cc_anio")
        sel_mes = f2.selectbox("Mes", ["Todos"] + logic_module.NOMBRES_MESES, key="cc_mes")
        sel_area = f3.selectbox("Área", ["Todas"] + base_areas, key="cc_area")

    res = db_module.calcular_resumen_costos(sel_anio, mes=sel_mes, area=sel_area)
    pres = res["presupuesto"]
    sim = pres["simbolo"]
    mon = pres["moneda"]

    pres_anual = res["pres_anual"]
    gasto_anual = res["gasto_anual"]
    gasto_per = res["gasto_periodo"]
    pct_anual = res["pct_ej_anual"]
    pct_trans = res["pct_anio_trans"]
    saldo = res["saldo_anual"]
    proy = res["proyeccion_anual"]

    # Semáforo presupuestario
    if pres_anual <= 0:
        col_ej, estado_ej = "#64748b", "Sin presupuesto definido"
    elif pct_anual >= 100.0:
        col_ej, estado_ej = "#dc2626", "🔴 Presupuesto excedido"
    elif pct_anual > pct_trans + 10.0:
        col_ej, estado_ej = "#d97706", f"🟡 Ritmo alto (año al {pct_trans:.0f}%)"
    else:
        col_ej, estado_ej = "#059669", f"🟢 En control (año al {pct_trans:.0f}%)"

    # =========================================================================
    # 2. TARJETAS KPI PRINCIPALES
    # =========================================================================
    kpi_cards = [
        (
            f"🎯 Presupuesto Anual ({mon})",
            _fmt_money(pres_anual, sim),
            f"Mes ({sel_mes}): {_fmt_money(res['pres_periodo'], sim)}" if sel_mes != "Todos" else f"Promedio: {_fmt_money(pres_anual / 12.0, sim)}/mes",
            "#0f294a",
        ),
        (
            f"💸 Gasto Ejecutado ({sel_mes})",
            _fmt_money(gasto_per, sim),
            f"Acumulado {sel_anio}: {_fmt_money(gasto_anual, sim)}",
            "#0284c7",
        ),
        (
            "📊 % Presupuesto Ejecutado",
            f"{pct_anual:.1f}%" if pres_anual > 0 else "N/D",
            estado_ej,
            col_ej,
        ),
        (
            "🏦 Saldo Disponible",
            _fmt_money(saldo, sim),
            f"Proyección cierre: {_fmt_money(proy, sim)}",
            "#dc2626" if saldo < 0 else "#059669",
        ),
    ]
    cards_html = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.38rem; font-weight:800; line-height:1.15; white-space:nowrap;">{val}</div>'
        f'<div style="color:{col}; font-size:0.76rem; font-weight:600; margin-top:6px;">{sub}</div>'
        f'</div>'
        for lbl, val, sub, col in kpi_cards
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(200px, 1fr)); '
        f'gap:12px; margin:6px 0 14px 0;">{cards_html}</div>',
        unsafe_allow_html=True,
    )

    if pres_anual <= 0:
        st.info(
            "💡 Aún no has configurado el **Presupuesto Anual** para este año. "
            "Ve a la pestaña **⚙️ Presupuesto, Moneda y Tarifas** abajo para definir tu presupuesto, moneda y tarifas por técnico."
        )

    # =========================================================================
    # 3. BARRA DE EJECUCIÓN PRESUPUESTARIA + PREVENTIVO VS CORRECTIVO VS MEJORA
    # =========================================================================
    c_top1, c_top2 = st.columns([1.25, 1.0])

    with c_top1:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown(
                f'<div style="text-align:center; font-weight:800; color:#0f294a; font-size:15px; line-height:1.3; margin:2px 0 6px 0;">'
                f'Ejecución del Presupuesto Anual ({sel_anio})</div>',
                unsafe_allow_html=True,
            )
            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number+delta",
                value=pct_anual,
                number={"suffix": "%", "font": {"color": "#0f294a", "size": 34}},
                delta={
                    "reference": pct_trans,
                    "suffix": "% vs tiempo transcurrido",
                    "increasing": {"color": "#dc2626"},
                    "decreasing": {"color": "#059669"},
                },
                gauge={
                    "axis": {"range": [0, max(100, int(pct_anual + 15))], "ticksuffix": "%"},
                    "bar": {"color": col_ej},
                    "bgcolor": "#f1f5f9",
                    "steps": [
                        {"range": [0, 75], "color": "#dcfce7"},
                        {"range": [75, 95], "color": "#fef3c7"},
                        {"range": [95, max(100, int(pct_anual + 15))], "color": "#fee2e2"},
                    ],
                    "threshold": {
                        "line": {"color": "#0f294a", "width": 3},
                        "thickness": 0.8,
                        "value": pct_trans,
                    },
                },
            ))
            fig_gauge.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                height=262,
                margin=dict(l=30, r=36, t=26, b=14),
            )
            st.plotly_chart(fig_gauge, use_container_width=True)

    with c_top2:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown(
                f'<div style="text-align:center; font-weight:800; color:#0f294a; font-size:15px; line-height:1.3; margin:2px 0 6px 0;">'
                f'Costo: Preventivo vs. Correctivo ({sel_mes})</div>',
                unsafe_allow_html=True,
            )
            pt = res["por_tipo"]
            tot_t = sum(pt.values())
            labels_t = ["Preventivo", "Correctivo", "Mejoras"]
            colors_t = ["#0284c7", "#f97316", "#10b981"]
            fig_tipo = go.Figure()
            if tot_t > 0:
                vals_t = [pt["Preventivo"], pt["Correctivo"], pt["Mejora"]]
                activos_t = sum(1 for v in vals_t if v > 0)
                text_t = [f"{(v / tot_t * 100.0):.0f}%" if v > 0 else "" for v in vals_t]
                fig_tipo.add_trace(go.Pie(
                    labels=labels_t,
                    values=vals_t,
                    hole=0.62,
                    sort=False,
                    marker=dict(
                        colors=colors_t,
                        line=dict(color="#ffffff", width=2 if activos_t > 1 else 0),
                    ),
                    text=text_t,
                    textinfo="text",
                    textposition="inside",
                    insidetextorientation="horizontal",
                    textfont=dict(color="#ffffff", size=11),
                    hovertemplate=f"<b>%{{label}}</b><br>{sim}%{{value:,.2f}} (%{{percent}})<extra></extra>",
                ))
            else:
                fig_tipo.add_trace(go.Pie(
                    labels=["Sin gastos"],
                    values=[1],
                    hole=0.62,
                    marker=dict(colors=["#cbd5e1"], line=dict(width=0)),
                    textinfo="none",
                    hovertemplate="Sin costos registrados en este periodo<extra></extra>",
                    showlegend=False,
                ))
                for lbl_i, col_i in zip(labels_t, colors_t):
                    fig_tipo.add_trace(go.Scatter(
                        x=[None],
                        y=[None],
                        mode="markers",
                        name=lbl_i,
                        marker=dict(symbol="square", size=11, color=col_i),
                        showlegend=True,
                        hoverinfo="skip",
                    ))
            fig_tipo.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=262,
                margin=dict(l=14, r=14, t=14, b=46),
                xaxis=dict(visible=False),
                yaxis=dict(visible=False),
                legend=dict(
                    orientation="h",
                    yanchor="top",
                    y=-0.04,
                    xanchor="center",
                    x=0.5,
                    font=dict(size=11),
                    traceorder="normal",
                ),
                annotations=[dict(
                    text=f"<b>{_fmt_money(tot_t, sim)}</b><br><span style='font-size:11px;color:#64748b;'>Total</span>",
                    x=0.5, y=0.5, xref="paper", yref="paper",
                    xanchor="center", yanchor="middle",
                    showarrow=False, font=dict(size=13, color="#0f294a"),
                )],
            )
            st.plotly_chart(fig_tipo, use_container_width=True)

    # =========================================================================
    # 4. PRESUPUESTO VS. GASTO REAL MENSUAL + DESGLOSE POR CATEGORÍA
    # =========================================================================
    c_mid1, c_mid2 = st.columns([1.35, 1.0])

    with c_mid1:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            df_m = pd.DataFrame(res["mensual_rows"])
            fig_mens = go.Figure()
            fig_mens.add_trace(go.Bar(
                name="Presupuesto Mensual",
                x=df_m["Mes"],
                y=df_m["Presupuesto"],
                marker_color="#cbd5e1",
                hovertemplate=f"<b>%{{x}}</b><br>Presupuesto: {sim}%{{y:,.2f}}<extra></extra>",
            ))
            fig_mens.add_trace(go.Bar(
                name="Gasto Real",
                x=df_m["Mes"],
                y=df_m["Gasto Real"],
                marker_color="#0284c7",
                hovertemplate=f"<b>%{{x}}</b><br>Gasto Real: {sim}%{{y:,.2f}}<extra></extra>",
            ))
            fig_mens.add_trace(go.Scatter(
                name="Gasto Acumulado",
                x=df_m["Mes"],
                y=df_m["Gasto Acum."],
                mode="lines+markers",
                yaxis="y2",
                line=dict(color="#ef4444", width=2.4),
                marker=dict(size=6),
                hovertemplate=f"<b>%{{x}}</b><br>Acumulado: {sim}%{{y:,.2f}}<extra></extra>",
            ))
            st.markdown(
                f'<div style="text-align:center; font-size:15px; font-weight:800; color:#0f294a; margin:2px 0 8px 0;">'
                f'Presupuesto vs. Gasto Real Mensual ({sel_anio})</div>'
                f'<div style="display:flex; justify-content:center; align-items:center; flex-wrap:wrap; gap:18px; margin-bottom:6px; font-size:12px; font-weight:600; color:#334155;">'
                f'<span style="display:inline-flex; align-items:center; gap:6px; white-space:nowrap;">'
                f'<span style="width:12px; height:12px; border-radius:3px; background:#cbd5e1; display:inline-block;"></span>Presupuesto Mensual</span>'
                f'<span style="display:inline-flex; align-items:center; gap:6px; white-space:nowrap;">'
                f'<span style="width:12px; height:12px; border-radius:3px; background:#0284c7; display:inline-block;"></span>Gasto Real</span>'
                f'<span style="display:inline-flex; align-items:center; gap:6px; white-space:nowrap;">'
                f'<span style="position:relative; width:18px; height:3px; background:#ef4444; border-radius:2px; display:inline-flex; align-items:center; justify-content:center;">'
                f'<span style="width:7px; height:7px; border-radius:50%; background:#ef4444; display:inline-block;"></span></span>Gasto Acumulado</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            fig_mens.update_layout(
                barmode="group",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                height=330,
                margin=dict(l=46, r=46, t=14, b=32),
                xaxis=dict(showgrid=False, showline=True, linecolor="#0284c7"),
                yaxis=dict(title=f"Mensual ({sim})", showgrid=True, gridcolor="#e2e8f0", rangemode="nonnegative"),
                yaxis2=dict(title=f"Acumulado ({sim})", overlaying="y", side="right", showgrid=False, rangemode="nonnegative"),
                showlegend=False,
            )
            st.plotly_chart(fig_mens, use_container_width=True)

    with c_mid2:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            pc = res["por_categoria"]
            if pc:
                labels_c = list(pc.keys())
                vals_c = list(pc.values())
                fig_cat = go.Figure(data=[go.Pie(
                    labels=labels_c,
                    values=vals_c,
                    hole=0.55,
                    marker=dict(colors=["#0284c7", "#0f294a", "#f59e0b", "#10b981", "#8b5cf6", "#ef4444", "#64748b"]),
                    textinfo="percent",
                    hovertemplate=f"<b>%{{label}}</b><br>{sim}%{{value:,.2f}} (%{{percent}})<extra></extra>",
                )])
                fig_cat.update_layout(
                    title=dict(text=f"<b>Desglose por Categoría ({sel_mes})</b>", x=0.5, xanchor="center", font=dict(color="#0f294a", size=14.5)),
                    paper_bgcolor="rgba(0,0,0,0)",
                    height=370,
                    margin=dict(l=12, r=12, t=54, b=60),
                    legend=dict(orientation="h", yanchor="top", y=-0.05, xanchor="center", x=0.5, font=dict(size=10.5)),
                )
                st.plotly_chart(fig_cat, use_container_width=True)
            else:
                st.markdown(f"**Desglose por Categoría ({sel_mes})**")
                st.info("Sin gastos registrados en el periodo seleccionado.")

    # =========================================================================
    # 5. TOP 10 EQUIPOS / ÁREAS MÁS COSTOSOS
    # =========================================================================
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        t_h1, t_h2 = st.columns([2.2, 1.0], vertical_alignment="center")
        t_h1.markdown(f"**🏭 Ranking de Costos ({sel_mes} {sel_anio})**")
        vista_top = t_h2.radio("Agrupar por", ["Por Equipo", "Por Área"], horizontal=True, label_visibility="collapsed", key="cc_top_vista")
        datos_top = res["por_equipo"] if vista_top == "Por Equipo" else res["por_area"]
        if datos_top:
            df_top = pd.DataFrame(datos_top, columns=["Elemento", "Monto"]).sort_values("Monto", ascending=True)
            fig_top = go.Figure(go.Bar(
                x=df_top["Monto"],
                y=df_top["Elemento"],
                orientation="h",
                marker_color="#0f294a",
                text=[_fmt_money(v, sim) for v in df_top["Monto"]],
                textposition="outside",
            ))
            max_m = max(1.0, float(df_top["Monto"].max()))
            fig_top.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                height=max(260, min(420, 100 + len(df_top) * 32)),
                margin=dict(l=20, r=70, t=20, b=32),
                xaxis=dict(range=[0, max_m * 1.22], title=f"Costo Total ({sim} {mon})", showgrid=True, gridcolor="#e2e8f0"),
                yaxis=dict(title=""),
            )
            st.plotly_chart(fig_top, use_container_width=True)
        else:
            st.info("No hay costos acumulados para mostrar en el ranking de este periodo.")

    # =========================================================================
    # 6. GESTIÓN: GASTOS EXTERNOS, PRESUPUESTO/MONEDA/TARIFAS Y LIBRO DETALLADO
    # =========================================================================
    tab_gastos, tab_pres, tab_libro = st.tabs([
        "➕ Registrar Gasto / Factura Externa",
        "⚙️ Presupuesto, Moneda y Tarifas por Técnico",
        "📋 Libro Detallado de Costos",
    ])

    with tab_gastos:
        if can_edit:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown("**Registrar Factura, Contratista o Material Directo**")
                g1, g2, g3, g4 = st.columns([1.0, 1.3, 1.2, 1.1])
                g_fecha = g1.date_input("Fecha *", value=hoy, key="cc_g_fecha")
                g_cat = g2.selectbox(
                    "Categoría *",
                    [c for c in db_module.CATEGORIAS_GASTO if c != "Mano de Obra Interna"],
                    index=1,
                    key="cc_g_cat",
                )
                g_area = g3.selectbox("Área", ["General"] + base_areas, key="cc_g_area")
                g_tipo = g4.selectbox("Tipo de Trabajo", ["Correctivo", "Preventivo", "Mejora"], key="cc_g_tipo")

                eqs_g_area = (cfg.get("equiposPorArea") or {}).get(g_area, []) if g_area != "General" else []
                eq_opts = ["General"] + [e["nombre"] for e in eqs_g_area]
                g5, g6, g7, g8 = st.columns([1.3, 1.1, 1.0, 1.0])
                g_eq = g5.selectbox("Equipo", eq_opts, key="cc_g_eq")
                g_prov = g6.text_input("Proveedor / Contratista", placeholder="Ej. Servicios Técnicos S.A.", key="cc_g_prov")
                g_fac = g7.text_input("Nro. Factura / OC", placeholder="Ej. FAC-2026-089", key="cc_g_fac")
                g_monto = g8.number_input(f"Monto ({sim} {mon}) *", min_value=0.0, step=10.0, value=0.0, key="cc_g_monto")

                g9, g10 = st.columns([3.2, 1.0], vertical_alignment="bottom")
                g_desc = g9.text_input("Descripción del Gasto *", placeholder="Ej. Calibración anual de balanzas analíticas / Reparación de bobinado...", key="cc_g_desc")
                if g10.button("💾 Registrar Gasto", type="primary", use_container_width=True, key="btn_cc_add_gasto"):
                    cod_eq_g = next((e.get("codigo", "") for e in eqs_g_area if e["nombre"] == g_eq), "")
                    ok_g, msg_g = db_module.add_gasto_mantenimiento({
                        "fecha": g_fecha.strftime("%Y-%m-%d"),
                        "area": g_area,
                        "equipo": g_eq,
                        "codigo_equipo": cod_eq_g,
                        "categoria": g_cat,
                        "tipo_tarea": g_tipo,
                        "proveedor": g_prov,
                        "factura": g_fac,
                        "descripcion": g_desc,
                        "monto": g_monto,
                        "usuario": (user or {}).get("name", ""),
                    })
                    if ok_g:
                        st.session_state["cc_feedback_msg"] = f"✅ {msg_g}"
                        st.rerun()
                    else:
                        st.error(msg_g)
        else:
            st.info("🔒 Solo Mantenimiento o Administradores pueden registrar gastos externos.")

        gastos_reg = db_module.get_gastos_mantenimiento(anio=sel_anio, mes=sel_mes, area=sel_area, limite=200)
        if gastos_reg:
            st.markdown(f"**Gastos Externos Registrados ({len(gastos_reg)}):**")
            df_gr = pd.DataFrame([
                {
                    "ID": g["id"],
                    "Fecha": g["fecha"],
                    "Categoría": g["categoria"],
                    "Área": g["area"],
                    "Equipo": g["equipo"],
                    "Proveedor": g["proveedor"] or "-",
                    "Factura": g["factura"] or "-",
                    "Descripción": g["descripcion"],
                    f"Monto ({sim})": round(float(g["monto"]), 2),
                }
                for g in gastos_reg
            ])
            st.dataframe(df_gr, use_container_width=True, hide_index=True)

            if is_admin:
                d_c1, d_c2 = st.columns([2.2, 0.9], vertical_alignment="bottom")
                del_gid = d_c1.selectbox(
                    "Eliminar gasto registrado",
                    [g["id"] for g in gastos_reg],
                    format_func=lambda gid: next((f"#{g['id']} • {g['fecha']} • {g['descripcion']} ({_fmt_money(g['monto'], sim)})" for g in gastos_reg if g["id"] == gid), str(gid)),
                    key="cc_del_gid",
                )
                if d_c2.button("🗑️ Eliminar", use_container_width=True, key="btn_cc_del_gasto"):
                    db_module.delete_gasto_mantenimiento(del_gid)
                    st.session_state["cc_feedback_msg"] = f"🗑️ Gasto #{del_gid} eliminado."
                    st.rerun()
        else:
            st.caption("No hay gastos externos registrados para este filtro.")

    with tab_pres:
        if not is_admin:
            st.info("🔒 Solo los Administradores pueden modificar el presupuesto anual, la moneda y las tarifas por hora.")
        else:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown(f"**⚙️ Configuración Económica — Año {sel_anio}**")
                mon_keys = list(db_module.MONEDAS_PORTAL.keys()) + ["OTRA"]
                cur_mon = pres["moneda"] if pres["moneda"] in db_module.MONEDAS_PORTAL else "OTRA"

                def _on_change_moneda(anio_k=sel_anio):
                    m_new = st.session_state.get(f"cc_mon_{anio_k}", "USD")
                    if m_new in db_module.MONEDAS_PORTAL:
                        st.session_state[f"cc_sim_{anio_k}"] = db_module.MONEDAS_PORTAL[m_new]

                p1, p2, p3, p4 = st.columns([1.0, 0.9, 1.3, 1.2])
                sel_mon = p1.selectbox(
                    "Moneda Principal",
                    mon_keys,
                    index=mon_keys.index(cur_mon),
                    on_change=_on_change_moneda,
                    key=f"cc_mon_{sel_anio}",
                )
                sim_def = db_module.MONEDAS_PORTAL.get(sel_mon, pres["simbolo"]) if sel_mon != "OTRA" else pres["simbolo"]
                if f"cc_sim_{sel_anio}" not in st.session_state:
                    st.session_state[f"cc_sim_{sel_anio}"] = sim_def
                inp_sim = p2.text_input("Símbolo", max_chars=5, key=f"cc_sim_{sel_anio}")
                inp_anual = p3.number_input(
                    f"Presupuesto Anual ({inp_sim})",
                    min_value=0.0,
                    step=1000.0,
                    value=float(pres["monto_anual"]),
                    key=f"cc_pres_anual_{sel_anio}",
                )
                inp_tar_def = p4.number_input(
                    f"Tarifa Hora Estándar ({inp_sim}/h)",
                    min_value=0.0,
                    step=1.0,
                    value=float(pres["tarifa_default"]),
                    help="Se usa cuando un técnico no tiene tarifa individual configurada.",
                    key=f"cc_tar_def_{sel_anio}",
                )

                usar_mensual_custom = st.checkbox("Personalizar presupuesto mes a mes (opcional)", value=False, key=f"cc_custom_m_{sel_anio}")
                mensual_in = None
                if usar_mensual_custom:
                    mensual_in = {}
                    cols_m1 = st.columns(6)
                    for idx_m, m_nom in enumerate(logic_module.NOMBRES_MESES[:6]):
                        mensual_in[m_nom] = cols_m1[idx_m].number_input(
                            m_nom, min_value=0.0, step=100.0, value=float(pres["mensual"].get(m_nom, 0.0)), key=f"cc_m_{sel_anio}_{m_nom}"
                        )
                    cols_m2 = st.columns(6)
                    for idx_m, m_nom in enumerate(logic_module.NOMBRES_MESES[6:]):
                        mensual_in[m_nom] = cols_m2[idx_m].number_input(
                            m_nom, min_value=0.0, step=100.0, value=float(pres["mensual"].get(m_nom, 0.0)), key=f"cc_m_{sel_anio}_{m_nom}"
                        )

                rec_cur = pres.get("recargos") or {}
                st.markdown("**⏰ Recargos por Horas Extras y Fines de Semana (%)**")
                st.caption(
                    "Se aplican automáticamente sobre la tarifa base de cada técnico según el día y horario real de cada OT cerrada."
                )
                r1, r2, r3, r4, r5 = st.columns(5)
                inp_sab_am = r1.number_input(
                    "Sábado AM (%)",
                    min_value=0.0, max_value=300.0, step=5.0,
                    value=float(rec_cur.get("sabado_am_pct", 30.0)),
                    help="Recargo los sábados antes de la hora de corte (ej. +30%).",
                    key=f"cc_sab_am_{sel_anio}",
                )
                inp_corte_sab = r2.selectbox(
                    "Corte Sábado",
                    list(range(8, 22)),
                    index=max(0, min(13, int(rec_cur.get("hora_corte_sabado", 12)) - 8)),
                    format_func=lambda h: f"{h:02d}:00",
                    help="A partir de esta hora del sábado aplica el recargo de Sábado PM.",
                    key=f"cc_corte_sab_{sel_anio}",
                )
                inp_sab_pm = r3.number_input(
                    "Sábado PM (%)",
                    min_value=0.0, max_value=300.0, step=5.0,
                    value=float(rec_cur.get("sabado_pm_pct", 100.0)),
                    help="Recargo los sábados desde la hora de corte en adelante (ej. +100%).",
                    key=f"cc_sab_pm_{sel_anio}",
                )
                inp_dom = r4.number_input(
                    "Domingo (%)",
                    min_value=0.0, max_value=300.0, step=5.0,
                    value=float(rec_cur.get("domingo_pct", 100.0)),
                    help="Recargo los domingos durante todo el día (ej. +100%).",
                    key=f"cc_dom_{sel_anio}",
                )
                inp_lv_ext = r5.number_input(
                    "Extras L–V (%)",
                    min_value=0.0, max_value=300.0, step=5.0,
                    value=float(rec_cur.get("extra_lv_pct", 35.0)),
                    help="Recargo de Lunes a Viernes fuera de 08:00–17:00 (0% = sin recargo).",
                    key=f"cc_lv_ext_{sel_anio}",
                )

                if st.button("💾 Guardar Presupuesto, Moneda y Recargos", type="primary", use_container_width=True, key=f"btn_save_pres_{sel_anio}"):
                    mon_final = inp_sim if sel_mon == "OTRA" else sel_mon
                    ok_p, msg_p = db_module.save_presupuesto_anio(
                        anio=sel_anio,
                        moneda=mon_final,
                        simbolo=inp_sim,
                        tarifa_default=inp_tar_def,
                        monto_anual=inp_anual,
                        mensual_dict=mensual_in,
                        recargos_dict={
                            "sabado_am_pct": float(inp_sab_am),
                            "hora_corte_sabado": int(inp_corte_sab),
                            "sabado_pm_pct": float(inp_sab_pm),
                            "domingo_pct": float(inp_dom),
                            "extra_lv_pct": float(inp_lv_ext),
                        },
                    )
                    if ok_p:
                        st.session_state["cc_feedback_msg"] = f"✅ {msg_p}"
                        st.rerun()

            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown(f"**👷 Tarifa por Hora Individual por Técnico ({sim}/h — Tarifa Base)**")
                st.caption(
                    f"Si dejas `0.00`, se aplica la tarifa estándar (`{sim}{float(pres['tarifa_default']):.2f}/h`). "
                    f"Recargos activos: **Sáb AM +{inp_sab_am:g}%** (hasta {inp_corte_sab:02d}:00) • "
                    f"**Sáb PM +{inp_sab_pm:g}%** • **Dom +{inp_dom:g}%**."
                )
                tecs_all = db_module.get_tecnicos_planta(solo_activos=False)
                if tecs_all:
                    nuevas_tarifas = {}
                    for t in tecs_all:
                        tc1, tc2, tc3 = st.columns([2.1, 1.5, 1.0], vertical_alignment="center")
                        t_base_v = float(t.get("tarifa_hora") or 0.0)
                        t_ef = t_base_v if t_base_v > 0 else float(pres["tarifa_default"])
                        t_sab = t_ef * (1.0 + inp_sab_am / 100.0)
                        t_dom = t_ef * (1.0 + inp_dom / 100.0)
                        tc1.markdown(f"• **{t['nombre']}** ({'🟢 Activo' if t['activo'] else '⚪ Inactivo'})")
                        tc2.caption(
                            f"{t['especialidad']} • Sáb AM: **{sim}{t_sab:.2f}/h** • Dom/Sáb PM: **{sim}{t_dom:.2f}/h**"
                        )
                        nuevas_tarifas[t["id"]] = tc3.number_input(
                            f"Tarifa ({sim}/h)",
                            min_value=0.0,
                            step=1.0,
                            value=t_base_v,
                            label_visibility="collapsed",
                            key=f"cc_tar_tec_{t['id']}",
                        )
                    if st.button("💾 Guardar Tarifas de Técnicos", type="primary", use_container_width=True, key="btn_save_tarifas_tecs"):
                        for t in tecs_all:
                            db_module.save_tecnico_planta(
                                nombre=t["nombre"],
                                especialidad=t["especialidad"],
                                turno=t["turno"],
                                activo=t["activo"],
                                ausencias=t.get("ausencias") or [],
                                tecnico_id=t["id"],
                                tarifa_hora=nuevas_tarifas[t["id"]],
                            )
                        st.session_state["cc_feedback_msg"] = "✅ Tarifas individuales por técnico actualizadas."
                        st.rerun()
                else:
                    st.info("No hay técnicos registrados todavía.")

    with tab_libro:
        libro = res["libro"]
        if libro:
            df_lib = pd.DataFrame(libro)
            st.dataframe(df_lib, use_container_width=True, hide_index=True)
            if charts_module is not None:
                st.download_button(
                    f"📥 Descargar Libro de Costos ({sel_mes} {sel_anio}) en Excel (.xlsx)",
                    data=charts_module.build_excel_buffer(list(df_lib.columns), df_lib.values.tolist(), "Costos_Mantenimiento"),
                    file_name=f"Control_Costos_{sel_mes}_{sel_anio}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="cc_dl_libro_xlsx",
                )
        else:
            st.info("Aún no hay costos registrados (Mano de Obra, Repuestos o Gastos Externos) para este periodo.")
