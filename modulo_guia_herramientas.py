"""
Energy & Control — Módulo Unificado de Orientación, Almacén de Herramientas y Multi-Sede
Archivo: modulo_guia_herramientas.py

Contiene 3 vistas listas para integrar en app.py:
  1. render_empieza_aqui_tab      -> 🧭 Empieza aquí (Guía interactiva por rol + Semáforo de Puesta en Marcha)
  2. render_control_herramientas_tab -> 🧰 Control de Herramientas e Instrumentos Calibrados
  3. render_control_por_sede_tab  -> 🏢 Control por Sede (Comparativa ejecutiva Multi-Planta, activable/desactivable)
"""

from __future__ import annotations

import base64
import html
from datetime import date, datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def _estado_calibracion_herr(req_cal: int, venc_str: str, hoy: date) -> tuple[str, int | None]:
    if not req_cal:
        return "— No requiere", None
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


def _estado_herr_badge(estado: str) -> str:
    mapa = {
        "Disponible": "🟢 Disponible",
        "En uso": "🔵 En uso",
        "En calibración": "🟡 En calibración",
        "Dañada / En reparación": "🔴 Dañada / Rep.",
    }
    return mapa.get(estado, estado)


# ==============================================================================
# 1. PESTAÑA: 🧭 EMPIEZA AQUÍ (GUÍA INTERACTIVA POR ROL + PUESTA EN MARCHA)
# ==============================================================================

