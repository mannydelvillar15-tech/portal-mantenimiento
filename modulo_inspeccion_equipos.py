"""
Energy & Control — Módulo de Inspección de Equipos y Checklists Digitales (Modo Tablet)
Archivo: modulo_inspeccion_equipos.py

Características principales:
  1. 📱 Realizar Inspección / Checklist (Modo Tablet):
     - Rondas Diarias, Mantenimiento Preventivo (PM) y Mantenimiento Correctivo (CM).
     - Captura de evidencia fotográfica en vivo desde cámara de tablet o carga de archivo (hasta 2 fotos).
     - Creación automática de Ticket Correctivo si se marca alguna Falla.
     - Bloqueo inmediato al subir (integridad ALCOA+ / GMP) y visibilidad en tiempo real para Gerencia.
  2. 📚 Historial y Auditoría (En Tiempo Real):
     - Filtros avanzados, descarga de PDF oficial con fotos y rastro de auditoría.
     - Desbloqueo temporal exclusivo para Administradores (Principal / Interno) con motivo obligatorio
       y re-bloqueo automático al subir la corrección (control de versiones v1, v2...).
  3. 🛠️ Plantillas y Documentos de Inspección:
     - Gestión centralizada de hojas de inspección por tipo (Diaria / Preventivo / Correctivo) y perfil.
"""

from __future__ import annotations

import base64
import html
import io
from datetime import date, datetime
import pandas as pd
import streamlit as st


ESTADOS_PUNTO = ["OK", "Observación", "Falla", "N/A"]

FRECUENCIAS_PM_OPTS = ["ALL", "W", "M", "B", "T", "S", "A"]
FRECUENCIAS_PM_LABELS = {
    "ALL": "ALL — Todas las frecuencias PM",
    "W": "W — Semanal",
    "M": "M — Mensual",
    "B": "B — Bimestral",
    "T": "T — Trimestral",
    "S": "S — Semestral",
    "A": "A — Anual",
    "D": "D — Diaria",
    "C": "C — Correctivo",
}


def _comprimir_foto_b64(raw_bytes: bytes, max_px: int = 960, quality: int = 72) -> str:
    """Comprime una foto capturada desde tablet/celular a JPEG ligero en base64 (data URI)."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw_bytes))
        if im.mode not in ("RGB", "L"):
            im = im.convert("RGB")
        elif im.mode == "L":
            im = im.convert("RGB")
        w, h = im.size
        if max(w, h) > max_px:
            scale = max_px / float(max(w, h))
            im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=quality, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"
    except Exception:
        b64 = base64.b64encode(raw_bytes).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


def _decode_data_uri(data_uri: str) -> bytes | None:
    if not data_uri:
        return None
    try:
        if "," in data_uri:
            return base64.b64decode(data_uri.split(",", 1)[1])
        return base64.b64decode(data_uri)
    except Exception:
        return None


def build_inspeccion_pdf(rec: dict, cfg: dict | None = None) -> bytes:
    """Genera un PDF oficial de auditoría con datos, tabla de puntos, fotos adjuntas y rastro de ediciones."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage
    )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=15 * mm, rightMargin=15 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"Inspeccion_{rec.get('id', '')}_{rec.get('equipo', '')}",
    )

    styles = getSampleStyleSheet()
    st_title = ParagraphStyle("EcTitle", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#0f294a"), spaceAfter=2, leading=17)
    st_sub = ParagraphStyle("EcSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=6)
    st_sec = ParagraphStyle("EcSec", parent=styles["Heading2"], fontSize=10.5, textColor=colors.HexColor("#0369a1"), spaceBefore=8, spaceAfter=4)
    st_cell = ParagraphStyle("EcCell", parent=styles["Normal"], fontSize=8.5, leading=10.5, textColor=colors.HexColor("#0f172a"))
    st_small = ParagraphStyle("EcSmall", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.HexColor("#334155"))

    story = []

    # Encabezado con logo opcional
    logo_bytes = _decode_data_uri((cfg or {}).get("logo_data", ""))
    ver_num = int(rec.get("version_num") or 1)
    bloq_txt = "CERRADO / BLOQUEADO" if int(rec.get("bloqueado", 1)) == 1 else "HABILITADO PARA CORRECCIÓN"
    hdr_left = [
        Paragraph(f"<b>REGISTRO DE {html.escape(str(rec.get('tipo_inspeccion', 'INSPECCIÓN')).upper())} #{rec.get('id', '')}</b>", st_title),
        Paragraph(
            f"{html.escape(str(rec.get('titulo_checklist', 'Checklist Digital')))} &nbsp;|&nbsp; "
            f"Versión: <b>v{ver_num}</b> &nbsp;|&nbsp; Estado: <b>{bloq_txt}</b>",
            st_sub,
        ),
    ]
    if logo_bytes:
        try:
            rl_logo = RLImage(io.BytesIO(logo_bytes), width=32 * mm, height=14 * mm, kind="proportional")
            t_hdr = Table([[rl_logo, hdr_left]], colWidths=[36 * mm, 144 * mm])
            t_hdr.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
            story.append(t_hdr)
        except Exception:
            story.extend(hdr_left)
    else:
        story.extend(hdr_left)

    story.append(Spacer(1, 3 * mm))

    # Tabla de metadatos
    tkt_ref = rec.get("ticket_generado_codigo") or rec.get("ticket_codigo") or "-"
    meta_rows = [
        [Paragraph("<b>Equipo / Activo:</b>", st_cell), Paragraph(html.escape(str(rec.get("equipo", "-"))), st_cell),
         Paragraph("<b>Código Equipo:</b>", st_cell), Paragraph(html.escape(str(rec.get("codigo_equipo") or "-")), st_cell)],
        [Paragraph("<b>Área / Sala:</b>", st_cell), Paragraph(html.escape(f"{rec.get('area', '-')} / {rec.get('sala') or '-'}"), st_cell),
         Paragraph("<b>Fecha / Hora:</b>", st_cell), Paragraph(html.escape(str(rec.get("fecha_ejecucion", "-"))), st_cell)],
        [Paragraph("<b>Técnico Ejecutor:</b>", st_cell), Paragraph(html.escape(str(rec.get("tecnico", "-"))), st_cell),
         Paragraph("<b>Firma Digital:</b>", st_cell), Paragraph(html.escape(str(rec.get("firma_digital", "-"))), st_cell)],
        [Paragraph("<b>Resultado Global:</b>", st_cell), Paragraph(f"<b>{html.escape(str(rec.get('resultado', 'Conforme')))}</b>", st_cell),
         Paragraph("<b>Ticket / OT Vinc.:</b>", st_cell), Paragraph(html.escape(str(tkt_ref)), st_cell)],
    ]
    t_meta = Table(meta_rows, colWidths=[32 * mm, 63 * mm, 32 * mm, 53 * mm])
    t_meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f5f9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#f1f5f9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 4 * mm))

    # Puntos de inspección
    story.append(Paragraph("1. Puntos de Inspección y Verificación", st_sec))
    pts_data = [[
        Paragraph("<b>#</b>", st_cell),
        Paragraph("<b>Punto de Verificación</b>", st_cell),
        Paragraph("<b>Estado</b>", st_cell),
        Paragraph("<b>Medición / Observación</b>", st_cell),
    ]]
    row_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f294a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for idx_r, resp in enumerate(rec.get("respuestas") or [], start=1):
        est = str(resp.get("estado") or "OK")
        est_bg = colors.HexColor("#dcfce7") if est == "OK" else (
            colors.HexColor("#fef3c7") if est == "Observación" else (
                colors.HexColor("#fee2e2") if est == "Falla" else colors.HexColor("#f1f5f9")
            )
        )
        pts_data.append([
            Paragraph(str(idx_r), st_cell),
            Paragraph(html.escape(str(resp.get("tarea", ""))), st_cell),
            Paragraph(f"<b>{html.escape(est)}</b>", st_cell),
            Paragraph(html.escape(str(resp.get("nota") or "-")), st_cell),
        ])
        row_styles.append(("BACKGROUND", (2, idx_r), (2, idx_r), est_bg))

    t_pts = Table(pts_data, colWidths=[10 * mm, 92 * mm, 26 * mm, 52 * mm], repeatRows=1)
    t_pts.setStyle(TableStyle(row_styles))
    story.append(t_pts)

    if (rec.get("observaciones") or "").strip():
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("2. Observaciones Generales", st_sec))
        story.append(Paragraph(html.escape(str(rec["observaciones"])), st_cell))

    # Evidencia fotográfica
    fotos = rec.get("fotos") or []
    if fotos:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(f"3. Evidencia Fotográfica Adjunta ({len(fotos)})", st_sec))
        img_cells = []
        for f_item in fotos[:2]:
            uri = f_item.get("data_uri") if isinstance(f_item, dict) else str(f_item)
            cap = f_item.get("caption", "Evidencia de campo") if isinstance(f_item, dict) else "Evidencia de campo"
            raw_im = _decode_data_uri(uri)
            if raw_im:
                try:
                    rl_im = RLImage(io.BytesIO(raw_im), width=80 * mm, height=58 * mm, kind="proportional")
                    img_cells.append([rl_im, Paragraph(f"<i>{html.escape(str(cap))}</i>", st_small)])
                except Exception:
                    pass
        if img_cells:
            t_img = Table([img_cells], colWidths=[88 * mm] * len(img_cells))
            t_img.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
            story.append(t_img)

    # Rastro de auditoría de modificaciones (ALCOA+ / GMP)
    hist_ed = rec.get("historial_ediciones") or []
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Trazabilidad e Integridad del Documento (Auditoría)", st_sec))
    if hist_ed:
        ed_rows = [[
            Paragraph("<b>Ver.</b>", st_small),
            Paragraph("<b>Autorizado por (Admin)</b>", st_small),
            Paragraph("<b>Motivo de Habilitación</b>", st_small),
            Paragraph("<b>Corregido por</b>", st_small),
            Paragraph("<b>Fecha Corrección</b>", st_small),
        ]]
        for h_e in hist_ed:
            ed_rows.append([
                Paragraph(f"v{h_e.get('version', '')}", st_small),
                Paragraph(html.escape(str(h_e.get("autorizado_por", "-"))), st_small),
                Paragraph(html.escape(str(h_e.get("motivo", "-"))), st_small),
                Paragraph(html.escape(str(h_e.get("editado_por", "-"))), st_small),
                Paragraph(html.escape(str(h_e.get("fecha_correccion", "-"))), st_small),
            ])
        t_ed = Table(ed_rows, colWidths=[12 * mm, 36 * mm, 64 * mm, 36 * mm, 32 * mm])
        t_ed.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#fef3c7")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t_ed)
    else:
        story.append(Paragraph(
            f"Documento original <b>v1</b> subido y bloqueado electrónicamente el {html.escape(str(rec.get('fecha_ejecucion', '')))} "
            f"sin modificaciones posteriores.",
            st_small,
        ))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()


