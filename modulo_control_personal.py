"""
Energy & Control — Módulo Streamlit de Control de Personal de Mantenimiento (Técnicos)
Archivo: modulo_control_personal.py

Funcionalidades:
  - Filtros dinámicos: Año, Mes, Técnico, Área y Tipo de Tarea.
  - 4 Tarjetas KPI: Técnicos en Plantilla, Horas-Hombre (HH), OTs Cerradas y Calidad Media (% y ★).
  - Gráfica Radar ("¿Cómo va tu equipo?"): % Preventivo, % OTs Cerradas, % Calidad y % Con Responsable.
  - Comparativo de Técnicos: % Preventivo por técnico, Horas-Hombre / OTs cerradas, y Reparto por Turno y Especialidad.
  - Semáforo en vivo ("¿Quién está libre?"): OTs abiertas, PMs hoy, MTTR promedio, estado (LIBRE / OCUPADO / AUSENTE) y alertas PRL.
  - Ficha Ampliada del Técnico + Certificaciones / PRL con alertas de vencimiento (< 30 días / vencidas) + Historial individual descargable en Excel.
"""

from __future__ import annotations

import re
from datetime import date, datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import modulo_asistencia_extras


def _parse_horas_tiempo_total(tiempo_str: str) -> float:
    """Convierte '2h 30m', '1.5 hrs', '45m' -> horas decimales."""
    s = str(tiempo_str or "").strip().lower()
    if not s:
        return 0.0
    m_hm = re.search(r"(\d+(?:\.\d+)?)\s*h(?:rs?)?\s*(\d+)?\s*m?", s)
    if m_hm:
        hrs = float(m_hm.group(1))
        mins = float(m_hm.group(2)) if m_hm.group(2) else 0.0
        return round(hrs + mins / 60.0, 2)
    m_m = re.search(r"(\d+(?:\.\d+)?)\s*m", s)
    if m_m:
        return round(float(m_m.group(1)) / 60.0, 2)
    m_num = re.search(r"(\d+(?:\.\d+)?)", s)
    return round(float(m_num.group(1)), 2) if m_num else 0.0


def _norm_nombre(s: str) -> str:
    return " ".join(str(s or "").strip().lower().split())


def _match_tecnico(nombre_registro: str, nombre_tecnico: str) -> bool:
    nr = _norm_nombre(nombre_registro)
    nt = _norm_nombre(nombre_tecnico)
    if not nr or not nt:
        return False
    return (nr == nt) or (nt in nr) or (nr in nt)


def _estado_certificacion(venc_str: str, hoy: date) -> tuple[str, int | None]:
    """Retorna (etiqueta_estado, dias_restantes)."""
    s = str(venc_str or "").strip()[:10]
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


def _esta_ausente_hoy(tec_obj: dict, hoy_iso: str) -> bool:
    for a in (tec_obj.get("ausencias") or []):
        if isinstance(a, str) and a[:10] == hoy_iso:
            return True
        if isinstance(a, dict):
            d1 = str(a.get("desde") or "")[:10]
            d2 = str(a.get("hasta") or d1)[:10]
            if d1 and d1 <= hoy_iso <= d2:
                return True
    return False