def render_empieza_aqui_tab(
    db_module,
    logic_module,
    user: dict,
    is_admin: bool = False,
    is_superadmin: bool = False,
    tabs_perm: dict | None = None,
    sede_activa: str = "Todas las Sedes",
    multi_sede_activo: bool = False,
) -> None:
    tabs_perm = tabs_perm or {}
    hoy = date.today()
    cur_y = str(hoy.year)
    cur_m = logic_module.NOMBRES_MESES[hoy.month - 1]

    cfg = db_module.get_config()
    areas_scope = db_module.get_areas_de_sede(sede_activa, cfg) if multi_sede_activo else list((cfg.get("equiposPorArea") or {}).keys())
    areas_set = set(areas_scope)

    dept_raw = (user.get("departamento") or "").strip()
    es_mant = dept_raw.lower() == "mantenimiento"
    u_nombre = html.escape(str(user.get("name") or "Usuario"))

    if is_admin:
        rol_titulo = "Jefatura / Administración de Mantenimiento"
        rol_desc = "Tienes visión completa de la operación, planificación, costos, máquinas, personal y configuración."
        rol_badge = "👑 Administrador" if is_superadmin else "👔 Admin Interno"
    elif es_mant:
        rol_titulo = "Equipo Técnico de Mantenimiento"
        rol_desc = "Atiende tus órdenes de trabajo asignadas, ejecuta checklists preventivos y controla repuestos y herramientas."
        rol_badge = "🔧 Técnico de Mantenimiento"
    else:
        rol_titulo = f"Operación / {html.escape(dept_raw or 'Planta')}"
        rol_desc = "Reporta incidencias de equipos, consulta el avance de tus solicitudes y coordina ventanas de mantenimiento."
        rol_badge = f"🏢 {html.escape(dept_raw or 'Producción')}"

    sede_pill = (
        f'<span style="background:rgba(56,189,248,0.22); border:1px solid rgba(125,211,252,0.5); color:#e0f2fe; '
        f'padding:3px 10px; border-radius:999px; font-size:11.5px; font-weight:700;">🏢 {html.escape(sede_activa)}</span>'
        if multi_sede_activo else ""
    )

    st.markdown(
        f'<div style="background:linear-gradient(135deg, #0f294a 0%, #0369a1 100%); border-radius:16px; '
        f'padding:22px 26px; color:#ffffff; margin-bottom:14px; box-shadow:0 4px 16px rgba(15,41,74,0.14);">'
        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">'
        f'<div>'
        f'<div style="font-size:1.45rem; font-weight:900; letter-spacing:-0.3px;">🧭 Bienvenido, {u_nombre}</div>'
        f'<div style="font-size:0.95rem; color:#e0f2fe; margin-top:4px; font-weight:500;">{rol_desc}</div>'
        f'</div>'
        f'<div style="display:flex; gap:8px; flex-wrap:wrap;">'
        f'<span style="background:rgba(255,255,255,0.16); border:1px solid rgba(255,255,255,0.3); padding:4px 12px; '
        f'border-radius:999px; font-size:12px; font-weight:700;">{rol_badge}</span>'
        f'{sede_pill}'
        f'</div>'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # --- RESUMEN OPERATIVO EN VIVO (HOY) ---
    tkts_ab = [t for t in db_module.get_tickets("Abierto") if (not multi_sede_activo or t.get("area") in areas_set)]
    alertas_act = db_module.get_conteo_alertas_activas_live()
    prox_7 = [p for p in db_module.get_proximos_mantenimientos_semana(dias=7) if (not multi_sede_activo or p.get("Área") in areas_set)]
    herr_all = db_module.get_herramientas_inventario()
    herr_uso = sum(1 for h in herr_all if h.get("estado") == "En uso")
    reps_all = db_module.get_repuestos_inventario()
    reps_bajos = sum(1 for r in reps_all if r["stock_actual"] <= r["stock_minimo"])

    k_cards = [
        ("🎫 OTs Abiertas", f"{len(tkts_ab)}", "Pendientes de cierre", "#dc2626" if len(tkts_ab) > 5 else "#0284c7"),
        ("🚨 Alarmas Activas", f"{alertas_act}", "En Centro de Alarmas", "#dc2626" if alertas_act > 0 else "#059669"),
        ("📆 PMs Próx. 7 Días", f"{len(prox_7)}", f"Agenda {cur_m} {cur_y}", "#0f294a"),
        ("📦 Stock Bajo / Taller", f"{reps_bajos} rep.", f"{herr_uso} herramienta(s) en uso", "#d97706" if reps_bajos > 0 else "#059669"),
    ]
    k_html = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:13px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.4rem; font-weight:800; margin:4px 0;">{val}</div>'
        f'<div style="color:{col}; font-size:0.76rem; font-weight:600;">{sub}</div>'
        f'</div>'
        for lbl, val, sub, col in k_cards
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:12px; margin-bottom:14px;">{k_html}</div>',
        unsafe_allow_html=True,
    )

    # --- GUÍA RÁPIDA DE 3 PASOS SEGÚN TU ROL ---
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**⚡ ¿Qué deseas hacer ahora? — Accesos Rápidos ({rol_titulo})**")

        if is_admin:
            acciones = [
                ("1️⃣ Operación Diaria", "Registra o cierra OTs, reasigna técnicos y atiende alarmas activas.", "📝 Registro de Solicitudes", "Ir a Solicitudes"),
                ("2️⃣ Planificación & Taller", "Organiza el Plan Anual con Producción, gestiona repuestos y controla herramientas.", "🗓️ Plan de Mantenimiento", "Ir al Plan PM"),
                ("3️⃣ Control Gerencial", "Supervisa estado de máquinas, personal, presupuesto y KPIs ejecutivos.", "🏭 Control de Máquinas", "Ir a Máquinas"),
            ]
        elif es_mant:
            acciones = [
                ("1️⃣ Atender y Cerrar OTs", "Busca tus tickets abiertos, registra horas reales y descuenta los repuestos usados.", "📝 Registro de Solicitudes", "Ir a Tickets"),
                ("2️⃣ Ejecutar Preventivos", "Revisa tu agenda de la semana y firma los checklists digitales PM.", "🗓️ Plan de Mantenimiento", "Ver Agenda PM"),
                ("3️⃣ Taller y Máquinas", "Retira/devuelve herramientas calibradas y registra horómetros manuales.", "🧰 Control de Herramientas", "Ir a Herramientas"),
            ]
        else:
            acciones = [
                ("1️⃣ Reportar una Falla", "Crea un ticket seleccionando Área, Sala y Equipo; el sistema asigna técnico automáticamente.", "📝 Registro de Solicitudes", "Crear Solicitud"),
                ("2️⃣ Seguir tus Solicitudes", "Consulta qué solicitudes están en curso, su prioridad y el historial resuelto.", "📋 Visor de Solicitudes", "Ver Seguimiento"),
                ("3️⃣ Coordinar Preventivos", "Revisa la agenda del mes y solicita cambios si Producción requiere un equipo urgente.", "🗓️ Plan de Mantenimiento", "Ver Plan PM"),
            ]

        ac_cols = st.columns(3)
        for idx_a, (tit, desc, target_sec, btn_lbl) in enumerate(acciones):
            with ac_cols[idx_a]:
                st.markdown(
                    f'<div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:12px 14px; min-height:96px; margin-bottom:8px;">'
                    f'<div style="font-weight:800; color:#0f294a; font-size:0.95rem; margin-bottom:4px;">{tit}</div>'
                    f'<div style="font-size:0.83rem; color:#475569; line-height:1.45;">{desc}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                hab_t = tabs_perm.get(target_sec, True)
                if st.button(f"➡️ {btn_lbl}", disabled=not hab_t, use_container_width=True, type="primary" if idx_a == 0 else "secondary", key=f"guide_go_{idx_a}"):
                    st.session_state.seccion_activa = target_sec
                    st.rerun()

    # --- SEMÁFORO DE PUESTA EN MARCHA (ESPECIALMENTE ÚTIL PARA ADMIN / IMPLEMENTACIÓN) ---
    if is_admin or es_mant:
        total_eqs = sum(len(v) for v in (cfg.get("equiposPorArea") or {}).values())
        tecs_act = db_module.get_tecnicos_planta(solo_activos=True)
        plan_items_y = db_module.get_plan_items(cur_y)
        pres_y = db_module.get_presupuesto_anio(cur_y)
        fichas_m = db_module.get_all_equipos_fichas()

        pasos_setup = [
            ("Catálogo Maestro de Equipos y Áreas", total_eqs > 0, f"{total_eqs} equipo(s) en {len(cfg.get('equiposPorArea') or {})} área(s)", None),
            ("Equipo Técnico y Especialidades", len(tecs_act) > 0, f"{len(tecs_act)} técnico(s) activos", "👷 Control de Personal"),
            (f"Plan Anual de Mantenimiento ({cur_y})", len(plan_items_y) > 0, f"{len(plan_items_y)} tarea(s) programadas", "🗓️ Plan de Mantenimiento"),
            (f"Presupuesto Anual y Moneda ({cur_y})", float(pres_y.get("monto_anual") or 0.0) > 0, f"{pres_y['simbolo']}{float(pres_y.get('monto_anual') or 0.0):,.0f} ({pres_y['moneda']})", "💰 Control de Costos"),
            ("Fichas Técnicas / Criticidad ABC de Máquinas", len(fichas_m) > 0, f"{len(fichas_m)} de {total_eqs} máquinas con ficha", "🏭 Control de Máquinas"),
            ("Inventario de Repuestos y Almacén de Herramientas", len(reps_all) > 0 and len(herr_all) > 0, f"{len(reps_all)} repuestos • {len(herr_all)} herramientas", "🧰 Control de Herramientas"),
        ]
        completados = sum(1 for _, ok, _, _ in pasos_setup if ok)
        pct_setup = int(round((completados / len(pasos_setup)) * 100))

        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown(f"**🚀 Semáforo de Puesta en Marcha del Portal — {completados}/{len(pasos_setup)} listos ({pct_setup}%)**")
            st.progress(pct_setup / 100.0)
            for idx_p, (nom_p, ok_p, det_p, dest_sec) in enumerate(pasos_setup):
                pc1, pc2, pc3 = st.columns([2.4, 1.5, 0.9], vertical_alignment="center")
                ico_p = "✅" if ok_p else "⚠️"
                pc1.markdown(f"{ico_p} **{nom_p}**")
                pc2.caption(det_p)
                if dest_sec and tabs_perm.get(dest_sec, True):
                    if pc3.button("Abrir", key=f"setup_go_{idx_p}", use_container_width=True):
                        st.session_state.seccion_activa = dest_sec
                        st.rerun()
                elif not dest_sec and is_admin:
                    if pc3.button("➕ Activo", key=f"setup_go_{idx_p}", use_container_width=True):
                        st.session_state["modal_activos_abierto"] = True
                        st.rerun()

    # --- MAPA VISUAL DE LOS 4 BLOQUES DEL PORTAL ---
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**🗺️ Mapa de Organización del Portal (Menú Lateral en 4 Bloques)**")
        b1, b2 = st.columns(2)
        with b1:
            st.markdown(
                '<div style="background:#f8fafc; border-left:4px solid #0284c7; border-radius:8px; padding:11px 14px; margin-bottom:10px;">'
                '<div style="font-weight:800; color:#0f294a; margin-bottom:4px;">1. 🧭 Inicio y Operación Diaria</div>'
                '<div style="font-size:12.5px; color:#475569;">Empieza aquí • Registro de Solicitudes (Crear/Cerrar OTs) • Visor de Solicitudes • Centro de Alarmas.</div>'
                '</div>'
                '<div style="background:#f8fafc; border-left:4px solid #10b981; border-radius:8px; padding:11px 14px;">'
                '<div style="font-weight:800; color:#0f294a; margin-bottom:4px;">2. 🗓️ Planificación y Ejecución</div>'
                '<div style="font-size:12.5px; color:#475569;">Plan de Mantenimiento (Autoprogramador) • Visor Cumplimiento Prev. • Repuestos, Checklists y QR • Control de Herramientas.</div>'
                '</div>',
                unsafe_allow_html=True,
            )
        with b2:
            sede_txt = " • Control por Sede" if multi_sede_activo else ""
            st.markdown(
                f'<div style="background:#f8fafc; border-left:4px solid #0f294a; border-radius:8px; padding:11px 14px; margin-bottom:10px;">'
                f'<div style="font-weight:800; color:#0f294a; margin-bottom:4px;">3. 📊 Control Gerencial</div>'
                f'<div style="font-size:12.5px; color:#475569;">Control de Máquinas (Árbol + Horómetros) • Control de Personal • Control de Costos • Análisis de Fallas • Visor de Resultados{sede_txt}.</div>'
                f'</div>'
                f'<div style="background:#f8fafc; border-left:4px solid #6366f1; border-radius:8px; padding:11px 14px;">'
                f'<div style="font-weight:800; color:#0f294a; margin-bottom:4px;">4. 📡 Telemetría IoT y Procesos de Agua</div>'
                f'<div style="font-size:12.5px; color:#475569;">Monitorización en Vivo (Balizas, EC-Air, EC-Hydro) • KPIs Ósmosis BWT • Control Químico (Hydro + Dose).</div>'
                f'</div>',
                unsafe_allow_html=True,
            )


# ==============================================================================
# 2. PESTAÑA: 🧰 CONTROL DE HERRAMIENTAS (ALMACÉN + CAJAS FIJAS + ARQUEOS)
# ==============================================================================

def _estado_caja_badge(estado: str) -> str:
    mapa = {
        "Conforme": "🟢 Conforme",
        "Desgaste normal": "🟡 Desgaste normal",
        "Dañada": "🔧 Dañada",
        "Extraviada": "🔴 Extraviada",
    }
    return mapa.get(estado, estado)


def _render_subtab_almacen_prestamos(db_module, charts_module, is_admin, can_edit, user, hoy, herr_all, tecs_act):
    # Calcular estado de calibración por herramienta
    cal_venc = 0
    cal_prox = 0
    for h in herr_all:
        lbl_c, d_c = _estado_calibracion_herr(h["requiere_calibracion"], h.get("vencimiento_calibracion", ""), hoy)
        h["cal_lbl"] = lbl_c
        h["cal_dias"] = d_c
        if d_c is not None:
            if d_c < 0:
                cal_venc += 1
            elif d_c <= 30:
                cal_prox += 1

    # Filtros
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        f1, f2, f3, f4 = st.columns([1.3, 1.0, 1.1, 1.3])
        flt_cat = f1.selectbox("Categoría", ["Todas"] + db_module.CATEGORIAS_HERRAMIENTAS, key="ch_flt_cat")
        flt_est = f2.selectbox("Estado", ["Todos"] + db_module.ESTADOS_HERRAMIENTA, key="ch_flt_est")
        tecs_en_uso = [h["tecnico_asignado"] for h in herr_all if h.get("tecnico_asignado")]
        tecs_filtro_opts = sorted(list(set(tecs_act + tecs_en_uso)))
        flt_tec = f3.selectbox(
            "Asignada a",
            ["Todos", "Sin asignar (En Almacén)"] + tecs_filtro_opts,
            key="ch_flt_tec",
        )
        flt_q = f4.text_input("Buscar herramienta / código / serie", placeholder="Ej. Fluke, HER-001...", key="ch_flt_q").strip().lower()

    herr_filt = []
    for h in herr_all:
        if flt_cat != "Todas" and h["categoria"] != flt_cat:
            continue
        if flt_est != "Todos" and h["estado"] != flt_est:
            continue
        if flt_tec == "Sin asignar (En Almacén)":
            if (h.get("tecnico_asignado") or "").strip():
                continue
        elif flt_tec != "Todos" and h.get("tecnico_asignado", "") != flt_tec:
            continue
        if flt_q:
            blob = f"{h['codigo']} {h['nombre']} {h.get('marca_modelo','')} {h.get('num_serie','')} {h.get('ubicacion','')}".lower()
            if flt_q not in blob:
                continue
        herr_filt.append(h)

    # KPIs
    n_tot = len(herr_all)
    n_disp = sum(1 for h in herr_all if h["estado"] == "Disponible")
    n_uso = sum(1 for h in herr_all if h["estado"] == "En uso")
    n_dan = sum(1 for h in herr_all if h["estado"] == "Dañada / En reparación")

    kpi_cards = [
        ("🧰 Total en Almacén", f"{n_tot}", f"{len(herr_filt)} mostradas con filtro", "#0f294a"),
        ("🟢 Disponibles", f"{n_disp}", "Listas para retiro", "#059669"),
        ("🔵 En Uso (Prestadas)", f"{n_uso}", f"{n_dan} dañada(s) / rep.", "#0284c7" if n_dan == 0 else "#d97706"),
        ("📏 Calibración Instrumentos", f"{cal_venc} venc.", f"{cal_prox} por vencer (<30d)", "#dc2626" if cal_venc > 0 else ("#d97706" if cal_prox > 0 else "#059669")),
    ]
    cards_html = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.4rem; font-weight:800; line-height:1.15;">{val}</div>'
        f'<div style="color:{col}; font-size:0.76rem; font-weight:600; margin-top:6px;">{sub}</div>'
        f'</div>'
        for lbl, val, sub, col in kpi_cards
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); gap:12px; margin:6px 0 14px 0;">{cards_html}</div>',
        unsafe_allow_html=True,
    )

    if cal_venc > 0 or cal_prox > 0:
        st.warning(
            f"⚠️ **Atención Metrología:** hay **{cal_venc} instrumento(s) con calibración vencida** "
            f"y **{cal_prox} por vencer en los próximos 30 días**."
        )

    # Préstamo / Devolución rápida en 1 clic
    if can_edit and herr_all:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown("**🔄 Asignar / Prestar, Devolver o Cambiar Estado (1 clic)**")
            p1, p2, p3, p4, p5 = st.columns([1.8, 1.0, 1.2, 0.9, 0.9], vertical_alignment="bottom")
            h_map = {h["id"]: h for h in herr_all}
            sel_hid = p1.selectbox(
                "Herramienta / Instrumento",
                list(h_map.keys()),
                format_func=lambda hid: f"{h_map[hid]['codigo']} — {h_map[hid]['nombre']} ({_estado_herr_badge(h_map[hid]['estado'])})",
                key="ch_mov_hid",
            )
            h_obj = h_map[sel_hid]
            def_acc_idx = 1 if h_obj["estado"] == "En uso" else 0
            sel_acc = p2.selectbox(
                "Acción",
                ["Prestar", "Devolver", "Enviar a Calibración", "Reportar Dañada"],
                index=def_acc_idx,
                key="ch_mov_acc",
            )
            tec_opts = tecs_act if tecs_act else [(user or {}).get("name", "Técnico")]
            sel_tec = p3.selectbox(
                "Técnico Responsable",
                tec_opts,
                disabled=(sel_acc != "Prestar"),
                key="ch_mov_tec",
            )
            inp_ot = p4.text_input("OT Ref. (opc.)", placeholder="Ej. TKT-014", key="ch_mov_ot")
            if p5.button("✅ Aplicar", type="primary", use_container_width=True, key="btn_ch_mov_exec"):
                ok_m, msg_m = db_module.asignar_devolver_herramienta(
                    sel_hid,
                    sel_acc,
                    tecnico=sel_tec if sel_acc == "Prestar" else "",
                    ot_referencia=inp_ot,
                    usuario=(user or {}).get("name", ""),
                )
                if ok_m:
                    st.session_state["ch_feedback_msg"] = f"✅ {msg_m}"
                    st.rerun()
                else:
                    st.error(msg_m)

    # Tabla de inventario
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**📋 Inventario de Herramientas e Instrumentos Compartidos ({len(herr_filt)})**")
        if herr_filt:
            df_h = pd.DataFrame([
                {
                    "Código": h["codigo"],
                    "Herramienta / Instrumento": h["nombre"],
                    "Categoría": h["categoria"],
                    "Marca / Modelo": h.get("marca_modelo") or "-",
                    "Estado": _estado_herr_badge(h["estado"]),
                    "Asignada a": h.get("tecnico_asignado") or "En Almacén",
                    "Ubicación": h.get("ubicacion") or "-",
                    "Calibración": h["cal_lbl"],
                    "Vence Calib.": h.get("vencimiento_calibracion") or "-",
                }
                for h in herr_filt
            ])
            st.dataframe(df_h, use_container_width=True, hide_index=True)
            if charts_module is not None:
                st.download_button(
                    "📥 Exportar Inventario de Almacén a Excel (.xlsx)",
                    data=charts_module.build_excel_buffer(list(df_h.columns), df_h.values.tolist(), "Herramientas"),
                    file_name="Control_Herramientas_Almacen.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="ch_dl_xlsx",
                )
        else:
            st.info("No hay herramientas que coincidan con los filtros seleccionados.")

    # Pestañas inferiores: Alta/Edición e Historial
    tab_adm, tab_hist = st.tabs(["➕ Alta / Edición en Almacén", "📜 Historial de Préstamos y Movimientos"])

    with tab_adm:
        if not is_admin:
            st.info("🔒 Solo los Administradores pueden dar de alta, editar o eliminar herramientas del almacén.")
        else:
            modo_h = st.radio("Acción", ["Nueva Herramienta", "Editar Existente"], horizontal=True, key="ch_adm_modo")
            edit_obj = None
            if modo_h == "Editar Existente" and herr_all:
                h_map_ed = {h["id"]: h for h in herr_all}
                ed_hid = st.selectbox(
                    "Selecciona herramienta a editar",
                    list(h_map_ed.keys()),
                    format_func=lambda hid: f"{h_map_ed[hid]['codigo']} — {h_map_ed[hid]['nombre']}",
                    key="ch_adm_sel_ed",
                )
                edit_obj = h_map_ed[ed_hid]

            s_k = f"ed_{edit_obj['id']}" if edit_obj else "new"
            a1, a2, a3 = st.columns([0.9, 1.8, 1.3])
            in_cod = a1.text_input("Código *", value=edit_obj["codigo"] if edit_obj else f"HER-{len(herr_all)+1:03d}", key=f"ch_c_{s_k}")
            in_nom = a2.text_input("Nombre *", value=edit_obj["nombre"] if edit_obj else "", placeholder="Ej. Pinza Amperimétrica AC/DC", key=f"ch_n_{s_k}")
            cat_idx = db_module.CATEGORIAS_HERRAMIENTAS.index(edit_obj["categoria"]) if (edit_obj and edit_obj["categoria"] in db_module.CATEGORIAS_HERRAMIENTAS) else 0
            in_cat = a3.selectbox("Categoría", db_module.CATEGORIAS_HERRAMIENTAS, index=cat_idx, key=f"ch_cat_{s_k}")

            a4, a5, a6 = st.columns([1.2, 1.1, 1.2])
            in_mm = a4.text_input("Marca / Modelo", value=edit_obj.get("marca_modelo", "") if edit_obj else "", placeholder="Ej. Fluke 376 FC", key=f"ch_mm_{s_k}")
            in_ser = a5.text_input("N.º de Serie", value=edit_obj.get("num_serie", "") if edit_obj else "", key=f"ch_ser_{s_k}")
            in_ubi = a6.text_input("Ubicación en Almacén / Taller", value=edit_obj.get("ubicacion", "Almacén de Taller") if edit_obj else "Almacén de Taller", key=f"ch_ubi_{s_k}")

            a_as1, a_as2 = st.columns([1.0, 1.5])
            cur_est_f = edit_obj["estado"] if (edit_obj and edit_obj["estado"] in db_module.ESTADOS_HERRAMIENTA) else "Disponible"
            in_est = a_as1.selectbox("Estado", db_module.ESTADOS_HERRAMIENTA, index=db_module.ESTADOS_HERRAMIENTA.index(cur_est_f), key=f"ch_est_{s_k}")
            cur_tec_f = (edit_obj.get("tecnico_asignado", "") if edit_obj else "").strip()
            opts_tec_f = ["Sin asignar (En Almacén)"] + sorted(list(set(tecs_act + ([cur_tec_f] if cur_tec_f else []))))
            idx_tec_f = opts_tec_f.index(cur_tec_f) if cur_tec_f in opts_tec_f else 0
            in_tec_sel = a_as2.selectbox("Asignada a (Técnico — opcional)", opts_tec_f, index=idx_tec_f, key=f"ch_tec_{s_k}")

            a7, a8, a9 = st.columns([1.0, 1.0, 1.0], vertical_alignment="center")
            in_req = a7.checkbox("📏 Requiere Calibración Periódica", value=bool(edit_obj["requiere_calibracion"]) if edit_obj else False, key=f"ch_req_{s_k}")
            in_fc = a8.text_input("Última Calibración (YYYY-MM-DD)", value=edit_obj.get("fecha_calibracion", "") if edit_obj else "", disabled=not in_req, placeholder="2026-01-15", key=f"ch_fc_{s_k}")
            in_vc = a9.text_input("Vencimiento Calib. (YYYY-MM-DD)", value=edit_obj.get("vencimiento_calibracion", "") if edit_obj else "", disabled=not in_req, placeholder="2027-01-15", key=f"ch_vc_{s_k}")

            in_not = st.text_input("Notas / Accesorios incluidos", value=edit_obj.get("notas", "") if edit_obj else "", key=f"ch_not_{s_k}")

            b_sv, b_dl = st.columns([2.2, 0.8])
            if b_sv.button("💾 Guardar Herramienta", type="primary", use_container_width=True, key=f"ch_btn_sv_{s_k}"):
                tec_guardar = "" if in_tec_sel == "Sin asignar (En Almacén)" else in_tec_sel
                est_guardar = "En uso" if (tec_guardar and in_est == "Disponible") else in_est
                f_asig_g = (
                    (edit_obj.get("fecha_asignacion") or datetime.now().strftime("%Y-%m-%d %H:%M"))
                    if (edit_obj and tec_guardar) else
                    (datetime.now().strftime("%Y-%m-%d %H:%M") if tec_guardar else "")
                )
                ok_h, msg_h = db_module.save_herramienta({
                    "codigo": in_cod, "nombre": in_nom, "categoria": in_cat,
                    "marca_modelo": in_mm, "num_serie": in_ser, "ubicacion": in_ubi,
                    "estado": est_guardar,
                    "tecnico_asignado": tec_guardar,
                    "fecha_asignacion": f_asig_g,
                    "requiere_calibracion": in_req,
                    "fecha_calibracion": in_fc if in_req else "",
                    "vencimiento_calibracion": in_vc if in_req else "",
                    "notas": in_not,
                }, herramienta_id=edit_obj["id"] if edit_obj else None)
                if ok_h:
                    st.session_state["ch_feedback_msg"] = f"✅ {msg_h}"
                    st.rerun()
                else:
                    st.error(msg_h)
            if edit_obj and b_dl.button("🗑️ Eliminar", use_container_width=True, key=f"ch_btn_dl_{s_k}"):
                db_module.delete_herramienta(edit_obj["id"])
                st.session_state["ch_feedback_msg"] = f"🗑️ Herramienta '{edit_obj['nombre']}' eliminada."
                st.rerun()

    with tab_hist:
        movs = db_module.get_herramientas_movimientos(limite=100)
        if movs:
            df_mv = pd.DataFrame([
                {
                    "Fecha": m["fecha"],
                    "Código": m["codigo_herramienta"],
                    "Herramienta": m["nombre_herramienta"],
                    "Acción": m["accion"],
                    "Técnico": m["tecnico"] or "-",
                    "OT Ref.": m["ot_referencia"] or "-",
                    "Registró": m["usuario"] or "-",
                }
                for m in movs
            ])
            st.dataframe(df_mv, use_container_width=True, hide_index=True)
        else:
            st.caption("Aún no se han registrado préstamos ni devoluciones de herramientas.")


