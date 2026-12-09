"""
Energy & Control — Módulo de Alertas por Voz y Push Móvil ntfy (Por Departamento y Equipos Críticos)
Archivo: modulo_alertas_voz.py

Permite configurar desde una pestaña dedicada en el menú lateral:
  1. Qué departamentos escuchan la alerta por voz al generarse un Ticket / OT (y para qué prioridades).
  2. Qué departamentos escuchan la alerta por voz cuando un equipo importante o crítico
     (Criticidad A/B/C o selección manual prioritaria) entra en ALARMA o ADVERTENCIA
     (telemetría IoT en vivo, máquina Detenida por falla o Centro de Alarmas),
     con cooldown anti-fatiga (ISA-18.2) y tono acústico diferenciado.
  3. Notificaciones Push móviles vía ntfy por departamento (funciona sin sesión iniciada y con
     la pantalla apagada en Android e iOS, con guía de lectura automática por voz en Android).
  4. Radar en vivo de equipos vigilados y pruebas directas de audio en el navegador.
"""

from __future__ import annotations

import html
import json
from datetime import datetime
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


def reproducir_alerta_voz_js(texto_voz: str, nonce_id: str, tipo_tono: str = "ticket") -> None:
    """
    Reproduce un tono acústico industrial (Web Audio API) diferenciado por tipo de evento
    y anuncia el mensaje por voz en español (Web Speech API) en el navegador actual.
    tipo_tono: 'ticket' | 'advertencia' | 'critico'
    """
    txt_js = json.dumps(str(texto_voz or ""), ensure_ascii=False)
    nonce_js = json.dumps(str(nonce_id or ""), ensure_ascii=False)
    tono_js = json.dumps(str(tipo_tono or "ticket").strip().lower(), ensure_ascii=False)
    components.html(f"""
    <script>
    (function() {{
        try {{
            var key = "ec_last_spoken_nonce";
            var nonce = {nonce_js};
            var tipoTono = {tono_js};
            if (window.parent && window.parent.sessionStorage) {{
                if (window.parent.sessionStorage.getItem(key) === nonce) return;
                window.parent.sessionStorage.setItem(key, nonce);
            }}
            // 1. Tono acústico diferenciado según criticidad
            var speechDelayMs = 340;
            try {{
                var AudioCtx = (window.parent && (window.parent.AudioContext || window.parent.webkitAudioContext)) || window.AudioContext || window.webkitAudioContext;
                if (AudioCtx) {{
                    var ctx = new AudioCtx();
                    var pattern = [
                        {{d: 0.00, f: 880, dur: 0.18, g: 0.14, w: "sine"}},
                        {{d: 0.22, f: 1175, dur: 0.18, g: 0.14, w: "sine"}}
                    ];
                    if (tipoTono === "advertencia") {{
                        pattern = [
                            {{d: 0.00, f: 784, dur: 0.16, g: 0.16, w: "triangle"}},
                            {{d: 0.20, f: 988, dur: 0.16, g: 0.16, w: "triangle"}},
                            {{d: 0.40, f: 784, dur: 0.20, g: 0.16, w: "triangle"}}
                        ];
                        speechDelayMs = 640;
                    }} else if (tipoTono === "critico") {{
                        pattern = [
                            {{d: 0.00, f: 1046, dur: 0.15, g: 0.20, w: "triangle"}},
                            {{d: 0.18, f: 1397, dur: 0.15, g: 0.20, w: "triangle"}},
                            {{d: 0.38, f: 1046, dur: 0.15, g: 0.20, w: "triangle"}},
                            {{d: 0.56, f: 1397, dur: 0.22, g: 0.20, w: "triangle"}}
                        ];
                        speechDelayMs = 820;
                    }}
                    pattern.forEach(function(p) {{
                        var osc = ctx.createOscillator();
                        var gain = ctx.createGain();
                        osc.type = p.w;
                        osc.frequency.value = p.f;
                        gain.gain.setValueAtTime(p.g, ctx.currentTime + p.d);
                        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + p.d + p.dur);
                        osc.connect(gain);
                        gain.connect(ctx.destination);
                        osc.start(ctx.currentTime + p.d);
                        osc.stop(ctx.currentTime + p.d + p.dur + 0.02);
                    }});
                }}
            }} catch (eAudio) {{}}

            // 2. Locución por voz en español (Web Speech API)
            var synth = (window.parent && window.parent.speechSynthesis) || window.speechSynthesis;
            if (synth) {{
                var hablar = function() {{
                    try {{
                        synth.cancel();
                        var msg = new SpeechSynthesisUtterance({txt_js});
                        msg.lang = "es-ES";
                        msg.rate = tipoTono === "critico" ? 1.02 : 0.98;
                        msg.pitch = 1.0;
                        msg.volume = 1.0;
                        var voices = synth.getVoices() || [];
                        var esVoice = voices.find(function(v) {{ return v.lang && v.lang.toLowerCase().startsWith("es"); }});
                        if (esVoice) msg.voice = esVoice;
                        synth.speak(msg);
                    }} catch (eSp) {{}}
                }};
                setTimeout(hablar, speechDelayMs);
            }}
        }} catch (e) {{}}
    }})();
    </script>
    """, height=0, width=0)


