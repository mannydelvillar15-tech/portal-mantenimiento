import calendar
from datetime import date, datetime
import io
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.utils import get_column_letter


def _yaxis_solicitudes_cfg(df):
    """Fija el eje Y iniciando siempre en 0 (evita valores negativos como -0.5 o -1 cuando no hay datos)."""
    cols = [c for c in ('Creadas', 'Resueltas', 'Pendientes') if c in df.columns]
    if df.empty or not cols:
        max_val = 0.0
    else:
        max_val = pd.to_numeric(df[cols].stack(), errors='coerce').max()
        max_val = 0.0 if pd.isna(max_val) else float(max_val)

    cfg = dict(
        showgrid=True,
        gridcolor='#e2e8f0',
        zeroline=True,
        zerolinecolor='#cbd5e1',
        zerolinewidth=1,
        rangemode='nonnegative',
        tickfont=dict(color='#475569', size=11)
    )
    if max_val <= 0:
        cfg['range'] = [0, 5]
        cfg['dtick'] = 1
    elif max_val <= 10:
        cfg['range'] = [0, round(max_val * 1.22, 2)]
        cfg['dtick'] = 1
    else:
        cfg['range'] = [0, round(max_val * 1.15, 2)]
    return cfg


def _etiqueta_area_eje(nombre):
    """Acorta nombres largos de área para el eje X evitando solapes (el nombre completo se ve en el hover)."""
    s = str(nombre or "").strip()
    aliases = {
        "Servicios Industriales": "Serv. Ind.",
        "Lab. Fisicoquímico": "Lab. FQ",
        "Soporte Producción": "Sop. Prod.",
        "Desarrollo Galénico": "D. Galénico",
        "Control de Calidad": "Calidad",
        "Mantenimiento": "Mant.",
        "Microbiología": "Microbiol.",
    }
    if s in aliases:
        return aliases[s]
    if len(s) > 13:
        return s[:12].rstrip() + "…"
    return s


def plot_solicitudes_mensuales(df_mensual, anio):
    y_cfg = _yaxis_solicitudes_cfg(df_mensual)
    y_cfg['automargin'] = False

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name='Creadas', x=df_mensual['Mes'], y=df_mensual['Creadas'],
        marker=dict(color='#0284c7', line=dict(color='#0369a1', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_mensual['Creadas']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#0f294a', size=10.5)
    ))
    fig.add_trace(go.Bar(
        name='Resueltas', x=df_mensual['Mes'], y=df_mensual['Resueltas'],
        marker=dict(color='#10b981', line=dict(color='#059669', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_mensual['Resueltas']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#065f46', size=10.5)
    ))
    fig.add_trace(go.Bar(
        name='Pendientes', x=df_mensual['Mes'], y=df_mensual['Pendientes'],
        marker=dict(color='#ef4444', line=dict(color='#dc2626', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_mensual['Pendientes']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#991b1b', size=10.5)
    ))
    fig.update_layout(
        title=dict(
            text=f"<b>Tendencia Mensual ({anio})</b>",
            x=0.0, xanchor='left',
            y=0.97, yanchor='top',
            font=dict(color='#0f294a', size=15)
        ),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        barmode='group',
        bargap=0.24,
        bargroupgap=0.08,
        barcornerradius=6,
        height=410,
        margin=dict(l=34, r=14, t=90, b=48),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor='#0284c7',
            linewidth=1.5,
            automargin=False,
            tickprefix='<b>',
            ticksuffix='</b>',
            tickfont=dict(color='#0f294a', size=11)
        ),
        yaxis=y_cfg,
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.03,
            xanchor="center", x=0.5,
            font=dict(color='#0f294a', size=11.5),
            bgcolor='rgba(0,0,0,0)'
        )
    )
    return fig


def plot_solicitudes_area(df_area, titulo_periodo):
    y_cfg = _yaxis_solicitudes_cfg(df_area)
    y_cfg['automargin'] = False

    etiquetas_x = [_etiqueta_area_eje(a) for a in df_area['Área']]
    nombres_full = df_area['Área'].tolist()

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name='Creadas', x=etiquetas_x, y=df_area['Creadas'],
        customdata=nombres_full,
        hovertemplate='<b>%{customdata}</b><br>Creadas: %{y}<extra></extra>',
        marker=dict(color='#0284c7', line=dict(color='#0369a1', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_area['Creadas']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#0f294a', size=10.5)
    ))
    fig.add_trace(go.Bar(
        name='Resueltas', x=etiquetas_x, y=df_area['Resueltas'],
        customdata=nombres_full,
        hovertemplate='<b>%{customdata}</b><br>Resueltas: %{y}<extra></extra>',
        marker=dict(color='#10b981', line=dict(color='#059669', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_area['Resueltas']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#065f46', size=10.5)
    ))
    fig.add_trace(go.Bar(
        name='Pendientes', x=etiquetas_x, y=df_area['Pendientes'],
        customdata=nombres_full,
        hovertemplate='<b>%{customdata}</b><br>Pendientes: %{y}<extra></extra>',
        marker=dict(color='#ef4444', line=dict(color='#dc2626', width=0.8)),
        text=[f"<b>{v}</b>" if v > 0 else "" for v in df_area['Pendientes']],
        textposition='outside', cliponaxis=False,
        textfont=dict(color='#991b1b', size=10.5)
    ))
    fig.update_layout(
        title=dict(
            text=f"<b>Distribución por Áreas ({titulo_periodo})</b>",
            x=0.0, xanchor='left',
            y=0.97, yanchor='top',
            font=dict(color='#0f294a', size=15)
        ),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        barmode='group',
        bargap=0.22,
        bargroupgap=0.08,
        barcornerradius=6,
        height=410,
        margin=dict(l=34, r=14, t=90, b=88),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor='#0284c7',
            linewidth=1.5,
            automargin=False,
            tickangle=-40,
            tickprefix='<b>',
            ticksuffix='</b>',
            tickfont=dict(color='#0f294a', size=10)
        ),
        yaxis=y_cfg,
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.03,
            xanchor="center", x=0.5,
            font=dict(color='#0f294a', size=11.5),
            bgcolor='rgba(0,0,0,0)'
        )
    )
    return fig


def plot_donut_mantenimiento(prev_pct, corr_pct, mej_pct=0):
    has_data = (prev_pct + corr_pct + mej_pct) > 0
    fig = go.Figure(data=[go.Pie(
        labels=['Preventivos Realizados', 'Correctivos Realizados', 'Mejoras de Proceso'],
        values=[prev_pct, corr_pct, mej_pct] if has_data else [1, 0, 0],
        hole=0.66,
        marker=dict(
            colors=['#0284c7', '#f97316', '#10b981'] if has_data else ['#cbd5e1', '#e2e8f0', '#f1f5f9'],
            line=dict(color='#f8fafc', width=2.5)
        ),
        textinfo='none',
        hovertemplate='<b>%{label}</b><br>%{value}%<extra></extra>'
    )])
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        showlegend=True,
        height=310,
        margin=dict(l=12, r=12, t=12, b=54),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.04,
            xanchor="center",
            x=0.5,
            font=dict(color='#0f294a', size=11.5),
            bgcolor='rgba(0,0,0,0)'
        ),
        annotations=[dict(
            text=(
                f"<b style='color:#0f294a; font-size:14px;'>{prev_pct}%</b> <span style='color:#0284c7;'>Prev</span><br>"
                f"<b style='color:#0f294a; font-size:14px;'>{corr_pct}%</b> <span style='color:#ea580c;'>Corr</span><br>"
                f"<b style='color:#0f294a; font-size:14px;'>{mej_pct}%</b> <span style='color:#059669;'>Mejora</span>"
            ),
            x=0.5, y=0.5,
            font=dict(size=13, color='#0f294a'),
            showarrow=False
        )]
    )
    return fig


def plot_ots_abiertas_por_tecnico(df_ots, titulo="📌 OTs sin Cerrar por Técnico"):
    """Gráfica de barras horizontales apiladas: Tickets Abiertos + PMs Pendientes por Técnico."""
    if df_ots is None or df_ots.empty:
        return None
    df_p = df_ots.sort_values(["Total Sin Cerrar", "Tickets Abiertos"], ascending=[True, True]).tail(12)
    n_rows = len(df_p)
    bar_w = 0.42 if n_rows <= 2 else (0.55 if n_rows <= 4 else 0.66)

    # Etiquetas limpias sin duplicar (solo muestra desglose si hay ambos tipos)
    txt_tot = []
    for t_ab, pm_p, tot in zip(df_p["Tickets Abiertos"], df_p["PMs Pendientes"], df_p["Total Sin Cerrar"]):
        if tot == 0:
            txt_tot.append("  <span style='color:#94a3b8;'>0</span>")
        elif t_ab > 0 and pm_p > 0:
            txt_tot.append(f"  <b>{tot}</b> <span style='color:#64748b;'>({t_ab} OT + {pm_p} PM)</span>")
        elif t_ab > 0:
            txt_tot.append(f"  <b>{tot}</b> <span style='color:#64748b;'>(OT)</span>")
        else:
            txt_tot.append(f"  <b>{tot}</b> <span style='color:#64748b;'>(PM)</span>")

    fig = go.Figure()
    fig.add_trace(go.Bar(
        name="Tickets Abiertos",
        y=df_p["Técnico"],
        x=df_p["Tickets Abiertos"],
        orientation="h",
        width=bar_w,
        marker=dict(color="#ef4444", line=dict(color="#dc2626", width=0.8)),
        hovertemplate="<b>%{y}</b><br>Tickets Abiertos: %{x}<extra></extra>",
    ))
    fig.add_trace(go.Bar(
        name="PMs Pendientes",
        y=df_p["Técnico"],
        x=df_p["PMs Pendientes"],
        orientation="h",
        width=bar_w,
        marker=dict(color="#f59e0b", line=dict(color="#d97706", width=0.8)),
        hovertemplate="<b>%{y}</b><br>PMs Pendientes: %{x}<extra></extra>",
    ))
    fig.add_trace(go.Scatter(
        x=df_p["Total Sin Cerrar"],
        y=df_p["Técnico"],
        mode="text",
        text=txt_tot,
        textposition="middle right",
        textfont=dict(color="#0f294a", size=11.5),
        cliponaxis=False,
        showlegend=False,
        hoverinfo="skip",
    ))
    max_x = max(1, int(df_p["Total Sin Cerrar"].max()))
    fig.update_layout(
        title=dict(text=f"<b>{titulo}</b>", font=dict(color="#0f294a", size=14.5)),
        barmode="stack",
        barcornerradius=7,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f8fafc",
        height=max(270, min(460, 120 + n_rows * 36)),
        margin=dict(l=20, r=95, t=56, b=36),
        xaxis=dict(
            range=[0, max_x * 1.28 + 0.3],
            dtick=1 if max_x <= 10 else None,
            title=dict(text="<b>Cantidad de OTs / PMs sin cerrar</b>", font=dict(color="#0f294a", size=11)),
            showgrid=True,
            gridcolor="#e2e8f0",
            zeroline=True,
            zerolinecolor="#cbd5e1",
        ),
        yaxis=dict(title="", tickfont=dict(color="#0f294a", size=11.5)),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1,
            font=dict(color="#0f294a", size=11)
        ),
    )
    return fig


def plot_pmp_global(df_pmp, anio):
    colors = [
        '#e2e8f0' if prog == 0 else ('#10b981' if pct >= 90 else ('#f59e0b' if pct >= 70 else '#ef4444'))
        for prog, pct in zip(df_pmp['Prev. Prog.'], df_pmp['Cumplimiento (%)'])
    ]
    text_labels = [
        'N/A' if prog == 0 else f"{pct}%"
        for prog, pct in zip(df_pmp['Prev. Prog.'], df_pmp['Cumplimiento (%)'])
    ]
    fig = go.Figure(data=[go.Bar(
        x=df_pmp['Mes'],
        y=df_pmp['Cumplimiento (%)'],
        marker=dict(color=colors, line=dict(color='rgba(15,41,74,0.18)', width=0.8)),
        text=[f"<b>{t}</b>" if t != 'N/A' else t for t in text_labels],
        textposition='outside',
        cliponaxis=False,
        textfont=dict(color='#0f294a', size=11),
        hovertext=[f"Realizado: {r} / {p}" for r, p in zip(df_pmp['Prev. Real.'], df_pmp['Prev. Prog.'])]
    )])
    fig.update_layout(
        title=dict(text=f"<b>Tendencia Global de Cumplimiento PMP ({anio})</b>", font=dict(color='#0f294a', size=15)),
        barcornerradius=7,
        bargap=0.28,
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        yaxis=dict(
            range=[0, 120],
            title=dict(text="<b>% Cumplimiento</b>", font=dict(color='#0f294a', size=11.5)),
            showgrid=True,
            gridcolor='#e2e8f0',
            zeroline=False,
            tickfont=dict(color='#475569', size=11)
        ),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor='#0284c7',
            linewidth=1.5,
            tickprefix='<b>',
            ticksuffix='</b>',
            tickfont=dict(color='#0f294a', size=11.5)
        ),
        height=380,
        margin=dict(l=28, r=20, t=58, b=36)
    )
    return fig