def _render_subtab_cajas_fijas(db_module, charts_module, is_admin, can_edit, user, hoy, moneda_sim):
    tecs_all = db_module.get_tecnicos_planta(solo_activos=False)
    if not tecs_all:
        st.info("Primero registra al menos un técnico en **👷 Control de Personal** o **➕ Activo/Área → 👷 Técnicos**.")
        return

    resumen = db_module.get_resumen_cajas_tecnicos()
    tot_herr_cajas = sum(r["total_herramientas"] for r in resumen)
    val_tot_cajas = sum(r["valor_custodia"] for r in resumen)
    n_firmadas_ok = sum(1 for r in resumen if r["codigo_firma"] == "vigente")
    n_pend_firma = sum(1 for r in resumen if r["codigo_firma"] in ("pendiente", "desactualizada"))
    n_ext_tot = sum(r["n_extraviadas"] for r in resumen)

    kpi_c = [
        ("🧰 Herramientas en Cajas Fijas", f"{tot_herr_cajas}", f"En {sum(1 for r in resumen if r['total_herramientas']>0)} técnico(s)", "#0f294a"),
        ("💰 Valor Total Bajo Custodia", f"{moneda_sim}{val_tot_cajas:,.2f}", "Patrimonio asignado a cajas", "#0284c7"),
        ("✍️ Actas Firmadas al Día", f"{n_firmadas_ok}", f"{n_pend_firma} pendiente(s) / por re-firmar", "#059669" if n_pend_firma == 0 else "#d97706"),
        ("🚨 Extraviadas en Cajas", f"{n_ext_tot}", "Detectadas en arqueos", "#dc2626" if n_ext_tot > 0 else "#059669"),
    ]
    cards_html = "".join(
        f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {col}; '
        f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04);">'
        f'<div style="color:#475569; font-size:0.78rem; font-weight:700; margin-bottom:6px;">{lbl}</div>'
        f'<div style="color:#0f172a; font-size:1.4rem; font-weight:800; line-height:1.15;">{val}</div>'
        f'<div style="color:{col}; font-size:0.76rem; font-weight:600; margin-top:6px;">{sub}</div>'
        f'</div>'
        for lbl, val, sub, col in kpi_c
    )
    st.markdown(
        f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); gap:12px; margin:6px 0 14px 0;">{cards_html}</div>',
        unsafe_allow_html=True,
    )

    # Resumen global por técnico
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**👷 Resumen de Cajas Fijas, Actas de Responsabilidad y Último Arqueo**")
        df_res = pd.DataFrame([
            {
                "Técnico": r["tecnico"],
                "Especialidad": r["especialidad"],
                "Herramientas": r["total_herramientas"],
                f"Valor Custodia ({moneda_sim})": r["valor_custodia"],
                "Estado Acta Firmada": r["estado_firma"],
                "Último Arqueo": r["ultimo_arqueo_lbl"],
                "Novedades": f"🔴 {r['n_extraviadas']} ext." if r["n_extraviadas"] else (f"🔧 {r['n_danadas']} dañ." if r["n_danadas"] else "🟢 OK"),
            }
            for r in resumen
        ])
        st.dataframe(df_res, use_container_width=True, hide_index=True)

    # Selector de técnico para gestionar su caja fija y acta
    st.markdown("---")
    tecs_map = {int(t["id"]): t for t in tecs_all}
    res_by_tid = {int(r["tecnico_id"]): r for r in resumen}

    sel_tid = st.selectbox(
        "👤 Selecciona el Técnico para gestionar su Caja Fija y Acta de Responsabilidad",
        list(tecs_map.keys()),
        format_func=lambda tid: f"👷 {tecs_map[tid]['nombre']} — {tecs_map[tid]['especialidad']} ({res_by_tid[tid]['total_herramientas']} herr. • {res_by_tid[tid]['estado_firma']})",
        key="caja_sel_tid",
    )
    tec_sel = tecs_map[sel_tid]
    res_sel = res_by_tid[sel_tid]
    items_caja = db_module.get_caja_herramientas_tecnico(tecnico_id=sel_tid, solo_activas=True)
    actas_tec = db_module.get_actas_caja_tecnico(tecnico_id=sel_tid, incluir_contenido=False)

    # Banner de estado de firma de la caja seleccionada
    cod_f = res_sel["codigo_firma"]
    if cod_f == "vigente":
        av = res_sel["acta_vigente"]
        st.success(
            f"✅ **Acta de Responsabilidad Vigente y Firmada (`v{av['version_num']}`)** — "
            f"Subida el `{av['fecha_subida']}` por **{av.get('subido_por') or 'Administración'}** (`{av['nombre_archivo']}`). "
            "Todas las herramientas actuales de la caja están cubiertas."
        )
    elif cod_f == "desactualizada":
        av = res_sel["acta_vigente"]
        st.warning(
            f"⚠️ **Caja modificada desde la última firma (`v{av['version_num']}`)** — "
            "Se añadieron, editaron o retiraron herramientas después del último documento firmado. "
            f"Descarga abajo el **Acta v{av['version_num'] + 1}** en PDF para que **{tec_sel['nombre']}** la firme nuevamente y súbela aquí (la `v{av['version_num']}` se conservará en el historial)."
        )
    elif cod_f == "pendiente":
        st.error(
            f"🔴 **Pendiente de Acta Firmada** — **{tec_sel['nombre']}** tiene **{len(items_caja)} herramienta(s)** asignadas sin documento de responsabilidad cargado. "
            "Descarga el PDF abajo, recaba su firma y súbelo escaneado o en foto."
        )
    else:
        st.info(f"🧰 La caja fija de **{tec_sel['nombre']}** aún no tiene herramientas asignadas. Añádelas manualmente o carga el kit básico en 1 clic.")

    # Listado de herramientas en la caja del técnico
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        h_top1, h_top2 = st.columns([2.2, 1.1], vertical_alignment="center")
        h_top1.markdown(
            f"**🧰 Herramientas en Caja Fija de {tec_sel['nombre']}** "
            f"(`{len(items_caja)}` ítems • Valor: **{moneda_sim}{res_sel['valor_custodia']:,.2f}**)"
        )
        if not items_caja and can_edit:
            if h_top2.button("⚡ Cargar Kit Básico (8 herr.)", type="primary", use_container_width=True, key=f"btn_kit_{sel_tid}"):
                ok_k, msg_k = db_module.cargar_kit_basico_caja_tecnico(sel_tid, tec_sel["nombre"])
                if ok_k:
                    st.session_state["ch_feedback_msg"] = f"✅ {msg_k}"
                    st.rerun()

        if items_caja:
            df_c = pd.DataFrame([
                {
                    "Código": i["codigo"] or "-",
                    "Herramienta": i["nombre"],
                    "Categoría": i["categoria"],
                    "Marca / Modelo": i.get("marca_modelo") or "-",
                    "N.º Serie": i.get("num_serie") or "-",
                    "Cant.": i["cantidad"],
                    "Estado": _estado_caja_badge(i["estado"]),
                    f"Valor Unit. ({moneda_sim})": i["valor_unitario"],
                    f"Subtotal ({moneda_sim})": i["valor_subtotal"],
                    "Entrega": i.get("fecha_entrega") or "-",
                }
                for i in items_caja
            ])
            st.dataframe(df_c, use_container_width=True, hide_index=True)

            if charts_module is not None:
                st.download_button(
                    f"📥 Exportar Caja de {tec_sel['nombre']} a Excel (.xlsx)",
                    data=charts_module.build_excel_buffer(list(df_c.columns), df_c.values.tolist(), "Caja_Fija"),
                    file_name=f"Caja_Herramientas_{tec_sel['nombre'].replace(' ', '_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key=f"dl_caja_xlsx_{sel_tid}",
                )

    # Añadir / Editar / Quitar herramienta de la caja fija
    if can_edit:
        with st.expander("➕ Añadir, Editar o Quitar Herramientas de esta Caja Fija", expanded=(len(items_caja) == 0)):
            modo_c = st.radio(
                "Operación en Caja",
                ["➕ Añadir Herramienta", "✏️ Editar / Quitar Existente"],
                horizontal=True,
                key=f"caja_modo_{sel_tid}",
            )
            ed_it = None
            if modo_c == "✏️ Editar / Quitar Existente":
                if not items_caja:
                    st.caption("No hay herramientas en esta caja para editar.")
                else:
                    it_map = {i["id"]: i for i in items_caja}
                    sel_iid = st.selectbox(
                        "Selecciona la herramienta",
                        list(it_map.keys()),
                        format_func=lambda iid: f"{it_map[iid]['codigo']} — {it_map[iid]['nombre']} ({_estado_caja_badge(it_map[iid]['estado'])})",
                        key=f"caja_sel_ed_{sel_tid}",
                    )
                    ed_it = it_map[sel_iid]

            if modo_c == "➕ Añadir Herramienta" or ed_it is not None:
                sk = f"{sel_tid}_ed_{ed_it['id']}" if ed_it else f"{sel_tid}_new"
                c1, c2, c3 = st.columns([0.85, 1.85, 1.3])
                in_ccod = c1.text_input("Código (opc.)", value=ed_it["codigo"] if ed_it else f"T{sel_tid:02d}-{len(items_caja)+1:02d}", key=f"cj_cod_{sk}")
                in_cnom = c2.text_input("Herramienta / Descripción *", value=ed_it["nombre"] if ed_it else "", placeholder="Ej. Pinza Pelacables Automática", key=f"cj_nom_{sk}")
                cat_i = db_module.CATEGORIAS_HERRAMIENTAS.index(ed_it["categoria"]) if (ed_it and ed_it["categoria"] in db_module.CATEGORIAS_HERRAMIENTAS) else 2
                in_ccat = c3.selectbox("Categoría", db_module.CATEGORIAS_HERRAMIENTAS, index=cat_i, key=f"cj_cat_{sk}")

                c4, c5, c6, c7 = st.columns([1.2, 1.0, 0.7, 0.9])
                in_cmm = c4.text_input("Marca / Modelo", value=ed_it.get("marca_modelo", "") if ed_it else "", placeholder="Ej. Knipex / Stanley", key=f"cj_mm_{sk}")
                in_cser = c5.text_input("N.º de Serie", value=ed_it.get("num_serie", "") if ed_it else "", key=f"cj_ser_{sk}")
                in_ccant = c6.number_input("Cant.", min_value=0.5, step=1.0, value=float(ed_it["cantidad"]) if ed_it else 1.0, key=f"cj_cnt_{sk}")
                in_cval = c7.number_input(f"Valor Unit. ({moneda_sim})", min_value=0.0, step=5.0, value=float(ed_it["valor_unitario"]) if ed_it else 0.0, key=f"cj_val_{sk}")

                c8, c9, c10 = st.columns([1.0, 1.0, 1.6])
                est_i = db_module.ESTADOS_CAJA_HERRAMIENTA.index(ed_it["estado"]) if (ed_it and ed_it["estado"] in db_module.ESTADOS_CAJA_HERRAMIENTA) else 0
                in_cest = c8.selectbox("Estado", db_module.ESTADOS_CAJA_HERRAMIENTA, index=est_i, key=f"cj_est_{sk}")
                in_cfen = c9.text_input("Fecha Entrega (YYYY-MM-DD)", value=ed_it.get("fecha_entrega", hoy.strftime("%Y-%m-%d")) if ed_it else hoy.strftime("%Y-%m-%d"), key=f"cj_fen_{sk}")
                in_cnot = c10.text_input("Notas / Observaciones", value=ed_it.get("notas", "") if ed_it else "", key=f"cj_not_{sk}")

                b1, b2 = st.columns([2.2, 0.9])
                if b1.button("💾 Guardar en Caja Fija", type="primary", use_container_width=True, key=f"cj_sv_{sk}"):
                    ok_ci, msg_ci = db_module.save_item_caja_herramienta({
                        "tecnico_id": sel_tid,
                        "tecnico_nombre": tec_sel["nombre"],
                        "codigo": in_ccod,
                        "nombre": in_cnom,
                        "categoria": in_ccat,
                        "marca_modelo": in_cmm,
                        "num_serie": in_cser,
                        "cantidad": in_ccant,
                        "estado": in_cest,
                        "valor_unitario": in_cval,
                        "fecha_entrega": in_cfen,
                        "notas": in_cnot,
                    }, item_id=ed_it["id"] if ed_it else None)
                    if ok_ci:
                        st.session_state["ch_feedback_msg"] = f"✅ {msg_ci}"
                        st.rerun()
                    else:
                        st.error(msg_ci)
                if ed_it and b2.button("🗑️ Quitar de la Caja", use_container_width=True, key=f"cj_dl_{sk}"):
                    db_module.delete_item_caja_herramienta(ed_it["id"])
                    st.session_state["ch_feedback_msg"] = f"🗑️ Se retiró '{ed_it['nombre']}' de la caja de {tec_sel['nombre']}."
                    st.rerun()

    # =========================================================================
    # BLOQUE DOCUMENTO DE RESPONSABILIDAD (DESCARGAR PDF -> FIRMAR -> SUBIR)
    # =========================================================================
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**📄 Documento de Responsabilidad (Acta de Resguardo) — {tec_sel['nombre']}**")

        av_cur = res_sel["acta_vigente"]
        if cod_f == "vigente" and av_cur:
            ver_pdf = av_cur["version_num"]
        elif av_cur:
            ver_pdf = av_cur["version_num"] + 1
        else:
            ver_pdf = 1

        col_doc1, col_doc2 = st.columns([1.05, 1.35], gap="medium")

        with col_doc1:
            st.markdown(f"**1. Descargar Acta para Firma (`v{ver_pdf}`)**")
            st.caption(
                "Descarga el listado completo con cláusula de custodia y bloques de firma. "
                "Una vez firmada por el técnico y el supervisor, súbela en el paso 2."
            )
            if items_caja and charts_module is not None:
                pdf_acta_bytes = charts_module.build_pdf_acta_resguardo_herramientas(
                    tecnico_info=tec_sel,
                    items_caja=items_caja,
                    version_acta=ver_pdf,
                    moneda_sim=moneda_sim,
                    supervisor_nombre=(user or {}).get("name", ""),
                )
                st.download_button(
                    f"📥 Descargar Acta de Resguardo PDF (v{ver_pdf})",
                    data=pdf_acta_bytes,
                    file_name=f"Acta_Resguardo_{tec_sel['nombre'].replace(' ', '_')}_v{ver_pdf}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                    key=f"dl_acta_pdf_{sel_tid}_{ver_pdf}",
                )
            else:
                st.button(
                    "📥 Descargar Acta de Resguardo PDF",
                    disabled=True,
                    use_container_width=True,
                    help="Asigna primero al menos una herramienta a esta caja",
                    key=f"dl_acta_pdf_dis_{sel_tid}",
                )

        with col_doc2:
            st.markdown("**2. Cargar Documento Firmado (PDF o Foto)**")
            if not can_edit:
                st.info("🔒 Solo Mantenimiento o Administración puede subir documentos firmados.")
            else:
                up_acta = st.file_uploader(
                    "Sube el acta escaneada (PDF) o foto desde celular (JPG/PNG — máx. 5 MB)",
                    type=["pdf", "png", "jpg", "jpeg"],
                    key=f"up_acta_file_{sel_tid}",
                )
                nota_acta = st.text_input(
                    "Nota de entrega / actualización (opcional)",
                    placeholder="Ej. Entrega inicial de ingreso / Se agregó pinza amperimétrica",
                    key=f"up_acta_nota_{sel_tid}",
                )
                if st.button(
                    "💾 Guardar Documento Firmado en el Portal",
                    type="primary",
                    disabled=(up_acta is None or not items_caja),
                    use_container_width=True,
                    key=f"btn_save_acta_{sel_tid}",
                ):
                    ok_a, msg_a = db_module.guardar_acta_firmada_caja(
                        tecnico_id=sel_tid,
                        tecnico_nombre=tec_sel["nombre"],
                        nombre_archivo=up_acta.name,
                        mime_type=up_acta.type or "application/pdf",
                        file_bytes=up_acta.getvalue(),
                        subido_por=(user or {}).get("name", ""),
                        notas=nota_acta,
                    )
                    if ok_a:
                        st.session_state["ch_feedback_msg"] = f"✅ {msg_a}"
                        st.rerun()
                    else:
                        st.error(msg_a)

        # Visualización / Descarga del Acta Firmada Vigente y Versiones Anteriores
        if actas_tec:
            st.divider()
            acta_top_meta = actas_tec[0]
            acta_top_full = db_module.get_acta_caja_por_id(acta_top_meta["id"])
            if acta_top_full and acta_top_full.get("contenido_b64"):
                raw_bytes = base64.b64decode(acta_top_full["contenido_b64"])
                vc1, vc2 = st.columns([2.2, 1.1], vertical_alignment="center")
                vc1.markdown(
                    f"📎 **Última Acta Firmada Guardada (`v{acta_top_full['version_num']}`):** "
                    f"`{acta_top_full['nombre_archivo']}` • Subida: `{acta_top_full['fecha_subida']}` "
                    f"• {acta_top_full['total_items']} herr. ({moneda_sim}{float(acta_top_full['valor_total']):,.2f})"
                    + (f"  \n_{acta_top_full['notas']}_" if acta_top_full.get("notas") else "")
                )
                vc2.download_button(
                    f"⬇️ Descargar Firmada (v{acta_top_full['version_num']})",
                    data=raw_bytes,
                    file_name=acta_top_full["nombre_archivo"],
                    mime=acta_top_full.get("mime_type") or "application/pdf",
                    use_container_width=True,
                    key=f"dl_signed_top_{acta_top_full['id']}",
                )
                if str(acta_top_full.get("mime_type") or "").startswith("image/"):
                    with st.expander("🖼️ Ver vista previa del documento firmado", expanded=False):
                        st.image(raw_bytes, caption=f"Acta firmada v{acta_top_full['version_num']} — {tec_sel['nombre']}", use_container_width=True)

            if len(actas_tec) > 1:
                with st.expander(f"📚 Historial de Actas Anteriores ({len(actas_tec) - 1} versión(es) previa(s))", expanded=False):
                    for ac_old in actas_tec[1:]:
                        ac_full = db_module.get_acta_caja_por_id(ac_old["id"])
                        oc1, oc2, oc3 = st.columns([2.6, 1.0, 0.5], vertical_alignment="center")
                        oc1.markdown(
                            f"• **v{ac_old['version_num']}** — `{ac_old['nombre_archivo']}` ({ac_old['fecha_subida']}) "
                            f"• {ac_old['total_items']} herr. • {moneda_sim}{ac_old['valor_total']:,.2f}"
                        )
                        if ac_full and ac_full.get("contenido_b64"):
                            oc2.download_button(
                                "⬇️ Descargar",
                                data=base64.b64decode(ac_full["contenido_b64"]),
                                file_name=ac_full["nombre_archivo"],
                                mime=ac_full.get("mime_type") or "application/pdf",
                                use_container_width=True,
                                key=f"dl_signed_old_{ac_old['id']}",
                            )
                        if is_admin and oc3.button("🗑️", key=f"del_acta_old_{ac_old['id']}", help="Eliminar versión histórica"):
                            db_module.delete_acta_caja(ac_old["id"])
                            st.rerun()