def construir_texto_voz_criticos(
    alertas_lista: list[dict],
    depto_usuario: str = "",
    tono_urgente_criticos: bool = True,
) -> tuple[str, str]:
    """
    Construye el mensaje hablado en español y el tipo de tono ('critico' o 'advertencia')
    a partir de la lista de equipos importantes/críticos actualmente en alerta o alarma.
    """
    if not alertas_lista:
        return "", "advertencia"

    hay_alarma = any(a.get("nivel") == "ALARMA" for a in alertas_lista)
    tipo_tono = "critico" if (hay_alarma and tono_urgente_criticos) else "advertencia"
    top = alertas_lista[0]
    crit_lbl = {
        "A": "criticidad A, equipo crítico",
        "B": "criticidad B, equipo importante",
        "C": "criticidad C, equipo prioritario",
    }.get(top.get("criticidad", "B"), "equipo vigilado")

    eq_nom = str(top.get("equipo") or "equipo de planta").replace("#", "número ")
    area_nom = str(top.get("area") or "planta")
    motivo = str(top.get("motivo_principal") or "condición fuera de rango").split(";")[0][:120]
    pref_depto = f"Atención {depto_usuario}. " if (depto_usuario or "").strip() else "Atención planta. "

    if len(alertas_lista) == 1:
        encab = "Alarma de equipo crítico" if top.get("nivel") == "ALARMA" else "Advertencia en equipo vigilado"
        texto = f"{pref_depto}{encab}, {crit_lbl}. {eq_nom}, en el área de {area_nom}, reporta: {motivo}."
    else:
        n_al = sum(1 for a in alertas_lista if a.get("nivel") == "ALARMA")
        n_ad = len(alertas_lista) - n_al
        resumen_n = (
            f"{n_al} en alarma y {n_ad} en advertencia"
            if (n_al > 0 and n_ad > 0) else
            (f"{n_al} equipos en alarma" if n_al > 0 else f"{n_ad} equipos en advertencia")
        )
        texto = (
            f"{pref_depto}Alerta en {len(alertas_lista)} equipos vigilados, {resumen_n}. "
            f"Prioridad principal: {eq_nom}, {crit_lbl}, en {area_nom}, con {motivo}."
        )
    return texto, tipo_tono