def plot_pmp_lineas_areas(df_lineas, anio):
    df_plot = df_lineas.copy()
    area_cols = [c for c in df_plot.columns if c != 'Mes']
    for col in area_cols:
        df_plot[col] = pd.to_numeric(df_plot[col], errors='coerce')

    fig = px.line(
        df_plot,
        x='Mes',
        y=area_cols,
        markers=True,
        title=f"<b>Evolución de Cumplimiento por Área ({anio})</b>"
    )
    fig.update_layout(
        title=dict(font=dict(color='#0f294a', size=15)),
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        yaxis=dict(
            range=[0, 108],
            title=dict(text="<b>% Cumplimiento</b>", font=dict(color='#0f294a', size=11.5)),
            showgrid=True,
            gridcolor='#e2e8f0',
            zeroline=False,
            tickfont=dict(color='#475569', size=11)
        ),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor='#0284c7',
            linewidth=1.5,
            title=dict(text="<b>Mes</b>", font=dict(color='#0f294a', size=12)),
            tickprefix='<b>',
            ticksuffix='</b>',
            tickfont=dict(color='#0f294a', size=11.5)
        ),
        height=420,
        margin=dict(l=28, r=20, t=54, b=44),
        legend=dict(
            title=dict(text="<b>Áreas</b> (clic para ocultar/mostrar)", font=dict(color='#0f294a', size=11)),
            font=dict(color='#334155', size=11)
        )
    )
    return fig


def build_excel_buffer(headers, rows, sheet_name="Reporte", chart_type=None, chart_title=""):
    """Genera un archivo .xlsx estilizado en memoria, con gráfico nativo opcional."""
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name[:31]

    header_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )

    ws.append(headers)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    for r_idx, row_data in enumerate(rows, start=2):
        ws.append(row_data)
        for cell in ws[r_idx]:
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="left", vertical="center")

    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 55)

    if chart_type and len(rows) > 0:
        chart = BarChart() if chart_type == "bar" else LineChart()
        chart.title = chart_title
        chart.style = 10
        chart.width = 18
        chart.height = 10

        data_ref = Reference(ws, min_col=2, min_row=1, max_col=len(headers), max_row=len(rows) + 1)
        cats_ref = Reference(ws, min_col=1, min_row=2, max_row=len(rows) + 1)
        chart.add_data(data_ref, titles_from_data=True)
        chart.set_categories(cats_ref)
        ws.add_chart(chart, f"{chr(65 + len(headers) + 1)}2")

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ==============================================================================
# GRÁFICAS DE TELEMETRÍA CLARO INDUSTRIAL — BALIZA UNIVERSAL REV. 2.1
# ==============================================================================

def _escalar_serie_4_20(series_ma, min_val, max_val):
    vals = []
    for ma in series_ma:
        try:
            m = float(ma)
            if m < 3.5:
                vals.append(None)
            else:
                frac = max(0.0, min(1.0, (m - 4.0) / 16.0))
                vals.append(round(min_val + frac * (max_val - min_val), 2))
        except Exception:
            vals.append(None)
    return vals