def _render_subtab_arqueos(db_module, charts_module, is_admin, can_edit, user, hoy, moneda_sim):
    tecs_all = db_module.get_tecnicos_planta(solo_activos=False)
    if not tecs_all:
        st.info("No hay técnicos registrados todavía.")
        return

    tecs_map = {int(t["id"]): t for t in tecs_all}

    # --- 1. FORMULARIO DE NUEVO ARQUEO PERIÓDICO ---
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**📋 Realizar Nuevo Arqueo / Auditoría de Caja de Herramientas**")
        st.caption(
            "Selecciona el técnico para cargar automáticamente todas las herramientas fijas bajo su custodia, "
            "confirma su estado físico uno por uno y guarda el registro auditable."
        )

        sel_tid_arq = st.selectbox(
            "👷 Técnico a Auditar",
            list(tecs_map.keys()),
            format_func=lambda tid: f"👷 {tecs_map[tid]['nombre']} ({tecs_map[tid]['especialidad']})",
            key="arq_sel_tid",
        )
        tec_arq = tecs_map[sel_tid_arq]
        items_arq = db_module.get_caja_herramientas_tecnico(tecnico_id=sel_tid_arq, solo_activas=True)

        if not items_arq:
            st.warning(f"La caja fija de **{tec_arq['nombre']}** no tiene herramientas asignadas. Agrégalas en la pestaña **🧰 Cajas Fijas por Técnico y Actas**.")
        elif not can_edit:
            st.info("🔒 Solo Supervisión de Mantenimiento o Administración puede registrar arqueos.")
        else:
            st.markdown(f"**Verificación Física ({len(items_arq)} herramienta(s) en caja de {tec_arq['nombre']}):**")
            detalle_form = []
            for idx_i, it in enumerate(items_arq):
                iid = it["id"]
                rc1, rc2, rc3 = st.columns([2.3, 1.15, 1.35], vertical_alignment="center")
                mm_t = f" — _{it['marca_modelo']}_" if it.get("marca_modelo") else ""
                rc1.markdown(
                    f"**{idx_i + 1}. `{it['codigo']}` {it['nombre']}**{mm_t} "
                    f"(Cant: `{it['cantidad']:g}` • Valor: `{moneda_sim}{it['valor_subtotal']:,.2f}`)"
                )
                cur_est = it.get("estado") if it.get("estado") in db_module.ESTADOS_CAJA_HERRAMIENTA else "Conforme"
                est_sel = rc2.selectbox(
                    "Estado",
                    db_module.ESTADOS_CAJA_HERRAMIENTA,
                    index=db_module.ESTADOS_CAJA_HERRAMIENTA.index(cur_est),
                    format_func=_estado_caja_badge,
                    label_visibility="collapsed",
                    key=f"arq_est_{sel_tid_arq}_{iid}",
                )
                nota_i = rc3.text_input(
                    "Nota",
                    placeholder="Observación (opc.)...",
                    label_visibility="collapsed",
                    key=f"arq_nt_{sel_tid_arq}_{iid}",
                )
                detalle_form.append({
                    "item_id": iid,
                    "codigo": it["codigo"],
                    "nombre": it["nombre"],
                    "cantidad": it["cantidad"],
                    "valor_unitario": it["valor_unitario"],
                    "estado_hallado": est_sel,
                    "nota": nota_i.strip(),
                })

            st.divider()
            obs_gen_arq = st.text_area(
                "Observaciones Generales del Arqueo / Compromisos de Reposición",
                placeholder="Ej. Caja ordenada y limpia. Se aprueba reposición de destornillador plano por desgaste normal...",
                height=72,
                key=f"arq_obs_{sel_tid_arq}",
            )
            ac1, ac2 = st.columns([1.8, 1.2], vertical_alignment="center")
            chk_upd_est = ac1.checkbox(
                "Actualizar automáticamente el estado de cada herramienta en la caja con este arqueo",
                value=True,
                key=f"arq_upd_{sel_tid_arq}",
            )
            if ac2.button("✅ Guardar Arqueo Periódico", type="primary", use_container_width=True, key=f"btn_save_arq_{sel_tid_arq}"):
                ok_aq, msg_aq, _ = db_module.registrar_arqueo_caja(
                    tecnico_id=sel_tid_arq,
                    tecnico_nombre=tec_arq["nombre"],
                    supervisor=(user or {}).get("name", "Supervisor"),
                    detalle_lista=detalle_form,
                    observaciones=obs_gen_arq,
                    actualizar_estados_caja=chk_upd_est,
                )
                if ok_aq:
                    st.session_state["ch_feedback_msg"] = f"✅ {msg_aq}"
                    st.rerun()
                else:
                    st.error(msg_aq)

    # --- 2. HISTORIAL DE ARQUEOS REALIZADOS ---
    arqueos_all = db_module.get_arqueos_caja(limite=100)
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        hf1, hf2 = st.columns([2.0, 1.2], vertical_alignment="center")
        hf1.markdown(f"**📜 Historial de Arqueos Realizados ({len(arqueos_all)})**")
        tecs_arq_opts = ["Todos"] + sorted(list({a["tecnico_nombre"] for a in arqueos_all}))
        flt_t_arq = hf2.selectbox("Filtrar por técnico", tecs_arq_opts, label_visibility="collapsed", key="arq_hist_flt")

        arq_vis = [a for a in arqueos_all if flt_t_arq == "Todos" or a["tecnico_nombre"] == flt_t_arq]
        if arq_vis:
            df_aq = pd.DataFrame([
                {
                    "ID": f"ARQ-{a['id']}",
                    "Fecha": a["fecha_arqueo"],
                    "Técnico": a["tecnico_nombre"],
                    "Supervisor": a["supervisor"] or "-",
                    "Revisadas": a["total_revisadas"],
                    "Conformes": a["conformes"],
                    "Desgaste": a["desgaste"],
                    "Dañadas": a["danadas"],
                    "Extraviadas": a["extraviadas"],
                    "Cumplimiento": f"{a['cumplimiento_pct']:.1f}%",
                    f"Valor Extrav. ({moneda_sim})": a["valor_extraviado"],
                }
                for a in arq_vis
            ])
            st.dataframe(df_aq, use_container_width=True, hide_index=True)

            if charts_module is not None:
                st.download_button(
                    "📥 Exportar Historial de Arqueos a Excel (.xlsx)",
                    data=charts_module.build_excel_buffer(list(df_aq.columns), df_aq.values.tolist(), "Arqueos_Herramientas"),
                    file_name="Historial_Arqueos_Herramientas.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="dl_arq_xlsx",
                )

            st.markdown("**🔎 Detalle y Reporte PDF por Arqueo:**")
            for a_rec in arq_vis[:15]:
                ico_a = "🔴" if a_rec["extraviadas"] > 0 else ("🟡" if a_rec["danadas"] > 0 else "🟢")
                with st.expander(
                    f"{ico_a} ARQ-{a_rec['id']} • {a_rec['fecha_arqueo']} — {a_rec['tecnico_nombre']} "
                    f"({a_rec['cumplimiento_pct']:.1f}% • {a_rec['extraviadas']} ext. / {a_rec['danadas']} dañ.)",
                    expanded=False,
                ):
                    if a_rec.get("observaciones"):
                        st.caption(f"📝 **Observaciones:** {a_rec['observaciones']}")
                    if a_rec.get("detalle"):
                        df_det = pd.DataFrame([
                            {
                                "Código": d.get("codigo", "-"),
                                "Herramienta": d.get("nombre", "-"),
                                "Cant.": d.get("cantidad", 1),
                                "Estado Hallado": _estado_caja_badge(d.get("estado_hallado", "Conforme")),
                                "Observación": d.get("nota") or "-",
                            }
                            for d in a_rec["detalle"]
                        ])
                        st.dataframe(df_det, use_container_width=True, hide_index=True)
                    if charts_module is not None:
                        pdf_aq = charts_module.build_pdf_arqueo_herramientas(
                            a_rec,
                            tecnico_info=tecs_map.get(int(a_rec["tecnico_id"])),
                            moneda_sim=moneda_sim,
                        )
                        st.download_button(
                            f"📥 Descargar Reporte de Arqueo PDF (ARQ-{a_rec['id']})",
                            data=pdf_aq,
                            file_name=f"Arqueo_{a_rec['id']}_{a_rec['tecnico_nombre'].replace(' ', '_')}.pdf",
                            mime="application/pdf",
                            use_container_width=True,
                            key=f"dl_arq_pdf_{a_rec['id']}",
                        )
        else:
            st.caption("Aún no se han registrado arqueos periódicos de cajas de herramientas.")