def _badge_resultado(res: str) -> str:
    if res == "Con fallas":
        return "🔴 Con fallas"
    if res == "Con observaciones":
        return "🟡 Con observaciones"
    return "🟢 Conforme"


def _badge_integridad(rec: dict) -> str:
    ver = int(rec.get("version_num") or 1)
    if int(rec.get("bloqueado", 1)) == 0:
        return f"🔓 Habilitado (v{ver})"
    if ver > 1:
        return f"🔒 Corregido v{ver}"
    return "🔒 Cerrado v1"


def _inferir_perfil_equipo(eq_obj: dict, area: str = "") -> str:
    perf = (eq_obj.get("perfil") or "").strip().lower()
    if perf:
        return perf
    blob = f"{eq_obj.get('nombre', '')} {eq_obj.get('codigo', '')} {area}".lower()
    if "caldera" in blob:
        return "caldera"
    if "compresor" in blob:
        return "compresor"
    if "generador" in blob or "planta elect" in blob:
        return "generador"
    if "chiller" in blob or "hvac" in blob:
        return "chiller"
    if "vfd" in blob or "variador" in blob:
        return "motor_vfd"
    if "bomba" in blob:
        return "bomba"
    if any(w in blob for w in ("tableteadora", "autoclave", "balanza", "cabina", "hplc", "blister", "estuchadora", "esteril", "sala limpia")):
        return "farmaceutica"
    return "motor"


def _parse_fecha_exec(rec: dict) -> date | None:
    raw = str(rec.get("fecha_ejecucion") or "").strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except Exception:
            continue
    return None


def _render_expander_inspeccion(
    e: dict,
    cfg: dict,
    db_module,
    is_admin: bool,
    can_edit: bool,
    user: dict | None,
    key_prefix: str = "ih",
) -> None:
    eid = e["id"]
    tkt_tag = f" • 🎫 {e['ticket_generado_codigo']}" if e.get("ticket_generado_codigo") else ""
    hdr_e = f"#{eid} • {e['fecha_ejecucion']} — [{e['tipo_inspeccion']}] {e['equipo']} • {_badge_resultado(e['resultado'])} • {_badge_integridad(e)}{tkt_tag}"
    with st.expander(hdr_e, expanded=False):
        d1, d2 = st.columns([2.2, 1.1])
        with d1:
            st.markdown(
                f"**Hoja:** {e['titulo_checklist']} &nbsp;|&nbsp; **Área:** {e['area']} "
                f"&nbsp;|&nbsp; **Técnico:** {e['tecnico']} &nbsp;|&nbsp; **Firma:** `{e['firma_digital']}`"
            )
            if e.get("observaciones"):
                st.caption(f"📝 **Observaciones:** {e['observaciones']}")
        with d2:
            st.download_button(
                f"📥 Descargar PDF (v{e['version_num']})",
                data=build_inspeccion_pdf(e, cfg=cfg),
                file_name=f"Inspeccion_{eid}_{e['equipo'].replace(' ', '_')}_v{e['version_num']}.pdf",
                mime="application/pdf",
                type="primary",
                use_container_width=True,
                key=f"{key_prefix}_dl_pdf_{eid}",
            )

        df_p = pd.DataFrame([
            {"#": i + 1, "Punto": r.get("tarea", ""), "Estado": r.get("estado", "OK"), "Nota / Medición": r.get("nota") or "-"}
            for i, r in enumerate(e.get("respuestas") or [])
        ])
        if not df_p.empty:
            st.dataframe(df_p, use_container_width=True, hide_index=True)

        fotos_e = e.get("fotos") or []
        if fotos_e:
            fcols = st.columns(len(fotos_e))
            for fi, fobj in enumerate(fotos_e):
                uri = fobj.get("data_uri") if isinstance(fobj, dict) else str(fobj)
                cap = fobj.get("caption", f"Foto {fi+1}") if isinstance(fobj, dict) else f"Foto {fi+1}"
                raw_b = _decode_data_uri(uri)
                if raw_b:
                    fcols[fi].image(raw_b, caption=cap, use_container_width=True)

        if e.get("historial_ediciones"):
            st.markdown("**🛡️ Rastro de Auditoría (Correcciones Autorizadas):**")
            for he in e["historial_ediciones"]:
                st.caption(
                    f"• **v{he.get('version')}** ({he.get('fecha_correccion')}) — Corregido por **{he.get('editado_por')}** "
                    f"| Autorizado por **{he.get('autorizado_por')}** | Motivo: _{he.get('motivo')}_"
                )

        st.divider()
        if int(e.get("bloqueado", 1)) == 0:
            st.info(
                f"🔓 **Edición habilitada** por **{e['edicion_habilitada_por']}** ({e['fecha_habilitacion_edicion']}) — "
                f"Motivo: _{e['motivo_edicion']}_"
            )
            if can_edit:
                if st.button("✏️ Abrir y Corregir Ahora", type="primary", key=f"{key_prefix}_btn_go_corr_{eid}"):
                    st.session_state["insp_edit_exec_id"] = eid
                    st.rerun()
        else:
            if is_admin:
                u1, u2 = st.columns([2.4, 1.1], vertical_alignment="bottom")
                mot_un = u1.text_input(
                    "Motivo obligatorio para habilitar edición al técnico",
                    placeholder="Ej. Error de digitación en lectura de presión...",
                    key=f"{key_prefix}_mot_unlk_{eid}",
                )
                if u2.button("🔓 Habilitar Edición", use_container_width=True, key=f"{key_prefix}_btn_unlk_{eid}"):
                    ok_u, msg_u = db_module.habilitar_edicion_inspeccion(eid, (user or {}).get("name", "Admin"), mot_un)
                    if ok_u:
                        st.session_state["insp_feedback_msg"] = f"🔓 {msg_u}"
                        st.rerun()
                    else:
                        st.error(msg_u)
            else:
                st.caption("🔒 Documento bloqueado para integridad de auditoría. Si requieres corregir un error, solicita al Administrador que habilite la edición.")


