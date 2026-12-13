"""
Energy & Control — Módulo de Fichaje de Taller (RFID USB + PIN), Régimen Operativo y Horas Extras
Archivo: modulo_asistencia_extras.py

Incluye:
  1. render_widget_fichaje_taller          -> Tarjeta compacta de Fichaje Entrada/Salida en Pantalla de Inicio (solo sesiones autorizadas).
  2. render_bloque_regimen_y_horas_extras  -> Régimen de turnos/feriados y Registro Único de Horas Extras (Análisis de Fallas).
  3. render_bloque_asistencia_y_extras_personal -> Tablero diario en vivo, cierre de olvidos de salida y consolidado mensual (Control de Personal).
"""

from __future__ import annotations

import html
import json
from datetime import date, datetime
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


def _play_chime_fichaje(tipo: str, nonce: str) -> None:
    """Reproduce un aviso sonoro breve y claro vía Web Audio API al confirmar Entrada, Salida o Aviso."""
    t_js = json.dumps(str(tipo))
    n_js = json.dumps(str(nonce))
    components.html(
        f"""
        <script>
        (function() {{
            try {{
                var W = window.parent || window;
                var n = {n_js};
                if (W.sessionStorage && W.sessionStorage.getItem("ec_fich_chime") === n) return;
                if (W.sessionStorage) W.sessionStorage.setItem("ec_fich_chime", n);
                var AC = W.AudioContext || W.webkitAudioContext;
                if (!AC) return;
                var ctx = new AC();
                if (ctx.state === "suspended") ctx.resume().catch(function(){{}});
                var now = ctx.currentTime;
                var tipo = {t_js};
                var notes = (tipo === "entrada")
                    ? [{{d:0.00, f:587.33, dur:0.11, g:0.18}}, {{d:0.11, f:880.00, dur:0.18, g:0.20}}]
                    : (tipo === "salida")
                        ? [{{d:0.00, f:783.99, dur:0.11, g:0.18}}, {{d:0.11, f:523.25, dur:0.20, g:0.18}}]
                        : [{{d:0.00, f:392.00, dur:0.12, g:0.16}}, {{d:0.15, f:392.00, dur:0.14, g:0.16}}];
                notes.forEach(function(nt) {{
                    var o = ctx.createOscillator();
                    var g = ctx.createGain();
                    o.type = "sine";
                    o.frequency.setValueAtTime(nt.f, now + nt.d);
                    g.gain.setValueAtTime(nt.g, now + nt.d);
                    g.gain.exponentialRampToValueAtTime(0.001, now + nt.d + nt.dur);
                    o.connect(g); g.connect(ctx.destination);
                    o.start(now + nt.d); o.stop(now + nt.d + nt.dur + 0.02);
                }});
            }} catch(e) {{}}
        }})();
        </script>
        """,
        height=0,
        width=0,
    )


def ejecutar_confirmacion_fichaje(db_module, accion: str, origen_lbl: str = "") -> tuple[bool, str]:
    """
    Confirma o cancela el fichaje pendiente en `st.session_state["fichaje_pendiente"]`.
    Puede invocarse desde los botones de pantalla o desde BETA por voz.
    """
    pend = st.session_state.get("fichaje_pendiente")
    if not pend:
        return False, "No hay ningún fichaje pendiente de confirmación en este momento."

    acc_l = str(accion or "").strip().lower()
    if acc_l in ("cancelar", "anular", "no"):
        st.session_state.pop("fichaje_pendiente", None)
        st.session_state["fichaje_msg_info"] = "✖️ Marcaje cancelado."
        return True, "Marcaje cancelado."

    if acc_l not in ("entrada", "salida"):
        return False, "Indica si deseas confirmar 'entrada', 'salida' o 'cancelar'."

    met_final = pend.get("metodo", "RFID")
    if origen_lbl:
        met_final = f"{met_final} + {origen_lbl}"

    ok, msg, info = db_module.registrar_fichaje_tecnico(
        tecnico_id=pend["tecnico_id"],
        accion=acc_l,
        metodo=met_final,
        estacion=pend.get("estacion", ""),
    )
    st.session_state.pop("fichaje_pendiente", None)
    nonce = f"fch_{datetime.now().strftime('%H%M%S%f')}"
    if ok:
        st.session_state["fichaje_msg_ok"] = f"✅ {msg}"
        st.session_state["fichaje_chime"] = (acc_l, nonce)
    else:
        st.session_state["fichaje_msg_warn"] = f"⚠️ {msg}"
        st.session_state["fichaje_chime"] = ("warn", nonce)
    return ok, msg


# ==============================================================================
# 1. TARJETA COMPACTA DE FICHAJE EN PANTALLA DE INICIO / TALLER (RFID + PIN)
# ==============================================================================