def render_control_herramientas_tab(
    db_module,
    logic_module,
    charts_module=None,
    is_admin: bool = False,
    can_edit: bool = False,
    user: dict | None = None,
) -> None:
    st.subheader("🧰 Control de Herramientas e Instrumentos de Taller")

    if st.session_state.get("ch_feedback_msg"):
        st.success(st.session_state.pop("ch_feedback_msg"))
    if st.session_state.get("ch_error_msg"):
        st.error(st.session_state.pop("ch_error_msg"))

    hoy = date.today()
    herr_all = db_module.get_herramientas_inventario()
    tecs_act = [t["nombre"] for t in db_module.get_tecnicos_planta(solo_activos=True)]
    pres_cur = db_module.get_presupuesto_anio(str(hoy.year))
    moneda_sim = pres_cur.get("simbolo") or "$"

    tab_alm, tab_cajas, tab_arq = st.tabs([
        "🏬 Almacén y Préstamos Temporales",
        "🧰 Cajas Fijas por Técnico y Actas",
        "📋 Arqueos Periódicos (Auditoría)",
    ])

    with tab_alm:
        _render_subtab_almacen_prestamos(db_module, charts_module, is_admin, can_edit, user, hoy, herr_all, tecs_act)

    with tab_cajas:
        _render_subtab_cajas_fijas(db_module, charts_module, is_admin, can_edit, user, hoy, moneda_sim)

    with tab_arq:
        _render_subtab_arqueos(db_module, charts_module, is_admin, can_edit, user, hoy, moneda_sim)