def render_inspeccion_equipos_tab(
    db_module,
    logic_module,
    charts_module=None,
    is_admin: bool = False,
    can_edit: bool = False,
    user: dict | None = None,
    w_perm: dict | None = None,
    sede_activa: str = "Todas las Sedes",
    multi_sede_activo: bool = False,
) -> None:
    st.subheader("📋 Inspección de Equipos y Checklists Digitales")
    st.caption(
        "Ejecución digital en tiempo real desde tablet o PC para **Rondas Diarias**, **Mantenimiento Preventivo** y **Correctivo**, "
        "con evidencia fotográfica, generación automática de tickets ante fallas y control anti-manipulación para auditorías."
    )

    if st.session_state.get("insp_feedback_msg"):
        st.success(st.session_state.pop("insp_feedback_msg"))
    if st.session_state.get("insp_error_msg"):
        st.error(st.session_state.pop("insp_error_msg"))

    w_perm = w_perm or {}
    ver_ejec = w_perm.get("insp_ejecutar", True)
    ver_hist = w_perm.get("insp_historial", True)
    ver_tpls = w_perm.get("insp_plantillas", True)

    cfg = db_module.get_config()
    base_areas = (
        db_module.get_areas_de_sede(sede_activa, cfg)
        if multi_sede_activo else
        list((cfg.get("equiposPorArea") or {}).keys())
    )
    areas_set = set(base_areas)

    tabs_defs = []
    if ver_ejec:
        tabs_defs.append(("ejec", "📱 Realizar Inspección / Checklist (Tablet)"))
    if ver_hist:
        tabs_defs.append(("hist", "📚 Historial y Auditoría (En Tiempo Real)"))
    if ver_tpls:
        tabs_defs.append(("tpls", "🛠️ Plantillas y Documentos de Inspección"))

    if not tabs_defs:
        st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")
        return

    tabs_ui = st.tabs([lbl for _, lbl in tabs_defs])
    tab_map = {k: tabs_ui[i] for i, (k, _) in enumerate(tabs_defs)}

    # =========================================================================
    # SUB-TAB 1: 📱 REALIZAR INSPECCIÓN / CHECKLIST (MODO TABLET + CORRECCIÓN)
    # =========================================================================
    if "ejec" in tab_map:
        with tab_map["ejec"]:
            if not can_edit:
                st.warning("🔒 Solo el personal de **Mantenimiento** o **Administradores** puede subir inspecciones digitales. Puedes consultar y descargar los PDFs en **📚 Historial y Auditoría**.")
            else:
                # Si el técnico pulsó "✏️ Corregir ahora" sobre un documento desbloqueado por un Admin
                edit_exec_id = st.session_state.get("insp_edit_exec_id")
                if edit_exec_id:
                    rec_ed = db_module.get_checklist_ejecucion_by_id(edit_exec_id)
                    if not rec_ed or int(rec_ed.get("bloqueado", 1)) == 1:
                        st.session_state.pop("insp_edit_exec_id", None)
                        st.rerun()
                    else:
                        st.warning(
                            f"🔓 **Modo Corrección Autorizada — Inspección #{rec_ed['id']} (`{rec_ed['equipo']}`)**  \n"
                            f"Habilitada por **{rec_ed['edicion_habilitada_por']}** ({rec_ed['fecha_habilitacion_edicion']}) • "
                            f"Motivo: _{rec_ed['motivo_edicion']}_. Al subir la corrección, el documento pasará a **v{rec_ed['version_num'] + 1}** y se bloqueará automáticamente."
                        )
                        resp_corr = []
                        for idx_c, r_prev in enumerate(rec_ed.get("respuestas") or []):
                            cc1, cc2, cc3 = st.columns([2.5, 1.0, 1.3], vertical_alignment="center")
                            cc1.markdown(f"**{idx_c + 1}.** {r_prev.get('tarea', '')}")
                            idx_st = ESTADOS_PUNTO.index(r_prev.get("estado")) if r_prev.get("estado") in ESTADOS_PUNTO else 0
                            st_new = cc2.selectbox("Estado", ESTADOS_PUNTO, index=idx_st, label_visibility="collapsed", key=f"corr_st_{edit_exec_id}_{idx_c}")
                            nt_new = cc3.text_input("Nota", value=r_prev.get("nota", ""), label_visibility="collapsed", key=f"corr_nt_{edit_exec_id}_{idx_c}")
                            resp_corr.append({"tarea": r_prev.get("tarea", ""), "estado": st_new, "nota": nt_new.strip()})

                        obs_corr = st.text_area("Observaciones Generales", value=rec_ed.get("observaciones", ""), height=75, key=f"corr_obs_{edit_exec_id}")
                        tecs_corr_all = db_module.get_tecnicos_planta(solo_activos=True)
                        tecs_corr_map = {t["nombre"]: t for t in tecs_corr_all}
                        tecs_corr_opts = list(tecs_corr_map.keys())
                        u_corr_nom = (user or {}).get("name", rec_ed.get("tecnico", "Técnico"))
                        if rec_ed.get("tecnico") and rec_ed["tecnico"] not in tecs_corr_opts:
                            tecs_corr_opts.insert(0, rec_ed["tecnico"])
                        if u_corr_nom and u_corr_nom not in tecs_corr_opts:
                            tecs_corr_opts.insert(0, u_corr_nom)
                        idx_tc_def = tecs_corr_opts.index(rec_ed["tecnico"]) if rec_ed.get("tecnico") in tecs_corr_opts else 0

                        csg1, csg2, csg3 = st.columns([1.3, 1.5, 0.9])
                        sel_tec_corr = csg1.selectbox("👷 Técnico que Corrige *", tecs_corr_opts, index=idx_tc_def, key=f"corr_tec_{edit_exec_id}")
                        firma_corr_auto = db_module.construir_firma_digital_tecnico(
                            sel_tec_corr, tecnico_obj=tecs_corr_map.get(sel_tec_corr), session_user=user
                        )
                        csg2.text_input("✍️ Firma Digital (Automática)", value=firma_corr_auto, disabled=True, key=f"corr_fir_ro_{edit_exec_id}_{sel_tec_corr}")
                        pin_corr = csg3.text_input("🔑 PIN Firma (4 dígitos) *", type="password", max_chars=12, placeholder="••••", key=f"corr_pin_{edit_exec_id}")

                        bc1, bc2 = st.columns([1.6, 0.8])
                        if bc1.button("⬆️ Subir Corrección y Re-Bloquear Documento", type="primary", use_container_width=True, key=f"btn_save_corr_{edit_exec_id}"):
                            ok_pin_c, msg_pin_c, firma_oficial_c = db_module.validar_pin_firma_tecnico(
                                sel_tec_corr, pin_corr, session_user=user
                            )
                            if not ok_pin_c:
                                st.error(msg_pin_c)
                            else:
                                ok_c, msg_c = db_module.actualizar_inspeccion_corregida(
                                    edit_exec_id, resp_corr, obs_corr, firma_oficial_c, sel_tec_corr
                                )
                                if ok_c:
                                    st.session_state.pop("insp_edit_exec_id", None)
                                    st.session_state["insp_last_pdf_id"] = edit_exec_id
                                    st.session_state["insp_feedback_msg"] = msg_c
                                    st.rerun()
                                else:
                                    st.error(msg_c)
                        if bc2.button("Cancelar", use_container_width=True, key=f"btn_can_corr_{edit_exec_id}"):
                            st.session_state.pop("insp_edit_exec_id", None)
                            st.rerun()

                else:
                    # Descarga inmediata del último PDF recién subido
                    last_id = st.session_state.get("insp_last_pdf_id")
                    if last_id:
                        last_rec = db_module.get_checklist_ejecucion_by_id(last_id)
                        if last_rec:
                            with st.container(border=True):
                                lc1, lc2 = st.columns([2.2, 1.2], vertical_alignment="center")
                                lc1.markdown(f"📄 **Último documento subido:** `#{last_rec['id']}` — **{last_rec['equipo']}** ({_badge_resultado(last_rec['resultado'])} • {_badge_integridad(last_rec)})")
                                lc2.download_button(
                                    "📥 Descargar PDF de Auditoría",
                                    data=build_inspeccion_pdf(last_rec, cfg=cfg),
                                    file_name=f"Inspeccion_{last_rec['id']}_{last_rec['equipo'].replace(' ', '_')}.pdf",
                                    mime="application/pdf",
                                    type="primary",
                                    use_container_width=True,
                                    key=f"dl_last_insp_{last_id}",
                                )

                    with st.container(border=True):
                        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                        st.markdown("**1. Selección de Tipo de Inspección y Equipo**")
                        s1, s2, s3, s4 = st.columns([1.1, 1.1, 1.1, 1.4])
                        sel_tipo = s1.selectbox("Tipo de Registro *", db_module.TIPOS_INSPECCION_CHECKLIST, key="insp_sel_tipo")
                        sel_area = s2.selectbox("Área *", base_areas if base_areas else ["General"], key="insp_sel_area")
                        salas_a = cfg.get("salasPorArea", {}).get(sel_area, [])
                        sel_sala = s3.selectbox("Sala / Ubicación", ["Todas"] + salas_a, key="insp_sel_sala")
                        eqs_a = cfg.get("equiposPorArea", {}).get(sel_area, [])
                        eqs_f = [e for e in eqs_a if sel_sala == "Todas" or not e.get("sala") or e.get("sala") == sel_sala]
                        eq_opts = [f"{e['nombre']} ({e['codigo']})" if e.get("codigo") else e["nombre"] for e in eqs_f]
                        if not eq_opts:
                            st.warning("No hay equipos registrados en esta área/sala.")
                            eq_sel_obj = None
                        else:
                            sel_eq_lbl = s4.selectbox("Equipo / Máquina *", eq_opts, key="insp_sel_eq")
                            eq_sel_obj = eqs_f[eq_opts.index(sel_eq_lbl)]

                    if eq_sel_obj:
                        # Filtrar plantillas según la función/perfil del equipo seleccionado (evita mostrar Calderas para una Tableteadora)
                        tpls_tipo_all = db_module.get_checklist_plantillas(tipo_inspeccion=sel_tipo)
                        if not tpls_tipo_all:
                            tpls_tipo_all = db_module.get_checklist_plantillas()
                        perf_eq = _inferir_perfil_equipo(eq_sel_obj, sel_area)
                        eq_uid = (eq_sel_obj.get("codigo") or eq_sel_obj["nombre"]).strip()

                        tpls_exact = [t for t in tpls_tipo_all if (t.get("clave_perfil") or "").strip().lower() == perf_eq]
                        tpls_gen = [t for t in tpls_tipo_all if (t.get("clave_perfil") or "").strip().lower() == "motor"]

                        if tpls_exact:
                            tpls_compat = list(tpls_exact)
                            if perf_eq != "motor":
                                for tg in tpls_gen:
                                    if tg["id"] not in {x["id"] for x in tpls_compat}:
                                        tpls_compat.append(tg)
                        elif tpls_gen:
                            tpls_compat = list(tpls_gen)
                        else:
                            tpls_compat = list(tpls_tipo_all)

                        tc1, tc2 = st.columns([2.6, 1.1], vertical_alignment="bottom")
                        ver_otros_perfiles = tc2.checkbox(
                            "Ver otros tipos de equipo",
                            value=False,
                            help="Actívalo solo si necesitas usar una plantilla perteneciente a otro tipo de maquinaria.",
                            key=f"insp_all_tpls_{sel_tipo}_{eq_uid}",
                        )
                        tpls_mostrar = tpls_tipo_all if ver_otros_perfiles else tpls_compat
                        idx_sug = next((i for i, t in enumerate(tpls_mostrar) if (t.get("clave_perfil") or "").strip().lower() == perf_eq), 0)
                        tpl_titles = [f"{t['titulo']} ({len(t['items'])} pts)" for t in tpls_mostrar]
                        sel_tpl_i = tc1.selectbox(
                            f"📄 Hoja de Inspección / Checklist * (Perfil: {perf_eq})",
                            range(len(tpls_mostrar)),
                            index=idx_sug,
                            format_func=lambda i: tpl_titles[i],
                            key=f"insp_sel_tpl_{sel_tipo}_{perf_eq}_{eq_uid}_{int(ver_otros_perfiles)}",
                        )
                        tpl_cur = tpls_mostrar[sel_tpl_i]
                        if tpl_cur.get("documento_ref"):
                            st.info(f"📎 **Documento / Instructivo de referencia:** {tpl_cur['documento_ref']}")

                        # Lista de verificación (diseño limpio para tablet)
                        with st.container(border=True):
                            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                            st.markdown(f"**2. Puntos de Verificación — {tpl_cur['titulo']}**")
                            respuestas_form = []
                            n_fallas_live = 0
                            for idx_p, tarea in enumerate(tpl_cur.get("items") or []):
                                pc1, pc2, pc3 = st.columns([2.4, 1.15, 1.35], vertical_alignment="center")
                                pc1.markdown(f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>", unsafe_allow_html=True)
                                est_p = pc2.selectbox("Estado", ESTADOS_PUNTO, label_visibility="collapsed", key=f"insp_pt_st_{tpl_cur['id']}_{idx_p}")
                                if est_p == "Falla":
                                    n_fallas_live += 1
                                nota_p = pc3.text_input("Medición / Nota", placeholder="Ej. 6.5 bar / 54 °C / Fuga...", label_visibility="collapsed", key=f"insp_pt_nt_{tpl_cur['id']}_{idx_p}")
                                respuestas_form.append({"tarea": tarea, "estado": est_p, "nota": nota_p.strip()})

                        # Alerta y creación automática de Ticket Correctivo si se marcó alguna Falla
                        crear_tkt_auto = False
                        prio_tkt_auto = "Alta"
                        if n_fallas_live > 0:
                            with st.container(border=True):
                                st.error(f"🚨 Se detectaron **{n_fallas_live} punto(s) en FALLA** en esta inspección.")
                                ft1, ft2 = st.columns([2.2, 1.0], vertical_alignment="center")
                                crear_tkt_auto = ft1.checkbox(
                                    "🎫 Crear automáticamente Ticket Correctivo al subir esta inspección (asignación automática de técnico)",
                                    value=True,
                                    key="insp_auto_tkt_chk",
                                )
                                prio_tkt_auto = ft2.selectbox("Prioridad Ticket", db_module.PRIORIDADES_TICKET, index=1, disabled=not crear_tkt_auto, key="insp_auto_tkt_prio")

                        # Gestión de estado de cámara y fotos ANTES de dibujar widgets
                        if st.session_state.pop("insp_reset_fotos_form", False):
                            st.session_state["insp_cam_activa"] = False
                            st.session_state["insp_cam_fotos"] = []
                            st.session_state["insp_cam_ver"] = st.session_state.get("insp_cam_ver", 0) + 1
                            st.session_state["insp_up_ver"] = st.session_state.get("insp_up_ver", 0) + 1
                        if st.session_state.pop("insp_close_cam_req", False):
                            st.session_state["insp_cam_activa"] = False

                        cam_fotos_guardadas = list(st.session_state.get("insp_cam_fotos") or [])
                        cam_ver = int(st.session_state.get("insp_cam_ver", 0))
                        up_ver = int(st.session_state.get("insp_up_ver", 0))

                        # Evidencia fotográfica desde cámara de tablet o archivo (cámara apagada por defecto)
                        cam_esta_on = bool(st.session_state.get("insp_cam_activa", False))
                        exp_fotos_lbl = (
                            f"📸 Evidencia Fotográfica (Cámara bajo demanda o Galería — {len(cam_fotos_guardadas)}/2 confirmada(s))"
                            if cam_fotos_guardadas else
                            "📸 Evidencia Fotográfica (Cámara bajo demanda o Subir Foto — máx. 2)"
                        )
                        with st.expander(exp_fotos_lbl, expanded=(n_fallas_live > 0 or cam_esta_on or len(cam_fotos_guardadas) > 0)):
                            fc1, fc2 = st.columns(2)
                            cam_photo = None
                            with fc1:
                                st.markdown("**📷 Cámara en vivo (Tablet / PC)**")
                                cam_activa = st.toggle(
                                    "Activar cámara para tomar foto",
                                    value=False,
                                    key="insp_cam_activa",
                                    help="La cámara permanece apagada hasta que actives este interruptor.",
                                )
                                if cam_activa:
                                    if len(cam_fotos_guardadas) >= 2:
                                        st.warning("Ya tienes 2/2 fotos confirmadas de cámara. Quita una abajo si deseas tomar otra.")
                                    else:
                                        cam_photo = st.camera_input(
                                            "Enfoca el equipo y pulsa 'Take Photo'",
                                            key=f"insp_cam_photo_{cam_ver}",
                                        )
                                        if cam_photo is not None:
                                            st.success("✅ **Foto capturada en memoria.** Lista para adjuntarse al subir la inspección.")
                                            cb1, cb2 = st.columns(2)
                                            if cb1.button(
                                                "💾 Confirmar y apagar cámara",
                                                type="primary",
                                                use_container_width=True,
                                                key=f"btn_conf_cam_off_{cam_ver}",
                                            ):
                                                raw_c = cam_photo.getvalue()
                                                cam_fotos_guardadas.append({
                                                    "bytes": raw_c,
                                                    "data_uri": _comprimir_foto_b64(raw_c),
                                                    "caption": f"Foto cámara #{len(cam_fotos_guardadas) + 1} ({datetime.now().strftime('%H:%M')})",
                                                })
                                                st.session_state["insp_cam_fotos"] = cam_fotos_guardadas[:2]
                                                st.session_state["insp_cam_ver"] = cam_ver + 1
                                                st.session_state["insp_close_cam_req"] = True
                                                st.rerun()
                                            if len(cam_fotos_guardadas) < 1:
                                                if cb2.button(
                                                    "📸 Confirmar y tomar 2ª",
                                                    use_container_width=True,
                                                    key=f"btn_conf_cam_next_{cam_ver}",
                                                ):
                                                    raw_c = cam_photo.getvalue()
                                                    cam_fotos_guardadas.append({
                                                        "bytes": raw_c,
                                                        "data_uri": _comprimir_foto_b64(raw_c),
                                                        "caption": f"Foto cámara #{len(cam_fotos_guardadas) + 1} ({datetime.now().strftime('%H:%M')})",
                                                    })
                                                    st.session_state["insp_cam_fotos"] = cam_fotos_guardadas[:2]
                                                    st.session_state["insp_cam_ver"] = cam_ver + 1
                                                    st.rerun()
                                else:
                                    st.caption("🔒 Cámara apagada. Activa el interruptor solo cuando vayas a capturar una evidencia.")

                            with fc2:
                                st.markdown("**🖼️ Subir foto(s) desde galería / PC**")
                                up_photos = st.file_uploader(
                                    "Selecciona hasta 2 imágenes (JPG, PNG, WEBP)",
                                    type=["jpg", "jpeg", "png", "webp"],
                                    accept_multiple_files=True,
                                    key=f"insp_up_photos_{up_ver}",
                                )

                            # Construir vista previa consolidada de todas las fotos que se adjuntarán al subir
                            preview_fotos = []
                            for idx_cf, cf in enumerate(cam_fotos_guardadas):
                                preview_fotos.append({
                                    "origen": "cam_guardada",
                                    "idx_cf": idx_cf,
                                    "bytes": cf["bytes"],
                                    "caption": cf["caption"],
                                    "tag": "📷 Cámara (confirmada)",
                                })
                            if cam_photo is not None and len(preview_fotos) < 2:
                                preview_fotos.append({
                                    "origen": "cam_activa",
                                    "bytes": cam_photo.getvalue(),
                                    "caption": f"Foto cámara ({datetime.now().strftime('%H:%M')})",
                                    "tag": "📷 Cámara (captura actual)",
                                })
                            for upf in (up_photos or []):
                                if len(preview_fotos) >= 2:
                                    break
                                preview_fotos.append({
                                    "origen": "galeria",
                                    "bytes": upf.getvalue(),
                                    "caption": upf.name,
                                    "tag": "🖼️ Galería",
                                })

                            total_candidatas = len(cam_fotos_guardadas) + (1 if cam_photo is not None else 0) + len(up_photos or [])
                            if preview_fotos:
                                st.divider()
                                st.markdown(f"**✅ Evidencia lista para subir con esta inspección ({len(preview_fotos)}/2):**")
                                if total_candidatas > 2:
                                    st.warning("⚠️ El límite es de **2 fotos por inspección**. Solo se adjuntarán las 2 mostradas abajo.")
                                pcols = st.columns(2)
                                for idx_pv, pv in enumerate(preview_fotos):
                                    with pcols[idx_pv]:
                                        st.image(pv["bytes"], caption=f"{pv['tag']} — {pv['caption']}", use_container_width=True)
                                        if pv["origen"] == "cam_guardada":
                                            if st.button("🗑️ Quitar foto", key=f"btn_rm_cam_f_{pv['idx_cf']}_{cam_ver}", use_container_width=True):
                                                nueva_lista_cf = [x for j, x in enumerate(cam_fotos_guardadas) if j != pv["idx_cf"]]
                                                st.session_state["insp_cam_fotos"] = nueva_lista_cf
                                                st.rerun()
                                st.caption(
                                    "ℹ️ Las capturas **no se guardan en carpetas de tu dispositivo**; permanecen en memoria temporal "
                                    "y se comprimen y guardan en la base de datos y en el PDF oficial al pulsar **⬆️ Validar PIN y Subir Inspección al Sistema**."
                                )

                        # Firma digital automática (Nombre + Código) + Validación obligatoria por PIN de 4 dígitos
                        with st.container(border=True):
                            st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                            tecs_objs = db_module.get_tecnicos_planta(solo_activos=True)
                            tecs_map = {t["nombre"]: t for t in tecs_objs}
                            tecs_act = list(tecs_map.keys())
                            u_nom = (user or {}).get("name", "Técnico")
                            u_usr = (user or {}).get("username", "")

                            # Auto-seleccionar el técnico vinculado al usuario en sesión (si existe)
                            idx_tec_def = 0
                            for idx_t, t_o in enumerate(tecs_objs):
                                if u_usr and (t_o.get("usuario_vinculado") or "").strip().lower() == u_usr.strip().lower():
                                    idx_tec_def = idx_t
                                    break
                                if u_nom and (t_o.get("nombre") or "").strip().lower() == u_nom.strip().lower():
                                    idx_tec_def = idx_t
                                    break
                            if u_nom and u_nom not in tecs_act:
                                tecs_act.append(u_nom)

                            sg1, sg2, sg3 = st.columns([1.3, 1.55, 0.95])
                            sel_tec_i = sg1.selectbox("👷 Técnico que Inspecciona *", tecs_act, index=idx_tec_def, key="insp_tec_exec")
                            t_sel_obj = tecs_map.get(sel_tec_i)
                            firma_auto_i = db_module.construir_firma_digital_tecnico(
                                sel_tec_i, tecnico_obj=t_sel_obj, session_user=user
                            )
                            sg2.text_input(
                                "✍️ Firma Digital (Automática — Solo Lectura)",
                                value=firma_auto_i,
                                disabled=True,
                                key=f"insp_firma_ro_{sel_tec_i}",
                            )
                            pin_firma_i = sg3.text_input(
                                "🔑 PIN Personal (4 dígitos) *",
                                type="password",
                                max_chars=12,
                                placeholder="••••",
                                help="Ingresa el PIN personal del técnico seleccionado para validar que es quien realiza la inspección.",
                                key="insp_pin_firma",
                            )

                            # Aviso útil si el técnico seleccionado aún no tiene PIN ni usuario vinculado
                            if t_sel_obj and not (t_sel_obj.get("pin_firma") or "").strip() and not (t_sel_obj.get("usuario_vinculado") or "").strip():
                                st.caption(
                                    f"⚠️ **{sel_tec_i}** aún no tiene PIN de firma ni usuario vinculado. "
                                    "Configúralo en **🛠️ Plantillas y Documentos → 🔐 Credenciales de Firma** (o vincula su cuenta de usuario)."
                                )

                            obs_i = st.text_area("Observaciones Generales (opcional)", placeholder="Hallazgos adicionales, recomendaciones...", height=70, key="insp_obs_gen")

                            if st.button("⬆️ Validar PIN y Subir Inspección al Sistema", type="primary", use_container_width=True, key="btn_subir_insp_dig"):
                                ok_pin, msg_pin, firma_oficial = db_module.validar_pin_firma_tecnico(
                                    sel_tec_i, pin_firma_i, session_user=user
                                )
                                if not ok_pin:
                                    st.error(msg_pin)
                                else:
                                    fotos_payload = []
                                    for cf in cam_fotos_guardadas:
                                        if len(fotos_payload) >= 2:
                                            break
                                        fotos_payload.append({
                                            "data_uri": cf["data_uri"],
                                            "caption": cf["caption"],
                                        })
                                    if cam_photo is not None and len(fotos_payload) < 2:
                                        fotos_payload.append({
                                            "data_uri": _comprimir_foto_b64(cam_photo.getvalue()),
                                            "caption": f"Foto cámara ({datetime.now().strftime('%H:%M')})",
                                        })
                                    for upf in (up_photos or []):
                                        if len(fotos_payload) >= 2:
                                            break
                                        fotos_payload.append({
                                            "data_uri": _comprimir_foto_b64(upf.getvalue()),
                                            "caption": upf.name,
                                        })

                                    ok_i, msg_i, new_id, _ = db_module.registrar_inspeccion_digital(
                                        area=sel_area,
                                        sala=eq_sel_obj.get("sala") or ("" if sel_sala == "Todas" else sel_sala),
                                        equipo=eq_sel_obj["nombre"],
                                        codigo_equipo=eq_sel_obj.get("codigo", ""),
                                        tipo_inspeccion=sel_tipo,
                                        titulo_checklist=tpl_cur["titulo"],
                                        tecnico=sel_tec_i,
                                        firma_digital=firma_oficial,
                                        respuestas_lista=respuestas_form,
                                        observaciones=obs_i,
                                        fotos_lista=fotos_payload,
                                        crear_ticket_si_falla=crear_tkt_auto,
                                        prioridad_ticket=prio_tkt_auto,
                                        solicitante_usuario=u_nom,
                                    )
                                    if ok_i:
                                        st.session_state["insp_reset_fotos_form"] = True
                                        st.session_state["insp_last_pdf_id"] = new_id
                                        st.session_state["insp_feedback_msg"] = f"✅ {msg_i}"
                                        st.rerun()
                                    else:
                                        st.error(msg_i)

    # =========================================================================
    # SUB-TAB 2: 📚 HISTORIAL Y AUDITORÍA (POR DÍA / MES DÍA-A-DÍA / AÑO)
    # =========================================================================
    if "hist" in tab_map:
        with tab_map["hist"]:
            all_execs = db_module.get_checklist_ejecuciones(limite=1000)
            if multi_sede_activo:
                all_execs = [e for e in all_execs if e.get("area") in areas_set]

            hoy_d = date.today()
            anios_disp = sorted(
                set(db_module.get_anios_disponibles()) | {str(e.get("anio")) for e in all_execs if e.get("anio")},
                reverse=True,
            )
            idx_anio_def = anios_disp.index(str(hoy_d.year)) if str(hoy_d.year) in anios_disp else 0
            meses_nombres = list(db_module.NOMBRES_MESES)

            # Filtros de Periodo + Operativos
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                p1, p2, p3, p4 = st.columns([1.35, 1.0, 1.0, 1.15])
                modo_periodo = p1.selectbox(
                    "🗓️ Ver Historial",
                    ["Por Mes (día por día)", "Por Día", "Por Año", "Todo el Historial"],
                    key="ih_modo_periodo",
                )
                sel_dia_f = None
                sel_mes_f = None
                sel_anio_f = str(hoy_d.year)

                if modo_periodo == "Por Día":
                    sel_dia_f = p2.date_input("📅 Fecha exacta", value=hoy_d, key="ih_sel_dia")
                    p3.markdown("<div style='padding-top:28px; font-size:12.5px; color:#475569;'>Mostrando registros de ese día.</div>", unsafe_allow_html=True)
                    p4.empty()
                elif modo_periodo == "Por Mes (día por día)":
                    sel_anio_f = p2.selectbox("📆 Año", anios_disp, index=idx_anio_def, key="ih_sel_anio_m")
                    sel_mes_f = p3.selectbox("🗓️ Mes", meses_nombres, index=hoy_d.month - 1, key="ih_sel_mes_m")
                    orden_dias = p4.selectbox("Orden de días", ["Más reciente primero", "Del día 1 al 31"], key="ih_ord_dias")
                elif modo_periodo == "Por Año":
                    sel_anio_f = p2.selectbox("📆 Año", anios_disp, index=idx_anio_def, key="ih_sel_anio_y")
                    p3.markdown("<div style='padding-top:28px; font-size:12.5px; color:#475569;'>Resumen anual por mes.</div>", unsafe_allow_html=True)
                    p4.empty()
                else:
                    p2.markdown("<div style='padding-top:28px; font-size:12.5px; color:#475569;'>Todos los registros históricos.</div>", unsafe_allow_html=True)
                    p3.empty()
                    p4.empty()

                hf1, hf2, hf3, hf4 = st.columns([1.0, 1.1, 1.0, 1.3])
                flt_t = hf1.selectbox("Tipo", ["Todos"] + db_module.TIPOS_INSPECCION_CHECKLIST, key="ih_flt_t")
                flt_a = hf2.selectbox("Área", ["Todas"] + base_areas, key="ih_flt_a")
                flt_r = hf3.selectbox("Resultado", ["Todos", "Conforme", "Con observaciones", "Con fallas"], key="ih_flt_r")
                flt_q = hf4.text_input("Buscar equipo / técnico / ticket", placeholder="Ej. Caldera, TKT-012...", key="ih_flt_q").strip().lower()

            # Aplicar filtro de periodo + filtros operativos
            execs_f = []
            for e in all_execs:
                d_exec = _parse_fecha_exec(e)
                if modo_periodo == "Por Día":
                    if d_exec != sel_dia_f:
                        continue
                elif modo_periodo == "Por Mes (día por día)":
                    m_num_sel = meses_nombres.index(sel_mes_f) + 1
                    if d_exec is not None:
                        if str(d_exec.year) != str(sel_anio_f) or d_exec.month != m_num_sel:
                            continue
                    else:
                        if str(e.get("anio")) != str(sel_anio_f) or e.get("mes") != sel_mes_f:
                            continue
                elif modo_periodo == "Por Año":
                    if d_exec is not None:
                        if str(d_exec.year) != str(sel_anio_f):
                            continue
                    elif str(e.get("anio")) != str(sel_anio_f):
                        continue

                if flt_t != "Todos" and e.get("tipo_inspeccion") != flt_t:
                    continue
                if flt_a != "Todas" and e.get("area") != flt_a:
                    continue
                if flt_r != "Todos" and e.get("resultado") != flt_r:
                    continue
                if flt_q:
                    blob = f"{e.get('equipo','')} {e.get('codigo_equipo','')} {e.get('tecnico','')} {e.get('ticket_generado_codigo','')} {e.get('titulo_checklist','')}".lower()
                    if flt_q not in blob:
                        continue
                execs_f.append(e)

            # KPIs sincronizados al periodo y filtros activos
            n_tot = len(execs_f)
            n_conf = sum(1 for e in execs_f if e.get("resultado") == "Conforme")
            n_fall = sum(1 for e in execs_f if e.get("resultado") == "Con fallas")
            n_unlk = sum(1 for e in execs_f if int(e.get("bloqueado", 1)) == 0)

            lbl_per = (
                sel_dia_f.strftime("%d/%m/%Y") if modo_periodo == "Por Día" and sel_dia_f else (
                    f"{sel_mes_f} {sel_anio_f}" if modo_periodo == "Por Mes (día por día)" else (
                        f"Año {sel_anio_f}" if modo_periodo == "Por Año" else "Todo el historial"
                    )
                )
            )
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("📋 Registros en Vista", n_tot, lbl_per)
            k2.metric("🟢 Conformes", n_conf, f"{round((n_conf/n_tot)*100) if n_tot else 100}%")
            k3.metric("🔴 Con Fallas", n_fall, "Revisar OTs vinculadas")
            k4.metric("🔓 Habilitados p/ Edición", n_unlk, "Autorizados por Admin")

            if not execs_f:
                st.info(f"No hay inspecciones ni checklists registrados para **{lbl_per}** con los filtros seleccionados.")
            elif modo_periodo == "Por Mes (día por día)":
                # Agrupar todas las inspecciones del mes por cada día
                por_dia: dict[str, list[dict]] = {}
                for e in execs_f:
                    d_ex = _parse_fecha_exec(e)
                    k_day = d_ex.strftime("%Y-%m-%d") if d_ex else "Sin fecha"
                    por_dia.setdefault(k_day, []).append(e)

                dias_keys = sorted(por_dia.keys(), reverse=(orden_dias == "Más reciente primero"))

                # Resumen diario del mes
                resumen_dias = []
                for dk in dias_keys:
                    evs = por_dia[dk]
                    f_bonita = db_module.formatear_fecha_corta_es(dk) if dk != "Sin fecha" else "Sin fecha"
                    resumen_dias.append({
                        "Día": f_bonita,
                        "Fecha": dk,
                        "Total": len(evs),
                        "🟢 Conformes": sum(1 for x in evs if x.get("resultado") == "Conforme"),
                        "🟡 Obs.": sum(1 for x in evs if x.get("resultado") == "Con observaciones"),
                        "🔴 Fallas": sum(1 for x in evs if x.get("resultado") == "Con fallas"),
                        "Equipos Inspeccionados": ", ".join(sorted({x["equipo"] for x in evs}))[:120],
                    })
                st.markdown(f"**📆 Resumen Diario — {sel_mes_f} {sel_anio_f} ({len(dias_keys)} día(s) con actividad)**")
                st.dataframe(pd.DataFrame(resumen_dias), use_container_width=True, hide_index=True)

                st.markdown(f"**🔎 Inspecciones de {sel_mes_f} {sel_anio_f} Agrupadas por Día**")
                for dk in dias_keys:
                    evs = por_dia[dk]
                    f_bonita = db_module.formatear_fecha_corta_es(dk) if dk != "Sin fecha" else "Sin fecha"
                    c_ok = sum(1 for x in evs if x.get("resultado") == "Conforme")
                    c_ob = sum(1 for x in evs if x.get("resultado") == "Con observaciones")
                    c_fa = sum(1 for x in evs if x.get("resultado") == "Con fallas")
                    with st.container(border=True):
                        st.markdown(
                            f"#### 📅 {f_bonita} ({dk}) — {len(evs)} inspección(es) "
                            f"<span style='font-size:13px; font-weight:600; color:#475569;'>"
                            f"&nbsp;•&nbsp; 🟢 {c_ok} &nbsp;•&nbsp; 🟡 {c_ob} &nbsp;•&nbsp; 🔴 {c_fa}</span>",
                            unsafe_allow_html=True,
                        )
                        for e in evs:
                            _render_expander_inspeccion(e, cfg, db_module, is_admin, can_edit, user, key_prefix=f"ih_m_{dk}")
            else:
                # Si es Por Año, mostrar tabla resumen por mes primero
                if modo_periodo == "Por Año":
                    res_meses = []
                    for m_idx, m_nom in enumerate(meses_nombres, start=1):
                        evs_m = [
                            x for x in execs_f
                            if (_parse_fecha_exec(x).month == m_idx if _parse_fecha_exec(x) else x.get("mes") == m_nom)
                        ]
                        if evs_m:
                            res_meses.append({
                                "Mes": f"{m_nom} {sel_anio_f}",
                                "Total": len(evs_m),
                                "🟢 Conformes": sum(1 for x in evs_m if x.get("resultado") == "Conforme"),
                                "🟡 Obs.": sum(1 for x in evs_m if x.get("resultado") == "Con observaciones"),
                                "🔴 Fallas": sum(1 for x in evs_m if x.get("resultado") == "Con fallas"),
                            })
                    if res_meses:
                        st.markdown(f"**📆 Resumen Mensual — Año {sel_anio_f}**")
                        st.dataframe(pd.DataFrame(res_meses), use_container_width=True, hide_index=True)

                df_hist = pd.DataFrame([
                    {
                        "ID": f"#{e['id']}",
                        "Fecha / Hora": e["fecha_ejecucion"],
                        "Tipo": e["tipo_inspeccion"],
                        "Área": e["area"],
                        "Equipo": e["equipo"],
                        "Técnico": e["tecnico"],
                        "Resultado": _badge_resultado(e["resultado"]),
                        "Ticket": e["ticket_generado_codigo"] or e.get("ticket_codigo") or "-",
                        "Fotos": len(e.get("fotos") or []),
                        "Integridad": _badge_integridad(e),
                    }
                    for e in execs_f
                ])
                st.dataframe(df_hist, use_container_width=True, hide_index=True)

                st.markdown("**🔎 Detalle, Descarga PDF Oficial y Control de Edición (Auditoría)**")
                for e in execs_f[:40]:
                    _render_expander_inspeccion(e, cfg, db_module, is_admin, can_edit, user, key_prefix="ih")

    # =========================================================================
    # SUB-TAB 3: 🛠️ PLANTILLAS Y DOCUMENTOS DE INSPECCIÓN
    # =========================================================================
    if "tpls" in tab_map:
        with tab_map["tpls"]:
            if is_admin:
                with st.expander("🔐 Credenciales de Firma Digital por Técnico (Código de Empleado, Usuario y PIN 4 dígitos)", expanded=False):
                    st.caption(
                        "Configura aquí el **Código de Empleado** y vincula cada técnico a su **Usuario del Portal** (usará su mismo PIN de acceso) "
                        "o asígnale un **PIN de firma de 4 dígitos** exclusivo. Así nadie podrá firmar una inspección a nombre de otro compañero."
                    )
                    tecs_cred = db_module.get_tecnicos_planta(solo_activos=False)
                    users_cred = db_module.get_all_users()
                    usr_opts = [""] + [u["username"] for u in users_cred]
                    usr_lbls = {"": "Sin usuario vinculado"}
                    for u_c in users_cred:
                        usr_lbls[u_c["username"]] = f"@{u_c['username']} ({u_c['name']})"

                    for tc in tecs_cred:
                        tid_c = tc["id"]
                        r1, r2, r3, r4, r5 = st.columns([1.45, 0.9, 1.45, 0.85, 0.65], vertical_alignment="bottom")
                        r1.markdown(f"👷 **{tc['nombre']}**  \n<span style='font-size:11.5px; color:#64748b;'>{tc['especialidad']}</span>", unsafe_allow_html=True)
                        in_cod = r2.text_input("Cód. Emp.", value=tc.get("codigo_empleado", ""), placeholder="EMP-001", key=f"cred_cod_{tid_c}")
                        cur_uv = tc.get("usuario_vinculado", "")
                        if cur_uv and cur_uv not in usr_opts:
                            usr_opts.append(cur_uv)
                            usr_lbls[cur_uv] = f"@{cur_uv}"
                        in_usr = r3.selectbox(
                            "Usuario Vinculado",
                            usr_opts,
                            index=usr_opts.index(cur_uv) if cur_uv in usr_opts else 0,
                            format_func=lambda k: usr_lbls.get(k, k),
                            key=f"cred_usr_{tid_c}",
                        )
                        in_pin = r4.text_input(
                            "PIN 4 díg.",
                            value=tc.get("pin_firma", ""),
                            type="password",
                            max_chars=4,
                            placeholder="Opcional",
                            help="4 dígitos numéricos. Si lo dejas vacío, se validará con el PIN del Usuario Vinculado.",
                            key=f"cred_pin_{tid_c}",
                        )
                        if r5.button("💾", use_container_width=True, key=f"cred_sv_{tid_c}", help="Guardar credenciales de firma"):
                            ok_cr, msg_cr = db_module.update_credenciales_firma_tecnico(tid_c, in_cod, in_usr, in_pin)
                            if ok_cr:
                                st.session_state["insp_feedback_msg"] = f"✅ {tc['nombre']}: {msg_cr}"
                                st.rerun()
                            else:
                                st.error(msg_cr)
                st.divider()

            # Precarga o limpieza del formulario de nueva plantilla ANTES de dibujar widgets
            if st.session_state.pop("ntpl_reset_form", False):
                st.session_state["ntpl_tit"] = ""
                st.session_state["ntpl_doc"] = ""
                st.session_state["ntpl_pts"] = ""
                st.session_state["ntpl_frec"] = "ALL"
                st.session_state.pop("ntpl_dup_banner", None)

            dup_payload = st.session_state.pop("ntpl_dup_payload", None)
            if dup_payload:
                if dup_payload.get("tipo_inspeccion") in db_module.TIPOS_INSPECCION_CHECKLIST:
                    st.session_state["ntpl_tipo"] = dup_payload["tipo_inspeccion"]
                st.session_state["ntpl_perf"] = dup_payload.get("clave_perfil", "motor")
                dup_fr = (dup_payload.get("frecuencia") or "ALL").strip().upper()
                st.session_state["ntpl_frec"] = dup_fr if dup_fr in FRECUENCIAS_PM_OPTS else "ALL"
                st.session_state["ntpl_tit"] = f"{dup_payload.get('titulo', '')} (Copia)"
                st.session_state["ntpl_doc"] = dup_payload.get("documento_ref", "")
                st.session_state["ntpl_pts"] = "\n".join(dup_payload.get("items") or [])
                st.session_state["ntpl_dup_banner"] = f"📋 Plantilla **{dup_payload.get('titulo', '')}** cargada abajo como copia. Ajusta el título o los puntos y pulsa Guardar."

            perfiles = db_module.get_all_perfiles()
            p_keys = list(perfiles.keys())

            tpls_all = db_module.get_checklist_plantillas()
            st.markdown(f"**📚 Hojas de Inspección y Checklists Configurados ({len(tpls_all)})**")
            if st.session_state.get("ntpl_dup_banner"):
                st.info(st.session_state["ntpl_dup_banner"])

            edit_tpl_id = st.session_state.get("insp_edit_tpl_id")

            for t in tpls_all:
                tid_cur = t["id"]
                es_editando = bool(is_admin and edit_tpl_id == tid_cur)
                frec_cur = (t.get("frecuencia") or "ALL").strip().upper()
                frec_badge = f" • Frec.: `{frec_cur}`" if t.get("tipo_inspeccion") == "Preventivo" else ""
                with st.expander(
                    f"[{t['tipo_inspeccion']}] {t['titulo']} — Perfil: `{t['clave_perfil']}`{frec_badge} ({len(t['items'])} puntos)",
                    expanded=es_editando,
                ):
                    if es_editando:
                        st.info(
                            f"✏️ **Editando plantilla #{tid_cur}** — Conserva los puntos existentes, edita los que necesites "
                            "o agrega nuevas líneas al final. Las inspecciones ya firmadas en el pasado no se alteran."
                        )
                        tipos_opts_ed = list(db_module.TIPOS_INSPECCION_CHECKLIST)
                        idx_tipo_ed = tipos_opts_ed.index(t["tipo_inspeccion"]) if t["tipo_inspeccion"] in tipos_opts_ed else 0

                        p_keys_ed = list(p_keys)
                        if t["clave_perfil"] and t["clave_perfil"] not in p_keys_ed:
                            p_keys_ed.append(t["clave_perfil"])
                        idx_perf_ed = p_keys_ed.index(t["clave_perfil"]) if t["clave_perfil"] in p_keys_ed else 0

                        ec1, ec2, ec3 = st.columns([1.1, 1.1, 1.6])
                        ed_tipo = ec1.selectbox("Tipo de Inspección *", tipos_opts_ed, index=idx_tipo_ed, key=f"ed_tpl_tipo_{tid_cur}")
                        ed_perf = ec2.selectbox(
                            "Perfil de Equipo *",
                            p_keys_ed,
                            index=idx_perf_ed,
                            format_func=lambda k: f"{perfiles[k]['icono']} {perfiles[k]['nombre']}" if k in perfiles else k,
                            key=f"ed_tpl_perf_{tid_cur}",
                        )
                        ed_tit = ec3.text_input("Título de la Hoja *", value=t["titulo"], key=f"ed_tpl_tit_{tid_cur}")

                        if ed_tipo == "Preventivo":
                            idx_frec_ed = FRECUENCIAS_PM_OPTS.index(frec_cur) if frec_cur in FRECUENCIAS_PM_OPTS else 0
                            ef1, ef2 = st.columns([1.25, 2.55])
                            ed_frec = ef1.selectbox(
                                "Frecuencia Plan PM *",
                                FRECUENCIAS_PM_OPTS,
                                index=idx_frec_ed,
                                format_func=lambda k: FRECUENCIAS_PM_LABELS.get(k, k),
                                help="Permite que el Plan de Mantenimiento seleccione automáticamente esta plantilla según la frecuencia del equipo (W, M, B, T, S, A o ALL).",
                                key=f"ed_tpl_frec_{tid_cur}",
                            )
                            ed_doc = ef2.text_input(
                                "Documento / Instructivo de Referencia (URL o código SOP, opcional)",
                                value=t.get("documento_ref", ""),
                                placeholder="Ej. SOP-MANT-014 / https://...",
                                key=f"ed_tpl_doc_{tid_cur}",
                            )
                        else:
                            ed_frec = "D" if ed_tipo == "Inspección Diaria" else "C"
                            ed_doc = st.text_input(
                                "Documento / Instructivo de Referencia (URL o código SOP, opcional)",
                                value=t.get("documento_ref", ""),
                                placeholder="Ej. SOP-MANT-014 / https://...",
                                key=f"ed_tpl_doc_{tid_cur}",
                            )

                        pts_altura = max(160, min(420, (len(t["items"]) + 3) * 28))
                        ed_pts = st.text_area(
                            "Puntos de verificación (uno por línea — edita existentes o añade nuevos) *",
                            value="\n".join(t["items"]),
                            height=pts_altura,
                            key=f"ed_tpl_pts_{tid_cur}",
                        )
                        eb1, eb2 = st.columns([1.6, 0.9])
                        if eb1.button("💾 Guardar Cambios de la Plantilla", type="primary", use_container_width=True, key=f"sv_tpl_insp_{tid_cur}"):
                            lineas_ed = [ln.strip() for ln in ed_pts.splitlines() if ln.strip()]
                            ok_ed, msg_ed = db_module.save_checklist_plantilla(
                                ed_perf,
                                ed_tit,
                                lineas_ed,
                                frecuencia=ed_frec,
                                plantilla_id=tid_cur,
                                tipo_inspeccion=ed_tipo,
                                documento_ref=ed_doc,
                            )
                            if ok_ed:
                                st.session_state.pop("insp_edit_tpl_id", None)
                                st.session_state["insp_feedback_msg"] = f"✅ {msg_ed} ({len(lineas_ed)} puntos)."
                                st.rerun()
                            else:
                                st.error(msg_ed)
                        if eb2.button("❌ Cancelar", use_container_width=True, key=f"cn_tpl_insp_{tid_cur}"):
                            st.session_state.pop("insp_edit_tpl_id", None)
                            st.rerun()
                    else:
                        if t.get("tipo_inspeccion") == "Preventivo":
                            st.caption(f"🗓️ **Frecuencia Plan PM:** {FRECUENCIAS_PM_LABELS.get(frec_cur, frec_cur)}")
                        if t.get("documento_ref"):
                            st.caption(f"📎 **Documento / Instructivo:** {t['documento_ref']}")
                        for idx_i, it_txt in enumerate(t["items"], 1):
                            st.markdown(f"{idx_i}. {it_txt}")
                        if is_admin:
                            ab1, ab2, ab3 = st.columns([1.15, 1.0, 1.15])
                            if ab1.button("✏️ Editar Plantilla", type="primary", use_container_width=True, key=f"ed_btn_tpl_insp_{tid_cur}"):
                                st.session_state["insp_edit_tpl_id"] = tid_cur
                                st.rerun()
                            if ab2.button("📋 Duplicar", use_container_width=True, key=f"dup_btn_tpl_insp_{tid_cur}", help="Copia todos los puntos al formulario inferior para crear una hoja nueva sin tocar esta"):
                                st.session_state.pop("insp_edit_tpl_id", None)
                                st.session_state["ntpl_dup_payload"] = t
                                st.rerun()
                            if ab3.button("🗑️ Eliminar Plantilla", use_container_width=True, key=f"del_tpl_insp_{tid_cur}"):
                                if st.session_state.get("insp_edit_tpl_id") == tid_cur:
                                    st.session_state.pop("insp_edit_tpl_id", None)
                                db_module.delete_checklist_plantilla(tid_cur)
                                st.session_state["insp_feedback_msg"] = f"🗑️ Plantilla '{t['titulo']}' eliminada."
                                st.rerun()

            if is_admin:
                st.divider()
                st.markdown("**➕ Crear Nueva Hoja de Inspección / Checklist**")
                if st.session_state.get("ntpl_perf") not in p_keys and p_keys:
                    st.session_state["ntpl_perf"] = p_keys[0]
                if st.session_state.get("ntpl_frec") not in FRECUENCIAS_PM_OPTS:
                    st.session_state["ntpl_frec"] = "ALL"

                c1, c2, c3 = st.columns([1.1, 1.1, 1.6])
                n_tipo = c1.selectbox("Tipo de Inspección *", db_module.TIPOS_INSPECCION_CHECKLIST, key="ntpl_tipo")
                n_perf = c2.selectbox("Perfil de Equipo *", p_keys, format_func=lambda k: f"{perfiles[k]['icono']} {perfiles[k]['nombre']}", key="ntpl_perf")
                n_tit = c3.text_input("Título de la Hoja *", placeholder="Ej. Ronda Diaria — Chiller / Sala Limpia", key="ntpl_tit")

                if n_tipo == "Preventivo":
                    nf1, nf2 = st.columns([1.25, 2.55])
                    n_frec = nf1.selectbox(
                        "Frecuencia Plan PM *",
                        FRECUENCIAS_PM_OPTS,
                        format_func=lambda k: FRECUENCIAS_PM_LABELS.get(k, k),
                        help="Vincula automáticamente esta plantilla a los equipos con esa frecuencia en el Plan de Mantenimiento.",
                        key="ntpl_frec",
                    )
                    n_doc = nf2.text_input("Documento / Instructivo de Referencia (URL o código SOP, opcional)", placeholder="Ej. SOP-MANT-014 / https://...", key="ntpl_doc")
                else:
                    n_frec = "D" if n_tipo == "Inspección Diaria" else "C"
                    n_doc = st.text_input("Documento / Instructivo de Referencia (URL o código SOP, opcional)", placeholder="Ej. SOP-MANT-014 / https://...", key="ntpl_doc")

                n_pts = st.text_area("Puntos de verificación (uno por línea) *", height=150, placeholder="Verificar presión...\nRevisar temperatura...\nComprobar ausencia de fugas...", key="ntpl_pts")
                if st.button("💾 Guardar Nueva Plantilla de Inspección", type="primary", use_container_width=True, key="btn_save_ntpl_insp"):
                    lineas = [ln.strip() for ln in n_pts.splitlines() if ln.strip()]
                    ok_s, msg_s = db_module.save_checklist_plantilla(
                        n_perf, n_tit, lineas, frecuencia=n_frec, tipo_inspeccion=n_tipo, documento_ref=n_doc
                    )
                    if ok_s:
                        st.session_state["ntpl_reset_form"] = True
                        st.session_state["insp_feedback_msg"] = f"✅ {msg_s}"
                        st.rerun()
                    else:
                        st.error(msg_s)
            else:
                st.info("🔒 Solo los Administradores pueden crear, editar o eliminar plantillas de inspección.")