def render_widget_fichaje_taller(
    db_module,
    user: dict,
    cfg: dict | None = None,
    is_admin: bool = False,
    modo_taller_on: bool = False,
) -> None:
    """
    Cuadro compacto de fichaje diario (RFID USB 13.56 MHz / 125 kHz + respaldo PIN 4 dígitos).
    Solo se muestra en sesiones autorizadas como Estación de Fichaje para impedir fichajes remotos.
    """
    if not db_module.sesion_autorizada_fichaje(user, cfg=cfg, modo_taller_on=modo_taller_on):
        return

    # Revisar automáticamente turnos olvidados al renderizar
    db_module.revisar_olvidos_salida_asistencia()

    fcfg = db_module.get_fichaje_config(cfg)
    estacion_lbl = f"@{user.get('username', '')}" + (" (Modo Taller)" if modo_taller_on else "")

    chime_p = st.session_state.pop("fichaje_chime", None)
    if chime_p:
        _play_chime_fichaje(chime_p[0], chime_p[1])

    resumen_hoy = db_module.get_resumen_asistencia_dia()
    n_en_planta = sum(1 for r in resumen_hoy if r["estado_codigo"] == "En planta")
    n_comp = sum(1 for r in resumen_hoy if r["estado_codigo"] == "Completado")
    n_olv = sum(1 for r in resumen_hoy if r["estado_codigo"] == "Salida sin registrar")
    n_aus = sum(1 for r in resumen_hoy if r["estado_codigo"] == "Sin marcaje")

    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)

        pill_olv = (
            f'<span style="background:#fef2f2; color:#b91c1c; border:1px solid #fecaca; padding:2px 8px; border-radius:999px; font-size:0.74rem; font-weight:700;">⚠️ {n_olv} sin salida</span>'
            if n_olv > 0 else ""
        )
        pill_aus = (
            f'<span style="background:#f8fafc; color:#475569; border:1px solid #cbd5e1; padding:2px 8px; border-radius:999px; font-size:0.74rem; font-weight:700;">⚪ {n_aus} sin marcaje</span>'
            if n_aus > 0 else ""
        )
        st.markdown(
            f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">'
            f'<div><span style="font-size:1.0rem; font-weight:800; color:#0f294a;">⏱️ Fichaje de Taller (Entrada / Salida)</span> '
            f'<span style="font-size:0.76rem; color:#64748b; font-weight:600;">• Estación autorizada: {html.escape(estacion_lbl)}</span></div>'
            f'<div style="display:flex; gap:6px; flex-wrap:wrap;">'
            f'<span style="background:#ecfdf5; color:#047857; border:1px solid #a7f3d0; padding:2px 8px; border-radius:999px; font-size:0.74rem; font-weight:700;">🟢 {n_en_planta} en planta</span>'
            f'<span style="background:#eff6ff; color:#1d4ed8; border:1px solid #bfdbfe; padding:2px 8px; border-radius:999px; font-size:0.74rem; font-weight:700;">✅ {n_comp} completados</span>'
            f'{pill_olv}{pill_aus}'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        if st.session_state.get("fichaje_msg_ok"):
            st.success(st.session_state.pop("fichaje_msg_ok"))
        if st.session_state.get("fichaje_msg_warn"):
            st.warning(st.session_state.pop("fichaje_msg_warn"))
        if st.session_state.get("fichaje_msg_info"):
            st.info(st.session_state.pop("fichaje_msg_info"))

        # --- PASO DE CONFIRMACIÓN (ANTI-REPETICIÓN POR CLIC O POR VOZ CON BETA) ---
        pend = st.session_state.get("fichaje_pendiente")
        if pend:
            tiene_ab = bool(pend.get("tiene_abierto"))
            sug = pend.get("sugerencia", "salida" if tiene_ab else "entrada")
            est_desc = (
                f"tienes turno abierto hoy desde las **{pend.get('hora_entrada_abierta', '')}**"
                if tiene_ab else
                "no tienes entrada abierta en este momento"
            )
            st.info(
                f"👋 **{pend['tecnico_nombre']}** ({pend['metodo']}) — {est_desc}.  \n"
                f"¿Este marcaje corresponde a **Entrada** o **Salida**? Pulsa un botón o di **«Beta, confirmar {sug}»**."
            )
            bc1, bc2, bc3 = st.columns([1.2, 1.2, 0.8])
            if bc1.button(
                "✅ Confirmar Entrada",
                type="primary" if sug == "entrada" else "secondary",
                use_container_width=True,
                key="btn_fch_conf_ent",
            ):
                ejecutar_confirmacion_fichaje(db_module, "entrada")
                st.rerun()
            if bc2.button(
                "🚪 Confirmar Salida",
                type="primary" if sug == "salida" else "secondary",
                use_container_width=True,
                key="btn_fch_conf_sal",
            ):
                ejecutar_confirmacion_fichaje(db_module, "salida")
                st.rerun()
            if bc3.button("✖️ Cancelar", use_container_width=True, key="btn_fch_conf_can"):
                ejecutar_confirmacion_fichaje(db_module, "cancelar")
                st.rerun()
            return

        # --- ENTRADA PRINCIPAL: LECTOR RFID USB + BOTÓN DE RESPALDO PIN ---
        col_rfid, col_pin = st.columns([2.25, 1.05], vertical_alignment="bottom")

        with col_rfid:
            with st.form("form_fichaje_rfid_usb", clear_on_submit=True, border=False):
                rf1, rf2 = st.columns([2.4, 0.85], vertical_alignment="bottom")
                uid_in = rf1.text_input(
                    "💳 Lector RFID USB (acerca tu llavero o tarjeta)",
                    placeholder="Acerca el llavero RFID al lector USB...",
                    key="inp_rfid_taller",
                )
                sub_rfid = rf2.form_submit_button("📡 Leer", type="primary", use_container_width=True)
                if sub_rfid:
                    uid_c = (uid_in or "").strip().upper()
                    if not uid_c:
                        st.session_state["fichaje_msg_warn"] = "⚠️ Acerca tu llavero RFID o usa el botón Fichar con PIN."
                        st.rerun()
                    t_match = db_module.buscar_tecnico_por_rfid(uid_c)
                    if not t_match:
                        st.session_state["fichaje_msg_warn"] = (
                            f"⚠️ Llavero `{uid_c}` no registrado. Pide al Administrador vincularlo en **👷 Control de Personal → Ficha**."
                        )
                        st.session_state["fichaje_chime"] = ("warn", f"err_{datetime.now().strftime('%H%M%S%f')}")
                        st.rerun()
                    est_t = db_module.get_estado_fichaje_actual_tecnico(t_match["id"])
                    ab = est_t["turno_abierto"]
                    sug = "salida" if ab else "entrada"
                    if fcfg.get("confirmacion_explicita", True):
                        st.session_state["fichaje_pendiente"] = {
                            "tecnico_id": t_match["id"],
                            "tecnico_nombre": t_match["nombre"],
                            "metodo": "RFID",
                            "tiene_abierto": bool(ab),
                            "hora_entrada_abierta": ab["hora_entrada"] if ab else "",
                            "sugerencia": sug,
                            "estacion": estacion_lbl,
                        }
                        st.rerun()
                    else:
                        ok_r, msg_r, _ = db_module.registrar_fichaje_tecnico(
                            t_match["id"], sug, metodo="RFID", estacion=estacion_lbl
                        )
                        st.session_state["fichaje_msg_ok" if ok_r else "fichaje_msg_warn"] = ("✅ " if ok_r else "⚠️ ") + msg_r
                        st.session_state["fichaje_chime"] = (sug if ok_r else "warn", f"rf_{datetime.now().strftime('%H%M%S%f')}")
                        st.rerun()

        with col_pin:
            tecs_act = db_module.get_tecnicos_planta(solo_activos=True)
            pop_ctx = st.popover("🔢 Fichar con PIN", use_container_width=True) if hasattr(st, "popover") else st.expander("🔢 Fichar con PIN", expanded=False)
            with pop_ctx:
                if not tecs_act:
                    st.caption("No hay técnicos activos registrados.")
                else:
                    st.caption("Respaldo si olvidaste tu llavero RFID (usa tu mismo PIN de 4 dígitos).")
                    t_map = {t["id"]: t for t in tecs_act}
                    with st.form("form_fichaje_pin_respaldo", clear_on_submit=True, border=False):
                        sel_tid_p = st.selectbox(
                            "Técnico",
                            list(t_map.keys()),
                            format_func=lambda tid: t_map[tid]["nombre"],
                            key="fch_pin_tid",
                        )
                        pin_val = st.text_input("PIN de 4 dígitos", type="password", max_chars=4, placeholder="••••", key="fch_pin_code")
                        sub_pin = st.form_submit_button("✅ Validar PIN", type="primary", use_container_width=True)
                        if sub_pin:
                            t_sel = t_map[sel_tid_p]
                            ok_p, msg_p, _ = db_module.validar_pin_firma_tecnico(
                                t_sel["nombre"], pin_val, session_user=user
                            )
                            if not ok_p:
                                st.session_state["fichaje_msg_warn"] = msg_p
                                st.session_state["fichaje_chime"] = ("warn", f"perr_{datetime.now().strftime('%H%M%S%f')}")
                                st.rerun()
                            est_t = db_module.get_estado_fichaje_actual_tecnico(t_sel["id"])
                            ab = est_t["turno_abierto"]
                            sug = "salida" if ab else "entrada"
                            if fcfg.get("confirmacion_explicita", True):
                                st.session_state["fichaje_pendiente"] = {
                                    "tecnico_id": t_sel["id"],
                                    "tecnico_nombre": t_sel["nombre"],
                                    "metodo": "PIN",
                                    "tiene_abierto": bool(ab),
                                    "hora_entrada_abierta": ab["hora_entrada"] if ab else "",
                                    "sugerencia": sug,
                                    "estacion": estacion_lbl,
                                }
                                st.rerun()
                            else:
                                ok_r, msg_r, _ = db_module.registrar_fichaje_tecnico(
                                    t_sel["id"], sug, metodo="PIN", estacion=estacion_lbl
                                )
                                st.session_state["fichaje_msg_ok" if ok_r else "fichaje_msg_warn"] = ("✅ " if ok_r else "⚠️ ") + msg_r
                                st.session_state["fichaje_chime"] = (sug if ok_r else "warn", f"pn_{datetime.now().strftime('%H%M%S%f')}")
                                st.rerun()


# ==============================================================================
# 2. RÉGIMEN DE TURNOS / FERIADOS Y REGISTRO ÚNICO DE HORAS EXTRAS (ANÁLISIS DE FALLAS)
# ==============================================================================

def render_bloque_regimen_y_horas_extras(
    db_module,
    logic_module,
    sel_anio: str,
    sel_mes: str,
    base_areas: list[str],
    cfg: dict,
    is_admin: bool = False,
    user: dict | None = None,
    show_horas_extras: bool = True,
    show_regimen: bool = True,
) -> None:
    """
    Bloques desplegables limpios bajo Variables Operativas en Análisis de Fallas:
      - Registro Único de Horas Extras (Admin Interno / Principal)
      - Configuración de Régimen de Turnos y Feriados por Área
    """
    if st.session_state.get("hx_feedback_msg"):
        st.success(st.session_state.pop("hx_feedback_msg"))
    if st.session_state.get("hx_error_msg"):
        st.error(st.session_state.pop("hx_error_msg"))

    if not show_horas_extras and not show_regimen:
        return

    extras_per = db_module.get_horas_extras(anio=sel_anio, mes=sel_mes, limite=300) if show_horas_extras else []
    tot_hx = round(sum(float(x.get("horas_extra") or 0.0) for x in extras_per), 1)

    if show_horas_extras and show_regimen:
        c_e1, c_e2 = st.columns(2)
    else:
        c_e1 = st.container()
        c_e2 = st.container()

    # --- DESPLEGABLE 1: REGISTRO ÚNICO DE HORAS EXTRAS (MULTI-DEPTO / ÁREA / SALA / EQUIPO + BLOQUES) ---
    if show_horas_extras:
     with c_e1:
        cola_hx = st.session_state.setdefault("hx_bloques_cola", [])
        with st.expander(
            f"⏰ Registro Único de Horas Extras ({len(extras_per)} reg. • +{tot_hx:g} h en {sel_mes} {sel_anio})",
            expanded=bool(cola_hx),
        ):
            st.caption(
                "Registra jornadas fuera de turno (L–V post-turno, fines de semana o feriados). "
                "Puedes añadir **varios departamentos, áreas, salas, equipos y técnicos** en un mismo registro, "
                "o sumar varios bloques si ese día tienen horarios distintos."
            )
            if is_admin:
                # Limpiar campos tras añadir/guardar antes de instanciar widgets
                if st.session_state.pop("hx_reset_fields", False):
                    st.session_state["hx_f_salas"] = []
                    st.session_state["hx_f_eqs"] = []
                    st.session_state["hx_f_tecs"] = []
                    st.session_state["hx_f_mot"] = ""

                deptos_opts = list(cfg.get("departamentos") or db_module.DEFAULT_DEPARTAMENTOS)
                def_deptos = ["Producción"] if "Producción" in deptos_opts else (deptos_opts[:1] if deptos_opts else [])
                tecs_act = [t["nombre"] for t in db_module.get_tecnicos_planta(solo_activos=True)]

                x1, x2 = st.columns(2)
                hx_fecha = x1.date_input("Fecha *", value=date.today(), key="hx_f_fecha")
                hx_tipo = x2.selectbox("Tipo de Jornada *", db_module.TIPOS_HORAS_EXTRAS, key="hx_f_tipo")

                x3, x4 = st.columns(2)
                hx_deptos = x3.multiselect(
                    "Departamento(s) Solicitante(s) *",
                    deptos_opts,
                    default=def_deptos,
                    placeholder="Añade uno o varios departamentos...",
                    key="hx_f_deptos",
                )
                def_areas = [base_areas[0]] if base_areas else []
                hx_areas = x4.multiselect(
                    "Área(s) *",
                    base_areas,
                    default=def_areas,
                    placeholder="Añade una o varias áreas...",
                    key="hx_f_areas",
                )

                # Construir catálogo dinámico de Salas y Equipos a partir de TODAS las áreas elegidas
                multi_area = len(hx_areas) > 1
                salas_opts: list[str] = []
                salas_meta: dict[str, tuple[str, str]] = {}  # label -> (area, sala)
                for a_s in hx_areas:
                    for s_nom in (cfg.get("salasPorArea") or {}).get(a_s, []):
                        lbl_s = f"{a_s} › {s_nom}" if multi_area else s_nom
                        if lbl_s not in salas_meta:
                            salas_opts.append(lbl_s)
                            salas_meta[lbl_s] = (a_s, s_nom)

                # Mantener solo selecciones válidas si el usuario quitó un área
                if "hx_f_salas" in st.session_state:
                    st.session_state["hx_f_salas"] = [s for s in st.session_state["hx_f_salas"] if s in salas_opts]

                x5, x6 = st.columns(2)
                hx_salas = x5.multiselect(
                    "Sala(s) / Ubicación(es)",
                    salas_opts,
                    placeholder="Opcional (vacío = toda el área)",
                    key="hx_f_salas",
                )

                salas_sel_pairs = {salas_meta[s] for s in hx_salas if s in salas_meta}
                areas_con_sala_filtrada = {pair[0] for pair in salas_sel_pairs}

                eqs_opts: list[str] = []
                eqs_seen: set[str] = set()
                for a_s in hx_areas:
                    for e_obj in (cfg.get("equiposPorArea") or {}).get(a_s, []):
                        e_nom = (e_obj.get("nombre") or "").strip()
                        if not e_nom:
                            continue
                        e_sala = (e_obj.get("sala") or "").strip()
                        # Si se eligieron salas en esta área, priorizar equipos de esas salas (o sin sala definida)
                        if a_s in areas_con_sala_filtrada and e_sala and (a_s, e_sala) not in salas_sel_pairs:
                            continue
                        e_cod = (e_obj.get("codigo") or "").strip()
                        base_lbl = f"{e_nom} ({e_cod})" if e_cod else e_nom
                        lbl_e = f"{a_s} › {base_lbl}" if multi_area else base_lbl
                        if lbl_e not in eqs_seen:
                            eqs_seen.add(lbl_e)
                            eqs_opts.append(lbl_e)

                if "hx_f_eqs" in st.session_state:
                    st.session_state["hx_f_eqs"] = [e for e in st.session_state["hx_f_eqs"] if e in eqs_opts]

                hx_eqs = x6.multiselect(
                    "Equipo(s) (con o sin IoT)",
                    eqs_opts,
                    placeholder="Opcional (vacío = toda el área/sala)",
                    key="hx_f_eqs",
                )

                x7, x8, x9 = st.columns(3)
                hx_hini = x7.text_input("Hora Inicio", value="17:00", placeholder="17:00", key="hx_f_hini")
                hx_hfin = x8.text_input("Hora Fin", value="20:00", placeholder="20:00", key="hx_f_hfin")
                sig_hor = f"{hx_hini.strip()}|{hx_hfin.strip()}"
                if st.session_state.get("_hx_last_hor_sig") != sig_hor:
                    st.session_state["_hx_last_hor_sig"] = sig_hor
                    calc_h = db_module._calcular_horas_entre_hhmm(hx_hini, hx_hfin)
                    if calc_h > 0:
                        st.session_state["hx_f_hrs"] = float(min(24.0, max(0.5, calc_h)))
                hx_hrs = x9.number_input("Horas Extras *", min_value=0.5, max_value=24.0, step=0.5, value=float(st.session_state.get("hx_f_hrs", 3.0)), key="hx_f_hrs")

                hx_tecs = st.multiselect("👷 Técnico(s) que asistieron", tecs_act, placeholder="Selecciona uno o varios técnicos...", key="hx_f_tecs")
                hx_mot = st.text_input("Motivo / Lote / Referencia", placeholder="Ej. Adelanto lote 26-108 solicitado por Producción", key="hx_f_mot")

                def _payload_hx_actual() -> dict:
                    return {
                        "fecha": hx_fecha.strftime("%Y-%m-%d"),
                        "tipo_extra": hx_tipo,
                        "departamentos": hx_deptos or ["Producción"],
                        "areas": hx_areas,
                        "salas": hx_salas,
                        "equipos": hx_eqs,
                        "hora_inicio": hx_hini.strip(),
                        "hora_fin": hx_hfin.strip(),
                        "horas_extra": float(hx_hrs),
                        "tecnicos": hx_tecs,
                        "motivo": hx_mot.strip(),
                        "registrado_por": (user or {}).get("name", "Admin"),
                    }

                # Botones de acción: añadir bloque (para distintos horarios/equipos en el mismo día) o guardar directo
                bx1, bx2 = st.columns([1.05, 1.35])
                if bx1.button(
                    "➕ Añadir otro bloque del día",
                    use_container_width=True,
                    help="Úsalo si otro departamento o área se queda en un horario distinto o con otros técnicos el mismo día.",
                    key="btn_hx_add_queue",
                ):
                    if not hx_areas:
                        st.error("Selecciona al menos un Área antes de añadir el bloque.")
                    elif not hx_deptos:
                        st.error("Selecciona al menos un Departamento Solicitante.")
                    else:
                        st.session_state["hx_bloques_cola"].append(_payload_hx_actual())
                        st.session_state["hx_reset_fields"] = True
                        st.rerun()

                lbl_btn_save = (
                    f"💾 Guardar {len(cola_hx)} bloque(s) en cola"
                    if cola_hx else
                    "💾 Guardar Registro de Horas Extras"
                )
                if bx2.button(lbl_btn_save, type="primary", use_container_width=True, key="btn_hx_save"):
                    if cola_hx:
                        guardados = 0
                        errores_g = []
                        for blk in list(cola_hx):
                            ok_b, msg_b = db_module.add_horas_extras(blk)
                            if ok_b:
                                guardados += 1
                            else:
                                errores_g.append(msg_b)
                        st.session_state["hx_bloques_cola"] = []
                        if guardados:
                            st.session_state["hx_feedback_msg"] = f"✅ Se registraron {guardados} bloque(s) de horas extras correctamente."
                        if errores_g:
                            st.session_state["hx_error_msg"] = " | ".join(errores_g)
                        st.rerun()
                    else:
                        if not hx_areas:
                            st.error("Selecciona al menos un Área.")
                        elif not hx_deptos:
                            st.error("Selecciona al menos un Departamento Solicitante.")
                        else:
                            ok_x, msg_x = db_module.add_horas_extras(_payload_hx_actual())
                            if ok_x:
                                st.session_state["hx_reset_fields"] = True
                                st.session_state["hx_feedback_msg"] = f"✅ {msg_x}"
                                st.rerun()
                            else:
                                st.error(msg_x)

                # Mostrar lista temporal de bloques solo si el admin añadió bloques con "➕ Añadir otro bloque"
                if cola_hx:
                    st.markdown(f"**🧾 Bloques pendientes por guardar ({len(cola_hx)}):**")
                    for idx_q, blk in enumerate(list(cola_hx)):
                        qc1, qc2 = st.columns([4.4, 0.6], vertical_alignment="center")
                        dep_t = ", ".join(blk.get("departamentos") or [])
                        ar_t = ", ".join(blk.get("areas") or [])
                        sl_t = ", ".join(blk.get("salas") or []) or "Toda el área"
                        eq_t = f" • Eq: {', '.join(blk['equipos'][:2])}" + (f" (+{len(blk['equipos'])-2})" if len(blk["equipos"]) > 2 else "") if blk.get("equipos") else ""
                        tc_t = f" • 👷 {', '.join(blk['tecnicos'])}" if blk.get("tecnicos") else ""
                        qc1.caption(
                            f"**{idx_q + 1}.** `{blk['fecha']}` ({blk['hora_inicio']}–{blk['hora_fin']} • **+{blk['horas_extra']:g}h**) — "
                            f"**{ar_t}** ({sl_t}){eq_t} • Depto: {dep_t}{tc_t}"
                        )
                        if qc2.button("✖️", key=f"hx_rm_q_{idx_q}", help="Quitar bloque"):
                            st.session_state["hx_bloques_cola"].pop(idx_q)
                            st.rerun()
                    st.caption("Puedes seguir añadiendo bloques arriba o pulsar **💾 Guardar bloque(s) en cola** para registrarlos todos.")
            else:
                st.caption("🔒 Solo el Administrador Interno o Principal puede registrar horas extras.")

            if extras_per:
                st.divider()
                df_hx = pd.DataFrame([
                    {
                        "ID": f"HE-{x['id']}",
                        "Fecha": x["fecha"],
                        "Tipo": x["tipo_extra"],
                        "Solicitó": ", ".join(x.get("departamentos") or [x.get("departamento_solicitante", "")]),
                        "Área(s)": ", ".join(x.get("areas") or [x.get("area", "")]),
                        "Sala(s)": (", ".join(x.get("salas") or []) or "Toda el área"),
                        "Equipo(s)": (", ".join(x.get("equipos") or []) or "Todos"),
                        "Horario / Horas": (
                            f"{x['hora_inicio']}–{x['hora_fin']} (+{x['horas_extra']:g}h)"
                            if (x.get("hora_inicio") and x.get("hora_fin")) else f"+{x['horas_extra']:g} h"
                        ),
                        "Técnicos": ", ".join(x["tecnicos"]) if x["tecnicos"] else "-",
                    }
                    for x in extras_per
                ])
                st.dataframe(df_hx, use_container_width=True, hide_index=True)

                if is_admin:
                    dc1, dc2 = st.columns([2.2, 0.9], vertical_alignment="bottom")
                    del_xid = dc1.selectbox(
                        "Eliminar registro de horas extras",
                        [x["id"] for x in extras_per],
                        format_func=lambda xid: next((f"HE-{x['id']} • {x['fecha']} • {x['area']} (+{x['horas_extra']:g}h)" for x in extras_per if x["id"] == xid), str(xid)),
                        key="hx_del_sel",
                    )
                    if dc2.button("🗑️ Eliminar", use_container_width=True, key="btn_hx_del"):
                        db_module.delete_horas_extras(del_xid)
                        st.session_state["hx_feedback_msg"] = f"🗑️ Registro HE-{del_xid} eliminado."
                        st.rerun()

    # --- DESPLEGABLE 2: RÉGIMEN DE TURNOS Y FERIADOS ---
    if show_regimen:
     with c_e2:
        reg_cur = db_module.get_regimen_operativo_config(cfg)
        n_fer = sum(1 for f in reg_cur["feriados"] if f["fecha"].startswith(f"{sel_anio}-"))
        with st.expander(
            f"⚙️ Régimen de Turnos y Feriados ({reg_cur['global']['horas_dia']:g}h × {reg_cur['global']['dias_semana']}d • {n_fer} feriados {sel_anio})",
            expanded=False,
        ):
            st.caption(
                "Define las horas normales de trabajo por día y días laborales por semana (Global y por Área). "
                "El portal descuenta los feriados automáticamente en áreas no-24/7 y suma las Horas Extras."
            )
            if not is_admin:
                st.info("🔒 Solo los Administradores pueden modificar el régimen de turnos y feriados.")
            else:
                rg1, rg2 = st.columns(2)
                g_h = rg1.number_input("Global: Horas/día", min_value=1.0, max_value=24.0, step=0.5, value=float(reg_cur["global"]["horas_dia"]), key="reg_g_hrs")
                g_d = rg2.selectbox(
                    "Global: Días/semana",
                    [5, 6, 7],
                    index=[5, 6, 7].index(reg_cur["global"]["dias_semana"]) if reg_cur["global"]["dias_semana"] in (5, 6, 7) else 0,
                    format_func=lambda d: "5 días (L–V)" if d == 5 else ("6 días (L–S)" if d == 6 else "7 días (Continuo)"),
                    key="reg_g_dias",
                )

                st.markdown("**Horario por Área (ej. Servicios Industriales 24h × 7d):**")
                nuevo_por_area = {}
                for idx_a, a_nom in enumerate(base_areas):
                    ra = reg_cur["por_area"].get(a_nom) or reg_cur["global"]
                    ac1, ac2, ac3 = st.columns([1.8, 0.9, 1.1], vertical_alignment="center")
                    ac1.markdown(f"<span style='font-size:12.5px; font-weight:600;'>📍 {html.escape(a_nom)}</span>", unsafe_allow_html=True)
                    ah = ac2.number_input("h/día", min_value=1.0, max_value=24.0, step=1.0, value=float(ra["horas_dia"]), label_visibility="collapsed", key=f"reg_ah_{idx_a}")
                    ad_val = int(ra["dias_semana"]) if int(ra["dias_semana"]) in (5, 6, 7) else 5
                    ad = ac3.selectbox(
                        "d/sem",
                        [5, 6, 7],
                        index=[5, 6, 7].index(ad_val),
                        format_func=lambda d: "L–V" if d == 5 else ("L–S" if d == 6 else "7d"),
                        label_visibility="collapsed",
                        key=f"reg_ad_{idx_a}",
                    )
                    nuevo_por_area[a_nom] = {"horas_dia": float(ah), "dias_semana": int(ad)}

                if st.button("💾 Guardar Régimen de Turnos", type="primary", use_container_width=True, key="btn_save_regimen"):
                    ok_r, msg_r = db_module.save_regimen_operativo_config({
                        "global": {"horas_dia": float(g_h), "dias_semana": int(g_d)},
                        "por_area": nuevo_por_area,
                        "feriados": reg_cur["feriados"],
                    })
                    if ok_r:
                        st.session_state["hx_feedback_msg"] = f"✅ {msg_r}"
                        st.rerun()

                st.divider()
                st.markdown("**🗓️ Días Feriados (se descuentan automáticamente del horario base):**")
                ff1, ff2, ff3 = st.columns([1.1, 1.5, 0.8], vertical_alignment="bottom")
                new_fer_d = ff1.date_input("Fecha Feriado", value=date.today(), key="reg_fer_dt")
                new_fer_n = ff2.text_input("Nombre Feriado", placeholder="Ej. Día del Trabajador", key="reg_fer_nom")
                if ff3.button("➕ Añadir", use_container_width=True, key="btn_add_fer"):
                    fers = list(reg_cur["feriados"])
                    f_iso = new_fer_d.strftime("%Y-%m-%d")
                    if not any(x["fecha"] == f_iso for x in fers):
                        fers.append({"fecha": f_iso, "nombre": (new_fer_n or "Feriado").strip()})
                        db_module.save_regimen_operativo_config({
                            "global": reg_cur["global"],
                            "por_area": reg_cur["por_area"],
                            "feriados": fers,
                        })
                        st.session_state["hx_feedback_msg"] = f"✅ Feriado {f_iso} añadido."
                        st.rerun()

                if reg_cur["feriados"]:
                    for idx_f, fr in enumerate(reg_cur["feriados"]):
                        fc1, fc2 = st.columns([3.8, 0.7], vertical_alignment="center")
                        fc1.caption(f"• `{fr['fecha']}` — {fr['nombre']}")
                        if fc2.button("✖️", key=f"del_fer_{idx_f}", help="Quitar feriado"):
                            fers = [x for i, x in enumerate(reg_cur["feriados"]) if i != idx_f]
                            db_module.save_regimen_operativo_config({
                                "global": reg_cur["global"],
                                "por_area": reg_cur["por_area"],
                                "feriados": fers,
                            })
                            st.rerun()


# ==============================================================================
# 3. ASISTENCIA EN VIVO, CIERRE DE OLVIDOS Y CONSOLIDADO DE HORAS (CONTROL DE PERSONAL)
# ==============================================================================

def render_bloque_asistencia_y_extras_personal(
    db_module,
    charts_module,
    sel_anio: str,
    sel_mes: str,
    is_admin: bool = False,
    user: dict | None = None,
    hoy: date | None = None,
    allow_export: bool = True,
) -> None:
    hoy = hoy or date.today()
    db_module.revisar_olvidos_salida_asistencia()

    # --- A. BANDEJA DE OLVIDOS DE SALIDA (SOLO SI EXISTEN) ---
    olvidos = db_module.get_asistencia_tecnicos(estado="Salida sin registrar", limite=100)
    if olvidos:
        st.warning(
            f"⚠️ **Atención ({len(olvidos)} turno(s) con Salida sin registrar):** "
            "el sistema congeló su cómputo de horas para evitar errores. Cierra la hora real abajo:"
        )
        for ol in olvidos:
            oid = ol["id"]
            oc1, oc2, oc3, oc4 = st.columns([2.1, 0.9, 1.3, 0.9], vertical_alignment="bottom")
            oc1.markdown(
                f"• **{ol['tecnico_nombre']}** — Fecha: `{ol['fecha']}` • Entrada: `{ol['hora_entrada']}`"
            )
            h_corr = oc2.text_input("Hora salida", value="17:00", key=f"cp_olv_h_{oid}")
            nt_corr = oc3.text_input("Nota", placeholder="Ej. Salió puntual / olvidó marcar", key=f"cp_olv_n_{oid}")
            if is_admin and oc4.button("✅ Cerrar", type="primary", use_container_width=True, key=f"cp_olv_btn_{oid}"):
                ok_o, msg_o = db_module.corregir_salida_asistencia(
                    oid, h_corr, corregido_por=(user or {}).get("name", "Admin"), nota=nt_corr
                )
                if ok_o:
                    st.session_state["cp_feedback_msg"] = f"✅ {msg_o}"
                    st.rerun()
                else:
                    st.error(msg_o)
        st.divider()

    # --- B. PRESENCIA HOY EN TIEMPO REAL (DETECCIÓN AUTOMÁTICA DE AUSENCIAS) ---
    st.markdown(f"**🟢 Control de Presencia de Hoy ({hoy.strftime('%d/%m/%Y')}) — Detección Automática de Ausencias**")
    res_hoy = db_module.get_resumen_asistencia_dia(hoy.strftime("%Y-%m-%d"))
    if res_hoy:
        df_hoy = pd.DataFrame([
            {
                "Técnico": r["tecnico"],
                "Especialidad": r["especialidad"],
                "Llavero RFID": r["codigo_rfid"] or "Solo PIN",
                "Estado Hoy": r["estado_badge"],
                "Entrada": r["hora_entrada"],
                "Salida": r["hora_salida"],
                "Horas Hoy": f"{r['horas_dia']:.2f} h" if r["horas_dia"] > 0 else "-",
                "Método": r["metodo"],
            }
            for r in res_hoy
        ])
        st.dataframe(df_hoy, use_container_width=True, hide_index=True)
    else:
        st.info("No hay técnicos activos registrados.")

    # --- C. CONSOLIDADO MENSUAL: PRESENCIA RFID/PIN + HORAS EXTRAS ADMINISTRATIVAS ---
    st.divider()
    st.markdown(f"**📊 Consolidado de Presencia y Horas Extras ({sel_mes} {sel_anio})**")

    anio_i = int(str(sel_anio))
    if sel_mes == "Todos":
        f_ini_p, f_fin_p = f"{anio_i:04d}-01-01", f"{anio_i:04d}-12-31"
    else:
        m_n = db_module.mes_a_numero(sel_mes)
        import calendar as _cal
        ult_d = _cal.monthrange(anio_i, m_n)[1]
        f_ini_p, f_fin_p = f"{anio_i:04d}-{m_n:02d}-01", f"{anio_i:04d}-{m_n:02d}-{ult_d:02d}"

    asist_per = db_module.get_asistencia_tecnicos(fecha_desde=f_ini_p, fecha_hasta=f_fin_p, limite=2000)
    extras_per = db_module.get_horas_extras(anio=sel_anio, mes=sel_mes, limite=1000)
    tecs_all = db_module.get_tecnicos_planta(solo_activos=False)

    filas_cons = []
    for t in tecs_all:
        tid = int(t["id"])
        tnom = t["nombre"]
        tn_l = tnom.strip().lower()
        regs_t = [r for r in asist_per if int(r["tecnico_id"]) == tid]
        dias_asist = len({r["fecha"] for r in regs_t})
        hrs_fich = round(sum(float(r.get("horas_trabajadas") or 0.0) for r in regs_t), 2)
        olv_t = sum(1 for r in regs_t if r["estado"] == "Salida sin registrar")

        hx_t = [x for x in extras_per if any(tn_l in str(nt).strip().lower() or str(nt).strip().lower() in tn_l for nt in (x.get("tecnicos") or []))]
        hrs_ext = round(sum(float(x.get("horas_extra") or 0.0) for x in hx_t), 2)

        filas_cons.append({
            "Técnico": tnom,
            "Llavero RFID": t.get("codigo_rfid") or "-",
            "Días Fichados": dias_asist,
            "Horas Presencia (RFID/PIN)": hrs_fich,
            "Horas Extras (Admin)": hrs_ext,
            "Total Horas": round(hrs_fich + hrs_ext, 2),
            "Olvidos de Salida": olv_t,
        })

    if filas_cons:
        df_cons = pd.DataFrame(filas_cons)
        st.dataframe(df_cons, use_container_width=True, hide_index=True)
        if allow_export and charts_module is not None:
            st.download_button(
                f"📥 Exportar Asistencia y Horas Extras ({sel_mes} {sel_anio}) a Excel (.xlsx)",
                data=charts_module.build_excel_buffer(list(df_cons.columns), df_cons.values.tolist(), "Asistencia_Extras"),
                file_name=f"Asistencia_y_Horas_Extras_{sel_mes}_{sel_anio}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key="cp_dl_asist_xlsx",
            )

    if asist_per:
        with st.expander(f"📜 Detalle de Marcajes del Periodo ({len(asist_per)} registros)", expanded=False):
            df_det_a = pd.DataFrame([
                {
                    "Fecha": r["fecha"],
                    "Técnico": r["tecnico_nombre"],
                    "Entrada": r["hora_entrada"],
                    "Salida": r["hora_salida"] or "-",
                    "Horas": round(float(r.get("horas_trabajadas") or 0.0), 2),
                    "Estado": r["estado"],
                    "Método": f"{r.get('metodo_entrada', '')} / {r.get('metodo_salida', '')}".strip(" /"),
                    "Estación": r.get("estacion") or "-",
                    "Nota": r.get("nota") or "-",
                }
                for r in asist_per
            ])
            st.dataframe(df_det_a, use_container_width=True, hide_index=True)