def render_control_personal_tab(db_module, logic_module, charts_module=None, is_admin: bool = False, user: dict | None = None, w_perm: dict | None = None) -> None:
    st.subheader("👷 Control de Personal de Mantenimiento")
    wp = w_perm or {}
    ver_cp_kpis_rad = wp.get("cp_kpis_radar", True)
    ver_cp_carga = wp.get("cp_carga_hh", True)
    ver_cp_sem = wp.get("cp_semaforo", True)
    ver_cp_asist = wp.get("cp_asistencia", True)
    ver_cp_ficha = wp.get("cp_ficha_prl_hist", True)
    ver_cp_exp = wp.get("cp_exportar", True) and wp.get("_allow_export_global", True)
    if not any([ver_cp_kpis_rad, ver_cp_carga, ver_cp_sem, ver_cp_asist, ver_cp_ficha]):
        st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")
        return

    hoy = date.today()
    hoy_iso = hoy.strftime("%Y-%m-%d")

    cfg = db_module.get_config()
    matriz = db_module.get_matriz_solicitudes()
    anios_disp = db_module.get_anios_disponibles(matriz)
    base_areas = list((cfg.get("equiposPorArea") or {}).keys())
    tecnicos_all = db_module.get_tecnicos_planta(solo_activos=False)
    tecnicos_activos = [t for t in tecnicos_all if int(t.get("activo", 1)) == 1]

    if st.session_state.get("cp_feedback_msg"):
        st.success(st.session_state.pop("cp_feedback_msg"))
    if st.session_state.get("cp_error_msg"):
        st.error(st.session_state.pop("cp_error_msg"))

    # =========================================================================
    # 1. FILTROS DINÁMICOS SUPERIORES
    # =========================================================================
    cur_y = str(hoy.year)
    idx_y = anios_disp.index(cur_y) if cur_y in anios_disp else max(0, len(anios_disp) - 1)
    nombres_tecs = [t["nombre"] for t in tecnicos_all]

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        f1, f2, f3, f4, f5 = st.columns([0.85, 0.95, 1.4, 1.2, 1.1])
        sel_anio = f1.selectbox("Año", anios_disp, index=idx_y, key="cp_anio")
        sel_mes = f2.selectbox("Mes", ["Todos"] + logic_module.NOMBRES_MESES, key="cp_mes")
        sel_tec = f3.selectbox("Técnico", ["Todos"] + nombres_tecs, key="cp_tec")
        sel_area = f4.selectbox("Área", ["Todas"] + base_areas, key="cp_area")
        sel_tipo = f5.selectbox("Tipo de Tarea", ["Todos", "Preventivo", "Correctivo", "Mejora"], key="cp_tipo")

    # =========================================================================
    # 2. CARGA Y FILTRADO DE DATOS OPERATIVOS (TICKETS, CHECKLISTS, PLAN)
    # =========================================================================
    tkts_abiertos_all = db_module.get_tickets("Abierto")
    tkts_cerrados_all = db_module.get_tickets("Cerrado")
    checklists_all = db_module.get_checklist_ejecuciones(limite=500)
    plan_items_anio = db_module.get_plan_items(sel_anio)

    def _match_tkt_filt(t: dict, aplicar_tec: bool = True) -> bool:
        if str(t.get("anio")) != str(sel_anio):
            return False
        if sel_mes != "Todos" and t.get("mes") != sel_mes:
            return False
        if sel_area != "Todas" and t.get("area") != sel_area:
            return False
        if sel_tipo != "Todos" and (t.get("tipo_tarea") or "") != sel_tipo:
            return False
        if aplicar_tec and sel_tec != "Todos":
            if not _match_tecnico(t.get("tecnico") or "", sel_tec):
                return False
        return True

    tkts_cerr_filt = [t for t in tkts_cerrados_all if _match_tkt_filt(t, aplicar_tec=True)]
    tkts_ab_filt = [t for t in tkts_abiertos_all if _match_tkt_filt(t, aplicar_tec=False)]

    chks_filt = []
    for x in checklists_all:
        if str(x.get("anio")) != str(sel_anio):
            continue
        if sel_mes != "Todos" and x.get("mes") != sel_mes:
            continue
        if sel_area != "Todas" and x.get("area") != sel_area:
            continue
        if sel_tipo not in ("Todos", "Preventivo"):
            continue
        if sel_tec != "Todos" and not _match_tecnico(x.get("tecnico") or "", sel_tec):
            continue
        chks_filt.append(x)

    # =========================================================================
    # 3. CÁLCULO DE KPIs GLOBALES Y CALIDAD AUTOMÁTICA
    # =========================================================================
    res_asist_hoy_list = db_module.get_resumen_asistencia_dia(hoy_iso)
    asist_hoy_map = {int(r["tecnico_id"]): r for r in res_asist_hoy_list}
    ausentes_hoy = [
        t for t in tecnicos_activos
        if _esta_ausente_hoy(t, hoy_iso)
        or (asist_hoy_map.get(int(t["id"]), {}).get("estado_codigo") == "Sin marcaje")
    ]
    n_plantilla = len(tecnicos_activos)

    horas_tkts = sum(_parse_horas_tiempo_total(t.get("tiempo_total", "")) for t in tkts_cerr_filt)
    # Sumar horas estimadas de checklists PM sin ticket asociado para no duplicar
    horas_chks_extra = sum(2.0 for x in chks_filt if not (x.get("ticket_codigo") or "").strip())
    total_hh = round(horas_tkts + horas_chks_extra, 1)

    n_cerradas = len(tkts_cerr_filt)
    n_abiertas = len(tkts_ab_filt) if sel_tec == "Todos" else sum(
        1 for it in plan_items_anio
        if it.get("estado") != "Ejecutado" and _match_tecnico(it.get("tecnico_slot") or "", sel_tec)
    )
    pct_cerradas = round((n_cerradas / (n_cerradas + n_abiertas)) * 100.0, 1) if (n_cerradas + n_abiertas) > 0 else 100.0

    n_prev_cerr = sum(1 for t in tkts_cerr_filt if t.get("tipo_tarea") == "Preventivo") + sum(
        1 for x in chks_filt if not (x.get("ticket_codigo") or "").strip()
    )
    tot_trabajos_cerr = n_cerradas + sum(1 for x in chks_filt if not (x.get("ticket_codigo") or "").strip())
    pct_preventivo = round((n_prev_cerr / tot_trabajos_cerr) * 100.0, 1) if tot_trabajos_cerr > 0 else 0.0

    # % Con Responsable asignado
    con_resp = sum(1 for t in tkts_cerr_filt if (t.get("tecnico") or "").strip())
    pct_con_resp = round((con_resp / n_cerradas) * 100.0, 1) if n_cerradas > 0 else 100.0

    # Calidad automática: % Checklists "Conforme" + penalización leve si hay equipos con múltiples correctivos
    if chks_filt:
        conf_n = sum(1 for x in chks_filt if (x.get("resultado") or "Conforme") == "Conforme")
        calidad_chk = (conf_n / len(chks_filt)) * 100.0
    else:
        calidad_chk = 92.0 if n_cerradas > 0 else 100.0

    # Penalización por reincidencia de correctivos en el mismo equipo dentro del periodo
    corr_por_eq: dict[str, int] = {}
    for t in tkts_cerr_filt:
        if t.get("tipo_tarea") == "Correctivo" and (t.get("equipo") or "").strip():
            k_eq = _norm_nombre(t["equipo"])
            corr_por_eq[k_eq] = corr_por_eq.get(k_eq, 0) + 1
    reincidencias = sum(max(0, c - 1) for c in corr_por_eq.values())
    penal_reinc = min(20.0, reincidencias * 3.5)
    pct_calidad = round(max(50.0, min(100.0, calidad_chk - penal_reinc)), 1)
    estrellas = round(1.0 + (pct_calidad / 100.0) * 4.0, 1)

    # Contar certificaciones vencidas o por vencer (< 30 días)
    certs_vencidas = 0
    certs_por_vencer = 0
    for t in tecnicos_activos:
        for cert in (t.get("certificaciones") or []):
            _, d_rem = _estado_certificacion(cert.get("vencimiento", ""), hoy)
            if d_rem is not None:
                if d_rem < 0:
                    certs_vencidas += 1
                elif d_rem <= 30:
                    certs_por_vencer += 1

    if ver_cp_kpis_rad:
        # 4 Tarjetas KPI responsivas
        kpi_cards = [
            ("👷 Técnicos en Plantilla", f"{n_plantilla}", "activos", f"{len(ausentes_hoy)} ausente(s) hoy • {len(tecnicos_all)} total", "#0f294a"),
            ("⏱️ Horas-Hombre (HH)", f"{total_hh:,.1f}", "hrs", f"Periodo: {sel_mes} {sel_anio}", "#0284c7"),
            ("✅ OTs Cerradas", f"{n_cerradas}", "OTs", f"Tasa de cierre: {pct_cerradas:.0f}%", "#16a34a"),
            ("⭐ Calidad Media", f"{estrellas:.1f} / 5.0", f"({pct_calidad:.0f}%)", f"Reincidencias: {reincidencias} • Checklists: {len(chks_filt)}", "#d97706" if pct_calidad < 85 else "#059669"),
        ]
        cards_html = "".join(
            f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
            f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
            f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px;">{lbl}</div>'
            f'<div style="color:#0f172a; font-size:1.45rem; font-weight:800; line-height:1.15; white-space:nowrap;">'
            f'{val} <span style="font-size:0.84rem; font-weight:600; color:#475569;">{unit}</span></div>'
            f'<div style="color:#059669; font-size:0.76rem; font-weight:600; margin-top:6px;">{sub}</div>'
            f'</div>'
            for lbl, val, unit, sub, col in kpi_cards
        )
        st.markdown(
            f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); '
            f'gap:12px; margin:6px 0 14px 0;">{cards_html}</div>',
            unsafe_allow_html=True,
        )

        if certs_vencidas > 0 or certs_por_vencer > 0:
            st.warning(
                f"⚠️ **Alerta de Certificaciones / PRL:** hay **{certs_vencidas} certificación(es) vencida(s)** "
                f"y **{certs_por_vencer} por vencer en los próximos 30 días**. Revísalas en la sección **Directorio y Certificaciones** abajo."
            )


    # =========================================================================
    # 4. MÉTRICAS POR TÉCNICO (PARA GRÁFICAS Y SEMÁFORO DE DISPONIBILIDAD)
    # =========================================================================
    stats_tecs = []
    for t in tecnicos_all:
        tnom = t["nombre"]
        t_cerr = [tk for tk in tkts_cerrados_all if _match_tkt_filt(tk, aplicar_tec=False) and _match_tecnico(tk.get("tecnico") or "", tnom)]
        t_chks = [ck for ck in checklists_all if str(ck.get("anio")) == str(sel_anio) and (sel_mes == "Todos" or ck.get("mes") == sel_mes) and _match_tecnico(ck.get("tecnico") or "", tnom)]
        t_hh = round(sum(_parse_horas_tiempo_total(tk.get("tiempo_total", "")) for tk in t_cerr) + sum(2.0 for ck in t_chks if not (ck.get("ticket_codigo") or "").strip()), 1)
        t_prev = sum(1 for tk in t_cerr if tk.get("tipo_tarea") == "Preventivo") + sum(1 for ck in t_chks if not (ck.get("ticket_codigo") or "").strip())
        t_corr = sum(1 for tk in t_cerr if tk.get("tipo_tarea") == "Correctivo")
        t_tot = len(t_cerr) + sum(1 for ck in t_chks if not (ck.get("ticket_codigo") or "").strip())
        t_pct_prev = round((t_prev / t_tot) * 100.0, 1) if t_tot > 0 else 0.0
        t_mttr = round(sum(_parse_horas_tiempo_total(tk.get("tiempo_total", "")) for tk in t_cerr if tk.get("tipo_tarea") == "Correctivo") / t_corr, 2) if t_corr > 0 else 0.0

        # Trabajos pendientes / agendados hoy (Tickets abiertos asignados + PMs)
        tkts_ab_t = [tk for tk in tkts_abiertos_all if _match_tecnico(tk.get("tecnico_asignado") or "", tnom)]
        pms_pend = [it for it in plan_items_anio if it.get("estado") != "Ejecutado" and _match_tecnico(it.get("tecnico_slot") or "", tnom)]
        pms_hoy = [it for it in pms_pend if (it.get("fecha_programada") or "").strip()[:10] == hoy_iso]
        aus_hoy = _esta_ausente_hoy(t, hoy_iso)

        asist_t = asist_hoy_map.get(int(t["id"])) or {}
        est_asist_c = asist_t.get("estado_codigo", "")
        if not int(t.get("activo", 1)):
            disp_lbl = "⚪ INACTIVO"
        elif aus_hoy:
            disp_lbl = "🏖️ AUSENTE (Justif.)"
        elif est_asist_c == "Salida sin registrar":
            disp_lbl = "⚠️ SALIDA SIN REG."
        elif est_asist_c == "Sin marcaje":
            disp_lbl = "🔴 SIN MARCAJE (Ausente)"
        elif len(tkts_ab_t) > 0 or len(pms_hoy) > 0:
            partes_oc = []
            if len(tkts_ab_t) > 0:
                partes_oc.append(f"{len(tkts_ab_t)} OT")
            if len(pms_hoy) > 0:
                partes_oc.append(f"{len(pms_hoy)} PM hoy")
            pref_en = "🟢 " if est_asist_c == "En planta" else "🟡 "
            disp_lbl = f"{pref_en}OCUPADO ({' + '.join(partes_oc)})"
        elif est_asist_c == "En planta":
            disp_lbl = f"🟢 LIBRE EN PLANTA (ent. {asist_t.get('hora_entrada', '')})"
        elif est_asist_c == "Completado":
            disp_lbl = "✅ TURNO COMPLETADO"
        else:
            disp_lbl = "🟢 LIBRE"

        # Estado PRL
        certs_t = t.get("certificaciones") or []
        v_cnt = sum(1 for c in certs_t if (_estado_certificacion(c.get("vencimiento", ""), hoy)[1] or 999) < 0)
        pv_cnt = sum(1 for c in certs_t if 0 <= (_estado_certificacion(c.get("vencimiento", ""), hoy)[1] or 999) <= 30)
        prl_lbl = f"🔴 {v_cnt} vencida(s)" if v_cnt > 0 else (f"🟡 {pv_cnt} por vencer" if pv_cnt > 0 else (f"🟢 {len(certs_t)} al día" if certs_t else "⚪ Sin cargar"))

        stats_tecs.append({
            "id": t["id"],
            "Técnico": tnom,
            "Especialidad": t.get("especialidad", "Multidisciplinario"),
            "Turno": t.get("turno", "Diurno 08:00-17:00"),
            "Activo": bool(t.get("activo", 1)),
            "OTs Cerradas": len(t_cerr),
            "PMs / Checklists": t_prev,
            "Correctivos": t_corr,
            "Horas-Hombre": t_hh,
            "% Preventivo": t_pct_prev,
            "MTTR (hrs)": t_mttr,
            "OTs Abiertas": len(tkts_ab_t),
            "PMs Pendientes": len(pms_pend),
            "PMs Hoy": len(pms_hoy),
            "Disponibilidad": disp_lbl,
            "Certificaciones PRL": prl_lbl,
        })

    df_tecs = pd.DataFrame(stats_tecs) if stats_tecs else pd.DataFrame()

    if ver_cp_kpis_rad:
        # =========================================================================
        # 5. GRÁFICA RADAR ("¿CÓMO VA TU EQUIPO?") + % PREVENTIVO POR TÉCNICO
        # =========================================================================
        c_g1, c_g2 = st.columns([1.0, 1.15])

        with c_g1:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                cats_lbl = [
                    f"% Preventivo<br><b>{pct_preventivo:.0f}%</b>",
                    f"% OTs Cerradas<br><b>{pct_cerradas:.0f}%</b>",
                    f"Calidad<br><b>{pct_calidad:.0f}%</b>",
                    f"% Responsable<br><b>{pct_con_resp:.0f}%</b>",
                ]
                vals = [pct_preventivo, pct_cerradas, pct_calidad, pct_con_resp]
                fig_rad = go.Figure()
                fig_rad.add_trace(go.Scatterpolar(
                    r=vals + [vals[0]],
                    theta=cats_lbl + [cats_lbl[0]],
                    fill="toself",
                    fillcolor="rgba(2, 132, 199, 0.22)",
                    line=dict(color="#0284c7", width=2.8),
                    marker=dict(size=8, color="#0f294a", line=dict(color="#ffffff", width=1.5)),
                    name="Desempeño",
                    hovertemplate="%{theta}: <b>%{r:.1f}%</b><extra></extra>",
                ))
                fig_rad.update_layout(
                    title=dict(text="🎯 ¿Cómo va tu equipo? (Cuanto más lleno, mejor)", font=dict(color="#0f294a", size=14)),
                    polar=dict(
                        bgcolor="#f8fafc",
                        radialaxis=dict(visible=True, range=[0, 100], ticksuffix="%", gridcolor="#cbd5e1", tickfont=dict(size=9.5, color="#64748b")),
                        angularaxis=dict(gridcolor="#cbd5e1", tickfont=dict(size=10.5, color="#0f294a")),
                    ),
                    showlegend=False,
                    paper_bgcolor="rgba(0,0,0,0)",
                    height=355,
                    margin=dict(l=72, r=72, t=58, b=38),
                )
                st.plotly_chart(fig_rad, use_container_width=True)

        with c_g2:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                if not df_tecs.empty:
                    df_prev_plot = df_tecs[df_tecs["Activo"]].sort_values("% Preventivo", ascending=True).tail(10)
                    n_pr = len(df_prev_plot)
                    w_pr = 0.42 if n_pr <= 2 else (0.55 if n_pr <= 4 else 0.65)
                    fig_prev = go.Figure(go.Bar(
                        x=df_prev_plot["% Preventivo"],
                        y=df_prev_plot["Técnico"],
                        orientation="h",
                        width=w_pr,
                        marker=dict(color="#0284c7", line=dict(color="#0369a1", width=0.8)),
                        text=[f"  <b>{v:.0f}%</b>" if v > 0 else "  <span style='color:#94a3b8;'>0%</span>" for v in df_prev_plot["% Preventivo"]],
                        textposition="outside",
                        textfont=dict(size=11.5, color="#0f294a"),
                        cliponaxis=False,
                        hovertemplate="<b>%{y}</b><br>% Preventivo: %{x:.1f}%<extra></extra>",
                    ))
                    fig_prev.update_layout(
                        title=dict(text="📊 % Preventivo por Técnico (Top 10 activos)", font=dict(color="#0f294a", size=14)),
                        barcornerradius=8,
                        xaxis=dict(range=[0, 122], title="% Preventivo", gridcolor="#e2e8f0", zerolinecolor="#cbd5e1"),
                        yaxis=dict(title="", tickfont=dict(size=11.5, color="#1e293b")),
                        plot_bgcolor="#f8fafc", paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="#334155"),
                        height=355, margin=dict(l=20, r=55, t=58, b=38),
                    )
                    st.plotly_chart(fig_prev, use_container_width=True)
                else:
                    st.info("Agrega técnicos en plantilla para ver el comparativo.")


    if ver_cp_carga:
        # =========================================================================
        # 6. CARGA DE HORAS-HOMBRE POR TÉCNICO + REPARTO POR TURNO Y ESPECIALIDAD
        # =========================================================================
        c_g3, c_g4 = st.columns([1.15, 1.0])

        with c_g3:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                if not df_tecs.empty:
                    df_hh_plot = df_tecs[df_tecs["Activo"]].sort_values("Horas-Hombre", ascending=True).tail(10)
                    n_hh = len(df_hh_plot)
                    w_hh = 0.42 if n_hh <= 2 else (0.55 if n_hh <= 4 else 0.65)
                    max_hh = max(1.0, float(df_hh_plot["Horas-Hombre"].max()))
                    fig_hh = go.Figure(go.Bar(
                        x=df_hh_plot["Horas-Hombre"],
                        y=df_hh_plot["Técnico"],
                        orientation="h",
                        width=w_hh,
                        marker=dict(color="#0f294a", line=dict(color="#0284c7", width=0.8)),
                        text=[
                            f"  <b>{h:.1f} h</b> <span style='color:#64748b;'>({o} OTs)</span>" if (h > 0 or o > 0)
                            else "  <span style='color:#94a3b8;'>0.0 h (0 OTs)</span>"
                            for h, o in zip(df_hh_plot["Horas-Hombre"], df_hh_plot["OTs Cerradas"])
                        ],
                        textposition="outside",
                        textfont=dict(size=11.5, color="#0f294a"),
                        cliponaxis=False,
                        hovertemplate="<b>%{y}</b><br>Horas-Hombre: %{x:.1f} h<extra></extra>",
                    ))
                    fig_hh.update_layout(
                        title=dict(text="⚡ Comparativo de Carga: Horas-Hombre y OTs Cerradas", font=dict(color="#0f294a", size=14)),
                        barcornerradius=8,
                        xaxis=dict(range=[0, max_hh * 1.42], title="Horas-Hombre (HH)", gridcolor="#e2e8f0", zerolinecolor="#cbd5e1"),
                        yaxis=dict(title="", tickfont=dict(size=11.5, color="#1e293b")),
                        plot_bgcolor="#f8fafc", paper_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="#334155"),
                        height=340, margin=dict(l=20, r=95, t=55, b=36),
                    )
                    st.plotly_chart(fig_hh, use_container_width=True)
                else:
                    st.info("Sin datos de carga de horas-hombre todavía.")

        with c_g4:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                if not df_tecs.empty and not df_tecs[df_tecs["Activo"]].empty:
                    df_act_t = df_tecs[df_tecs["Activo"]]
                    cnt_esp = df_act_t["Especialidad"].value_counts()
                    tot_esp = int(cnt_esp.sum())
                    vals_esp = cnt_esp.values.tolist()
                    lbls_esp = [f"{k} ({v})" for k, v in zip(cnt_esp.index.tolist(), vals_esp)]
                    txt_esp = [f"<b>{v}</b><br>{(v / tot_esp) * 100:.0f}%" for v in vals_esp]
                    fig_esp = go.Figure(go.Pie(
                        labels=lbls_esp,
                        values=vals_esp,
                        hole=0.58,
                        marker=dict(
                            colors=["#0f294a", "#0284c7", "#0ea5e9", "#10b981", "#f59e0b", "#8b5cf6"],
                            line=dict(color="#ffffff", width=2.5),
                        ),
                        text=txt_esp,
                        textinfo="text",
                        textposition="inside",
                        insidetextorientation="horizontal",
                        textfont=dict(color="#ffffff", size=11.5),
                        hovertemplate="<b>%{label}</b><br>%{percent}<extra></extra>",
                    ))
                    fig_esp.update_layout(
                        title=dict(text="🧩 Reparto de Plantilla por Especialidad", font=dict(color="#0f294a", size=14)),
                        paper_bgcolor="rgba(0,0,0,0)",
                        showlegend=True,
                        legend=dict(orientation="h", yanchor="top", y=-0.04, xanchor="center", x=0.5, font=dict(size=11)),
                        annotations=[dict(
                            text=f"<b>{tot_esp}</b><br><span style='font-size:11px;color:#64748b;'>Técnicos</span>",
                            x=0.5, y=0.5, showarrow=False, font=dict(size=15, color="#0f294a"),
                        )],
                        height=340, margin=dict(l=14, r=14, t=55, b=56),
                    )
                    st.plotly_chart(fig_esp, use_container_width=True)
                else:
                    st.info("Sin técnicos activos registrados.")

        # =========================================================================
        # 6B. GRÁFICO DE OTs SIN CERRAR POR TÉCNICO (TICKETS ABIERTOS + PMs PENDIENTES)
        # =========================================================================
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            ots_ab_data = db_module.get_ots_abiertas_por_tecnico(anio=sel_anio, mes=sel_mes)
            df_ots_ab = pd.DataFrame(ots_ab_data) if ots_ab_data else pd.DataFrame()
            if not df_ots_ab.empty and df_ots_ab["Total Sin Cerrar"].sum() > 0:
                if charts_module is not None and hasattr(charts_module, "plot_ots_abiertas_por_tecnico"):
                    fig_ots = charts_module.plot_ots_abiertas_por_tecnico(
                        df_ots_ab,
                        titulo=f"📌 OTs sin Cerrar por Técnico ({sel_mes} {sel_anio})"
                    )
                    if fig_ots is not None:
                        st.plotly_chart(fig_ots, use_container_width=True)
            else:
                st.markdown("**📌 OTs sin Cerrar por Técnico**")
                st.success(f"🎉 Sin OTs abiertas ni PMs pendientes acumulados para **{sel_mes} {sel_anio}**.")


    if ver_cp_sem:
        # =========================================================================
        # 7. SEMÁFORO EN VIVO: "¿QUIÉN ESTÁ LIBRE?"
        # =========================================================================
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown("**🚦 ¿Quién está libre hoy? — Disponibilidad, Carga y Estado PRL**")
            if not df_tecs.empty:
                cols_disp = [
                    "Técnico", "Especialidad", "Turno", "Disponibilidad",
                    "OTs Abiertas", "PMs Hoy", "PMs Pendientes", "OTs Cerradas", "Horas-Hombre",
                    "MTTR (hrs)", "Certificaciones PRL"
                ]
                st.dataframe(df_tecs[cols_disp], use_container_width=True, hide_index=True)
            else:
                st.info("No hay técnicos registrados en plantilla.")


    # =========================================================================
    # 8. DIRECTORIO, FICHA AMPLIADA, CERTIFICACIONES PRL E HISTORIAL INDIVIDUAL
    # =========================================================================
    if not (ver_cp_asist or ver_cp_ficha):
        return
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**🪪 Ficha Ampliada del Técnico, Certificaciones / PRL e Historial Individual**")

        if not tecnicos_all:
            st.info("Agrega técnicos en `➕ Activo/Área → 👷 Técnicos` para gestionar su ficha ampliada.")
            return

        tec_map = {t["id"]: t for t in tecnicos_all}
        sel_tid = st.selectbox(
            "Seleccionar técnico para ver / editar ficha",
            [t["id"] for t in tecnicos_all],
            format_func=lambda tid: f"👷 {tec_map[tid]['nombre']} — {tec_map[tid]['especialidad']} ({'Activo' if tec_map[tid]['activo'] else 'Inactivo'})",
            key="cp_ficha_tid",
        )
        t_sel = tec_map[sel_tid]

        cp_tab_defs = []
        if ver_cp_asist:
            cp_tab_defs.append(("asist", "⏱️ Asistencia (RFID/PIN) y Horas Extras"))
        if ver_cp_ficha:
            cp_tab_defs.extend([
                ("ficha", "📋 Datos Personales, RFID y Turno"),
                ("prl", "🛡️ Certificaciones y Cursos PRL"),
                ("hist", "📜 Historial de OTs y Checklists"),
            ])
        cp_tabs_objs = st.tabs([lbl for _, lbl in cp_tab_defs])
        cp_tmap = {k: obj for (k, _), obj in zip(cp_tab_defs, cp_tabs_objs)}

        if "asist" in cp_tmap:
          with cp_tmap["asist"]:
            modulo_asistencia_extras.render_bloque_asistencia_y_extras_personal(
                db_module=db_module,
                charts_module=charts_module,
                sel_anio=sel_anio,
                sel_mes=sel_mes,
                is_admin=is_admin,
                user=user,
                hoy=hoy,
                allow_export=ver_cp_exp,
            )

        if "ficha" in cp_tmap:
         with cp_tmap["ficha"]:
            fc1, fc2, fc3 = st.columns([1.4, 1.0, 1.1])
            ed_nom = fc1.text_input("Nombre Completo", value=t_sel["nombre"], disabled=not is_admin, key=f"cp_nom_{sel_tid}")
            ed_cod = fc2.text_input("Código Empleado", value=t_sel.get("codigo_empleado", ""), placeholder="Ej. TEC-01", disabled=not is_admin, key=f"cp_cod_{sel_tid}")
            idx_e = db_module.ESPECIALIDADES_TECNICOS.index(t_sel["especialidad"]) if t_sel["especialidad"] in db_module.ESPECIALIDADES_TECNICOS else 0
            ed_esp = fc3.selectbox("Especialidad", db_module.ESPECIALIDADES_TECNICOS, index=idx_e, disabled=not is_admin, key=f"cp_esp_{sel_tid}")

            fc4, fc5, fc6, fc7 = st.columns([1.1, 1.3, 1.1, 0.9])
            ed_tel = fc4.text_input("Teléfono / WhatsApp", value=t_sel.get("telefono", ""), placeholder="+34 600...", disabled=not is_admin, key=f"cp_tel_{sel_tid}")
            ed_mail = fc5.text_input("Correo Electrónico", value=t_sel.get("email", ""), placeholder="tecnico@empresa.com", disabled=not is_admin, key=f"cp_mail_{sel_tid}")
            turnos_opts = ["Diurno 08:00-17:00", "Mixto", "Fin de Semana", "Nocturno"]
            if t_sel["turno"] not in turnos_opts:
                turnos_opts.append(t_sel["turno"])
            ed_tur = fc6.selectbox("Turno", turnos_opts, index=turnos_opts.index(t_sel["turno"]), disabled=not is_admin, key=f"cp_tur_{sel_tid}")
            ed_fing = fc7.text_input("Fecha Ingreso", value=t_sel.get("fecha_ingreso", ""), placeholder="YYYY-MM-DD", disabled=not is_admin, key=f"cp_fing_{sel_tid}")

            if is_admin:
                ft1, ft2, ft3 = st.columns([1.2, 1.15, 1.0], vertical_alignment="bottom")
                ed_rfid = ft1.text_input(
                    "💳 Código Llavero / Tarjeta RFID",
                    value=t_sel.get("codigo_rfid", ""),
                    placeholder="Acerca el llavero al lector USB...",
                    help="UID de la tarjeta/llavero 13.56 MHz o 125 kHz para fichaje rápido en taller.",
                    key=f"cp_rfid_{sel_tid}",
                )
                ed_tar = ft2.number_input(
                    "Tarifa/Hora Individual (0 = estándar)",
                    min_value=0.0, step=1.0,
                    value=float(t_sel.get("tarifa_hora") or 0.0),
                    key=f"cp_tar_{sel_tid}",
                )
                ed_act = ft3.checkbox("Técnico Activo en Plantilla", value=bool(t_sel["activo"]), key=f"cp_act_{sel_tid}")
                if st.button("💾 Guardar Ficha Ampliada", type="primary", key=f"cp_sv_ficha_{sel_tid}"):
                    ok_f, msg_f = db_module.save_tecnico_planta(
                        nombre=ed_nom, especialidad=ed_esp, turno=ed_tur, activo=1 if ed_act else 0,
                        ausencias=t_sel.get("ausencias") or [], tecnico_id=sel_tid,
                        codigo_empleado=ed_cod, telefono=ed_tel, email=ed_mail, fecha_ingreso=ed_fing,
                        certificaciones=t_sel.get("certificaciones") or [],
                        tarifa_hora=ed_tar,
                        codigo_rfid=ed_rfid,
                    )
                    if ok_f:
                        st.session_state["cp_feedback_msg"] = f"✅ {msg_f}"
                        st.rerun()
                    else:
                        st.session_state["cp_error_msg"] = msg_f
                        st.rerun()

        if "prl" in cp_tmap:
         with cp_tmap["prl"]:
            certs_list = t_sel.get("certificaciones") or []
            if certs_list:
                for idx_c, cert in enumerate(certs_list):
                    est_c, _ = _estado_certificacion(cert.get("vencimiento", ""), hoy)
                    cc1, cc2, cc3, cc4 = st.columns([2.2, 1.2, 1.2, 0.5], vertical_alignment="center")
                    cc1.markdown(f"• **{cert.get('nombre', '')}**" + (f" — _{cert['entidad']}_" if cert.get("entidad") else ""))
                    cc2.caption(f"Vence: `{cert.get('vencimiento', 'N/D')}`")
                    cc3.markdown(f"**{est_c}**")
                    if is_admin and cc4.button("✖️", key=f"cp_del_cert_{sel_tid}_{idx_c}", help="Eliminar certificación"):
                        db_module.delete_certificacion_tecnico(sel_tid, idx_c)
                        st.rerun()
            else:
                st.caption("Sin certificaciones ni cursos PRL registrados para este técnico.")

            if is_admin:
                st.divider()
                ca1, ca2, ca3, ca4 = st.columns([1.8, 1.2, 1.1, 0.9], vertical_alignment="bottom")
                new_cn = ca1.text_input("Certificación / Curso PRL *", placeholder="Ej. PRL 20h Riesgo Eléctrico / LOTO / Alturas", key=f"cp_new_cn_{sel_tid}")
                new_ce = ca2.text_input("Entidad (opcional)", placeholder="Ej. FREMAP / Siemens", key=f"cp_new_ce_{sel_tid}")
                new_cv = ca3.date_input("Fecha Vencimiento", value=date(hoy.year + 1, hoy.month, min(28, hoy.day)), key=f"cp_new_cv_{sel_tid}")
                if ca4.button("➕ Añadir", type="primary", use_container_width=True, key=f"cp_add_cert_{sel_tid}"):
                    ok_c, msg_c = db_module.add_certificacion_tecnico(sel_tid, new_cn, new_cv.strftime("%Y-%m-%d"), new_ce)
                    if ok_c:
                        st.session_state["cp_feedback_msg"] = f"✅ Certificación añadida a {t_sel['nombre']}."
                        st.rerun()
                    else:
                        st.error(msg_c)

        if "hist" in cp_tmap:
         with cp_tmap["hist"]:
            t_tkts_ind = [tk for tk in tkts_cerrados_all if _match_tecnico(tk.get("tecnico") or "", t_sel["nombre"])]
            t_chks_ind = [ck for ck in checklists_all if _match_tecnico(ck.get("tecnico") or "", t_sel["nombre"])]

            st.caption(f"Resumen histórico de **{t_sel['nombre']}**: `{len(t_tkts_ind)}` OTs cerradas • `{len(t_chks_ind)}` Checklists PM firmados.")
            if t_tkts_ind:
                df_ind = pd.DataFrame([
                    {
                        "Código": tk.get("codigo", ""),
                        "Mes/Año": f"{tk.get('mes', '')} {tk.get('anio', '')}",
                        "Área": tk.get("area", ""),
                        "Equipo": tk.get("equipo", ""),
                        "Tipo": tk.get("tipo_tarea", ""),
                        "Falla": tk.get("tipo_falla", ""),
                        "Tiempo": tk.get("tiempo_total", ""),
                        "Acción Tomada": tk.get("accion_tomada", ""),
                    }
                    for tk in t_tkts_ind
                ])
                st.dataframe(df_ind, use_container_width=True, hide_index=True)

                if ver_cp_exp and charts_module is not None:
                    h_exp = list(df_ind.columns)
                    r_exp = df_ind.values.tolist()
                    slug_t = re.sub(r"[^A-Za-z0-9]+", "_", t_sel["nombre"]).strip("_")
                    st.download_button(
                        f"📥 Descargar Historial de {t_sel['nombre']} (.xlsx)",
                        data=charts_module.build_excel_buffer(h_exp, r_exp, "Historial_Tecnico"),
                        file_name=f"Historial_Tecnico_{slug_t}_{sel_anio}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        key=f"cp_dl_hist_{sel_tid}",
                    )
            else:
                st.info(f"Aún no hay OTs cerradas registradas a nombre de **{t_sel['nombre']}**.")