# ==============================================================================
# 3. PESTAÑA: 🏢 CONTROL POR SEDE (COMPARATIVA EJECUTIVA MULTI-PLANTA)
# ==============================================================================

def render_control_por_sede_tab(
    db_module,
    logic_module,
    charts_module=None,
    is_admin: bool = False,
    user: dict | None = None,
) -> None:
    st.subheader("🏢 Control por Sede — Panel Ejecutivo Multi-Planta")

    cfg = db_module.get_config()
    sedes, sede_por_area = db_module.get_sedes_config(cfg)
    matriz = db_module.get_matriz_solicitudes()
    anios_disp = db_module.get_anios_disponibles(matriz)
    cur_y = str(date.today().year)
    idx_y = anios_disp.index(cur_y) if cur_y in anios_disp else max(0, len(anios_disp) - 1)

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        c1, c2 = st.columns([1.0, 1.2])
        sel_anio = c1.selectbox("Año a Comparar", anios_disp, index=idx_y, key="cs_anio")
        sel_mes = c2.selectbox("Mes", ["Todos"] + logic_module.NOMBRES_MESES, key="cs_mes")

    if len(sedes) <= 1:
        st.info(
            "🏢 Actualmente tienes **1 Sede configurada** (`Sede Principal`). "
            "Cuando la empresa crezca o incorpore nuevas plantas/sucursales, agrega más sedes y vincula cada Área desde "
            "**➕ Activo/Área → 🏢 Sedes** para ver aquí la comparativa automática entre plantas."
        )

    fallas_all = [
        f for f in db_module.get_historial_fallas()
        if str(f.get("anio")) == str(sel_anio) and (sel_mes == "Todos" or f.get("mes") == sel_mes)
    ]
    tkts_ab = db_module.get_tickets("Abierto")
    res_costos_global = db_module.calcular_resumen_costos(sel_anio, mes=sel_mes, area="Todas")
    sim = res_costos_global["presupuesto"]["simbolo"]
    libro = res_costos_global["libro"]
    ht_per = logic_module.calcular_horas_totales(sel_mes, sel_anio)
    meses_eval = logic_module.NOMBRES_MESES if sel_mes == "Todos" else [sel_mes]

    filas_sede = []
    for s_obj in sedes:
        s_nom = s_obj["nombre"]
        areas_s = [a for a, sd in sede_por_area.items() if sd == s_nom]
        areas_s_set = set(areas_s)

        n_eqs = sum(len((cfg.get("equiposPorArea") or {}).get(a, [])) for a in areas_s)
        f_s = [f for f in fallas_all if f.get("area") in areas_s_set]
        n_av = sum(int(f.get("averias") or 1) for f in f_s)
        hrs_par = round(sum(float(f.get("tiempo") or 0.0) for f in f_s), 2)
        disp = round(max(0.0, ((ht_per - hrs_par) / ht_per) * 100.0), 2) if ht_per > 0 else 100.0
        mttr = round(hrs_par / n_av, 2) if n_av > 0 else 0.0

        pp = pr = cre = res_t = 0
        for m_k in meses_eval:
            for item in matriz.get(sel_anio, {}).get(m_k, []):
                if item.get("area") in areas_s_set:
                    pp += int(item.get("prevProgramados") or 0)
                    pr += int(item.get("prevRealizados") or 0)
                    cre += int(item.get("creadas") or 0)
                    res_t += int(item.get("resueltas") or 0)
        pmp = round((pr / pp) * 100.0, 1) if pp > 0 else 100.0
        ab_s = sum(1 for t in tkts_ab if t.get("area") in areas_s_set)
        costo_s = round(sum(float(r.get("Monto") or 0.0) for r in libro if r.get("Área") in areas_s_set), 2)

        filas_sede.append({
            "Sede": s_nom,
            "Ciudad": s_obj.get("ciudad") or "-",
            "Áreas": len(areas_s),
            "Equipos": n_eqs,
            "OTs Abiertas": ab_s,
            "Averías": n_av,
            "Horas Parada": hrs_par,
            "Disponibilidad (%)": disp,
            "MTTR (h)": mttr,
            "Cumplimiento PMP (%)": pmp,
            f"Costo ({sim})": costo_s,
            "_areas_list": areas_s,
        })

    # KPIs Consolidados Multi-Sede
    tot_eq_all = sum(x["Equipos"] for x in filas_sede)
    prom_disp = round(sum(x["Disponibilidad (%)"] for x in filas_sede) / len(filas_sede), 2) if filas_sede else 100.0
    prom_pmp = round(sum(x["Cumplimiento PMP (%)"] for x in filas_sede) / len(filas_sede), 1) if filas_sede else 100.0
    tot_costo = sum(x[f"Costo ({sim})"] for x in filas_sede)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("🏢 Sedes Activas", len(filas_sede), f"{tot_eq_all} equipos totales")
    k2.metric("🟢 Disponibilidad Prom.", f"{prom_disp:.2f}%", f"{sel_mes} {sel_anio}")
    k3.metric("✅ Cumplimiento PMP Prom.", f"{prom_pmp:.1f}%", "Consolidado")
    k4.metric(f"💰 Costo Total Multi-Sede", f"{sim}{tot_costo:,.2f}", f"{sel_mes} {sel_anio}")

    # Gráficos comparativos
    df_s = pd.DataFrame(filas_sede)
    n_sedes_g = len(df_s)
    w_sede_bar = 0.28 if n_sedes_g == 1 else (0.36 if n_sedes_g == 2 else None)

    cg1, cg2 = st.columns(2)
    with cg1:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            fig_s1 = go.Figure()
            bar_kw_1 = dict(width=w_sede_bar) if w_sede_bar else {}
            fig_s1.add_trace(go.Bar(
                name="Disponibilidad (%)",
                x=df_s["Sede"],
                y=df_s["Disponibilidad (%)"],
                marker=dict(color="#10b981", line=dict(color="#059669", width=1)),
                text=[f"<b>{v:.1f}%</b>" for v in df_s["Disponibilidad (%)"]],
                textposition="outside",
                textfont=dict(size=11, color="#065f46"),
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>Disponibilidad: %{y:.1f}%<extra></extra>",
                **bar_kw_1,
            ))
            fig_s1.add_trace(go.Bar(
                name="Cumplimiento PMP (%)",
                x=df_s["Sede"],
                y=df_s["Cumplimiento PMP (%)"],
                marker=dict(color="#0284c7", line=dict(color="#0369a1", width=1)),
                text=[f"<b>{v:.1f}%</b>" for v in df_s["Cumplimiento PMP (%)"]],
                textposition="outside",
                textfont=dict(size=11, color="#0f294a"),
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>Cumplimiento PMP: %{y:.1f}%<extra></extra>",
                **bar_kw_1,
            ))
            fig_s1.update_layout(
                title=dict(text="<b>Disponibilidad vs. Cumplimiento PMP por Sede</b>", x=0.5, xanchor="center", font=dict(color="#0f294a", size=14)),
                barmode="group",
                bargap=0.28,
                bargroupgap=0.12,
                barcornerradius=7,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                height=335,
                margin=dict(l=40, r=24, t=72, b=36),
                xaxis=dict(showgrid=False, showline=True, linecolor="#cbd5e1", tickfont=dict(size=11.5, color="#334155")),
                yaxis=dict(range=[0, 122], ticksuffix="%", gridcolor="#e2e8f0", zerolinecolor="#cbd5e1"),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5, font=dict(size=11.5)),
            )
            st.plotly_chart(fig_s1, use_container_width=True)

    with cg2:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            cost_col = f"Costo ({sim})"
            cost_vals = [float(v or 0.0) for v in df_s[cost_col]]
            hrs_vals = [float(v or 0.0) for v in df_s["Horas Parada"]]
            max_c_s = max([1.0] + cost_vals)
            max_h_s = max([1.0] + hrs_vals)
            bar_kw_2 = dict(width=0.35 if n_sedes_g == 1 else (0.45 if n_sedes_g == 2 else None))
            if bar_kw_2["width"] is None:
                bar_kw_2 = {}

            fig_s2 = go.Figure()
            fig_s2.add_trace(go.Bar(
                name=f"Costo ({sim})",
                x=df_s["Sede"],
                y=cost_vals,
                marker=dict(color="#0284c7", line=dict(color="#0f294a", width=1)),
                text=[f"<b>{sim}{v:,.0f}</b>" if v > 0 else f"{sim}0" for v in cost_vals],
                textposition="outside",
                textfont=dict(size=11, color="#0f294a"),
                cliponaxis=False,
                hovertemplate=f"<b>%{{x}}</b><br>Costo: {sim}%{{y:,.2f}}<extra></extra>",
                **bar_kw_2,
            ))
            fig_s2.add_trace(go.Scatter(
                name="Horas Parada",
                x=df_s["Sede"],
                y=hrs_vals,
                mode="lines+markers+text",
                yaxis="y2",
                line=dict(color="#ef4444", width=2.8, shape="spline", smoothing=0.35),
                marker=dict(size=8.5, color="#ef4444", line=dict(color="#ffffff", width=1.8)),
                text=[f"{v:.1f}h" for v in hrs_vals],
                textposition="top center",
                textfont=dict(size=10.5, color="#b91c1c"),
                cliponaxis=False,
                hovertemplate="<b>%{x}</b><br>Horas Parada: %{y:.2f} h<extra></extra>",
            ))
            fig_s2.update_layout(
                title=dict(text="<b>Costo de Mantenimiento y Horas de Parada por Sede</b>", x=0.5, xanchor="center", font=dict(color="#0f294a", size=14)),
                barcornerradius=7,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="#f8fafc",
                height=335,
                margin=dict(l=48, r=50, t=72, b=36),
                xaxis=dict(showgrid=False, showline=True, linecolor="#cbd5e1", tickfont=dict(size=11.5, color="#334155")),
                yaxis=dict(title=f"Costo ({sim})", range=[0, max_c_s * 1.26], gridcolor="#e2e8f0", zerolinecolor="#cbd5e1"),
                yaxis2=dict(title="Horas Parada", range=[0, max_h_s * 1.28], overlaying="y", side="right", showgrid=False),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5, font=dict(size=11.5)),
            )
            st.plotly_chart(fig_s2, use_container_width=True)

    # Tabla comparativa + distribución de áreas
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown("**📊 Tabla Comparativa Ejecutiva por Sede**")
        cols_vis = [c for c in df_s.columns if not c.startswith("_")]
        st.dataframe(df_s[cols_vis], use_container_width=True, hide_index=True)
        if charts_module is not None:
            st.download_button(
                f"📥 Exportar Comparativa Multi-Sede ({sel_mes} {sel_anio}) a Excel (.xlsx)",
                data=charts_module.build_excel_buffer(cols_vis, df_s[cols_vis].values.tolist(), "Control_por_Sede"),
                file_name=f"Control_por_Sede_{sel_mes}_{sel_anio}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="cs_dl_xlsx",
            )

    with st.expander("📍 Distribución de Áreas asignadas a cada Sede", expanded=False):
        for fs in filas_sede:
            areas_txt = ", ".join(fs["_areas_list"]) if fs["_areas_list"] else "Sin áreas asignadas"
            st.markdown(f"• **🏢 {fs['Sede']}** ({fs['Ciudad']}): _{areas_txt}_")
        if is_admin:
            if st.button("➕ Gestionar Sedes y Asignación de Áreas", key="btn_cs_open_maestros"):
                st.session_state["tab_modal_activos"] = "🏢 Sedes"
                st.session_state["modal_activos_abierto"] = True
                st.rerun()