def plot_corrientes_vivo_scada(df_tel):
    """Gráfica Claro Industrial spline de Corrientes Trifásicas en Vivo (L1, L2, L3) — Baliza Rev. 2.1."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_tel['timestamp'], y=df_tel['i_l1'],
        mode='lines+markers', name='Fase L1 (A)',
        line=dict(color='#0284c7', width=2.4, shape='spline', smoothing=1.1),
        marker=dict(size=6, color='#0284c7', line=dict(width=1.2, color='#ffffff'))
    ))
    fig.add_trace(go.Scatter(
        x=df_tel['timestamp'], y=df_tel['i_l2'],
        mode='lines+markers', name='Fase L2 (A)',
        line=dict(color='#059669', width=2.4, shape='spline', smoothing=1.1),
        marker=dict(size=6, color='#059669', line=dict(width=1.2, color='#ffffff'))
    ))
    fig.add_trace(go.Scatter(
        x=df_tel['timestamp'], y=df_tel['i_l3'],
        mode='lines+markers', name='Fase L3 (A)',
        line=dict(color='#d97706', width=2.4, shape='spline', smoothing=1.1),
        marker=dict(size=6, color='#d97706', line=dict(width=1.2, color='#ffffff'))
    ))
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        height=310,
        margin=dict(l=52, r=24, t=42, b=36),
        font=dict(family="JetBrains Mono, Consolas, monospace", size=11, color='#0f294a'),
        xaxis=dict(
            showgrid=True,
            gridcolor='#e2e8f0',
            showline=True,
            linecolor='#0284c7',
            linewidth=1.2,
            zeroline=False,
            tickfont=dict(color='#0f294a', size=10.5),
            nticks=7
        ),
        yaxis=dict(
            title=dict(text="<b>Amperios (A)</b>", font=dict(color='#0f294a', size=11)),
            showgrid=True,
            gridcolor='#e2e8f0',
            zeroline=False,
            tickfont=dict(color='#475569', size=10.5)
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.04,
            xanchor="center", x=0.5,
            font=dict(color='#0f294a', size=11.5),
            bgcolor='rgba(255,255,255,0)'
        ),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#cbd5e1", font=dict(color="#0f172a"))
    )
    return fig


def plot_proceso_vs_vibracion_scada(df_tel, perfil_cfg):
    """Gráfica Claro Industrial doble eje: Variable Crítica AI1 (área azul cian) vs. Vibración RMS (línea carmesí discontinua)."""
    ai1_cfg = perfil_cfg["ai"]["ai1"]
    y_ai1 = _escalar_serie_4_20(df_tel.get("ai1_ma", [4.0] * len(df_tel)), ai1_cfg["min"], ai1_cfg["max"])
    label_ai1 = f"{ai1_cfg['label']} ({ai1_cfg['unit']})"

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=df_tel['timestamp'], y=y_ai1,
        mode='lines+markers', name=label_ai1,
        line=dict(color='#0284c7', width=2.4, shape='spline', smoothing=0.8),
        marker=dict(size=6, color='#0284c7', line=dict(width=1.2, color='#ffffff')),
        fill='tozeroy',
        fillcolor='rgba(2, 132, 199, 0.11)',
        yaxis='y'
    ))
    fig.add_trace(go.Scatter(
        x=df_tel['timestamp'], y=df_tel['vibracion_rms'],
        mode='lines+markers', name='Vibración RMS (mm/s)',
        line=dict(color='#e11d48', width=2.2, dash='dash', shape='spline', smoothing=0.6),
        marker=dict(size=5.5, color='#e11d48', line=dict(width=1.2, color='#ffffff')),
        yaxis='y2'
    ))
    fig.update_layout(
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='#f8fafc',
        height=310,
        margin=dict(l=52, r=52, t=42, b=36),
        font=dict(family="JetBrains Mono, Consolas, monospace", size=11, color='#0f294a'),
        xaxis=dict(
            showgrid=True,
            gridcolor='#e2e8f0',
            showline=True,
            linecolor='#0284c7',
            linewidth=1.2,
            zeroline=False,
            tickfont=dict(color='#0f294a', size=10.5),
            nticks=7
        ),
        yaxis=dict(
            title=dict(text=f"<b>{label_ai1}</b>", font=dict(color='#0284c7', size=11)),
            range=[ai1_cfg["min"], ai1_cfg["max"]],
            showgrid=True,
            gridcolor='#e2e8f0',
            zeroline=False,
            tickfont=dict(color='#0284c7', size=10.5)
        ),
        yaxis2=dict(
            title=dict(text="<b>Vibración (mm/s)</b>", font=dict(color='#e11d48', size=11)),
            range=[0, 10],
            overlaying='y',
            side='right',
            showgrid=False,
            zeroline=False,
            tickfont=dict(color='#e11d48', size=10.5)
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom", y=1.04,
            xanchor="center", x=0.5,
            font=dict(color='#0f294a', size=11.5),
            bgcolor='rgba(255,255,255,0)'
        ),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#cbd5e1", font=dict(color="#0f172a"))
    )
    return fig


# Funciones previas conservadas por compatibilidad
def plot_voltajes_fases(df_tel, equipo_nombre):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['v_l1_l2'], mode='lines+markers', name='V L1-L2', line=dict(color='#0284c7', width=2)))
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['v_l2_l3'], mode='lines+markers', name='V L2-L3', line=dict(color='#059669', width=2)))
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['v_l3_l1'], mode='lines+markers', name='V L3-L1', line=dict(color='#d97706', width=2)))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='#f8fafc', title=f"⚡ Tensiones Entre Fases (V) — {equipo_nombre}", yaxis_title="Voltios (V)", height=310, margin=dict(l=20, r=20, t=45, b=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    return fig


def plot_corrientes_fases(df_tel, equipo_nombre):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['i_l1'], mode='lines+markers', name='I L1', line=dict(color='#0284c7', width=2)))
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['i_l2'], mode='lines+markers', name='I L2', line=dict(color='#059669', width=2)))
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['i_l3'], mode='lines+markers', name='I L3', line=dict(color='#d97706', width=2)))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='#f8fafc', title=f"🔌 Corrientes por Fase (A) — {equipo_nombre}", yaxis_title="Amperios (A)", height=310, margin=dict(l=20, r=20, t=45, b=20), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    return fig


def plot_telemetria_mecanica(df_tel, equipo_nombre):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['temperatura'], mode='lines+markers', name='Temp. Principal (°C)', line=dict(color='#ea580c', width=2.5)))
    fig.add_trace(go.Scatter(x=df_tel['timestamp'], y=df_tel['vibracion_rms'], mode='lines+markers', name='Vib RMS (mm/s)', yaxis='y2', line=dict(color='#7c3aed', width=2.5)))
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='#f8fafc', title=f"📳 Vibración ISO 20816 y Temperatura — {equipo_nombre}", height=310, margin=dict(l=20, r=20, t=45, b=20), yaxis=dict(title="Temp (°C)"), yaxis2=dict(title="Vib (mm/s)", overlaying='y', side='right'), legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    return fig


def build_plantilla_pmp_excel(anio="2026"):
    """
    Genera una plantilla Excel (.xlsx) compatible con FOR-MAN-102 para carga del Programa Anual de Mantenimiento.
    Incluye ejemplos reales de frecuencias (M, B, T, S, A, W) y la leyenda oficial.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = f"Programa_PM_{anio}"

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    sub_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    soft_fill = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    white_bold = Font(bold=True, color="FFFFFF", size=11)
    title_font = Font(bold=True, color="0F294A", size=13)
    thin_border = Border(
        left=Side(style='thin', color="CBD5E1"), right=Side(style='thin', color="CBD5E1"),
        top=Side(style='thin', color="CBD5E1"), bottom=Side(style='thin', color="CBD5E1")
    )

    ws.merge_cells("A1:S1")
    ws["A1"] = f"PROGRAMA ANUAL DE MANTENIMIENTO PREVENTIVO (FOR-MAN-102) — AÑO {anio}"
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 26

    ws.merge_cells("A2:S2")
    ws["A2"] = "Códigos admitidos por mes: M (Mensual), B (Bimensual), T (Trimestral), S (Semestral), A (Anual), W (Semanal) o combinados (ej. M+A, T+A)."
    ws["A2"].font = Font(italic=True, color="475569", size=10)

    headers = [
        "CÓDIGO", "DESCRIPCIÓN", "MARCA", "UBICACIÓN", "ÁREA", "DISCIPLINA", "OBSERVACIONES",
        "ENE", "FEB", "MAR", "ABR", "MAY", "JUN", "JUL", "AGO", "SEP", "OCT", "NOV", "DIC"
    ]
    ws.append([])  # Fila 3 vacía
    ws.append(headers)  # Fila 4 encabezados
    ws.row_dimensions[4].height = 24
    for idx_c, cell in enumerate(ws[4], start=1):
        cell.fill = sub_fill if idx_c >= 8 else navy_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    ejemplos = [
        ["EQU-MAN-030", "CALDERA INDUSTRIAL", "ATTSU", "CALDERAS (AREA EXTERNA)", "Servicios Industriales", "SERVICIOS", "P.MARCHA AGO 23",
         "", "T", "", "", "T", "", "", "T+A", "", "", "T", ""],
        ["EQU-MAN-032", "COMPRESOR DE AIRE", "ATLASCOPCO", "COMPRESOR (AREA EXTERNA)", "Servicios Industriales", "SERVICIOS", "P.MARCHA AGO 23",
         "M", "M", "M", "M", "M", "M+S", "M", "M+A", "M", "M", "M", "M"],
        ["EQU-MAN-036", "GENERADOR ELÉCTRICO", "CATERPILLAR", "PLANTA ELÉCTRICA", "Servicios Industriales", "SERVICIOS", "P.MARCHA SEPT 23",
         "", "B", "", "B", "", "B", "", "B", "A", "B", "", "B"],
        ["EQU-PRO-043", "TABLETEADORA KOMPRESOR 100", "WYNKA", "COMPRESIÓN 2 (SOL-24)", "Sólido", "PRODUCCIÓN", "P.MARCHA NOV 23",
         "M", "M", "M", "M", "M", "M", "M", "M", "M", "M", "M+A", "M"],
        ["EQU-PRO-032", "ESTUCHADORA SEMIAUTOMÁTICA", "TECNOMACO", "ACONDICIONAMIENTO SECUNDARIO", "Empaque", "PRODUCCIÓN", "ACTIVO",
         "T", "M", "M", "T", "M", "M", "T", "M", "M", "T", "M", "M"],
        ["EQU-LOG-001", "MONTACARGAS ELÉCTRICO", "RAYMOND", "ALMACÉN MAT. EMPAQUE", "Almacén", "PRODUCCIÓN", "P.MARCHA JUL 24",
         "M", "", "M", "", "M", "", "S", "", "M", "", "M", ""],
    ]

    freq_fills = {
        "M": PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid"),
        "B": PatternFill(start_color="F3E8FF", end_color="F3E8FF", fill_type="solid"),
        "T": PatternFill(start_color="FFEDD5", end_color="FFEDD5", fill_type="solid"),
        "S": PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid"),
        "A": PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid"),
        "W": PatternFill(start_color="CFFAFE", end_color="CFFAFE", fill_type="solid"),
    }

    for r_offset, row_data in enumerate(ejemplos, start=5):
        ws.append(row_data)
        for c_idx, cell in enumerate(ws[r_offset], start=1):
            cell.border = thin_border
            if c_idx >= 8:
                cell.alignment = Alignment(horizontal="center", vertical="center")
                val_s = str(cell.value or "").strip().upper()
                if val_s:
                    first_k = val_s.split("+")[-1] if "+" in val_s else val_s[0]
                    if first_k in freq_fills:
                        cell.fill = freq_fills[first_k]
                    cell.font = Font(bold=True, color="0F294A")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Leyenda al pie
    row_leg = 5 + len(ejemplos) + 1
    ws.cell(row_leg, 1, "LEYENDA").font = Font(bold=True, color="0F294A")
    leyenda = [
        ("A", "MANTENIMIENTO ANUAL"),
        ("S", "MANTENIMIENTO SEMESTRAL"),
        ("T", "MANTENIMIENTO TRIMESTRAL"),
        ("B", "MANTENIMIENTO BIMENSUAL"),
        ("M", "MANTENIMIENTO MENSUAL"),
        ("W", "MANTENIMIENTO SEMANAL"),
    ]
    for idx_l, (cod, desc) in enumerate(leyenda, start=1):
        c1 = ws.cell(row_leg + idx_l, 1, cod)
        c2 = ws.cell(row_leg + idx_l, 2, desc)
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c1.fill = freq_fills.get(cod, soft_fill)
        c1.font = Font(bold=True, color="0F294A")
        c1.border = thin_border
        c2.border = thin_border

    widths = [16, 30, 15, 28, 22, 14, 22] + [8]*12
    for idx_w, w in enumerate(widths, start=1):
        col_letter = ws.cell(4, idx_w).column_letter
        ws.column_dimensions[col_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def build_excel_plan_anual_actual(items, anio):
    """Exporta el programa anual actualmente guardado en el portal al formato Excel FOR-MAN-102 (12 meses)."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Plan_PM_{anio}"

    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    sub_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    white_bold = Font(bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin', color="CBD5E1"), right=Side(style='thin', color="CBD5E1"),
        top=Side(style='thin', color="CBD5E1"), bottom=Side(style='thin', color="CBD5E1")
    )

    headers = [
        "CÓDIGO", "DESCRIPCIÓN", "MARCA", "UBICACIÓN", "ÁREA", "DISCIPLINA", "OBSERVACIONES"
    ] + [m.upper() for m in meses]
    ws.append(headers)
    for idx_c, cell in enumerate(ws[1], start=1):
        cell.fill = sub_fill if idx_c >= 8 else navy_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    # Agrupar por equipo + área + código
    agrupado = {}
    for it in items:
        key = (it.get("area", ""), it.get("codigo_equipo", ""), it.get("equipo", ""))
        if key not in agrupado:
            agrupado[key] = {
                "codigo": it.get("codigo_equipo", ""),
                "equipo": it.get("equipo", ""),
                "marca": it.get("marca", ""),
                "sala": it.get("sala", ""),
                "area": it.get("area", ""),
                "disciplina": it.get("disciplina", ""),
                "obs": it.get("observaciones", ""),
                "meses": {m: [] for m in meses},
            }
        m_it = it.get("mes", "")
        if m_it in agrupado[key]["meses"]:
            cod_f = it.get("codigo_frec") or it.get("tipo_pm", "M")
            if cod_f not in agrupado[key]["meses"][m_it]:
                agrupado[key]["meses"][m_it].append(cod_f)

    for r_i, rec in enumerate(agrupado.values(), start=2):
        row = [rec["codigo"], rec["equipo"], rec["marca"], rec["sala"], rec["area"], rec["disciplina"], rec["obs"]]
        for m in meses:
            row.append("+".join(rec["meses"][m]) if rec["meses"][m] else "")
        ws.append(row)
        for c_i, cell in enumerate(ws[r_i], start=1):
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center" if c_i >= 8 else "left", vertical="center")

    widths = [16, 30, 15, 26, 22, 14, 24] + [9]*12
    for idx_w, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(1, idx_w).column_letter].width = w

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ==============================================================================
# PLANTILLAS DE PRODUCCIÓN (FORMATO 1 Y FORMATO 2) + AGENDA VISUAL DEL MES
# ==============================================================================

_MESES_CAL_ORDER = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
_DIAS_CORTOS_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
_DIAS_LARGOS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def _mes_num_charts(mes_str):
    if mes_str in _MESES_CAL_ORDER:
        return _MESES_CAL_ORDER.index(mes_str) + 1
    return 1


def _extraer_ejemplos_equipos(equipos_muestra):
    ejemplos = []
    seen = set()
    for it in (equipos_muestra or []):
        cod = (it.get("codigo_equipo") or "").strip()
        eq = (it.get("equipo") or "").strip()
        area = (it.get("area") or "").strip()
        sala = (it.get("sala") or "").strip()
        if not eq:
            continue
        k = (cod.lower(), eq.lower())
        if k in seen:
            continue
        seen.add(k)
        ejemplos.append({"codigo": cod, "equipo": eq, "area": area, "sala": sala})
        if len(ejemplos) >= 5:
            break

    if not ejemplos:
        ejemplos = [
            {"codigo": "TAB-01", "equipo": "Tableteadora 1", "area": "Sólido", "sala": "Compresión 1"},
            {"codigo": "EST-A-01", "equipo": "Estuchadora A", "area": "Empaque", "sala": "Área de Estuchado"},
            {"codigo": "TML-01", "equipo": "Tanque Mezclador L1", "area": "Líquido", "sala": "Preparación 1"},
            {"codigo": "CAL-01", "equipo": "Caldera Industrial", "area": "Servicios Industriales", "sala": "Sala de Calderas"},
        ]
    return ejemplos


def build_plantilla_produccion_lista_excel(anio="2026", mes="Nov", equipos_muestra=None):
    """
    Genera la plantilla Excel (.xlsx) del Formato 1: Lista de Corridas con Fechas y Horas
    para que Producción cargue sus actividades del mes.
    """
    anio_int = int(str(anio).strip())
    mes_num = _mes_num_charts(mes)
    ultimo_dia = calendar.monthrange(anio_int, mes_num)[1]

    # Encontrar primeros días hábiles del mes para ejemplos realistas
    habiles = [date(anio_int, mes_num, d) for d in range(1, ultimo_dia + 1) if date(anio_int, mes_num, d).weekday() < 5]
    d0 = habiles[0] if len(habiles) > 0 else date(anio_int, mes_num, 1)
    d1 = habiles[1] if len(habiles) > 1 else d0
    d2 = habiles[2] if len(habiles) > 2 else d1
    d3 = habiles[3] if len(habiles) > 3 else d2
    d4 = habiles[4] if len(habiles) > 4 else d3

    eqs = _extraer_ejemplos_equipos(equipos_muestra)

    wb = Workbook()
    ws = wb.active
    ws.title = f"Prod_Lista_{mes}_{anio}"[:31]

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    sub_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    zebra_fill = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    note_fill = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    white_bold = Font(bold=True, color="FFFFFF", size=11)
    thin_border = Border(
        left=Side(style='thin', color="CBD5E1"), right=Side(style='thin', color="CBD5E1"),
        top=Side(style='thin', color="CBD5E1"), bottom=Side(style='thin', color="CBD5E1")
    )

    ws.merge_cells("A1:I1")
    ws["A1"] = f"FORMATO 1 — CRONOGRAMA DE PRODUCCIÓN (LISTA DE CORRIDAS CON FECHAS) • {mes.upper()} {anio}"
    ws["A1"].font = Font(bold=True, color="0F294A", size=13)
    ws.row_dimensions[1].height = 25

    ws.merge_cells("A2:I2")
    ws["A2"] = "Instrucciones: Ingresa las fechas y horas en que cada equipo o sala estará OCUPADO por Producción. Si dejas las horas vacías, se asumirá jornada completa (08:00 a 17:00)."
    ws["A2"].font = Font(italic=True, color="475569", size=10)
    ws["A2"].fill = note_fill

    headers = ["Fecha Inicio", "Fecha Fin", "Hora Inicio", "Hora Fin", "Área", "Sala", "Código", "Equipo", "Actividad / Lote"]
    ws.append([])
    ws.append(headers)
    ws.row_dimensions[4].height = 24
    for c_i, cell in enumerate(ws[4], start=1):
        cell.fill = sub_fill if c_i <= 4 else navy_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    e0 = eqs[0]
    e1 = eqs[1] if len(eqs) > 1 else eqs[0]
    e2 = eqs[2] if len(eqs) > 2 else eqs[0]
    filas = [
        [d0.strftime("%d/%m/%Y"), d1.strftime("%d/%m/%Y"), "08:00", "17:00", e0["area"], e0["sala"], e0["codigo"], e0["equipo"], "Corrida Lote 26-104"],
        [d2.strftime("%d/%m/%Y"), d2.strftime("%d/%m/%Y"), "08:00", "12:00", e0["area"], e0["sala"], e0["codigo"], e0["equipo"], "Limpieza y Despeje de Línea"],
        [d0.strftime("%d/%m/%Y"), d4.strftime("%d/%m/%Y"), "08:00", "17:00", e1["area"], e1["sala"], e1["codigo"], e1["equipo"], "Acondicionamiento L-104"],
        [d3.strftime("%d/%m/%Y"), d3.strftime("%d/%m/%Y"), "13:00", "17:00", e2["area"], e2["sala"], e2["codigo"], e2["equipo"], "Fabricación Lote 26-88"],
    ]

    for idx_r, row_data in enumerate(filas, start=5):
        ws.append(row_data)
        for c_i, cell in enumerate(ws[idx_r], start=1):
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center" if c_i <= 4 or c_i == 7 else "left", vertical="center")
            if idx_r % 2 == 0:
                cell.fill = zebra_fill

    widths = [15, 15, 13, 13, 22, 24, 15, 28, 30]
    for i_w, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(4, i_w).column_letter].width = w

    ws.freeze_panes = "A5"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def build_plantilla_produccion_matriz_excel(anio="2026", mes="Nov", equipos_muestra=None):
    """
    Genera la plantilla Excel (.xlsx) del Formato 2: Tabla Matriz Días 1 al 31
    para el mes y año seleccionados, resaltando Sábados y Domingos.
    """
    anio_int = int(str(anio).strip())
    mes_num = _mes_num_charts(mes)
    ultimo_dia = calendar.monthrange(anio_int, mes_num)[1]
    eqs = _extraer_ejemplos_equipos(equipos_muestra)

    wb = Workbook()
    ws = wb.active
    ws.title = f"Prod_Matriz_{mes}_{anio}"[:31]

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    day_fill = PatternFill(start_color="0284C7", end_color="0284C7", fill_type="solid")
    wknd_hdr_fill = PatternFill(start_color="D97706", end_color="D97706", fill_type="solid")
    wknd_cell_fill = PatternFill(start_color="FFFBEB", end_color="FFFBEB", fill_type="solid")
    busy_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    half_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    note_fill = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    white_bold = Font(bold=True, color="FFFFFF", size=10)
    thin_border = Border(
        left=Side(style='thin', color="CBD5E1"), right=Side(style='thin', color="CBD5E1"),
        top=Side(style='thin', color="CBD5E1"), bottom=Side(style='thin', color="CBD5E1")
    )

    last_col_letter = ws.cell(1, 4 + ultimo_dia).column_letter
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = f"FORMATO 2 — CRONOGRAMA DE PRODUCCIÓN (MATRIZ DÍAS 1 AL {ultimo_dia}) • {mes.upper()} {anio}"
    ws["A1"].font = Font(bold=True, color="0F294A", size=13)
    ws.row_dimensions[1].height = 25

    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = "Códigos admitidos en cada día: Vacío = Libre | X o Nro. Lote = Ocupado todo el día (08:00–17:00) | AM = Ocupado 08:00–12:00 | PM = Ocupado 13:00–17:00 | 08:00-14:00 = Horario exacto."
    ws["A2"].font = Font(italic=True, color="475569", size=10)
    ws["A2"].fill = note_fill

    ws.append([])
    headers = ["Código", "Equipo / Sala", "Sala", "Área"]
    wknd_days = set()
    for d in range(1, ultimo_dia + 1):
        wd = date(anio_int, mes_num, d).weekday()
        if wd >= 5:
            wknd_days.add(d)
            headers.append(f"{d} ({_DIAS_CORTOS_ES[wd]})")
        else:
            headers.append(d)

    ws.append(headers)
    ws.row_dimensions[4].height = 24
    for c_i, cell in enumerate(ws[4], start=1):
        if c_i <= 4:
            cell.fill = navy_fill
        else:
            d_num = c_i - 4
            cell.fill = wknd_hdr_fill if d_num in wknd_days else day_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    # Filas de ejemplo con marcas realistas
    for idx_e, eq in enumerate(eqs[:4]):
        row_vals = [eq["codigo"], eq["equipo"], eq["sala"], eq["area"]]
        for d in range(1, ultimo_dia + 1):
            wd = date(anio_int, mes_num, d).weekday()
            if idx_e == 0:
                val = "L-104" if (wd in (0, 1) and d <= 10) else ("AM" if (wd == 2 and d <= 10) else "")
            elif idx_e == 1:
                val = "X" if (wd < 5 and d <= 7) else ""
            elif idx_e == 2:
                val = "PM" if (wd == 3 and d <= 14) else ""
            else:
                val = "X" if wd < 5 else ""
            row_vals.append(val)
        r_excel = 5 + idx_e
        ws.append(row_vals)
        for c_i, cell in enumerate(ws[r_excel], start=1):
            cell.border = thin_border
            if c_i <= 4:
                cell.alignment = Alignment(horizontal="center" if c_i == 1 else "left", vertical="center")
            else:
                d_num = c_i - 4
                cell.alignment = Alignment(horizontal="center", vertical="center")
                v_s = str(cell.value or "").strip().upper()
                if v_s in ("AM", "PM"):
                    cell.fill = half_fill
                    cell.font = Font(bold=True, color="92400E", size=9)
                elif v_s:
                    cell.fill = busy_fill
                    cell.font = Font(bold=True, color="991B1B", size=9)
                elif d_num in wknd_days:
                    cell.fill = wknd_cell_fill

    # Leyenda al pie
    r_leg = 5 + min(4, len(eqs)) + 1
    ws.cell(r_leg, 1, "LEYENDA").font = Font(bold=True, color="0F294A")
    leyenda = [
        ("Vacío", "Equipo / Sala LIBRE todo el día (08:00–17:00) para Mantenimiento"),
        ("X / Lote", "Ocupado jornada completa (08:00–17:00) por Producción"),
        ("AM", "Ocupado solo en la mañana (08:00–12:00) — Tarde libre 13:00–17:00"),
        ("PM", "Ocupado solo en la tarde (13:00–17:00) — Mañana libre 08:00–12:00"),
        ("09:00-14:00", "Bloqueo por rango horario exacto"),
    ]
    for i_l, (cod, desc) in enumerate(leyenda, start=1):
        c1 = ws.cell(r_leg + i_l, 1, cod)
        c2 = ws.cell(r_leg + i_l, 2, desc)
        c1.font = Font(bold=True, color="0F294A")
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c1.border = thin_border
        c2.border = thin_border

    ws.column_dimensions["A"].width = 14
    ws.column_dimensions["B"].width = 28
    ws.column_dimensions["C"].width = 22
    ws.column_dimensions["D"].width = 20
    for d in range(1, ultimo_dia + 1):
        ws.column_dimensions[ws.cell(4, 4 + d).column_letter].width = 8.5 if d in wknd_days else 6.5

    ws.freeze_panes = "E5"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def build_excel_agenda_mensual(items_mes, anio, mes):
    """Exporta el cronograma mensual fechado (días, horas, técnicos y estado) en formato .xlsx corporativo."""
    wb = Workbook()
    ws = wb.active
    ws.title = f"Agenda_PM_{mes}_{anio}"[:31]

    navy_fill = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    ok_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    lv_fill = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    fds_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    err_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    white_bold = Font(bold=True, color="FFFFFF", size=11)
    thin_border = Border(
        left=Side(style='thin', color="CBD5E1"), right=Side(style='thin', color="CBD5E1"),
        top=Side(style='thin', color="CBD5E1"), bottom=Side(style='thin', color="CBD5E1")
    )

    ws.merge_cells("A1:N1")
    ws["A1"] = f"CRONOGRAMA FECHADO DE MANTENIMIENTO PREVENTIVO — {mes.upper()} {anio}"
    ws["A1"].font = Font(bold=True, color="0F294A", size=13)
    ws.row_dimensions[1].height = 25

    headers = [
        "Fecha", "Día", "Hora Inicio", "Hora Fin", "Duración (h)", "Jornada",
        "Técnico Asignado", "Área", "Sala", "Código", "Equipo",
        "Tipo PM", "Estado Ejecución", "Nota Agenda"
    ]
    ws.append(headers)
    ws.row_dimensions[2].height = 24
    for cell in ws[2]:
        cell.fill = navy_fill
        cell.font = white_bold
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    ordenados = sorted(
        list(items_mes or []),
        key=lambda x: (
            0 if (x.get("fecha_programada") or "").strip() else 1,
            x.get("fecha_programada") or "9999-99-99",
            x.get("hora_inicio") or "99:99",
            x.get("tecnico_slot") or "ZZ",
            x.get("area") or "",
        )
    )

    for idx_r, it in enumerate(ordenados, start=3):
        f_iso = (it.get("fecha_programada") or "").strip()
        if f_iso:
            try:
                dt = datetime.strptime(f_iso[:10], "%Y-%m-%d")
                f_disp = dt.strftime("%d/%m/%Y")
                dia_lbl = _DIAS_LARGOS_ES[dt.weekday()]
                jornada = "Fin de semana" if dt.weekday() >= 5 else "Laboral (L–V)"
            except Exception:
                f_disp, dia_lbl, jornada = f_iso, "", ""
        else:
            f_disp = "Sin asignar"
            dia_lbl = "-"
            jornada = it.get("estado_agenda") or "Sin agendar"

        row = [
            f_disp,
            dia_lbl,
            it.get("hora_inicio") or "-",
            it.get("hora_fin") or "-",
            float(it.get("duracion_hrs") or 2.0),
            jornada,
            it.get("tecnico_slot") or "-",
            it.get("area") or "",
            it.get("sala") or "",
            it.get("codigo_equipo") or "",
            it.get("equipo") or "",
            it.get("tipo_pm") or "",
            it.get("estado") or "Pendiente",
            it.get("nota_agenda") or "",
        ]
        ws.append(row)
        es_exec = it.get("estado") == "Ejecutado"
        es_fds = bool(it.get("es_fin_de_semana"))
        est_ag = it.get("estado_agenda") or ""

        for c_i, cell in enumerate(ws[idx_r], start=1):
            cell.border = thin_border
            cell.alignment = Alignment(horizontal="center" if c_i in (1, 2, 3, 4, 5, 6, 7, 10, 12, 13) else "left", vertical="center")
            if c_i == 13 and es_exec:
                cell.fill = ok_fill
                cell.font = Font(bold=True, color="166534")
            elif c_i == 6:
                if es_fds:
                    cell.fill = fds_fill
                    cell.font = Font(bold=True, color="92400E")
                elif f_iso:
                    cell.fill = lv_fill
                    cell.font = Font(bold=True, color="0369A1")
                elif est_ag == "Sin disponibilidad":
                    cell.fill = err_fill
                    cell.font = Font(bold=True, color="991B1B")

    widths = [13, 12, 11, 11, 12, 16, 16, 20, 22, 15, 30, 16, 16, 36]
    for i_w, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(2, i_w).column_letter].width = w

    ws.freeze_panes = "A3"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def plot_agenda_mensual_gantt(items_agendados, anio, mes):
    """
    Gráfica de Cronograma Mensual (Timeline / Gantt) de los preventivos fechados.
    Agrupa visualmente por fecha y equipo, diferenciando Lunes–Viernes, Fin de semana y Ejecutado.
    """
    validos = [
        it for it in (items_agendados or [])
        if (it.get("fecha_programada") or "").strip() and (it.get("hora_inicio") or "").strip()
    ]
    if not validos:
        return None

    rows_g = []
    for it in validos:
        f_iso = it["fecha_programada"][:10]
        h1 = (it.get("hora_inicio") or "08:00")[:5]
        h2 = (it.get("hora_fin") or "10:00")[:5]
        try:
            dt_ini = datetime.strptime(f"{f_iso} {h1}", "%Y-%m-%d %H:%M")
            dt_fin = datetime.strptime(f"{f_iso} {h2}", "%Y-%m-%d %H:%M")
            if dt_fin <= dt_ini:
                dt_fin = dt_ini.replace(hour=min(23, dt_ini.hour + 2))
        except Exception:
            continue

        if it.get("estado") == "Ejecutado":
            cat = "✅ Ejecutado"
        elif int(it.get("es_fin_de_semana") or 0) == 1:
            cat = "🟠 Fin de semana (Sáb/Dom)"
        else:
            cat = "🔵 Laboral (L–V)"

        cod_pref = f"[{it['codigo_equipo']}] " if it.get("codigo_equipo") else ""
        etiqueta_y = f"{cod_pref}{it['equipo']}"
        if len(etiqueta_y) > 36:
            etiqueta_y = etiqueta_y[:34] + "…"

        rows_g.append({
            "Equipo": etiqueta_y,
            "Inicio": dt_ini,
            "Fin": dt_fin,
            "Categoría": cat,
            "Área": it.get("area", ""),
            "Sala": it.get("sala", "") or "General",
            "Horario": f"{h1} – {h2}",
            "Tipo PM": it.get("tipo_pm", ""),
            "Técnico": it.get("tecnico_slot", "") or "Sin asignar",
            "FechaTxt": f"{_DIAS_CORTOS_ES[dt_ini.weekday()]} {dt_ini.day:02d}/{dt_ini.month:02d}",
        })

    if not rows_g:
        return None

    df_g = pd.DataFrame(rows_g).sort_values(["Inicio", "Técnico", "Equipo"])
    # Limitar altura visual manteniendo legibilidad cuando hay muchos equipos
    altura = min(680, max(300, 115 + len(df_g["Equipo"].unique()) * 28))

    fig = px.timeline(
        df_g,
        x_start="Inicio",
        x_end="Fin",
        y="Equipo",
        color="Categoría",
        color_discrete_map={
            "🔵 Laboral (L–V)": "#0284c7",
            "🟠 Fin de semana (Sáb/Dom)": "#f59e0b",
            "✅ Ejecutado": "#10b981",
        },
        hover_data={
            "FechaTxt": True,
            "Horario": True,
            "Técnico": True,
            "Área": True,
            "Sala": True,
            "Tipo PM": True,
            "Inicio": False,
            "Fin": False,
            "Categoría": False,
        },
        title=f"<b>Cronograma Visual de Preventivos — {mes} {anio}</b>"
    )
    fig.update_yaxes(autorange="reversed", title="", tickfont=dict(color="#0f294a", size=11))
    fig.update_xaxes(
        title=dict(text="<b>Días del Mes</b>", font=dict(color="#0f294a", size=11.5)),
        showgrid=True,
        gridcolor="#e2e8f0",
        tickformat="%d %b",
        tickfont=dict(color="#334155", size=11)
    )
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="#f8fafc",
        height=altura,
        margin=dict(l=20, r=20, t=54, b=40),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            title="",
            font=dict(color="#0f294a", size=11.5)
        ),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#cbd5e1", font=dict(color="#0f172a"))
    )
    return fig


# ==============================================================================
# GENERADOR QR PURO EN PYTHON (ISO/IEC 18004 — CERO DEPENDENCIAS EXTERNAS)
# + MOTOR PDF 1.4 CORPORATIVO VECTORIAL (REPORTES, CHECKLISTS, ETIQUETAS QR, REQUISICIÓN)
# ==============================================================================

def _qr_gf_init():
    exp = [0] * 512
    log = [0] * 256
    x = 1
    for i in range(255):
        exp[i] = x
        log[x] = i
        x <<= 1
        if x & 0x100:
            x ^= 0x11D
    for i in range(255, 512):
        exp[i] = exp[i - 255]
    return exp, log


_QR_GF_EXP, _QR_GF_LOG = _qr_gf_init()


def _qr_gf_mul(a, b):
    return 0 if (a == 0 or b == 0) else _QR_GF_EXP[_QR_GF_LOG[a] + _QR_GF_LOG[b]]


def _qr_rs_encode(data, nsym):
    gen = [1]
    for i in range(nsym):
        ng = [0] * (len(gen) + 1)
        f = _QR_GF_EXP[i]
        for j, c in enumerate(gen):
            ng[j] ^= c
            ng[j + 1] ^= _qr_gf_mul(c, f)
        gen = ng
    res = list(data) + [0] * nsym
    for i in range(len(data)):
        coef = res[i]
        if coef:
            for j in range(1, len(gen)):
                res[i + j] ^= _qr_gf_mul(gen[j], coef)
    return res[len(data):]


_QR_SPEC_M = {
    1:  (26,  10, [(1, 16)], []),
    2:  (44,  16, [(1, 28)], [6, 18]),
    3:  (70,  26, [(1, 44)], [6, 22]),
    4:  (100, 18, [(2, 32)], [6, 26]),
    5:  (134, 24, [(2, 43)], [6, 30]),
    6:  (172, 16, [(4, 27)], [6, 34]),
    7:  (196, 18, [(4, 31)], [6, 22, 38]),
    8:  (242, 22, [(2, 38), (2, 39)], [6, 24, 42]),
    9:  (292, 22, [(3, 36), (2, 37)], [6, 26, 46]),
    10: (346, 26, [(4, 43), (1, 44)], [6, 28, 50]),
}


def _qr_bch_format(fmt_bits):
    d = fmt_bits << 10
    for i in range(14, 9, -1):
        if (d >> i) & 1:
            d ^= 0b10100110111 << (i - 10)
    return ((fmt_bits << 10) | d) ^ 0b101010000010010


def _qr_bch_version(ver):
    d = ver << 12
    for i in range(17, 11, -1):
        if (d >> i) & 1:
            d ^= 0b1111100100101 << (i - 12)
    return (ver << 12) | d


def qr_encode_matrix(text):
    """Genera una matriz binaria (0/1) de Código QR estándar ISO/IEC 18004 (EC nivel M) sin librerías externas."""
    data_bytes = str(text or "").encode("utf-8")
    n_bytes = len(data_bytes)
    ver = None
    for v in range(1, 11):
        _, _, blocks, _ = _QR_SPEC_M[v]
        cap_cw = sum(nb * dcw for nb, dcw in blocks)
        hdr_bits = 4 + (8 if v <= 9 else 16)
        if hdr_bits + n_bytes * 8 <= cap_cw * 8:
            ver = v
            break
    if ver is None:
        ver = 10
        data_bytes = data_bytes[:210]
        n_bytes = len(data_bytes)

    _, ec_per_blk, blocks, align_pos = _QR_SPEC_M[ver]
    data_cap = sum(nb * dcw for nb, dcw in blocks)

    bits = [0, 1, 0, 0]
    len_bits = 8 if ver <= 9 else 16
    for i in range(len_bits - 1, -1, -1):
        bits.append((n_bytes >> i) & 1)
    for b in data_bytes:
        for i in range(7, -1, -1):
            bits.append((b >> i) & 1)
    for _ in range(min(4, data_cap * 8 - len(bits))):
        bits.append(0)
    while len(bits) % 8 != 0:
        bits.append(0)

    codewords = [sum(bits[i + j] << (7 - j) for j in range(8)) for i in range(0, len(bits), 8)]
    p_idx = 0
    while len(codewords) < data_cap:
        codewords.append([0xEC, 0x11][p_idx % 2])
        p_idx += 1

    data_blocks, ec_blocks, pos = [], [], 0
    for nb, dcw in blocks:
        for _ in range(nb):
            blk = codewords[pos:pos + dcw]
            pos += dcw
            data_blocks.append(blk)
            ec_blocks.append(_qr_rs_encode(blk, ec_per_blk))

    interleaved = []
    for i in range(max(len(b) for b in data_blocks)):
        for b in data_blocks:
            if i < len(b):
                interleaved.append(b[i])
    for i in range(ec_per_blk):
        for eb in ec_blocks:
            interleaved.append(eb[i])

    size = 17 + 4 * ver
    grid = [[None] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def _set_func(r, c, val):
        if 0 <= r < size and 0 <= c < size:
            grid[r][c] = 1 if val else 0
            is_func[r][c] = True

    def _draw_finder(r0, c0):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    on = (0 <= dr <= 6 and 0 <= dc <= 6) and (
                        dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4)
                    )
                    _set_func(r, c, on)

    _draw_finder(0, 0)
    _draw_finder(0, size - 7)
    _draw_finder(size - 7, 0)

    for r_c in align_pos:
        for c_c in align_pos:
            if not is_func[r_c][c_c]:
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        _set_func(r_c + dr, c_c + dc, max(abs(dr), abs(dc)) != 1)

    for i in range(8, size - 8):
        if not is_func[6][i]:
            _set_func(6, i, i % 2 == 0)
        if not is_func[i][6]:
            _set_func(i, 6, i % 2 == 0)

    _set_func(size - 8, 8, True)
    for i in range(9):
        if not is_func[8][i]:
            _set_func(8, i, False)
        if not is_func[i][8]:
            _set_func(i, 8, False)
    for i in range(8):
        _set_func(8, size - 1 - i, False)
        _set_func(size - 1 - i, 8, False)

    if ver >= 7:
        vbits = _qr_bch_version(ver)
        for i in range(18):
            bit = (vbits >> i) & 1
            r, c = i // 3, size - 11 + (i % 3)
            _set_func(r, c, bit)
            _set_func(c, r, bit)

    stream_bits = [((cw >> i) & 1) for cw in interleaved for i in range(7, -1, -1)] + [0] * 16
    bit_idx, col, upward = 0, size - 1, True
    while col > 0:
        if col == 6:
            col -= 1
        for r in (range(size - 1, -1, -1) if upward else range(size)):
            for dc in (0, -1):
                c = col + dc
                if not is_func[r][c]:
                    grid[r][c] = stream_bits[bit_idx]
                    bit_idx += 1
        col -= 2
        upward = not upward

    # Aplicar máscara 0 ((r+c)%2==0) y escribir formato EC M = 00
    fmt = _qr_bch_format((0b00 << 3) | 0)
    for r in range(size):
        for c in range(size):
            if not is_func[r][c] and ((r + c) % 2 == 0):
                grid[r][c] ^= 1

    for i in range(6):
        grid[8][i] = (fmt >> (14 - i)) & 1
    grid[8][7] = (fmt >> 8) & 1
    grid[8][8] = (fmt >> 7) & 1
    grid[7][8] = (fmt >> 6) & 1
    for i in range(6):
        grid[5 - i][8] = (fmt >> (5 - i)) & 1
    for i in range(8):
        grid[8][size - 1 - i] = (fmt >> i) & 1
    for i in range(7):
        grid[size - 1 - i][8] = (fmt >> (14 - i)) & 1
    return grid


def build_qr_png_bytes(text, scale=6, border=4):
    """Renderiza el código QR a PNG en memoria usando Pillow (sin requerir paquete qrcode)."""
    from PIL import Image
    mat = qr_encode_matrix(text)
    n = len(mat)
    sz = (n + 2 * border) * scale
    img = Image.new("RGB", (sz, sz), "white")
    px = img.load()
    for r, row in enumerate(mat):
        for c, v in enumerate(row):
            if v:
                y0, x0 = (r + border) * scale, (c + border) * scale
                for dy in range(scale):
                    for dx in range(scale):
                        px[x0 + dx, y0 + dy] = (15, 23, 42)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# ==============================================================================
# MOTOR PDF 1.4 PURO EN PYTHON (CERO DEPENDENCIAS EXTERNAS — SOPORTE ESPAÑOL + QR VECTORIAL)
# ==============================================================================

class _SimplePDF:
    """Generador PDF 1.4 corporativo ligero con fuentes Helvetica WinAnsi (tildes/ñ), tablas y QR vectorial."""

    def __init__(self, width=595.28, height=841.89):
        self.W = float(width)
        self.H = float(height)
        self.pages = []
        self._cur = []
        self.new_page()

    def new_page(self):
        self._cur = []
        self.pages.append(self._cur)

    @staticmethod
    def _clean(text):
        s = str(text or "")
        # Reemplazar caracteres Unicode comunes fuera de cp1252 para evitar errores
        repl = {
            "\u2014": "-", "\u2013": "-", "\u2022": "-", "\u2192": "->",
            "\u2264": "<=", "\u2265": ">=", "\u0394": "Delta", "\u03a6": "F",
            "\u2705": "[OK]", "\u26a0": "[!]", "\u274c": "[X]",
        }
        for k, v in repl.items():
            s = s.replace(k, v)
        # Eliminar emojis no representables en cp1252
        b = s.encode("cp1252", errors="ignore")
        s_clean = b.decode("cp1252")
        return s_clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    @staticmethod
    def _rgb(hex_color):
        hc = str(hex_color or "#0f172a").lstrip("#")
        if len(hc) != 6:
            return (0.06, 0.09, 0.16)
        return (int(hc[0:2], 16) / 255.0, int(hc[2:4], 16) / 255.0, int(hc[4:6], 16) / 255.0)

    def _y(self, y_top):
        """Convierte coordenada Y desde arriba (top-down) a coordenada PDF (bottom-up)."""
        return self.H - float(y_top)

    def rect(self, x, y_top, w, h, fill=None, stroke=None, lw=0.7):
        cmds = []
        if fill:
            r, g, b = self._rgb(fill)
            cmds.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke:
            r, g, b = self._rgb(stroke)
            cmds.append(f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w")
        y_pdf = self._y(y_top + h)
        op = "B" if (fill and stroke) else ("f" if fill else "S")
        cmds.append(f"{x:.2f} {y_pdf:.2f} {w:.2f} {h:.2f} re {op}")
        self._cur.append(" ".join(cmds))

    def line(self, x1, y1_top, x2, y2_top, color="#cbd5e1", lw=0.7):
        r, g, b = self._rgb(color)
        self._cur.append(
            f"{r:.3f} {g:.3f} {b:.3f} RG {lw:.2f} w {x1:.2f} {self._y(y1_top):.2f} m {x2:.2f} {self._y(y2_top):.2f} l S"
        )

    def text(self, x, y_top, txt, size=10, bold=False, color="#0f172a", max_chars=None):
        s = str(txt or "")
        if max_chars and len(s) > max_chars:
            s = s[: max_chars - 2] + ".."
        safe = self._clean(s)
        font = "F2" if bold else "F1"
        r, g, b = self._rgb(color)
        self._cur.append(
            f"BT /{font} {size:.1f} Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 {x:.2f} {self._y(y_top):.2f} Tm ({safe}) Tj ET"
        )

    def text_wrapped(self, x, y_top, txt, max_chars=85, size=9.5, line_h=13, bold=False, color="#334155"):
        words = str(txt or "").split()
        lines, cur = [], ""
        for w in words:
            if len(cur) + len(w) + (1 if cur else 0) <= max_chars:
                cur = (cur + " " + w).strip()
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        y = y_top
        for ln in (lines or ["-"]):
            self.text(x, y, ln, size=size, bold=bold, color=color)
            y += line_h
        return y

    def draw_qr(self, x, y_top, size_pt, payload_text):
        mat = qr_encode_matrix(payload_text)
        n = len(mat)
        self.rect(x, y_top, size_pt, size_pt, fill="#ffffff", stroke="#cbd5e1", lw=0.6)
        pad = size_pt * 0.08
        mod = (size_pt - 2 * pad) / float(n)
        cmds = ["0.059 0.090 0.165 rg"]
        for r_i, row in enumerate(mat):
            for c_i, v in enumerate(row):
                if v:
                    rx = x + pad + c_i * mod
                    ry = self._y(y_top + pad + (r_i + 1) * mod)
                    cmds.append(f"{rx:.2f} {ry:.2f} {mod + 0.05:.2f} {mod + 0.05:.2f} re f")
        self._cur.append("\n".join(cmds))

    def draw_header(self, title, subtitle, badge_right=""):
        self.rect(0, 0, self.W, 74, fill="#0f294a")
        self.rect(0, 74, self.W, 4, fill="#0284c7")
        self.text(36, 30, title, size=16, bold=True, color="#ffffff")
        self.text(36, 50, subtitle, size=9.5, bold=False, color="#cbd5e1")
        if badge_right:
            self.rect(self.W - 168, 20, 132, 26, fill="#0284c7")
            self.text(self.W - 158, 36, badge_right, size=9.0, bold=True, color="#ffffff", max_chars=24)

    def draw_footer(self, left_txt="Energy & Control — Portal Inteligente de Mantenimiento"):
        tot = len(self.pages)
        for idx, p_cmds in enumerate(self.pages, start=1):
            r, g, b = self._rgb("#64748b")
            p_cmds.append(f"0.800 0.835 0.882 RG 0.6 w 36 38 m {self.W - 36:.2f} 38 l S")
            p_cmds.append(
                f"BT /F1 8.0 Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 36 24 Tm ({self._clean(left_txt)}) Tj ET"
            )
            p_cmds.append(
                f"BT /F1 8.0 Tf {r:.3f} {g:.3f} {b:.3f} rg 1 0 0 1 {self.W - 95:.2f} 24 Tm (Pag. {idx} / {tot}) Tj ET"
            )

    def to_bytes(self):
        # Construir estructura PDF 1.4 válida
        objs = []
        # 1: Catalog, 2: Pages, 3: Font F1 (Helvetica), 4: Font F2 (Helvetica-Bold)
        page_obj_ids = []
        next_id = 5
        for _ in self.pages:
            page_obj_ids.append(next_id)
            next_id += 2  # page + content stream

        objs.append((1, b"<< /Type /Catalog /Pages 2 0 R >>"))
        kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids).encode("ascii")
        objs.append((2, b"<< /Type /Pages /Kids [ " + kids_str + b" ] /Count " + str(len(self.pages)).encode("ascii") + b" >>"))
        objs.append((3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"))
        objs.append((4, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"))

        for idx, cmds in enumerate(self.pages):
            pid = page_obj_ids[idx]
            cid = pid + 1
            stream_data = "\n".join(cmds).encode("cp1252", errors="ignore")
            page_dict = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.W:.2f} {self.H:.2f}] "
                f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {cid} 0 R >>"
            ).encode("ascii")
            stream_obj = (
                f"<< /Length {len(stream_data)} >>\nstream\n".encode("ascii")
                + stream_data
                + b"\nendstream"
            )
            objs.append((pid, page_dict))
            objs.append((cid, stream_obj))

        out = io.BytesIO()
        out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = {0: 0}
        for oid, content in objs:
            offsets[oid] = out.tell()
            out.write(f"{oid} 0 obj\n".encode("ascii"))
            out.write(content)
            out.write(b"\nendobj\n")

        xref_pos = out.tell()
        n_objs = len(objs) + 1
        out.write(f"xref\n0 {n_objs}\n".encode("ascii"))
        out.write(b"0000000000 65535 f \n")
        for oid in range(1, n_objs):
            out.write(f"{offsets[oid]:010d} 00000 n \n".encode("ascii"))
        out.write(
            f"trailer\n<< /Size {n_objs} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return out.getvalue()


def build_pdf_reporte_ejecutivo(
    anio,
    mes,
    kpis,
    top_criticos=None,
    fallas_por_tipo=None,
    resumen_areas_pmp=None,
    malos_actores=None,
    repuestos_bajos=None,
):
    """Genera un Reporte Ejecutivo Mensual en PDF (1 clic) listo para comité gerencial."""
    from datetime import datetime as _dt
    pdf = _SimplePDF()
    pdf.draw_header(
        "REPORTE EJECUTIVO DE MANTENIMIENTO",
        f"Periodo evaluado: {mes} {anio}   |   Generado: {_dt.now().strftime('%d/%m/%Y %H:%M')}",
        badge_right=f"KPI GLOBAL: {kpis.get('desempeno_general', 0)}%"
    )

    y = 96
    pdf.text(36, y, "1. INDICADORES CLAVE DE DESEMPEÑO (KPIs)", size=11, bold=True, color="#0f294a")
    y += 12

    cards = [
        ("DISPONIBILIDAD", f"{kpis.get('disponibilidad', 0)}%", "#0284c7"),
        ("CUMPLIMIENTO PMP", f"{kpis.get('pmp', 0)}%", "#10b981"),
        ("MTTR REAL", f"{kpis.get('mttr', 0)} hrs", "#f59e0b"),
        ("MTBF", f"{kpis['mtbf']} hrs" if kpis.get("mtbf") is not None else "N/A", "#0f294a"),
        ("MTTF", f"{kpis['mttf']} hrs" if kpis.get("mttf") is not None else "N/A", "#0ea5e9"),
        ("BACKLOG PEND.", f"{kpis.get('backlog', 0)} OT", "#ef4444" if kpis.get("backlog", 0) > 0 else "#10b981"),
    ]
    cw, ch, gap = 166, 52, 12
    for idx, (lbl, val, acc) in enumerate(cards):
        row_i = idx // 3
        col_i = idx % 3
        cx = 36 + col_i * (cw + gap)
        cy = y + row_i * (ch + 10)
        pdf.rect(cx, cy, cw, ch, fill="#f8fafc", stroke="#cbd5e1", lw=0.7)
        pdf.rect(cx, cy, cw, 3.5, fill=acc)
        pdf.text(cx + 10, cy + 18, lbl, size=7.8, bold=True, color="#64748b")
        pdf.text(cx + 10, cy + 39, val, size=14.5, bold=True, color="#0f172a")

    y += 2 * (ch + 10) + 10
    pdf.rect(36, y, 523, 30, fill="#eff6ff", stroke="#93c5fd", lw=0.7)
    pdf.text(
        46, y + 19,
        f"Carga: Prev {kpis.get('prev_pct', 0)}% | Corr {kpis.get('corr_pct', 0)}% | Mejora {kpis.get('mej_pct', 0)}%   |   "
        f"Score PMP: {kpis.get('score_prev', 0)}%   |   Score MTTR: {kpis.get('score_mttr', 0)}%",
        size=9.2, bold=True, color="#0f294a"
    )
    y += 48

    # 2. Cumplimiento PMP por Área
    if resumen_areas_pmp:
        pdf.text(36, y, f"2. CUMPLIMIENTO PREVENTIVO POR ÁREA ({mes} {anio})", size=11, bold=True, color="#0f294a")
        y += 10
        cols_w = [195, 80, 80, 80, 88]
        hdrs = ["Área Operativa", "Programados", "Realizados", "Correctivos", "Cumplimiento"]
        pdf.rect(36, y, sum(cols_w), 20, fill="#0f294a")
        cx = 36
        for h_t, w_c in zip(hdrs, cols_w):
            pdf.text(cx + 6, y + 13, h_t, size=8.5, bold=True, color="#ffffff")
            cx += w_c
        y += 20
        for r_idx, ar in enumerate(resumen_areas_pmp[:12]):
            if y > 760:
                pdf.new_page()
                y = 48
            bg = "#f8fafc" if r_idx % 2 == 1 else "#ffffff"
            pdf.rect(36, y, sum(cols_w), 17, fill=bg, stroke="#e2e8f0", lw=0.4)
            vals = [ar["area"], str(ar["prog"]), str(ar["real"]), str(ar["corr"]), ar["pct_txt"]]
            cx = 36
            for v_t, w_c in zip(vals, cols_w):
                pdf.text(cx + 6, y + 12, v_t, size=8.3, color="#1e293b", max_chars=30)
                cx += w_c
            y += 17
        y += 16

    # 3. Top Equipos Críticos & Distribución por Tipo de Falla
    if y > 620:
        pdf.new_page()
        y = 48
    pdf.text(36, y, "3. TOP EQUIPOS CRÍTICOS Y DISTRIBUCIÓN DE AVERÍAS", size=11, bold=True, color="#0f294a")
    y += 12

    if top_criticos:
        cols_w = [145, 175, 65, 78, 60]
        hdrs = ["Área", "Equipo", "Averías", "T. Detenido", "Impacto"]
        pdf.rect(36, y, sum(cols_w), 20, fill="#1e293b")
        cx = 36
        for h_t, w_c in zip(hdrs, cols_w):
            pdf.text(cx + 6, y + 13, h_t, size=8.5, bold=True, color="#ffffff")
            cx += w_c
        y += 20
        for r_idx, it in enumerate(top_criticos[:6]):
            bg = "#f8fafc" if r_idx % 2 == 1 else "#ffffff"
            pdf.rect(36, y, sum(cols_w), 17, fill=bg, stroke="#e2e8f0", lw=0.4)
            vals = [it["Área"], it["Equipo"], str(it["Averías"]), f"{it['T. Detenido']:.1f} hrs", it["Impacto"]]
            cx = 36
            for v_t, w_c in zip(vals, cols_w):
                pdf.text(cx + 6, y + 12, v_t, size=8.3, color="#1e293b", max_chars=28)
                cx += w_c
            y += 17
    else:
        pdf.text(36, y + 10, "Sin averías correctivas registradas en el periodo evaluado.", size=9.0, color="#64748b")
        y += 20

    y += 14
    if fallas_por_tipo:
        pdf.text(36, y, "Distribución por Modo de Falla:", size=9.5, bold=True, color="#334155")
        y += 10
        max_c = max(fallas_por_tipo.values()) or 1
        for tipo_f, cant in sorted(fallas_por_tipo.items(), key=lambda x: -x[1]):
            pdf.text(36, y + 9, f"{tipo_f}", size=8.5, bold=True, color="#1e293b", max_chars=18)
            bar_w = max(8.0, (cant / max_c) * 320.0)
            pdf.rect(145, y + 1, 320, 10, fill="#e2e8f0")
            pdf.rect(145, y + 1, bar_w, 10, fill="#0284c7")
            pdf.text(475, y + 9, f"{cant} falla(s)", size=8.5, bold=True, color="#475569")
            y += 16
        y += 10

    # 4. Malos Actores (Reincidencia) y Repuestos en Stock Bajo
    if malos_actores or repuestos_bajos:
        if y > 640:
            pdf.new_page()
            y = 48
        pdf.text(36, y, "4. ALERTAS DE REINCIDENCIA (MALOS ACTORES) Y REPUESTOS CRÍTICOS", size=11, bold=True, color="#0f294a")
        y += 14
        if malos_actores:
            for ma in malos_actores[:5]:
                if y > 760:
                    pdf.new_page()
                    y = 48
                pdf.rect(36, y, 523, 28, fill="#fef2f2", stroke="#fecaca", lw=0.6)
                pdf.text(44, y + 11, f"REINCIDENTE: {ma['equipo']} ({ma['area']}) - {ma['averias']} fallas / {ma['tiempo_hrs']} hrs | Modo: {ma['modo_predominante']}", size=8.4, bold=True, color="#991b1b", max_chars=96)
                pdf.text(44, y + 22, f"Accion sugerida: {ma['recomendacion_pm']}", size=8.0, color="#7f1d1d", max_chars=100)
                y += 33
        if repuestos_bajos:
            y += 6
            pdf.text(36, y, f"Repuestos bajo stock mínimo ({len(repuestos_bajos)} ítem(s) requieren requisición):", size=9.2, bold=True, color="#b45309")
            y += 12
            for rep in repuestos_bajos[:6]:
                if y > 765:
                    pdf.new_page()
                    y = 48
                pdf.text(44, y, f"- [{rep['codigo']}] {rep['nombre']}: Actual {rep['stock_actual']:g} {rep['unidad']} / Mínimo {rep['stock_minimo']:g} {rep['unidad']}", size=8.3, color="#334155", max_chars=98)
                y += 13

    pdf.draw_footer()
    return pdf.to_bytes()


def build_pdf_comprobante_checklist(exec_record, plan_item=None):
    """Genera un Comprobante Digital de Mantenimiento Preventivo en PDF listo para auditoría."""
    pdf = _SimplePDF()
    pdf.draw_header(
        "COMPROBANTE DE MANTENIMIENTO PREVENTIVO",
        f"Registro de Auditoría Digital   |   Ejecutado: {exec_record.get('fecha_ejecucion', '')}",
        badge_right=f"RESULTADO: {exec_record.get('resultado', 'Conforme').upper()}"
    )

    y = 94
    pdf.rect(36, y, 523, 72, fill="#f8fafc", stroke="#cbd5e1", lw=0.8)
    pdf.text(46, y + 16, f"Equipo / Activo: {exec_record.get('equipo', '')}", size=10.5, bold=True, color="#0f172a", max_chars=65)
    pdf.text(400, y + 16, f"Código: {exec_record.get('codigo_equipo') or 'N/A'}", size=9.5, bold=True, color="#0284c7")
    pdf.text(46, y + 34, f"Área / Sala: {exec_record.get('area', '')} — {exec_record.get('sala') or 'General'}", size=9.2, color="#334155")
    pdf.text(400, y + 34, f"Ticket OT: {exec_record.get('ticket_codigo') or 'Plan Directo'}", size=9.2, color="#334155")
    pdf.text(46, y + 52, f"Tipo de PM: {exec_record.get('tipo_pm', '')} ({exec_record.get('mes', '')} {exec_record.get('anio', '')})", size=9.2, color="#334155")
    pdf.text(400, y + 52, f"Técnico: {exec_record.get('tecnico', '')}", size=9.2, bold=True, color="#0f294a")

    y += 88
    if plan_item and plan_item.get("estado_handover"):
        pdf.rect(36, y, 523, 26, fill="#eff6ff", stroke="#93c5fd", lw=0.6)
        pdf.text(
            46, y + 16,
            f"Handover: {plan_item.get('estado_handover')}  |  Espera Prod.: {plan_item.get('espera_prod_hrs', 0)} h  |  Ejecución Real: {plan_item.get('ejecucion_real_hrs', 0)} h",
            size=8.6, bold=True, color="#1d4ed8"
        )
        y += 38

    pdf.text(36, y, f"CHECKLIST EJECUTADO: {exec_record.get('titulo_checklist', 'Mantenimiento Preventivo')}", size=10.5, bold=True, color="#0f294a")
    y += 12

    cols_w = [28, 305, 72, 118]
    hdrs = ["#", "Actividad / Punto de Inspección", "Estado", "Medición / Nota"]
    pdf.rect(36, y, sum(cols_w), 20, fill="#0f294a")
    cx = 36
    for h_t, w_c in zip(hdrs, cols_w):
        pdf.text(cx + 5, y + 13, h_t, size=8.5, bold=True, color="#ffffff")
        cx += w_c
    y += 20

    resps = exec_record.get("respuestas") or []
    for idx_r, r_it in enumerate(resps, start=1):
        if y > 745:
            pdf.new_page()
            y = 48
        bg = "#f8fafc" if idx_r % 2 == 0 else "#ffffff"
        pdf.rect(36, y, sum(cols_w), 20, fill=bg, stroke="#e2e8f0", lw=0.4)
        est_r = r_it.get("estado", "OK")
        col_est = "#15803d" if est_r == "OK" else ("#b45309" if est_r == "Observación" else "#64748b")
        pdf.text(41, y + 13, str(idx_r), size=8.2, bold=True, color="#475569")
        pdf.text(69, y + 13, r_it.get("tarea", ""), size=8.0, color="#1e293b", max_chars=58)
        pdf.text(374, y + 13, est_r, size=8.2, bold=True, color=col_est)
        pdf.text(446, y + 13, r_it.get("nota", "-") or "-", size=7.8, color="#475569", max_chars=24)
        y += 20

    reps_usados = exec_record.get("repuestos") or []
    if reps_usados:
        y += 16
        pdf.text(36, y, "REPUESTOS Y CONSUMIBLES UTILIZADOS", size=10.0, bold=True, color="#0f294a")
        y += 12
        for ru in reps_usados:
            pdf.text(44, y, f"- {ru.get('nombre', '')} ({ru.get('codigo', '')}): {ru.get('cantidad', 0)} {ru.get('unidad', 'Und')}", size=8.5, color="#334155")
            y += 13

    if exec_record.get("observaciones"):
        y += 12
        pdf.text(36, y, "OBSERVACIONES GENERALES:", size=9.5, bold=True, color="#0f294a")
        y += 12
        y = pdf.text_wrapped(36, y, exec_record["observaciones"], max_chars=96, size=8.6, line_h=12)

    # Bloque de Firma Digital
    if y > 720:
        pdf.new_page()
        y = 60
    y += 22
    pdf.rect(36, y, 250, 56, fill="#f8fafc", stroke="#94a3b8", lw=0.7)
    pdf.text(46, y + 16, "FIRMA DIGITAL TÉCNICO EJECUTOR", size=7.8, bold=True, color="#64748b")
    pdf.text(46, y + 34, exec_record.get("firma_digital") or exec_record.get("tecnico", ""), size=11.0, bold=True, color="#0f294a")
    pdf.text(46, y + 48, f"Sello temporal: {exec_record.get('fecha_ejecucion', '')}", size=7.8, color="#475569")

    pdf.rect(309, y, 250, 56, fill="#f8fafc", stroke="#94a3b8", lw=0.7)
    pdf.text(319, y + 16, "RECEPCIÓN CONFORME PRODUCCIÓN / CALIDAD", size=7.8, bold=True, color="#64748b")
    pdf.line(325, y + 38, 540, y + 38, color="#94a3b8", lw=0.6)
    pdf.text(319, y + 49, "Nombre y Firma Supervisor", size=7.8, color="#475569")

    pdf.draw_footer()
    return pdf.to_bytes()


def build_pdf_etiquetas_qr(lista_equipos, base_url, modo="ticket"):
    """
    Genera una hoja PDF imprimible con etiquetas QR vectoriales (3 columnas x 4 filas por página)
    listas para recortar/pegar en las máquinas de planta.
    """
    import urllib.parse
    pdf = _SimplePDF()
    etiqueta_modo = "ESCANEA PARA REPORTAR FALLA" if modo == "ticket" else "ESCANEA PARA VER HOJA DE VIDA"
    pdf.draw_header(
        "ETIQUETAS QR DE ACTIVOS DE PLANTA",
        f"Total activos: {len(lista_equipos)}   |   Acción QR: {etiqueta_modo}",
        badge_right="LISTO PARA IMPRIMIR"
    )

    cols, rows_per_page = 3, 4
    card_w, card_h = 168.0, 166.0
    gap_x, gap_y = 11.0, 12.0
    start_x, start_y = 35.0, 92.0

    for idx, eq in enumerate(lista_equipos):
        pos_in_page = idx % (cols * rows_per_page)
        if idx > 0 and pos_in_page == 0:
            pdf.new_page()
            pdf.draw_header(
                "ETIQUETAS QR DE ACTIVOS DE PLANTA (CONT.)",
                f"Total activos: {len(lista_equipos)}   |   Acción QR: {etiqueta_modo}",
                badge_right="LISTO PARA IMPRIMIR"
            )
        r_i = pos_in_page // cols
        c_i = pos_in_page % cols
        x = start_x + c_i * (card_w + gap_x)
        y = start_y + r_i * (card_h + gap_y)

        params = urllib.parse.urlencode({
            "qr_modo": modo,
            "area": eq.get("area", ""),
            "sala": eq.get("sala", ""),
            "equipo": eq.get("nombre", ""),
            "codigo": eq.get("codigo", ""),
        })
        url_qr = f"{base_url.rstrip('/')}/?{params}"

        pdf.rect(x, y, card_w, card_h, fill="#ffffff", stroke="#0f294a", lw=1.0)
        pdf.rect(x, y, card_w, 20, fill="#0f294a")
        pdf.text(x + 6, y + 13, eq.get("codigo") or eq.get("area", "ACTIVO"), size=8.4, bold=True, color="#ffffff", max_chars=24)

        qr_sz = 92.0
        pdf.draw_qr(x + (card_w - qr_sz) / 2.0, y + 25, qr_sz, url_qr)

        pdf.text(x + 6, y + 130, eq.get("nombre", ""), size=8.4, bold=True, color="#0f172a", max_chars=26)
        pdf.text(x + 6, y + 143, f"{eq.get('area', '')} - {eq.get('sala') or 'General'}", size=7.3, color="#475569", max_chars=30)
        pdf.rect(x + 5, y + 149, card_w - 10, 12, fill="#e0f2fe")
        pdf.text(x + 12, y + 158, etiqueta_modo, size=6.6, bold=True, color="#0369a1", max_chars=32)

    pdf.draw_footer()
    return pdf.to_bytes()


def build_pdf_hoja_vida_equipo(hoja_vida, qr_url_ticket=""):
    """Genera la Hoja de Vida Digital de un equipo en PDF para auditorías."""
    from datetime import datetime as _dt
    pdf = _SimplePDF()
    pdf.draw_header(
        f"HOJA DE VIDA DE ACTIVO: {hoja_vida.get('equipo', '')}",
        f"Área: {hoja_vida.get('area', '')}  |  Código: {hoja_vida.get('codigo_equipo') or 'N/A'}  |  Generado: {_dt.now().strftime('%d/%m/%Y')}",
        badge_right=f"AVERÍAS: {hoja_vida.get('total_averias', 0)}"
    )

    y = 94
    pdf.rect(36, y, 408, 92, fill="#f8fafc", stroke="#cbd5e1", lw=0.8)
    pdf.text(46, y + 18, "RESUMEN CLÍNICO DEL EQUIPO", size=10, bold=True, color="#0f294a")
    pdf.text(46, y + 36, f"Total averías registradas: {hoja_vida.get('total_averias', 0)}", size=9.2, color="#1e293b")
    pdf.text(46, y + 52, f"Horas acumuladas de parada: {hoja_vida.get('horas_parada', 0)} hrs", size=9.2, color="#1e293b")
    pdf.text(46, y + 68, f"Checklists PM ejecutados: {len(hoja_vida.get('checklists') or [])}   |   Análisis RCA (5 Porqués): {len(hoja_vida.get('rcas') or [])}", size=9.2, color="#1e293b")
    pdf.text(46, y + 83, f"Repuestos críticos vinculados: {len(hoja_vida.get('repuestos') or [])}", size=9.2, color="#1e293b")

    if qr_url_ticket:
        pdf.draw_qr(456, y, 92, qr_url_ticket)

    y += 108
    # Historial de Fallas
    pdf.text(36, y, "1. HISTORIAL DE FALLAS CORRECTIVAS", size=10.5, bold=True, color="#0f294a")
    y += 12
    fallas = hoja_vida.get("fallas") or []
    if fallas:
        for f in fallas[:10]:
            if y > 760:
                pdf.new_page(); y = 48
            pdf.text(42, y, f"- {f.get('mes','')} {f.get('anio','')}: {f.get('detalle','')} | {f.get('tiempo',0)} hrs ({f.get('impacto','')})", size=8.5, color="#334155", max_chars=96)
            y += 13
    else:
        pdf.text(42, y, "Sin averías correctivas registradas.", size=8.5, color="#64748b")
        y += 14

    y += 10
    # Últimos Checklists PM
    pdf.text(36, y, "2. MANTENIMIENTOS PREVENTIVOS Y CHECKLISTS EJECUTADOS", size=10.5, bold=True, color="#0f294a")
    y += 12
    chks = hoja_vida.get("checklists") or []
    if chks:
        for ch in chks[:8]:
            if y > 760:
                pdf.new_page(); y = 48
            pdf.text(42, y, f"- {ch.get('fecha_ejecucion','')} | {ch.get('tipo_pm','')} | Técnico: {ch.get('tecnico','')} | Resultado: {ch.get('resultado','')}", size=8.5, color="#334155", max_chars=96)
            y += 13
    else:
        pdf.text(42, y, "Aún no hay checklists digitales completados para este equipo.", size=8.5, color="#64748b")
        y += 14

    y += 10
    # Próximos PMs
    pdf.text(36, y, "3. PROGRAMACIÓN PREVENTIVA VIGENTE", size=10.5, bold=True, color="#0f294a")
    y += 12
    pms = hoja_vida.get("plan_items") or []
    if pms:
        for pm in pms[:10]:
            if y > 760:
                pdf.new_page(); y = 48
            f_str = pm.get("fecha_programada") or f"{pm.get('mes','')} {pm.get('anio','')}"
            pdf.text(42, y, f"- {f_str} | {pm.get('tipo_pm','')} | Estado: {pm.get('estado','')} | Técnico: {pm.get('tecnico_slot') or 'Por asignar'}", size=8.5, color="#334155", max_chars=96)
            y += 13
    else:
        pdf.text(42, y, "Sin actividades futuras registradas en el Plan Anual.", size=8.5, color="#64748b")

    pdf.draw_footer()
    return pdf.to_bytes()


def build_pdf_requisicion_compra(repuestos_bajos):
    """Genera una Requisición Automática de Compra en PDF para repuestos en stock bajo/crítico."""
    from datetime import datetime as _dt
    pdf = _SimplePDF()
    pdf.draw_header(
        "REQUISICIÓN AUTOMÁTICA DE REPUESTOS CRÍTICOS",
        f"Generada por Stock Mínimo   |   Fecha: {_dt.now().strftime('%d/%m/%Y %H:%M')}",
        badge_right=f"ÍTEMS: {len(repuestos_bajos)}"
    )
    y = 96
    cols_w = [72, 185, 58, 55, 62, 91]
    hdrs = ["Código", "Descripción del Repuesto", "Actual", "Mínimo", "A Pedir", "Costo Est."]
    pdf.rect(36, y, sum(cols_w), 20, fill="#0f294a")
    cx = 36
    for h_t, w_c in zip(hdrs, cols_w):
        pdf.text(cx + 5, y + 13, h_t, size=8.5, bold=True, color="#ffffff")
        cx += w_c
    y += 20

    total_est = 0.0
    for idx, rep in enumerate(repuestos_bajos):
        if y > 750:
            pdf.new_page(); y = 48
        pedir = max(1.0, round(max(rep["stock_minimo"] * 2.0 - rep["stock_actual"], rep["stock_minimo"]), 1))
        sub = round(pedir * float(rep.get("costo_unitario") or 0.0), 2)
        total_est += sub
        bg = "#f8fafc" if idx % 2 == 1 else "#ffffff"
        pdf.rect(36, y, sum(cols_w), 18, fill=bg, stroke="#e2e8f0", lw=0.4)
        vals = [
            rep["codigo"],
            rep["nombre"],
            f"{rep['stock_actual']:g} {rep['unidad']}",
            f"{rep['stock_minimo']:g}",
            f"{pedir:g} {rep['unidad']}",
            f"${sub:,.2f}" if sub > 0 else "Por cotizar",
        ]
        cx = 36
        for v_t, w_c in zip(vals, cols_w):
            pdf.text(cx + 5, y + 12, v_t, size=8.2, color="#1e293b", max_chars=34)
            cx += w_c
        y += 18

    y += 14
    pdf.rect(36, y, 523, 28, fill="#eff6ff", stroke="#93c5fd", lw=0.7)
    pdf.text(46, y + 18, f"TOTAL ESTIMADO DE REPOSICIÓN: ${total_est:,.2f}", size=10.5, bold=True, color="#0f294a")
    pdf.draw_footer()
    return pdf.to_bytes()


def build_excel_requisicion_repuestos(repuestos_bajos):
    """Genera una Requisición de Compra profesional en Excel (.xlsx) con fórmulas de subtotal y total."""
    from datetime import datetime as _dt
    wb = Workbook()
    ws = wb.active
    ws.title = "Requisicion_Compra"

    fill_navy = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    fill_sub = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
    fill_warn = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
    font_white = Font(color="FFFFFF", bold=True, size=10)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    ws.merge_cells("A1:I1")
    ws["A1"] = f"REQUISICIÓN AUTOMÁTICA DE COMPRA — REPUESTOS CRÍTICOS ({_dt.now().strftime('%d/%m/%Y')})"
    ws["A1"].fill = fill_navy
    ws["A1"].font = Font(color="FFFFFF", bold=True, size=12)
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 26

    headers = ["Código", "Descripción", "Categoría", "Unidad", "Stock Actual", "Stock Mínimo", "Cant. Sugerida", "Costo Unit. ($)", "Subtotal ($)"]
    ws.append(headers)
    for col_i in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_i)
        cell.fill = fill_sub
        cell.font = Font(color="0F294A", bold=True, size=10)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border

    row_num = 3
    for rep in repuestos_bajos:
        pedir = max(1.0, round(max(rep["stock_minimo"] * 2.0 - rep["stock_actual"], rep["stock_minimo"]), 1))
        ws.append([
            rep["codigo"], rep["nombre"], rep.get("categoria", ""), rep.get("unidad", "Und"),
            rep["stock_actual"], rep["stock_minimo"], pedir,
            float(rep.get("costo_unitario") or 0.0),
            f"=G{row_num}*H{row_num}",
        ])
        for c_i in range(1, 10):
            cl = ws.cell(row=row_num, column=c_i)
            cl.border = border
            if c_i in (1, 4, 5, 6, 7):
                cl.alignment = Alignment(horizontal="center")
            if c_i == 5 and rep["stock_actual"] <= 0:
                cl.fill = fill_warn
            if c_i in (8, 9):
                cl.number_format = "#,##0.00"
        row_num += 1

    ws.cell(row=row_num, column=8, value="TOTAL ($)").font = Font(bold=True, color="0F294A")
    tot_c = ws.cell(row=row_num, column=9, value=f"=SUM(I3:I{max(3, row_num - 1)})" if repuestos_bajos else 0)
    tot_c.font = Font(bold=True, color="0F294A")
    tot_c.number_format = "#,##0.00"
    tot_c.fill = fill_sub
    tot_c.border = border

    widths = [15, 36, 18, 10, 14, 14, 15, 15, 16]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A3"

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def build_pdf_acta_resguardo_herramientas(
    tecnico_info,
    items_caja,
    version_acta=1,
    moneda_sim="$",
    supervisor_nombre="",
):
    """
    Genera un Acta Formal de Entrega y Resguardo de Caja de Herramientas Fija en PDF
    lista para imprimir, firmar por el técnico y el supervisor, y volver a subir al portal.
    """
    from datetime import datetime as _dt
    pdf = _SimplePDF()
    tec_nom = (tecnico_info or {}).get("nombre") or "Técnico de Mantenimiento"
    cod_emp = (tecnico_info or {}).get("codigo_empleado") or "N/A"
    esp = (tecnico_info or {}).get("especialidad") or "Mantenimiento"
    turno = (tecnico_info or {}).get("turno") or "Diurno"
    f_ing = (tecnico_info or {}).get("fecha_ingreso") or "-"
    fecha_hoy = _dt.now().strftime("%d/%m/%Y %H:%M")

    pdf.draw_header(
        "ACTA DE RESGUARDO DE HERRAMIENTAS",
        f"Dotación Fija Personal de Mantenimiento  |  Emitido: {fecha_hoy}",
        badge_right=f"FOR-HER-01  v{int(version_acta)}",
    )

    y = 92
    # Bloque de datos del técnico
    total_items = len(items_caja or [])
    total_unid = sum(float(i.get("cantidad") or 1.0) for i in (items_caja or []))
    valor_total = sum(float(i.get("cantidad") or 1.0) * float(i.get("valor_unitario") or 0.0) for i in (items_caja or []))

    pdf.rect(36, y, 523, 74, fill="#f8fafc", stroke="#cbd5e1", lw=0.8)
    pdf.text(46, y + 16, f"Técnico Responsable: {tec_nom}", size=10.5, bold=True, color="#0f172a", max_chars=52)
    pdf.text(392, y + 16, f"Cód. Empleado: {cod_emp}", size=9.2, bold=True, color="#0284c7", max_chars=24)
    pdf.text(46, y + 34, f"Especialidad: {esp}   |   Turno: {turno}", size=9.0, color="#334155", max_chars=58)
    pdf.text(392, y + 34, f"Fecha Ingreso: {f_ing}", size=9.0, color="#334155", max_chars=24)
    pdf.text(46, y + 52, f"Ítems en Caja Fija: {total_items} ({total_unid:g} pzas/jgos)", size=9.2, bold=True, color="#0f294a")
    pdf.text(392, y + 52, f"Valor Custodia: {moneda_sim}{valor_total:,.2f}", size=9.5, bold=True, color="#0f294a")
    pdf.text(46, y + 66, f"Versión de Acta: v{int(version_acta)}   |   Fecha de emisión: {fecha_hoy}", size=8.0, color="#64748b")
    y += 88

    # Tabla de herramientas asignadas
    pdf.text(36, y, "1. DETALLE DE HERRAMIENTAS E INSTRUMENTOS ASIGNADOS A CAJA FIJA", size=10.0, bold=True, color="#0f294a")
    y += 12

    cols_w = [24, 62, 168, 108, 36, 62, 63]
    headers = ["#", "Código", "Herramienta / Descripción", "Marca / Serie", "Cant.", "Estado", f"Valor ({moneda_sim})"]

    def _draw_table_header(y_pos):
        pdf.rect(36, y_pos, sum(cols_w), 20, fill="#0f294a")
        cx = 36
        for w_c, h_t in zip(cols_w, headers):
            pdf.text(cx + 4, y_pos + 13, h_t, size=8.0, bold=True, color="#ffffff")
            cx += w_c
        return y_pos + 20

    y = _draw_table_header(y)
    for idx_i, it in enumerate(items_caja or [], start=1):
        if y > 745:
            pdf.new_page()
            pdf.draw_header(
                "ACTA DE RESGUARDO DE HERRAMIENTAS (CONT.)",
                f"Técnico: {tec_nom}  |  Versión v{int(version_acta)}",
                badge_right=f"FOR-HER-01  v{int(version_acta)}",
            )
            y = _draw_table_header(92)
        bg = "#ffffff" if idx_i % 2 == 1 else "#f8fafc"
        pdf.rect(36, y, sum(cols_w), 19, fill=bg, stroke="#e2e8f0", lw=0.4)
        cant_v = float(it.get("cantidad") or 1.0)
        val_sub = cant_v * float(it.get("valor_unitario") or 0.0)
        mm_s = (it.get("marca_modelo") or "").strip()
        ser_s = (it.get("num_serie") or "").strip()
        marca_serie = f"{mm_s} / {ser_s}" if (mm_s and ser_s) else (mm_s or ser_s or "-")
        vals_r = [
            str(idx_i),
            it.get("codigo") or "-",
            it.get("nombre") or "-",
            marca_serie,
            f"{cant_v:g}",
            it.get("estado") or "Conforme",
            f"{val_sub:,.2f}",
        ]
        max_cs = [4, 12, 34, 21, 7, 13, 12]
        cx = 36
        for w_c, v_t, mc in zip(cols_w, vals_r, max_cs):
            pdf.text(cx + 4, y + 12.5, v_t, size=7.8, color="#1e293b", max_chars=mc)
            cx += w_c
        y += 19

    # Fila total valor custodia
    pdf.rect(36, y, sum(cols_w), 21, fill="#e0f2fe", stroke="#7dd3fc", lw=0.7)
    pdf.text(44, y + 14, f"TOTAL HERRAMIENTAS BAJO CUSTODIA: {total_items} ítem(s)  ({total_unid:g} unidades)", size=8.5, bold=True, color="#0f294a")
    pdf.text(432, y + 14, f"TOTAL: {moneda_sim}{valor_total:,.2f}", size=9.0, bold=True, color="#0f294a")
    y += 32

    clausula = (
        f"Yo, {tec_nom}, declaro recibir de conformidad y en buen estado de funcionamiento todas las "
        "herramientas e instrumentos detallados en la presente acta, asignados de forma fija a mi caja de "
        "trabajo mientras preste servicios en la empresa. Me comprometo a utilizarlas exclusivamente para "
        "labores autorizadas, velar por su resguardo, notificar de inmediato cualquier daño por desgaste "
        "o extravío, someter esta dotación a los arqueos periódicos que realice la Supervisión de "
        "Mantenimiento y devolverlas íntegramente al momento de cambio de puesto o desvinculación laboral."
    )
    # Calcular altura dinámica exacta del recuadro según las líneas reales del texto
    _cl_words = clausula.split()
    _cl_lines, _cl_cur = [], ""
    for _w in _cl_words:
        if len(_cl_cur) + len(_w) + (1 if _cl_cur else 0) <= 96:
            _cl_cur = (_cl_cur + " " + _w).strip()
        else:
            if _cl_cur:
                _cl_lines.append(_cl_cur)
            _cl_cur = _w
    if _cl_cur:
        _cl_lines.append(_cl_cur)
    _cl_line_h = 11.5
    _cl_box_h = max(76.0, 24.0 + max(0, len(_cl_lines) - 1) * _cl_line_h)

    # Cláusula de responsabilidad y firmas (saltar página si no cabe completa antes del pie)
    if y + 13 + _cl_box_h + 16 + 76 > 790:
        pdf.new_page()
        pdf.draw_header(
            "ACTA DE RESGUARDO DE HERRAMIENTAS (FIRMAS)",
            f"Técnico: {tec_nom}  |  Versión v{int(version_acta)}",
            badge_right=f"FOR-HER-01  v{int(version_acta)}",
        )
        y = 96

    pdf.text(36, y, "2. COMPROMISO DE CUSTODIA, USO Y DEVOLUCIÓN", size=10.0, bold=True, color="#0f294a")
    y += 13
    _cl_box_top = y - 4
    pdf.rect(36, _cl_box_top, 523, _cl_box_h, fill="#f8fafc", stroke="#cbd5e1", lw=0.6)
    pdf.text_wrapped(44, _cl_box_top + 12, clausula, max_chars=96, size=8.3, line_h=_cl_line_h, color="#334155")
    y = _cl_box_top + _cl_box_h + 16

    # Bloques de firma
    if y > 710:
        pdf.new_page()
        y = 70

    pdf.rect(36, y, 250, 76, fill="#ffffff", stroke="#94a3b8", lw=0.8)
    pdf.text(46, y + 15, "RECIBÍ CONFORME — TÉCNICO RESPONSABLE", size=7.8, bold=True, color="#0f294a")
    pdf.line(50, y + 48, 270, y + 48, color="#64748b", lw=0.7)
    pdf.text(46, y + 60, f"Nombre: {tec_nom}", size=8.0, bold=True, color="#1e293b", max_chars=42)
    pdf.text(46, y + 71, f"Cód. / Documento: {cod_emp}    Fecha: ___/___/______", size=7.5, color="#64748b")

    sup_lbl = supervisor_nombre.strip() or "Supervisor de Mantenimiento"
    pdf.rect(309, y, 250, 76, fill="#ffffff", stroke="#94a3b8", lw=0.8)
    pdf.text(319, y + 15, "ENTREGADO Y VERIFICADO POR SUPERVISIÓN", size=7.8, bold=True, color="#0f294a")
    pdf.line(323, y + 48, 543, y + 48, color="#64748b", lw=0.7)
    pdf.text(319, y + 60, f"Supervisor: {sup_lbl}", size=8.0, bold=True, color="#1e293b", max_chars=42)
    pdf.text(319, y + 71, "Firma y Sello    Fecha: ___/___/______", size=7.5, color="#64748b")

    pdf.draw_footer("Control Patrimonial de Herramientas — Conservar copia firmada en el Portal")
    return pdf.to_bytes()


def build_pdf_arqueo_herramientas(arqueo_record, tecnico_info=None, moneda_sim="$"):
    """Genera un Reporte Formal de Arqueo Periódico de Caja de Herramientas en PDF."""
    pdf = _SimplePDF()
    tec_nom = arqueo_record.get("tecnico_nombre") or (tecnico_info or {}).get("nombre") or "Técnico"
    f_arq = arqueo_record.get("fecha_arqueo") or ""
    sup = arqueo_record.get("supervisor") or "Supervisor"
    arq_id = arqueo_record.get("id") or "-"

    pdf.draw_header(
        "REPORTE DE ARQUEO DE HERRAMIENTAS",
        f"Auditoría de Caja Fija: {tec_nom}  |  Fecha: {f_arq}",
        badge_right=f"ARQUEO #{arq_id}",
    )

    y = 92
    tot = int(arqueo_record.get("total_revisadas") or 0)
    ok_c = int(arqueo_record.get("conformes") or 0)
    desg_c = int(arqueo_record.get("desgaste") or 0)
    dan_c = int(arqueo_record.get("danadas") or 0)
    ext_c = int(arqueo_record.get("extraviadas") or 0)
    cumpl = float(arqueo_record.get("cumplimiento_pct") or 0.0)
    val_ext = float(arqueo_record.get("valor_extraviado") or 0.0)

    kpis = [
        ("CUMPLIMIENTO", f"{cumpl:.1f}%", "#059669" if cumpl >= 90 else ("#d97706" if cumpl >= 75 else "#dc2626")),
        ("CONFORMES / DESG.", f"{ok_c} / {desg_c}", "#0284c7"),
        ("DAÑADAS", f"{dan_c}", "#d97706" if dan_c > 0 else "#64748b"),
        ("EXTRAVIADAS", f"{ext_c} ({moneda_sim}{val_ext:,.0f})", "#dc2626" if ext_c > 0 else "#059669"),
    ]
    cw = 124
    for idx_k, (lbl, val, acc) in enumerate(kpis):
        cx = 36 + idx_k * (cw + 9)
        pdf.rect(cx, y, cw, 46, fill="#f8fafc", stroke="#cbd5e1", lw=0.7)
        pdf.rect(cx, y, cw, 3.5, fill=acc)
        pdf.text(cx + 8, y + 17, lbl, size=7.2, bold=True, color="#64748b")
        pdf.text(cx + 8, y + 36, val, size=12.0, bold=True, color="#0f172a", max_chars=18)
    y += 58

    pdf.text(36, y, f"Supervisor Auditor: {sup}   |   Total Herramientas Revisadas: {tot}", size=9.0, bold=True, color="#334155")
    y += 16

    cols_w = [24, 66, 185, 36, 86, 126]
    headers = ["#", "Código", "Herramienta", "Cant.", "Estado Hallado", "Observación"]

    def _draw_hdr(y_p):
        pdf.rect(36, y_p, sum(cols_w), 20, fill="#0f294a")
        cx = 36
        for w_c, h_t in zip(cols_w, headers):
            pdf.text(cx + 4, y_p + 13, h_t, size=8.0, bold=True, color="#ffffff")
            cx += w_c
        return y_p + 20

    y = _draw_hdr(y)
    for idx_r, row_d in enumerate(arqueo_record.get("detalle") or [], start=1):
        if y > 745:
            pdf.new_page()
            y = _draw_hdr(52)
        bg = "#ffffff" if idx_r % 2 == 1 else "#f8fafc"
        est_h = row_d.get("estado_hallado") or "Conforme"
        if est_h == "Extraviada":
            bg = "#fef2f2"
        elif est_h == "Dañada":
            bg = "#fffbeb"
        pdf.rect(36, y, sum(cols_w), 19, fill=bg, stroke="#e2e8f0", lw=0.4)
        col_est = "#dc2626" if est_h == "Extraviada" else ("#d97706" if est_h in ("Dañada", "Desgaste normal") else "#059669")
        vals_r = [
            str(idx_r),
            row_d.get("codigo") or "-",
            row_d.get("nombre") or "-",
            f"{float(row_d.get('cantidad') or 1.0):g}",
            est_h,
            row_d.get("nota") or "-",
        ]
        max_cs = [4, 12, 36, 7, 16, 25]
        cx = 36
        for ci, (w_c, v_t, mc) in enumerate(zip(cols_w, vals_r, max_cs)):
            pdf.text(cx + 4, y + 12.5, v_t, size=7.8, bold=(ci == 4), color=(col_est if ci == 4 else "#1e293b"), max_chars=mc)
            cx += w_c
        y += 19

    y += 14
    if arqueo_record.get("observaciones"):
        pdf.text(36, y, "OBSERVACIONES GENERALES DEL ARQUEO:", size=9.2, bold=True, color="#0f294a")
        y += 13
        y = pdf.text_wrapped(36, y, arqueo_record["observaciones"], max_chars=96, size=8.4, line_h=12)
        y += 12

    if y > 720:
        pdf.new_page()
        y = 70

    pdf.rect(36, y, 250, 62, fill="#f8fafc", stroke="#94a3b8", lw=0.7)
    pdf.text(46, y + 15, "SUPERVISOR AUDITOR", size=7.8, bold=True, color="#64748b")
    pdf.line(48, y + 42, 270, y + 42, color="#64748b", lw=0.6)
    pdf.text(46, y + 54, f"{sup}  ({f_arq})", size=8.0, color="#1e293b", max_chars=42)

    pdf.rect(309, y, 250, 62, fill="#f8fafc", stroke="#94a3b8", lw=0.7)
    pdf.text(319, y + 15, "CONFORMIDAD TÉCNICO AUDITADO", size=7.8, bold=True, color="#64748b")
    pdf.line(321, y + 42, 543, y + 42, color="#64748b", lw=0.6)
    pdf.text(319, y + 54, tec_nom, size=8.0, color="#1e293b", max_chars=42)

    pdf.draw_footer("Reporte de Arqueo de Herramientas — Portal Inteligente de Mantenimiento")
    return pdf.to_bytes()