def render_alertas_voz_tab(
    db_module,
    is_admin: bool = False,
    is_superadmin: bool = False,
    user: dict | None = None,
    sede_activa: str = "Todas las Sedes",
    multi_sede_activo: bool = False,
) -> None:
    st.subheader("🔊 Alertas por Voz y Push Móvil (ntfy) — Departamentos y Equipos Críticos")
    st.caption(
        "Configura qué **departamentos** escuchan los avisos por voz en el portal, activa el monitoreo de **equipos críticos/importantes** "
        "y despacha **notificaciones Push vía ntfy** a los teléfonos de técnicos en planta aunque no tengan sesión iniciada."
    )

    if st.session_state.get("voz_cfg_feedback"):
        st.success(st.session_state.pop("voz_cfg_feedback"))
    if st.session_state.get("voz_cfg_error"):
        st.error(st.session_state.pop("voz_cfg_error"))

    # Ejecutar pruebas de voz disparadas en esta pestaña
    test_req = st.session_state.pop("voz_tab_test_req", None)
    if isinstance(test_req, dict) and test_req.get("texto"):
        reproducir_alerta_voz_js(
            test_req["texto"],
            test_req.get("nonce", f"vtab_{datetime.now().strftime('%H%M%S%f')}"),
            tipo_tono=test_req.get("tono", "ticket"),
        )

    cfg = db_module.get_config()
    vcfg = db_module.get_alertas_voz_config(cfg)
    deptos_cat = [str(d).strip() for d in (cfg.get("departamentos") or db_module.DEFAULT_DEPARTAMENTOS) if str(d).strip()]
    base_areas = (
        db_module.get_areas_de_sede(sede_activa, cfg)
        if multi_sede_activo else
        list((cfg.get("equiposPorArea") or {}).keys())
    )

    catalogo_eq = db_module.get_catalogo_equipos_criticidad(cfg=cfg, areas_filtro=base_areas)
    crits_set = set(vcfg.get("criticidades_vigiladas") or [])
    manual_set = set(vcfg.get("equipos_vigilados_keys") or [])
    eqs_vigilados = [e for e in catalogo_eq if (e["criticidad"] in crits_set) or (e["equipo_key"] in manual_set)]
    alertas_crit_live = db_module.escanear_equipos_criticos_en_alerta(cfg=cfg, voz_cfg=vcfg, areas_filtro=base_areas)

    # Calcular canales ntfy activos (al menos un tema resuelto para los departamentos habilitados)
    deptos_union_push = sorted(set((vcfg.get("departamentos_tickets") or []) + (vcfg.get("departamentos_criticos") or [])))
    temas_activos_ntfy = [
        db_module.resolver_tema_ntfy_departamento(d, voz_cfg=vcfg)
        for d in deptos_union_push
    ]
    temas_activos_ntfy = [t for t in temas_activos_ntfy if t]

    # KPIs rápidos
    n_al_live = sum(1 for a in alertas_crit_live if a["nivel"] == "ALARMA")
    n_ad_live = sum(1 for a in alertas_crit_live if a["nivel"] == "ADVERTENCIA")
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric(
        "🎫 Deptos. Tickets",
        f"{len(vcfg['departamentos_tickets'])}/{len(deptos_cat)}" if vcfg["habilitada_tickets"] else "Apagado",
        ", ".join(vcfg["departamentos_tickets"][:2]) + ("…" if len(vcfg["departamentos_tickets"]) > 2 else "") if vcfg["habilitada_tickets"] else "Deshabilitado",
    )
    k2.metric(
        "🚨 Deptos. Críticos",
        f"{len(vcfg['departamentos_criticos'])}/{len(deptos_cat)}" if vcfg["habilitada_criticos"] else "Apagado",
        ", ".join(vcfg["departamentos_criticos"][:2]) + ("…" if len(vcfg["departamentos_criticos"]) > 2 else "") if vcfg["habilitada_criticos"] else "Deshabilitado",
    )
    k3.metric(
        "🏭 Equipos Vigilados",
        f"{len(eqs_vigilados)}/{len(catalogo_eq)}",
        f"Crit. {'/'.join(vcfg['criticidades_vigiladas']) or '-'} + {len(manual_set)} manual",
    )
    k4.metric(
        "📲 Push Móvil (ntfy)",
        "Activo" if vcfg.get("ntfy_habilitado") else "Apagado",
        f"{len(set(temas_activos_ntfy))} canal(es) activos" if vcfg.get("ntfy_habilitado") else "Sin sesión móvil",
    )
    k5.metric(
        "📡 Incidencias Vivo",
        len(alertas_crit_live),
        f"🔴 {n_al_live} Alarma • 🟡 {n_ad_live} Adv." if alertas_crit_live else "Todo normal",
    )

    if not is_admin:
        st.info(
            "👁️ Estás viendo la configuración vigente en modo lectura. "
            "Solo los **Administradores** pueden modificar los permisos por departamento o reglas de equipos críticos, "
            "pero puedes consultar el **canal ntfy de tu departamento** para suscribir tu móvil y probar el audio."
        )

    tab_tkts, tab_crit, tab_ntfy, tab_radar = st.tabs([
        "🏢 Departamentos y Tickets (OTs)",
        "🚨 Equipos Críticos / Importantes",
        "📲 Push Móvil (ntfy — Sin Sesión)",
        "📡 Radar en Vivo y Pruebas de Voz",
    ])

    # =========================================================================
    # SUB-TAB 1: DEPARTAMENTOS HABILITADOS PARA TICKETS / OTs
    # =========================================================================
    with tab_tkts:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown("**🎫 Alerta por Voz y Push al Generarse un Nuevo Ticket / Orden de Trabajo**")
            st.caption(
                "Activa los departamentos cuyos usuarios escucharán el anuncio hablado, verán el aviso grande en pantalla "
                "y recibirán el Push móvil ntfy (si está habilitado) cada vez que se registre un ticket o Auto-OT IoT."
            )

            if is_admin:
                qb1, qb2, qb3 = st.columns([1.1, 1.2, 2.2])
                if qb1.button("🔧 Solo Mantenimiento", use_container_width=True, key="voz_tkt_solo_mant"):
                    for idx_d, d_nom in enumerate(deptos_cat):
                        st.session_state[f"voz_tkt_dep_{idx_d}"] = (d_nom.lower() == "mantenimiento")
                    st.rerun()
                if qb2.button("🌐 Todos los Deptos.", use_container_width=True, key="voz_tkt_todos"):
                    for idx_d, _ in enumerate(deptos_cat):
                        st.session_state[f"voz_tkt_dep_{idx_d}"] = True
                    st.rerun()

            hab_tkt_in = st.toggle(
                "🔊 Habilitar alerta al generarse un Ticket / OT",
                value=bool(vcfg["habilitada_tickets"]),
                disabled=not is_admin,
                key="voz_in_hab_tkt",
            )

            st.markdown("**Departamentos autorizados para escuchar tickets:**")
            activos_tkt_low = {d.lower() for d in (vcfg.get("departamentos_tickets") or [])}
            cols_dt = st.columns(min(3, max(1, len(deptos_cat))))
            deptos_tkt_sel = []
            for idx_d, d_nom in enumerate(deptos_cat):
                k_cb = f"voz_tkt_dep_{idx_d}"
                if k_cb not in st.session_state:
                    st.session_state[k_cb] = (d_nom.lower() in activos_tkt_low)
                marcado = cols_dt[idx_d % len(cols_dt)].checkbox(
                    f"🏢 {d_nom}",
                    disabled=(not is_admin) or (not hab_tkt_in),
                    key=k_cb,
                )
                if marcado:
                    deptos_tkt_sel.append(d_nom)

            st.divider()
            p1, p2 = st.columns([1.6, 1.4], vertical_alignment="center")
            prios_tkt_sel = p1.multiselect(
                "Prioridades de ticket que activan la voz y el Push",
                db_module.PRIORIDADES_TICKET,
                default=[p for p in db_module.PRIORIDADES_TICKET if p in (vcfg.get("prioridades_tickets") or [])],
                disabled=(not is_admin) or (not hab_tkt_in),
                key="voz_in_prios_tkt",
                help="Si desmarcas 'Baja', los tickets de prioridad Baja no interrumpirán con voz ni Push.",
            )
            sa_siempre_in = p2.checkbox(
                "👑 Incluir siempre al Administrador Principal (en portal)",
                value=bool(vcfg.get("incluir_superadmin_siempre", True)),
                disabled=not is_admin,
                key="voz_in_sa_siempre",
                help="El Admin Principal escuchará las alertas activas en el navegador independientemente del departamento seleccionado.",
            )

            if is_admin:
                if st.button("💾 Guardar Permisos de Voz para Tickets", type="primary", use_container_width=True, key="btn_sv_voz_tkt"):
                    nuevo = dict(vcfg)
                    nuevo["habilitada_tickets"] = bool(hab_tkt_in)
                    nuevo["departamentos_tickets"] = deptos_tkt_sel
                    nuevo["prioridades_tickets"] = prios_tkt_sel or list(db_module.PRIORIDADES_TICKET)
                    nuevo["incluir_superadmin_siempre"] = bool(sa_siempre_in)
                    ok_s, msg_s = db_module.save_alertas_voz_config(nuevo)
                    if ok_s:
                        st.session_state["voz_cfg_feedback"] = f"✅ {msg_s}"
                        st.rerun()
                    else:
                        st.error(msg_s)

    # =========================================================================
    # SUB-TAB 2: EQUIPOS IMPORTANTES / CRÍTICOS EN ALERTA O ALARMA
    # =========================================================================
    with tab_crit:
        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown("**🚨 Alerta por Voz y Push para Equipos Importantes o Críticos en Alerta / Alarma**")
            st.caption(
                "Activa un aviso hablado inmediato (y Push ntfy si está encendido) cuando un equipo crítico/importante entra en **ALARMA** o **ADVERTENCIA** "
                "(telemetría IoT en vivo, parada por falla en Control de Máquinas o Centro de Alarmas), "
                "con control anti-fatiga (cooldown) para evitar repeticiones constantes."
            )

            hab_crit_in = st.toggle(
                "🚨 Habilitar alerta para Equipos Importantes / Críticos",
                value=bool(vcfg["habilitada_criticos"]),
                disabled=not is_admin,
                key="voz_in_hab_crit",
            )

            if is_admin:
                qc1, qc2, qc3, qc4 = st.columns([1.05, 1.35, 1.05, 1.15])
                if qc1.button("🔧 Solo Mant.", use_container_width=True, key="voz_cr_solo_mant"):
                    for idx_d, d_nom in enumerate(deptos_cat):
                        st.session_state[f"voz_cr_dep_{idx_d}"] = (d_nom.lower() == "mantenimiento")
                    st.rerun()
                if qc2.button("🏭 Mant. + Producción", use_container_width=True, key="voz_cr_mant_prod"):
                    for idx_d, d_nom in enumerate(deptos_cat):
                        st.session_state[f"voz_cr_dep_{idx_d}"] = (d_nom.lower() in ("mantenimiento", "producción", "produccion"))
                    st.rerun()
                if qc3.button("🌐 Todos", use_container_width=True, key="voz_cr_todos"):
                    for idx_d, _ in enumerate(deptos_cat):
                        st.session_state[f"voz_cr_dep_{idx_d}"] = True
                    st.rerun()

            st.markdown("**Departamentos autorizados para escuchar alertas de equipos críticos:**")
            activos_cr_low = {d.lower() for d in (vcfg.get("departamentos_criticos") or [])}
            cols_dc = st.columns(min(3, max(1, len(deptos_cat))))
            deptos_cr_sel = []
            for idx_d, d_nom in enumerate(deptos_cat):
                k_cb = f"voz_cr_dep_{idx_d}"
                if k_cb not in st.session_state:
                    st.session_state[k_cb] = (d_nom.lower() in activos_cr_low)
                marcado = cols_dc[idx_d % len(cols_dc)].checkbox(
                    f"🏢 {d_nom}",
                    disabled=(not is_admin) or (not hab_crit_in),
                    key=k_cb,
                )
                if marcado:
                    deptos_cr_sel.append(d_nom)

            st.divider()
            r1, r2 = st.columns([1.25, 1.25])
            crit_lbl_map = {
                "A": "🔴 A — Crítico (parada de planta / seguridad / GMP)",
                "B": "🟡 B — Importante (impacto operativo relevante)",
                "C": "🟢 C — Estándar (equipos auxiliares)",
            }
            crits_sel = r1.multiselect(
                "Niveles de criticidad vigilados (desde Control de Máquinas)",
                db_module.CRITICIDADES_MAQUINA,
                default=[c for c in db_module.CRITICIDADES_MAQUINA if c in (vcfg.get("criticidades_vigiladas") or [])],
                format_func=lambda k: crit_lbl_map.get(k, k),
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_crits",
            )
            estados_iot_sel = r2.multiselect(
                "Estados de Telemetría IoT que activan la alerta",
                ["ALARMA", "ADVERTENCIA"],
                default=[e for e in ["ALARMA", "ADVERTENCIA"] if e in (vcfg.get("estados_iot_voz") or [])],
                format_func=lambda k: "🔴 ALARMA (Condición crítica)" if k == "ALARMA" else "🟡 ADVERTENCIA (Alerta temprana)",
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_est_iot",
            )

            f1, f2, f3 = st.columns([1.2, 1.2, 1.0])
            inc_det_in = f1.checkbox(
                "🛑 Avisar si se marca 'Detenida por falla' (Control de Máquinas)",
                value=bool(vcfg.get("incluir_maquina_detenida", True)),
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_inc_det",
            )
            inc_cen_in = f2.checkbox(
                "🚨 Incluir alertas Críticas/Altas del Centro de Alarmas",
                value=bool(vcfg.get("incluir_alertas_centro", True)),
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_inc_cen",
            )
            tono_urg_in = f3.checkbox(
                "🔔 Tono urgente en ALARMAS",
                value=bool(vcfg.get("tono_urgente_criticos", True)),
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_tono_urg",
            )

            cat_map = {e["equipo_key"]: e["label"] for e in catalogo_eq}
            cat_keys = list(cat_map.keys())
            def_man = [k for k in (vcfg.get("equipos_vigilados_keys") or []) if k in cat_map]

            m1, m2 = st.columns([2.2, 0.9], vertical_alignment="bottom")
            eq_man_sel = m1.multiselect(
                "⭐ Equipos Prioritarios Adicionales (selección manual — vigilados aunque sean Criticidad C)",
                cat_keys,
                default=def_man,
                format_func=lambda k: cat_map.get(k, k),
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_eq_man",
            )
            cooldown_in = m2.number_input(
                "⏱️ Cooldown por equipo (min)",
                min_value=1,
                max_value=240,
                value=int(vcfg.get("cooldown_min", 15)),
                step=1,
                disabled=(not is_admin) or (not hab_crit_in),
                key="voz_in_cooldown",
                help="Tiempo mínimo antes de volver a anunciar por voz o Push la misma alarma si sigue activa.",
            )

            if is_admin:
                if st.button("💾 Guardar Reglas de Equipos Críticos / Importantes", type="primary", use_container_width=True, key="btn_sv_voz_crit"):
                    nuevo = dict(vcfg)
                    nuevo["habilitada_criticos"] = bool(hab_crit_in)
                    nuevo["departamentos_criticos"] = deptos_cr_sel
                    nuevo["criticidades_vigiladas"] = crits_sel
                    nuevo["estados_iot_voz"] = estados_iot_sel or ["ALARMA"]
                    nuevo["incluir_maquina_detenida"] = bool(inc_det_in)
                    nuevo["incluir_alertas_centro"] = bool(inc_cen_in)
                    nuevo["tono_urgente_criticos"] = bool(tono_urg_in)
                    nuevo["equipos_vigilados_keys"] = eq_man_sel
                    nuevo["cooldown_min"] = int(cooldown_in)
                    ok_s, msg_s = db_module.save_alertas_voz_config(nuevo)
                    if ok_s:
                        st.session_state["voz_cfg_feedback"] = f"✅ {msg_s}"
                        st.rerun()
                    else:
                        st.error(msg_s)

    # =========================================================================
    # SUB-TAB 3: PUSH MÓVIL POR DEPARTAMENTO (ntfy — SIN SESIÓN INICIADA)
    # =========================================================================
    with tab_ntfy:
        # Aplicar prefijo generado antes de instanciar el text_input
        if st.session_state.pop("ntfy_gen_pref_req", False):
            st.session_state["ntfy_in_prefijo"] = db_module.generar_prefijo_ntfy_seguro()

        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown("**📲 Notificaciones Push Móviles vía `ntfy` (Sin Sesión Iniciada y Pantalla Bloqueada)**")
            st.caption(
                "Envía alertas instantáneas al teléfono Android o iOS de los técnicos que caminan por planta **aunque no tengan sesión iniciada en el portal**. "
                "Cada departamento tiene su propio canal privado y respeta automáticamente los permisos y el cooldown configurados en las pestañas anteriores."
            )

            ntfy_hab_in = st.toggle(
                "📲 Habilitar envío Push móvil vía ntfy",
                value=bool(vcfg.get("ntfy_habilitado", False)),
                disabled=not is_admin,
                key="ntfy_in_hab",
            )

            nc1, nc2, nc3 = st.columns([1.25, 1.35, 0.9], vertical_alignment="bottom")
            ntfy_srv_in = nc1.text_input(
                "Servidor ntfy",
                value=vcfg.get("ntfy_servidor", "https://ntfy.sh"),
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_srv",
                help="Usa https://ntfy.sh (gratuito) o la URL de tu servidor ntfy privado.",
            )
            st.session_state.setdefault("ntfy_in_prefijo", vcfg.get("ntfy_prefijo_tema", ""))
            ntfy_pref_in = nc2.text_input(
                "Prefijo privado de planta *",
                placeholder="Ej. ec-planta-7a4f2c",
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_prefijo",
                help="Añade un código único para que tus canales en ntfy.sh sean privados e imposibles de adivinar.",
            )
            if is_admin:
                if nc3.button(
                    "🎲 Generar Prefijo",
                    disabled=not ntfy_hab_in,
                    use_container_width=True,
                    key="btn_ntfy_gen_pref",
                    help="Genera un prefijo aleatorio seguro para los canales de tu planta",
                ):
                    st.session_state["ntfy_gen_pref_req"] = True
                    st.rerun()

            nu1, nu2 = st.columns([1.4, 1.2])
            ntfy_url_in = nu1.text_input(
                "🔗 URL del Portal (opcional — abre el portal al tocar la notificación)",
                value=vcfg.get("ntfy_url_portal", ""),
                placeholder="https://tu-portal-mantenimiento.streamlit.app",
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_url",
            )
            ntfy_tok_in = nu2.text_input(
                "🔐 Token Bearer (opcional — solo servidor privado / ntfy Pro)",
                value=vcfg.get("ntfy_token", ""),
                type="password",
                placeholder="tk_...",
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_tok",
            )

            ev1, ev2 = st.columns(2)
            ntfy_ev_tkt = ev1.checkbox(
                "🎫 Enviar Push al generarse un nuevo Ticket / OT",
                value=bool(vcfg.get("ntfy_enviar_tickets", True)),
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_ev_tkt",
            )
            ntfy_ev_cri = ev2.checkbox(
                "🚨 Enviar Push cuando un Equipo Crítico/Importante entre en ALARMA o ADVERTENCIA",
                value=bool(vcfg.get("ntfy_enviar_criticos", True)),
                disabled=(not is_admin) or (not ntfy_hab_in),
                key="ntfy_in_ev_cri",
            )

            st.divider()
            st.markdown("**📡 Canales (`topics`) de Suscripción por Departamento**")
            st.caption(
                "Comparte el nombre del canal con el personal de cada departamento para que se suscriba en la app **ntfy**. "
                "Puedes dejar el campo vacío para usar el nombre automático `{prefijo}-{departamento}` o escribir un nombre personalizado."
            )

            pref_preview = db_module.slugify_ntfy_topic(ntfy_pref_in)
            temas_cur_map = vcfg.get("ntfy_temas_por_depto") or {}
            deptos_tkt_low = {d.lower() for d in (vcfg.get("departamentos_tickets") or [])}
            deptos_cri_low = {d.lower() for d in (vcfg.get("departamentos_criticos") or [])}
            depto_usr_low = str((user or {}).get("departamento") or "").strip().lower()

            temas_nuevos_map = {}
            th1, th2, th3, th4 = st.columns([1.25, 1.0, 1.8, 0.75])
            th1.caption("**Departamento**")
            th2.caption("**Alertas Activas**")
            th3.caption("**Tema / Canal ntfy (editable o automático)**")
            th4.caption("**Prueba**")

            for idx_d, d_nom in enumerate(deptos_cat):
                d_low = d_nom.lower()
                badges = []
                if d_low in deptos_tkt_low and vcfg.get("habilitada_tickets", True):
                    badges.append("🎫 Tickets")
                if d_low in deptos_cri_low and vcfg.get("habilitada_criticos", True):
                    badges.append("🚨 Críticos")
                badge_txt = " + ".join(badges) if badges else "⚪ Silenciado"

                auto_topic = f"{pref_preview}-{db_module.slugify_ntfy_topic(d_nom)}"[:64] if pref_preview else ""
                custom_val_cur = temas_cur_map.get(d_nom, "")

                rc1, rc2, rc3, rc4 = st.columns([1.25, 1.0, 1.8, 0.75], vertical_alignment="center")
                rc1.markdown(f"**🏢 {d_nom}**")
                rc2.caption(badge_txt)
                if is_admin:
                    val_in = rc3.text_input(
                        f"Canal {d_nom}",
                        value=custom_val_cur,
                        placeholder=auto_topic or "Genera un prefijo arriba o escribe un canal...",
                        disabled=not ntfy_hab_in,
                        label_visibility="collapsed",
                        key=f"ntfy_dep_topic_{idx_d}",
                    )
                    val_slug = db_module.slugify_ntfy_topic(val_in)
                    if val_slug:
                        temas_nuevos_map[d_nom] = val_slug
                    tema_efectivo = val_slug or auto_topic
                else:
                    tema_efectivo = db_module.resolver_tema_ntfy_departamento(d_nom, voz_cfg=vcfg)
                    if tema_efectivo:
                        rc3.code(tema_efectivo, language=None)
                    else:
                        rc3.caption("Sin canal configurado")

                puede_probar_dep = is_admin or (d_low == depto_usr_low)
                if rc4.button(
                    "📲 Probar",
                    disabled=(not tema_efectivo) or (not puede_probar_dep),
                    use_container_width=True,
                    key=f"btn_ntfy_test_dep_{idx_d}",
                    help=f"Envía un Push de prueba al canal '{tema_efectivo}'" if tema_efectivo else "Configura primero un prefijo o canal",
                ):
                    ok_t, msg_t = db_module.enviar_notificacion_ntfy(
                        tema=tema_efectivo,
                        titulo=f"Prueba Portal Mantenimiento ({d_nom})",
                        mensaje=(
                            f"Atención {d_nom}. Notificación Push de prueba enviada desde Energy & Control. "
                            f"Si escuchas o ves este mensaje con la pantalla bloqueada, tu canal '{tema_efectivo}' está listo."
                        ),
                        prioridad=4,
                        tags=["white_check_mark", "loudspeaker"],
                        click_url=ntfy_url_in if is_admin else vcfg.get("ntfy_url_portal", ""),
                        servidor=ntfy_srv_in if is_admin else vcfg.get("ntfy_servidor", "https://ntfy.sh"),
                        token=ntfy_tok_in if is_admin else vcfg.get("ntfy_token", ""),
                    )
                    if ok_t:
                        st.session_state["voz_cfg_feedback"] = f"✅ {msg_t}"
                    else:
                        st.session_state["voz_cfg_error"] = f"❌ {msg_t}"
                    st.rerun()

            if pref_preview and is_admin:
                st.markdown("**📋 Resumen rápido de canales listos para copiar y compartir:**")
                resumen_canales = []
                for d_nom in deptos_cat:
                    t_ef = temas_nuevos_map.get(d_nom) or (f"{pref_preview}-{db_module.slugify_ntfy_topic(d_nom)}"[:64] if pref_preview else "")
                    if t_ef:
                        resumen_canales.append(f"`{d_nom}` → `{t_ef}`")
                if resumen_canales:
                    st.markdown(" • ".join(resumen_canales))

            if is_admin:
                if st.button("💾 Guardar Configuración de Push Móvil (ntfy)", type="primary", use_container_width=True, key="btn_sv_voz_ntfy"):
                    if ntfy_hab_in and not pref_preview and not temas_nuevos_map:
                        st.error("⚠️ Pulsa **'🎲 Generar Prefijo'** o escribe al menos un canal de departamento antes de activar ntfy.")
                    else:
                        nuevo = dict(vcfg)
                        nuevo["ntfy_habilitado"] = bool(ntfy_hab_in)
                        nuevo["ntfy_servidor"] = (ntfy_srv_in or "https://ntfy.sh").strip().rstrip("/") or "https://ntfy.sh"
                        nuevo["ntfy_prefijo_tema"] = pref_preview
                        nuevo["ntfy_token"] = (ntfy_tok_in or "").strip()
                        nuevo["ntfy_enviar_tickets"] = bool(ntfy_ev_tkt)
                        nuevo["ntfy_enviar_criticos"] = bool(ntfy_ev_cri)
                        nuevo["ntfy_url_portal"] = (ntfy_url_in or "").strip()
                        nuevo["ntfy_temas_por_depto"] = temas_nuevos_map
                        ok_s, msg_s = db_module.save_alertas_voz_config(nuevo)
                        if ok_s:
                            st.session_state["voz_cfg_feedback"] = f"✅ {msg_s}"
                            st.rerun()
                        else:
                            st.error(msg_s)

        with st.expander("📱 Guía rápida: Instalar ntfy en el teléfono y activar lectura por voz manos libres", expanded=False):
            st.markdown(
                """
                **Paso 1 — Instalar y suscribir el teléfono (Android e iOS, 2 minutos):**
                1. Instala la app gratuita **ntfy** desde Google Play Store o Apple App Store (no requiere crear cuenta).
                2. Abre **ntfy**, pulsa el botón **`+`** y escribe exactamente el **Canal / Tema** de tu departamento (por ejemplo `ec-planta-7a4f2c-mantenimiento`).
                3. En Android, desactiva el ahorro de batería para **ntfy** (*Ajustes → Aplicaciones → ntfy → Batería → Sin restricciones*) para que llegue al instante con la pantalla apagada.
                4. Pulsa **📲 Probar** arriba y verifica que el teléfono suene y muestre la notificación aunque el navegador esté cerrado.

                **Paso 2 — Hacer que el teléfono Android lea el mensaje EN VOZ ALTA automáticamente (pantalla bloqueada):**
                * **Opción rápida (MacroDroid — gratuita):** Instala **MacroDroid** en el teléfono Android del técnico y crea la macro paso a paso:
                  1. Abre **MacroDroid** y pulsa **Añadir macro** (o ve a la pestaña **Macros** abajo y pulsa el botón **`+`**).
                  2. En la parte superior, donde dice *Introduce el nombre de la macro*, escribe: `Alertas Mantenimiento`.

                  **A) Configurar el Disparador (bloque rojo — Disparadores)**
                  1. Pulsa el botón **`+`** dentro del recuadro rojo **Disparadores**.
                  2. Selecciona *Eventos del dispositivo → Notificación*.
                  3. Elige **Notificación recibida** y pulsa **Aceptar**.
                  4. Marca **Seleccionar aplicación(es)** y pulsa **Aceptar**.
                     * Si Android te pide permiso de *"Acceso a notificaciones"*: pulsa **Aceptar**, busca **MacroDroid** en la lista que se abre, activa el interruptor, confirma el aviso de seguridad y vuelve atrás hacia MacroDroid.
                  5. En la lista de aplicaciones, busca **`ntfy`**, marca su casilla y pulsa **Aceptar**.
                  6. En la ventana *Contenido del texto*, deja marcada la opción **Cualquiera** (para que lea todas las alertas del canal) y pulsa **Aceptar**.

                  **B) Configurar la Acción de voz (bloque azul — Acciones)**
                  1. Pulsa el botón **`+`** dentro del recuadro azul **Acciones**.
                  2. Selecciona *Acciones del dispositivo → Hablar texto*.
                  3. En el campo *Introduce el texto a hablar*, no escribas las llaves a mano; usa el selector automático:
                     * Pulsa el botón **`...`** (tres puntos) a la derecha del cuadro de texto.
                     * Busca y toca **Título de notificación** (se insertará `{not_title}`).
                     * Escribe un punto y un espacio (`. `).
                     * Vuelve a pulsar **`...`**, busca y toca **Texto de notificación** (en MacroDroid se insertará `{notification}`).
                     * El cuadro debe quedar así: `{not_title}. {notification}`
                  4. En esa misma ventana de **Hablar texto**, revisa estas opciones antes de aceptar:
                     * **Idioma:** selecciona **Español**.
                     * **Canal de audio:** elige **Alarma** (recomendado para planta, porque suena incluso si el móvil está en vibración) o **Multimedia** (asegurándote de tener el volumen de multimedia subido).
                     * Pulsa el botón **Probar** dentro de esa misma ventana para confirmar que el teléfono habla en voz alta.
                  5. Pulsa **Aceptar**.

                  **C) Guardar y activar**
                  1. Pulsa el botón **Guardar** (el ícono blanco de disquete o marca de verificación en la esquina inferior derecha) para guardar la macro.
                  2. Vuelve a la pantalla principal de **MacroDroid** y comprueba que el interruptor general de la esquina superior derecha esté **ENCENDIDO** (color verde/azul) y que tu macro `Alertas Mantenimiento` también esté activada.

                  4. Prueba pulsando **📲 Probar** arriba con la pantalla bloqueada: el teléfono anunciará el ticket o la alarma de equipo crítico por el altavoz o auricular automáticamente.
                * **En iPhone (iOS):** Apple no permite lectura automática en segundo plano sin auriculares; con AirPods o auriculares compatibles, activa *Ajustes → Notificaciones → Anunciar notificaciones → ntfy*.
                """
            )

    # =========================================================================
    # SUB-TAB 4: RADAR EN VIVO Y PRUEBAS DE VOZ
    # =========================================================================
    with tab_radar:
        depto_u = (user or {}).get("departamento", "Sin especificar")
        ok_u_tkt = db_module.usuario_habilitado_alerta_voz(user, "tickets", cfg=cfg, voz_cfg=vcfg, es_superadmin=is_superadmin)
        ok_u_cri = db_module.usuario_habilitado_alerta_voz(user, "criticos", cfg=cfg, voz_cfg=vcfg, es_superadmin=is_superadmin)
        voz_local_on = bool(st.session_state.get("mant_voz_activa", True))
        tema_u_ntfy = db_module.resolver_tema_ntfy_departamento(depto_u, voz_cfg=vcfg)

        with st.container(border=True):
            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
            st.markdown(f"**🎧 Estado de Audio y Push para Tu Sesión Actual (`{depto_u}`)**")
            ntfy_est_u = (
                f"🟢 Activo — Canal `{tema_u_ntfy}`"
                if (vcfg.get("ntfy_habilitado") and tema_u_ntfy and (ok_u_tkt or ok_u_cri)) else
                "⚪ Deshabilitado o sin canal configurado"
            )
            st.markdown(
                f"• **Tickets / OTs (Navegador):** {'🟢 Habilitado para tu departamento' if ok_u_tkt else '⚪ Silenciado para tu departamento'}  \n"
                f"• **Equipos Críticos / Importantes (Navegador):** {'🟢 Habilitado para tu departamento' if ok_u_cri else '⚪ Silenciado para tu departamento'}  \n"
                f"• **Push Móvil ntfy (Sin sesión):** {ntfy_est_u}  \n"
                f"• **Interruptor local en barra lateral:** {'🔊 Activado en este navegador' if voz_local_on else '🔇 Silenciado localmente por ti'}"
            )
            st.caption(
                "Recuerda: en Chrome y Edge debes pulsar una vez cualquiera de los botones de prueba "
                "(o hacer un clic en el portal) para desbloquear la síntesis de voz del navegador."
            )
            pt1, pt2, pt3 = st.columns(3)
            if pt1.button("🔈 Probar Voz — Nuevo Ticket", use_container_width=True, key="btn_vtest_tkt"):
                st.session_state["voz_tab_test_req"] = {
                    "nonce": f"vt_tkt_{datetime.now().strftime('%H%M%S%f')}",
                    "tono": "ticket",
                    "texto": (
                        f"Atención {depto_u}. Prueba de alerta de nuevo ticket. "
                        "Código T K T 001, prioridad Alta, para Caldera Industrial número 1 en Servicios Industriales."
                    ),
                }
                st.rerun()
            if pt2.button("🟡 Probar Voz — Advertencia Equipo", use_container_width=True, key="btn_vtest_adv"):
                st.session_state["voz_tab_test_req"] = {
                    "nonce": f"vt_adv_{datetime.now().strftime('%H%M%S%f')}",
                    "tono": "advertencia",
                    "texto": (
                        f"Atención {depto_u}. Advertencia en equipo vigilado, criticidad B, equipo importante. "
                        "Compresor de Aire número 2 en Servicios Industriales reporta temperatura de aceite elevada."
                    ),
                }
                st.rerun()
            if pt3.button("🚨 Probar Voz — Alarma Crítica", type="primary", use_container_width=True, key="btn_vtest_crit"):
                st.session_state["voz_tab_test_req"] = {
                    "nonce": f"vt_cri_{datetime.now().strftime('%H%M%S%f')}",
                    "tono": "critico",
                    "texto": (
                        f"Atención {depto_u}. Alarma de equipo crítico, criticidad A, equipo crítico. "
                        "Caldera Industrial número 1, en Servicios Industriales, reporta nivel de agua crítico bajo."
                    ),
                }
                st.rerun()

        st.markdown(f"**📡 Radar en Vivo — Equipos Vigilados en Alerta / Alarma ({len(alertas_crit_live)})**")
        if not alertas_crit_live:
            st.success("✅ Ningún equipo vigilado presenta actualmente ALARMA ni ADVERTENCIA activa.")
        else:
            texto_prev, tono_prev = construir_texto_voz_criticos(
                alertas_crit_live, depto_usuario=depto_u, tono_urgente_criticos=bool(vcfg.get("tono_urgente_criticos", True))
            )
            st.warning(f"🗣️ **Locución lista para anunciar ({'Tono Urgente' if tono_prev == 'critico' else 'Tono Advertencia'}):** _{texto_prev}_")
            rb1, rb2 = st.columns([1.2, 1.2])
            if rb1.button("🔊 Anunciar Incidencias por Voz Ahora", type="primary", use_container_width=True, key="btn_anunciar_live_crit"):
                st.session_state["voz_tab_test_req"] = {
                    "nonce": f"vt_live_{datetime.now().strftime('%H%M%S%f')}",
                    "tono": tono_prev,
                    "texto": texto_prev,
                }
                st.rerun()
            if rb2.button(
                "📲 Despachar Push ntfy de Incidencias",
                disabled=not vcfg.get("ntfy_habilitado", False),
                use_container_width=True,
                key="btn_push_live_crit",
                help="Envía de inmediato por ntfy las incidencias activas (respetando cooldown por equipo)",
            ):
                res_p = db_module.notificar_ntfy_equipos_criticos(
                    alertas_crit=alertas_crit_live, cfg=cfg, voz_cfg=vcfg, async_send=False
                )
                if res_p.get("errores"):
                    st.session_state["voz_cfg_error"] = "⚠️ " + " | ".join(res_p["errores"])
                elif res_p.get("enviados", 0) > 0:
                    st.session_state["voz_cfg_feedback"] = f"✅ Push ntfy enviado a {res_p['enviados']} canal(es) de departamento."
                else:
                    st.session_state["voz_cfg_feedback"] = "ℹ️ Las incidencias actuales ya fueron notificadas dentro del periodo de cooldown."
                st.rerun()

            df_live = pd.DataFrame([
                {
                    "Nivel": "🔴 ALARMA" if a["nivel"] == "ALARMA" else "🟡 ADVERTENCIA",
                    "Criticidad": f"{a['criticidad']}" + (" ⭐" if a["es_manual_prioritario"] else ""),
                    "Área": a["area"],
                    "Equipo": f"{a['equipo']} ({a['codigo_equipo']})" if a.get("codigo_equipo") else a["equipo"],
                    "Fuentes": ", ".join(a["fuentes"]),
                    "Motivo Detectado": a["motivo_principal"],
                    "Hora": a["hora"],
                }
                for a in alertas_crit_live
            ])
            st.dataframe(df_live, use_container_width=True, hide_index=True)

        with st.expander(f"📋 Ver Listado Completo de Equipos Bajo Vigilancia por Voz ({len(eqs_vigilados)})", expanded=False):
            if not eqs_vigilados:
                st.caption("No hay equipos vigilados actualmente. Selecciona al menos una criticidad (A/B/C) o equipos manuales en la sub-pestaña anterior.")
            else:
                df_vig = pd.DataFrame([
                    {
                        "Criticidad": e["criticidad"],
                        "Prioritario Manual": "⭐ Sí" if e["equipo_key"] in manual_set else "—",
                        "Área": e["area"],
                        "Equipo": e["equipo"],
                        "Código": e["codigo_equipo"] or "-",
                        "Estado Máquina": e["estado_operativo"],
                        "Sensores IoT": ", ".join(e["sensores_ids"]) if e["sensores_ids"] else "Sin baliza",
                    }
                    for e in eqs_vigilados
                ])
                st.dataframe(df_vig, use_container_width=True, hide_index=True)
