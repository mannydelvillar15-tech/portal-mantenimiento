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
import zipfile
from datetime import date, datetime
import pandas as pd
import streamlit as st


ESTADOS_PUNTO = ["OK", "Observación", "Falla", "N/A"]
ESTADOS_PUNTO_OFFLINE = ["— Verificar —", "OK", "Observación", "Falla", "N/A"]

ORIGEN_PUNTO_LABELS = {
    "AUTO_IOT": "📡 IoT Auto",
    "AUTO_CON_OBS_TECNICO": "📡 IoT + Contraste",
    "AUTO_CORREGIDO_TECNICO": "⚠️ Corregido Téc.",
    "AUDITADO_IOT": "🔄 Auditado IoT",
    "RESPALDO_OFFLINE": "🟠 Resp. Offline",
    "SIN_SENSOR": "👤 Manual (Sin sensor)",
    "MANUAL": "👤 Manual",
}

ORIGEN_PUNTO_PDF = {
    "AUTO_IOT": "IoT Auto",
    "AUTO_CON_OBS_TECNICO": "IoT + Contraste",
    "AUTO_CORREGIDO_TECNICO": "Corregido Téc.",
    "AUDITADO_IOT": "Auditado IoT",
    "RESPALDO_OFFLINE": "Resp. Offline",
    "SIN_SENSOR": "Manual",
    "MANUAL": "Manual",
}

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
    orig_exec_lbl = str(rec.get("origen_ejecucion") or "Manual")
    hdr_left = [
        Paragraph(f"<b>REGISTRO DE {html.escape(str(rec.get('tipo_inspeccion', 'INSPECCIÓN')).upper())} #{rec.get('id', '')}</b>", st_title),
        Paragraph(
            f"{html.escape(str(rec.get('titulo_checklist', 'Checklist Digital')))} &nbsp;|&nbsp; "
            f"Modo: <b>{html.escape(orig_exec_lbl)}</b> &nbsp;|&nbsp; "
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

    # Puntos de inspección (con columna de Origen: IoT Auto / Contraste / Resp. Offline / Manual)
    story.append(Paragraph("1. Puntos de Inspección y Verificación", st_sec))
    pts_data = [[
        Paragraph("<b>#</b>", st_cell),
        Paragraph("<b>Punto de Verificación</b>", st_cell),
        Paragraph("<b>Origen</b>", st_cell),
        Paragraph("<b>Estado</b>", st_cell),
        Paragraph("<b>Medición / Contraste Técnico</b>", st_cell),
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
        orig_k = str(resp.get("origen_punto") or "MANUAL")
        orig_txt = ORIGEN_PUNTO_PDF.get(orig_k, "Manual")
        est_bg = colors.HexColor("#dcfce7") if est == "OK" else (
            colors.HexColor("#fef3c7") if est == "Observación" else (
                colors.HexColor("#fee2e2") if est == "Falla" else colors.HexColor("#f1f5f9")
            )
        )
        pts_data.append([
            Paragraph(str(idx_r), st_cell),
            Paragraph(html.escape(str(resp.get("tarea", ""))), st_cell),
            Paragraph(html.escape(orig_txt), st_small),
            Paragraph(f"<b>{html.escape(est)}</b>", st_cell),
            Paragraph(html.escape(str(resp.get("nota") or "-")), st_cell),
        ])
        row_styles.append(("BACKGROUND", (3, idx_r), (3, idx_r), est_bg))
        if orig_k in ("AUTO_CORREGIDO_TECNICO", "RESPALDO_OFFLINE"):
            row_styles.append(("BACKGROUND", (2, idx_r), (2, idx_r), colors.HexColor("#fef3c7")))
        elif orig_k in ("AUTO_IOT", "AUTO_CON_OBS_TECNICO", "AUDITADO_IOT"):
            row_styles.append(("BACKGROUND", (2, idx_r), (2, idx_r), colors.HexColor("#e0f2fe")))

    t_pts = Table(pts_data, colWidths=[8 * mm, 76 * mm, 24 * mm, 22 * mm, 50 * mm], repeatRows=1)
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

    # Trazabilidad de Sensores IoT (si se realizó en modo Híbrido IoT)
    traz_iot = rec.get("trazabilidad_iot") or []
    if traz_iot:
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph("Trazabilidad de Sensores Energy & Control IoT", st_sec))
        iot_rows = [[
            Paragraph("<b>Baliza / Nodo</b>", st_small),
            Paragraph("<b>Hardware</b>", st_small),
            Paragraph("<b>Estado</b>", st_small),
            Paragraph("<b>Trama #</b>", st_small),
            Paragraph("<b>Hora / Antigüedad</b>", st_small),
        ]]
        for s_t in traz_iot:
            iot_rows.append([
                Paragraph(html.escape(str(s_t.get("baliza_id", "-"))), st_small),
                Paragraph(html.escape(str(s_t.get("hardware", "-"))), st_small),
                Paragraph(f"<b>{html.escape(str(s_t.get('estado', '-')))}</b>", st_small),
                Paragraph(html.escape(str(s_t.get("trama_id") or "-")), st_small),
                Paragraph(html.escape(f"{s_t.get('hora_trama') or '-'} ({s_t.get('antiguedad') or '-'})"), st_small),
            ])
        t_iot = Table(iot_rows, colWidths=[38 * mm, 42 * mm, 26 * mm, 20 * mm, 54 * mm])
        t_iot.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0f2fe")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t_iot)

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


def _badge_modo_ejecucion(orig_e: str) -> str:
    low = str(orig_e or "Manual").strip().lower()
    if "autónoma" in low or "autonoma" in low:
        return "🤖 Autónoma IoT"
    if "híbrida" in low or "hibrida" in low:
        return "📡 Híbrida IoT"
    return "📝 Manual"


def _build_lote_pdfs_zip(recs: list[dict], cfg: dict | None = None) -> bytes:
    """Empaqueta en un ZIP descargable los PDFs oficiales de un lote de rondas autónomas."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for r in recs:
            if not r:
                continue
            pdf_b = build_inspeccion_pdf(r, cfg=cfg)
            eq_clean = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in str(r.get("equipo", "Equipo")))[:48]
            fname = f"Ronda_Autonoma_{r.get('id', '')}_{eq_clean}_v{r.get('version_num', 1)}.pdf"
            zf.writestr(fname, pdf_b)
    buf.seek(0)
    return buf.getvalue()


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
    orig_badge = _badge_modo_ejecucion(e.get("origen_ejecucion") or "Manual")
    tkt_tag = f" • 🎫 {e['ticket_generado_codigo']}" if e.get("ticket_generado_codigo") else ""
    hdr_e = f"#{eid} • {e['fecha_ejecucion']} — [{e['tipo_inspeccion']}] {e['equipo']} • {orig_badge} • {_badge_resultado(e['resultado'])} • {_badge_integridad(e)}{tkt_tag}"
    with st.expander(hdr_e, expanded=False):
        d1, d2 = st.columns([2.2, 1.1])
        with d1:
            st.markdown(
                f"**Hoja:** {e['titulo_checklist']} &nbsp;|&nbsp; **Modo:** {orig_badge} &nbsp;|&nbsp; **Área:** {e['area']} "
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
            {
                "#": i + 1,
                "Punto": r.get("tarea", ""),
                "Origen": ORIGEN_PUNTO_LABELS.get(str(r.get("origen_punto") or "MANUAL"), "👤 Manual"),
                "Estado": r.get("estado", "OK"),
                "Medición / Contraste Técnico": r.get("nota") or "-",
            }
            for i, r in enumerate(e.get("respuestas") or [])
        ])
        if not df_p.empty:
            st.dataframe(df_p, use_container_width=True, hide_index=True)

        traz_e = e.get("trazabilidad_iot") or []
        if traz_e:
            chips_s = " &nbsp;•&nbsp; ".join(
                f"`{s.get('baliza_id')}` ({s.get('estado')} • trama #{s.get('trama_id') or '-'} • {s.get('antiguedad') or '-'})"
                for s in traz_e
            )
            st.caption(f"📡 **Sensores consultados:** {chips_s}")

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


def _render_editor_reglas_iot(
    items_lista: list[str],
    reglas_iniciales: list[dict] | None,
    key_prefix: str,
    db_module,
) -> list[dict]:
    """
    Editor visual por punto para vincular líneas del checklist a métricas en vivo de Energy & Control IoT.
    Permite elegir Modo (Manual / Automático IoT / Auditado IoT), Métrica y si hereda umbrales del perfil.
    """
    modos_keys = list(db_module.MODOS_PUNTO_CHECKLIST.keys())
    metricas_keys = list(db_module.METRICAS_IOT_CHECKLIST.keys())
    reglas_map = {int(r["idx"]): r for r in (reglas_iniciales or []) if isinstance(r, dict) and "idx" in r}

    reglas_out = []
    if not items_lista:
        st.caption("Escribe al menos un punto de verificación arriba para configurar reglas IoT.")
        return []

    st.caption(
        "Vincula cada punto a un sensor **Energy & Control** (Baliza Rev. 2.1, EC-Air, EC-Hydro, EC-Dose o EC-Diff). "
        "Si un punto queda en **👤 Manual**, siempre lo responderá el técnico en sitio. "
        "Si un sensor vinculado está **OFFLINE**, el portal exigirá verificación manual automáticamente."
    )
    for idx_i, tarea_txt in enumerate(items_lista):
        r_prev = reglas_map.get(idx_i, {})
        prev_modo = r_prev.get("modo", "manual")
        if prev_modo not in modos_keys:
            prev_modo = "manual"
        prev_met = r_prev.get("metrica", "")
        if prev_met not in metricas_keys:
            prev_met = ""
        prev_usar_p = bool(r_prev.get("usar_umbrales_perfil", True))
        prev_u = r_prev.get("umbrales_custom") or {}

        c_t, c_m, c_v = st.columns([2.0, 1.35, 1.95], vertical_alignment="center")
        resumen_t = (tarea_txt[:78] + "…") if len(tarea_txt) > 78 else tarea_txt
        c_t.markdown(f"<span style='font-size:12.5px; color:#0f172a;'><b>{idx_i + 1}.</b> {html.escape(resumen_t)}</span>", unsafe_allow_html=True)
        sel_modo = c_m.selectbox(
            "Modo",
            modos_keys,
            index=modos_keys.index(prev_modo),
            format_func=lambda k: db_module.MODOS_PUNTO_CHECKLIST[k],
            label_visibility="collapsed",
            key=f"{key_prefix}_modo_{idx_i}",
        )
        if sel_modo == "manual":
            c_v.caption("Evaluación 100% manual en sitio")
            sel_met = ""
            usar_p = True
            u_cust = {}
        else:
            sel_met = c_v.selectbox(
                "Métrica IoT",
                metricas_keys,
                index=metricas_keys.index(prev_met) if prev_met in metricas_keys else 0,
                format_func=lambda k: db_module.METRICAS_IOT_CHECKLIST[k],
                label_visibility="collapsed",
                key=f"{key_prefix}_met_{idx_i}",
            )
            u_cust = {}
            usar_p = True
            if sel_met:
                u1, u2, u3, u4, u5 = st.columns([1.45, 0.8, 0.8, 0.8, 0.8], vertical_alignment="center")
                usar_p = u1.checkbox(
                    "Usar umbrales del perfil",
                    value=prev_usar_p,
                    key=f"{key_prefix}_up_{idx_i}",
                    help="Hereda automáticamente los rangos de advertencia y alarma del perfil del equipo.",
                )
                if not usar_p:
                    v_min_ok = u2.text_input("Mín OK", value="" if prev_u.get("min_ok") is None else str(prev_u["min_ok"]), placeholder="opc.", key=f"{key_prefix}_minok_{idx_i}").strip()
                    v_max_ok = u3.text_input("Máx OK", value="" if prev_u.get("max_ok") is None else str(prev_u["max_ok"]), placeholder="opc.", key=f"{key_prefix}_maxok_{idx_i}").strip()
                    v_min_ob = u4.text_input("Mín Falla", value="" if prev_u.get("min_obs") is None else str(prev_u["min_obs"]), placeholder="opc.", key=f"{key_prefix}_minob_{idx_i}").strip()
                    v_max_ob = u5.text_input("Máx Falla", value="" if prev_u.get("max_obs") is None else str(prev_u["max_obs"]), placeholder="opc.", key=f"{key_prefix}_maxob_{idx_i}").strip()
                    for k_u, raw_u in (("min_ok", v_min_ok), ("max_ok", v_max_ok), ("min_obs", v_min_ob), ("max_obs", v_max_ob)):
                        if raw_u:
                            try:
                                u_cust[k_u] = float(raw_u.replace(",", "."))
                            except Exception:
                                pass

        if sel_modo != "manual" and sel_met:
            reglas_out.append({
                "idx": idx_i,
                "modo": sel_modo,
                "metrica": sel_met,
                "usar_umbrales_perfil": bool(usar_p),
                "umbrales_custom": u_cust,
            })
    return reglas_out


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

    hib_cfg_global = db_module.get_inspeccion_hibrida_config(cfg)
    hib_habilitada_global = bool(hib_cfg_global.get("habilitada", True))

    tabs_defs = []
    if ver_ejec:
        tabs_defs.append(("ejec", "📱 Realizar Inspección / Checklist (Tablet)"))
    if ver_ejec and hib_habilitada_global:
        tabs_defs.append(("auto_lote", "🤖 Rondas Autónomas (Lote)"))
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
                        # Herencia en 2 niveles: 1) Específica de este equipo -> 2) Reutilizable por Familia/Perfil -> 3) General motor
                        tpls_tipo_all = db_module.get_checklist_plantillas(tipo_inspeccion=sel_tipo)
                        if not tpls_tipo_all:
                            tpls_tipo_all = db_module.get_checklist_plantillas()
                        perf_eq = _inferir_perfil_equipo(eq_sel_obj, sel_area)
                        eq_nom_l = (eq_sel_obj.get("nombre") or "").strip().lower()
                        eq_cod_l = (eq_sel_obj.get("codigo") or "").strip().lower()
                        area_sel_l = (sel_area or "").strip().lower()
                        eq_uid = (eq_sel_obj.get("codigo") or eq_sel_obj["nombre"]).strip()

                        def _es_especifica_de_este_eq(t_obj: dict) -> bool:
                            te = (t_obj.get("equipo_asignado") or "").strip().lower()
                            tc = (t_obj.get("codigo_equipo_asignado") or "").strip().lower()
                            ta = (t_obj.get("area_asignada") or "").strip().lower()
                            if not te and not tc:
                                return False
                            if tc and eq_cod_l and tc == eq_cod_l:
                                return True
                            if te and eq_nom_l and te == eq_nom_l and (not ta or not area_sel_l or ta == area_sel_l):
                                return True
                            return False

                        def _es_generica_familia(t_obj: dict) -> bool:
                            return not (t_obj.get("equipo_asignado") or "").strip() and not (t_obj.get("codigo_equipo_asignado") or "").strip()

                        tpls_esp = [t for t in tpls_tipo_all if _es_especifica_de_este_eq(t)]
                        tpls_perf = [
                            t for t in tpls_tipo_all
                            if _es_generica_familia(t) and (t.get("clave_perfil") or "").strip().lower() == perf_eq
                        ]
                        tpls_gen = [
                            t for t in tpls_tipo_all
                            if _es_generica_familia(t) and (t.get("clave_perfil") or "").strip().lower() == "motor"
                        ]

                        tpls_compat = []
                        seen_ids = set()
                        for grp in (tpls_esp, tpls_perf, tpls_gen):
                            for tg in grp:
                                if tg["id"] not in seen_ids:
                                    tpls_compat.append(tg)
                                    seen_ids.add(tg["id"])
                        if not tpls_compat:
                            tpls_compat = list(tpls_tipo_all)

                        tc1, tc2 = st.columns([2.6, 1.1], vertical_alignment="bottom")
                        ver_otros_perfiles = tc2.checkbox(
                            "Ver todas las plantillas",
                            value=False,
                            help="Actívalo solo si necesitas usar una plantilla perteneciente a otro equipo o perfil.",
                            key=f"insp_all_tpls_{sel_tipo}_{eq_uid}",
                        )
                        tpls_mostrar = tpls_tipo_all if ver_otros_perfiles else tpls_compat

                        def _fmt_tpl_tablet(t_obj: dict) -> str:
                            if _es_especifica_de_este_eq(t_obj):
                                tag_a = "🎯 [Específica] "
                            elif not _es_generica_familia(t_obj):
                                tag_a = f"🎯 [{t_obj.get('codigo_equipo_asignado') or t_obj.get('equipo_asignado')}] "
                            else:
                                tag_a = "🧩 [Familia] "
                            return f"{tag_a}{t_obj['titulo']} ({len(t_obj['items'])} pts)"

                        # Priorizar primero la específica de este equipo, luego su perfil
                        idx_sug = next((i for i, t in enumerate(tpls_mostrar) if _es_especifica_de_este_eq(t)), None)
                        if idx_sug is None:
                            idx_sug = next((i for i, t in enumerate(tpls_mostrar) if _es_generica_familia(t) and (t.get("clave_perfil") or "").strip().lower() == perf_eq), 0)

                        tpl_titles = [_fmt_tpl_tablet(t) for t in tpls_mostrar]
                        sel_tpl_i = tc1.selectbox(
                            f"📄 Hoja de Inspección / Checklist * (Perfil: {perf_eq})",
                            range(len(tpls_mostrar)),
                            index=idx_sug,
                            format_func=lambda i: tpl_titles[i],
                            key=f"insp_sel_tpl_{sel_tipo}_{perf_eq}_{eq_uid}_{int(ver_otros_perfiles)}",
                        )
                        tpl_cur = tpls_mostrar[sel_tpl_i]
                        if _es_especifica_de_este_eq(tpl_cur):
                            st.caption("🎯 **Plantilla específica** asignada directamente a este equipo.")
                        elif _es_generica_familia(tpl_cur):
                            st.caption(f"🧩 **Plantilla reutilizable por familia/perfil** (`{tpl_cur['clave_perfil']}`).")
                        if tpl_cur.get("documento_ref"):
                            st.info(f"📎 **Documento / Instructivo de referencia:** {tpl_cur['documento_ref']}")

                        # Modo de ejecución: Híbrida Autónoma (IoT) vs. Manual Tradicional
                        hib_cfg = db_module.get_inspeccion_hibrida_config(cfg)
                        hib_habilitada_empresa = bool(hib_cfg.get("habilitada", True))
                        permitir_contraste = bool(hib_cfg.get("permitir_contraste_tecnico", True))
                        reglas_tpl_cur = tpl_cur.get("reglas_iot") or []

                        usar_hibrida_ahora = False
                        ev_hib = None
                        if hib_habilitada_empresa:
                            mh1, mh2 = st.columns([2.2, 1.1], vertical_alignment="center")
                            idx_mod_def = 0 if hib_cfg.get("modo_default_tablet", "hibrida") == "hibrida" else 1
                            sel_modo_insp = mh1.radio(
                                "Modo de Inspección para esta Hoja",
                                ["hibrida", "manual"],
                                index=idx_mod_def,
                                format_func=lambda k: "📡 Híbrida Autónoma (Sensores Energy & Control + Contraste Técnico)" if k == "hibrida" else "📝 Manual Tradicional (Sin sensores IoT)",
                                horizontal=True,
                                key=f"insp_modo_exec_{tpl_cur['id']}_{eq_uid}",
                            )
                            if sel_modo_insp == "hibrida":
                                usar_hibrida_ahora = True
                                if mh2.button("🔄 Actualizar lecturas IoT", use_container_width=True, key=f"btn_ref_iot_{tpl_cur['id']}_{eq_uid}"):
                                    st.rerun()

                        respuestas_form = []
                        n_fallas_live = 0
                        pendientes_offline_idx = []
                        discrepancias_sin_nota_idx = []
                        trazabilidad_iot_guardar = []
                        origen_exec_guardar = "Manual"

                        if usar_hibrida_ahora:
                            ev_hib = db_module.evaluar_checklist_hibrido_equipo(
                                sel_area, eq_sel_obj["nombre"], eq_sel_obj.get("codigo", ""), tpl_cur
                            )

                        # Si está en Híbrida pero el equipo no tiene sensores (o la plantilla no tiene reglas IoT), operar limpio en Manual
                        if usar_hibrida_ahora and ev_hib and ev_hib["tiene_sensores"] and len(reglas_tpl_cur) > 0:
                            trazabilidad_iot_guardar = ev_hib.get("trazabilidad_iot") or []
                            res_h = ev_hib["resumen"]
                            if res_h["auto_total"] > 0 or res_h["auditados"] > 0 or res_h["offline_fallback"] > 0:
                                origen_exec_guardar = "Híbrida IoT"

                            # Panel compacto de estado de sensores vinculados
                            with st.container(border=True):
                                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                                chips_hw = []
                                for s_e in ev_hib["sensores"]:
                                    ic_st = "🟢" if s_e["en_linea"] else "🔴"
                                    lbl_st = f"EN LÍNEA ({s_e['texto_edad']})" if s_e["en_linea"] else f"OFFLINE ({s_e['texto_edad']})"
                                    chips_hw.append(f"{ic_st} {s_e['icono']} **`{s_e['baliza_id']}`** — {lbl_st}")
                                st.markdown(
                                    f"**📡 Sensores Energy & Control en este equipo ({ev_hib['sensores_online']}/{ev_hib['sensores_total']} en línea):**  \n"
                                    + " &nbsp;|&nbsp; ".join(chips_hw)
                                )
                                st.caption(
                                    f"🤖 **{res_h['auto_total']}** automático(s) IoT "
                                    f"(🟢 {res_h['auto_ok']} • 🟡 {res_h['auto_obs']} • 🔴 {res_h['auto_falla']}) &nbsp;•&nbsp; "
                                    f"🔄 **{res_h['auditados']}** auditado(s) &nbsp;•&nbsp; "
                                    f"👤 **{res_h['manuales'] + res_h['sin_sensor']}** manual(es) &nbsp;•&nbsp; "
                                    f"🟠 **{res_h['offline_fallback']}** respaldo OFFLINE"
                                )
                                if res_h["offline_fallback"] > 0:
                                    st.warning(
                                        f"⚠️ **{res_h['offline_fallback']} punto(s) pasaron a Respaldo Manual Obligatorio** porque su sensor está OFFLINE o sin dato válido. "
                                        "El sistema nunca marca OK sin telemetría fresca."
                                    )
                                elif res_h["elegible_autonoma"]:
                                    st.success(
                                        "✅ **100% de los puntos evaluados en vivo por sensores.** "
                                        "Puedes sellarla en 1 clic como **Ronda Autónoma IoT**, o revisar abajo para añadir contraste visual/fotos con tu PIN."
                                    )
                                    as1, as2, as3 = st.columns([1.45, 1.0, 1.35], vertical_alignment="center")
                                    auto_tkt_1c = as1.checkbox(
                                        "🎫 Abrir Ticket Correctivo si hay falla",
                                        value=True,
                                        key=f"insp_1c_tkt_{tpl_cur['id']}_{eq_uid}",
                                    )
                                    auto_prio_1c = as2.selectbox(
                                        "Prioridad",
                                        db_module.PRIORIDADES_TICKET,
                                        index=1,
                                        disabled=not auto_tkt_1c,
                                        label_visibility="collapsed",
                                        key=f"insp_1c_prio_{tpl_cur['id']}_{eq_uid}",
                                    )
                                    if as3.button(
                                        "🤖 Sellar Ronda Autónoma IoT (1 Clic)",
                                        type="primary",
                                        use_container_width=True,
                                        key=f"btn_sellar_auto_1c_{tpl_cur['id']}_{eq_uid}",
                                    ):
                                        ok_1c, msg_1c, id_1c, _ = db_module.sellar_ronda_autonoma_equipo(
                                            area=sel_area,
                                            sala=eq_sel_obj.get("sala") or ("" if sel_sala == "Todas" else sel_sala),
                                            equipo=eq_sel_obj["nombre"],
                                            codigo_equipo=eq_sel_obj.get("codigo", ""),
                                            plantilla=tpl_cur,
                                            autorizado_por=(user or {}).get("name", "Usuario"),
                                            autorizado_usuario=(user or {}).get("username", ""),
                                            crear_ticket_si_falla=auto_tkt_1c,
                                            prioridad_ticket=auto_prio_1c,
                                        )
                                        if ok_1c:
                                            st.session_state["insp_last_pdf_id"] = id_1c
                                            st.session_state["insp_feedback_msg"] = f"🤖 {msg_1c}"
                                            st.rerun()
                                        else:
                                            st.error(msg_1c)

                            pts_eval = ev_hib["puntos"]
                            pts_en_sitio = [p for p in pts_eval if p["origen_punto"] != "AUTO_IOT"]
                            pts_auto_iot = [p for p in pts_eval if p["origen_punto"] == "AUTO_IOT"]
                            respuestas_by_idx = {}

                            # BLOQUE A: Puntos que requieren acción o confirmación del técnico en sitio
                            if pts_en_sitio:
                                with st.container(border=True):
                                    st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                                    st.markdown(f"**2A. Puntos de Verificación en Sitio ({len(pts_en_sitio)} — Manuales, Auditados y Respaldo Offline)**")
                                    for p_ev in pts_en_sitio:
                                        idx_p = p_ev["idx"]
                                        tarea = p_ev["tarea"]
                                        orig_p = p_ev["origen_punto"]

                                        pc1, pc2, pc3 = st.columns([2.35, 1.2, 1.45], vertical_alignment="center")
                                        if orig_p == "RESPALDO_OFFLINE":
                                            pc1.markdown(
                                                f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>  \n"
                                                f"<span style='font-size:11.8px; color:#b45309; font-weight:700;'>{html.escape(p_ev['aviso'])}</span>",
                                                unsafe_allow_html=True,
                                            )
                                            est_p = pc2.selectbox(
                                                "Estado",
                                                ESTADOS_PUNTO_OFFLINE,
                                                index=0,
                                                label_visibility="collapsed",
                                                key=f"insp_pt_st_off_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                            )
                                            nota_p = pc3.text_input(
                                                "Medición / Nota",
                                                placeholder="Lectura manual en sitio (sensor OFFLINE)...",
                                                label_visibility="collapsed",
                                                key=f"insp_pt_nt_off_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                            ).strip()
                                            if est_p == "— Verificar —":
                                                pendientes_offline_idx.append(idx_p + 1)
                                            elif est_p == "Falla":
                                                n_fallas_live += 1
                                            nota_final = f"[Respaldo OFFLINE {p_ev['baliza_id']}] {nota_p}".strip() if nota_p else f"[Respaldo OFFLINE {p_ev['baliza_id']}] Verificado en sitio"
                                            respuestas_by_idx[idx_p] = {
                                                "tarea": tarea,
                                                "estado": est_p,
                                                "nota": nota_final,
                                                "origen_punto": "RESPALDO_OFFLINE",
                                                "baliza_id": p_ev["baliza_id"],
                                                "trama_id": p_ev["trama_id"],
                                                "ts_lectura": p_ev["ts_lectura"],
                                            }
                                        elif orig_p == "AUDITADO_IOT":
                                            ic_au = "🟢" if p_ev["estado_iot"] == "OK" else ("🟡" if p_ev["estado_iot"] == "Observación" else "🔴")
                                            pc1.markdown(
                                                f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>  \n"
                                                f"<span style='font-size:11.8px; color:#0369a1; font-weight:600;'>🔄 En vivo ({ic_au} {html.escape(p_ev['estado_iot'])}): {html.escape(p_ev['resumen_sensor'])}</span>",
                                                unsafe_allow_html=True,
                                            )
                                            idx_def_au = ESTADOS_PUNTO.index(p_ev["estado_iot"]) if p_ev["estado_iot"] in ESTADOS_PUNTO else 0
                                            est_p = pc2.selectbox(
                                                "Estado",
                                                ESTADOS_PUNTO,
                                                index=idx_def_au,
                                                label_visibility="collapsed",
                                                key=f"insp_pt_st_au_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                            )
                                            if est_p == "Falla":
                                                n_fallas_live += 1
                                            nota_p = pc3.text_input(
                                                "Contraste / Nota",
                                                placeholder="Opcional: lectura local o hallazgo...",
                                                label_visibility="collapsed",
                                                key=f"insp_pt_nt_au_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                            ).strip()
                                            nota_final = (
                                                f"Sensor: {p_ev['valor_display']} [{p_ev['baliza_id']}] | Técnico: {nota_p}"
                                                if nota_p else
                                                f"Sensor: {p_ev['valor_display']} [{p_ev['baliza_id']}] (Auditado en sitio)"
                                            )
                                            respuestas_by_idx[idx_p] = {
                                                "tarea": tarea,
                                                "estado": est_p,
                                                "nota": nota_final,
                                                "origen_punto": "AUDITADO_IOT",
                                                "estado_sensor": p_ev["estado_iot"],
                                                "lectura_sensor": p_ev["resumen_sensor"],
                                                "observacion_tecnico": nota_p,
                                                "baliza_id": p_ev["baliza_id"],
                                                "trama_id": p_ev["trama_id"],
                                                "ts_lectura": p_ev["ts_lectura"],
                                            }
                                        else:
                                            sub_s = f"  \n<span style='font-size:11.5px; color:#64748b;'>{html.escape(p_ev['aviso'])}</span>" if p_ev.get("aviso") else ""
                                            pc1.markdown(
                                                f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>{sub_s}",
                                                unsafe_allow_html=True,
                                            )
                                            est_p = pc2.selectbox("Estado", ESTADOS_PUNTO, label_visibility="collapsed", key=f"insp_pt_st_{tpl_cur['id']}_{eq_uid}_{idx_p}")
                                            if est_p == "Falla":
                                                n_fallas_live += 1
                                            nota_p = pc3.text_input("Medición / Nota", placeholder="Ej. Sin fugas / Normal...", label_visibility="collapsed", key=f"insp_pt_nt_{tpl_cur['id']}_{eq_uid}_{idx_p}").strip()
                                            respuestas_by_idx[idx_p] = {
                                                "tarea": tarea,
                                                "estado": est_p,
                                                "nota": nota_p,
                                                "origen_punto": orig_p,
                                            }

                            # BLOQUE B: Puntos Pre-Evaluados Automáticamente por Energy & Control IoT (con contraste visual del técnico)
                            if pts_auto_iot:
                                with st.container(border=True):
                                    st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                                    st.markdown(f"**2B. Puntos Pre-Evaluados Automáticamente por Sensores IoT ({len(pts_auto_iot)})**")
                                    st.caption(
                                        "Lecturas tomadas en vivo del equipo. Si observas en sitio una diferencia entre el instrumento local "
                                        "y lo que reporta el sensor, puedes anotar tu **observación de contraste** (y ajustar el estado si aplica)."
                                    )
                                    for p_ev in pts_auto_iot:
                                        idx_p = p_ev["idx"]
                                        tarea = p_ev["tarea"]
                                        est_iot = p_ev["estado_iot"]
                                        bg_b, fg_b, ic_b = (
                                            ("#dcfce7", "#166534", "🟢") if est_iot == "OK" else (
                                                ("#fef3c7", "#92400e", "🟡") if est_iot == "Observación" else ("#fee2e2", "#991b1b", "🔴")
                                            )
                                        )
                                        ac1, ac2, ac3 = st.columns([2.15, 0.95, 1.9], vertical_alignment="center")
                                        ac1.markdown(
                                            f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>  \n"
                                            f"<span style='font-size:11.8px; color:#0369a1; font-weight:600;'>📡 {html.escape(p_ev['resumen_sensor'])}</span>",
                                            unsafe_allow_html=True,
                                        )
                                        ac2.markdown(
                                            f"<div style='background:{bg_b}; color:{fg_b}; padding:5px 8px; border-radius:8px; "
                                            f"text-align:center; font-weight:800; font-size:12px;'>{ic_b} {html.escape(est_iot)} (IoT)</div>",
                                            unsafe_allow_html=True,
                                        )
                                        obs_contraste = ac3.text_input(
                                            "Contraste visual / Observación",
                                            placeholder="Opcional: lectura local distinta al sensor...",
                                            label_visibility="collapsed",
                                            key=f"insp_iot_obs_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                        ).strip()

                                        est_final = est_iot
                                        orig_final = "AUTO_CON_OBS_TECNICO" if obs_contraste else "AUTO_IOT"

                                        if permitir_contraste:
                                            oc1, oc2 = st.columns([1.65, 1.35], vertical_alignment="center")
                                            chk_disc = oc1.checkbox(
                                                "⚠️ Reportar discrepancia y ajustar estado manualmente",
                                                value=False,
                                                key=f"insp_iot_ov_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                                help="Úsalo si tu lectura visual en sitio contradice el estado evaluado por el sensor (la lectura original del sensor se conserva en auditoría).",
                                            )
                                            if chk_disc:
                                                idx_ov_def = ESTADOS_PUNTO.index(est_iot) if est_iot in ESTADOS_PUNTO else 0
                                                est_final = oc2.selectbox(
                                                    "Estado real observado",
                                                    ESTADOS_PUNTO,
                                                    index=idx_ov_def,
                                                    label_visibility="collapsed",
                                                    key=f"insp_iot_ov_st_{tpl_cur['id']}_{eq_uid}_{idx_p}",
                                                )
                                                orig_final = "AUTO_CORREGIDO_TECNICO"
                                                if not obs_contraste:
                                                    discrepancias_sin_nota_idx.append(idx_p + 1)
                                                    st.caption("🔴 Escribe arriba el motivo o lectura local observada para documentar la discrepancia.")

                                        if est_final == "Falla":
                                            n_fallas_live += 1

                                        if orig_final == "AUTO_CORREGIDO_TECNICO":
                                            nota_fin = (
                                                f"Sensor ({est_iot}): {p_ev['valor_display']} [{p_ev['baliza_id']}] | "
                                                f"DISCREPANCIA TÉCNICO ({est_final}): {obs_contraste}"
                                            )
                                        elif obs_contraste:
                                            nota_fin = (
                                                f"Sensor: {p_ev['valor_display']} [{p_ev['baliza_id']}] | "
                                                f"Contraste técnico: {obs_contraste}"
                                            )
                                        else:
                                            nota_fin = f"Auto IoT: {p_ev['resumen_sensor']}"

                                        respuestas_by_idx[idx_p] = {
                                            "tarea": tarea,
                                            "estado": est_final,
                                            "nota": nota_fin,
                                            "origen_punto": orig_final,
                                            "estado_sensor": est_iot,
                                            "lectura_sensor": p_ev["resumen_sensor"],
                                            "observacion_tecnico": obs_contraste,
                                            "baliza_id": p_ev["baliza_id"],
                                            "trama_id": p_ev["trama_id"],
                                            "ts_lectura": p_ev["ts_lectura"],
                                        }

                            respuestas_form = [respuestas_by_idx[i] for i in range(len(pts_eval)) if i in respuestas_by_idx]

                        else:
                            if usar_hibrida_ahora and ev_hib and not ev_hib["tiene_sensores"]:
                                st.info("ℹ️ Este equipo no tiene sensores Energy & Control vinculados todavía — trabajando en **modo Manual tradicional**.")
                            elif usar_hibrida_ahora and len(reglas_tpl_cur) == 0:
                                st.caption("ℹ️ Esta plantilla no tiene reglas IoT configuradas (todos sus puntos son manuales). Puedes vincular sensores en **🛠️ Plantillas y Documentos**.")

                            # Lista de verificación manual tradicional (100% limpia para empresas sin sensores)
                            with st.container(border=True):
                                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                                st.markdown(f"**2. Puntos de Verificación — {tpl_cur['titulo']}**")
                                for idx_p, tarea in enumerate(tpl_cur.get("items") or []):
                                    pc1, pc2, pc3 = st.columns([2.4, 1.15, 1.35], vertical_alignment="center")
                                    pc1.markdown(f"<span style='font-size:13.5px; color:#0f172a;'><b>{idx_p + 1}.</b> {html.escape(tarea)}</span>", unsafe_allow_html=True)
                                    est_p = pc2.selectbox("Estado", ESTADOS_PUNTO, label_visibility="collapsed", key=f"insp_pt_st_{tpl_cur['id']}_{idx_p}")
                                    if est_p == "Falla":
                                        n_fallas_live += 1
                                    nota_p = pc3.text_input("Medición / Nota", placeholder="Ej. 6.5 bar / 54 °C / Fuga...", label_visibility="collapsed", key=f"insp_pt_nt_{tpl_cur['id']}_{idx_p}")
                                    respuestas_form.append({
                                        "tarea": tarea,
                                        "estado": est_p,
                                        "nota": nota_p.strip(),
                                        "origen_punto": "MANUAL",
                                    })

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
                            st.session_state["insp_up_excluded"] = []
                            st.session_state["insp_cam_ver"] = st.session_state.get("insp_cam_ver", 0) + 1
                            st.session_state["insp_up_ver"] = st.session_state.get("insp_up_ver", 0) + 1
                        if st.session_state.pop("insp_close_cam_req", False):
                            st.session_state["insp_cam_activa"] = False

                        cam_fotos_guardadas = list(st.session_state.get("insp_cam_fotos") or [])
                        up_excluded = set(st.session_state.get("insp_up_excluded") or [])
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
                                                "💾 Confirmar y apagar",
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
                                up_photos_raw = st.file_uploader(
                                    "Selecciona hasta 2 imágenes (JPG, PNG, WEBP)",
                                    type=["jpg", "jpeg", "png", "webp"],
                                    accept_multiple_files=True,
                                    key=f"insp_up_photos_{up_ver}",
                                )
                                up_photos = [
                                    u for u in (up_photos_raw or [])
                                    if f"{up_ver}:{u.name}:{getattr(u, 'size', len(u.getvalue()))}" not in up_excluded
                                ]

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
                            for upf in up_photos:
                                if len(preview_fotos) >= 2:
                                    break
                                raw_u = upf.getvalue()
                                preview_fotos.append({
                                    "origen": "galeria",
                                    "up_uid": f"{up_ver}:{upf.name}:{getattr(upf, 'size', len(raw_u))}",
                                    "bytes": raw_u,
                                    "caption": upf.name,
                                    "tag": "🖼️ Galería",
                                })

                            total_candidatas = len(cam_fotos_guardadas) + (1 if cam_photo is not None else 0) + len(up_photos)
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
                                        elif pv["origen"] == "cam_activa":
                                            if st.button("🗑️ Quitar foto", key=f"btn_rm_cam_act_{cam_ver}", use_container_width=True):
                                                st.session_state["insp_cam_ver"] = cam_ver + 1
                                                st.rerun()
                                        elif pv["origen"] == "galeria":
                                            if st.button("🗑️ Quitar foto", key=f"btn_rm_gal_{idx_pv}_{up_ver}", use_container_width=True):
                                                if len(up_photos) <= 1:
                                                    st.session_state["insp_up_excluded"] = []
                                                    st.session_state["insp_up_ver"] = up_ver + 1
                                                else:
                                                    up_excluded.add(pv["up_uid"])
                                                    st.session_state["insp_up_excluded"] = list(up_excluded)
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
                                if pendientes_offline_idx:
                                    st.error(
                                        f"⚠️ Debes verificar manualmente y seleccionar el estado en los puntos con sensor OFFLINE: "
                                        f"**#{', #'.join(str(x) for x in pendientes_offline_idx)}**."
                                    )
                                elif discrepancias_sin_nota_idx:
                                    st.error(
                                        f"⚠️ Marcaste discrepancia con el sensor en los puntos **#{', #'.join(str(x) for x in discrepancias_sin_nota_idx)}**. "
                                        "Escribe la lectura local observada o el motivo antes de subir la inspección."
                                    )
                                else:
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
                                            origen_ejecucion=origen_exec_guardar,
                                            trazabilidad_iot=trazabilidad_iot_guardar,
                                        )
                                        if ok_i:
                                            st.session_state["insp_reset_fotos_form"] = True
                                            st.session_state["insp_last_pdf_id"] = new_id
                                            st.session_state["insp_feedback_msg"] = f"✅ {msg_i}"
                                            st.rerun()
                                        else:
                                            st.error(msg_i)

    # =========================================================================
    # SUB-TAB 1B: 🤖 RONDAS DIARIAS AUTÓNOMAS POR LOTE (100 % SENSORIZADOS)
    # =========================================================================
    if "auto_lote" in tab_map:
        with tab_map["auto_lote"]:
            if not can_edit:
                st.warning("🔒 Solo el personal de **Mantenimiento** o **Administradores** puede ejecutar rondas autónomas por lote.")
            else:
                st.markdown(
                    "**🤖 Generación por Lote de Rondas Diarias Autónomas (Fase 2)**  \n"
                    "Evalúa en vivo todos los equipos con sensores **Energy & Control** vinculados y sella en un clic "
                    "las hojas diarias de aquellos equipos **100 % sensorizados y en línea** (0 puntos manuales, 0 puntos OFFLINE), "
                    "abriendo Tickets Correctivos automáticos únicamente si algún sensor detecta una **Falla**."
                )

                # Mostrar resultado inmediato del último lote sellado (con descarga individual y ZIP)
                lote_res_prev = st.session_state.get("insp_ultimo_lote_res")
                if lote_res_prev and lote_res_prev.get("generadas"):
                    gen_list = lote_res_prev["generadas"]
                    recs_zip = [
                        db_module.get_checklist_ejecucion_by_id(g["id"])
                        for g in gen_list
                        if g.get("id")
                    ]
                    recs_zip = [r for r in recs_zip if r]
                    with st.container(border=True):
                        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                        z1, z2 = st.columns([2.2, 1.15], vertical_alignment="center")
                        tkt_n_lote = sum(1 for g in gen_list if g.get("ticket_codigo"))
                        z1.success(
                            f"✅ **Último lote sellado ({lote_res_prev.get('fecha', '')}):** "
                            f"**{len(gen_list)}** Ronda(s) Diaria(s) Autónoma(s) archivadas y bloqueadas"
                            + (f" • 🎫 **{tkt_n_lote}** Ticket(s) Correctivo(s) abierto(s) por falla." if tkt_n_lote else " • Sin fallas críticas.")
                        )
                        if recs_zip:
                            z2.download_button(
                                f"📦 Descargar Lote PDFs ({len(recs_zip)})",
                                data=_build_lote_pdfs_zip(recs_zip, cfg=cfg),
                                file_name=f"Rondas_Autonomas_{lote_res_prev.get('fecha', date.today().strftime('%Y-%m-%d'))}.zip",
                                mime="application/zip",
                                type="primary",
                                use_container_width=True,
                                key=f"dl_zip_lote_{len(recs_zip)}_{recs_zip[0]['id']}",
                            )
                        for r_g in recs_zip:
                            gc1, gc2 = st.columns([2.5, 1.0], vertical_alignment="center")
                            tkt_g_s = f" • 🎫 `{r_g['ticket_generado_codigo']}`" if r_g.get("ticket_generado_codigo") else ""
                            gc1.markdown(
                                f"• **#{r_g['id']}** — **{r_g['equipo']}** ({r_g['area']}) • "
                                f"{_badge_resultado(r_g['resultado'])}{tkt_g_s}"
                            )
                            gc2.download_button(
                                "📥 PDF",
                                data=build_inspeccion_pdf(r_g, cfg=cfg),
                                file_name=f"Ronda_Autonoma_{r_g['id']}_{r_g['equipo'].replace(' ', '_')}.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                                key=f"dl_pdf_lote_it_{r_g['id']}",
                            )

                # Controles de evaluación y ejecución en lote
                with st.container(border=True):
                    st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                    lc1, lc2, lc3 = st.columns([1.4, 1.4, 1.0], vertical_alignment="bottom")
                    flt_area_lote = lc1.selectbox(
                        "Filtrar por Área",
                        ["Todas las áreas"] + base_areas,
                        key="lote_flt_area",
                    )
                    permitir_rep_hoy = lc2.toggle(
                        "Permitir nueva ronda en equipos ya sellados hoy",
                        value=False,
                        key="lote_rep_hoy",
                        help="Desactivado por defecto para evitar rondas duplicadas en el mismo día.",
                    )
                    if lc3.button("🔄 Re-evaluar Sensores", use_container_width=True, key="btn_lote_refresh"):
                        st.rerun()

                areas_eval_arg = base_areas if flt_area_lote == "Todas las áreas" else [flt_area_lote]
                ev_lote = db_module.evaluar_lote_rondas_diarias_autonomas(areas_filtro=areas_eval_arg)
                res_l = ev_lote["resumen"]
                eqs_lote = ev_lote["equipos"]

                # KPIs del lote
                mk1, mk2, mk3, mk4 = st.columns(4)
                mk1.metric("📡 Equipos Sensorizados", res_l["total_sensorizados"], ev_lote["fecha"])
                mk2.metric(
                    "✅ Elegibles 100 % Hoy",
                    res_l["elegibles_hoy"],
                    f"🔴 {res_l['elegibles_con_falla']} con falla" if res_l["elegibles_con_falla"] else "Listos para sellar",
                )
                mk3.metric("⏭️ Ya Sellados Hoy", res_l["ya_ejecutadas_hoy"], "Protección anti-duplicado")
                mk4.metric(
                    "👤 Híbridos / 🟠 Offline",
                    res_l["requieren_tecnico"] + res_l["con_sensor_offline"],
                    f"🟠 {res_l['con_sensor_offline']} offline • 👤 {res_l['requieren_tecnico']} en sitio",
                )

                if not eqs_lote:
                    st.info(
                        "No se encontraron equipos con sensores **Energy & Control** vinculados en el área seleccionada. "
                        "Vincula balizas o nodos (`EC-Air`, `EC-Hydro`, `EC-Dose`, `EC-Diff`) en **Monitoreo IoT** para habilitar el sellado autónomo."
                    )
                else:
                    EST_LOTE_BADGE = {
                        "ELEGIBLE": "✅ Elegible 100 % Autónoma",
                        "YA_EJECUTADA_HOY": "⏭️ Ya sellada hoy",
                        "SENSOR_OFFLINE": "🟠 Sensor OFFLINE (Manual)",
                        "REQUIERE_TECNICO": "👤 Requiere técnico (Híbrida)",
                        "SIN_REGLAS_IOT": "📝 Plantilla sin reglas IoT",
                        "SIN_PLANTILLA": "⚠️ Sin plantilla diaria",
                    }
                    rows_lote_df = []
                    for it_l in eqs_lote:
                        ev_i = it_l.get("evaluacion")
                        rh_i = ev_i["resumen"] if ev_i else {}
                        sens_s = f"{ev_i['sensores_online']}/{ev_i['sensores_total']}" if ev_i else "0/0"
                        pts_auto_s = (
                            f"{rh_i.get('auto_total', 0)}/{rh_i.get('total', 0)} "
                            f"(🟢{rh_i.get('auto_ok', 0)} 🟡{rh_i.get('auto_obs', 0)} 🔴{rh_i.get('auto_falla', 0)})"
                            if ev_i else "-"
                        )
                        pts_sitio_s = (
                            f"👤{rh_i.get('manuales', 0) + rh_i.get('auditados', 0) + rh_i.get('sin_sensor', 0)} • "
                            f"🟠{rh_i.get('offline_fallback', 0)}"
                            if ev_i else "-"
                        )
                        tpl_l = it_l.get("plantilla")
                        rows_lote_df.append({
                            "Estado Lote": EST_LOTE_BADGE.get(it_l["estado_lote"], it_l["estado_lote"]),
                            "Área": it_l["area"],
                            "Equipo": f"{it_l['equipo']} ({it_l['codigo_equipo']})" if it_l.get("codigo_equipo") else it_l["equipo"],
                            "Sensores": sens_s,
                            "Auto IoT": pts_auto_s,
                            "Sitio / Offline": pts_sitio_s,
                            "Resultado Previsto": _badge_resultado(it_l["resultado_previsto"]) if it_l["resultado_previsto"] != "-" else "-",
                            "Plantilla Diaria": tpl_l["titulo"] if tpl_l else "-",
                            "Detalle": it_l["motivo"],
                        })
                    st.dataframe(pd.DataFrame(rows_lote_df), use_container_width=True, hide_index=True)

                    # Candidatos seleccionables para ejecutar en lote
                    cands_ejec = [
                        it_l for it_l in eqs_lote
                        if it_l["elegible_100"] and (permitir_rep_hoy or not it_l["ya_ejecutada_hoy"])
                    ]

                    with st.container(border=True):
                        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                        if not cands_ejec:
                            st.info(
                                "ℹ️ Actualmente no hay equipos pendientes elegibles para sello **100 % Autónomo** en este filtro. "
                                "Los equipos marcados como **👤 Requiere técnico** o **🟠 Sensor OFFLINE** deben completarse en **📱 Realizar Inspección (Tablet)**."
                            )
                        else:
                            cand_map = {c["equipo_key"]: c for c in cands_ejec}
                            cand_keys = list(cand_map.keys())

                            def _fmt_cand_lote(ck: str) -> str:
                                cx = cand_map[ck]
                                rep_tag = " [Nueva ronda hoy]" if cx["ya_ejecutada_hoy"] else ""
                                return f"{cx['equipo']} ({cx['area']}) • {_badge_resultado(cx['resultado_previsto'])}{rep_tag}"

                            sel_keys_lote = st.multiselect(
                                f"Equipos 100 % Elegibles a Sellar ({len(cands_ejec)} disponible(s))",
                                cand_keys,
                                default=cand_keys,
                                format_func=_fmt_cand_lote,
                                key=f"lote_sel_eqs_{flt_area_lote}_{int(permitir_rep_hoy)}",
                            )
                            op1, op2 = st.columns([2.1, 1.0], vertical_alignment="center")
                            lote_crear_tkt = op1.checkbox(
                                "🎫 Abrir automáticamente Ticket Correctivo si algún punto autónomo resulta en FALLA",
                                value=True,
                                key="lote_auto_tkt_chk",
                            )
                            lote_prio_tkt = op2.selectbox(
                                "Prioridad Ticket",
                                db_module.PRIORIDADES_TICKET,
                                index=1,
                                disabled=not lote_crear_tkt,
                                key="lote_auto_tkt_prio",
                            )

                            n_sel_l = len(sel_keys_lote)
                            if st.button(
                                f"🤖 Generar y Sellar {n_sel_l} Ronda(s) Diaria(s) Autónoma(s)",
                                type="primary",
                                use_container_width=True,
                                disabled=(n_sel_l == 0),
                                key="btn_exec_lote_autonomo",
                            ):
                                res_exec_lote = db_module.generar_rondas_diarias_autonomas_lote(
                                    equipos_keys_seleccionados=sel_keys_lote,
                                    areas_filtro=areas_eval_arg,
                                    autorizado_por=(user or {}).get("name", "Admin"),
                                    autorizado_usuario=(user or {}).get("username", ""),
                                    crear_ticket_si_falla=lote_crear_tkt,
                                    prioridad_ticket=lote_prio_tkt,
                                    permitir_repetir_hoy=permitir_rep_hoy,
                                )
                                st.session_state["insp_ultimo_lote_res"] = res_exec_lote
                                if res_exec_lote["total_generadas"] > 0:
                                    tkt_msg = (
                                        f" Se abrieron {res_exec_lote['tickets_creados']} Ticket(s) Correctivo(s) automático(s)."
                                        if res_exec_lote["tickets_creados"] else ""
                                    )
                                    st.session_state["insp_feedback_msg"] = (
                                        f"🤖 Lote completado: {res_exec_lote['total_generadas']} Ronda(s) Diaria(s) Autónoma(s) sellada(s) y archivada(s).{tkt_msg}"
                                    )
                                else:
                                    st.session_state["insp_error_msg"] = (
                                        "⚠️ No se selló ninguna ronda (verifica que los sensores sigan EN LÍNEA al momento de la ejecución)."
                                    )
                                st.rerun()

                    with st.expander("💡 ¿Cómo habilitar un equipo para Rondas Diarias 100 % Autónomas?", expanded=False):
                        st.markdown(
                            "1. Vincula los sensores **Energy & Control** necesarios al equipo (Baliza Rev. 2.1 + nodos BLE `EC-Air`, `EC-Hydro`, `EC-Dose`, `EC-Diff`).  \n"
                            "2. En **🛠️ Plantillas y Documentos**, asigna o edita su plantilla de **Inspección Diaria** dejando todos sus puntos en modo **📡 Automático IoT** (ideal para chillers, sistemas de bombas de presión constante o AHUs de almacén donde la ronda física se realiza semanalmente).  \n"
                            "3. Si un equipo exige maniobras físicas diarias por normativa (ej. purga LWCO en calderas), conserva esos puntos como **👤 Manual** o **🔄 Auditado IoT**; el equipo permanecerá en modo **Híbrido IoT** y el técnico solo tardará 3–4 minutos en completarlo desde su tablet."
                        )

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

                hf1, hf2, hf3, hf4, hf5 = st.columns([0.95, 1.05, 0.95, 0.95, 1.25])
                flt_t = hf1.selectbox("Tipo", ["Todos"] + db_module.TIPOS_INSPECCION_CHECKLIST, key="ih_flt_t")
                flt_a = hf2.selectbox("Área", ["Todas"] + base_areas, key="ih_flt_a")
                flt_r = hf3.selectbox("Resultado", ["Todos", "Conforme", "Con observaciones", "Con fallas"], key="ih_flt_r")
                flt_m = hf4.selectbox("Modo", ["Todos", "🤖 Autónoma IoT", "📡 Híbrida IoT", "📝 Manual"], key="ih_flt_m")
                flt_q = hf5.text_input("Buscar equipo / técnico / ticket", placeholder="Ej. Caldera, TKT-012...", key="ih_flt_q").strip().lower()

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
                if flt_m != "Todos" and _badge_modo_ejecucion(e.get("origen_ejecucion") or "Manual") != flt_m:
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
                        "Modo": _badge_modo_ejecucion(e.get("origen_ejecucion") or "Manual"),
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

                hib_cfg_adm = db_module.get_inspeccion_hibrida_config(cfg)
                with st.expander("⚙️ Modo de Operación de Inspecciones (Híbrida Autónoma IoT vs. 100 % Manual)", expanded=False):
                    st.caption(
                        "Define cómo trabajará esta empresa en **📱 Realizar Inspección**: si tiene sensores **Energy & Control** instalados "
                        "(parcial o totalmente), activa el modo **Híbrido Autónomo** para prellenar puntos en vivo; "
                        "si la empresa prefiere operar sin sensores, selecciona **100 % Manual** para ocultar toda la capa IoT."
                    )
                    hm1, hm2 = st.columns([1.5, 1.5])
                    in_hib_on = hm1.toggle(
                        "📡 Habilitar Inspección Híbrida Autónoma con sensores IoT",
                        value=bool(hib_cfg_adm["habilitada"]),
                        key="cfg_hib_on",
                    )
                    in_hib_contraste = hm2.toggle(
                        "⚠️ Permitir al técnico reportar discrepancia / ajustar estado de un punto IoT",
                        value=bool(hib_cfg_adm["permitir_contraste_tecnico"]),
                        disabled=not in_hib_on,
                        key="cfg_hib_contraste",
                        help="Aunque el sensor esté en línea, el técnico puede anotar una observación de contraste y ajustar el estado si el manómetro local discrepa.",
                    )
                    in_hib_def = st.radio(
                        "Modo inicial al abrir la pestaña Tablet",
                        ["hibrida", "manual"],
                        index=0 if hib_cfg_adm["modo_default_tablet"] == "hibrida" else 1,
                        format_func=lambda k: "📡 Iniciar en Híbrida Autónoma (si el equipo tiene sensores)" if k == "hibrida" else "📝 Iniciar en Manual Tradicional (el técnico puede activar Híbrida cuando quiera)",
                        horizontal=True,
                        disabled=not in_hib_on,
                        key="cfg_hib_def",
                    )
                    if st.button("💾 Guardar Modo de Inspecciones de la Planta", type="primary", key="btn_sv_hib_cfg"):
                        ok_hc, msg_hc = db_module.save_inspeccion_hibrida_config(
                            habilitada=in_hib_on,
                            permitir_contraste_tecnico=in_hib_contraste,
                            modo_default_tablet=in_hib_def,
                        )
                        if ok_hc:
                            st.session_state["insp_feedback_msg"] = f"✅ {msg_hc}"
                            st.rerun()
                st.divider()

            # Precarga o limpieza del formulario de nueva plantilla ANTES de dibujar widgets
            if st.session_state.pop("ntpl_reset_form", False):
                st.session_state["ntpl_tit"] = ""
                st.session_state["ntpl_doc"] = ""
                st.session_state["ntpl_pts"] = ""
                st.session_state["ntpl_frec"] = "ALL"
                st.session_state["ntpl_alcance"] = "familia"
                st.session_state.pop("ntpl_dup_banner", None)
                st.session_state.pop("ntpl_dup_reglas", None)
                st.session_state["ntpl_open_create"] = False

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
                st.session_state["ntpl_dup_reglas"] = list(dup_payload.get("reglas_iot") or [])
                if (dup_payload.get("equipo_asignado") or "").strip():
                    st.session_state["ntpl_alcance"] = "equipo"
                    if dup_payload.get("area_asignada") in base_areas:
                        st.session_state["ntpl_area_eq"] = dup_payload["area_asignada"]
                else:
                    st.session_state["ntpl_alcance"] = "familia"
                st.session_state["ntpl_dup_banner"] = (
                    f"📋 Plantilla **{dup_payload.get('titulo', '')}** cargada aquí como copia. "
                    "Ajusta el alcance, título o puntos y pulsa Guardar."
                )
                st.session_state["ntpl_open_create"] = True

            perfiles = db_module.get_all_perfiles()
            p_keys = list(perfiles.keys())

            def _catalogo_equipos_de_area(area_nom: str) -> list[dict]:
                return list((cfg.get("equiposPorArea") or {}).get(area_nom, []))

            # -----------------------------------------------------------------
            # 1. CREAR NUEVA PLANTILLA (ARRIBA, COLAPSABLE PARA CERO SCROLL)
            # -----------------------------------------------------------------
            if is_admin:
                abrir_crear = bool(st.session_state.get("ntpl_open_create", False) or st.session_state.get("ntpl_dup_banner"))
                with st.expander("➕ Crear Nueva Hoja de Inspección / Checklist", expanded=abrir_crear):
                    if st.session_state.get("ntpl_dup_banner"):
                        st.info(st.session_state["ntpl_dup_banner"])
                    st.caption(
                        "💡 **Regla 80/20 recomendada:** usa **🧩 Por Familia / Perfil** para equipos repetitivos "
                        "(motores, bombas, compresores similares) y **🎯 Específica para un Equipo** solo para máquinas críticas o con SOP propio."
                    )
                    if st.session_state.get("ntpl_alcance") not in ("familia", "equipo"):
                        st.session_state["ntpl_alcance"] = "familia"
                    n_alcance = st.radio(
                        "Alcance de la Plantilla *",
                        ["familia", "equipo"],
                        format_func=lambda k: "🧩 Reutilizable por Familia / Perfil (aplica a todos los equipos de ese perfil)" if k == "familia" else "🎯 Específica para un Equipo concreto (vinculada por Área y Máquina)",
                        horizontal=True,
                        key="ntpl_alcance",
                    )

                    n_area_asig = ""
                    n_eq_asig = ""
                    n_cod_asig = ""
                    perf_sug_eq = None
                    if n_alcance == "equipo":
                        if not base_areas:
                            st.warning("No hay áreas/equipos registrados en el catálogo maestro.")
                        else:
                            if st.session_state.get("ntpl_area_eq") not in base_areas:
                                st.session_state["ntpl_area_eq"] = base_areas[0]
                            ea1, ea2 = st.columns([1.15, 1.85])
                            n_area_asig = ea1.selectbox("Área del Equipo *", base_areas, key="ntpl_area_eq")
                            eqs_cat_n = _catalogo_equipos_de_area(n_area_asig)
                            if not eqs_cat_n:
                                ea2.warning("Sin equipos registrados en esta área.")
                            else:
                                eq_lbls_n = [f"{e['nombre']} ({e['codigo']})" if e.get("codigo") else e["nombre"] for e in eqs_cat_n]
                                sel_eq_n_idx = ea2.selectbox(
                                    "Equipo / Máquina *",
                                    range(len(eqs_cat_n)),
                                    format_func=lambda i: eq_lbls_n[i],
                                    key=f"ntpl_eq_sel_{n_area_asig}",
                                )
                                eq_obj_n = eqs_cat_n[sel_eq_n_idx]
                                n_eq_asig = eq_obj_n["nombre"]
                                n_cod_asig = (eq_obj_n.get("codigo") or "").strip()
                                perf_sug_eq = _inferir_perfil_equipo(eq_obj_n, n_area_asig)
                                if perf_sug_eq in p_keys and st.session_state.get("ntpl_last_eq_bind") != f"{n_area_asig}|{n_eq_asig}":
                                    st.session_state["ntpl_perf"] = perf_sug_eq
                                    st.session_state["ntpl_last_eq_bind"] = f"{n_area_asig}|{n_eq_asig}"

                    if st.session_state.get("ntpl_perf") not in p_keys and p_keys:
                        st.session_state["ntpl_perf"] = p_keys[0]
                    if st.session_state.get("ntpl_frec") not in FRECUENCIAS_PM_OPTS:
                        st.session_state["ntpl_frec"] = "ALL"

                    c1, c2, c3 = st.columns([1.1, 1.15, 1.65])
                    n_tipo = c1.selectbox("Tipo de Inspección *", db_module.TIPOS_INSPECCION_CHECKLIST, key="ntpl_tipo")
                    n_perf = c2.selectbox(
                        "Perfil de Equipo *",
                        p_keys,
                        format_func=lambda k: f"{perfiles[k]['icono']} {perfiles[k]['nombre']}",
                        key="ntpl_perf",
                    )
                    ph_tit = f"Ej. {n_tipo} — {n_eq_asig}" if n_eq_asig else "Ej. Ronda Diaria — Chiller / Sala Limpia"
                    n_tit = c3.text_input("Título de la Hoja *", placeholder=ph_tit, key="ntpl_tit")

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

                    n_pts = st.text_area(
                        "Puntos de verificación (uno por línea) *",
                        height=150,
                        placeholder="Verificar presión...\nRevisar temperatura...\nComprobar ausencia de fugas...",
                        key="ntpl_pts",
                    )
                    lineas_n_live = [ln.strip() for ln in n_pts.splitlines() if ln.strip()]
                    n_reglas_iot = []
                    if db_module.get_inspeccion_hibrida_config(cfg).get("habilitada", True):
                        with st.expander(f"📡 Configurar Reglas de Automatización IoT por Punto (Opcional — {len(lineas_n_live)} punto(s))", expanded=False):
                            n_reglas_iot = _render_editor_reglas_iot(
                                lineas_n_live,
                                st.session_state.get("ntpl_dup_reglas") or [],
                                key_prefix="ntpl_iot",
                                db_module=db_module,
                            )
                    bc_sv, bc_cl = st.columns([2.2, 0.8])
                    if bc_sv.button("💾 Guardar Nueva Plantilla de Inspección", type="primary", use_container_width=True, key="btn_save_ntpl_insp"):
                        if n_alcance == "equipo" and not n_eq_asig:
                            st.error("Selecciona un Área y un Equipo del catálogo maestro para una plantilla específica.")
                        else:
                            lineas = [ln.strip() for ln in n_pts.splitlines() if ln.strip()]
                            ok_s, msg_s = db_module.save_checklist_plantilla(
                                n_perf,
                                n_tit,
                                lineas,
                                frecuencia=n_frec,
                                tipo_inspeccion=n_tipo,
                                documento_ref=n_doc,
                                area_asignada=n_area_asig if n_alcance == "equipo" else "",
                                equipo_asignado=n_eq_asig if n_alcance == "equipo" else "",
                                codigo_equipo_asignado=n_cod_asig if n_alcance == "equipo" else "",
                                reglas_iot=n_reglas_iot,
                            )
                            if ok_s:
                                st.session_state["ntpl_reset_form"] = True
                                st.session_state["insp_feedback_msg"] = f"✅ {msg_s}"
                                st.rerun()
                            else:
                                st.error(msg_s)
                    if bc_cl.button("🧹 Limpiar", use_container_width=True, key="btn_clear_ntpl_insp"):
                        st.session_state["ntpl_reset_form"] = True
                        st.rerun()

            # -----------------------------------------------------------------
            # 2. CATÁLOGO ORGANIZADO: FILTROS + TABLA COMPACTA + PANEL ÚNICO
            # -----------------------------------------------------------------
            tpls_all = db_module.get_checklist_plantillas()
            n_tot_tpl = len(tpls_all)
            n_esp_tpl = sum(1 for t in tpls_all if (t.get("equipo_asignado") or "").strip() or (t.get("codigo_equipo_asignado") or "").strip())
            n_fam_tpl = n_tot_tpl - n_esp_tpl

            st.markdown(f"**📚 Hojas de Inspección y Checklists Configurados ({n_tot_tpl})**")
            st.caption(
                f"🧩 **{n_fam_tpl}** reutilizables por Familia/Perfil &nbsp;•&nbsp; "
                f"🎯 **{n_esp_tpl}** específicas de Equipo &nbsp;•&nbsp; "
                "Usa los filtros o el buscador para localizar y editar cualquier hoja en segundos."
            )

            # Barra de filtros y búsqueda instantánea
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                fr1, fr2, fr3, fr4 = st.columns([1.05, 1.05, 1.15, 1.0])
                flt_tpl_tipo = fr1.selectbox("Tipo", ["Todos"] + db_module.TIPOS_INSPECCION_CHECKLIST, key="tpl_flt_tipo")
                flt_tpl_alc = fr2.selectbox("Alcance", ["Todos", "🎯 Equipo específico", "🧩 Familia / Perfil"], key="tpl_flt_alc")

                areas_en_tpls = sorted({(t.get("area_asignada") or "").strip() for t in tpls_all if (t.get("area_asignada") or "").strip()})
                areas_flt_opts = ["Todas"] + sorted(set(base_areas) | set(areas_en_tpls))
                flt_tpl_area = fr3.selectbox("Área asignada", areas_flt_opts, key="tpl_flt_area")

                perfs_en_tpls = sorted({(t.get("clave_perfil") or "").strip() for t in tpls_all if (t.get("clave_perfil") or "").strip()})
                flt_tpl_perf = fr4.selectbox(
                    "Perfil",
                    ["Todos"] + perfs_en_tpls,
                    format_func=lambda k: "Todos" if k == "Todos" else (f"{perfiles[k]['icono']} {perfiles[k]['nombre']}" if k in perfiles else k),
                    key="tpl_flt_perf",
                )

                fs1, fs2 = st.columns([1.05, 3.2])
                flt_tpl_frec = fs1.selectbox("Frecuencia", ["Todas", "ALL", "W", "M", "B", "T", "S", "A", "D", "C"], key="tpl_flt_frec")
                flt_tpl_q = fs2.text_input(
                    "🔎 Buscar plantilla (título, equipo, código, área, SOP o texto de un punto)",
                    placeholder="Ej. Caldera, TAB-01, SOP-MANT-014, presión...",
                    key="tpl_flt_q",
                ).strip().lower()

            tpls_filt = []
            for t in tpls_all:
                es_esp_t = bool((t.get("equipo_asignado") or "").strip() or (t.get("codigo_equipo_asignado") or "").strip())
                if flt_tpl_tipo != "Todos" and t.get("tipo_inspeccion") != flt_tpl_tipo:
                    continue
                if flt_tpl_alc == "🎯 Equipo específico" and not es_esp_t:
                    continue
                if flt_tpl_alc == "🧩 Familia / Perfil" and es_esp_t:
                    continue
                if flt_tpl_area != "Todas" and (t.get("area_asignada") or "").strip() != flt_tpl_area:
                    continue
                if flt_tpl_perf != "Todos" and (t.get("clave_perfil") or "").strip() != flt_tpl_perf:
                    continue
                frec_t = (t.get("frecuencia") or "ALL").strip().upper()
                if flt_tpl_frec != "Todas" and frec_t != flt_tpl_frec:
                    continue
                if flt_tpl_q:
                    blob_t = " ".join([
                        str(t.get("id", "")),
                        t.get("titulo", ""),
                        t.get("tipo_inspeccion", ""),
                        t.get("clave_perfil", ""),
                        t.get("area_asignada", ""),
                        t.get("equipo_asignado", ""),
                        t.get("codigo_equipo_asignado", ""),
                        t.get("documento_ref", ""),
                        " ".join(t.get("items") or []),
                    ]).lower()
                    if flt_tpl_q not in blob_t:
                        continue
                tpls_filt.append(t)

            if not tpls_filt:
                st.info("No se encontraron plantillas que coincidan con los filtros actuales. Ajusta los filtros o crea una nueva plantilla arriba.")
            else:
                # Tabla resumen compacta (escala cómodamente a 200+ plantillas sin scroll infinito)
                tabla_rows = []
                for t in tpls_filt:
                    es_esp_t = bool((t.get("equipo_asignado") or "").strip() or (t.get("codigo_equipo_asignado") or "").strip())
                    eq_disp = (
                        f"{t['equipo_asignado']} ({t['codigo_equipo_asignado']})"
                        if t.get("equipo_asignado") and t.get("codigo_equipo_asignado")
                        else (t.get("equipo_asignado") or t.get("codigo_equipo_asignado") or "Todos del perfil")
                    )
                    perf_k = t.get("clave_perfil", "")
                    perf_disp = f"{perfiles[perf_k]['icono']} {perf_k}" if perf_k in perfiles else perf_k
                    frec_t = (t.get("frecuencia") or "ALL").strip().upper()
                    tabla_rows.append({
                        "ID": f"#{t['id']}",
                        "Tipo": t["tipo_inspeccion"],
                        "Alcance": "🎯 Equipo" if es_esp_t else "🧩 Familia",
                        "Área": t.get("area_asignada") or "Todas",
                        "Equipo / Cód.": eq_disp,
                        "Perfil": perf_disp,
                        "Frec.": frec_t if t["tipo_inspeccion"] == "Preventivo" else ("D" if t["tipo_inspeccion"] == "Inspección Diaria" else "C"),
                        "Título de la Hoja": t["titulo"],
                        "SOP / Ref.": t.get("documento_ref") or "-",
                        "Puntos": len(t.get("items") or []),
                        "IoT": f"📡 {len(t.get('reglas_iot') or [])}" if (t.get("reglas_iot") or []) else "👤 Manual",
                    })

                df_tpls = pd.DataFrame(tabla_rows)
                tbl_h = min(380, max(145, 38 + len(df_tpls) * 35))
                st.caption(f"Mostrando **{len(tpls_filt)}** de **{n_tot_tpl}** plantillas configuradas:")
                st.dataframe(df_tpls, use_container_width=True, hide_index=True, height=tbl_h)

                # Panel Único de Detalle, Edición, Duplicación y Eliminación
                st.markdown("**🛠️ Panel de Inspección y Edición de Plantilla Seleccionada**")
                tpl_ids_filt = [t["id"] for t in tpls_filt]
                tpl_map_filt = {t["id"]: t for t in tpls_filt}

                def _fmt_sel_tpl(tid_x: int) -> str:
                    tx = tpl_map_filt[tid_x]
                    es_e = bool((tx.get("equipo_asignado") or "").strip() or (tx.get("codigo_equipo_asignado") or "").strip())
                    alc_s = f"🎯 {tx.get('codigo_equipo_asignado') or tx.get('equipo_asignado')}" if es_e else f"🧩 {tx['clave_perfil']}"
                    return f"#{tid_x} • [{tx['tipo_inspeccion']}] {tx['titulo']} — {alc_s} ({len(tx['items'])} pts)"

                # Mantener seleccionada la plantilla que se estaba editando si sigue en el filtro
                edit_tpl_id = st.session_state.get("insp_edit_tpl_id")
                if edit_tpl_id in tpl_ids_filt:
                    st.session_state["tpl_panel_sel_id"] = edit_tpl_id
                elif st.session_state.get("tpl_panel_sel_id") not in tpl_ids_filt:
                    st.session_state["tpl_panel_sel_id"] = tpl_ids_filt[0]

                sel_tid = st.selectbox(
                    "Seleccionar plantilla para ver, editar, duplicar o eliminar",
                    tpl_ids_filt,
                    format_func=_fmt_sel_tpl,
                    key="tpl_panel_sel_id",
                )
                t_cur = tpl_map_filt[sel_tid]
                frec_cur = (t_cur.get("frecuencia") or "ALL").strip().upper()
                es_esp_cur = bool((t_cur.get("equipo_asignado") or "").strip() or (t_cur.get("codigo_equipo_asignado") or "").strip())
                es_editando = bool(is_admin and edit_tpl_id == sel_tid)

                with st.container(border=True):
                    st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)

                    if es_editando:
                        st.info(
                            f"✏️ **Editando plantilla #{sel_tid}** — Conserva los puntos existentes, edita los que necesites "
                            "o agrega nuevas líneas al final. Las inspecciones ya firmadas en el pasado no se alteran."
                        )
                        ed_alc_def = "equipo" if es_esp_cur else "familia"
                        ed_alcance = st.radio(
                            "Alcance de la Plantilla *",
                            ["familia", "equipo"],
                            index=1 if ed_alc_def == "equipo" else 0,
                            format_func=lambda k: "🧩 Reutilizable por Familia / Perfil" if k == "familia" else "🎯 Específica para un Equipo concreto",
                            horizontal=True,
                            key=f"ed_tpl_alc_{sel_tid}",
                        )

                        ed_area_asig = ""
                        ed_eq_asig = ""
                        ed_cod_asig = ""
                        if ed_alcance == "equipo":
                            areas_ed_eq = list(base_areas)
                            if t_cur.get("area_asignada") and t_cur["area_asignada"] not in areas_ed_eq:
                                areas_ed_eq.append(t_cur["area_asignada"])
                            if not areas_ed_eq:
                                st.warning("No hay áreas registradas en el catálogo maestro.")
                            else:
                                idx_ar_ed = areas_ed_eq.index(t_cur["area_asignada"]) if t_cur.get("area_asignada") in areas_ed_eq else 0
                                ea1, ea2 = st.columns([1.15, 1.85])
                                ed_area_asig = ea1.selectbox("Área del Equipo *", areas_ed_eq, index=idx_ar_ed, key=f"ed_tpl_area_{sel_tid}")
                                eqs_cat_ed = list(_catalogo_equipos_de_area(ed_area_asig))
                                # Conservar el equipo actual si fue renombrado o ya no está en el catálogo
                                if t_cur.get("equipo_asignado") and ed_area_asig == t_cur.get("area_asignada"):
                                    if not any(e["nombre"] == t_cur["equipo_asignado"] for e in eqs_cat_ed):
                                        eqs_cat_ed.insert(0, {"nombre": t_cur["equipo_asignado"], "codigo": t_cur.get("codigo_equipo_asignado", ""), "perfil": t_cur.get("clave_perfil", "motor")})
                                if not eqs_cat_ed:
                                    ea2.warning("Sin equipos registrados en esta área.")
                                else:
                                    eq_lbls_ed = [f"{e['nombre']} ({e['codigo']})" if e.get("codigo") else e["nombre"] for e in eqs_cat_ed]
                                    idx_eq_ed = next(
                                        (
                                            i for i, e in enumerate(eqs_cat_ed)
                                            if (t_cur.get("codigo_equipo_asignado") and (e.get("codigo") or "").strip().lower() == t_cur["codigo_equipo_asignado"].lower())
                                            or (e.get("nombre") or "").strip().lower() == (t_cur.get("equipo_asignado") or "").lower()
                                        ),
                                        0,
                                    )
                                    sel_eq_ed_i = ea2.selectbox(
                                        "Equipo / Máquina *",
                                        range(len(eqs_cat_ed)),
                                        index=idx_eq_ed,
                                        format_func=lambda i: eq_lbls_ed[i],
                                        key=f"ed_tpl_eq_{sel_tid}_{ed_area_asig}",
                                    )
                                    ed_eq_asig = eqs_cat_ed[sel_eq_ed_i]["nombre"]
                                    ed_cod_asig = (eqs_cat_ed[sel_eq_ed_i].get("codigo") or "").strip()

                        tipos_opts_ed = list(db_module.TIPOS_INSPECCION_CHECKLIST)
                        idx_tipo_ed = tipos_opts_ed.index(t_cur["tipo_inspeccion"]) if t_cur["tipo_inspeccion"] in tipos_opts_ed else 0

                        p_keys_ed = list(p_keys)
                        if t_cur["clave_perfil"] and t_cur["clave_perfil"] not in p_keys_ed:
                            p_keys_ed.append(t_cur["clave_perfil"])
                        idx_perf_ed = p_keys_ed.index(t_cur["clave_perfil"]) if t_cur["clave_perfil"] in p_keys_ed else 0

                        ec1, ec2, ec3 = st.columns([1.1, 1.15, 1.65])
                        ed_tipo = ec1.selectbox("Tipo de Inspección *", tipos_opts_ed, index=idx_tipo_ed, key=f"ed_tpl_tipo_{sel_tid}")
                        ed_perf = ec2.selectbox(
                            "Perfil de Equipo *",
                            p_keys_ed,
                            index=idx_perf_ed,
                            format_func=lambda k: f"{perfiles[k]['icono']} {perfiles[k]['nombre']}" if k in perfiles else k,
                            key=f"ed_tpl_perf_{sel_tid}",
                        )
                        ed_tit = ec3.text_input("Título de la Hoja *", value=t_cur["titulo"], key=f"ed_tpl_tit_{sel_tid}")

                        if ed_tipo == "Preventivo":
                            idx_frec_ed = FRECUENCIAS_PM_OPTS.index(frec_cur) if frec_cur in FRECUENCIAS_PM_OPTS else 0
                            ef1, ef2 = st.columns([1.25, 2.55])
                            ed_frec = ef1.selectbox(
                                "Frecuencia Plan PM *",
                                FRECUENCIAS_PM_OPTS,
                                index=idx_frec_ed,
                                format_func=lambda k: FRECUENCIAS_PM_LABELS.get(k, k),
                                help="Permite que el Plan de Mantenimiento seleccione automáticamente esta plantilla según la frecuencia del equipo (W, M, B, T, S, A o ALL).",
                                key=f"ed_tpl_frec_{sel_tid}",
                            )
                            ed_doc = ef2.text_input(
                                "Documento / Instructivo de Referencia (URL o código SOP, opcional)",
                                value=t_cur.get("documento_ref", ""),
                                placeholder="Ej. SOP-MANT-014 / https://...",
                                key=f"ed_tpl_doc_{sel_tid}",
                            )
                        else:
                            ed_frec = "D" if ed_tipo == "Inspección Diaria" else "C"
                            ed_doc = st.text_input(
                                "Documento / Instructivo de Referencia (URL o código SOP, opcional)",
                                value=t_cur.get("documento_ref", ""),
                                placeholder="Ej. SOP-MANT-014 / https://...",
                                key=f"ed_tpl_doc_{sel_tid}",
                            )

                        pts_altura = max(160, min(420, (len(t_cur["items"]) + 3) * 28))
                        ed_pts = st.text_area(
                            "Puntos de verificación (uno por línea — edita existentes o añade nuevos) *",
                            value="\n".join(t_cur["items"]),
                            height=pts_altura,
                            key=f"ed_tpl_pts_{sel_tid}",
                        )
                        lineas_ed_live = [ln.strip() for ln in ed_pts.splitlines() if ln.strip()]
                        ed_reglas_iot = t_cur.get("reglas_iot") or []
                        if db_module.get_inspeccion_hibrida_config(cfg).get("habilitada", True):
                            n_iot_cur = len(ed_reglas_iot)
                            with st.expander(f"📡 Reglas de Automatización IoT por Punto ({n_iot_cur} vinculado(s))", expanded=(n_iot_cur > 0)):
                                ed_reglas_iot = _render_editor_reglas_iot(
                                    lineas_ed_live,
                                    t_cur.get("reglas_iot") or [],
                                    key_prefix=f"ed_iot_{sel_tid}",
                                    db_module=db_module,
                                )
                        eb1, eb2 = st.columns([1.6, 0.9])
                        if eb1.button("💾 Guardar Cambios de la Plantilla", type="primary", use_container_width=True, key=f"sv_tpl_insp_{sel_tid}"):
                            if ed_alcance == "equipo" and not ed_eq_asig:
                                st.error("Selecciona un Área y un Equipo para una plantilla específica.")
                            else:
                                lineas_ed = [ln.strip() for ln in ed_pts.splitlines() if ln.strip()]
                                ok_ed, msg_ed = db_module.save_checklist_plantilla(
                                    ed_perf,
                                    ed_tit,
                                    lineas_ed,
                                    frecuencia=ed_frec,
                                    plantilla_id=sel_tid,
                                    tipo_inspeccion=ed_tipo,
                                    documento_ref=ed_doc,
                                    area_asignada=ed_area_asig if ed_alcance == "equipo" else "",
                                    equipo_asignado=ed_eq_asig if ed_alcance == "equipo" else "",
                                    codigo_equipo_asignado=ed_cod_asig if ed_alcance == "equipo" else "",
                                    reglas_iot=ed_reglas_iot,
                                )
                                if ok_ed:
                                    st.session_state.pop("insp_edit_tpl_id", None)
                                    st.session_state["insp_feedback_msg"] = f"✅ {msg_ed} ({len(lineas_ed)} puntos)."
                                    st.rerun()
                                else:
                                    st.error(msg_ed)
                        if eb2.button("❌ Cancelar", use_container_width=True, key=f"cn_tpl_insp_{sel_tid}"):
                            st.session_state.pop("insp_edit_tpl_id", None)
                            st.rerun()
                    else:
                        # Vista limpia de la plantilla seleccionada
                        perf_lbl_v = (
                            f"{perfiles[t_cur['clave_perfil']]['icono']} {perfiles[t_cur['clave_perfil']]['nombre']} (`{t_cur['clave_perfil']}`)"
                            if t_cur["clave_perfil"] in perfiles else f"`{t_cur['clave_perfil']}`"
                        )
                        st.markdown(f"#### 📄 {t_cur['titulo']} &nbsp; `#{sel_tid}`")
                        meta_parts = [f"**Tipo:** {t_cur['tipo_inspeccion']}", f"**Perfil:** {perf_lbl_v}"]
                        if es_esp_cur:
                            cod_s = f" (`{t_cur['codigo_equipo_asignado']}`)" if t_cur.get("codigo_equipo_asignado") else ""
                            ar_s = f"{t_cur['area_asignada']} → " if t_cur.get("area_asignada") else ""
                            meta_parts.append(f"**Alcance:** 🎯 Equipo específico ({ar_s}**{t_cur['equipo_asignado']}**{cod_s})")
                        else:
                            meta_parts.append("**Alcance:** 🧩 Reutilizable por Familia / Perfil")
                        if t_cur.get("tipo_inspeccion") == "Preventivo":
                            meta_parts.append(f"**Frecuencia PM:** {FRECUENCIAS_PM_LABELS.get(frec_cur, frec_cur)}")
                        if t_cur.get("documento_ref"):
                            meta_parts.append(f"📎 **SOP / Ref.:** `{t_cur['documento_ref']}`")
                        st.markdown(" &nbsp;|&nbsp; ".join(meta_parts))

                        st.divider()
                        reglas_v_map = {int(r["idx"]): r for r in (t_cur.get("reglas_iot") or [])}
                        n_reg_v = len(reglas_v_map)
                        iot_hdr_t = f" — 📡 {n_reg_v} punto(s) con vínculo IoT" if n_reg_v else " — 👤 100% Manual"
                        st.markdown(f"**Puntos de Verificación ({len(t_cur['items'])}{iot_hdr_t}):**")
                        for idx_i, it_txt in enumerate(t_cur["items"], 1):
                            r_v = reglas_v_map.get(idx_i - 1)
                            if r_v and r_v.get("metrica"):
                                tag_r = "📡 Auto IoT" if r_v["modo"] == "auto_iot" else "🔄 Auditado IoT"
                                met_lbl = db_module.METRICAS_IOT_CHECKLIST.get(r_v["metrica"], r_v["metrica"])
                                st.markdown(f"{idx_i}. {it_txt} &nbsp; `{tag_r}: {met_lbl}`")
                            else:
                                st.markdown(f"{idx_i}. {it_txt}")

                        if is_admin:
                            st.divider()
                            ab1, ab2, ab3 = st.columns([1.2, 1.0, 1.15])
                            if ab1.button("✏️ Editar Plantilla", type="primary", use_container_width=True, key=f"ed_btn_tpl_insp_{sel_tid}"):
                                st.session_state["insp_edit_tpl_id"] = sel_tid
                                st.session_state.pop("insp_del_confirm_tpl_id", None)
                                st.rerun()
                            if ab2.button(
                                "📋 Duplicar",
                                use_container_width=True,
                                key=f"dup_btn_tpl_insp_{sel_tid}",
                                help="Copia todos los puntos al formulario superior '➕ Crear Nueva Hoja' sin tocar esta plantilla",
                            ):
                                st.session_state.pop("insp_edit_tpl_id", None)
                                st.session_state.pop("insp_del_confirm_tpl_id", None)
                                st.session_state["ntpl_dup_payload"] = t_cur
                                st.rerun()
                            if ab3.button("🗑️ Eliminar Plantilla", use_container_width=True, key=f"del_tpl_insp_{sel_tid}"):
                                st.session_state["insp_del_confirm_tpl_id"] = sel_tid
                                st.rerun()

                            if st.session_state.get("insp_del_confirm_tpl_id") == sel_tid:
                                st.warning(
                                    f"⚠️ ¿Confirmas que deseas eliminar la plantilla **#{sel_tid} — {t_cur['titulo']}**? "
                                    "(Las inspecciones ya firmadas en el historial no se borran)."
                                )
                                cd1, cd2 = st.columns(2)
                                if cd1.button("✅ Sí, eliminar definitivamente", type="primary", use_container_width=True, key=f"yes_del_tpl_{sel_tid}"):
                                    db_module.delete_checklist_plantilla(sel_tid)
                                    st.session_state.pop("insp_del_confirm_tpl_id", None)
                                    st.session_state.pop("insp_edit_tpl_id", None)
                                    st.session_state["insp_feedback_msg"] = f"🗑️ Plantilla '{t_cur['titulo']}' eliminada."
                                    st.rerun()
                                if cd2.button("❌ Cancelar", use_container_width=True, key=f"no_del_tpl_{sel_tid}"):
                                    st.session_state.pop("insp_del_confirm_tpl_id", None)
                                    st.rerun()
                        else:
                            st.caption("🔒 Solo los Administradores pueden crear, editar o eliminar plantillas de inspección.")
