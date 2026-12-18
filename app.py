import base64
from contextlib import contextmanager
import html
import json
import re
import calendar
import time
from datetime import datetime, date
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import database as db
import logic
import charts
import modulo_kpi_osmosis
import modulo_hydro_dose
import modulo_control_personal
import modulo_control_costos
import modulo_control_maquinas
import modulo_guia_herramientas
import modulo_inspeccion_equipos
import modulo_alertas_voz
import modulo_beta
import modulo_asistencia_extras
import unicodedata
import urllib.parse

st.set_page_config(
    page_title="Dashboard de Mantenimiento",
    page_icon="🔧",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
    <style>
        .block-container {
            padding-top: 1.2rem !important;
            padding-bottom: 1rem !important;
        }
        hr {
            margin-top: 0.4rem !important;
            margin-bottom: 0.6rem !important;
        }
    </style>
""", unsafe_allow_html=True)

# Inicializar base de datos UNA sola vez al arrancar el servidor (no en cada clic)
@st.cache_resource(show_spinner=False)
def _inicializar_bd_una_vez():
    db.init_db()
    return True


_inicializar_bd_una_vez()

# ==========================================
# TEMA GLOBAL: CLARO INDUSTRIAL PULIDO (ENERGY & CONTROL)
# ==========================================
st.markdown("""
<style>
    /* Lienzo principal gris técnico perla y tipografía corporativa */
    .stApp,
    [data-testid="stAppViewContainer"] {
        background-color: #f1f5f9 !important;
        color: #0f172a;
    }
    [data-testid="stHeader"] {
        background-color: rgba(241, 245, 249, 0.88) !important;
        backdrop-filter: blur(6px);
    }
    /* Barra lateral blanca pulida */
    section[data-testid="stSidebar"] {
        background-color: #ffffff !important;
        border-right: 1px solid #e2e8f0 !important;
        box-shadow: 2px 0 12px rgba(15, 23, 42, 0.03) !important;
    }
    section[data-testid="stSidebar"] div.stButton > button {
        justify-content: flex-start !important;
        text-align: left !important;
        padding: 0.58rem 0.9rem !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        margin-bottom: 3px !important;
        transition: all 0.18s ease !important;
    }
    section[data-testid="stSidebar"] div.stButton > button p {
        text-align: left !important;
        width: 100%;
    }
    section[data-testid="stSidebar"] button[kind="secondary"],
    section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        color: #334155 !important;
    }
    section[data-testid="stSidebar"] button[kind="secondary"]:hover,
    section[data-testid="stSidebar"] button[data-testid="stBaseButton-secondary"]:hover {
        background-color: #f0f9ff !important;
        border-color: #7dd3fc !important;
        color: #0369a1 !important;
    }
    /* Botón Cerrar Sesión en barra lateral */
    section[data-testid="stSidebar"] .st-key-btn_sb_salir button {
        border-color: #fecaca !important;
        color: #b91c1c !important;
        background-color: #fff5f5 !important;
    }
    section[data-testid="stSidebar"] .st-key-btn_sb_salir button:hover {
        background-color: #fee2e2 !important;
        border-color: #ef4444 !important;
        color: #991b1b !important;
    }
    /* Espacio superior compacto en barra lateral */
    section[data-testid="stSidebar"] > div:first-child {
        padding-top: 0.65rem !important;
    }
    /* Tarjeta de marca (Logo + Resumen + Rev.) en la parte superior del lateral izquierdo */
    .ec-sb-brand {
        background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
        border: 1px solid #cbd5e1;
        border-top: 3px solid #0284c7;
        border-radius: 12px;
        padding: 12px 10px 10px 10px;
        margin-bottom: 12px;
        text-align: center;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    .ec-sb-brand-sub {
        margin-top: 7px;
        font-size: 0.74rem;
        font-weight: 700;
        color: #0f294a;
        line-height: 1.3;
    }
    .ec-sb-rev {
        display: inline-block;
        margin-top: 5px;
        background: #e0f2fe;
        color: #0369a1;
        border: 1px solid #7dd3fc;
        padding: 1px 9px;
        border-radius: 999px;
        font-size: 0.70rem;
        font-weight: 800;
    }
    /* Tarjeta de perfil de usuario en el pie del lateral izquierdo */
    .ec-sb-user {
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-left: 3px solid #0284c7;
        border-radius: 10px;
        padding: 9px 11px;
        margin-bottom: 8px;
    }
    .ec-sb-user-top {
        display: flex;
        align-items: center;
        flex-wrap: wrap;
        gap: 4px 6px;
        font-size: 0.82rem;
        font-weight: 800;
        color: #0f172a;
    }
    .ec-sb-user-handle {
        background: #ffffff;
        color: #0f294a;
        border: 1px solid #cbd5e1;
        padding: 1px 6px;
        border-radius: 6px;
        font-size: 0.72rem;
        font-weight: 700;
        font-family: 'JetBrains Mono', 'Consolas', monospace;
    }
    .ec-sb-user-depto {
        margin-top: 4px;
        font-size: 0.74rem;
        font-weight: 600;
        color: #475569;
        line-height: 1.3;
    }
    /* Cabecera superior compacta (solo visible en Modo Pantalla Taller cuando el lateral está oculto) */
    .ec-topbar {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px 18px;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-top: 3px solid #0284c7;
        border-radius: 14px;
        padding: 10px 18px;
        margin-bottom: 12px;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    }
    .ec-topbar-brand {
        display: flex;
        align-items: center;
        gap: 10px;
        flex-shrink: 0;
    }
    .ec-topbar-meta {
        display: flex;
        flex-direction: column;
        align-items: flex-end;
        justify-content: center;
        gap: 5px;
        flex: 1 1 360px;
    }
    .ec-topbar-row {
        display: flex;
        align-items: center;
        justify-content: flex-end;
        flex-wrap: wrap;
        gap: 6px 9px;
        font-size: 0.88rem;
        color: #0f294a;
        font-weight: 600;
    }
    @media (max-width: 820px) {
        .ec-topbar { justify-content: center; }
        .ec-topbar-meta { align-items: center; }
        .ec-topbar-row { justify-content: center; }
    }
    @media (max-width: 640px) {
        .ec-home-title { white-space: normal !important; }
    }
    /* Botones primarios globales (Azul Marino / Cian Energy & Control en lugar de rojo) */
    button[kind="primary"],
    button[data-testid="stBaseButton-primary"] {
        background: linear-gradient(135deg, #0f294a 0%, #0284c7 100%) !important;
        border: none !important;
        color: #ffffff !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        box-shadow: 0 3px 10px rgba(2, 132, 199, 0.22) !important;
        transition: all 0.18s ease !important;
    }
    button[kind="primary"] p,
    button[data-testid="stBaseButton-primary"] p {
        color: #ffffff !important;
        font-weight: 700 !important;
    }
    button[kind="primary"]:hover,
    button[data-testid="stBaseButton-primary"]:hover {
        filter: brightness(1.07);
        box-shadow: 0 5px 14px rgba(2, 132, 199, 0.30) !important;
    }
    /* Botones secundarios globales (Blancos limpios con acento azul al hover) */
    button[kind="secondary"],
    button[data-testid="stBaseButton-secondary"] {
        background-color: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        color: #1e293b !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
        transition: all 0.18s ease !important;
    }
    button[kind="secondary"]:hover,
    button[data-testid="stBaseButton-secondary"]:hover {
        background-color: #f8fafc !important;
        border-color: #0284c7 !important;
        color: #0369a1 !important;
    }
    /* Tarjetas KPI métricas uniformes en todas las pestañas */
    div[data-testid="stMetric"] {
        background-color: #ffffff !important;
        border: 1px solid #e2e8f0 !important;
        border-top: 3px solid #0284c7 !important;
        padding: 15px 18px !important;
        border-radius: 12px !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
    }
    div[data-testid="stMetric"] label,
    div[data-testid="stMetricLabel"] {
        color: #475569 !important;
        font-weight: 600 !important;
    }
    div[data-testid="stMetricValue"] {
        color: #0f172a !important;
        font-weight: 800 !important;
    }
    /* Contenedores con borde (Tarjetas blancas sobre fondo #f1f5f9) */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        background-color: #ffffff;
        border-color: #e2e8f0 !important;
        border-radius: 14px !important;
    }
    /* Campos de entrada y selectboxes con fondo blanco limpio */
    div[data-baseweb="select"] > div,
    div[data-baseweb="input"] > div,
    div[data-baseweb="textarea"] > div {
        background-color: #ffffff !important;
        border-color: #cbd5e1 !important;
        border-radius: 9px !important;
    }
    div[data-baseweb="select"] > div:focus-within,
    div[data-baseweb="input"] > div:focus-within {
        border-color: #0284c7 !important;
        box-shadow: 0 0 0 1px rgba(2, 132, 199, 0.25) !important;
    }
    .kpi-box {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 14px;
        margin-bottom: 10px;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03);
    }
    /* Expanders con borde corporativo azul (elimina el borde rojo por defecto de Streamlit) */
    [data-testid="stExpander"] details {
        background-color: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        border-radius: 12px !important;
        box-shadow: 0 2px 6px rgba(15, 23, 42, 0.03) !important;
    }
    [data-testid="stExpander"] details[open],
    [data-testid="stExpander"] details:hover {
        border-color: #0284c7 !important;
    }
    [data-testid="stExpander"] summary {
        background-color: #f8fafc !important;
        color: #0f294a !important;
        font-weight: 700 !important;
        border-radius: 11px !important;
    }
    [data-testid="stExpander"] summary:hover,
    [data-testid="stExpander"] summary:hover svg {
        color: #0284c7 !important;
        fill: #0284c7 !important;
    }
    /* Tarjeta con tonalidad sutil azul-pizarra para el gráfico de Dona (Relación Mantenimiento) */
    div[data-testid="stElementContainer"]:has(.ec-donut-marker),
    div.element-container:has(.ec-donut-marker) {
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"] > div > div[data-testid="stMarkdown"] .ec-donut-marker),
    div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .ec-donut-marker),
    div[data-testid="stVerticalBlock"]:has(> div > div.stMarkdown .ec-donut-marker) {
        background: linear-gradient(180deg, #ffffff 0%, #eef6ff 100%) !important;
        border: 1px solid #bfdbfe !important;
        border-top: 3px solid #0284c7 !important;
        border-radius: 14px !important;
        padding: 18px 20px 10px 20px !important;
        box-shadow: 0 3px 12px rgba(15, 41, 74, 0.06) !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] > div > div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .ec-donut-marker) {
        border: none !important;
        padding: 0 !important;
        background: transparent !important;
        box-shadow: none !important;
    }
    /* Tarjetas contenedoras de gráficos generales (blancas limpias sobre fondo #f1f5f9) */
    div[data-testid="stElementContainer"]:has(.ec-card-marker),
    div.element-container:has(.ec-card-marker) {
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
        overflow: hidden !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"] > div > div[data-testid="stMarkdown"] .ec-card-marker),
    div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .ec-card-marker),
    div[data-testid="stVerticalBlock"]:has(> div > div.stMarkdown .ec-card-marker) {
        background-color: #ffffff !important;
        border: 1px solid #cbd5e1 !important;
        border-top: 3px solid #0284c7 !important;
        border-radius: 14px !important;
        padding: 16px 18px 12px 18px !important;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04) !important;
    }
    div[data-testid="stVerticalBlockBorderWrapper"] > div > div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .ec-card-marker) {
        border: none !important;
        padding: 0 !important;
        background: transparent !important;
        box-shadow: none !important;
    }
    /* Tablas Corporativas Energy & Control (Encabezado Azul Marino + Columna Áreas destacada) */
    .ec-table-wrap {
        width: 100%;
        overflow-x: auto;
        overflow-y: auto;
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        margin-bottom: 8px;
    }
    .ec-table {
        width: 100%;
        border-collapse: separate;
        border-spacing: 0;
        font-size: 13px;
        color: #1e293b;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    }
    .ec-table thead th {
        position: sticky;
        top: 0;
        z-index: 3;
        background: linear-gradient(180deg, #0f294a 0%, #163b69 100%);
        color: #ffffff;
        font-weight: 700;
        font-size: 12px;
        letter-spacing: 0.3px;
        text-align: left;
        padding: 11px 13px;
        border-bottom: 2px solid #0284c7;
        border-right: 1px solid rgba(255, 255, 255, 0.12);
        white-space: nowrap;
    }
    .ec-table thead th:last-child {
        border-right: none;
    }
    .ec-table tbody td {
        padding: 9px 13px;
        border-bottom: 1px solid #e2e8f0;
        border-right: 1px solid #f1f5f9;
        color: #1e293b;
        vertical-align: middle;
        white-space: nowrap;
    }
    .ec-table tbody td:last-child {
        border-right: none;
    }
    .ec-table tbody tr:last-child td {
        border-bottom: none;
    }
    .ec-table tbody tr:nth-child(even) td {
        background-color: #f8fafc;
    }
    .ec-table tbody tr:hover td {
        background-color: #f0f9ff;
    }
    /* Columna fija destacada de Áreas en la Matriz de Cumplimiento */
    .ec-table thead th.ec-th-area {
        position: sticky;
        left: 0;
        z-index: 4;
        background: linear-gradient(180deg, #0b1f3a 0%, #0f294a 100%);
        border-right: 2px solid #38bdf8;
    }
    .ec-table tbody td.ec-col-area {
        position: sticky;
        left: 0;
        z-index: 2;
        background-color: #e0f2fe !important;
        color: #0f294a !important;
        font-weight: 800 !important;
        border-right: 2px solid #7dd3fc !important;
        border-bottom: 1px solid #bae6fd !important;
    }
    .ec-table tbody tr:hover td.ec-col-area {
        background-color: #bae6fd !important;
    }
    /* Botones de acción con código de color en Plan de Mantenimiento (Verde / Amarillo / Azul / Rojo) */
    div[class*="st-key-pm_btn_exec_"] button,
    div[class*="st-key-pm_btn_exec_"] button[kind="secondary"],
    div[class*="st-key-pm_btn_exec_"] button[data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #16a34a 0%, #15803d 100%) !important;
        border: 1px solid #15803d !important;
        color: #ffffff !important;
        border-radius: 8px !important;
        padding: 0.32rem 0.5rem !important;
        min-height: 36px !important;
        box-shadow: 0 2px 6px rgba(22, 163, 74, 0.22) !important;
    }
    div[class*="st-key-pm_btn_exec_"] button p {
        color: #ffffff !important;
        font-weight: 700 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-pm_btn_exec_"] button:hover {
        filter: brightness(1.07) !important;
        box-shadow: 0 4px 10px rgba(22, 163, 74, 0.30) !important;
    }

    div[class*="st-key-pm_btn_pend_"] button,
    div[class*="st-key-pm_btn_pend_"] button[kind="secondary"],
    div[class*="st-key-pm_btn_pend_"] button[data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #facc15 0%, #eab308 100%) !important;
        border: 1px solid #ca8a04 !important;
        color: #0f172a !important;
        border-radius: 8px !important;
        padding: 0.32rem 0.5rem !important;
        min-height: 36px !important;
        box-shadow: 0 2px 6px rgba(234, 179, 8, 0.25) !important;
    }
    div[class*="st-key-pm_btn_pend_"] button p {
        color: #0f172a !important;
        font-weight: 800 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-pm_btn_pend_"] button:hover {
        filter: brightness(1.05) !important;
        box-shadow: 0 4px 10px rgba(234, 179, 8, 0.35) !important;
    }

    div[class*="st-key-pm_btn_reprog_"] button,
    div[class*="st-key-pm_btn_reprog_"] button[kind="secondary"],
    div[class*="st-key-pm_btn_reprog_"] button[data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%) !important;
        border: 1px solid #0369a1 !important;
        color: #ffffff !important;
        border-radius: 8px !important;
        padding: 0.32rem 0.5rem !important;
        min-height: 36px !important;
        box-shadow: 0 2px 6px rgba(2, 132, 199, 0.22) !important;
    }
    div[class*="st-key-pm_btn_reprog_"] button p {
        color: #ffffff !important;
        font-weight: 700 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-pm_btn_reprog_"] button:hover {
        filter: brightness(1.07) !important;
        box-shadow: 0 4px 10px rgba(2, 132, 199, 0.32) !important;
    }

    div[class*="st-key-pm_btn_del_"] button,
    div[class*="st-key-pm_btn_del_"] button[kind="secondary"],
    div[class*="st-key-pm_btn_del_"] button[data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #ef4444 0%, #dc2626 100%) !important;
        border: 1px solid #b91c1c !important;
        color: #ffffff !important;
        border-radius: 8px !important;
        padding: 0.32rem 0.5rem !important;
        min-height: 36px !important;
        box-shadow: 0 2px 6px rgba(220, 38, 38, 0.22) !important;
    }
    div[class*="st-key-pm_btn_del_"] button p {
        color: #ffffff !important;
        font-weight: 700 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-pm_btn_del_"] button:hover {
        filter: brightness(1.07) !important;
        box-shadow: 0 4px 10px rgba(220, 38, 38, 0.32) !important;
    }
    div[class*="st-key-pm_btn_fecha_"] button,
    div[class*="st-key-pm_btn_fecha_"] button[kind="secondary"],
    div[class*="st-key-pm_btn_fecha_"] button[data-testid="stBaseButton-secondary"] {
        background: linear-gradient(135deg, #4f46e5 0%, #6366f1 100%) !important;
        border: 1px solid #4338ca !important;
        color: #ffffff !important;
        border-radius: 8px !important;
        padding: 0.32rem 0.5rem !important;
        min-height: 36px !important;
        box-shadow: 0 2px 6px rgba(79, 70, 229, 0.22) !important;
    }
    div[class*="st-key-pm_btn_fecha_"] button p {
        color: #ffffff !important;
        font-weight: 700 !important;
        font-size: 12px !important;
        white-space: nowrap !important;
    }
    div[class*="st-key-pm_btn_fecha_"] button:hover {
        filter: brightness(1.07) !important;
        box-shadow: 0 4px 10px rgba(79, 70, 229, 0.32) !important;
    }
    /* Botón rojo de confirmación para limpieza administrativa de datos de prueba */
    .st-key-btn_admin_limpiar_datos button:not(:disabled) {
        background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%) !important;
        border: 1px solid #991b1b !important;
        color: #ffffff !important;
        border-radius: 10px !important;
        font-weight: 800 !important;
        box-shadow: 0 3px 10px rgba(220, 38, 38, 0.28) !important;
    }
    .st-key-btn_admin_limpiar_datos button:not(:disabled) p {
        color: #ffffff !important;
        font-weight: 800 !important;
    }
    .st-key-btn_admin_limpiar_datos button:not(:disabled):hover {
        filter: brightness(1.06) !important;
        box-shadow: 0 5px 14px rgba(220, 38, 38, 0.36) !important;
    }
</style>
""", unsafe_allow_html=True)

# Opciones del menú lateral (en orden descendente)
SECCIONES_MENU = [
    "📝 Registro de Solicitudes",
    "📋 Visor de Solicitudes",
    "🔍 Análisis de Fallas",
    "🗓️ Plan de Mantenimiento",
    "✅ Visor Cumplimiento Prev.",
    "📊 Visor de Resultados",
    "📡 Monitorización en Vivo",
    "🚨 Centro de Alarmas",
    "🤖 Centro de Autonomía",
    "💧 KPIs Ósmosis BWT",
    "🧪 Control Químico (Hydro + Dose)",
    "👷 Control de Personal",
    "💰 Control de Costos",
    "🏭 Control de Máquinas",
    "🧭 Empieza aquí",
    "🧰 Control de Herramientas",
    "🏢 Control por Sede",
    "📋 Inspección de Equipos",
    "🔊 Alertas por Voz",
    "💠 BETA",
]

# Etiquetas visibles en el menú lateral (mantiene compatibilidad con permisos guardados en BD)
ETIQUETAS_MENU = {
    "🧭 Empieza aquí": "🏠 Pantalla de Inicio",
    "🤖 Centro de Autonomía": "📦 Repuestos",
}

# Organización del menú lateral en 4 bloques lógicos (+ bloque desplegable ⚙️ Configuración para BETA y Alertas por Voz)
GRUPOS_MENU_SIDEBAR = [
    ("🧭 Inicio y Operación", [
        "🧭 Empieza aquí",
        "📝 Registro de Solicitudes",
        "📋 Visor de Solicitudes",
        "🚨 Centro de Alarmas",
    ]),
    ("🗓️ Planificación y Ejecución", [
        "📋 Inspección de Equipos",
        "🗓️ Plan de Mantenimiento",
        "✅ Visor Cumplimiento Prev.",
        "🤖 Centro de Autonomía",
        "🧰 Control de Herramientas",
    ]),
    ("📊 Control Gerencial", [
        "🏭 Control de Máquinas",
        "👷 Control de Personal",
        "💰 Control de Costos",
        "🔍 Análisis de Fallas",
        "📊 Visor de Resultados",
        "🏢 Control por Sede",
    ]),
    ("📡 Telemetría IoT y Agua", [
        "📡 Monitorización en Vivo",
        "💧 KPIs Ósmosis BWT",
        "🧪 Control Químico (Hydro + Dose)",
    ]),
]

# Configuración completa de visibilidad de secciones, gráficos y exportaciones por pestaña (100% retrocompatible)
WIDGETS_POR_PESTANA = [
    ("🧭 Empieza aquí", [
        ("home_beta_strip", "💠 Franja Interactiva de BETA en Pantalla de Inicio"),
        ("home_fichaje", "⏱️ Cuadro Fichaje de Taller (RFID USB + PIN)"),
        ("home_kpis_vivo", "📊 4 Tarjetas Operativas en Vivo (OTs, Alarmas, PMs 7d, Stock)"),
        ("home_kpis_pmp", "✅ 4 Tarjetas de Cumplimiento Preventivo del Mes"),
        ("home_urgentes", "🔥 Bloque Solicitudes Más Urgentes"),
        ("home_ots_tecnico", "📌 Gráfica OTs sin Cerrar por Técnico"),
        ("home_escalamiento", "⏱️ Bloque Escalamiento Automático MTTR"),
        ("home_prox_7d", "📆 Bloque Próximos Mantenimientos (Siguientes 7 Días)"),
        ("home_guia", "📖 Guía Rápida del Portal por Rol"),
    ]),
    ("📝 Registro de Solicitudes", [
        ("reg_crear", "🟠 Formulario Crear Nueva Solicitud (Ticket)"),
        ("reg_cierre", "🟢 Cierre de Solicitud (Completar Ticket)"),
        ("reg_activas", "🔵 Tabla de Solicitudes Activas (Pendientes)"),
        ("reg_reasignar", "🔄 Reasignación Rápida de Técnico / Prioridad (1 clic)"),
    ]),
    ("📋 Visor de Solicitudes", [
        ("vs_kpis", "📊 Tarjetas KPI (Creadas / Resueltas / Pendientes / Tasa)"),
        ("vs_graf_mensual", "📈 Gráfica Tendencia Mensual"),
        ("vs_graf_area", "📊 Gráfica Distribución por Áreas"),
        ("vs_urgentes", "🔥 Bloque Solicitudes Más Urgentes"),
        ("vs_ots_tecnico", "📌 Gráfica OTs sin Cerrar por Técnico"),
        ("vs_historial", "🟢 Tabla Historial de Solicitudes Resueltas"),
    ]),
    ("🔍 Análisis de Fallas", [
        ("af_var_global", "🧮 Variables Operativas Globales"),
        ("af_var_area", "🏭 Variables Operativas Específicas por Área"),
        ("af_horas_extras", "⏰ Registro Único de Horas Extras"),
        ("af_regimen_turnos", "⚙️ Régimen de Turnos y Feriados por Área"),
        ("af_top_criticos", "🚨 Tarjeta Top Equipos Críticos"),
        ("af_dist_fallas", "📊 Gráfica Distribución por Tipo de Falla"),
        ("af_registro", "📋 Tabla Registro Detallado de Averías"),
        ("af_malos_actores", "🕵️ Detector de Malos Actores y 5 Porqués (RCA)"),
    ]),
    ("🗓️ Plan de Mantenimiento", [
        ("pm_carga_anual", "📂 Cargar / Vaciar Programa Anual (FOR-MAN-102)"),
        ("pm_autoprogramador", "🤖 Autoprogramador con Producción y Botón Ejemplos"),
        ("pm_agregar_manual", "➕ Agregar / Reprogramar Equipo Manualmente"),
        ("pm_resumen", "📊 Tarjetas KPI y Distribución de Frecuencias del Mes"),
        ("pm_salud_vencimiento", "🚦 Salud del Plan (A Tiempo vs. Vencido)"),
        ("pm_prox_7d", "📆 Próximos Mantenimientos (Siguientes 7 Días)"),
        ("pm_agenda_visual", "📅 Agenda Fechada del Mes (Gráfica Gantt + Tabla + Reubicación)"),
        ("pm_solicitudes_cambio", "📩 Solicitudes Pendientes de Cambio de Fecha (Producción)"),
        ("pm_auto_ots", "⚡ Barra Generar Auto-OTs y Alerta de Kits PM"),
        ("pm_lista_equipos", "🗓️ Equipos Programados por Área (Handover y Checklist)"),
        ("pm_exportar", "📥 Exportaciones Plan, Agenda, Plantillas Excel y Comprobantes PDF"),
    ]),
    ("✅ Visor Cumplimiento Prev.", [
        ("pmp_salud_plan", "🚦 Salud del Plan Anual (A Tiempo vs. Vencido)"),
        ("pmp_graf_global", "📊 Gráfica Tendencia Global de Cumplimiento PMP"),
        ("pmp_mapa_calor", "🗺️ Matriz de Cumplimiento por Área (Mapa de Calor)"),
        ("pmp_graf_lineas", "📈 Gráfica de Líneas: Evolución por Área"),
    ]),
    ("📊 Visor de Resultados", [
        ("res_kpis_conf", "⏱️ KPIs de Confiabilidad (MTTF, MTTR, MTBF)"),
        ("res_kpis_gest", "✅ KPIs de Gestión (Disponibilidad, PMP, Backlog)"),
        ("res_donut", "🍩 Gráfica Relación Mantenimiento (Preventivo vs Correctivo)"),
        ("res_desempeno", "🏆 Tarjeta Evaluación de Desempeño Técnico"),
        ("res_urgentes", "🔥 Bloque Solicitudes Más Urgentes"),
        ("res_prox_7d", "📆 Próximos Mantenimientos (Siguientes 7 Días)"),
        ("res_pdf_ejecutivo", "📄 Preparar y Descargar Reporte Ejecutivo Mensual en PDF"),
    ]),
    ("📡 Monitorización en Vivo", [
        ("iot_simular", "🧪 Botón Simular Falla Crítica (Balizas Demo)"),
        ("iot_graficas", "📈 Gráficas de Tendencia en Vivo (Corrientes / Vibración)"),
        ("iot_crear_ot", "＋ Botón Crear Orden de Trabajo desde Telemetría"),
    ]),
    ("🚨 Centro de Alarmas", [
        ("al_activas", "🚨 Alertas Activas y Acciones Rápidas"),
        ("al_mttr", "⏱️ Monitor de Escalamiento MTTR (Tickets Vencidos)"),
        ("al_historial", "📜 Historial de Alertas Atendidas"),
        ("auto_notifs", "📨 Despacho 48h y Configuración Auto-OT / Canales"),
    ]),
    ("🤖 Centro de Autonomía", [
        ("auto_repuestos", "📦 Tarjetas KPI y Tabla de Inventario de Repuestos"),
        ("rep_kits_faltantes", "⚠️ Alerta de Kits PM con Repuestos Faltantes"),
        ("rep_movimientos_form", "🔄 Registrar Ingreso / Consumo Rápido y Alta de Repuestos"),
        ("rep_historial_movs", "📜 Historial Reciente de Movimientos de Almacén"),
        ("rep_exportar", "📥 Descargar Requisiciones de Compra (Excel / PDF)"),
    ]),
    ("🏭 Control de Máquinas", [
        ("cm_kpis_graficas", "📊 Tarjetas KPI y Gráficas (Estado Flota + Criticidad ABC)"),
        ("cm_flota_tabla", "📋 Tabla Maestra, Árbol de Equipos y Cambio Rápido de Estado"),
        ("cm_salud_economica", "💸 Salud Económica (Reparar vs. Reemplazar)"),
        ("cm_expediente", "🔎 Expediente Técnico (Ficha, Árbol, Horómetros, Calib., Confiab.)"),
        ("auto_qr", "🏷️ Etiquetas QR y Hoja de Vida de Equipos"),
        ("cm_exportar", "📥 Exportar Control de Máquinas (.xlsx), QR (PDF/PNG) y Hoja de Vida PDF"),
    ]),
    ("👷 Control de Personal", [
        ("cp_kpis_radar", "📊 Tarjetas KPI, Radar de Equipo y % Preventivo por Técnico"),
        ("cp_carga_hh", "⚡ Carga Horas-Hombre, Especialidades y OTs sin Cerrar"),
        ("cp_semaforo", "🚦 Semáforo en Vivo (¿Quién está libre hoy?)"),
        ("cp_asistencia", "⏱️ Asistencia (RFID/PIN) y Horas Extras"),
        ("cp_ficha_prl_hist", "🪪 Ficha Ampliada, Certificaciones PRL e Historial"),
        ("cp_exportar", "📥 Exportar Asistencia y Historial de Técnico (.xlsx)"),
    ]),
    ("💰 Control de Costos", [
        ("cc_kpis_gauge", "🎯 KPIs, Ejecución Presupuestaria y Preventivo vs. Correctivo"),
        ("cc_graficas_mensual", "📈 Gráficas Mensual, Categorías y Ranking de Costos"),
        ("cc_gastos_form", "➕ Registrar y Listar Gastos / Facturas Externas"),
        ("cc_presupuesto", "⚙️ Configuración de Presupuesto, Moneda, Recargos y Tarifas"),
        ("cc_libro", "📋 Libro Detallado de Costos"),
        ("cc_exportar", "📥 Descargar Libro de Costos en Excel (.xlsx)"),
    ]),
    ("🧰 Control de Herramientas", [
        ("ch_almacen", "🏬 Almacén y Préstamos Temporales"),
        ("ch_cajas", "🧰 Cajas Fijas por Técnico y Actas de Resguardo"),
        ("ch_arqueos", "📋 Arqueos Periódicos (Auditoría)"),
        ("ch_exportar", "📥 Exportar Inventario/Arqueos (.xlsx), Actas y Reportes PDF"),
    ]),
    ("🏢 Control por Sede", [
        ("cs_kpis_graficas", "📊 KPIs y Gráficas Comparativas Multi-Sede"),
        ("cs_tabla_areas", "📋 Tabla Comparativa y Distribución de Áreas"),
        ("cs_exportar", "📥 Exportar Comparativa Multi-Sede a Excel (.xlsx)"),
    ]),
    ("📋 Inspección de Equipos", [
        ("insp_ejecutar", "📱 Realizar Inspección / Checklist (Modo Tablet + Fotos + Auto-Ticket)"),
        ("insp_historial", "📚 Historial y Auditoría en Tiempo Real"),
        ("insp_plantillas", "🛠️ Plantillas y Documentos de Inspección"),
        ("insp_exportar_pdf", "📄 Descargar Comprobantes PDF de Inspecciones"),
    ]),
    ("💠 BETA", [
        ("beta_comandos_rapidos", "⚡ Comandos Rápidos y Acta de Relevo 1 Clic"),
        ("beta_vision_manuales", "📷 Visión Artificial y Consulta de Manuales PDF/TXT"),
        ("beta_exportar_pdf", "📄 Descargar Acta de Relevo de Turno en PDF"),
    ]),
]

# Claves que controlan exportaciones de archivos (PDF / Excel / PNG).
# Por defecto desactivadas para Demás departamentos (Producción, Calidad, Almacén, etc.).
EXPORT_WIDGET_KEYS = {
    "pm_exportar",
    "res_pdf_ejecutivo",
    "rep_exportar",
    "cm_exportar",
    "cp_exportar",
    "cc_exportar",
    "ch_exportar",
    "cs_exportar",
    "insp_exportar_pdf",
    "beta_exportar_pdf",
}


def get_user_role(user):
    """Retorna el rol normalizado del usuario actual: 'superadmin', 'admin_interno' o 'usuario'."""
    if not user:
        return "usuario"
    if (user.get("username") or "").strip().lower() == "admin":
        return "superadmin"
    r = (user.get("role") or "usuario").strip().lower()
    return r if r in ("superadmin", "admin_interno", "usuario") else "usuario"


PERFILES_ACCESO_KEYS = ("mantenimiento", "otros", "admin_interno", "gerencial")
PERFILES_ACCESO_SHORT = {
    "mantenimiento": "🔧 Mant.",
    "otros": "🏢 Demás",
    "admin_interno": "👔 Admin Int.",
    "gerencial": "🏛️ Gerencial",
}
PERFILES_ACCESO_LONG = {
    "mantenimiento": "🔧 Mantenimiento (Operativo)",
    "otros": "🏢 Demás deptos. (Operativo)",
    "admin_interno": "👔 Admin Interno",
    "gerencial": "🏛️ Nivel Gerencial",
}


def get_grupo_departamento(user):
    """Clasifica al usuario operativo por departamento: 'mantenimiento' o 'otros'."""
    dept = (user.get("departamento") or "").strip().lower() if user else ""
    return "mantenimiento" if dept == "mantenimiento" else "otros"


def _norm_par_dept(
    val,
    default=True,
    default_otros=None,
    default_admin_interno=None,
    default_gerencial=None,
):
    """Normaliza un permiso (booleano heredado o dict) a los 4 perfiles base de acceso."""
    def_m = bool(default)
    def_o = def_m if default_otros is None else bool(default_otros)
    def_ai = def_m if default_admin_interno is None else bool(default_admin_interno)
    def_g = def_m if default_gerencial is None else bool(default_gerencial)
    if isinstance(val, dict):
        return {
            "mantenimiento": bool(val.get("mantenimiento", def_m)),
            "otros": bool(val.get("otros", def_o)),
            "admin_interno": bool(val.get("admin_interno", def_ai)),
            "gerencial": bool(val.get("gerencial", def_g)),
        }
    if val is None:
        return {
            "mantenimiento": def_m,
            "otros": def_o,
            "admin_interno": def_ai,
            "gerencial": def_g,
        }
    b = bool(val)
    return {
        "mantenimiento": b,
        "otros": b,
        "admin_interno": b,
        "gerencial": b,
    }


def _normalizar_usuarios_override(raw_ov, tabs_base, widgets_base, exp_base):
    """Normaliza excepciones individuales de acceso por usuario (gerencial o custom)."""
    out = {}
    if not isinstance(raw_ov, dict):
        return out
    for u_k, entry in raw_ov.items():
        u_clean = str(u_k or "").strip().lower()
        if not u_clean or u_clean == "admin" or not isinstance(entry, dict):
            continue
        modo_u = str(entry.get("modo") or "auto").strip().lower()
        if modo_u == "gerencial":
            out[u_clean] = {"modo": "gerencial"}
        elif modo_u == "custom":
            raw_t = entry.get("tabs") if isinstance(entry.get("tabs"), dict) else {}
            raw_w = entry.get("widgets") if isinstance(entry.get("widgets"), dict) else {}
            allow_e = bool(entry.get("permitir_exportaciones", exp_base.get("gerencial", True)))
            t_map = {}
            for sec in SECCIONES_MENU:
                if sec == "🔊 Alertas por Voz":
                    t_map[sec] = False
                else:
                    t_map[sec] = bool(raw_t.get(sec, tabs_base[sec]["gerencial"]))
            if not any(t_map.values()):
                t_map[SECCIONES_MENU[0]] = True
            w_map = {}
            for _, items_w in WIDGETS_POR_PESTANA:
                for wk, _ in items_w:
                    val_w = bool(raw_w.get(wk, widgets_base[wk]["gerencial"]))
                    if wk in EXPORT_WIDGET_KEYS and not allow_e:
                        val_w = False
                    w_map[wk] = val_w
            out[u_clean] = {
                "modo": "custom",
                "permitir_exportaciones": allow_e,
                "tabs": t_map,
                "widgets": w_map,
            }
    return out


def get_permisos_portal(cfg=None):
    """
    Retorna los permisos normalizados de pestañas, secciones y exportaciones configurados por el Administrador Principal,
    diferenciando 4 perfiles base + excepciones individuales por usuario:
      - 'mantenimiento': personal operativo de Mantenimiento (técnicos)
      - 'otros': personal operativo de los demás departamentos (Producción, Calidad, Almacén, etc.)
      - 'admin_interno': Administradores Internos de planta (independientes de técnicos/operarios)
      - 'gerencial': usuarios con Nivel Gerencial de cualquier departamento (sin rol de administrador)
      - 'usuarios_override': asignación a Nivel Gerencial o permisos a la medida por cuenta individual
    Nota: ⚙️ Configuración (Alertas por Voz, parámetros globales de BETA, Balizas, Perfiles, Logo, Limpieza y
    Control de Módulos) permanecen siempre exclusivos del 👑 Administrador Principal (@admin).
    """
    if cfg is None:
        cfg = db.get_config()
    raw = cfg.get("permisos_portal") or {}
    raw_tabs = raw.get("tabs") or {}
    raw_widgets = raw.get("widgets") or {}

    tabs = {}
    for sec in SECCIONES_MENU:
        if sec == "🔊 Alertas por Voz":
            tabs[sec] = {k: False for k in PERFILES_ACCESO_KEYS}
        else:
            tabs[sec] = _norm_par_dept(
                raw_tabs.get(sec, True),
                default=True,
                default_otros=True,
                default_admin_interno=True,
                default_gerencial=True,
            )
    for grp in PERFILES_ACCESO_KEYS:
        if not any(tabs[sec][grp] for sec in SECCIONES_MENU):
            tabs[SECCIONES_MENU[0]][grp] = True

    permitir_exportaciones = _norm_par_dept(
        raw.get("permitir_exportaciones"),
        default=True,
        default_otros=False,
        default_admin_interno=True,
        default_gerencial=True,
    )

    widgets = {}
    for _, items_w in WIDGETS_POR_PESTANA:
        for wk, _ in items_w:
            def_o = False if wk in EXPORT_WIDGET_KEYS else True
            widgets[wk] = _norm_par_dept(
                raw_widgets.get(wk),
                default=True,
                default_otros=def_o,
                default_admin_interno=True,
                default_gerencial=True,
            )

    modo = raw.get("modo_bloqueo", "ocultar")
    if modo not in ("ocultar", "bloquear"):
        modo = "ocultar"

    usuarios_override = _normalizar_usuarios_override(
        raw.get("usuarios_override"), tabs, widgets, permitir_exportaciones
    )

    return {
        "modo_bloqueo": modo,
        "ocultar_iot_en_maestros": bool(raw.get("ocultar_iot_en_maestros", True)),
        "habilitar_ec_air": bool(raw.get("habilitar_ec_air", True)),
        "habilitar_ec_hydro": bool(raw.get("habilitar_ec_hydro", True)),
        "habilitar_ec_dose": bool(raw.get("habilitar_ec_dose", True)),
        "habilitar_ec_diff": bool(raw.get("habilitar_ec_diff", True)),
        "habilitar_control_sede": bool(raw.get("habilitar_control_sede", False)),
        "permitir_exportaciones": permitir_exportaciones,
        "tabs": tabs,
        "widgets": widgets,
        "usuarios_override": usuarios_override,
    }


def resolver_permisos_usuario(permisos, user):
    """
    Resuelve los mapas planos de pestañas y widgets aplicables al usuario actual.
    Orden de prioridad:
      1. 👑 Administrador Principal ('superadmin'): acceso total sin bloqueos.
      2. 🎛️ Permiso personalizado individual ('custom') o 🏛️ Nivel Gerencial asignado al usuario.
      3. 👔 Rol Administrador Interno ('admin_interno'): usa su propio perfil independiente de los técnicos.
      4. Perfil operativo por departamento: 'mantenimiento' u 'otros'.
    En todos los perfiles distintos de superadmin, ⚙️ Configuración / Alertas por Voz permanece bloqueado.
    """
    role_u = get_user_role(user)
    if role_u == "superadmin":
        tabs_u = {sec: True for sec in SECCIONES_MENU}
        widgets_u = {wk: True for wk in permisos["widgets"]}
        widgets_u["_allow_export_global"] = True
        return "superadmin", tabs_u, widgets_u

    uname_l = str((user or {}).get("username") or "").strip().lower()
    ov_u = (permisos.get("usuarios_override") or {}).get(uname_l)

    if isinstance(ov_u, dict) and ov_u.get("modo") == "custom":
        tabs_u = {sec: bool(ov_u["tabs"].get(sec, False)) for sec in SECCIONES_MENU}
        tabs_u["🔊 Alertas por Voz"] = False
        if not any(tabs_u.values()):
            tabs_u[SECCIONES_MENU[0]] = True
        allow_exp_global = bool(ov_u.get("permitir_exportaciones", False))
        widgets_u = {}
        for wk in permisos["widgets"]:
            val_w = bool(ov_u["widgets"].get(wk, True))
            if wk in EXPORT_WIDGET_KEYS and not allow_exp_global:
                val_w = False
            widgets_u[wk] = val_w
        widgets_u["_allow_export_global"] = allow_exp_global
        return "custom", tabs_u, widgets_u

    if isinstance(ov_u, dict) and ov_u.get("modo") == "gerencial":
        grp = "gerencial"
    elif role_u == "admin_interno":
        grp = "admin_interno"
    else:
        grp = get_grupo_departamento(user)

    tabs_u = {sec: bool(permisos["tabs"][sec].get(grp, True)) for sec in SECCIONES_MENU}
    # ⚙️ Configuración (Alertas por Voz y controles globales de BETA) es exclusiva del Administrador Principal
    tabs_u["🔊 Alertas por Voz"] = False
    if not any(tabs_u.values()):
        tabs_u[SECCIONES_MENU[0]] = True
    allow_exp_global = bool((permisos.get("permitir_exportaciones") or {}).get(grp, grp != "otros"))
    widgets_u = {}
    for wk, par_w in permisos["widgets"].items():
        val_w = bool(par_w.get(grp, True))
        if wk in EXPORT_WIDGET_KEYS and not allow_exp_global:
            val_w = False
        widgets_u[wk] = val_w
    widgets_u["_allow_export_global"] = allow_exp_global
    return grp, tabs_u, widgets_u


@contextmanager
def _bloquear_download_buttons_si(bloquear: bool):
    """
    Protección en tiempo de ejecución para módulos externos (como modulo_inspeccion_equipos):
    si bloquear=True, suprime de forma segura cualquier st.download_button / col.download_button
    y restaura siempre los métodos originales al salir del bloque.
    """
    if not bloquear:
        yield
        return
    orig_st_dl = getattr(st, "download_button", None)
    dg_cls = None
    orig_dg_dl = None
    try:
        from streamlit.delta_generator import DeltaGenerator
        dg_cls = DeltaGenerator
        orig_dg_dl = getattr(dg_cls, "download_button", None)
    except Exception:
        dg_cls = None
        orig_dg_dl = None

    def _noop_dl(*args, **kwargs):
        return False

    try:
        if orig_st_dl is not None:
            st.download_button = _noop_dl
        if dg_cls is not None and orig_dg_dl is not None:
            dg_cls.download_button = _noop_dl
        yield
    finally:
        if orig_st_dl is not None:
            st.download_button = orig_st_dl
        if dg_cls is not None and orig_dg_dl is not None:
            dg_cls.download_button = orig_dg_dl


def _iot_habilitado_global(permisos):
    """True si Monitorización en Vivo está habilitada para al menos un perfil o usuario."""
    mon_cfg = permisos["tabs"].get(SECCIONES_MENU[6], {})
    if any(bool(mon_cfg.get(k, True)) for k in PERFILES_ACCESO_KEYS):
        return True
    for ov in (permisos.get("usuarios_override") or {}).values():
        if isinstance(ov, dict) and ov.get("modo") == "custom":
            if bool((ov.get("tabs") or {}).get(SECCIONES_MENU[6], False)):
                return True
    return False


def _iot_visible_en_portal(permisos, user=None):
    """Indica si las funciones/etiquetas de Telemetría IoT deben mostrarse para el usuario o portal."""
    if user is not None:
        if get_user_role(user) == "superadmin":
            return True
        _, tabs_u, _ = resolver_permisos_usuario(permisos, user)
        if bool(tabs_u.get(SECCIONES_MENU[6], True)):
            return True
        return not permisos.get("ocultar_iot_en_maestros", True)
    if _iot_habilitado_global(permisos):
        return True
    return not permisos.get("ocultar_iot_en_maestros", True)

# Estado de sesión
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "current_user" not in st.session_state:
    st.session_state.current_user = None
if "seccion_activa" not in st.session_state or st.session_state.seccion_activa not in SECCIONES_MENU:
    st.session_state.seccion_activa = "🧭 Empieza aquí"

# Restaurar sesión persistente de Pantalla de Taller (?kiosk=<token>) si el navegador se recargó
if not st.session_state.authenticated:
    try:
        _kiosk_tok = str(st.query_params.get("kiosk", "")).strip()
        if _kiosk_tok:
            _u_kiosk = db.verificar_token_sesion_persistente(_kiosk_tok)
            if _u_kiosk:
                _pol_k = db.resolver_politica_sesion_usuario(_u_kiosk)
                if _pol_k["timeout_min"] == 0 or _pol_k["accion_expiracion"] == "inicio":
                    st.session_state.current_user = _u_kiosk
                    st.session_state.authenticated = True
                    st.session_state.seccion_activa = "🧭 Empieza aquí"
                    st.session_state["last_human_activity_ts"] = time.time()
                    st.session_state["beta_login_greeting_pending"] = True
                    st.session_state.pop("beta_login_greeting_done_sig", None)
                    st.session_state.pop("beta_login_greeting_card", None)
                    if _pol_k.get("modo_taller_auto"):
                        st.session_state["modo_pantalla_taller"] = True
                else:
                    try:
                        del st.query_params["kiosk"]
                    except Exception:
                        pass
            else:
                try:
                    del st.query_params["kiosk"]
                except Exception:
                    pass
    except Exception:
        pass

# Capturar parámetros QR desde el celular (?qr_modo=ticket|hoja_vida&area=...&sala=...&equipo=...&codigo=...)
try:
    _qp = st.query_params
    _qr_modo = str(_qp.get("qr_modo", "")).strip().lower()
    if _qr_modo in ("ticket", "hoja_vida"):
        st.session_state["qr_pending_action"] = {
            "modo": _qr_modo,
            "area": str(_qp.get("area", "")).strip(),
            "sala": str(_qp.get("sala", "")).strip(),
            "equipo": str(_qp.get("equipo", "")).strip(),
            "codigo": str(_qp.get("codigo", "")).strip(),
        }
        st.query_params.clear()
except Exception:
    pass


# ==========================================
# PANTALLA DE AUTENTICACIÓN (LOGIN / REGISTRO)
# ==========================================
def render_auth_screen():
    cfg = db.get_config()
    departamentos = cfg.get("departamentos", db.DEFAULT_DEPARTAMENTOS)

    def _completar_login_portal(user_match):
        db.log_login(user_match)
        st.session_state.current_user = user_match
        st.session_state.authenticated = True
        st.session_state.seccion_activa = "🧭 Empieza aquí"
        st.session_state["last_human_activity_ts"] = time.time()
        st.session_state["beta_login_greeting_pending"] = True
        for _clr_lg in (
            "beta_login_greeting_done_sig", "beta_login_greeting_card",
            "beta_global_response", "beta_login_flow", "beta_login_ui_feedback",
            "beta_login_ui_speak", "reg_prefill_sig", "reg_cod_emp",
            "reg_solicitante", "reg_origen",
        ):
            st.session_state.pop(_clr_lg, None)
        pol_u = db.resolver_politica_sesion_usuario(user_match)
        st.session_state["modo_pantalla_taller"] = bool(pol_u.get("modo_taller_auto", False))
        try:
            if pol_u["timeout_min"] == 0 or pol_u["accion_expiracion"] == "inicio":
                st.query_params["kiosk"] = db.generar_token_sesion_persistente(user_match["username"])
            elif "kiosk" in st.query_params:
                del st.query_params["kiosk"]
        except Exception:
            pass
        st.rerun()

    col_izq, col_der = st.columns([1.1, 1], gap="large")

    with col_izq:
        st.markdown("""
        <style>
            /* Estilos exclusivos de la pantalla de Inicio de Sesión (no afectan el resto del portal) */
            .block-container,
            [data-testid="stMainBlockContainer"] {
                padding-top: 3.9rem !important;
                padding-bottom: 3.4rem !important;
            }
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stVerticalBlock"],
            [data-testid="column"]:has(.ec-login-hero) [data-testid="stVerticalBlock"] {
                gap: 0.55rem !important;
            }
            /* Retirar del flujo flex los elementos invisibles entre la tarjeta azul y BETA para acercar ambos cuadros */
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(iframe[height="0"]),
            [data-testid="column"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(iframe[height="0"]),
            [data-testid="stColumn"]:has(.ec-login-hero) .element-container:has(iframe[height="0"]),
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(style):not(:has(.ec-login-hero)),
            [data-testid="column"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(style):not(:has(.ec-login-hero)),
            [data-testid="stColumn"]:has(.ec-login-hero) .element-container:has(style):not(:has(.ec-login-hero)),
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(div[style*="height:10px"]),
            [data-testid="column"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(div[style*="height:10px"]),
            [data-testid="stColumn"]:has(.ec-login-hero) .element-container:has(div[style*="height:10px"]),
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"].st-key-beta_global_wake_bridge,
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"].st-key-rfid_global_bridge,
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(.st-key-beta_global_wake_bridge),
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stElementContainer"]:has(.st-key-rfid_global_bridge) {
                position: absolute !important;
                left: -9999px !important;
                width: 0 !important;
                height: 0 !important;
                min-height: 0 !important;
                margin: 0 !important;
                padding: 0 !important;
                overflow: hidden !important;
                pointer-events: none !important;
            }
            [data-testid="stColumn"]:has(.ec-login-hero) [data-testid="stForm"],
            [data-testid="column"]:has(.ec-login-hero) [data-testid="stForm"] {
                padding: 11px 14px !important;
            }
        </style>
        <div class="ec-login-hero" style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
                    padding: 20px 24px; border-radius: 16px; color: white; margin-bottom: 0;">
            <div style="display:flex; align-items:center; gap:14px; margin-bottom:12px;">
                <div style="background:#4f46e5; width:44px; height:44px; min-width:44px; border-radius:12px;
                            display:flex; align-items:center; justify-content:center; font-size:23px;">
                    ⚙️
                </div>
                <div style="font-size: 1.72rem; font-weight: 900; line-height: 1.12; margin: 0;">
                    Portal de <span style="color: #818cf8;">Mantenimiento</span>
                </div>
            </div>
            <p style="color: #cbd5e1; font-size: 0.92rem; line-height: 1.46; margin: 0 0 13px 0;">
                Gestión inteligente de activos, control de averías, telemetría IoT Universal (Rev. 2.1) y planificación preventiva centralizada en una sola plataforma sincronizada.
            </p>
            <div style="padding:8px 13px; background:rgba(251, 191, 36, 0.12); border:1px solid rgba(251, 191, 36, 0.4); border-radius:9px; display:flex; align-items:center; gap:9px;">
                <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="#fbbf24" style="flex-shrink:0;">
                    <path d="M18 8h-1V6c0-2.76-2.24-5-5-5S7 3.24 7 6v2H6c-1.1 0-2 .9-2 2v10c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V10c0-1.1-.9-2-2-2zM9 6c0-1.66 1.34-3 3-3s3 1.34 3 3v2H9V6z"/>
                </svg>
                <span style="color:#fef3c7; font-size:0.87rem; font-weight:600;">Acceso exclusivo para personal autorizado de planta.</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Asistente BETA en modo acceso seguro (Modo Híbrido: Voz + RFID + PIN / Palabra)
        modulo_beta.render_beta_login_assistant(
            db=db,
            cfg=cfg,
            on_login_success=_completar_login_portal,
        )

    with col_der:
        def generar_usuario_auto(nombre_str):
            limpio = " ".join(nombre_str.strip().split())
            partes = limpio.split(" ")
            if len(partes) < 2:
                return ""
            sin_tildes = "".join(
                c for c in unicodedata.normalize("NFD", f"{partes[0][0].upper()}.{partes[1].capitalize()}")
                if unicodedata.category(c) != "Mn"
            )
            return sin_tildes

        tab_login, tab_reg = st.tabs(["🔐 Iniciar Sesión", "📝 Crear Cuenta"])

        with tab_login:
            st.subheader("Bienvenido de nuevo")
            st.caption("Ingresa tus credenciales para continuar.")
            if st.session_state.get("auth_logout_beta_msg"):
                st.info(st.session_state.pop("auth_logout_beta_msg"))
            if st.session_state.get("auth_timeout_msg"):
                st.warning(st.session_state.pop("auth_timeout_msg"))
            with st.form("form_login"):
                u_login = st.text_input("Usuario", placeholder="Ej. J.Perez")
                p_login = st.text_input("Contraseña", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Iniciar Sesión", type="primary", use_container_width=True)
                if submitted:
                    if not u_login or not p_login:
                        st.error("Ingresa usuario y contraseña.")
                    else:
                        user_match = db.authenticate_user(u_login.strip(), p_login.strip())
                        if user_match:
                            _completar_login_portal(user_match)
                        else:
                            st.error("Usuario o contraseña incorrectos.")

        with tab_reg:
            st.subheader("Crear una cuenta")
            st.caption("Regístrate para acceder al panel operativo.")

            if st.session_state.pop("limpiar_registro_user", False):
                st.session_state["reg_u_nombre"] = ""
                st.session_state["reg_u_cod_emp"] = ""
                st.session_state["reg_u_depto"] = ""
                st.session_state["reg_u_user"] = ""
                st.session_state["reg_u_pin"] = ""
                st.session_state["reg_u_cod"] = ""

            if st.session_state.get("reg_user_msg"):
                st.success(st.session_state.pop("reg_user_msg"))

            r_nombre = st.text_input(
                "Nombre Completo *",
                placeholder="Ej. Juan Pérez",
                key="reg_u_nombre"
            )
            rc_d1, rc_d2 = st.columns(2)
            r_depto = rc_d1.selectbox(
                "Departamento *",
                [""] + departamentos,
                format_func=lambda x: "Seleccione departamento..." if x == "" else x,
                key="reg_u_depto"
            )
            r_cod_emp = rc_d2.text_input(
                "Código de Empleado (Opcional)",
                placeholder="Ej. EMP-123 (opcional)",
                help="Si lo ingresas, se completará automáticamente en las secciones donde se requiera. Déjalo vacío para cuentas compartidas (ej. Taller).",
                key="reg_u_cod_emp"
            )

            usuario_generado = generar_usuario_auto(r_nombre)
            st.session_state["reg_u_user"] = usuario_generado

            st.text_input(
                "Usuario (Generado automáticamente)",
                disabled=True,
                placeholder="Se generará como N.Apellido (ej. J.Perez)",
                key="reg_u_user"
            )
            r_pin = st.text_input(
                "Contraseña (PIN de 4 dígitos) *",
                type="password",
                max_chars=4,
                placeholder="••••",
                key="reg_u_pin"
            )
            st.caption("• Mínimo y máximo de 4 dígitos numéricos (PIN).")
            codigo_inv = st.text_input("🔑 Código de Invitación (Planta)", type="password", placeholder="Solicítalo al Administrador", key="reg_u_cod")
            if st.button("Registrar Usuario", type="primary", use_container_width=True):
                codigo_correcto = cfg.get("codigo_invitacion", "PLANTA2026")

                if codigo_inv.strip() != codigo_correcto.strip():
                    st.error("❌ Código de invitación incorrecto. Solicítalo al Administrador.")
                    st.stop()
                if len(r_nombre.strip().split()) < 2 or not usuario_generado:
                    st.error("Ingresa al menos un Nombre y un Apellido (ej. Juan Pérez) para generar el usuario.")
                elif not r_depto:
                    st.error("Selecciona un departamento.")
                elif len(r_pin) != 4 or not r_pin.isdigit():
                    st.error("El PIN debe contener exactamente 4 dígitos numéricos.")
                else:
                    cod_emp_clean = r_cod_emp.strip().upper()
                    ok, msg = db.register_user(
                        usuario_generado,
                        r_pin,
                        r_nombre.strip(),
                        r_depto,
                        codigo_empleado=cod_emp_clean,
                    )
                    if ok:
                        st.session_state["limpiar_registro_user"] = True
                        tag_cod_ok = f" (Cód. {cod_emp_clean})" if cod_emp_clean else ""
                        st.session_state["reg_user_msg"] = f"¡Usuario '{usuario_generado}'{tag_cod_ok} registrado exitosamente! Ahora puedes iniciar sesión."
                        st.rerun()
                    else:
                        st.error(msg)


def _cerrar_modal_activos():
    st.session_state["modal_activos_abierto"] = False
    st.session_state["confirm_delete"] = None
    st.session_state["edit_baliza_id"] = None
    st.session_state["edit_perfil_key"] = None
    st.session_state["edit_master_item"] = None


@st.dialog("➕ Gestión de Registros Maestros", width="large", on_dismiss=_cerrar_modal_activos)
def modal_gestion_activos():
    cur_u_act = st.session_state.get("current_user") or {}
    es_super_act = (get_user_role(cur_u_act) == "superadmin")
    cfg = db.get_config()
    permisos_act = get_permisos_portal(cfg)
    # El Administrador Principal siempre mantiene acceso total (incluidos Balizas, Perfiles IoT y Logo)
    mostrar_iot_maestros = es_super_act
    base_areas = list(cfg["equiposPorArea"].keys())
    perfiles_all = db.get_all_perfiles()

    multi_sede_act = bool(permisos_act.get("habilitar_control_sede", False))
    sede_tab_opt = ["🏢 Sedes"] if multi_sede_act else []
    if es_super_act:
        secciones_maestros = (
            ["🔧 Equipo", "👷 Técnicos", "📡 Balizas", "🧩 Perfiles", "🚪 Sala", "📍 Área"] + sede_tab_opt + ["🏢 Departamento", "🖼️ Logo"]
            if mostrar_iot_maestros else
            ["🔧 Equipo", "👷 Técnicos", "🚪 Sala", "📍 Área"] + sede_tab_opt + ["🏢 Departamento", "🖼️ Logo"]
        )
    else:
        secciones_maestros = ["🔧 Equipo", "👷 Técnicos", "🚪 Sala", "📍 Área"] + sede_tab_opt + ["🏢 Departamento"]
        st.caption("👔 **Modo Administrador Interno:** puedes gestionar equipos, salas, áreas y departamentos de planta. La configuración de Balizas, Perfiles y Logo está reservada al Administrador Principal.")
    if st.session_state.get("tab_modal_activos") not in secciones_maestros:
        st.session_state["tab_modal_activos"] = secciones_maestros[0]

    seccion = st.radio(
        "Sección",
        secciones_maestros,
        horizontal=True,
        label_visibility="collapsed",
        key="tab_modal_activos"
    )
    st.divider()

    def render_confirmacion_borrado(tipo_key, etiqueta, on_confirm_fn):
        if st.session_state.get("confirm_delete") == tipo_key:
            st.warning(f"⚠️ ¿Estás seguro de que deseas eliminar **{etiqueta}**? Esta acción no se puede deshacer.")
            c_si, c_no = st.columns(2)
            if c_si.button("✅ Sí, eliminar", type="primary", key=f"yes_{tipo_key}", use_container_width=True):
                on_confirm_fn()
                st.session_state["confirm_delete"] = None
                st.rerun()
            if c_no.button("❌ Cancelar", key=f"no_{tipo_key}", use_container_width=True):
                st.session_state["confirm_delete"] = None
                st.rerun()

    if st.session_state.get("master_edit_msg"):
        st.success(st.session_state.pop("master_edit_msg"))

    if seccion == "🔧 Equipo":
        if st.session_state.get("add_eq_area") not in base_areas:
            st.session_state.pop("add_eq_area", None)
        c_sel1, c_sel2 = st.columns(2)
        area_sel = c_sel1.selectbox("Área a la que pertenece", base_areas, key="add_eq_area")
        salas_area_sel = cfg["salasPorArea"].get(area_sel, [])
        if st.session_state.get("add_eq_sala") not in ([""] + salas_area_sel):
            st.session_state.pop("add_eq_sala", None)
        sala_eq_sel = c_sel2.selectbox(
            "Sala / Ubicación",
            [""] + salas_area_sel,
            format_func=lambda x: "Todas / Sin sala específica" if x == "" else x,
            key="add_eq_sala"
        )

        perfil_keys = list(perfiles_all.keys())
        default_eq_idx = perfil_keys.index("motor") if "motor" in perfil_keys else 0
        if mostrar_iot_maestros:
            c1, c2, c3 = st.columns([1.4, 1, 1.3])
            eq_name = c1.text_input("Nombre del Equipo / Activo", placeholder="Ej. Caldera Vapor 150 BHP")
            eq_code = c2.text_input("Código del Equipo", placeholder="Ej. CAL-01 (Opcional)")
            eq_perfil = c3.selectbox(
                "Perfil Baliza IoT (Rev. 2.1)",
                perfil_keys,
                index=default_eq_idx,
                format_func=lambda k: f"{perfiles_all[k]['icono']} {perfiles_all[k]['nombre']}",
                key="add_eq_perfil"
            )
        else:
            c1, c2 = st.columns([1.5, 1.0])
            eq_name = c1.text_input("Nombre del Equipo / Activo", placeholder="Ej. Caldera Vapor 150 BHP")
            eq_code = c2.text_input("Código del Equipo", placeholder="Ej. CAL-01 (Opcional)")
            eq_perfil = "motor"

        if st.button("Agregar Equipo", type="primary", use_container_width=True):
            if not eq_name.strip():
                st.error("Completa el nombre del equipo.")
            elif any(e["nombre"].lower() == eq_name.strip().lower() and e.get("sala", "") == sala_eq_sel for e in cfg["equiposPorArea"].get(area_sel, [])):
                st.error("El equipo ya existe en esta sala.")
            else:
                cfg["equiposPorArea"][area_sel].append({
                    "nombre": eq_name.strip(),
                    "codigo": eq_code.strip(),
                    "sala": sala_eq_sel,
                    "perfil": eq_perfil
                })
                db.save_config(cfg)
                st.session_state["master_edit_msg"] = f"✅ Equipo '{eq_name.strip()}' agregado correctamente."
                st.rerun()

        st.divider()
        total_eqs_reg = sum(len(cfg["equiposPorArea"].get(a, [])) for a in base_areas)
        st.markdown(f"**📋 Equipos Registrados ({total_eqs_reg} equipos en {len(base_areas)} áreas — agrupados por Área):**")

        if total_eqs_reg == 0:
            st.info("No hay equipos registrados todavía. Agrega tu primer equipo en el formulario superior.")
        else:
            fe1, fe2 = st.columns([1.2, 1.8])
            flt_eq_area = fe1.selectbox(
                "Filtrar por Área",
                ["Todas las áreas"] + base_areas,
                key="eq_list_flt_area"
            )
            flt_eq_q = fe2.text_input(
                "Buscar equipo, código o sala",
                placeholder="Ej. Caldera, BOM-01, Compresión...",
                key="eq_list_flt_q"
            ).strip().lower()

            areas_iter = base_areas if flt_eq_area == "Todas las áreas" else [flt_eq_area]
            mostrados_areas = 0
            cur_edit_item = st.session_state.get("edit_master_item")
            cur_confirm_del = st.session_state.get("confirm_delete")
            p_fallback = perfiles_all.get("motor") or db.get_perfil_config("motor")

            for a_nom in areas_iter:
                eqs_en_area = cfg["equiposPorArea"].get(a_nom, [])
                eqs_match = []
                for idx_eq, eq in enumerate(eqs_en_area):
                    p_obj = perfiles_all.get(eq.get("perfil", "motor")) or p_fallback
                    if flt_eq_q:
                        blob_eq = f"{eq.get('nombre','')} {eq.get('codigo','')} {eq.get('sala','')} {a_nom} {p_obj.get('nombre','')}".lower()
                        if flt_eq_q not in blob_eq:
                            continue
                    del_id = f"eq_{idx_eq}_{a_nom}_{eq['nombre']}_{eq.get('sala', '')}"
                    edit_key = f"edit_eq_{idx_eq}_{a_nom}"
                    eqs_match.append((idx_eq, eq, p_obj, del_id, edit_key))

                if flt_eq_q and not eqs_match:
                    continue

                mostrados_areas += 1
                n_tot_a = len(eqs_en_area)
                n_vis_a = len(eqs_match)
                if flt_eq_q:
                    cnt_lbl = f"{n_vis_a} de {n_tot_a} equipo{'s' if n_tot_a != 1 else ''}"
                else:
                    cnt_lbl = f"{n_tot_a} equipo{'s' if n_tot_a != 1 else ''}"

                tiene_accion_abierta = any(
                    (cur_edit_item == ek or cur_confirm_del == di)
                    for _, _, _, di, ek in eqs_match
                )
                exp_area_open = bool(flt_eq_q) or (flt_eq_area != "Todas las áreas") or tiene_accion_abierta

                with st.expander(f"📍 {a_nom} ({cnt_lbl})", expanded=exp_area_open):
                    if not eqs_match:
                        st.caption("Sin equipos registrados en esta área.")
                    else:
                        for idx_eq, eq, p_cfg, del_id, edit_key in eqs_match:
                            ca, c_ed, cb = st.columns([5.0, 0.7, 0.7], vertical_alignment="center")
                            sala_tag = f" — 📍 *{eq['sala']}*" if eq.get("sala") else ""
                            cod_tag = f" `{eq['codigo']}`" if eq.get("codigo") else ""
                            if mostrar_iot_maestros:
                                ca.write(f"• {p_cfg['icono']} **{eq['nombre']}**{cod_tag}{sala_tag} · _{p_cfg['nombre']}_")
                            else:
                                ca.write(f"• 🔧 **{eq['nombre']}**{cod_tag}{sala_tag}")
                            if c_ed.button("✏️", key=f"btn_ed_{edit_key}", help=f"Editar '{eq['nombre']}'"):
                                st.session_state["edit_master_item"] = None if st.session_state.get("edit_master_item") == edit_key else edit_key
                                st.session_state["confirm_delete"] = None
                                st.rerun()
                            if cb.button("🗑️", key=f"btn_{del_id}", help=f"Eliminar '{eq['nombre']}'"):
                                st.session_state["confirm_delete"] = del_id
                                st.session_state["edit_master_item"] = None
                                st.rerun()

                            if st.session_state.get("edit_master_item") == edit_key:
                                with st.container(border=True):
                                    st.caption(f"✏️ Editando **{eq['nombre']}** — Los cambios se sincronizarán automáticamente en tickets, fallas, plan anual y balizas.")
                                    ec_a, ec_s = st.columns(2)
                                    idx_a_cur = base_areas.index(a_nom) if a_nom in base_areas else 0
                                    ed_area = ec_a.selectbox("Área", base_areas, index=idx_a_cur, key=f"inp_eq_area_{edit_key}")
                                    salas_ed_opts = list(cfg["salasPorArea"].get(ed_area, []))
                                    cur_eq_sala = (eq.get("sala") or "").strip()
                                    if cur_eq_sala and cur_eq_sala not in salas_ed_opts and ed_area == a_nom:
                                        salas_ed_opts.append(cur_eq_sala)
                                    opts_sala_full = [""] + salas_ed_opts
                                    idx_s_cur = opts_sala_full.index(cur_eq_sala) if cur_eq_sala in opts_sala_full else 0
                                    ed_sala = ec_s.selectbox(
                                        "Sala / Ubicación",
                                        opts_sala_full,
                                        index=idx_s_cur,
                                        format_func=lambda x: "Todas / Sin sala específica" if x == "" else x,
                                        key=f"inp_eq_sala_{edit_key}"
                                    )
                                    cur_p_key = eq.get("perfil", "motor")
                                    if mostrar_iot_maestros:
                                        ec1, ec2, ec3 = st.columns([1.4, 1.0, 1.3])
                                        ed_nom = ec1.text_input("Nombre del Equipo *", value=eq["nombre"], key=f"inp_eq_nom_{edit_key}")
                                        ed_cod = ec2.text_input("Código del Equipo", value=eq.get("codigo", ""), key=f"inp_eq_cod_{edit_key}")
                                        idx_p_cur = perfil_keys.index(cur_p_key) if cur_p_key in perfil_keys else default_eq_idx
                                        ed_perf = ec3.selectbox(
                                            "Perfil Baliza IoT",
                                            perfil_keys,
                                            index=idx_p_cur,
                                            format_func=lambda k: f"{perfiles_all[k]['icono']} {perfiles_all[k]['nombre']}",
                                            key=f"inp_eq_perf_{edit_key}"
                                        )
                                    else:
                                        ec1, ec2 = st.columns([1.5, 1.0])
                                        ed_nom = ec1.text_input("Nombre del Equipo *", value=eq["nombre"], key=f"inp_eq_nom_{edit_key}")
                                        ed_cod = ec2.text_input("Código del Equipo", value=eq.get("codigo", ""), key=f"inp_eq_cod_{edit_key}")
                                        ed_perf = cur_p_key
                                    b_sv, b_cn = st.columns(2)
                                    if b_sv.button("💾 Guardar Cambios", type="primary", use_container_width=True, key=f"save_{edit_key}"):
                                        ok_u, msg_u = db.update_equipo_maestro_cascada(
                                            old_area=a_nom,
                                            old_nombre=eq["nombre"],
                                            old_codigo=eq.get("codigo", ""),
                                            old_sala=eq.get("sala", ""),
                                            new_area=ed_area,
                                            new_nombre=ed_nom,
                                            new_codigo=ed_cod,
                                            new_sala=ed_sala,
                                            new_perfil=ed_perf,
                                        )
                                        if ok_u:
                                            st.session_state["edit_master_item"] = None
                                            st.session_state["master_edit_msg"] = f"✅ {msg_u}"
                                            st.rerun()
                                        else:
                                            st.error(msg_u)
                                    if b_cn.button("❌ Cancelar", use_container_width=True, key=f"cancel_{edit_key}"):
                                        st.session_state["edit_master_item"] = None
                                        st.rerun()

                            def _borrar_eq(a=a_nom, target=eq):
                                cfg["equiposPorArea"][a] = [e for e in cfg["equiposPorArea"][a] if e != target]
                                db.save_config(cfg)

                            render_confirmacion_borrado(del_id, f"el equipo '{eq['nombre']}'", _borrar_eq)

            if mostrados_areas == 0:
                st.info("No se encontraron equipos que coincidan con el filtro de búsqueda.")

    elif seccion == "📡 Balizas":
        # Inicializar o cargar formulario ANTES de dibujar los widgets
        if st.session_state.pop("blz_reset_form", False):
            st.session_state["edit_baliza_id"] = None
            for k_clr in ["blz_area", "blz_sala", "blz_equipo", "blz_id", "blz_cod_eq", "blz_perfil", "blz_volt", "blz_ct", "blz_pm", "blz_horo",
                          "blz_vfd_marca", "blz_slave_id", "blz_modo_hw", "blz_ec_air_id", "blz_dureza_ca", "blz_alcalinidad", "blz_padre_id",
                          "blz_mod_electrico", "blz_mod_analogico", "blz_mod_tanque", "blz_mod_rtd", "blz_mod_vibracion", "blz_mod_digital", "blz_mod_modbus",
                          "blz_dose_ch1_on", "blz_dose_ch1_fn", "blz_dose_ch2_on", "blz_dose_ch2_fn", "blz_dose_ch3_on", "blz_dose_ch3_fn", "blz_dose_lpr", "blz_dose_flow", "blz_diff_var", "blz_diff_cip"]:
                st.session_state.pop(k_clr, None)

        payload_edit = st.session_state.pop("blz_load_payload", None)
        if payload_edit:
            st.session_state["edit_baliza_id"] = payload_edit["baliza_id"]
            st.session_state["blz_area"] = payload_edit["area"]
            st.session_state["blz_sala"] = payload_edit.get("sala", "")
            st.session_state["blz_equipo"] = payload_edit["equipo"]
            st.session_state["blz_id"] = payload_edit["baliza_id"]
            st.session_state["blz_cod_eq"] = payload_edit.get("codigo_equipo", "")
            st.session_state["blz_perfil"] = payload_edit.get("perfil_equipo", "motor")
            st.session_state["blz_volt"] = float(payload_edit.get("voltaje_nom", 480.0))
            st.session_state["blz_ct"] = payload_edit.get("ct_ratio", "100A / 333mV")
            st.session_state["blz_pm"] = float(payload_edit.get("pm_intervalo_hrs", 2000.0))
            st.session_state["blz_horo"] = float(payload_edit.get("horometro_base", 0.0))
            st.session_state["blz_vfd_marca"] = payload_edit.get("vfd_marca", "ninguno")
            st.session_state["blz_slave_id"] = int(payload_edit.get("modbus_slave_id") or 1)
            st.session_state["blz_modo_hw"] = db.normalizar_modo_hardware(
                payload_edit.get("modo_hardware"), payload_edit.get("baliza_id", ""), payload_edit.get("perfil_equipo", "")
            )
            st.session_state["blz_ec_air_id"] = payload_edit.get("ec_air_node_id", "")
            st.session_state["blz_dureza_ca"] = float(payload_edit.get("agua_dureza_ca") or 120.0)
            st.session_state["blz_alcalinidad"] = float(payload_edit.get("agua_alcalinidad") or 110.0)
            st.session_state["blz_padre_id"] = (payload_edit.get("baliza_padre_id") or "").strip().upper()
            mods_ed = payload_edit.get("modulos") or db.get_default_modulos(payload_edit.get("perfil_equipo", "motor"))
            for mk in ["electrico", "analogico", "tanque", "rtd", "vibracion", "digital", "modbus"]:
                st.session_state[f"blz_mod_{mk}"] = bool(mods_ed.get(mk, False))
            dcfg_ed = payload_edit.get("dose_config") or db.DEFAULT_DOSE_CONFIG
            st.session_state["blz_dose_ch1_on"] = bool(dcfg_ed.get("ch1_activo", True))
            st.session_state["blz_dose_ch1_fn"] = dcfg_ed.get("ch1_funcion", db.DEFAULT_DOSE_CONFIG["ch1_funcion"])
            st.session_state["blz_dose_ch2_on"] = bool(dcfg_ed.get("ch2_activo", True))
            st.session_state["blz_dose_ch2_fn"] = dcfg_ed.get("ch2_funcion", db.DEFAULT_DOSE_CONFIG["ch2_funcion"])
            st.session_state["blz_dose_ch3_on"] = bool(dcfg_ed.get("ch3_activo", True))
            st.session_state["blz_dose_ch3_fn"] = dcfg_ed.get("ch3_funcion", db.DEFAULT_DOSE_CONFIG["ch3_funcion"])
            st.session_state["blz_dose_lpr"] = bool(dcfg_ed.get("lpr_activo", True))
            st.session_state["blz_dose_flow"] = bool(dcfg_ed.get("flow_switch", True))
            st.session_state["blz_diff_var"] = dcfg_ed.get("diff_variante", "Sanitario Tri-Clamp (85 °C)")
            st.session_state["blz_diff_cip"] = float(dcfg_ed.get("diff_cip_bar", 1.20))

        if st.session_state.get("blz_feedback_msg"):
            st.success(st.session_state.pop("blz_feedback_msg"))

        balizas_reg = db.get_balizas_config(solo_activas=False)
        demo_count = sum(1 for b in balizas_reg if b.get("es_demo", 0) == 1)

        # Barra superior de resumen y controles de Modo Demo Comercial
        top_b1, top_b2, top_b3 = st.columns([2.2, 1.15, 1.15], vertical_alignment="center")
        top_b1.markdown(f"**📡 Balizas IoT Vinculadas:** `{len(balizas_reg)}` registradas ({len(balizas_reg) - demo_count} reales • {demo_count} demo)")
        if top_b2.button("🧪 Cargar 6 Demo", use_container_width=True, help="Carga los 6 activos industriales de demostración comercial"):
            db.cargar_balizas_demo(n_puntos=14)
            st.session_state["blz_feedback_msg"] = "✅ Se cargaron las 6 balizas industriales de demostración."
            st.rerun()
        if top_b3.button("🧹 Quitar Demo", disabled=(demo_count == 0), use_container_width=True, help="Elimina solo las balizas demo, conservando los equipos reales del cliente"):
            eliminadas = db.vaciar_balizas_demo()
            st.session_state["blz_reset_form"] = True
            st.session_state["blz_feedback_msg"] = f"🧹 Se eliminaron {eliminadas} balizas de demostración. Tus balizas reales siguen intactas."
            st.rerun()

        st.divider()

        edit_id = st.session_state.get("edit_baliza_id")
        if edit_id:
            ed_col1, ed_col2 = st.columns([3.5, 1.2], vertical_alignment="center")
            ed_col1.info(f"✏️ **Editando Baliza:** `{edit_id}` — Modifica el equipo asignado, parámetros eléctricos o módulos de sensores.")
            if ed_col2.button("❌ Cancelar Edición", use_container_width=True, key="btn_cancel_edit_blz"):
                st.session_state["blz_reset_form"] = True
                st.rerun()
        else:
            st.markdown("**➕ Vincular Nueva Baliza a un Equipo de la Planta**")

        # Catálogo dinámico Área -> Sala -> Equipo (incluye área del equipo editado si no está en maestros)
        areas_opts = list(base_areas)
        cur_area_val = st.session_state.get("blz_area", "")
        if cur_area_val and cur_area_val not in areas_opts:
            areas_opts.append(cur_area_val)

        if not areas_opts:
            st.warning("Primero registra al menos un Área y un Equipo en las pestañas correspondientes.")
        else:
            bc1, bc2, bc3 = st.columns(3)
            b_area = bc1.selectbox("Área *", areas_opts, key="blz_area")

            salas_b = list(cfg["salasPorArea"].get(b_area, []))
            cur_sala_val = st.session_state.get("blz_sala", "")
            if cur_sala_val and cur_sala_val not in salas_b:
                salas_b.append(cur_sala_val)
            b_sala = bc2.selectbox(
                "Sala / Ubicación",
                [""] + salas_b,
                format_func=lambda x: "Todas las salas" if x == "" else x,
                key="blz_sala"
            )

            eqs_area = cfg["equiposPorArea"].get(b_area, [])
            eqs_filtrados = [
                e for e in eqs_area
                if (not b_sala) or (e.get("sala") == b_sala) or (not e.get("sala"))
            ]
            nombres_eq_b = [e["nombre"] for e in eqs_filtrados]
            cur_eq_val = st.session_state.get("blz_equipo", "")
            if cur_eq_val and cur_eq_val not in nombres_eq_b:
                nombres_eq_b.insert(0, cur_eq_val)

            if nombres_eq_b:
                b_equipo = bc3.selectbox("Equipo / Activo *", nombres_eq_b, key="blz_equipo")
            else:
                b_equipo = bc3.text_input("Equipo / Activo *", placeholder="Ej. Compresor Principal", key="blz_equipo")

            eq_meta = next((e for e in eqs_filtrados if e["nombre"] == b_equipo), {})
            cod_sug = eq_meta.get("codigo", "")
            perfil_sug = eq_meta.get("perfil", "motor")

            # Método / Arquitectura de Sensado (filtrado según switches de Superadmin en 🛡️ Admin -> Control de Módulos)
            hab_air_cfg = permisos_act.get("habilitar_ec_air", True)
            hab_hydro_cfg = permisos_act.get("habilitar_ec_hydro", True)
            hab_dose_cfg = permisos_act.get("habilitar_ec_dose", True)
            hab_diff_cfg = permisos_act.get("habilitar_ec_diff", True)
            modos_hw_keys = ["baliza_cableada"]
            if hab_air_cfg:
                modos_hw_keys.append("ec_air")
            if hab_hydro_cfg:
                modos_hw_keys.append("ec_hydro")
            if hab_dose_cfg:
                modos_hw_keys.append("ec_dose")
            if hab_diff_cfg:
                modos_hw_keys.append("ec_diff")
            if st.session_state.get("blz_modo_hw") not in modos_hw_keys:
                st.session_state["blz_modo_hw"] = "baliza_cableada"

            def _on_blz_modo_hw_change():
                mh = st.session_state.get("blz_modo_hw", "baliza_cableada")
                cur_id = str(st.session_state.get("blz_id") or "")
                slug_now = re.sub(r"[^A-Z0-9]", "", (cod_sug or b_equipo or "EQ01").upper())[:10] or "EQ01"
                prefijos_auto = ("B3P-UNI-", "EC-AIR-", "EC-HYDRO-", "EC-DOSE-", "EC-DIFF-")
                if mh == "ec_air":
                    if "ec_air" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_air"
                    if not edit_id and (not cur_id or cur_id.startswith(prefijos_auto)):
                        st.session_state["blz_id"] = f"EC-AIR-{slug_now}"
                    for mk, mv in db.get_default_modulos("ec_air").items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                elif mh == "ec_hydro":
                    if "ec_hydro" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_hydro"
                    if not edit_id and (not cur_id or cur_id.startswith(prefijos_auto)):
                        st.session_state["blz_id"] = f"EC-HYDRO-{slug_now}"
                    for mk, mv in db.get_default_modulos("ec_hydro").items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                elif mh == "ec_dose":
                    if "ec_dose" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_dose"
                    if not edit_id and (not cur_id or cur_id.startswith(prefijos_auto)):
                        st.session_state["blz_id"] = f"EC-DOSE-{slug_now}"
                    for mk, mv in db.get_default_modulos("ec_dose").items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                elif mh == "ec_diff":
                    if "ec_diff" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_diff"
                    if not edit_id and (not cur_id or cur_id.startswith(prefijos_auto)):
                        st.session_state["blz_id"] = f"EC-DIFF-{slug_now}"
                    for mk, mv in db.get_default_modulos("ec_diff").items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                elif mh == "hibrido":
                    if st.session_state.get("blz_perfil") in ("ec_air", "ec_hydro"):
                        st.session_state["blz_perfil"] = perfil_sug if perfil_sug in perfiles_all else "motor"
                    if not edit_id and (not cur_id or cur_id.startswith(("EC-AIR-", "EC-HYDRO-"))):
                        st.session_state["blz_id"] = f"B3P-UNI-{slug_now}"
                    defs_h = db.get_default_modulos(st.session_state.get("blz_perfil", "motor"))
                    defs_h["rtd"] = True
                    defs_h["vibracion"] = True
                    defs_h["modbus"] = True
                    for mk, mv in defs_h.items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                    if not st.session_state.get("blz_ec_air_id"):
                        st.session_state["blz_ec_air_id"] = f"EC-AIR-{slug_now}"
                else:
                    if st.session_state.get("blz_perfil") in ("ec_air", "ec_hydro"):
                        st.session_state["blz_perfil"] = perfil_sug if perfil_sug in perfiles_all else "motor"
                    if not edit_id and (not cur_id or cur_id.startswith(("EC-AIR-", "EC-HYDRO-"))):
                        st.session_state["blz_id"] = f"B3P-UNI-{slug_now}"
                    for mk, mv in db.get_default_modulos(st.session_state.get("blz_perfil", "motor")).items():
                        st.session_state[f"blz_mod_{mk}"] = mv

            b_modo_hw = st.selectbox(
                "🛰️ Método de Adquisición / Arquitectura Hardware *",
                modos_hw_keys,
                format_func=lambda k: f"{db.MODOS_HARDWARE_BALIZA[k]['icono']} {db.MODOS_HARDWARE_BALIZA[k]['nombre']}",
                on_change=_on_blz_modo_hw_change,
                key="blz_modo_hw"
            )
            st.caption(f"ℹ️ {db.MODOS_HARDWARE_BALIZA[b_modo_hw]['descripcion']}")

            # Sugerencia automática de ID y código solo al crear nueva baliza
            if not edit_id:
                slug_id = re.sub(r"[^A-Z0-9]", "", (cod_sug or b_equipo or "EQ01").upper())[:10] or "EQ01"
                if b_modo_hw == "ec_air":
                    id_default = f"EC-AIR-{slug_id}"
                elif b_modo_hw == "ec_hydro":
                    id_default = f"EC-HYDRO-{slug_id}"
                elif b_modo_hw == "ec_dose":
                    id_default = f"EC-DOSE-{slug_id}"
                elif b_modo_hw == "ec_diff":
                    id_default = f"EC-DIFF-{slug_id}"
                else:
                    id_default = f"B3P-UNI-{slug_id}"
                if "blz_id" not in st.session_state or not st.session_state["blz_id"]:
                    st.session_state["blz_id"] = id_default
                if cod_sug and st.session_state.get("blz_last_eq_auto") != b_equipo:
                    st.session_state["blz_cod_eq"] = cod_sug
                    st.session_state["blz_id"] = id_default
                    if b_modo_hw == "ec_air" and "ec_air" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_air"
                    elif b_modo_hw == "ec_hydro" and "ec_hydro" in perfiles_all:
                        st.session_state["blz_perfil"] = "ec_hydro"
                    else:
                        st.session_state["blz_perfil"] = perfil_sug if perfil_sug in perfiles_all else ("motor" if "motor" in perfiles_all else next(iter(perfiles_all.keys())))
                    defs_p = db.get_default_modulos(st.session_state["blz_perfil"])
                    if b_modo_hw == "hibrido":
                        defs_p["rtd"] = True
                        defs_p["vibracion"] = True
                        defs_p["modbus"] = True
                        st.session_state["blz_ec_air_id"] = f"EC-AIR-{slug_id}"
                    for mk, mv in defs_p.items():
                        st.session_state[f"blz_mod_{mk}"] = mv
                    st.session_state["blz_last_eq_auto"] = b_equipo

            def _on_blz_perfil_change():
                p_sel = st.session_state.get("blz_perfil", "motor")
                defs_m = db.get_default_modulos(p_sel)
                if p_sel == "ec_air" and hab_air_cfg:
                    st.session_state["blz_modo_hw"] = "ec_air"
                elif p_sel == "ec_hydro" and hab_hydro_cfg:
                    st.session_state["blz_modo_hw"] = "ec_hydro"
                elif p_sel == "ec_dose" and hab_dose_cfg:
                    st.session_state["blz_modo_hw"] = "ec_dose"
                elif p_sel == "ec_diff" and hab_diff_cfg:
                    st.session_state["blz_modo_hw"] = "ec_diff"
                for mk, mv in defs_m.items():
                    st.session_state[f"blz_mod_{mk}"] = mv

            perfil_keys_b = [
                k for k in perfiles_all.keys()
                if (k != "ec_air" or hab_air_cfg)
                and (k != "ec_hydro" or hab_hydro_cfg)
                and (k != "ec_dose" or hab_dose_cfg)
                and (k != "ec_diff" or hab_diff_cfg)
            ]
            if not perfil_keys_b:
                perfil_keys_b = list(perfiles_all.keys())
            if st.session_state.get("blz_perfil") not in perfil_keys_b:
                if b_modo_hw in ("ec_air", "ec_hydro", "ec_dose", "ec_diff") and b_modo_hw in perfil_keys_b:
                    st.session_state["blz_perfil"] = b_modo_hw
                else:
                    st.session_state["blz_perfil"] = "motor" if "motor" in perfil_keys_b else perfil_keys_b[0]
            # Garantizar valores iniciales de checkboxes
            for mk, mv in db.get_default_modulos(st.session_state["blz_perfil"]).items():
                st.session_state.setdefault(f"blz_mod_{mk}", mv)

            br2_1, br2_2, br2_3 = st.columns([1.25, 1.0, 1.45])
            lbl_id_hw = {
                "ec_hydro": "ID Nodo EC-Hydro *",
                "ec_dose":  "ID Nodo EC-Dose *",
                "ec_diff":  "ID Nodo EC-Diff *",
                "ec_air":   "ID Nodo EC-Air *",
            }.get(b_modo_hw, "ID Baliza Hardware *")
            ph_id_hw = {
                "ec_hydro": "Ej. EC-HYDRO-001",
                "ec_dose":  "Ej. EC-DOSE-001",
                "ec_diff":  "Ej. EC-DIFF-001",
                "ec_air":   "Ej. EC-AIR-001",
            }.get(b_modo_hw, "Ej. B3P-UNI-EMP01")
            b_id = br2_1.text_input(lbl_id_hw, placeholder=ph_id_hw, key="blz_id")
            b_cod_eq = br2_2.text_input("Código Equipo", placeholder="Ej. EMP-001", key="blz_cod_eq")
            b_perfil = br2_3.selectbox(
                "Perfil de Sensores *",
                perfil_keys_b,
                format_func=lambda k: f"{perfiles_all[k]['icono']} {perfiles_all[k]['nombre']}",
                on_change=_on_blz_perfil_change,
                key="blz_perfil"
            )

            ct_opts = list(db.CT_RATIOS_OPCIONES)
            if st.session_state.get("blz_ct") and st.session_state["blz_ct"] not in ct_opts:
                ct_opts.append(st.session_state["blz_ct"])
            volt_opts = list(db.VOLTAJES_NOM_OPCIONES)
            if st.session_state.get("blz_volt") and float(st.session_state["blz_volt"]) not in volt_opts:
                volt_opts.append(float(st.session_state["blz_volt"]))

            st.session_state.setdefault("blz_volt", 480.0)
            st.session_state.setdefault("blz_ct", "100A / 333mV")
            st.session_state.setdefault("blz_horo", 0.0)
            st.session_state.setdefault("blz_pm", 2000.0)
            st.session_state.setdefault("blz_ec_air_id", "")
            st.session_state.setdefault("blz_dureza_ca", 120.0)
            st.session_state.setdefault("blz_alcalinidad", 110.0)

            es_nodo_wireless = (b_modo_hw in ("ec_hydro", "ec_dose", "ec_diff"))
            st.session_state.setdefault("blz_dose_ch1_on", True)
            st.session_state.setdefault("blz_dose_ch1_fn", db.DEFAULT_DOSE_CONFIG["ch1_funcion"])
            st.session_state.setdefault("blz_dose_ch2_on", True)
            st.session_state.setdefault("blz_dose_ch2_fn", db.DEFAULT_DOSE_CONFIG["ch2_funcion"])
            st.session_state.setdefault("blz_dose_ch3_on", True)
            st.session_state.setdefault("blz_dose_ch3_fn", db.DEFAULT_DOSE_CONFIG["ch3_funcion"])
            st.session_state.setdefault("blz_dose_lpr", True)
            st.session_state.setdefault("blz_dose_flow", True)
            st.session_state.setdefault("blz_diff_var", "Sanitario Tri-Clamp (85 °C)")
            st.session_state.setdefault("blz_diff_cip", 1.20)

            b_dose_cfg = dict(db.DEFAULT_DOSE_CONFIG)
            if b_modo_hw == "ec_hydro":
                br3_1, br3_2, br3_3, br3_4 = st.columns(4)
                b_volt = 480.0
                b_ct = "Sin CT (EC-Hydro)"
                b_ec_air_id = b_id.strip().upper()
                b_dureza_ca = br3_1.number_input("Dureza Ca²⁺ base (mg/L)", min_value=5.0, max_value=2000.0, step=10.0, key="blz_dureza_ca", help="Valor de referencia de laboratorio para calcular el Índice de Langelier (LSI)")
                b_alcalinidad = br3_2.number_input("Alcalinidad base (mg/L)", min_value=5.0, max_value=2000.0, step=10.0, key="blz_alcalinidad", help="Alcalinidad total base en mg/L CaCO₃ para el cálculo de LSI")
                b_horo = br3_3.number_input("Horómetro Inicial (hrs)", min_value=0.0, step=10.0, key="blz_horo")
                b_pm = br3_4.number_input("Intervalo PM (hrs)", min_value=50.0, step=100.0, key="blz_pm")
            elif b_modo_hw == "ec_dose":
                b_volt = 24.0
                b_ct = "24V DC (EC-Dose)"
                b_ec_air_id = b_id.strip().upper()
                b_dureza_ca = 120.0
                b_alcalinidad = 110.0
                b_horo = 0.0
                b_pm = 2000.0
                st.markdown("**🧪 Configuración de Canales y Seguridad de este EC-Dose** *(desmarca los canales que no se usen en este equipo)*")
                fn_opts = list(db.DOSE_FUNCIONES_CANAL)
                for fk in ("blz_dose_ch1_fn", "blz_dose_ch2_fn", "blz_dose_ch3_fn"):
                    if st.session_state.get(fk) not in fn_opts:
                        fn_opts.append(st.session_state[fk])
                dc1_a, dc1_b = st.columns([0.85, 2.15], vertical_alignment="center")
                d_ch1_on = dc1_a.checkbox("Canal 1 (CH1)", key="blz_dose_ch1_on")
                d_ch1_fn = dc1_b.selectbox("Función CH1", fn_opts, disabled=not d_ch1_on, label_visibility="collapsed", key="blz_dose_ch1_fn")
                dc2_a, dc2_b = st.columns([0.85, 2.15], vertical_alignment="center")
                d_ch2_on = dc2_a.checkbox("Canal 2 (CH2)", key="blz_dose_ch2_on")
                d_ch2_fn = dc2_b.selectbox("Función CH2", fn_opts, disabled=not d_ch2_on, label_visibility="collapsed", key="blz_dose_ch2_fn")
                dc3_a, dc3_b = st.columns([0.85, 2.15], vertical_alignment="center")
                d_ch3_on = dc3_a.checkbox("Canal 3 (CH3 / Purga)", key="blz_dose_ch3_on")
                d_ch3_fn = dc3_b.selectbox("Función CH3", fn_opts, disabled=not d_ch3_on, label_visibility="collapsed", key="blz_dose_ch3_fn")
                ds1, ds2 = st.columns(2)
                d_lpr = ds1.checkbox("🔬 Sonda de Corrosión LPR (mpy / Pitting)", key="blz_dose_lpr")
                d_flw = ds2.checkbox("💧 Enclavamiento Flow Switch obligatorio", key="blz_dose_flow")
                b_dose_cfg = {
                    "ch1_activo": bool(d_ch1_on), "ch1_funcion": d_ch1_fn,
                    "ch2_activo": bool(d_ch2_on), "ch2_funcion": d_ch2_fn,
                    "ch3_activo": bool(d_ch3_on), "ch3_funcion": d_ch3_fn,
                    "lpr_activo": bool(d_lpr), "flow_switch": bool(d_flw),
                }
            elif b_modo_hw == "ec_diff":
                b_volt = 3.6
                b_ct = "AA 3.6V (EC-Diff)"
                b_ec_air_id = b_id.strip().upper()
                b_dureza_ca = 120.0
                b_alcalinidad = 110.0
                df1, df2, df3 = st.columns([1.6, 1.0, 1.0])
                d_var = df1.selectbox(
                    "Variante Mecánica EC-Diff",
                    ["Sanitario Tri-Clamp (85 °C)", 'Industrial 1/4" NPT'],
                    key="blz_diff_var"
                )
                d_cip = df2.number_input("Umbral CIP (bar)", min_value=0.3, max_value=4.5, step=0.1, key="blz_diff_cip")
                b_horo = df3.number_input("Horómetro Inicial (hrs)", min_value=0.0, step=10.0, key="blz_horo")
                b_pm = 2000.0
                b_dose_cfg = {"diff_variante": d_var, "diff_cip_bar": float(d_cip)}
            elif b_modo_hw == "ec_air":
                br3_1, br3_2, br3_3, br3_4 = st.columns(4)
                b_volt = br3_1.selectbox("Tensión Nominal", volt_opts, format_func=lambda v: f"{int(v)} V 3Φ", key="blz_volt")
                b_ct = br3_2.selectbox("Relación CT (333 mV)", ct_opts, key="blz_ct")
                b_horo = br3_3.number_input("Horómetro Inicial (hrs)", min_value=0.0, step=10.0, key="blz_horo")
                b_pm = br3_4.number_input("Intervalo PM (hrs)", min_value=50.0, step=100.0, key="blz_pm")
                b_dureza_ca = 120.0
                b_alcalinidad = 110.0
                b_ec_air_id = st.text_input(
                    "📡 ID Nodo EC-Air en Motor (BLE 5.0)",
                    placeholder="Ej. EC-AIR-001",
                    key="blz_ec_air_id",
                    help="Identificador del sensor EC-Air SW 41 mm emparejado con esta baliza"
                ) or b_id.strip().upper()
            else:
                br3_1, br3_2, br3_3, br3_4 = st.columns(4)
                b_volt = br3_1.selectbox("Tensión Nominal", volt_opts, format_func=lambda v: f"{int(v)} V 3Φ", key="blz_volt")
                b_ct = br3_2.selectbox("Relación CT (333 mV)", ct_opts, key="blz_ct")
                b_horo = br3_3.number_input("Horómetro Inicial (hrs)", min_value=0.0, step=10.0, key="blz_horo")
                b_pm = br3_4.number_input("Intervalo PM (hrs)", min_value=50.0, step=100.0, key="blz_pm")
                b_dureza_ca = 120.0
                b_alcalinidad = 110.0
                if b_modo_hw == "hibrido":
                    b_ec_air_id = st.text_input(
                        "📡 ID Nodo EC-Air emparejado por BLE (vibración + temperatura del motor)",
                        placeholder="Ej. EC-AIR-001",
                        key="blz_ec_air_id",
                        help="Identificador del sensor EC-Air SW 41 mm que envía vibración triaxial y TMP117 a esta baliza"
                    )
                else:
                    b_ec_air_id = ""

            if b_modo_hw in ("ec_air", "ec_hydro", "ec_dose", "ec_diff"):
                padres_disp = [
                    bp for bp in balizas_reg
                    if bp.get("modo_hardware") not in ("ec_air", "ec_hydro", "ec_dose", "ec_diff")
                    and (not edit_id or bp["baliza_id"].upper() != str(edit_id).strip().upper())
                ]
                padres_map_lbl = {"": "📡 Independiente (sin baliza padre asociada)"}
                for bp in padres_disp:
                    ic_bp = perfiles_all.get(bp["perfil_equipo"], {}).get("icono", "⚙️")
                    padres_map_lbl[bp["baliza_id"]] = f"{ic_bp} {bp['equipo']} [{bp['baliza_id']}] — {bp['area']}"
                padres_opts = list(padres_map_lbl.keys())
                if st.session_state.get("blz_padre_id") not in padres_opts:
                    st.session_state["blz_padre_id"] = ""
                b_padre_id = st.selectbox(
                    "🔗 Baliza Padre / Gateway Asociada (agrupación en Monitorización y Gestión)",
                    padres_opts,
                    format_func=lambda k: padres_map_lbl.get(k, k),
                    key="blz_padre_id",
                    help="Asocia este EC-Air o EC-Hydro a la Baliza principal del sistema para mostrarlo desplegable dentro de ella."
                )
            else:
                b_padre_id = ""

            st.markdown("**🧩 Módulos de Sensores Habilitados en esta Máquina** *(solo se mostrarán en Monitorización los marcados)*")
            mc1, mc2, mc3, mc4 = st.columns(4)
            m_elec = mc1.checkbox("⚡ Eléctrico 3Φ", disabled=es_nodo_wireless, key="blz_mod_electrico")
            m_ana = mc2.checkbox("🎛️ Analógicas 4–20 mA", disabled=es_nodo_wireless, key="blz_mod_analogico")
            m_tanq = mc3.checkbox("🛢️ Visor Tanque/Nivel", disabled=(not m_ana or es_nodo_wireless), key="blz_mod_tanque")
            lbl_rtd_chk = "🌡️ Temp. Agua (PT1000)" if b_modo_hw == "ec_hydro" else ("🌡️ Temp. Contacto (TMP117)" if b_modo_hw in ("ec_air", "hibrido") else "🌡️ Temp. RTD PT100")
            m_rtd = mc4.checkbox(lbl_rtd_chk, key="blz_mod_rtd")

            mc5, mc6, mc7, _ = st.columns(4)
            lbl_vib_chk = "📳 Vibración EC-Air (IIS3DWB)" if b_modo_hw in ("ec_air", "hibrido") else "📳 Vibración ISO 20816"
            m_vib = mc5.checkbox(lbl_vib_chk, disabled=(b_modo_hw == "ec_hydro"), key="blz_mod_vibracion")
            m_dig = mc6.checkbox("🔌 Digitales DI1–DI4", disabled=es_nodo_wireless, key="blz_mod_digital")
            lbl_mod_chk = "💧 Química Agua (pH/ORP/EC/LSI)" if b_modo_hw == "ec_hydro" else ("📡 Salud BLE / FFT + RS-485 VFD" if b_modo_hw == "ec_air" else ("🔗 RS-485 + Salud EC-Air BLE" if b_modo_hw == "hibrido" else "🔗 Bus RS-485 Modbus"))
            hlp_mod_chk = (
                "Habilita la tarjeta de salud BLE/FFT del sensor EC-Air y la lectura del Variador VFD vía RS-485 Modbus de la Baliza Padre."
                if b_modo_hw == "ec_air" else None
            )
            m_mod = mc7.checkbox(lbl_mod_chk, key="blz_mod_modbus", help=hlp_mod_chk)

            vfd_keys = list(db.VFD_MARCAS_MODBUS.keys())
            if st.session_state.get("blz_vfd_marca") not in vfd_keys:
                st.session_state["blz_vfd_marca"] = "abb_acs" if b_perfil == "motor_vfd" else "ninguno"
            st.session_state.setdefault("blz_slave_id", 1)

            if not es_nodo_wireless and (m_mod or b_perfil == "motor_vfd"):
                vf1, vf2 = st.columns([2.4, 0.9])
                b_vfd_marca = vf1.selectbox(
                    "🎛️ Marca / Serie de Variador VFD (RS-485 Modbus RTU)",
                    vfd_keys,
                    format_func=lambda k: f"{db.VFD_MARCAS_MODBUS[k]['nombre']} ({db.VFD_MARCAS_MODBUS[k]['series']})",
                    key="blz_vfd_marca"
                )
                b_slave_id = vf2.number_input("Slave ID Modbus", min_value=1, max_value=247, step=1, key="blz_slave_id")
                vfd_sel_info = db.VFD_MARCAS_MODBUS[b_vfd_marca]
                if b_vfd_marca != "ninguno":
                    st.caption(
                        f"🔧 **Firmware ESP32-S3:** selecciona `#define VFD_MARCA_SELECCIONADA {vfd_sel_info['fw_define']}` • "
                        f"Parámetros RS-485 recomendados: `{vfd_sel_info['baud']}` • `MODBUS_SLAVE_ID = {int(b_slave_id)}`."
                    )
            else:
                b_vfd_marca = "ninguno"
                b_slave_id = 1

            btn_save_lbl = "💾 Guardar Cambios de Baliza" if edit_id else "➕ Vincular Baliza / Sensor al Equipo"
            if st.button(btn_save_lbl, type="primary", use_container_width=True, key="btn_save_baliza_cfg"):
                mods_payload = {
                    "electrico": bool(m_elec) if not es_nodo_wireless else False,
                    "analogico": bool(m_ana) if not es_nodo_wireless else False,
                    "tanque": bool(m_tanq and m_ana) if not es_nodo_wireless else False,
                    "rtd": bool(m_rtd),
                    "vibracion": bool(m_vib) if b_modo_hw != "ec_hydro" else False,
                    "digital": bool(m_dig) if not es_nodo_wireless else False,
                    "modbus": bool(m_mod),
                }
                sala_guardar = b_sala or eq_meta.get("sala", "")
                ok_b, msg_b = db.save_baliza_config({
                    "baliza_id": b_id,
                    "codigo_equipo": b_cod_eq,
                    "equipo": b_equipo,
                    "area": b_area,
                    "sala": sala_guardar,
                    "perfil_equipo": b_perfil,
                    "voltaje_nom": b_volt,
                    "ct_ratio": b_ct,
                    "pm_intervalo_hrs": b_pm,
                    "horometro_base": b_horo,
                    "modulos": mods_payload,
                    "vfd_marca": b_vfd_marca,
                    "modbus_slave_id": int(b_slave_id),
                    "modo_hardware": b_modo_hw,
                    "ec_air_node_id": b_ec_air_id,
                    "agua_dureza_ca": float(b_dureza_ca),
                    "agua_alcalinidad": float(b_alcalinidad),
                    "baliza_padre_id": b_padre_id,
                    "dose_config": b_dose_cfg,
                    "es_demo": 0 if not edit_id else (db.get_baliza_by_id(edit_id) or {}).get("es_demo", 0),
                    "activa": 1,
                }, old_baliza_id=edit_id)
                if ok_b:
                    st.session_state["blz_reset_form"] = True
                    st.session_state["blz_feedback_msg"] = f"✅ {msg_b}"
                    st.rerun()
                else:
                    st.error(msg_b)

        st.divider()
        st.markdown("**📋 Balizas y Sensores Registrados (Agrupados por Sistema / Baliza Padre):**")
        if not balizas_reg:
            st.info("No hay balizas vinculadas todavía. Selecciona un equipo arriba para vincular tu primera baliza o pulsa **'🧪 Cargar 6 Demo'** para presentaciones comerciales.")
        else:
            # Filtros rápidos para escalar cómodamente a 170+ equipos
            areas_blz_list = sorted(list({b["area"] for b in balizas_reg if b.get("area")}))
            fb1, fb2 = st.columns([1.2, 1.8])
            flt_blz_area = fb1.selectbox("Filtrar por Área", ["Todas las áreas"] + areas_blz_list, key="blz_list_flt_area")
            flt_blz_q = fb2.text_input("Buscar equipo, ID de baliza o sala", placeholder="Ej. Chiller, EC-AIR, B3P-UNI...", key="blz_list_flt_q").strip().lower()

            etiquetas_mod = [
                ("electrico", "3Φ"), ("analogico", "4-20mA"), ("tanque", "Tanque"),
                ("rtd", "PT100"), ("vibracion", "Vib"), ("digital", "DI"), ("modbus", "RS-485")
            ]

            def _render_fila_baliza_cfg(b_item, prefijo=""):
                p_c = perfiles_all.get(b_item["perfil_equipo"]) or db.get_perfil_config(b_item["perfil_equipo"])
                mods_act = [lbl for mk, lbl in etiquetas_mod if b_item["modulos"].get(mk)]
                mods_str = " · ".join(mods_act) if mods_act else "Solo ambiente SHT40"
                demo_tag = " `[DEMO]`" if b_item.get("es_demo", 0) == 1 else ""
                sala_txt = f" • {b_item['sala']}" if b_item.get("sala") else ""

                del_id = f"blz_{b_item['baliza_id']}"
                col_info, col_ed, col_del = st.columns([5.2, 0.7, 0.7], vertical_alignment="center")
                vfd_m_k = b_item.get("vfd_marca", "ninguno")
                vfd_tag = ""
                if vfd_m_k and vfd_m_k != "ninguno" and vfd_m_k in db.VFD_MARCAS_MODBUS:
                    vfd_tag = f" | 🎛️ {db.VFD_MARCAS_MODBUS[vfd_m_k]['nombre']} (ID {b_item.get('modbus_slave_id', 1)})"
                mh_b = b_item.get("modo_hardware", "baliza_cableada")
                mh_meta = db.MODOS_HARDWARE_BALIZA.get(mh_b, db.MODOS_HARDWARE_BALIZA["baliza_cableada"])
                if mh_b == "ec_hydro":
                    hw_line = f"{mh_meta['icono']} **EC-Hydro BLE 5.0** (Ca²⁺ {b_item.get('agua_dureza_ca', 120):.0f} • Alc. {b_item.get('agua_alcalinidad', 110):.0f} mg/L)"
                elif mh_b == "ec_dose":
                    dc_i = b_item.get("dose_config") or db.DEFAULT_DOSE_CONFIG
                    n_ch = sum(1 for k_ch in ("ch1_activo", "ch2_activo", "ch3_activo") if dc_i.get(k_ch, True))
                    lpr_t = " + LPR" if dc_i.get("lpr_activo", True) else ""
                    hw_line = f"{mh_meta['icono']} **EC-Dose BLE 5.0** ({n_ch} canal(es) activo(s){lpr_t} • 24 V DC)"
                elif mh_b == "ec_diff":
                    dc_i = b_item.get("dose_config") or db.DEFAULT_DOSE_CONFIG
                    hw_line = f"{mh_meta['icono']} **EC-Diff BLE 5.0** ({dc_i.get('diff_variante', 'Tri-Clamp 85 °C')} • CIP {dc_i.get('diff_cip_bar', 1.2):.2f} bar)"
                elif mh_b == "ec_air":
                    hw_line = f"{mh_meta['icono']} **EC-Air BLE 5.0** (1/2 AA 3.6V){vfd_tag}"
                elif mh_b == "hibrido":
                    ec_pair = f" + {b_item['ec_air_node_id']}" if b_item.get("ec_air_node_id") else " + EC-Air BLE"
                    hw_line = f"{mh_meta['icono']} **Híbrido**{ec_pair} • ⚡ {int(b_item['voltaje_nom'])}V • CT {b_item['ct_ratio']}{vfd_tag}"
                else:
                    hw_line = f"{mh_meta['icono']} ⚡ {int(b_item['voltaje_nom'])}V • CT {b_item['ct_ratio']}{vfd_tag}"
                col_info.markdown(
                    f"{prefijo}{p_c['icono']} **{b_item['equipo']}** `{b_item['baliza_id']}`{demo_tag}  \n"
                    f"<span style='font-size:12px; color:#475569;'>📍 {b_item['area']}{sala_txt} | {hw_line} | 🧩 {mods_str}</span>",
                    unsafe_allow_html=True
                )
                if col_ed.button("✏️", key=f"edit_{del_id}", help=f"Editar {b_item['baliza_id']}"):
                    st.session_state["blz_load_payload"] = b_item
                    st.rerun()
                if col_del.button("🗑️", key=f"btn_{del_id}", help=f"Desvincular {b_item['baliza_id']}"):
                    st.session_state["confirm_delete"] = del_id
                    st.rerun()

                def _borrar_blz(target_id=b_item["baliza_id"]):
                    db.delete_baliza_config(target_id, borrar_telemetria=True)
                    if st.session_state.get("edit_baliza_id") == target_id:
                        st.session_state["edit_baliza_id"] = None

                render_confirmacion_borrado(del_id, f"la baliza '{b_item['baliza_id']}' ({b_item['equipo']})", _borrar_blz)

            def _match_blz_flt(b_item):
                if flt_blz_area != "Todas las áreas" and b_item.get("area") != flt_blz_area:
                    return False
                if flt_blz_q:
                    blob_b = f"{b_item.get('baliza_id','')} {b_item.get('equipo','')} {b_item.get('codigo_equipo','')} {b_item.get('area','')} {b_item.get('sala','')}".lower()
                    if flt_blz_q not in blob_b:
                        return False
                return True

            # Construir jerarquía Padre -> Hijos (EC-Air / EC-Hydro) + Independientes
            padres_ids_validos = {
                b["baliza_id"].upper() for b in balizas_reg
                if b.get("modo_hardware") not in ("ec_air", "ec_hydro", "ec_dose", "ec_diff")
            }
            hijos_por_padre = {}
            padres_list = []
            independientes_list = []
            for b in balizas_reg:
                pid_b = (b.get("baliza_padre_id") or "").strip().upper()
                if b.get("modo_hardware") in ("ec_air", "ec_hydro", "ec_dose", "ec_diff"):
                    if pid_b and pid_b in padres_ids_validos:
                        hijos_por_padre.setdefault(pid_b, []).append(b)
                    else:
                        independientes_list.append(b)
                else:
                    padres_list.append(b)

            mostrados_cfg = 0
            for bp in padres_list:
                hijos_bp = sorted(
                    hijos_por_padre.get(bp["baliza_id"].upper(), []),
                    key=lambda x: (0 if x.get("modo_hardware") == "ec_air" else 1, x["equipo"].lower())
                )
                padre_ok = _match_blz_flt(bp)
                hijos_vis = [h for h in hijos_bp if _match_blz_flt(h)] if (flt_blz_q or flt_blz_area != "Todas las áreas") else hijos_bp
                if not padre_ok and not hijos_vis:
                    continue
                mostrados_cfg += 1
                p_ic = (perfiles_all.get(bp["perfil_equipo"]) or {}).get("icono", "⚙️")
                n_h = len(hijos_bp)
                tag_h = f" • {n_h} sensor{'es' if n_h != 1 else ''} asociado{'s' if n_h != 1 else ''}" if n_h > 0 else " • Baliza única"
                exp_open = bool(flt_blz_q) or (st.session_state.get("confirm_delete") in ([f"blz_{bp['baliza_id']}"] + [f"blz_{h['baliza_id']}" for h in hijos_bp]))
                with st.expander(f"{p_ic} {bp['equipo']} [{bp['baliza_id']}]{tag_h} — 📍 {bp['area']}", expanded=exp_open):
                    _render_fila_baliza_cfg(bp, prefijo="🔌 ")
                    if hijos_bp:
                        st.markdown(f"<div style='font-size:11.8px; font-weight:700; color:#0369a1; margin:6px 0 4px 10px;'>↳ Sensores EC-Air / EC-Hydro asociados ({len(hijos_bp)}):</div>", unsafe_allow_html=True)
                        for h_item in (hijos_vis if (flt_blz_q and not padre_ok) else hijos_bp):
                            _render_fila_baliza_cfg(h_item, prefijo="↳ ")

            indep_vis = [bi for bi in independientes_list if _match_blz_flt(bi)]
            if indep_vis:
                mostrados_cfg += 1
                exp_ind_open = bool(flt_blz_q) or (len(padres_list) == 0) or any(
                    st.session_state.get("confirm_delete") == f"blz_{bi['baliza_id']}" for bi in indep_vis
                )
                with st.expander(f"📡 Sensores Independientes sin Baliza Padre ({len(indep_vis)})", expanded=exp_ind_open):
                    st.caption("Puedes editar cualquier sensor (✏️) para asociarlo a una Baliza Padre y agruparlo dentro de ella.")
                    for bi in indep_vis:
                        _render_fila_baliza_cfg(bi)

            if mostrados_cfg == 0:
                st.info("No se encontraron balizas o sensores que coincidan con el filtro de búsqueda.")

    elif seccion == "🧩 Perfiles":
        iconos_lista = [ic for ic, _ in db.ICONOS_PERFILES]
        iconos_desc = {ic: desc for ic, desc in db.ICONOS_PERFILES}
        di_type_labels = {
            "alarm_on": "🔴 Alarma al activarse (1)",
            "alarm_off": "🔴 Alarma al perder señal (0)",
            "warn_on": "🟡 Aviso al activarse (1)",
            "info": "🟢 Solo estado / Informativa",
        }
        di_type_keys = list(di_type_labels.keys())

        def _cargar_perfil_en_estado(p_obj, modo_edicion=False):
            st.session_state["edit_perfil_key"] = p_obj["perfil_key"] if modo_edicion else None
            st.session_state["pf_nombre"] = p_obj["nombre"] if modo_edicion else f"{p_obj['nombre']} (Copia)"
            ic_obj = p_obj.get("icono", "⚙️")
            if ic_obj in iconos_lista:
                st.session_state["pf_icono_sel"] = ic_obj
                st.session_state["pf_icono_custom"] = ""
            else:
                st.session_state["pf_icono_sel"] = "⚙️"
                st.session_state["pf_icono_custom"] = ic_obj
            st.session_state["pf_widget_tipo"] = "tank" if p_obj.get("widget_tipo") == "tank" else "pressure"
            st.session_state["pf_widget_titulo"] = p_obj.get("widget_titulo", "NIVEL PROCESO")
            st.session_state["pf_tank_low_lbl"] = p_obj.get("tank_low_label", "BAJO")
            st.session_state["pf_tank_high_lbl"] = p_obj.get("tank_high_label", "ALTO")
            st.session_state["pf_modbus_label"] = p_obj.get("modbus_label", "Controlador Industrial")
            st.session_state["pf_modbus_meta"] = p_obj.get("modbus_meta", "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01")

            for ak in ["ai1", "ai2", "ai3", "ai4"]:
                ca = (p_obj.get("ai") or {}).get(ak, {})
                st.session_state[f"pf_{ak}_lbl"] = ca.get("label", f"Entrada {ak.upper()}")
                st.session_state[f"pf_{ak}_unit"] = ca.get("unit", "%")
                st.session_state[f"pf_{ak}_min"] = float(ca.get("min", 0.0))
                st.session_state[f"pf_{ak}_max"] = float(ca.get("max", 100.0))
                st.session_state[f"pf_{ak}_alo"] = float(ca["alarm_low"]) if ca.get("alarm_low") is not None else None
                st.session_state[f"pf_{ak}_ahi"] = float(ca["alarm_high"]) if ca.get("alarm_high") is not None else None

            for pk, def_l in [("pt100_1", "Temp. Principal"), ("pt100_2", "Temp. Secundaria")]:
                cp = (p_obj.get("pt100") or {}).get(pk, {})
                st.session_state[f"pf_{pk}_lbl"] = cp.get("label", def_l)
                st.session_state[f"pf_{pk}_alo"] = float(cp["alarm_low"]) if cp.get("alarm_low") is not None else None
                st.session_state[f"pf_{pk}_wlo"] = float(cp["warn_low"]) if cp.get("warn_low") is not None else None
                st.session_state[f"pf_{pk}_whi"] = float(cp["warn_high"]) if cp.get("warn_high") is not None else None
                st.session_state[f"pf_{pk}_ahi"] = float(cp["alarm_high"]) if cp.get("alarm_high") is not None else None

            for dk in ["di1", "di2", "di3", "di4"]:
                cd = (p_obj.get("di") or {}).get(dk, {})
                st.session_state[f"pf_{dk}_lbl"] = cd.get("label", f"Entrada {dk.upper()}")
                st.session_state[f"pf_{dk}_type"] = cd.get("type", "info") if cd.get("type") in di_type_keys else "info"

            mods_d = p_obj.get("modulos_default") or db.get_default_modulos(p_obj.get("perfil_key", "motor"))
            for mk in ["electrico", "analogico", "tanque", "rtd", "vibracion", "digital", "modbus"]:
                st.session_state[f"pf_mod_{mk}"] = bool(mods_d.get(mk, False))

        # Limpieza o precarga ANTES de dibujar widgets
        if st.session_state.pop("pf_reset_form", False):
            st.session_state["edit_perfil_key"] = None
            for k_state in list(st.session_state.keys()):
                if k_state.startswith("pf_"):
                    st.session_state.pop(k_state, None)

        req_load = st.session_state.pop("pf_load_request", None)
        if req_load:
            _cargar_perfil_en_estado(req_load["obj"], modo_edicion=req_load["edit"])

        # Inicializar valores por defecto si el formulario está vacío
        if "pf_nombre" not in st.session_state:
            st.session_state["pf_nombre"] = ""
            st.session_state["pf_icono_sel"] = "🥛"
            st.session_state["pf_icono_custom"] = ""
            st.session_state["pf_widget_tipo"] = "tank"
            st.session_state["pf_widget_titulo"] = "VARIABLE PRINCIPAL"
            st.session_state["pf_tank_low_lbl"] = "BAJO"
            st.session_state["pf_tank_high_lbl"] = "ALTO"
            st.session_state["pf_modbus_label"] = "Controlador Industrial"
            st.session_state["pf_modbus_meta"] = "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01"
            for idx_a, (ak, def_lbl, def_u) in enumerate([
                ("ai1", "Nivel / Variable Principal", "%"),
                ("ai2", "Presión de Proceso", "bar"),
                ("ai3", "Caudal / Flujo", "L/min"),
                ("ai4", "Variable Auxiliar", "%"),
            ]):
                st.session_state[f"pf_{ak}_lbl"] = def_lbl
                st.session_state[f"pf_{ak}_unit"] = def_u
                st.session_state[f"pf_{ak}_min"] = 0.0
                st.session_state[f"pf_{ak}_max"] = 100.0 if def_u == "%" else 16.0
                st.session_state[f"pf_{ak}_alo"] = 20.0 if idx_a == 0 else None
                st.session_state[f"pf_{ak}_ahi"] = 85.0 if idx_a == 0 else None
            for pk, def_l, ahi_d in [("pt100_1", "Temp. Producto / Proceso", 85.0), ("pt100_2", "Temp. Cámara / Retorno", 40.0)]:
                st.session_state[f"pf_{pk}_lbl"] = def_l
                st.session_state[f"pf_{pk}_alo"] = None
                st.session_state[f"pf_{pk}_wlo"] = None
                st.session_state[f"pf_{pk}_whi"] = round(ahi_d - 8.0, 1)
                st.session_state[f"pf_{pk}_ahi"] = ahi_d
            for dk, dl, dt in [
                ("di1", "Alarma Crítica Proceso", "alarm_on"),
                ("di2", "Puerta / Seguridad", "warn_on"),
                ("di3", "Equipo en Marcha", "info"),
                ("di4", "Bomba / Auxiliar", "info"),
            ]:
                st.session_state[f"pf_{dk}_lbl"] = dl
                st.session_state[f"pf_{dk}_type"] = dt
            for mk, mv in [("electrico", True), ("analogico", True), ("tanque", False), ("rtd", True), ("vibracion", True), ("digital", True), ("modbus", False)]:
                st.session_state[f"pf_mod_{mk}"] = mv

        if st.session_state.get("pf_feedback_msg"):
            st.success(st.session_state.pop("pf_feedback_msg"))
        if st.session_state.get("pf_error_msg"):
            st.error(st.session_state.pop("pf_error_msg"))

        # Barra superior
        ptop1, ptop2 = st.columns([2.6, 1.4], vertical_alignment="center")
        ptop1.markdown(f"**🧩 Perfiles de Sensores Configurados:** `{len(perfiles_all)}` perfiles disponibles")
        if ptop2.button("🔄 Restaurar Plantillas Base", use_container_width=True, help="Recupera los perfiles base eliminados sin sobrescribir tus perfiles personalizados"):
            rest = db.restaurar_perfiles_base()
            if rest > 0:
                st.session_state["pf_feedback_msg"] = f"✅ Se restauraron {rest} perfil(es) base."
            else:
                st.session_state["pf_feedback_msg"] = "ℹ️ Todos los perfiles base de fábrica ya están activos."
            st.rerun()

        st.divider()

        edit_p_key = st.session_state.get("edit_perfil_key")
        if edit_p_key and edit_p_key in perfiles_all:
            ep1, ep2 = st.columns([3.4, 1.3], vertical_alignment="center")
            ep1.info(f"✏️ **Editando Perfil:** {perfiles_all[edit_p_key]['icono']} **{perfiles_all[edit_p_key]['nombre']}** (`{edit_p_key}`)")
            if ep2.button("❌ Cancelar Edición", use_container_width=True, key="btn_cancel_edit_pf"):
                st.session_state["pf_reset_form"] = True
                st.rerun()
        else:
            st.markdown("**➕ Crear Nuevo Perfil de Sensores** *(ideal para industria alimentaria, química, HVAC, energía, etc.)*")
            cl1, cl2 = st.columns([2.7, 1.3], vertical_alignment="bottom")
            p_keys_cl = list(perfiles_all.keys())
            plantilla_cl = cl1.selectbox(
                "Basarse en una plantilla existente (opcional)",
                p_keys_cl,
                format_func=lambda k: f"{perfiles_all[k]['icono']} {perfiles_all[k]['nombre']}",
                key="pf_clone_src"
            )
            if cl2.button("📋 Clonar Plantilla", use_container_width=True, key="btn_clone_pf_tpl"):
                st.session_state["pf_load_request"] = {"obj": perfiles_all[plantilla_cl], "edit": False}
                st.rerun()

        # Identidad + Selector de Ícono representativo
        pi1, pi2, pi3 = st.columns([1.8, 1.8, 1.0])
        pf_nombre = pi1.text_input("Nombre del Perfil *", placeholder="Ej. Pasteurizador HTST / Cámara Fría", key="pf_nombre")
        pf_icono_sel = pi2.selectbox(
            "Ícono Representativo",
            iconos_lista,
            format_func=lambda ic: f"{ic}  {iconos_desc.get(ic, '')}",
            key="pf_icono_sel"
        )
        pf_icono_custom = pi3.text_input("Otro Emoji (opc.)", max_chars=4, placeholder="Ej. 🥩", key="pf_icono_custom")
        icono_final = pf_icono_custom.strip() if pf_icono_custom.strip() else pf_icono_sel

        st.markdown(
            f'<div style="background:#f0f9ff; border:1px solid #bae6fd; border-radius:9px; padding:7px 12px; margin-bottom:10px; font-size:13px; color:#0f294a;">'
            f'Vista previa en menús: &nbsp; <b style="font-size:14px;">{html.escape(icono_final)} {html.escape(pf_nombre or "Nuevo Perfil de Sensores")}</b>'
            f'</div>',
            unsafe_allow_html=True
        )

        # Configuración del visor lateral AI1
        pw1, pw2, pw3, pw4 = st.columns([1.2, 1.4, 1.0, 1.0])
        pf_widget_tipo = pw1.selectbox(
            "Estilo Visor AI1",
            ["tank", "pressure"],
            format_func=lambda x: "🛢️ Tanque / Nivel" if x == "tank" else "🎛️ Proceso / Presión",
            key="pf_widget_tipo"
        )
        pf_widget_titulo = pw2.text_input("Título Visor AI1", placeholder="Ej. NIVEL TANQUE", key="pf_widget_titulo")
        pf_tank_low_lbl = pw3.text_input("Etiqueta Límite Bajo", placeholder="Ej. BAJO 20%", key="pf_tank_low_lbl")
        pf_tank_high_lbl = pw4.text_input("Etiqueta Límite Alto", placeholder="Ej. ALTO 85%", key="pf_tank_high_lbl")

        # Expander 1: Canales Analógicos 4–20 mA (AI1–AI4)
        with st.expander("🎛️ Canales Analógicos 4–20 mA (AI1–AI4)", expanded=False):
            st.caption("Define el nombre, unidad, escala y umbrales de alarma opcionales para cada lazo 4–20 mA.")
            for ak in ["ai1", "ai2", "ai3", "ai4"]:
                st.markdown(f"**Canal {ak.upper()}**")
                ac1, ac2, ac3, ac4, ac5, ac6 = st.columns([1.8, 0.85, 0.85, 0.85, 0.95, 0.95])
                ac1.text_input("Nombre", key=f"pf_{ak}_lbl", label_visibility="visible")
                ac2.text_input("Unidad", key=f"pf_{ak}_unit")
                ac3.number_input("Mín (4mA)", step=1.0, key=f"pf_{ak}_min")
                ac4.number_input("Máx (20mA)", step=1.0, key=f"pf_{ak}_max")
                ac5.number_input("Alarma Baja", value=st.session_state.get(f"pf_{ak}_alo"), step=1.0, placeholder="Opcional", key=f"pf_{ak}_alo")
                ac6.number_input("Alarma Alta", value=st.session_state.get(f"pf_{ak}_ahi"), step=1.0, placeholder="Opcional", key=f"pf_{ak}_ahi")

        # Expander 2: Sondas RTD PT100 (con Mínimo y Máximo para HACCP / Alimentos)
        with st.expander("🌡️ Sondas RTD PT100 (PT100-1 y PT100-2 — Umbrales Mín/Máx HACCP)", expanded=True):
            st.caption("Admite alarmas por temperatura baja (ej. pasteurizador < 72 °C) y alta (ej. cámara fría > 4 °C o > -15 °C). Deja vacío un campo para no usarlo.")
            for pk, tag_pt in [("pt100_1", "PT100-1"), ("pt100_2", "PT100-2")]:
                st.markdown(f"**Sonda {tag_pt}**")
                pc1, pc2, pc3, pc4, pc5 = st.columns([1.8, 0.95, 0.95, 0.95, 0.95])
                pc1.text_input("Nombre Sonda", key=f"pf_{pk}_lbl")
                pc2.number_input("Alarma Mín °C", value=st.session_state.get(f"pf_{pk}_alo"), step=1.0, placeholder="Opcional", key=f"pf_{pk}_alo")
                pc3.number_input("Adv. Mín °C", value=st.session_state.get(f"pf_{pk}_wlo"), step=1.0, placeholder="Opcional", key=f"pf_{pk}_wlo")
                pc4.number_input("Adv. Máx °C", value=st.session_state.get(f"pf_{pk}_whi"), step=1.0, placeholder="Opcional", key=f"pf_{pk}_whi")
                pc5.number_input("Alarma Máx °C", value=st.session_state.get(f"pf_{pk}_ahi"), step=1.0, placeholder="Opcional", key=f"pf_{pk}_ahi")

        # Expander 3: Entradas Digitales DI1–DI4
        with st.expander("🔌 Entradas Digitales Optoacopladas (DI1–DI4)", expanded=False):
            for dk in ["di1", "di2", "di3", "di4"]:
                dc1, dc2 = st.columns([1.6, 1.4])
                dc1.text_input(f"Nombre {dk.upper()}", key=f"pf_{dk}_lbl")
                dc2.selectbox(
                    f"Comportamiento {dk.upper()}",
                    di_type_keys,
                    format_func=lambda x: di_type_labels[x],
                    key=f"pf_{dk}_type"
                )

        # Expander 4: RS-485 y Módulos por defecto
        with st.expander("🔗 Bus RS-485 Modbus y Módulos Activos por Defecto", expanded=False):
            rm1, rm2 = st.columns(2)
            rm1.text_input("Nombre del Controlador RS-485", placeholder="Ej. Controlador Dixell / Carel", key="pf_modbus_label")
            rm2.text_input("Parámetros de Bus", placeholder="SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01", key="pf_modbus_meta")
            st.caption("Módulos que se marcarán automáticamente al vincular una baliza con este perfil:")
            pm1, pm2, pm3, pm4 = st.columns(4)
            pm1.checkbox("⚡ Eléctrico 3Φ", key="pf_mod_electrico")
            pm2.checkbox("🎛️ Analógicas 4–20 mA", key="pf_mod_analogico")
            pm3.checkbox("🛢️ Visor Tanque", disabled=not st.session_state.get("pf_mod_analogico", False), key="pf_mod_tanque")
            pm4.checkbox("🌡️ Temp. PT100", key="pf_mod_rtd")
            pm5, pm6, pm7, _ = st.columns(4)
            pm5.checkbox("📳 Vibración", key="pf_mod_vibracion")
            pm6.checkbox("🔌 Digitales DI", key="pf_mod_digital")
            pm7.checkbox("🔗 RS-485 Modbus", key="pf_mod_modbus")

        btn_pf_lbl = "💾 Guardar Cambios del Perfil" if edit_p_key else "➕ Crear Perfil de Sensores"
        if st.button(btn_pf_lbl, type="primary", use_container_width=True, key="btn_save_perfil_cfg"):
            ai_payload = {}
            for ak in ["ai1", "ai2", "ai3", "ai4"]:
                ai_payload[ak] = {
                    "label": st.session_state.get(f"pf_{ak}_lbl", f"Entrada {ak.upper()}"),
                    "unit": st.session_state.get(f"pf_{ak}_unit", "%"),
                    "min": st.session_state.get(f"pf_{ak}_min", 0.0),
                    "max": st.session_state.get(f"pf_{ak}_max", 100.0),
                    "alarm_low": st.session_state.get(f"pf_{ak}_alo"),
                    "alarm_high": st.session_state.get(f"pf_{ak}_ahi"),
                }
            pt_payload = {}
            for pk in ["pt100_1", "pt100_2"]:
                ahi_v = st.session_state.get(f"pf_{pk}_ahi")
                alo_v = st.session_state.get(f"pf_{pk}_alo")
                max_sc = max(50.0, float(ahi_v) * 1.25) if ahi_v is not None else 150.0
                pt_payload[pk] = {
                    "label": st.session_state.get(f"pf_{pk}_lbl", pk.upper()),
                    "alarm_low": alo_v,
                    "warn_low": st.session_state.get(f"pf_{pk}_wlo"),
                    "warn_high": st.session_state.get(f"pf_{pk}_whi"),
                    "alarm_high": ahi_v,
                    "max_scale": max_sc,
                }
            di_payload = {}
            for dk in ["di1", "di2", "di3", "di4"]:
                di_payload[dk] = {
                    "label": st.session_state.get(f"pf_{dk}_lbl", dk.upper()),
                    "type": st.session_state.get(f"pf_{dk}_type", "info"),
                }
            mods_def_payload = {
                "electrico": bool(st.session_state.get("pf_mod_electrico", True)),
                "analogico": bool(st.session_state.get("pf_mod_analogico", False)),
                "tanque": bool(st.session_state.get("pf_mod_tanque", False) and st.session_state.get("pf_mod_analogico", False)),
                "rtd": bool(st.session_state.get("pf_mod_rtd", True)),
                "vibracion": bool(st.session_state.get("pf_mod_vibracion", True)),
                "digital": bool(st.session_state.get("pf_mod_digital", True)),
                "modbus": bool(st.session_state.get("pf_mod_modbus", False)),
            }
            ok_p, msg_p, _ = db.save_perfil_config({
                "nombre": pf_nombre,
                "icono": icono_final,
                "widget_tipo": pf_widget_tipo,
                "widget_titulo": pf_widget_titulo,
                "tank_low_label": pf_tank_low_lbl,
                "tank_high_label": pf_tank_high_lbl,
                "ai": ai_payload,
                "pt100": pt_payload,
                "di": di_payload,
                "modbus_label": st.session_state.get("pf_modbus_label", "Controlador Industrial"),
                "modbus_meta": st.session_state.get("pf_modbus_meta", "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01"),
            }, modulos_default=mods_def_payload, old_perfil_key=edit_p_key)

            if ok_p:
                st.session_state["pf_reset_form"] = True
                st.session_state["pf_feedback_msg"] = f"✅ {msg_p}"
                st.rerun()
            else:
                st.error(msg_p)

        st.divider()
        st.markdown("**📋 Perfiles de Sensores Registrados:**")
        for pk_item, p_obj in perfiles_all.items():
            uso = db.get_uso_perfil(pk_item)
            n_blz, n_eq = len(uso["balizas"]), len(uso["equipos"])
            ai1_lbl = p_obj["ai"]["ai1"]["label"]
            pt1_lbl = p_obj["pt100"]["pt100_1"]["label"]
            del_id = f"perf_{pk_item}"

            c_inf, c_ed, c_cl, c_del = st.columns([4.6, 0.65, 0.65, 0.75], vertical_alignment="center")
            c_inf.markdown(
                f"{p_obj['icono']} **{p_obj['nombre']}** `{pk_item}`  \n"
                f"<span style='font-size:12px; color:#475569;'>AI1: {ai1_lbl} | PT1: {pt1_lbl} | En uso: {n_blz} baliza(s), {n_eq} equipo(s)</span>",
                unsafe_allow_html=True
            )
            if c_ed.button("✏️", key=f"ed_{del_id}", help=f"Editar perfil {p_obj['nombre']}"):
                st.session_state["pf_load_request"] = {"obj": p_obj, "edit": True}
                st.rerun()
            if c_cl.button("📋", key=f"cl_{del_id}", help=f"Clonar perfil {p_obj['nombre']}"):
                st.session_state["pf_load_request"] = {"obj": p_obj, "edit": False}
                st.rerun()

            if pk_item == "motor":
                c_del.caption("🔒 Base")
            else:
                if c_del.button("🗑️", key=f"btn_{del_id}", help=f"Eliminar perfil {p_obj['nombre']}"):
                    st.session_state["confirm_delete"] = del_id
                    st.rerun()

                def _borrar_perfil(target_pk=pk_item):
                    ok_del, msg_del = db.delete_perfil_config(target_pk)
                    if ok_del:
                        st.session_state["pf_feedback_msg"] = f"🗑️ {msg_del}"
                        if st.session_state.get("edit_perfil_key") == target_pk:
                            st.session_state["pf_reset_form"] = True
                    else:
                        st.session_state["pf_error_msg"] = f"⚠️ {msg_del}"

                render_confirmacion_borrado(del_id, f"el perfil '{p_obj['icono']} {p_obj['nombre']}'", _borrar_perfil)

    elif seccion == "🚪 Sala":
        if st.session_state.get("add_sala_area") not in base_areas:
            st.session_state.pop("add_sala_area", None)
        area_sala = st.selectbox("Área a la que pertenece", base_areas, key="add_sala_area")
        sala_name = st.text_input("Nombre de la Sala / Ubicación", placeholder="Ej. Cuarto de Calderas")
        if st.button("Agregar Sala", type="primary", use_container_width=True):
            if not sala_name.strip():
                st.error("Completa el nombre de la sala.")
            elif any(x.strip().lower() == sala_name.strip().lower() for x in cfg["salasPorArea"].get(area_sala, [])):
                st.error("La sala ya existe en esta área.")
            else:
                cfg["salasPorArea"].setdefault(area_sala, []).append(sala_name.strip())
                db.save_config(cfg)
                st.session_state["master_edit_msg"] = f"✅ Sala '{sala_name.strip()}' agregada correctamente."
                st.rerun()

        st.markdown(f"**Salas Registradas en {area_sala}:**")
        for idx_s, s in enumerate(cfg["salasPorArea"].get(area_sala, [])):
            del_id = f"sala_{idx_s}_{area_sala}_{s}"
            edit_key = f"edit_sala_{idx_s}_{area_sala}"
            ca, c_ed, cb = st.columns([5.0, 0.7, 0.7], vertical_alignment="center")
            ca.write(f"• {s}")
            if c_ed.button("✏️", key=f"btn_ed_{edit_key}", help=f"Editar sala '{s}'"):
                st.session_state["edit_master_item"] = None if st.session_state.get("edit_master_item") == edit_key else edit_key
                st.session_state["confirm_delete"] = None
                st.rerun()
            if cb.button("🗑️", key=f"btn_{del_id}", help=f"Eliminar sala '{s}'"):
                st.session_state["confirm_delete"] = del_id
                st.session_state["edit_master_item"] = None
                st.rerun()

            if st.session_state.get("edit_master_item") == edit_key:
                with st.container(border=True):
                    st.caption(f"✏️ Editando sala **{s}** — Se actualizará automáticamente en los equipos, tickets, fallas, plan y balizas de **{area_sala}**.")
                    ed_sala_nom = st.text_input("Nuevo nombre de la Sala *", value=s, key=f"inp_sala_{edit_key}")
                    b_sv, b_cn = st.columns(2)
                    if b_sv.button("💾 Guardar Cambios", type="primary", use_container_width=True, key=f"save_{edit_key}"):
                        ok_s, msg_s = db.rename_sala_cascada(area_sala, s, ed_sala_nom)
                        if ok_s:
                            st.session_state["edit_master_item"] = None
                            st.session_state["master_edit_msg"] = f"✅ {msg_s}"
                            st.rerun()
                        else:
                            st.error(msg_s)
                    if b_cn.button("❌ Cancelar", use_container_width=True, key=f"cancel_{edit_key}"):
                        st.session_state["edit_master_item"] = None
                        st.rerun()

            def _borrar_sala(a=area_sala, target=s):
                cfg["salasPorArea"][a] = [x for x in cfg["salasPorArea"][a] if x != target]
                db.save_config(cfg)

            render_confirmacion_borrado(del_id, f"la sala '{s}'", _borrar_sala)

    elif seccion == "📍 Área":
        area_new = st.text_input("Nombre de la Nueva Área", placeholder="Ej. Servicios Industriales")
        if st.button("Agregar Área", type="primary", use_container_width=True):
            if not area_new.strip():
                st.error("Ingresa el nombre del área.")
            elif any(x.strip().lower() == area_new.strip().lower() for x in cfg["equiposPorArea"].keys()):
                st.error("El área ya existe.")
            else:
                cfg["equiposPorArea"][area_new.strip()] = []
                cfg["salasPorArea"][area_new.strip()] = []
                db.save_config(cfg)
                db.add_area_to_matriz(area_new.strip())
                st.session_state["master_edit_msg"] = f"✅ Área '{area_new.strip()}' agregada correctamente."
                st.rerun()

        st.markdown("**Áreas Registradas:**")
        for idx_a, a in enumerate(base_areas):
            del_id = f"area_{idx_a}_{a}"
            edit_key = f"edit_area_{idx_a}"
            ca, c_ed, cb = st.columns([5.0, 0.7, 0.7], vertical_alignment="center")
            ca.write(f"• {a}")
            if c_ed.button("✏️", key=f"btn_ed_{edit_key}", help=f"Editar área '{a}'"):
                st.session_state["edit_master_item"] = None if st.session_state.get("edit_master_item") == edit_key else edit_key
                st.session_state["confirm_delete"] = None
                st.rerun()
            if cb.button("🗑️", key=f"btn_{del_id}", help=f"Eliminar área '{a}'"):
                st.session_state["confirm_delete"] = del_id
                st.session_state["edit_master_item"] = None
                st.rerun()

            if st.session_state.get("edit_master_item") == edit_key:
                with st.container(border=True):
                    st.caption(f"✏️ Editando área **{a}** — Se renombrará automáticamente en el catálogo, tickets, fallas, plan anual, matriz PMP, metas MTTR y balizas.")
                    ed_area_nom = st.text_input("Nuevo nombre del Área *", value=a, key=f"inp_area_{edit_key}")
                    b_sv, b_cn = st.columns(2)
                    if b_sv.button("💾 Guardar Cambios", type="primary", use_container_width=True, key=f"save_{edit_key}"):
                        ok_a, msg_a = db.rename_area_cascada(a, ed_area_nom)
                        if ok_a:
                            st.session_state["edit_master_item"] = None
                            st.session_state["master_edit_msg"] = f"✅ {msg_a}"
                            st.rerun()
                        else:
                            st.error(msg_a)
                    if b_cn.button("❌ Cancelar", use_container_width=True, key=f"cancel_{edit_key}"):
                        st.session_state["edit_master_item"] = None
                        st.rerun()

            def _borrar_area(target=a):
                cfg["equiposPorArea"].pop(target, None)
                cfg["salasPorArea"].pop(target, None)
                db.save_config(cfg)

            render_confirmacion_borrado(del_id, f"el área '{a}' y todos sus equipos/salas", _borrar_area)

    elif seccion == "🏢 Sedes":
        sedes_l, spa_map = db.get_sedes_config(cfg)
        st.markdown("**🏢 Gestión de Sedes / Plantas (Multi-Sede)**")
        st.caption("Crea tus plantas o sucursales y vincula cada Área a su Sede correspondiente para filtrar y comparar indicadores.")
        sc1, sc2, sc3 = st.columns([1.4, 1.1, 1.3])
        s_nom_new = sc1.text_input("Nombre de la Sede *", placeholder="Ej. Planta Norte / Sucursal Sur", key="add_sede_nom")
        s_ciu_new = sc2.text_input("Ciudad / Zona", placeholder="Ej. Sevilla / Santo Domingo", key="add_sede_ciu")
        s_dir_new = sc3.text_input("Dirección (opc.)", placeholder="Polígono Industrial...", key="add_sede_dir")
        if st.button("➕ Agregar Sede", type="primary", use_container_width=True, key="btn_add_sede_m"):
            ok_sd, msg_sd = db.save_sede_maestra(s_nom_new, s_ciu_new, s_dir_new)
            if ok_sd:
                st.session_state["master_edit_msg"] = f"✅ {msg_sd}"
                st.rerun()
            else:
                st.error(msg_sd)

        st.markdown(f"**Sedes Registradas ({len(sedes_l)}):**")
        for idx_sd, sd_obj in enumerate(sedes_l):
            cs1, cs2 = st.columns([4.8, 0.8], vertical_alignment="center")
            ciu_t = f" — _{sd_obj['ciudad']}_" if sd_obj.get("ciudad") else ""
            n_ar_sd = sum(1 for a_k, s_v in spa_map.items() if s_v == sd_obj["nombre"])
            cs1.markdown(f"• 🏢 **{sd_obj['nombre']}**{ciu_t} (`{n_ar_sd}` área(s))")
            if len(sedes_l) > 1:
                if cs2.button("🗑️", key=f"del_sede_{idx_sd}", help=f"Eliminar sede {sd_obj['nombre']}"):
                    ok_ds, msg_ds = db.delete_sede_maestra(sd_obj["nombre"])
                    if ok_ds:
                        st.session_state["master_edit_msg"] = f"🗑️ {msg_ds}"
                        st.rerun()
                    else:
                        st.error(msg_ds)
            else:
                cs2.caption("🔒 Base")

        st.divider()
        st.markdown("**🔗 Asignar cada Área a su Sede:**")
        sedes_noms = [s["nombre"] for s in sedes_l]
        for idx_as, area_k in enumerate(base_areas):
            ac1, ac2, ac3 = st.columns([1.8, 1.5, 0.8], vertical_alignment="center")
            ac1.markdown(f"📍 **{area_k}**")
            cur_sd = spa_map.get(area_k, sedes_noms[0])
            idx_cur_sd = sedes_noms.index(cur_sd) if cur_sd in sedes_noms else 0
            sel_sd_a = ac2.selectbox("Sede", sedes_noms, index=idx_cur_sd, label_visibility="collapsed", key=f"map_area_sede_{idx_as}")
            if ac3.button("💾", key=f"save_area_sede_{idx_as}", help="Guardar asignación"):
                ok_as, msg_as = db.asignar_sede_a_area(area_k, sel_sd_a)
                if ok_as:
                    st.session_state["master_edit_msg"] = f"✅ {msg_as}"
                    st.rerun()

    elif seccion == "🏢 Departamento":
        dept_new = st.text_input("Nombre del Departamento", placeholder="Ej. Logística Inversa")
        if st.button("Agregar Departamento", type="primary", use_container_width=True):
            if not dept_new.strip():
                st.error("Ingresa el nombre del departamento.")
            elif any(x.strip().lower() == dept_new.strip().lower() for x in cfg["departamentos"]):
                st.error("El departamento ya existe.")
            else:
                cfg["departamentos"].append(dept_new.strip())
                db.save_config(cfg)
                st.session_state["master_edit_msg"] = f"✅ Departamento '{dept_new.strip()}' agregado correctamente."
                st.rerun()

        st.markdown("**Departamentos Registrados:**")
        for idx_d, d in enumerate(cfg["departamentos"]):
            del_id = f"dept_{idx_d}_{d}"
            edit_key = f"edit_dept_{idx_d}"
            ca, c_ed, cb = st.columns([5.0, 0.7, 0.7], vertical_alignment="center")
            ca.write(f"• {d}")
            if c_ed.button("✏️", key=f"btn_ed_{edit_key}", help=f"Editar departamento '{d}'"):
                st.session_state["edit_master_item"] = None if st.session_state.get("edit_master_item") == edit_key else edit_key
                st.session_state["confirm_delete"] = None
                st.rerun()
            if cb.button("🗑️", key=f"btn_{del_id}", help=f"Eliminar departamento '{d}'"):
                st.session_state["confirm_delete"] = del_id
                st.session_state["edit_master_item"] = None
                st.rerun()

            if st.session_state.get("edit_master_item") == edit_key:
                with st.container(border=True):
                    st.caption(f"✏️ Editando departamento **{d}** — Se actualizará automáticamente en usuarios, historial de accesos y tickets registrados.")
                    ed_dept_nom = st.text_input("Nuevo nombre del Departamento *", value=d, key=f"inp_dept_{edit_key}")
                    b_sv, b_cn = st.columns(2)
                    if b_sv.button("💾 Guardar Cambios", type="primary", use_container_width=True, key=f"save_{edit_key}"):
                        ok_d, msg_d = db.rename_departamento_cascada(d, ed_dept_nom)
                        if ok_d:
                            cur_u = st.session_state.get("current_user")
                            if cur_u and cur_u.get("departamento") == d:
                                cur_u["departamento"] = ed_dept_nom.strip()
                            st.session_state["edit_master_item"] = None
                            st.session_state["master_edit_msg"] = f"✅ {msg_d}"
                            st.rerun()
                        else:
                            st.error(msg_d)
                    if b_cn.button("❌ Cancelar", use_container_width=True, key=f"cancel_{edit_key}"):
                        st.session_state["edit_master_item"] = None
                        st.rerun()

            def _borrar_dept(target=d):
                cfg["departamentos"] = [x for x in cfg["departamentos"] if x != target]
                db.save_config(cfg)

            render_confirmacion_borrado(del_id, f"el departamento '{d}'", _borrar_dept)

    elif seccion == "👷 Técnicos":
        # Limpiar campos del formulario ANTES de dibujar widgets si se acaba de agregar un técnico
        if st.session_state.pop("reset_add_tec_form", False):
            st.session_state["add_tec_nom"] = ""
            st.session_state["add_tec_cod"] = ""
            st.session_state["add_tec_usr"] = ""
            st.session_state["add_tec_rfid"] = ""
            st.session_state["add_tec_esp_custom"] = ""

        st.markdown("**👷 Equipo Técnico de Mantenimiento (Ficha, Código de Empleado y Ausencias)**")
        st.caption(
            "Registra aquí cada técnico con su **Código de Empleado** y vincula su **Usuario del Portal** para que "
            "firme inspecciones automáticamente usando su mismo **PIN de inicio de sesión** (sin crear claves duplicadas)."
        )
        users_portal_t = db.get_all_users()
        usr_opts_t = [""] + [u["username"] for u in users_portal_t]
        usr_lbls_t = {"": "Sin usuario vinculado"}
        for u_pt in users_portal_t:
            usr_lbls_t[u_pt["username"]] = f"@{u_pt['username']} ({u_pt['name']})"

        esp_opts_t = list(db.ESPECIALIDADES_TECNICOS) + ["➕ Otra especialidad..."]
        turnos_opts_t = list(db.TURNOS_TECNICOS)

        tc_c1, tc_c2, tc_c3 = st.columns([1.45, 1.3, 1.25])
        new_t_nom = tc_c1.text_input("Nombre del Técnico *", placeholder="Ej. Luis Felipe Montas", key="add_tec_nom")
        new_t_esp_sel = tc_c2.selectbox("Especialidad *", esp_opts_t, key="add_tec_esp")
        new_t_tur = tc_c3.selectbox(
            "Turno",
            turnos_opts_t,
            help="Usa 'L–V + Fin de Semana (Bajo programación)' para técnicos que cubren días de semana y fines de semana cuando hay trabajos programados.",
            key="add_tec_tur",
        )

        if new_t_esp_sel == "➕ Otra especialidad...":
            new_t_esp = st.text_input(
                "Especifica la especialidad *",
                placeholder="Ej. Hidráulica, Neumática, Pintura Industrial, Electrónica...",
                key="add_tec_esp_custom",
            ).strip()
        else:
            new_t_esp = new_t_esp_sel

        tc_f1, tc_f2, tc_f3 = st.columns([1.05, 1.45, 1.15])
        new_t_cod = tc_f1.text_input(
            "Código de Empleado *",
            placeholder="Ej. EMP-014",
            help="Aparecerá automáticamente en la Firma Digital de inspecciones y registros del portal.",
            key="add_tec_cod",
        )
        new_t_usr = tc_f2.selectbox(
            "Usuario Vinculado (mismo PIN)",
            usr_opts_t,
            format_func=lambda k: usr_lbls_t.get(k, k),
            help="Vincula la cuenta con la que el técnico inicia sesión en el portal para validar su firma digital y fichaje con PIN.",
            key="add_tec_usr",
        )
        new_t_rfid = tc_f3.text_input(
            "💳 Llavero / Tarjeta RFID",
            placeholder="Opcional (pasa llavero USB)",
            help="Código UID del llavero/tarjeta RFID (13.56 MHz o 125 kHz) para fichaje en taller.",
            key="add_tec_rfid",
        )

        if st.button("➕ Agregar Técnico al Equipo", type="primary", use_container_width=True, key="btn_add_tec_planta"):
            if not (new_t_nom or "").strip():
                st.error("Ingresa el nombre del técnico.")
            elif not (new_t_esp or "").strip():
                st.error("Especifica la especialidad del técnico.")
            elif not (new_t_cod or "").strip():
                st.error("Ingresa el Código de Empleado para identificar de forma única al técnico.")
            else:
                ok_t, msg_t = db.save_tecnico_planta(
                    new_t_nom,
                    new_t_esp,
                    new_t_tur,
                    activo=1,
                    codigo_empleado=new_t_cod,
                    usuario_vinculado=new_t_usr,
                    codigo_rfid=new_t_rfid,
                )
                if ok_t:
                    st.session_state["reset_add_tec_form"] = True
                    st.session_state["master_edit_msg"] = f"✅ {msg_t}"
                    st.rerun()
                else:
                    st.error(f"⚠️ {msg_t}")

        st.divider()
        tecs_all = db.get_tecnicos_planta(solo_activos=False)
        if not tecs_all:
            st.info("No hay técnicos registrados todavía.")
        else:
            for t_obj in tecs_all:
                tid = t_obj["id"]
                est_lbl = "🟢 Activo" if t_obj["activo"] else "⚪ Inactivo"
                cod_t_cur = (t_obj.get("codigo_empleado") or "").strip()
                usr_t_cur = (t_obj.get("usuario_vinculado") or "").strip()
                cod_tag = f" ({cod_t_cur})" if cod_t_cur else " (Sin Cód. Emp.)"
                usr_tag = f" • 🔗 @{usr_t_cur}" if usr_t_cur else " • ⚠️ Sin usuario vinculado"
                aus_list = t_obj.get("ausencias") or []
                aus_tag = f" • 🏖️ {len(aus_list)} ausencia(s)" if aus_list else ""
                with st.expander(f"👷 {t_obj['nombre']}{cod_tag} — {t_obj['especialidad']} ({est_lbl}{usr_tag}{aus_tag})", expanded=False):
                    te1, te2, te3, te4 = st.columns([1.35, 1.2, 1.15, 0.65])
                    ed_tn = te1.text_input("Nombre", value=t_obj["nombre"], key=f"ed_t_nom_{tid}")
                    esp_opts_ed = list(db.ESPECIALIDADES_TECNICOS)
                    if t_obj["especialidad"] and t_obj["especialidad"] not in esp_opts_ed:
                        esp_opts_ed.append(t_obj["especialidad"])
                    esp_opts_ed.append("➕ Otra especialidad...")
                    idx_esp = esp_opts_ed.index(t_obj["especialidad"]) if t_obj["especialidad"] in esp_opts_ed else 0
                    ed_te_sel = te2.selectbox("Especialidad", esp_opts_ed, index=idx_esp, key=f"ed_t_esp_{tid}")
                    tur_opts_ed = list(turnos_opts_t)
                    if t_obj["turno"] and t_obj["turno"] not in tur_opts_ed:
                        tur_opts_ed.append(t_obj["turno"])
                    ed_tur = te3.selectbox("Turno", tur_opts_ed, index=tur_opts_ed.index(t_obj["turno"]) if t_obj["turno"] in tur_opts_ed else 0, key=f"ed_t_tur_{tid}")
                    ed_ta = te4.checkbox("Activo", value=bool(t_obj["activo"]), key=f"ed_t_act_{tid}")

                    if ed_te_sel == "➕ Otra especialidad...":
                        ed_te = st.text_input(
                            "Especifica la nueva especialidad *",
                            placeholder="Ej. Hidráulica, Pintura Industrial...",
                            key=f"ed_t_esp_custom_{tid}",
                        ).strip()
                    else:
                        ed_te = ed_te_sel

                    rfid_t_cur = (t_obj.get("codigo_rfid") or "").strip()
                    tf1, tf2, tf3 = st.columns([1.0, 1.45, 1.15])
                    ed_cod = tf1.text_input("Código de Empleado", value=cod_t_cur, placeholder="Ej. EMP-014", key=f"ed_t_cod_{tid}")
                    usr_opts_ed = list(usr_opts_t)
                    if usr_t_cur and usr_t_cur not in usr_opts_ed:
                        usr_opts_ed.append(usr_t_cur)
                        usr_lbls_t[usr_t_cur] = f"@{usr_t_cur}"
                    ed_usr = tf2.selectbox(
                        "Usuario Vinculado (mismo PIN)",
                        usr_opts_ed,
                        index=usr_opts_ed.index(usr_t_cur) if usr_t_cur in usr_opts_ed else 0,
                        format_func=lambda k: usr_lbls_t.get(k, k),
                        key=f"ed_t_usr_{tid}",
                    )
                    ed_rfid = tf3.text_input("💳 Llavero / Tarjeta RFID", value=rfid_t_cur, placeholder="UID RFID USB", key=f"ed_t_rfid_{tid}")

                    tb1, tb2 = st.columns([1.4, 0.8])
                    if tb1.button("💾 Guardar Cambios", type="primary", use_container_width=True, key=f"sv_t_{tid}"):
                        if not (ed_te or "").strip():
                            st.error("Especifica la especialidad del técnico.")
                        else:
                            ok_ut, msg_ut = db.save_tecnico_planta(
                                ed_tn,
                                ed_te,
                                ed_tur,
                                1 if ed_ta else 0,
                                aus_list,
                                tecnico_id=tid,
                                codigo_empleado=ed_cod,
                                usuario_vinculado=ed_usr,
                                codigo_rfid=ed_rfid,
                            )
                            if ok_ut:
                                st.session_state["master_edit_msg"] = f"✅ {msg_ut}"
                                st.rerun()
                            else:
                                st.error(f"⚠️ {msg_ut}")
                    if tb2.button("🗑️ Eliminar", use_container_width=True, key=f"del_t_{tid}"):
                        db.delete_tecnico_planta(tid)
                        st.session_state["master_edit_msg"] = f"🗑️ Técnico '{t_obj['nombre']}' eliminado."
                        st.rerun()

                    st.markdown("**🏖️ Vacaciones / Ausencias Programadas:**")
                    if aus_list:
                        for idx_au, au in enumerate(aus_list):
                            ac1, ac2 = st.columns([4.2, 0.8], vertical_alignment="center")
                            ac1.caption(f"• Del **{au.get('desde','')}** al **{au.get('hasta','')}** — {au.get('motivo','Ausencia')}")
                            if ac2.button("✖️", key=f"del_aus_{tid}_{idx_au}", help="Quitar ausencia"):
                                db.delete_ausencia_tecnico(tid, idx_au)
                                st.rerun()
                    else:
                        st.caption("Sin ausencias registradas.")

                    au1, au2, au3, au4 = st.columns([1.0, 1.0, 1.45, 0.85], vertical_alignment="bottom")
                    f_au1 = au1.date_input("Desde", value=date.today(), key=f"au_d1_{tid}")
                    f_au2 = au2.date_input("Hasta", value=date.today(), key=f"au_d2_{tid}")
                    mot_au_sel = au3.selectbox("Motivo", db.MOTIVOS_AUSENCIA, key=f"au_mot_sel_{tid}")
                    if mot_au_sel == "Otro (especificar)":
                        mot_au_final = st.text_input(
                            "Especifica el motivo de ausencia",
                            placeholder="Ej. Asunto judicial, paternidad, mudanza...",
                            key=f"au_mot_otro_{tid}",
                        ).strip() or "Otro"
                    else:
                        mot_au_final = mot_au_sel
                    if au4.button("➕ Añadir", use_container_width=True, key=f"btn_add_aus_{tid}"):
                        db.add_ausencia_tecnico(tid, f_au1.strftime("%Y-%m-%d"), f_au2.strftime("%Y-%m-%d"), mot_au_final)
                        st.rerun()

    elif seccion == "🖼️ Logo":
        st.markdown("**Personalizar Logo del Portal**")
        archivo_logo = st.file_uploader(
            "Sube tu logo (PNG, JPG o WEBP — recomendado fondo transparente)",
            type=["png", "jpg", "jpeg", "webp"]
        )
        tamano_logo = st.slider(
            "Altura del logo en menú lateral (px)",
            min_value=40, max_value=110,
            value=min(110, max(40, int(cfg.get("logo_height", 74))))
        )
        margen_izq = cfg.get("logo_margin_left", 0)
        st.caption("ℹ️ El logo se muestra centrado automáticamente encima de **Navegación** en el menú lateral izquierdo.")

        c_l1, c_l2 = st.columns(2)
        if c_l1.button("💾 Guardar Logo", type="primary", use_container_width=True):
            if archivo_logo is not None:
                b64 = base64.b64encode(archivo_logo.read()).decode("utf-8")
                mime = archivo_logo.type or "image/png"
                cfg["logo_data"] = f"data:{mime};base64,{b64}"
            cfg["logo_height"] = tamano_logo
            cfg["logo_margin_left"] = margen_izq
            db.save_config(cfg)
            st.success("Logo actualizado correctamente.")
            st.rerun()

        if c_l2.button("🗑️ Quitar Logo (Volver al título)", use_container_width=True):
            cfg.pop("logo_data", None)
            db.save_config(cfg)
            st.success("Se restauró el título por defecto.")
            st.rerun()


def _ensure_mod_draft(cfg=None):
    """Garantiza que st.session_state['mod_draft'] exista con los 4 perfiles base completos."""
    draft = st.session_state.get("mod_draft")
    if not isinstance(draft, dict):
        perm_cur = get_permisos_portal(cfg)
        draft = {
            "modo_bloqueo": perm_cur["modo_bloqueo"],
            "ocultar_iot_en_maestros": bool(perm_cur["ocultar_iot_en_maestros"]),
            "habilitar_ec_air": bool(perm_cur["habilitar_ec_air"]),
            "habilitar_ec_hydro": bool(perm_cur["habilitar_ec_hydro"]),
            "habilitar_ec_dose": bool(perm_cur["habilitar_ec_dose"]),
            "habilitar_ec_diff": bool(perm_cur["habilitar_ec_diff"]),
            "habilitar_control_sede": bool(perm_cur["habilitar_control_sede"]),
            "permitir_exportaciones": {
                k: bool(perm_cur["permitir_exportaciones"].get(k, k != "otros"))
                for k in PERFILES_ACCESO_KEYS
            },
            "tabs": {
                sec_n: {
                    k: (False if sec_n == "🔊 Alertas por Voz" else bool(perm_cur["tabs"][sec_n].get(k, True)))
                    for k in PERFILES_ACCESO_KEYS
                }
                for sec_n in SECCIONES_MENU
            },
            "widgets": {
                wk: {
                    k: bool(perm_cur["widgets"][wk].get(k, False if (wk in EXPORT_WIDGET_KEYS and k == "otros") else True))
                    for k in PERFILES_ACCESO_KEYS
                }
                for _, items_w in WIDGETS_POR_PESTANA
                for wk, _ in items_w
            },
        }
        st.session_state["mod_draft"] = draft

    draft.setdefault("modo_bloqueo", "ocultar")
    draft.setdefault("ocultar_iot_en_maestros", True)
    draft.setdefault("habilitar_ec_air", True)
    draft.setdefault("habilitar_ec_hydro", True)
    draft.setdefault("habilitar_ec_dose", True)
    draft.setdefault("habilitar_ec_diff", True)
    draft.setdefault("habilitar_control_sede", False)
    if not isinstance(draft.get("permitir_exportaciones"), dict):
        draft["permitir_exportaciones"] = {k: (k != "otros") for k in PERFILES_ACCESO_KEYS}
    else:
        for k in PERFILES_ACCESO_KEYS:
            draft["permitir_exportaciones"].setdefault(k, k != "otros")
    if not isinstance(draft.get("tabs"), dict):
        draft["tabs"] = {}
    if not isinstance(draft.get("widgets"), dict):
        draft["widgets"] = {}
    for sec_n in SECCIONES_MENU:
        cur_t = draft["tabs"].setdefault(sec_n, {})
        for k in PERFILES_ACCESO_KEYS:
            if sec_n == "🔊 Alertas por Voz":
                cur_t[k] = False
            else:
                cur_t.setdefault(k, True)
    for _, items_w in WIDGETS_POR_PESTANA:
        for wk, _ in items_w:
            cur_w = draft["widgets"].setdefault(wk, {})
            for k in PERFILES_ACCESO_KEYS:
                cur_w.setdefault(k, False if (wk in EXPORT_WIDGET_KEYS and k == "otros") else True)
    return draft


def _cb_mod_field(field_name, wkey):
    if wkey not in st.session_state:
        return
    if not st.session_state.get("modal_accesos_abierto", False) and "mod_draft" not in st.session_state:
        return
    draft = _ensure_mod_draft()
    val = st.session_state.get(wkey)
    if field_name == "modo_bloqueo":
        if val in ("ocultar", "bloquear"):
            draft["modo_bloqueo"] = val
    else:
        draft[field_name] = bool(val)
    st.session_state["admin_modal_open_sec"] = "modulos"


def _cb_mod_tab(sec_key, grp_key, wkey):
    if wkey not in st.session_state:
        return
    if not st.session_state.get("modal_accesos_abierto", False) and "mod_draft" not in st.session_state:
        return
    if sec_key == "🔊 Alertas por Voz":
        return
    draft = _ensure_mod_draft()
    draft["tabs"].setdefault(sec_key, {k: True for k in PERFILES_ACCESO_KEYS})
    draft["tabs"][sec_key][grp_key] = bool(st.session_state.get(wkey, True))
    st.session_state["admin_modal_open_sec"] = "modulos"


def _cb_mod_exp_glb(grp_key, wkey):
    if wkey not in st.session_state:
        return
    if not st.session_state.get("modal_accesos_abierto", False) and "mod_draft" not in st.session_state:
        return
    draft = _ensure_mod_draft()
    val_e = bool(st.session_state.get(wkey, True))
    draft["permitir_exportaciones"][grp_key] = val_e
    if not val_e:
        for ek in EXPORT_WIDGET_KEYS:
            draft["widgets"].setdefault(ek, {k: (k != "otros") for k in PERFILES_ACCESO_KEYS})
            draft["widgets"][ek][grp_key] = False
    st.session_state["mod_draft_rev"] = int(st.session_state.get("mod_draft_rev", 0)) + 1
    st.session_state["admin_modal_open_sec"] = "modulos"


def _cb_mod_widget(wk_key, grp_key, wkey):
    if wkey not in st.session_state:
        return
    if not st.session_state.get("modal_accesos_abierto", False) and "mod_draft" not in st.session_state:
        return
    draft = _ensure_mod_draft()
    draft["widgets"].setdefault(wk_key, {k: (False if (wk_key in EXPORT_WIDGET_KEYS and k == "otros") else True) for k in PERFILES_ACCESO_KEYS})
    draft["widgets"][wk_key][grp_key] = bool(st.session_state.get(wkey, False))
    st.session_state["admin_modal_open_sec"] = "modulos"


def _cb_mod_fine_sel(wkey):
    if wkey not in st.session_state:
        return
    try:
        st.session_state["mod_fine_tab_idx"] = int(st.session_state.get(wkey, 0))
    except Exception:
        st.session_state["mod_fine_tab_idx"] = 0
    st.session_state["admin_modal_open_sec"] = "modulos"


def _ensure_user_ov_draft(u_obj, permisos_cur):
    """Inicializa o retorna el borrador de permisos personalizados para un usuario específico."""
    uname_l = str(u_obj["username"]).strip().lower()
    st_key = f"uov_draft_{uname_l}"
    draft = st.session_state.get(st_key)
    if not isinstance(draft, dict):
        ov_exist = (permisos_cur.get("usuarios_override") or {}).get(uname_l)
        role_u = get_user_role(u_obj)
        base_grp = "admin_interno" if role_u == "admin_interno" else get_grupo_departamento(u_obj)
        if isinstance(ov_exist, dict) and ov_exist.get("modo") == "custom":
            draft = {
                "modo": "custom",
                "permitir_exportaciones": bool(ov_exist.get("permitir_exportaciones", False)),
                "tabs": {s: (False if s == "🔊 Alertas por Voz" else bool(ov_exist["tabs"].get(s, False))) for s in SECCIONES_MENU},
                "widgets": {wk: bool(ov_exist["widgets"].get(wk, True)) for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw},
            }
        else:
            modo_ini = "gerencial" if (isinstance(ov_exist, dict) and ov_exist.get("modo") == "gerencial") else "auto"
            src_grp = "gerencial" if modo_ini == "gerencial" else base_grp
            draft = {
                "modo": modo_ini,
                "permitir_exportaciones": bool(permisos_cur["permitir_exportaciones"].get(src_grp, src_grp != "otros")),
                "tabs": {s: (False if s == "🔊 Alertas por Voz" else bool(permisos_cur["tabs"][s].get(src_grp, True))) for s in SECCIONES_MENU},
                "widgets": {wk: bool(permisos_cur["widgets"][wk].get(src_grp, True)) for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw},
            }
        st.session_state[st_key] = draft
    return draft


def _cb_uov_field(uname_l, field_name, wkey):
    if wkey not in st.session_state:
        return
    st_key = f"uov_draft_{uname_l}"
    draft = st.session_state.get(st_key)
    if not isinstance(draft, dict):
        return
    if field_name == "modo":
        draft["modo"] = str(st.session_state.get(wkey, "auto"))
    elif field_name == "permitir_exportaciones":
        val_e = bool(st.session_state.get(wkey, False))
        draft["permitir_exportaciones"] = val_e
        if not val_e:
            for ek in EXPORT_WIDGET_KEYS:
                draft["widgets"][ek] = False
        st.session_state[f"uov_rev_{uname_l}"] = int(st.session_state.get(f"uov_rev_{uname_l}", 0)) + 1
    st.session_state["admin_modal_open_sec"] = "usuarios"


def _cb_uov_tab(uname_l, sec_key, wkey):
    if wkey not in st.session_state or sec_key == "🔊 Alertas por Voz":
        return
    draft = st.session_state.get(f"uov_draft_{uname_l}")
    if isinstance(draft, dict):
        draft["tabs"][sec_key] = bool(st.session_state.get(wkey, False))
    st.session_state["admin_modal_open_sec"] = "usuarios"


def _cb_uov_widget(uname_l, wk_key, wkey):
    if wkey not in st.session_state:
        return
    draft = st.session_state.get(f"uov_draft_{uname_l}")
    if isinstance(draft, dict):
        draft["widgets"][wk_key] = bool(st.session_state.get(wkey, False))
    st.session_state["admin_modal_open_sec"] = "usuarios"


def _cerrar_modal_accesos():
    st.session_state["modal_accesos_abierto"] = False
    st.session_state.pop("admin_confirm_limpiar_txt", None)
    st.session_state.pop("admin_modal_open_sec", None)
    st.session_state.pop("edit_user_cod_target", None)
    st.session_state.pop("edit_user_perm_target", None)
    st.session_state.pop("edit_admin_pwd_open", None)
    st.session_state.pop("show_users_passwords", None)
    for k_mod in list(st.session_state.keys()):
        if k_mod.startswith(("mod_tab_", "mod_w_", "mod_cfg_", "mod_exp_", "mod_fine_", "mod_draft", "new_ai_", "uov_")):
            st.session_state.pop(k_mod, None)


@st.dialog("🛡️ Administración, Módulos y Usuarios", width="large", on_dismiss=_cerrar_modal_accesos)
def modal_historial_accesos():
    cur_u = st.session_state.get("current_user") or {}
    cur_role = get_user_role(cur_u)
    es_superadmin = (cur_role == "superadmin")

    # Resetear campos ANTES de dibujar widgets si se acaba de ejecutar limpieza o alta de admin interno
    if st.session_state.pop("admin_reset_confirm_limpiar", False):
        st.session_state["admin_confirm_limpiar_txt"] = ""
    if st.session_state.pop("admin_reset_new_ai", False):
        for k_ai in ("new_ai_nombre", "new_ai_user", "new_ai_pass", "new_ai_depto", "new_ai_cod_emp"):
            st.session_state.pop(k_ai, None)

    purge_msg = st.session_state.pop("admin_purge_msg", None)
    if purge_msg:
        st.success(purge_msg)
    cleanup_msg = st.session_state.pop("admin_cleanup_msg", None)
    if cleanup_msg:
        st.success(cleanup_msg)
    ai_msg = st.session_state.pop("admin_ai_msg", None)
    if ai_msg:
        st.success(ai_msg)
    ai_err = st.session_state.pop("admin_ai_err", None)
    if ai_err:
        st.error(ai_err)

    if not es_superadmin:
        st.info(
            "👔 **Sesión de Administrador Interno (Planta):** puedes gestionar el código de invitación, "
            "usuarios estándar y consultar el historial de accesos. El control de módulos/gráficos, limpieza de datos "
            "de prueba, balizas, perfiles y logo corresponden al Administrador Principal."
        )

    cfg = db.get_config()
    departamentos_cfg = cfg.get("departamentos", db.DEFAULT_DEPARTAMENTOS)

    st.markdown("**🔑 Código de Invitación para Nuevos Usuarios**")
    c_cod1, c_cod2 = st.columns([2, 1], vertical_alignment="bottom")
    nuevo_codigo = c_cod1.text_input(
        "Código vigente",
        value=cfg.get("codigo_invitacion", "PLANTA2026"),
        key="input_codigo_inv"
    )
    if c_cod2.button("💾 Actualizar", type="primary", use_container_width=True):
        if nuevo_codigo.strip():
            cfg["codigo_invitacion"] = nuevo_codigo.strip()
            db.save_config(cfg)
            st.success(f"Código actualizado a: {nuevo_codigo.strip()}")
        else:
            st.warning("El código no puede estar vacío.")

    # =========================================================================
    # SECCIONES EXCLUSIVAS DEL ADMINISTRADOR PRINCIPAL (SUPERADMIN)
    # =========================================================================
    if es_superadmin:
        st.divider()

        # --- 0. CONTROL DE DURACIÓN DE SESIÓN, PANTALLA DE INICIO Y MODO TALLER ---
        ses_cfg_cur = db.get_sesion_config(cfg)
        ses_msg = st.session_state.pop("admin_sesion_msg", None)
        ses_err = st.session_state.pop("admin_sesion_err", None)
        if ses_msg:
            st.success(ses_msg)
        if ses_err:
            st.error(ses_err)

        def _fmt_min_ses(m):
            if m == 0:
                return "♾️ Nunca cerrar sesión"
            if m < 60:
                return f"{m} minutos"
            hrs = m // 60
            return f"{hrs} hora" if hrs == 1 else f"{hrs} horas ({m} min)"

        t_glob_lbl = _fmt_min_ses(ses_cfg_cur["timeout_min"])
        acc_glob_lbl = "🏠 Pantalla de Inicio" if ses_cfg_cur["accion_expiracion"] == "inicio" else "🔒 Cerrar sesión"
        n_exc_ses = len(ses_cfg_cur["excepciones_usuario"])

        if ses_msg or ses_err:
            st.session_state["admin_modal_open_sec"] = "sesiones"
        with st.expander(
            "⏱️ Control de Sesiones, Modo Pantalla Taller y Estación de Fichaje",
            expanded=(st.session_state.get("admin_modal_open_sec") == "sesiones")
        ):
            st.caption(f"📌 **Estado actual:** Global `{t_glob_lbl}` → `{acc_glob_lbl}` • `{n_exc_ses}` regla(s) por usuario")
            st.caption(
                "Define cuánto tiempo permanece activa una sesión por inactividad y qué ocurre al agotarse el tiempo: "
                "**cerrar sesión (Login)** o **mantener la sesión abierta y volver automáticamente a la Pantalla de Inicio** "
                "(ideal para la pantalla compartida del taller de mantenimiento)."
            )

            opciones_timeout = [5, 10, 15, 30, 60, 120, 240, 480, 0]
            if ses_cfg_cur["timeout_min"] not in opciones_timeout:
                opciones_timeout.append(ses_cfg_cur["timeout_min"])
            opciones_retorno = [0, 2, 3, 5, 10, 15, 30]
            if ses_cfg_cur["retorno_inicio_min"] not in opciones_retorno:
                opciones_retorno.append(ses_cfg_cur["retorno_inicio_min"])

            sg1, sg2 = st.columns(2)
            g_timeout_sel = sg1.selectbox(
                "Duración de sesión por inactividad (Global)",
                opciones_timeout,
                index=opciones_timeout.index(ses_cfg_cur["timeout_min"]),
                format_func=_fmt_min_ses,
                key="ses_glob_timeout"
            )
            g_accion_sel = sg2.selectbox(
                "Al agotarse el tiempo (Global)",
                ["logout", "inicio"],
                index=0 if ses_cfg_cur["accion_expiracion"] == "logout" else 1,
                format_func=lambda x: "🔒 Cerrar sesión (volver al Login)" if x == "logout" else "🏠 Volver a Pantalla de Inicio (Mantener sesión abierta)",
                key="ses_glob_accion"
            )
            g_retorno_sel = st.selectbox(
                "Si está en 'Volver a Pantalla de Inicio': regresar automáticamente tras inactividad en otras pestañas",
                opciones_retorno,
                index=opciones_retorno.index(ses_cfg_cur["retorno_inicio_min"]),
                format_func=lambda m: "Desactivado" if m == 0 else f"A los {m} minuto(s) sin tocar la pantalla",
                disabled=(g_accion_sel != "inicio"),
                key="ses_glob_retorno"
            )

            if st.button("💾 Guardar Política Global de Sesión", type="primary", use_container_width=True, key="btn_save_ses_global"):
                nuevo_ses = dict(ses_cfg_cur)
                nuevo_ses["timeout_min"] = int(g_timeout_sel)
                nuevo_ses["accion_expiracion"] = g_accion_sel
                nuevo_ses["retorno_inicio_min"] = int(g_retorno_sel)
                _, m_sg = db.save_sesion_config(nuevo_ses)
                st.session_state["admin_sesion_msg"] = f"✅ {m_sg}"
                st.rerun()

            st.markdown("---")
            st.markdown("**🏭 Reglas Personalizadas por Usuario (ej. Cuenta del Taller `Mantenimiento`)**")
            st.caption(
                "Asigna una regla especial a usuarios específicos (como la pantalla fija del taller) sin afectar al resto del personal."
            )

            users_ses_list = db.get_all_users()
            u_opts_ses = [u["username"] for u in users_ses_list]
            u_lbls_ses = {
                u["username"]: f"@{u['username']} — {u['name']} ({'Acceso Global' if u.get('role') == 'superadmin' else u['departamento']})"
                for u in users_ses_list
            }
            for k_ex, v_ex in ses_cfg_cur["excepciones_usuario"].items():
                if v_ex["username"] not in u_opts_ses:
                    u_opts_ses.append(v_ex["username"])
                    u_lbls_ses[v_ex["username"]] = f"@{v_ex['username']} (pendiente de crear)"
            u_opts_ses.append("__CUSTOM__")
            u_lbls_ses["__CUSTOM__"] = "➕ Escribir nombre de usuario (si aún no lo has creado)..."

            # Preseleccionar Mantenimiento o Taller si existe
            def_idx_u = 0
            for idx_u_s, u_cand in enumerate(u_opts_ses):
                if u_cand.lower() in ("mantenimiento", "taller"):
                    def_idx_u = idx_u_s
                    break

            su1, su2 = st.columns([1.4, 1.2])
            sel_u_exc = su1.selectbox(
                "Usuario a configurar",
                u_opts_ses,
                index=def_idx_u,
                format_func=lambda k: u_lbls_ses.get(k, k),
                key="ses_exc_user_sel"
            )
            if sel_u_exc == "__CUSTOM__":
                target_u_exc = su2.text_input(
                    "Nombre de usuario exacto",
                    placeholder="Ej. Mantenimiento",
                    key="ses_exc_user_custom"
                ).strip()
            else:
                target_u_exc = sel_u_exc
                su2.text_input("Usuario seleccionado", value=target_u_exc, disabled=True, key="ses_exc_user_ro")

            prev_exc = ses_cfg_cur["excepciones_usuario"].get(target_u_exc.lower(), {})
            opts_u_to = [0, 5, 10, 15, 30, 60, 120, 240, 480]
            def_u_to = prev_exc.get("timeout_min", 0)
            if def_u_to not in opts_u_to:
                opts_u_to.append(def_u_to)
            def_u_acc = prev_exc.get("accion_expiracion", "inicio")
            opts_u_ret = [2, 3, 5, 10, 15, 30, 0]
            def_u_ret = prev_exc.get("retorno_inicio_min", 5)
            if def_u_ret not in opts_u_ret:
                opts_u_ret.append(def_u_ret)
            def_u_taller = bool(prev_exc.get("modo_taller_auto", True if target_u_exc.lower() in ("mantenimiento", "taller") else False))

            eu1, eu2, eu3 = st.columns([1.15, 1.35, 1.0])
            u_to_val = eu1.selectbox(
                "Duración de sesión",
                opts_u_to,
                index=opts_u_to.index(def_u_to),
                format_func=_fmt_min_ses,
                key="ses_exc_timeout"
            )
            u_acc_val = eu2.selectbox(
                "Al agotarse el tiempo",
                ["inicio", "logout"],
                index=0 if def_u_acc == "inicio" else 1,
                format_func=lambda x: "🏠 Volver a Pantalla de Inicio (No cerrar)" if x == "inicio" else "🔒 Cerrar sesión (Login)",
                key="ses_exc_accion"
            )
            u_ret_val = eu3.selectbox(
                "Retorno a Inicio (min)",
                opts_u_ret,
                index=opts_u_ret.index(def_u_ret),
                format_func=lambda m: "Desact." if m == 0 else f"{m} min",
                disabled=(u_acc_val != "inicio"),
                key="ses_exc_retorno"
            )
            u_taller_chk = st.checkbox(
                "📺 Activar Modo Pantalla Taller (ocultar barra lateral automáticamente al iniciar sesión)",
                value=def_u_taller,
                key="ses_exc_taller_chk"
            )

            eb1, eb2 = st.columns([1.2, 1.3])
            if eb1.button("➕ Guardar Regla de Usuario", type="primary", use_container_width=True, key="btn_save_ses_user"):
                if not target_u_exc:
                    st.session_state["admin_sesion_err"] = "⚠️ Escribe o selecciona un nombre de usuario válido."
                    st.rerun()
                nuevo_ses = dict(ses_cfg_cur)
                excs = dict(nuevo_ses["excepciones_usuario"])
                excs[target_u_exc.lower()] = {
                    "username": target_u_exc,
                    "timeout_min": int(u_to_val),
                    "accion_expiracion": u_acc_val,
                    "retorno_inicio_min": int(u_ret_val),
                    "modo_taller_auto": bool(u_taller_chk),
                }
                nuevo_ses["excepciones_usuario"] = excs
                db.save_sesion_config(nuevo_ses)
                st.session_state["admin_sesion_msg"] = f"✅ Regla de sesión guardada para @{target_u_exc}."
                st.rerun()

            if eb2.button("🏭 Preset Taller 1-Clic (Nunca cerrar + Inicio + Pantalla Taller)", use_container_width=True, key="btn_preset_taller_ses"):
                if not target_u_exc:
                    st.session_state["admin_sesion_err"] = "⚠️ Selecciona o escribe primero el usuario del taller (ej. Mantenimiento)."
                    st.rerun()
                nuevo_ses = dict(ses_cfg_cur)
                excs = dict(nuevo_ses["excepciones_usuario"])
                excs[target_u_exc.lower()] = {
                    "username": target_u_exc,
                    "timeout_min": 0,
                    "accion_expiracion": "inicio",
                    "retorno_inicio_min": 5,
                    "modo_taller_auto": True,
                }
                nuevo_ses["excepciones_usuario"] = excs
                db.save_sesion_config(nuevo_ses)
                # Autorizar también esta sesión automáticamente como Estación de Fichaje RFID/PIN
                try:
                    fcfg_p = db.get_fichaje_config(cfg)
                    u_fch_p = list(fcfg_p.get("usuarios_autorizados") or [])
                    if target_u_exc.lower() not in {x.lower() for x in u_fch_p}:
                        u_fch_p.append(target_u_exc)
                        fcfg_p["usuarios_autorizados"] = u_fch_p
                        db.save_fichaje_config(fcfg_p)
                except Exception:
                    pass
                st.session_state["admin_sesion_msg"] = (
                    f"✅ Modo Taller 24/7 configurado y autorizado para fichaje RFID en @{target_u_exc}: nunca cierra sesión, "
                    "vuelve a Pantalla de Inicio tras 5 min de inactividad y habilita el lector global sin clic."
                )
                st.rerun()

            if ses_cfg_cur["excepciones_usuario"]:
                st.markdown("**Reglas por usuario activas:**")
                for k_ex, v_ex in list(ses_cfg_cur["excepciones_usuario"].items()):
                    rc1, rc2, rc3 = st.columns([1.4, 2.4, 0.7], vertical_alignment="center")
                    rc1.markdown(f"👤 **`@{v_ex['username']}`**")
                    t_lbl = _fmt_min_ses(v_ex["timeout_min"])
                    a_lbl = f"🏠 Pantalla de Inicio (retorno {v_ex['retorno_inicio_min']}m)" if v_ex["accion_expiracion"] == "inicio" else "🔒 Cerrar sesión"
                    m_lbl = " • 📺 Pantalla Taller" if v_ex.get("modo_taller_auto") else ""
                    rc2.caption(f"{t_lbl} → {a_lbl}{m_lbl}")
                    if rc3.button("🗑️", key=f"del_ses_exc_{k_ex}", help=f"Quitar regla de @{v_ex['username']}"):
                        nuevo_ses = dict(ses_cfg_cur)
                        excs = dict(nuevo_ses["excepciones_usuario"])
                        excs.pop(k_ex, None)
                        nuevo_ses["excepciones_usuario"] = excs
                        db.save_sesion_config(nuevo_ses)
                        st.session_state["admin_sesion_msg"] = f"🗑️ Regla personalizada de @{v_ex['username']} eliminada."
                        st.rerun()

            st.markdown("---")
            st.markdown("**💳 Estación de Fichaje Autorizada (RFID USB + PIN — Control Anti-Fichaje Remoto)**")
            st.caption(
                "El cuadro de **Fichaje de Entrada / Salida** en la Pantalla de Inicio solo aparecerá en las cuentas autorizadas aquí "
                "(por ejemplo, la sesión fija del taller), impidiendo fichar desde casa u otros dispositivos."
            )
            fcfg_adm = db.get_fichaje_config(cfg)
            u_fch_lbls = {
                u["username"]: f"@{u['username']} — {u['name']}"
                for u in users_ses_list
            }
            opts_u_fch = [u["username"] for u in users_ses_list]
            for u_a in fcfg_adm["usuarios_autorizados"]:
                if u_a not in opts_u_fch:
                    opts_u_fch.append(u_a)
                    u_fch_lbls[u_a] = f"@{u_a}"

            auth_fch_cur = db.evaluar_autorizacion_fichaje(
                cur_u, cfg=cfg, modo_taller_on=bool(st.session_state.get("modo_pantalla_taller", False))
            )
            if auth_fch_cur["autorizado"]:
                lbl_est_fch = "🟢 **Autorizada como estación de fichaje**"
            elif auth_fch_cur["motivo"] == "deshabilitado":
                lbl_est_fch = "🔴 **Fichaje deshabilitado globalmente**"
            elif auth_fch_cur["falta_modo_taller"]:
                lbl_est_fch = "🟡 **En lista, pero requiere activar Modo Pantalla Taller (o desmarcar la casilla derecha)**"
            else:
                lbl_est_fch = "⚪ **No autorizada actualmente** *(añade tu cuenta abajo y pulsa Guardar)*"
            st.caption(
                f"Sesión actual: **`@{cur_u.get('username', '')}`** ({cur_u.get('name', '')}) — {lbl_est_fch}"
            )

            fc_a1, fc_a2 = st.columns([1.0, 1.35])
            fch_hab = fc_a1.checkbox("⏱️ Habilitar Fichaje RFID + PIN en Taller", value=fcfg_adm["habilitado"], key="fch_adm_hab")
            fch_req_taller = fc_a2.checkbox(
                "📺 Exigir Modo Pantalla Taller activo para mostrar fichaje",
                value=fcfg_adm["requerir_modo_taller"],
                help="Aplica a cuentas de taller/estándar: exige ocultar el menú lateral (Modo Pantalla Taller). Si @admin figura en la lista autorizada, puede fichar incluso con el menú visible.",
                key="fch_adm_taller",
            )

            fch_users_sel = st.multiselect(
                "Cuentas / sesiones autorizadas para fichar",
                opts_u_fch,
                default=fcfg_adm["usuarios_autorizados"],
                format_func=lambda k: u_fch_lbls.get(k, k),
                key="fch_adm_users",
            )
            fch_extra_u = st.text_input(
                "Añadir otro usuario autorizado (opcional, si aún no está creado)",
                placeholder="Ej. Mantenimiento",
                key="fch_adm_extra_u",
            ).strip()

            fc_b1, fc_b2, fc_b3 = st.columns([1.0, 1.0, 1.35], vertical_alignment="center")
            fch_max_h = fc_b1.number_input(
                "Olvido salida (hrs máx.)",
                min_value=4.0, max_value=24.0, step=1.0,
                value=float(fcfg_adm["max_horas_sin_salida"]),
                help="Si un turno queda abierto más de estas horas o al cambiar de día, se marca 'Salida sin registrar'.",
                key="fch_adm_maxh",
            )
            fch_deb = fc_b2.number_input(
                "Anti-rebote RFID (seg)",
                min_value=5, max_value=300, step=5,
                value=int(fcfg_adm["antirebote_seg"]),
                help="Ignora pasadas repetidas del mismo llavero dentro de este intervalo.",
                key="fch_adm_deb",
            )
            fch_conf = fc_b3.checkbox(
                "✋ Pedir confirmación Entrada/Salida (clic o voz BETA)",
                value=bool(fcfg_adm["confirmacion_explicita"]),
                key="fch_adm_conf",
            )
            if st.button("💾 Guardar Configuración de Estación de Fichaje", type="primary", use_container_width=True, key="btn_save_fch_cfg"):
                u_final = list(fch_users_sel)
                if fch_extra_u and fch_extra_u.lower() not in {x.lower() for x in u_final}:
                    u_final.append(fch_extra_u)
                _, m_fch = db.save_fichaje_config({
                    "habilitado": bool(fch_hab),
                    "usuarios_autorizados": u_final,
                    "requerir_modo_taller": bool(fch_req_taller),
                    "max_horas_sin_salida": float(fch_max_h),
                    "antirebote_seg": int(fch_deb),
                    "confirmacion_explicita": bool(fch_conf),
                })
                st.session_state["admin_sesion_msg"] = f"✅ {m_fch}"
                st.rerun()

            st.markdown("---")
            st.markdown("**🔐 Cierre de Sesión Autorizado por BETA (Modo Híbrido)**")
            st.caption(
                "Autoriza a **BETA** a cerrar sesión por voz o chat exigiendo siempre una verificación en 2 pasos. "
                "Puedes cambiar la palabra de autorización o el método cuando quieras."
            )
            jcfg_ses = db.get_beta_config(cfg)
            cs_act_cur = bool(jcfg_ses.get("cerrar_sesion_voz_activo", True))
            cs_modo_cur = str(jcfg_ses.get("cerrar_sesion_modo") or "palabra")
            cs_pal_cur = str(jcfg_ses.get("cerrar_sesion_palabra") or "Código Azul")
            modos_cs_opts = ["palabra", "pin", "ambos"]
            if cs_modo_cur not in modos_cs_opts:
                cs_modo_cur = "palabra"
            modos_cs_lbls = {
                "palabra": "🔑 Solo Palabra de Autorización personalizada",
                "pin": "🔢 Solo PIN de la cuenta activa",
                "ambos": "🔀 Híbrido (Palabra personalizada o PIN de cuenta)",
            }

            cs_r1_c1, cs_r1_c2 = st.columns([1.05, 1.45], vertical_alignment="center")
            cs_hab = cs_r1_c1.checkbox(
                "🎙️ Autorizar cierre de sesión por BETA",
                value=cs_act_cur,
                help="Si está activo, al decir «Beta, cierra sesión» pedirá la palabra o PIN antes de salir.",
                key="ses_beta_logout_hab",
            )
            cs_modo_sel = cs_r1_c2.selectbox(
                "Método de autorización",
                modos_cs_opts,
                index=modos_cs_opts.index(cs_modo_cur),
                format_func=lambda k: modos_cs_lbls[k],
                disabled=not cs_hab,
                key="ses_beta_logout_modo",
            )

            cs_r2_c1, cs_r2_c2 = st.columns([1.85, 0.75], vertical_alignment="bottom")
            cs_ver_pal = cs_r2_c2.checkbox("👁️ Mostrar", value=False, disabled=(not cs_hab or cs_modo_sel == "pin"), key="ses_beta_logout_show")
            cs_pal_inp = cs_r2_c1.text_input(
                "Palabra o frase de autorización",
                value=cs_pal_cur,
                type="default" if cs_ver_pal else "password",
                max_chars=60,
                disabled=(not cs_hab or cs_modo_sel == "pin"),
                placeholder="Ej. Código Azul, Llave Maestra, Control Cero...",
                help="Se recomienda una frase clara de 2 palabras en español (ignora mayúsculas y tildes al dictarla).",
                key="ses_beta_logout_pal",
            )

            if st.button("💾 Guardar Autorización de Cierre por BETA", type="primary", use_container_width=True, key="btn_save_beta_logout_cfg"):
                pal_clean = (cs_pal_inp or "").strip()
                if cs_hab and cs_modo_sel in ("palabra", "ambos") and len(pal_clean) < 2:
                    st.session_state["admin_sesion_err"] = "⚠️ La palabra de autorización debe tener al menos 2 caracteres."
                    st.rerun()
                nuevo_jcfg = dict(jcfg_ses)
                nuevo_jcfg["cerrar_sesion_voz_activo"] = bool(cs_hab)
                nuevo_jcfg["cerrar_sesion_modo"] = cs_modo_sel
                if pal_clean:
                    nuevo_jcfg["cerrar_sesion_palabra"] = pal_clean
                db.save_beta_config(nuevo_jcfg)
                st.session_state["admin_sesion_msg"] = (
                    f"✅ Cierre de sesión por BETA actualizado: **{'Activo' if cs_hab else 'Desactivado'}** "
                    f"({modos_cs_lbls[cs_modo_sel]})."
                )
                st.rerun()

            st.markdown("---")
            st.markdown("**💠 Inicio de Sesión Asistido por BETA (Modo Híbrido)**")
            st.caption(
                "Habilita a **BETA** en la pantalla de acceso únicamente para las cuentas seleccionadas aquí "
                "(siempre validando su permiso de uso de BETA y sin exponer datos de planta antes de iniciar sesión)."
            )
            lb_act_cur = bool(jcfg_ses.get("login_beta_activo", True))
            lb_modo_cur = str(jcfg_ses.get("login_beta_modo") or "hibrido")
            lb_users_cur = list(jcfg_ses.get("login_beta_usuarios") or ["admin"])
            lb_pal_cur = str(jcfg_ses.get("login_beta_palabra") or "Acceso Planta")

            modos_lb_opts = ["hibrido", "rfid_pin", "pin", "rfid"]
            if lb_modo_cur not in modos_lb_opts:
                lb_modo_cur = "hibrido"
            modos_lb_lbls = {
                "hibrido": "🔀 Híbrido (Token RFID, PIN/Contraseña o Palabra de Autorización)",
                "rfid_pin": "💳 Token RFID o PIN / Contraseña de la cuenta",
                "pin": "🔢 Solo PIN / Contraseña de la cuenta",
                "rfid": "💳 Solo Token RFID vinculado al técnico",
            }

            lb_r1_c1, lb_r1_c2 = st.columns([1.05, 1.45], vertical_alignment="center")
            lb_hab = lb_r1_c1.checkbox(
                "🎙️ Habilitar BETA en Inicio de Sesión",
                value=lb_act_cur,
                help="Muestra a BETA en modo acceso en la pantalla de login para las cuentas autorizadas.",
                key="ses_beta_login_hab",
            )
            lb_modo_sel = lb_r1_c2.selectbox(
                "Método de verificación al ingresar",
                modos_lb_opts,
                index=modos_lb_opts.index(lb_modo_cur),
                format_func=lambda k: modos_lb_lbls[k],
                disabled=not lb_hab,
                key="ses_beta_login_modo",
            )

            u_lb_opts = [u["username"] for u in users_ses_list]
            u_lb_lbls = {
                u["username"]: f"@{u['username']} — {u['name']} ({'Admin Principal' if u.get('role') == 'superadmin' else u.get('departamento', '')})"
                for u in users_ses_list
            }
            for u_ex_lb in lb_users_cur:
                if u_ex_lb not in u_lb_opts:
                    u_lb_opts.append(u_ex_lb)
                    u_lb_lbls[u_ex_lb] = f"@{u_ex_lb}"

            lb_users_sel = st.multiselect(
                "Cuentas con permiso para iniciar sesión con BETA",
                u_lb_opts,
                default=[u for u in lb_users_cur if u in u_lb_opts],
                format_func=lambda k: u_lb_lbls.get(k, k),
                disabled=not lb_hab,
                help="Solo estas cuentas (y siempre que tengan permiso de uso de BETA) podrán acceder mediante BETA.",
                key="ses_beta_login_users",
            )

            lb_r2_c1, lb_r2_c2 = st.columns([1.85, 0.75], vertical_alignment="bottom")
            lb_ver_pal = lb_r2_c2.checkbox(
                "👁️ Mostrar",
                value=False,
                disabled=(not lb_hab or lb_modo_sel != "hibrido"),
                key="ses_beta_login_show",
            )
            lb_pal_inp = lb_r2_c1.text_input(
                "Palabra o frase de autorización para acceso (solo Modo Híbrido)",
                value=lb_pal_cur,
                type="default" if lb_ver_pal else "password",
                max_chars=60,
                disabled=(not lb_hab or lb_modo_sel != "hibrido"),
                placeholder="Ej. Acceso Planta, Llave Taller...",
                help="Permite validar el acceso dictando esta frase además de Token RFID o PIN (ignora mayúsculas y tildes).",
                key="ses_beta_login_pal",
            )

            if st.button("💾 Guardar Inicio de Sesión con BETA", type="primary", use_container_width=True, key="btn_save_beta_login_cfg"):
                pal_lb_clean = (lb_pal_inp or "").strip()
                if lb_hab and lb_modo_sel == "hibrido" and len(pal_lb_clean) < 2:
                    st.session_state["admin_sesion_err"] = "⚠️ La palabra de autorización de acceso debe tener al menos 2 caracteres."
                    st.rerun()
                nuevo_jcfg_lb = dict(db.get_beta_config(cfg))
                nuevo_jcfg_lb["login_beta_activo"] = bool(lb_hab)
                nuevo_jcfg_lb["login_beta_modo"] = lb_modo_sel
                nuevo_jcfg_lb["login_beta_usuarios"] = list(lb_users_sel)
                if pal_lb_clean:
                    nuevo_jcfg_lb["login_beta_palabra"] = pal_lb_clean
                db.save_beta_config(nuevo_jcfg_lb)
                st.session_state["admin_sesion_msg"] = (
                    f"✅ Inicio de sesión con BETA actualizado: **{'Activo' if lb_hab else 'Desactivado'}** "
                    f"({modos_lb_lbls[lb_modo_sel]} • {len(lb_users_sel)} cuenta(s) autorizada(s))."
                )
                st.rerun()

        # --- A. CREAR Y GESTIONAR ADMINISTRADORES INTERNOS DE PLANTA ---
        usuarios_all_pre = db.get_all_users()
        admins_internos = [u for u in usuarios_all_pre if u["role"] == "admin_interno"]
        if ai_msg or ai_err:
            st.session_state["admin_modal_open_sec"] = "admins"
        with st.expander(
            "👔 Administradores Internos de Planta",
            expanded=(st.session_state.get("admin_modal_open_sec") == "admins")
        ):
            st.caption(f"📌 **Activos actualmente:** `{len(admins_internos)}` administrador(es) interno(s)")
            st.caption(
                "Crea la cuenta de la persona que administrará internamente el portal dentro de la industria "
                "(equipos, salas, áreas, departamentos, plan anual, autoprogramación, metas MTTR, Excel y usuarios estándar). "
                "**No tendrá acceso** a limpieza de datos de prueba, control de módulos/pestañas/gráficos, balizas, perfiles IoT ni logo."
            )

            ai_c1, ai_c2 = st.columns(2)
            ai_nombre = ai_c1.text_input(
                "Nombre Completo *",
                placeholder="Ej. Carlos López",
                key="new_ai_nombre"
            )
            dept_default_idx = departamentos_cfg.index("Mantenimiento") if "Mantenimiento" in departamentos_cfg else 0
            ai_depto = ai_c2.selectbox(
                "Departamento *",
                departamentos_cfg,
                index=dept_default_idx,
                key="new_ai_depto"
            )

            # Sugerencia automática de usuario a partir del nombre (editable)
            partes_ai = " ".join(ai_nombre.strip().split()).split(" ")
            sug_u_ai = ""
            if len(partes_ai) >= 2:
                sug_u_ai = "".join(
                    c for c in unicodedata.normalize("NFD", f"{partes_ai[0][0].upper()}.{partes_ai[1].capitalize()}")
                    if unicodedata.category(c) != "Mn"
                )
            if sug_u_ai and not st.session_state.get("new_ai_user"):
                st.session_state["new_ai_user"] = sug_u_ai

            ai_c3, ai_c4, ai_c5 = st.columns(3)
            ai_user = ai_c3.text_input(
                "Usuario de Acceso *",
                placeholder="Ej. C.Lopez",
                key="new_ai_user"
            )
            ai_cod_emp = ai_c4.text_input(
                "Código de Empleado (Opcional)",
                placeholder="Ej. EMP-002",
                key="new_ai_cod_emp"
            )
            ai_pass = ai_c5.text_input(
                "Contraseña / PIN (mín. 4 car.) *",
                type="password",
                placeholder="••••",
                key="new_ai_pass"
            )

            if st.button("➕ Crear Administrador Interno", type="primary", use_container_width=True, key="btn_crear_admin_interno"):
                ok_ai, msg_ai = db.create_admin_interno(
                    ai_user, ai_pass, ai_nombre, ai_depto, codigo_empleado=ai_cod_emp.strip().upper()
                )
                if ok_ai:
                    st.session_state["admin_reset_new_ai"] = True
                    st.session_state["admin_ai_msg"] = f"✅ {msg_ai}"
                    st.rerun()
                else:
                    st.session_state["admin_ai_err"] = f"❌ {msg_ai}"
                    st.rerun()

            if admins_internos:
                st.markdown("**Administradores Internos actuales:**")
                for adm in admins_internos:
                    ac1, ac2, ac3, ac4 = st.columns([1.3, 1.7, 1.2, 1.1], vertical_alignment="center")
                    ac1.markdown(f"👔 **`{adm['username']}`**")
                    ac2.write(adm["name"])
                    ac3.caption(adm["departamento"])
                    if ac4.button(
                        "⬇️ Quitar rol",
                        key=f"demote_ai_{adm['username']}",
                        help="Convertir nuevamente en Usuario Estándar",
                        use_container_width=True
                    ):
                        ok_dm, msg_dm = db.update_user_role(adm["username"], "usuario")
                        if ok_dm:
                            st.session_state["admin_ai_msg"] = f"✅ {msg_dm}"
                        else:
                            st.session_state["admin_ai_err"] = f"❌ {msg_dm}"
                        st.rerun()

        st.divider()

        # --- B. CONTROL DE MÓDULOS, PESTAÑAS, GRÁFICOS Y EXPORTACIONES (4 PERFILES BASE) ---
        mod_msg = st.session_state.pop("admin_modulos_msg", None)
        if mod_msg:
            st.session_state["admin_modal_open_sec"] = "modulos"

        draft_mod = _ensure_mod_draft(cfg)
        st.session_state.setdefault("mod_draft_rev", 0)
        st.session_state.setdefault("mod_fine_tab_idx", 0)
        draft_rev = int(st.session_state.get("mod_draft_rev", 0))

        n_tabs_m = sum(1 for s, v in draft_mod["tabs"].items() if s != "🔊 Alertas por Voz" and v["mantenimiento"])
        n_tabs_o = sum(1 for s, v in draft_mod["tabs"].items() if s != "🔊 Alertas por Voz" and v["otros"])
        n_tabs_ai = sum(1 for s, v in draft_mod["tabs"].items() if s != "🔊 Alertas por Voz" and v["admin_interno"])
        n_tabs_g = sum(1 for s, v in draft_mod["tabs"].items() if s != "🔊 Alertas por Voz" and v["gerencial"])
        tot_tabs_cfg = len(SECCIONES_MENU) - 1  # Excluye Alertas por Voz (exclusivo superadmin)

        with st.expander(
            "🎛️ Control de Módulos, Pestañas, Gráficos y Exportaciones",
            expanded=(st.session_state.get("admin_modal_open_sec") == "modulos")
        ):
            if mod_msg:
                st.success(mod_msg)

            st.caption(
                f"📌 **Resumen en edición (de {tot_tabs_cfg} módulos configurables):** "
                f"🔧 Mant. `{n_tabs_m}` • 🏢 Demás `{n_tabs_o}` • "
                f"👔 Admin Int. `{n_tabs_ai}` • 🏛️ Gerencial `{n_tabs_g}`"
            )
            st.caption(
                "Configura de forma independiente los **4 perfiles base**: **🔧 Mantenimiento** (técnicos), **🏢 Demás deptos.** "
                "(Producción, Calidad, Almacén), **👔 Admin Interno** (no hereda las restricciones de los técnicos) y **🏛️ Nivel Gerencial** "
                "(para jefaturas/gerentes de cualquier departamento, asignable con el botón **🎛️** en **Usuarios Registrados**). "
                "La **⚙️ Configuración global** (Alertas por Voz, parámetros de BETA, Balizas, Perfiles, Logo, Limpieza y Módulos) "
                "es siempre exclusiva del **👑 Administrador Principal**."
            )

            st.markdown("**⚡ Plantillas Rápidas de Plan Comercial:**")
            pr1, pr2, pr3, pr4 = st.columns(4)
            if pr1.button("🚀 Completo (Todos)", use_container_width=True, key="btn_preset_full", help="Todo activo para los 4 perfiles base (excepto ⚙️ Configuración exclusiva de Admin Principal)"):
                draft_mod["ocultar_iot_en_maestros"] = True
                draft_mod["permitir_exportaciones"] = {k: True for k in PERFILES_ACCESO_KEYS}
                draft_mod["tabs"] = {
                    s: {k: (False if s == "🔊 Alertas por Voz" else True) for k in PERFILES_ACCESO_KEYS}
                    for s in SECCIONES_MENU
                }
                draft_mod["widgets"] = {
                    wk: {k: True for k in PERFILES_ACCESO_KEYS}
                    for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                }
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()
            if pr2.button("💼 Solo Portal (Sin IoT)", use_container_width=True, key="btn_preset_cmms", help="Desactiva Monitorización en Vivo y Balizas para todos los perfiles"):
                draft_mod["modo_bloqueo"] = "ocultar"
                draft_mod["ocultar_iot_en_maestros"] = True
                draft_mod["tabs"] = {
                    s: {
                        k: (False if s in (SECCIONES_MENU[6], "🔊 Alertas por Voz") else True)
                        for k in PERFILES_ACCESO_KEYS
                    }
                    for s in SECCIONES_MENU
                }
                draft_mod["permitir_exportaciones"] = {"mantenimiento": True, "otros": False, "admin_interno": True, "gerencial": True}
                draft_mod["widgets"] = {
                    wk: {
                        "mantenimiento": True,
                        "otros": (wk not in EXPORT_WIDGET_KEYS),
                        "admin_interno": True,
                        "gerencial": True,
                    }
                    for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                }
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()
            if pr3.button("🏭 Planta por Niveles", use_container_width=True, key="btn_preset_mant_only", help="Técnicos: operación sin costos; Demás: solicitudes/plan sin exportaciones; Admin Int. y Gerencial: vista ejecutiva + BETA + exportaciones"):
                tabs_otros_ok = {SECCIONES_MENU[14], SECCIONES_MENU[0], SECCIONES_MENU[1], SECCIONES_MENU[3], SECCIONES_MENU[13]}
                tabs_mant_off = {SECCIONES_MENU[12], "🔊 Alertas por Voz"}
                tabs_ger_ok = {
                    SECCIONES_MENU[14], SECCIONES_MENU[0], SECCIONES_MENU[1], SECCIONES_MENU[2],
                    SECCIONES_MENU[3], SECCIONES_MENU[4], SECCIONES_MENU[5], SECCIONES_MENU[6],
                    SECCIONES_MENU[7], SECCIONES_MENU[11], SECCIONES_MENU[12], SECCIONES_MENU[13],
                    SECCIONES_MENU[16], SECCIONES_MENU[19],
                }
                w_otros_off = {"reg_cierre", "reg_reasignar", "auto_repuestos", "auto_notifs"} | EXPORT_WIDGET_KEYS
                w_mant_off = {"af_horas_extras", "af_regimen_turnos", "cc_presupuesto", "cc_gastos_form"}
                draft_mod["modo_bloqueo"] = "ocultar"
                draft_mod["ocultar_iot_en_maestros"] = True
                draft_mod["permitir_exportaciones"] = {"mantenimiento": True, "otros": False, "admin_interno": True, "gerencial": True}
                draft_mod["tabs"] = {
                    s: {
                        "mantenimiento": (s not in tabs_mant_off),
                        "otros": (s in tabs_otros_ok),
                        "admin_interno": (s != "🔊 Alertas por Voz"),
                        "gerencial": (s in tabs_ger_ok),
                    }
                    for s in SECCIONES_MENU
                }
                draft_mod["widgets"] = {
                    wk: {
                        "mantenimiento": (wk not in w_mant_off),
                        "otros": (wk not in w_otros_off),
                        "admin_interno": True,
                        "gerencial": True,
                    }
                    for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                }
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()
            if pr4.button("📋 Esencial", use_container_width=True, key="btn_preset_basic", help="Solo Tickets, Visor de Solicitudes y Plan de Mantenimiento (Admin Int. y Gerencial ven también Resultados)"):
                esenciales = {SECCIONES_MENU[14], SECCIONES_MENU[0], SECCIONES_MENU[1], SECCIONES_MENU[3]}
                esenciales_alto = esenciales | {SECCIONES_MENU[4], SECCIONES_MENU[5]}
                draft_mod["modo_bloqueo"] = "ocultar"
                draft_mod["ocultar_iot_en_maestros"] = True
                draft_mod["permitir_exportaciones"] = {"mantenimiento": True, "otros": False, "admin_interno": True, "gerencial": True}
                draft_mod["tabs"] = {
                    s: {
                        "mantenimiento": (s in esenciales),
                        "otros": (s in esenciales),
                        "admin_interno": (s in esenciales_alto),
                        "gerencial": (s in esenciales_alto),
                    }
                    for s in SECCIONES_MENU
                }
                draft_mod["widgets"] = {
                    wk: {
                        "mantenimiento": True,
                        "otros": (wk not in EXPORT_WIDGET_KEYS),
                        "admin_interno": True,
                        "gerencial": True,
                    }
                    for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                }
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()

            st.markdown("---")
            mc_top1, mc_top2 = st.columns([1.25, 1.35], vertical_alignment="center")
            k_modo = f"mod_cfg_modo_v{draft_rev}"
            mc_top1.radio(
                "Visualización de pestañas bloqueadas",
                ["ocultar", "bloquear"],
                index=0 if draft_mod["modo_bloqueo"] == "ocultar" else 1,
                format_func=lambda x: "🙈 Ocultar del menú lateral" if x == "ocultar" else "🔒 Mostrar bloqueadas (con candado)",
                horizontal=True,
                key=k_modo,
                on_change=_cb_mod_field,
                args=("modo_bloqueo", k_modo),
            )
            k_iotm = f"mod_cfg_iot_m_v{draft_rev}"
            mc_top2.checkbox(
                "📡 Ocultar también 'Balizas', 'Perfiles' y 'Rev. 2.1' si Monitorización está bloqueada",
                value=bool(draft_mod["ocultar_iot_en_maestros"]),
                key=k_iotm,
                on_change=_cb_mod_field,
                args=("ocultar_iot_en_maestros", k_iotm),
            )
            st.markdown("**🛰️ Sensores Inalámbricos Habilitados para este Cliente** *(desmárcalos si el cliente usa solo Baliza cableada)*")
            hw_c1, hw_c2 = st.columns(2)
            k_air = f"mod_cfg_ec_air_v{draft_rev}"
            hw_c1.checkbox(
                "📡 Habilitar EC-Air (Vibración y Temp. BLE)",
                value=bool(draft_mod["habilitar_ec_air"]),
                key=k_air,
                on_change=_cb_mod_field,
                args=("habilitar_ec_air", k_air),
                help="Si se desmarca, se ocultan los modos EC-Air e Híbrido"
            )
            k_hyd = f"mod_cfg_ec_hyd_v{draft_rev}"
            hw_c2.checkbox(
                "💧 Habilitar EC-Hydro (Calidad de Agua pH/ORP/EC/LSI)",
                value=bool(draft_mod["habilitar_ec_hydro"]),
                key=k_hyd,
                on_change=_cb_mod_field,
                args=("habilitar_ec_hydro", k_hyd),
                help="Si se desmarca, se oculta EC-Hydro en Balizas"
            )
            hw_c3, hw_c4 = st.columns(2)
            k_dos = f"mod_cfg_ec_dos_v{draft_rev}"
            hw_c3.checkbox(
                "🧪 Habilitar EC-Dose (Dosificación 3-Ch + Corrosión LPR)",
                value=bool(draft_mod["habilitar_ec_dose"]),
                key=k_dos,
                on_change=_cb_mod_field,
                args=("habilitar_ec_dose", k_dos),
                help="Activa o desactiva EC-Dose según el plan contratado por el cliente"
            )
            k_dif = f"mod_cfg_ec_dif_v{draft_rev}"
            hw_c4.checkbox(
                "⚖️ Habilitar EC-Diff (Presión Diferencial ΔP + PT1000)",
                value=bool(draft_mod["habilitar_ec_diff"]),
                key=k_dif,
                on_change=_cb_mod_field,
                args=("habilitar_ec_diff", k_dif),
                help="Activa o desactiva EC-Diff (Industrial NPT / Sanitario Tri-Clamp)"
            )
            st.markdown("**🏢 Crecimiento Multi-Planta (Opcional)**")
            k_sede = f"mod_cfg_sede_v{draft_rev}"
            st.checkbox(
                "🏢 Habilitar Control por Sede / Multi-Planta (activa pestaña Control por Sede, selector de Sede y gestión de Sedes)",
                value=bool(draft_mod["habilitar_control_sede"]),
                key=k_sede,
                on_change=_cb_mod_field,
                args=("habilitar_control_sede", k_sede),
                help="Mantén desmarcado si operas en una sola planta; actívalo en cualquier momento cuando la empresa crezca a varias sedes."
            )

            st.markdown("**1. Pestañas del Menú Lateral por Perfil de Acceso**")
            col_spec_4 = [2.15, 0.72, 0.72, 0.78, 0.78]
            th_cols = st.columns(col_spec_4)
            th_cols[0].caption("**Pestaña / Módulo**")
            th_cols[1].caption("**🔧 Mant.**")
            th_cols[2].caption("**🏢 Demás**")
            th_cols[3].caption("**👔 Admin Int.**")
            th_cols[4].caption("**🏛️ Gerencial**")

            for idx_s, sec_n in enumerate(SECCIONES_MENU):
                tr_cols = st.columns(col_spec_4, vertical_alignment="center")
                if sec_n == "🔊 Alertas por Voz":
                    tr_cols[0].markdown("<span style='font-size:13px; font-weight:600; color:#0f172a;'>⚙️ Configuración / 🔊 Alertas por Voz</span>", unsafe_allow_html=True)
                    for c_lock in tr_cols[1:]:
                        c_lock.caption("👑 Solo Princ.")
                    continue
                lbl_sec_mod = "💠 BETA (Solo uso — sin config.)" if sec_n == "💠 BETA" else ETIQUETAS_MENU.get(sec_n, sec_n)
                tr_cols[0].markdown(f"<span style='font-size:13px; font-weight:600; color:#0f172a;'>{lbl_sec_mod}</span>", unsafe_allow_html=True)
                for p_i, p_key in enumerate(PERFILES_ACCESO_KEYS, start=1):
                    kt_p = f"mod_tab_{idx_s}_{p_key}_v{draft_rev}"
                    tr_cols[p_i].checkbox(
                        PERFILES_ACCESO_SHORT[p_key],
                        value=bool(draft_mod["tabs"][sec_n][p_key]),
                        label_visibility="collapsed",
                        key=kt_p,
                        on_change=_cb_mod_tab,
                        args=(sec_n, p_key, kt_p),
                    )

            st.markdown("---")
            st.markdown("**🔒 Control Maestro de Exportación de Datos (PDF / Excel / PNG / CSV)**")
            st.caption(
                "Controla por perfil quién puede descargar reportes PDF, Excel, etiquetas QR, hojas de vida, comprobantes de inspección "
                "y CSV/PNG de tablas y gráficas en todo el portal."
            )
            exp_glb = {k: bool(draft_mod["permitir_exportaciones"][k]) for k in PERFILES_ACCESO_KEYS}
            ex_cols = st.columns(col_spec_4, vertical_alignment="center")
            ex_cols[0].markdown("<span style='font-size:13px; font-weight:700; color:#0f294a;'>📥 Permitir Exportaciones (PDF / Excel / PNG / CSV)</span>", unsafe_allow_html=True)
            for p_i, p_key in enumerate(PERFILES_ACCESO_KEYS, start=1):
                k_ex = f"mod_exp_glb_{p_key}_v{draft_rev}"
                ex_cols[p_i].checkbox(
                    PERFILES_ACCESO_SHORT[p_key],
                    value=exp_glb[p_key],
                    label_visibility="collapsed",
                    key=k_ex,
                    on_change=_cb_mod_exp_glb,
                    args=(p_key, k_ex),
                )

            if st.button(
                "🚫 Bloquear TODAS las exportaciones (PDF / Excel / PNG) a Demás deptos. (1 clic)",
                use_container_width=True,
                key="btn_block_all_exports_otros",
            ):
                draft_mod["permitir_exportaciones"]["otros"] = False
                for wk_e in EXPORT_WIDGET_KEYS:
                    draft_mod["widgets"][wk_e]["otros"] = False
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()

            st.markdown("---")
            st.markdown("**2. Gráficos, Tablas, Secciones y Exportaciones por Pestaña** *(control fino completo — 17 pestañas)*")
            st.caption(
                "Selecciona cualquier pestaña del desplegable para activar o desactivar cada bloque interno por perfil. "
                "Tus cambios se conservan en memoria aunque cambies de pestaña hasta pulsar **Guardar**."
            )

            cur_fine_idx = int(st.session_state.get("mod_fine_tab_idx", 0))
            if cur_fine_idx < 0 or cur_fine_idx >= len(WIDGETS_POR_PESTANA):
                cur_fine_idx = 0
                st.session_state["mod_fine_tab_idx"] = 0

            k_fine_sel = "mod_fine_tab_sel_static"
            sel_wt_idx = st.selectbox(
                "Pestaña a configurar en detalle",
                list(range(len(WIDGETS_POR_PESTANA))),
                index=cur_fine_idx,
                format_func=lambda idx_i: ETIQUETAS_MENU.get(WIDGETS_POR_PESTANA[idx_i][0], WIDGETS_POR_PESTANA[idx_i][0]),
                key=k_fine_sel,
                on_change=_cb_mod_fine_sel,
                args=(k_fine_sel,),
            )
            tab_title_sel, items_w_sel = WIDGETS_POR_PESTANA[sel_wt_idx]
            tab_on = {k: bool(draft_mod["tabs"][tab_title_sel][k]) for k in PERFILES_ACCESO_KEYS}

            cnt_sel = {
                k: sum(
                    1 for wk, _ in items_w_sel
                    if bool(draft_mod["widgets"][wk][k]) and not (wk in EXPORT_WIDGET_KEYS and not exp_glb[k])
                )
                for k in PERFILES_ACCESO_KEYS
            }
            st.markdown(
                f"<div style='background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:7px 12px; margin-bottom:8px; font-size:12px; color:#0f294a;'>"
                f"<b>{ETIQUETAS_MENU.get(tab_title_sel, tab_title_sel)}</b> — "
                f"🔧 Mant.: <b>{cnt_sel['mantenimiento']}/{len(items_w_sel)}</b> &nbsp;•&nbsp; "
                f"🏢 Demás: <b>{cnt_sel['otros']}/{len(items_w_sel)}</b> &nbsp;•&nbsp; "
                f"👔 Admin Int.: <b>{cnt_sel['admin_interno']}/{len(items_w_sel)}</b> &nbsp;•&nbsp; "
                f"🏛️ Gerencial: <b>{cnt_sel['gerencial']}/{len(items_w_sel)}</b></div>",
                unsafe_allow_html=True,
            )

            if not any(tab_on.values()):
                st.caption(f"🔒 La pestaña **{ETIQUETAS_MENU.get(tab_title_sel, tab_title_sel)}** está bloqueada para los 4 perfiles arriba.")

            qb1, qb2, qb3 = st.columns([1.5, 1.0, 1.0], vertical_alignment="bottom")
            prof_quick = qb1.selectbox(
                "Acción rápida sobre perfil",
                list(PERFILES_ACCESO_KEYS),
                format_func=lambda k: PERFILES_ACCESO_LONG[k],
                key="mod_fine_quick_prof",
            )
            if qb2.button("✅ Todo ON", use_container_width=True, disabled=not tab_on[prof_quick], key=f"btn_wt_all_on_{sel_wt_idx}_{prof_quick}"):
                for wk, _ in items_w_sel:
                    draft_mod["widgets"][wk][prof_quick] = False if (wk in EXPORT_WIDGET_KEYS and not exp_glb[prof_quick]) else True
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()
            if qb3.button("🙈 Todo OFF", use_container_width=True, disabled=not tab_on[prof_quick], key=f"btn_wt_all_off_{sel_wt_idx}_{prof_quick}"):
                for wk, _ in items_w_sel:
                    draft_mod["widgets"][wk][prof_quick] = False
                st.session_state["mod_draft_rev"] = draft_rev + 1
                st.session_state["admin_modal_open_sec"] = "modulos"
                st.rerun()

            wh_cols = st.columns(col_spec_4)
            wh_cols[0].caption("**Sección / Gráfico / Exportación**")
            wh_cols[1].caption("**🔧 Mant.**")
            wh_cols[2].caption("**🏢 Demás**")
            wh_cols[3].caption("**👔 Admin Int.**")
            wh_cols[4].caption("**🏛️ Gerencial**")
            for wk, wlbl in items_w_sel:
                es_exp_k = wk in EXPORT_WIDGET_KEYS
                wr_cols = st.columns(col_spec_4, vertical_alignment="center")
                tag_exp = " <span style='background:#fef2f2; color:#b91c1c; border:1px solid #fecaca; border-radius:999px; padding:1px 6px; font-size:10px; font-weight:700;'>EXPORT</span>" if es_exp_k else ""
                wr_cols[0].markdown(f"<span style='font-size:12.5px; color:#1e293b;'>{wlbl}</span>{tag_exp}", unsafe_allow_html=True)

                for p_i, p_key in enumerate(PERFILES_ACCESO_KEYS, start=1):
                    val_show = False if (es_exp_k and not exp_glb[p_key]) else bool(draft_mod["widgets"][wk][p_key])
                    kw_p = f"mod_w_{wk}_{p_key}_v{draft_rev}"
                    wr_cols[p_i].checkbox(
                        PERFILES_ACCESO_SHORT[p_key],
                        value=val_show,
                        disabled=(not tab_on[p_key]) or (es_exp_k and not exp_glb[p_key]),
                        label_visibility="collapsed",
                        key=kw_p,
                        on_change=_cb_mod_widget,
                        args=(wk, p_key, kw_p),
                    )

            if st.button("💾 Guardar Configuración de Módulos y Gráficos", type="primary", use_container_width=True, key="btn_save_modulos_portal"):
                nuevos_tabs = {
                    sec_n: {
                        k: (False if sec_n == "🔊 Alertas por Voz" else bool(draft_mod["tabs"][sec_n][k]))
                        for k in PERFILES_ACCESO_KEYS
                    }
                    for sec_n in SECCIONES_MENU
                }
                vacio_grp = next((k for k in PERFILES_ACCESO_KEYS if not any(v[k] for v in nuevos_tabs.values())), None)
                if vacio_grp is not None:
                    st.error(f"⚠️ Debes mantener al menos una pestaña habilitada para **{PERFILES_ACCESO_LONG[vacio_grp]}**.")
                else:
                    exp_save = {k: bool(draft_mod["permitir_exportaciones"][k]) for k in PERFILES_ACCESO_KEYS}
                    nuevos_widgets = {}
                    for _, items_w_all in WIDGETS_POR_PESTANA:
                        for wk, _ in items_w_all:
                            es_exp_k = wk in EXPORT_WIDGET_KEYS
                            nuevos_widgets[wk] = {
                                k: (False if (es_exp_k and not exp_save[k]) else bool(draft_mod["widgets"][wk][k]))
                                for k in PERFILES_ACCESO_KEYS
                            }

                    ov_existentes = (cfg.get("permisos_portal") or {}).get("usuarios_override") or {}
                    cfg["permisos_portal"] = {
                        "modo_bloqueo": draft_mod["modo_bloqueo"],
                        "ocultar_iot_en_maestros": bool(draft_mod["ocultar_iot_en_maestros"]),
                        "habilitar_ec_air": bool(draft_mod["habilitar_ec_air"]),
                        "habilitar_ec_hydro": bool(draft_mod["habilitar_ec_hydro"]),
                        "habilitar_ec_dose": bool(draft_mod["habilitar_ec_dose"]),
                        "habilitar_ec_diff": bool(draft_mod["habilitar_ec_diff"]),
                        "habilitar_control_sede": bool(draft_mod["habilitar_control_sede"]),
                        "permitir_exportaciones": exp_save,
                        "tabs": nuevos_tabs,
                        "widgets": nuevos_widgets,
                        "usuarios_override": ov_existentes,
                    }
                    db.save_config(cfg)
                    draft_mod["tabs"] = nuevos_tabs
                    draft_mod["widgets"] = nuevos_widgets
                    c_res = {k: sum(1 for s, v in nuevos_tabs.items() if s != "🔊 Alertas por Voz" and v[k]) for k in PERFILES_ACCESO_KEYS}
                    st.session_state["admin_modal_open_sec"] = "modulos"
                    st.session_state["admin_modulos_msg"] = (
                        f"✅ Configuración guardada — 🔧 Mant.: **{c_res['mantenimiento']}/{tot_tabs_cfg}** • "
                        f"🏢 Demás: **{c_res['otros']}/{tot_tabs_cfg}** • "
                        f"👔 Admin Int.: **{c_res['admin_interno']}/{tot_tabs_cfg}** • "
                        f"🏛️ Gerencial: **{c_res['gerencial']}/{tot_tabs_cfg}**."
                    )
                    st.rerun()

    st.divider()

    # --- C. USUARIOS REGISTRADOS ---
    usuarios = db.get_all_users(include_password=es_superadmin)
    permisos_u_panel = get_permisos_portal(cfg)
    usuarios_ov_map = permisos_u_panel.get("usuarios_override") or {}
    usr_cod_msg = st.session_state.pop("admin_usr_cod_msg", None)
    usr_cod_err = st.session_state.pop("admin_usr_cod_err", None)
    if usr_cod_msg or usr_cod_err:
        st.session_state["admin_modal_open_sec"] = "usuarios"
    with st.expander("👥 Usuarios Registrados", expanded=(st.session_state.get("admin_modal_open_sec") == "usuarios")):
        if usr_cod_msg:
            st.success(usr_cod_msg)
        if usr_cod_err:
            st.error(usr_cod_err)
        if es_superadmin:
            uh1, uh2 = st.columns([2.6, 1.15], vertical_alignment="center")
            uh1.caption(
                f"📌 **Total registrados:** `{len(usuarios)}` usuario(s) — Pulsa **🪪** para Código de Empleado, "
                f"**🎛️** para asignar **Nivel Gerencial / Permisos a la medida** (incluido uso de BETA) o **🔑** para contraseña de `@admin`."
            )
            ver_pwds = uh2.checkbox(
                "👁️ Mostrar contraseñas",
                value=bool(st.session_state.get("show_users_passwords", False)),
                key="show_users_passwords",
                on_change=lambda: st.session_state.__setitem__("admin_modal_open_sec", "usuarios"),
            )
        else:
            ver_pwds = False
            st.caption(f"📌 **Total registrados:** `{len(usuarios)}` usuario(s) — Pulsa **🪪** para asignar o editar el Código de Empleado de cualquier cuenta existente.")

        for u in usuarios:
            u_role = u.get("role", "usuario")
            u_l = str(u.get("username") or "").strip().lower()
            ov_entry = usuarios_ov_map.get(u_l)
            ov_modo = ov_entry.get("modo") if isinstance(ov_entry, dict) else "auto"

            if u_role == "superadmin":
                rol_badge = "👑 Principal"
            elif u_role == "admin_interno":
                rol_badge = "👔 Admin Int." + (" • 🎛️" if ov_modo == "custom" else (" • 🏛️" if ov_modo == "gerencial" else ""))
            else:
                if ov_modo == "gerencial":
                    rol_badge = "🏛️ Gerencial"
                elif ov_modo == "custom":
                    rol_badge = "🎛️ Custom"
                else:
                    rol_badge = "👤 Usuario"

            u_depto_lbl = "Acceso Global (Sin depto.)" if u_role == "superadmin" else (u.get("departamento") or "-")
            u_cod_val = (u.get("codigo_empleado") or "").strip()
            u_cod_lbl = f"`{u_cod_val}`" if u_cod_val else "_Sin cód._"
            puede_editar_cod = es_superadmin or (u_role == "usuario") or (u_l == (cur_u.get("username") or "").lower())

            if es_superadmin:
                u_pwd_raw = str(u.get("password") or "")
                u_pwd_safe = html.escape(u_pwd_raw)
                cu1, cu2, cu_cod, cu_pwd, cu3, cu4, cu_ec, cu_pm, cu5, cu6 = st.columns(
                    [0.92, 1.15, 0.65, 0.86, 0.90, 0.82, 0.40, 0.40, 0.40, 0.40],
                    vertical_alignment="center",
                )
                cu1.markdown(f"**`{u['username']}`**")
                cu2.write(u["name"])
                cu_cod.markdown(u_cod_lbl)
                if ver_pwds:
                    cu_pwd.markdown(
                        f'<span style="font-family:monospace; font-size:12px; font-weight:700; '
                        f'background:#fef3c7; color:#92400e; border:1px solid #fcd34d; '
                        f'padding:2px 7px; border-radius:6px; white-space:nowrap;">🔑 {u_pwd_safe}</span>',
                        unsafe_allow_html=True,
                    )
                else:
                    cu_pwd.caption("🔑 ••••")
                cu3.caption(u_depto_lbl)
                cu4.caption(rol_badge)
                if cu_ec.button("🪪", key=f"ed_cod_u_{u['username']}", help=f"Asignar/editar Código de Empleado de {u['username']}"):
                    st.session_state["edit_user_cod_target"] = None if st.session_state.get("edit_user_cod_target") == u["username"] else u["username"]
                    st.session_state["edit_user_perm_target"] = None
                    st.session_state["edit_admin_pwd_open"] = False
                    st.session_state["admin_modal_open_sec"] = "usuarios"
                    st.rerun()
                if u_role == "superadmin":
                    cu_pm.caption("👑")
                    if cu5.button("🔑", key="btn_ed_pwd_superadmin", help="Actualizar contraseña del Administrador Principal (@admin)"):
                        st.session_state["edit_admin_pwd_open"] = not bool(st.session_state.get("edit_admin_pwd_open", False))
                        st.session_state["edit_user_cod_target"] = None
                        st.session_state["edit_user_perm_target"] = None
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()
                    cu6.caption("🔒")
                else:
                    if cu_pm.button("🎛️", key=f"ed_perm_u_{u['username']}", help=f"Configurar Nivel Gerencial o permisos individuales de {u['username']}"):
                        cur_pt = st.session_state.get("edit_user_perm_target")
                        st.session_state["edit_user_perm_target"] = None if cur_pt == u["username"] else u["username"]
                        st.session_state.pop(f"uov_draft_{u_l}", None)
                        st.session_state["edit_user_cod_target"] = None
                        st.session_state["edit_admin_pwd_open"] = False
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()
                    if u_role == "usuario":
                        if cu5.button("👔", key=f"prom_user_{u['username']}", help=f"Promover a {u['username']} como Administrador Interno"):
                            ok_pr, msg_pr = db.update_user_role(u["username"], "admin_interno")
                            st.session_state["admin_ai_msg"] = f"✅ {msg_pr}" if ok_pr else msg_pr
                            st.rerun()
                    else:
                        if cu5.button("👤", key=f"dem_user_{u['username']}", help=f"Cambiar a {u['username']} a Usuario Estándar"):
                            ok_dm, msg_dm = db.update_user_role(u["username"], "usuario")
                            st.session_state["admin_ai_msg"] = f"✅ {msg_dm}" if ok_dm else msg_dm
                            st.rerun()

                    if cu6.button("🗑️", key=f"del_user_{u['username']}", help=f"Eliminar a {u['username']}"):
                        db.delete_user(u["username"], requester_role="superadmin")
                        if u_l in usuarios_ov_map:
                            pp_del = cfg.setdefault("permisos_portal", {})
                            ov_del = dict(pp_del.get("usuarios_override") or {})
                            ov_del.pop(u_l, None)
                            pp_del["usuarios_override"] = ov_del
                            db.save_config(cfg)
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.success(f"Usuario '{u['username']}' eliminado.")
                        st.rerun()
            else:
                cu1, cu2, cu_cod, cu3, cu4, cu_ec, cu5 = st.columns([1.05, 1.4, 0.9, 1.05, 0.9, 0.55, 0.55], vertical_alignment="center")
                cu1.markdown(f"**`{u['username']}`**")
                cu2.write(u["name"])
                cu_cod.markdown(u_cod_lbl)
                cu3.caption(u_depto_lbl)
                cu4.caption(rol_badge)
                if puede_editar_cod:
                    if cu_ec.button("🪪", key=f"ed_cod_u_{u['username']}", help=f"Asignar/editar Código de Empleado de {u['username']}"):
                        st.session_state["edit_user_cod_target"] = None if st.session_state.get("edit_user_cod_target") == u["username"] else u["username"]
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()
                else:
                    cu_ec.write("")
                if u_role == "usuario":
                    if cu5.button("🗑️", key=f"del_user_{u['username']}", help=f"Eliminar a {u['username']}"):
                        db.delete_user(u["username"], requester_role="admin_interno")
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.success(f"Usuario '{u['username']}' eliminado.")
                        st.rerun()
                else:
                    cu5.caption("🔒")

            if puede_editar_cod and st.session_state.get("edit_user_cod_target") == u["username"]:
                with st.container(border=True):
                    ec_u1, ec_u2, ec_u3 = st.columns([2.0, 0.9, 0.7], vertical_alignment="bottom")
                    nuevo_cod_u = ec_u1.text_input(
                        f"🪪 Código de Empleado para @{u['username']} ({u['name']})",
                        value=u_cod_val,
                        placeholder="Ej. EMP-123",
                        key=f"inp_cod_emp_u_{u['username']}",
                    )
                    if ec_u2.button("💾 Guardar", type="primary", use_container_width=True, key=f"sv_cod_u_{u['username']}"):
                        ok_cu, msg_cu = db.update_user_codigo_empleado(u["username"], nuevo_cod_u)
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        if ok_cu:
                            if (cur_u.get("username") or "").lower() == u_l:
                                st.session_state.current_user["codigo_empleado"] = nuevo_cod_u.strip().upper()
                                st.session_state.pop("reg_prefill_sig", None)
                            st.session_state["edit_user_cod_target"] = None
                            st.session_state["admin_usr_cod_msg"] = f"✅ {msg_cu}"
                        else:
                            st.session_state["admin_usr_cod_err"] = f"⚠️ {msg_cu}"
                        st.rerun()
                    if ec_u3.button("✖️", use_container_width=True, key=f"cn_cod_u_{u['username']}", help="Cancelar"):
                        st.session_state["edit_user_cod_target"] = None
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()

            if es_superadmin and u_role != "superadmin" and st.session_state.get("edit_user_perm_target") == u["username"]:
                with st.container(border=True):
                    u_draft = _ensure_user_ov_draft(u, permisos_u_panel)
                    u_rev = int(st.session_state.get(f"uov_rev_{u_l}", 0))
                    auto_lbl_u = "👔 Admin Interno" if u_role == "admin_interno" else PERFILES_ACCESO_LONG[get_grupo_departamento(u)]
                    st.markdown(f"**🎛️ Nivel de Acceso y Permisos para `@{u['username']}` ({u['name']} — {u_depto_lbl})**")
                    st.caption(
                        f"El perfil automático actual por su rol/depto. es **{auto_lbl_u}**. "
                        "Ningún ajuste aquí otorga acceso a **⚙️ Configuración** (Alertas por Voz, configuración de BETA, Balizas, Perfiles, Logo ni Limpieza), "
                        "que permanecen exclusivos del **👑 Administrador Principal**."
                    )

                    modos_u_opts = ["auto", "gerencial", "custom"]
                    modos_u_lbls = {
                        "auto": f"🔄 Automático ({auto_lbl_u})",
                        "gerencial": "🏛️ Nivel Gerencial (aplica el perfil Gerencial sin darle rol de Admin)",
                        "custom": "🎛️ Permisos Personalizados (solo para esta cuenta)",
                    }
                    k_umodo = f"uov_modo_{u_l}_v{u_rev}"
                    st.radio(
                        "Esquema de permisos para esta cuenta",
                        modos_u_opts,
                        index=modos_u_opts.index(u_draft["modo"]) if u_draft["modo"] in modos_u_opts else 0,
                        format_func=lambda x: modos_u_lbls[x],
                        key=k_umodo,
                        on_change=_cb_uov_field,
                        args=(u_l, "modo", k_umodo),
                    )

                    if u_draft["modo"] == "custom":
                        st.markdown("---")
                        cp1, cp2 = st.columns([1.8, 1.0], vertical_alignment="bottom")
                        src_copy_p = cp1.selectbox(
                            "Copiar como punto de partida desde un perfil base",
                            list(PERFILES_ACCESO_KEYS),
                            index=3,
                            format_func=lambda k: PERFILES_ACCESO_LONG[k],
                            key=f"uov_copy_src_{u_l}",
                        )
                        if cp2.button("📋 Copiar Perfil", use_container_width=True, key=f"uov_copy_btn_{u_l}"):
                            u_draft["permitir_exportaciones"] = bool(permisos_u_panel["permitir_exportaciones"].get(src_copy_p, src_copy_p != "otros"))
                            u_draft["tabs"] = {
                                s: (False if s == "🔊 Alertas por Voz" else bool(permisos_u_panel["tabs"][s].get(src_copy_p, True)))
                                for s in SECCIONES_MENU
                            }
                            u_draft["widgets"] = {
                                wk: bool(permisos_u_panel["widgets"][wk].get(src_copy_p, True))
                                for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                            }
                            st.session_state[f"uov_rev_{u_l}"] = u_rev + 1
                            st.session_state["admin_modal_open_sec"] = "usuarios"
                            st.rerun()

                        k_uexp = f"uov_exp_{u_l}_v{u_rev}"
                        st.checkbox(
                            "📥 Permitir Exportaciones (PDF / Excel / PNG / CSV) para esta cuenta",
                            value=bool(u_draft["permitir_exportaciones"]),
                            key=k_uexp,
                            on_change=_cb_uov_field,
                            args=(u_l, "permitir_exportaciones", k_uexp),
                        )

                        st.markdown("**Pestañas habilitadas para esta cuenta** *(incluye uso de 💠 BETA; sin ⚙️ Configuración)*:")
                        secs_cfg_u = [s for s in SECCIONES_MENU if s != "🔊 Alertas por Voz"]
                        uc_left, uc_right = st.columns(2)
                        mitad_u = (len(secs_cfg_u) + 1) // 2
                        for idx_su, sec_u in enumerate(secs_cfg_u):
                            col_t = uc_left if idx_su < mitad_u else uc_right
                            lbl_su = "💠 BETA (Solo uso — sin config.)" if sec_u == "💠 BETA" else ETIQUETAS_MENU.get(sec_u, sec_u)
                            k_ut = f"uov_tab_{u_l}_{idx_su}_v{u_rev}"
                            col_t.checkbox(
                                lbl_su,
                                value=bool(u_draft["tabs"].get(sec_u, False)),
                                key=k_ut,
                                on_change=_cb_uov_tab,
                                args=(u_l, sec_u, k_ut),
                            )

                        st.markdown("**Ajuste fino de secciones / gráficos / exportaciones (opcional):**")
                        k_ufine = f"uov_fine_sel_{u_l}"
                        sel_uf_idx = st.selectbox(
                            "Pestaña a ajustar en detalle",
                            list(range(len(WIDGETS_POR_PESTANA))),
                            format_func=lambda i_w: ETIQUETAS_MENU.get(WIDGETS_POR_PESTANA[i_w][0], WIDGETS_POR_PESTANA[i_w][0]),
                            key=k_ufine,
                            on_change=lambda: st.session_state.__setitem__("admin_modal_open_sec", "usuarios"),
                        )
                        t_uf_nom, items_uf = WIDGETS_POR_PESTANA[sel_uf_idx]
                        t_uf_on = bool(u_draft["tabs"].get(t_uf_nom, False))
                        u_exp_on = bool(u_draft["permitir_exportaciones"])
                        if not t_uf_on:
                            st.caption(f"🔒 Activa arriba **{ETIQUETAS_MENU.get(t_uf_nom, t_uf_nom)}** para editar sus bloques internos.")
                        for wk_u, wlbl_u in items_uf:
                            es_exp_u = wk_u in EXPORT_WIDGET_KEYS
                            val_wu = False if (es_exp_u and not u_exp_on) else bool(u_draft["widgets"].get(wk_u, True))
                            k_uw = f"uov_w_{u_l}_{wk_u}_v{u_rev}"
                            st.checkbox(
                                wlbl_u + (" [EXPORT]" if es_exp_u else ""),
                                value=val_wu,
                                disabled=(not t_uf_on) or (es_exp_u and not u_exp_on),
                                key=k_uw,
                                on_change=_cb_uov_widget,
                                args=(u_l, wk_u, k_uw),
                            )

                    ub1, ub2 = st.columns([1.4, 0.8])
                    if ub1.button(f"💾 Guardar Permisos de @{u['username']}", type="primary", use_container_width=True, key=f"uov_save_{u_l}"):
                        if u_draft["modo"] == "custom" and not any(v for s, v in u_draft["tabs"].items() if s != "🔊 Alertas por Voz"):
                            st.session_state["admin_usr_cod_err"] = "⚠️ Selecciona al menos una pestaña habilitada para esta cuenta."
                        else:
                            perm_full_now = get_permisos_portal(cfg)
                            ov_all = dict(perm_full_now.get("usuarios_override") or {})
                            if u_draft["modo"] == "auto":
                                ov_all.pop(u_l, None)
                                msg_ov = f"Cuenta @{u['username']} restaurada a permisos automáticos ({auto_lbl_u})."
                            elif u_draft["modo"] == "gerencial":
                                ov_all[u_l] = {"modo": "gerencial"}
                                msg_ov = f"Cuenta @{u['username']} asignada a 🏛️ Nivel Gerencial."
                            else:
                                exp_u_sv = bool(u_draft["permitir_exportaciones"])
                                ov_all[u_l] = {
                                    "modo": "custom",
                                    "permitir_exportaciones": exp_u_sv,
                                    "tabs": {
                                        s: (False if s == "🔊 Alertas por Voz" else bool(u_draft["tabs"].get(s, False)))
                                        for s in SECCIONES_MENU
                                    },
                                    "widgets": {
                                        wk: (False if (wk in EXPORT_WIDGET_KEYS and not exp_u_sv) else bool(u_draft["widgets"].get(wk, True)))
                                        for _, iw in WIDGETS_POR_PESTANA for wk, _ in iw
                                    },
                                }
                                n_cu = sum(1 for v in ov_all[u_l]["tabs"].values() if v)
                                b_tag = "con 💠 BETA" if ov_all[u_l]["tabs"].get("💠 BETA") else "sin BETA"
                                msg_ov = f"Permisos personalizados guardados para @{u['username']} ({n_cu} pestañas, {b_tag})."
                            perm_full_now["usuarios_override"] = ov_all
                            cfg["permisos_portal"] = perm_full_now
                            db.save_config(cfg)
                            st.session_state.pop(f"uov_draft_{u_l}", None)
                            st.session_state["edit_user_perm_target"] = None
                            st.session_state["admin_usr_cod_msg"] = f"✅ {msg_ov}"
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()
                    if ub2.button("✖️ Cerrar", use_container_width=True, key=f"uov_cancel_{u_l}"):
                        st.session_state.pop(f"uov_draft_{u_l}", None)
                        st.session_state["edit_user_perm_target"] = None
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()

            if es_superadmin and u_role == "superadmin" and st.session_state.get("edit_admin_pwd_open"):
                with st.container(border=True):
                    st.markdown("**🔑 Actualizar Contraseña del Administrador Principal (`@admin`)**")
                    ap1, ap2, ap3 = st.columns(3)
                    pwd_cur_adm = ap1.text_input("Contraseña actual *", type="password", placeholder="••••", key="inp_adm_pwd_cur")
                    pwd_new_adm = ap2.text_input("Nueva contraseña *", type="password", placeholder="Mínimo 4 caracteres", key="inp_adm_pwd_new")
                    pwd_cnf_adm = ap3.text_input("Confirmar nueva *", type="password", placeholder="Repite la nueva", key="inp_adm_pwd_cnf")
                    ab1, ab2 = st.columns([1.4, 0.8])
                    if ab1.button("💾 Guardar Nueva Contraseña", type="primary", use_container_width=True, key="btn_sv_adm_pwd"):
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        if not pwd_cur_adm or not pwd_new_adm or not pwd_cnf_adm:
                            st.session_state["admin_usr_cod_err"] = "⚠️ Completa la contraseña actual, la nueva contraseña y su confirmación."
                        elif pwd_new_adm.strip() != pwd_cnf_adm.strip():
                            st.session_state["admin_usr_cod_err"] = "⚠️ La nueva contraseña y la confirmación no coinciden."
                        else:
                            ok_ap, msg_ap = db.update_superadmin_password(pwd_new_adm, current_password=pwd_cur_adm)
                            if ok_ap:
                                st.session_state["edit_admin_pwd_open"] = False
                                st.session_state["admin_usr_cod_msg"] = f"✅ {msg_ap}"
                            else:
                                st.session_state["admin_usr_cod_err"] = f"⚠️ {msg_ap}"
                        st.rerun()
                    if ab2.button("✖️ Cancelar", use_container_width=True, key="btn_cn_adm_pwd"):
                        st.session_state["edit_admin_pwd_open"] = False
                        st.session_state["admin_modal_open_sec"] = "usuarios"
                        st.rerun()

    # --- D. MANTENIMIENTO DE ESPACIO Y LIMPIEZA (SOLO ADMINISTRADOR PRINCIPAL) ---
    if es_superadmin:
        resumen_op = db.get_resumen_datos_operativos()

        # --- D1. PURGA INTELIGENTE (CONSERVA LOS REGISTROS MÁS RECIENTES Y BORRA SOLO LOS MÁS ANTIGUOS) ---
        if purge_msg:
            st.session_state["admin_modal_open_sec"] = "purga"
        with st.expander("♻️ Purga Inteligente de Espacio en la Nube (Conservar Datos Recientes)", expanded=(st.session_state.get("admin_modal_open_sec") == "purga")):
            st.caption(
                "Elimina **únicamente los registros más antiguos** para liberar espacio a los datos nuevos que irán entrando. "
                "Conserva intactas las lecturas recientes, las gráficas en vivo, las alertas activas, los tickets, el catálogo y los usuarios."
            )

            st.markdown(_html_compact(f"""
            <div style="background:#f0f9ff; border:1px solid #bae6fd; border-radius:10px; padding:10px 12px; margin-bottom:10px;">
                <div style="font-size:12px; font-weight:700; color:#0f294a; margin-bottom:6px;">Volumen actual de historiales acumulables en la nube:</div>
                <div style="display:flex; flex-wrap:wrap; gap:7px;">
                    <span style="background:#ffffff; border:1px solid #93c5fd; color:#1d4ed8; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">📡 Telemetría: {resumen_op['telemetria_equipos']} lecturas ({resumen_op.get('telemetria_balizas', 0)} balizas)</span>
                    <span style="background:#ffffff; border:1px solid #cbd5e1; color:#334155; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">📜 Accesos: {resumen_op['login_history']}</span>
                    <span style="background:#ffffff; border:1px solid #86efac; color:#166534; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">🔔 Alertas atendidas: {resumen_op.get('alertas_atendidas', 0)} (activas protegidas: {resumen_op.get('alertas_activas', 0)})</span>
                    <span style="background:#ffffff; border:1px solid #fed7aa; color:#9a3412; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">📦 Mov. repuestos: {resumen_op.get('repuestos_movimientos', 0)}</span>
                </div>
            </div>
            """), unsafe_allow_html=True)

            p_r1_c1, p_r1_c2 = st.columns([1.8, 1.0], vertical_alignment="center")
            chk_p_tel = p_r1_c1.checkbox(
                "📡 Purgar telemetría antigua (conservar últimas N lecturas por baliza)",
                value=True,
                key="admin_purge_chk_tel"
            )
            n_keep_tel = p_r1_c2.number_input(
                "Últimas lecturas / baliza",
                min_value=20, max_value=20000, value=500, step=50,
                disabled=not chk_p_tel,
                key="admin_purge_n_tel"
            )

            p_r2_c1, p_r2_c2 = st.columns([1.8, 1.0], vertical_alignment="center")
            chk_p_acc = p_r2_c1.checkbox(
                "📜 Purgar historial de accesos antiguo (conservar últimos N registros)",
                value=True,
                key="admin_purge_chk_acc"
            )
            n_keep_acc = p_r2_c2.number_input(
                "Últimos accesos",
                min_value=20, max_value=10000, value=500, step=50,
                disabled=not chk_p_acc,
                key="admin_purge_n_acc"
            )

            p_r3_c1, p_r3_c2 = st.columns([1.8, 1.0], vertical_alignment="center")
            chk_p_al = p_r3_c1.checkbox(
                "🔔 Limpiar alertas automáticas ya atendidas (nunca borra alertas activas)",
                value=True,
                key="admin_purge_chk_al"
            )
            n_keep_al = p_r3_c2.number_input(
                "Conservar últimas atendidas (0 = borrar todas)",
                min_value=0, max_value=500, value=0, step=10,
                disabled=not chk_p_al,
                key="admin_purge_n_al"
            )

            p_r4_c1, p_r4_c2 = st.columns([1.8, 1.0], vertical_alignment="center")
            chk_p_mov = p_r4_c1.checkbox(
                "📦 Purgar movimientos antiguos de repuestos (conservar últimos N)",
                value=False,
                key="admin_purge_chk_mov"
            )
            n_keep_mov = p_r4_c2.number_input(
                "Últimos movimientos",
                min_value=50, max_value=10000, value=500, step=50,
                disabled=not chk_p_mov,
                key="admin_purge_n_mov"
            )

            est_purga = db.estimar_excedentes_purga(
                conservar_tel_por_baliza=int(n_keep_tel) if chk_p_tel else None,
                conservar_accesos=int(n_keep_acc) if chk_p_acc else None,
                conservar_alertas_atendidas=int(n_keep_al) if chk_p_al else None,
                conservar_movimientos_rep=int(n_keep_mov) if chk_p_mov else None,
            )

            alguna_purga = any([chk_p_tel, chk_p_acc, chk_p_al, chk_p_mov])
            if not alguna_purga:
                st.info("Selecciona al menos una categoría arriba para calcular el espacio liberable.")
            elif est_purga["total_excedente"] == 0:
                st.success("✅ Tu base de datos ya está optimizada dentro de los límites elegidos (0 registros antiguos por eliminar).")
            else:
                det_est = []
                if chk_p_tel and est_purga["telemetria_excedente"] > 0:
                    det_est.append(f"**{est_purga['telemetria_excedente']}** lectura(s) antiguas de telemetría")
                if chk_p_acc and est_purga["accesos_excedente"] > 0:
                    det_est.append(f"**{est_purga['accesos_excedente']}** acceso(s) antiguos")
                if chk_p_al and est_purga["alertas_atendidas_excedente"] > 0:
                    det_est.append(f"**{est_purga['alertas_atendidas_excedente']}** alerta(s) atendidas")
                if chk_p_mov and est_purga["movimientos_excedente"] > 0:
                    det_est.append(f"**{est_purga['movimientos_excedente']}** movimiento(s) antiguos de repuestos")
                st.info("🧹 **Vista previa de liberación:** se eliminarán " + " • ".join(det_est) + " (conservando siempre los más recientes).")

            if st.button(
                f"♻️ Ejecutar Purga Inteligente ({est_purga['total_excedente']} registros antiguos)",
                type="primary",
                disabled=(not alguna_purga or est_purga["total_excedente"] == 0),
                use_container_width=True,
                key="btn_admin_purga_inteligente"
            ):
                res_p = db.purgar_datos_antiguos_inteligente(
                    conservar_tel_por_baliza=int(n_keep_tel) if chk_p_tel else None,
                    conservar_accesos=int(n_keep_acc) if chk_p_acc else None,
                    limpiar_alertas_atendidas=bool(chk_p_al),
                    conservar_alertas_atendidas=int(n_keep_al) if chk_p_al else 0,
                    conservar_movimientos_rep=int(n_keep_mov) if chk_p_mov else None,
                )
                partes_p = []
                if chk_p_tel:
                    partes_p.append(f"{res_p['telemetria_eliminada']} lectura(s) antiguas eliminadas (conservando últimas {int(n_keep_tel)}/baliza)")
                if chk_p_acc:
                    partes_p.append(f"{res_p['accesos_eliminados']} acceso(s) antiguos eliminados (conservando últimos {int(n_keep_acc)})")
                if chk_p_al:
                    partes_p.append(f"{res_p['alertas_eliminadas']} alerta(s) atendidas eliminadas")
                if chk_p_mov:
                    partes_p.append(f"{res_p['movimientos_eliminados']} movimiento(s) de repuestos antiguos eliminados")
                st.session_state["admin_purge_msg"] = (
                    f"✅ Purga inteligente completada ({res_p['db_type']}): " + " • ".join(partes_p) + "."
                )
                st.rerun()

        # --- D2. LIMPIEZA TOTAL DE DATOS DE PRUEBA ---
        if cleanup_msg:
            st.session_state["admin_modal_open_sec"] = "limpieza"
        with st.expander("🧹 Limpieza Total de Datos de Prueba (Preparar Portal para Producción)", expanded=(st.session_state.get("admin_modal_open_sec") == "limpieza")):
            st.markdown(_html_compact(f"""
            <div style="background:#f8fafc; border:1px solid #cbd5e1; border-radius:10px; padding:10px 12px; margin-bottom:10px;">
                <div style="font-size:12px; font-weight:700; color:#0f294a; margin-bottom:6px;">Estado actual de registros operativos en base de datos:</div>
                <div style="display:flex; flex-wrap:wrap; gap:7px;">
                    <span style="background:#e0f2fe; border:1px solid #7dd3fc; color:#0369a1; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">🎫 Tickets: {resumen_op['tickets_total']} ({resumen_op['tickets_abiertos']} abiertos • {resumen_op['tickets_cerrados']} cerrados)</span>
                    <span style="background:#fef2f2; border:1px solid #fecaca; color:#b91c1c; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">🚨 Averías: {resumen_op['historial_fallas']}</span>
                    <span style="background:#dcfce7; border:1px solid #86efac; color:#166534; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">🗓️ Plan ejecutados: {resumen_op['plan_items_ejecutados']}/{resumen_op['plan_items_total']}</span>
                    <span style="background:#f1f5f9; border:1px solid #cbd5e1; color:#334155; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">📜 Accesos: {resumen_op['login_history']}</span>
                    <span style="background:#eef2ff; border:1px solid #c7d2fe; color:#4338ca; padding:3px 9px; border-radius:999px; font-size:11.5px; font-weight:700;">📡 Telemetría: {resumen_op['telemetria_equipos']}</span>
                </div>
            </div>
            """), unsafe_allow_html=True)

            st.info(
                "🛡️ **Qué se conserva siempre intacto:** tu catálogo maestro (Áreas, Salas, Equipos, Departamentos y Logo), "
                "el **Plan Anual de Mantenimiento (FOR-MAN-102)**, las **Balizas IoT**, los **Perfiles de Sensores**, los **Usuarios** y las **Metas MTTR**."
            )

            chk_tkt = st.checkbox(
                "🎫 Eliminar todos los Tickets (Activos/Cerrados) y el Registro de Averías — reinicia KPIs y el contador a TKT-001",
                value=True,
                key="admin_chk_clean_tickets"
            )
            chk_plan_st = st.checkbox(
                "🔄 Devolver a 'Pendiente' las tareas del Plan Anual marcadas como Ejecutadas (conserva todo el cronograma anual)",
                value=False,
                key="admin_chk_reset_plan_exec"
            )
            chk_acc = st.checkbox(
                "📜 Limpiar el Historial de Accesos (Auditoría)",
                value=False,
                key="admin_chk_clean_accesos"
            )
            chk_tel = st.checkbox(
                "📡 Limpiar el historial acumulado de telemetría IoT (conserva las balizas vinculadas)",
                value=False,
                key="admin_chk_clean_tel"
            )

            st.warning("⚠️ **Acción irreversible:** esta limpieza eliminará permanentemente los datos marcados arriba.")
            cf1, cf2 = st.columns([1.45, 1.35], vertical_alignment="bottom")
            txt_confirm = cf1.text_input(
                "Escribe LIMPIAR para habilitar la acción",
                placeholder="LIMPIAR",
                key="admin_confirm_limpiar_txt"
            )

            alguna_opc = any([chk_tkt, chk_plan_st, chk_acc, chk_tel])
            habilitado_clean = alguna_opc and (txt_confirm.strip().upper() == "LIMPIAR")

            if cf2.button(
                "⚠️ Confirmar y Ejecutar Limpieza",
                disabled=not habilitado_clean,
                use_container_width=True,
                key="btn_admin_limpiar_datos"
            ):
                res_cl = db.limpiar_datos_operativos(
                    limpiar_tickets_y_fallas=chk_tkt,
                    reiniciar_ejecutados_plan=chk_plan_st,
                    limpiar_accesos=chk_acc,
                    limpiar_telemetria_hist=chk_tel,
                )
                st.session_state["ticket_encontrado"] = None
                st.session_state["cierre_busq_msg"] = None
                st.session_state["cierre_busq"] = ""
                st.session_state["scada_ots_sesion"] = 0
                st.session_state["admin_reset_confirm_limpiar"] = True

                partes_res = []
                if chk_tkt:
                    partes_res.append(f"{res_cl['tickets_eliminados']} ticket(s) y {res_cl['fallas_eliminadas']} avería(s) eliminados")
                if chk_plan_st:
                    partes_res.append(f"{res_cl['plan_reiniciados']} tarea(s) del Plan devueltas a Pendiente")
                if chk_acc:
                    partes_res.append(f"{res_cl['accesos_eliminados']} registro(s) de acceso eliminados")
                if chk_tel:
                    partes_res.append(f"{res_cl['telemetria_eliminada']} lectura(s) de telemetría eliminadas")

                st.session_state["admin_cleanup_msg"] = (
                    f"✅ Limpieza completada ({res_cl['db_type']}): " + " • ".join(partes_res)
                    + ". Catálogo maestro, Plan Anual, Balizas y Usuarios conservados intactos."
                )
                st.rerun()

    st.divider()
    logs_raw = db.get_login_history()[:100]
    logs = pd.DataFrame(logs_raw) if logs_raw else pd.DataFrame()

    with st.expander(f"📜 Historial de Accesos (Auditoría — últimos {len(logs)})", expanded=True):
        if logs.empty:
            st.info("No hay registros de acceso todavía.")
        else:
            _render_tabla_industrial(logs, max_height=320)


@st.dialog("⚡ Fórmula y Umbrales (NEMA MG-1 / Baliza Rev. 2.1)", width="large")
def modal_info_trifasica(tipo):
    if tipo == "tension":
        st.subheader("⚡ Desequilibrio de Tensión (% Des. Volt)")
        st.write("Mide la desviación máxima de las tensiones entre fases respecto al voltaje promedio del sistema trifásico.")
        st.latex(r"\%\text{Desequilibrio}_V = \frac{\max(|V_{L1-L2} - V_{\text{prom}}|,\; |V_{L2-L3} - V_{\text{prom}}|,\; |V_{L3-L1} - V_{\text{prom}}|)}{V_{\text{prom}}} \times 100")
        st.markdown("""
        **Umbrales de Tensión (Norma NEMA MG-1):**
        * 🟢 **Normal:** `< 1%`
        * 🟡 **Advertencia:** `1% – 2%` (Aumento de pérdidas térmicas en el motor)
        * 🔴 **Alarma Crítica:** `> 2%` (Riesgo de sobrecalentamiento severo; requiere reducción de carga o inspección)
        """)
    elif tipo == "corriente":
        st.subheader("🔌 Desbalance de Corriente (% Desb. Corr)")
        st.write("Mide la asimetría de consumo entre las tres fases del motor o equipo en operación.")
        st.latex(r"\%\text{Desbalance}_I = \frac{\max(|I_{L1} - I_{\text{prom}}|,\; |I_{L2} - I_{\text{prom}}|,\; |I_{L3} - I_{\text{prom}}|)}{I_{\text{prom}}} \times 100")
        st.markdown("""
        **Umbrales de Corriente:**
        * 🟢 **Normal:** `< 5%`
        * 🟡 **Advertencia:** `5% – 10%` (Revisar conexiones, contactores o carga mecánica)
        * 🔴 **Alarma Crítica:** `> 10%` (Posible daño en devanado, contacto quemado o pérdida parcial de fase)
        """)
    else:
        st.subheader("💧 Punto de Rocío y Condensación en Tablero (SHT40)")
        st.write("La baliza Rev. 2.1 calcula continuamente la temperatura de punto de rocío dentro del gabinete eléctrico usando el sensor SHT40.")
        st.latex(r"T_{\text{rocío}} = \frac{237.7 \cdot \gamma}{17.27 - \gamma}, \quad \gamma = \frac{17.27 \cdot T}{237.7 + T} + \ln\left(\frac{HR}{100}\right)")
        st.markdown("""
        **Umbrales de Margen de Condensación ($\Delta = T_{\text{tablero}} - T_{\text{rocío}}$):**
        * 🟢 **Seguro:** `> 5.0 °C`
        * 🟡 **Humedad Alta:** `2.5 – 5.0 °C` (Verificar sellos o resistencia calefactora del tablero)
        * 🔴 **Riesgo de Condensación:** `≤ 2.5 °C` (Riesgo inminente de humedad en borneras y variadores)
        """)


@st.dialog("ℹ️ Detalle y Fórmula del Indicador (KPI)", width="large")
def modal_info_kpi(kpi_id):
    details = {
        "disponibilidad": (
            "Disponibilidad de Equipos",
            "Porcentaje de tiempo que los equipos estuvieron en condiciones de operar respecto al tiempo total programado.",
            "((Horas Totales Prog. - Horas de Parada) / Horas Totales Prog.) × 100",
            None
        ),
        "mtbf": (
            "MTBF (Mean Time Between Failures)",
            "Tiempo Medio Entre Fallas. Mide la confiabilidad de los equipos. Incluye tanto el tiempo de operación como el tiempo de reparación anterior.",
            "Horas Totales Programadas / Número Total de Averías",
            "[ Falla 1 ] ──► [ Reparación (MTTR) ] ──────► [ Tiempo Operación (MTTF) ] ──► [ Falla 2 ]\n|<────────────────────────── MTBF (Ciclo Completo) ──────────────────────────>|"
        ),
        "mttr": (
            "MTTR (Mean Time To Repair)",
            "Tiempo Medio de Reparación. Mide la mantenibilidad y eficiencia del equipo técnico desde que ocurre la avería hasta que se restaura.",
            "Tiempo Total de Paradas (Horas) / Número Total de Averías",
            "[ Operación ] ──► [ 🚨 Avería ] ══► [ 🔧 Intervención Técnica (MTTR) ] ══► [ ✅ Restaurado ]"
        ),
        "pmp": (
            "Cumplimiento Preventivo (PMP)",
            "Porcentaje de intervenciones de mantenimiento preventivo ejecutadas con éxito respecto a las planificadas en el periodo.",
            "(Preventivos Realizados / Preventivos Programados) × 100",
            None
        ),
        "mttf": (
            "MTTF (Mean Time To Failure)",
            "Tiempo Medio Hasta la Falla. Excluye el tiempo detenido y mide estrictamente el tiempo continuo de funcionamiento hasta la avería.",
            "(Horas Totales Prog. - Horas de Parada) / Número Total de Averías",
            "[ Arranque ] ══════════════════► [ MTTF (Tiempo Neto Operativo) ] ══════════════════► [ ❌ Falla ]"
        ),
        "backlog": (
            "Backlog (Preventivos Pendientes)",
            "Órdenes de Trabajo preventivas programadas que aún no se han completado. Representa el trabajo atrasado acumulado.",
            "Preventivos Programados - Preventivos Realizados",
            None
        )
    }
    title, desc, formula, graphic = details[kpi_id]
    st.subheader(title)
    st.write(desc)
    st.info(f"**Fórmula de Cálculo:**\n\n`{formula}`")
    if graphic:
        st.caption("Esquema Gráfico Explicativo:")
        st.code(graphic, language="text")


def _cerrar_modal_ejemplos_prod():
    st.session_state["modal_ejemplos_prod_abierto"] = False


@st.dialog("📖 Formatos Aceptados para Cronograma de Producción", width="large", on_dismiss=_cerrar_modal_ejemplos_prod)
def modal_ejemplos_produccion(anio_plan, mes_plan, items_mes_plan=None, allow_export=True):
    st.markdown(
        "El portal detecta **automáticamente** cualquiera de estos **2 formatos** en Excel (`.xlsx`) o CSV (`.csv`). "
        "El personal de Producción solo debe estructurar su archivo siguiendo una de estas dos plantillas para poder subirlo y cruzarlo con el Plan de Mantenimiento:"
    )

    tab_f1, tab_f2 = st.tabs(["📄 Formato 1: Lista de Corridas con Fechas", "📅 Formato 2: Tabla Matriz Días 1 al 31"])

    with tab_f1:
        st.markdown("**Ideal cuando Producción exporta lotes desde un ERP o maneja horarios exactos por corrida.**")
        df_ej1 = pd.DataFrame([
            {"Fecha Inicio": "02/11/2026", "Fecha Fin": "03/11/2026", "Hora Inicio": "08:00", "Hora Fin": "17:00", "Área": "Sólido", "Sala": "Compresión 1", "Código": "TAB-01", "Equipo": "Tableteadora 1", "Actividad / Lote": "Corrida Lote 26-104"},
            {"Fecha Inicio": "04/11/2026", "Fecha Fin": "04/11/2026", "Hora Inicio": "08:00", "Hora Fin": "12:00", "Área": "Sólido", "Sala": "Compresión 1", "Código": "TAB-01", "Equipo": "Tableteadora 1", "Actividad / Lote": "Limpieza y Despeje"},
            {"Fecha Inicio": "02/11/2026", "Fecha Fin": "06/11/2026", "Hora Inicio": "08:00", "Hora Fin": "17:00", "Área": "Empaque", "Sala": "Área de Estuchado", "Código": "EST-A-01", "Equipo": "Estuchadora A", "Actividad / Lote": "Acondicionamiento L-104"},
            {"Fecha Inicio": "05/11/2026", "Fecha Fin": "05/11/2026", "Hora Inicio": "13:00", "Hora Fin": "17:00", "Área": "Líquido", "Sala": "Preparación 1", "Código": "TML-01", "Equipo": "Tanque Mezclador L1", "Actividad / Lote": "Fabricación L-26-88"},
        ])
        _render_tabla_industrial(df_ej1, center_cols=["Fecha Inicio", "Fecha Fin", "Hora Inicio", "Hora Fin", "Código"], max_height=240)
        st.markdown("""
        **Cómo lo lee el software:**
        * Cada fila indica un bloque en el que el equipo (o sala) estará **OCUPADO** por Producción.
        * Si `Fecha Fin` se deja vacía, se toma solo el día de `Fecha Inicio`.
        * Si `Hora Inicio` / `Hora Fin` se dejan vacías, se bloquea la jornada completa (`08:00–17:00`). También se aceptan `AM` (`08:00–12:00`), `PM` (`13:00–17:00`) o formato `8:00 AM` / `5:00 PM`.
        * El cruce busca coincidencias por **Código**, luego por **Nombre de Equipo** y opcionalmente por **Sala completa**.
        """)
        if allow_export:
            st.download_button(
                f"📥 Descargar Plantilla Excel — Formato 1 ({mes_plan} {anio_plan})",
                data=charts.build_plantilla_produccion_lista_excel(anio_plan, mes_plan, equipos_muestra=items_mes_plan),
                file_name=f"Plantilla_Produccion_Lista_{mes_plan}_{anio_plan}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
                key="dl_tpl_prod_f1_modal"
            )

    with tab_f2:
        st.markdown("**Ideal para llenar rápido a mano en Excel con vista mensual completa (similar al FOR-MAN-102).**")
        df_ej2 = pd.DataFrame([
            {"Código": "TAB-01", "Equipo / Sala": "Tableteadora 1", "Sala": "Compresión 1", "Área": "Sólido", "1": "", "2": "L-104", "3": "L-104", "4": "AM", "5": "", "6 (Sáb)": "", "7 (Dom)": "", "8": "L-109"},
            {"Código": "EST-A-01", "Equipo / Sala": "Estuchadora A", "Sala": "Área de Estuchado", "Área": "Empaque", "1": "", "2": "X", "3": "X", "4": "X", "5": "X", "6 (Sáb)": "", "7 (Dom)": "", "8": "X"},
            {"Código": "TML-01", "Equipo / Sala": "Tanque Mezclador L1", "Sala": "Preparación 1", "Área": "Líquido", "1": "", "2": "", "3": "", "4": "", "5": "PM", "6 (Sáb)": "", "7 (Dom)": "", "8": ""},
            {"Código": "CAL-01", "Equipo / Sala": "Caldera Industrial", "Sala": "Sala de Calderas", "Área": "Servicios Ind.", "1": "X", "2": "X", "3": "X", "4": "X", "5": "X", "6 (Sáb)": "", "7 (Dom)": "", "8": "X"},
        ])
        _render_tabla_industrial(df_ej2, center_cols=["Código", "1", "2", "3", "4", "5", "6 (Sáb)", "7 (Dom)", "8"], max_height=240)
        st.markdown("""
        **Códigos admitidos en cada celda del día (1 al 31):**
        * **Celda vacía** (o `-` / `Libre`): equipo **disponible** todo el día (`08:00–17:00`).
        * **`X`, número de lote (`L-104`) o cualquier texto**: ocupado jornada completa (`08:00–17:00`).
        * **`AM`**: ocupado solo en la mañana (`08:00–12:00`), dejando la tarde libre (`13:00–17:00`).
        * **`PM`**: ocupado solo en la tarde (`13:00–17:00`), dejando la mañana libre (`08:00–12:00`).
        * **Rango horario exacto** (ej. `09:00-14:00`): bloquea únicamente esas horas.
        """)
        if allow_export:
            st.download_button(
                f"📥 Descargar Plantilla Excel — Formato 2 Matriz 1–31 ({mes_plan} {anio_plan})",
                data=charts.build_plantilla_produccion_matriz_excel(anio_plan, mes_plan, equipos_muestra=items_mes_plan),
                file_name=f"Plantilla_Produccion_Matriz_{mes_plan}_{anio_plan}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
                key="dl_tpl_prod_f2_modal"
            )

    st.info(
        "⚙️ **Reglas del motor automático:** trabaja con **5 técnicos simultáneos** por defecto, prioriza horarios laborales "
        "de **Lunes a Viernes (08:00–17:00)**, balancea la carga en todo el mes y utiliza **Sábado y Domingo (08:00–17:00)** "
        "cuando un equipo está ocupado toda la semana por Producción."
    )


def _build_excel_multihoja_buffer(hojas_lista):
    """
    Genera un libro Excel (.xlsx) profesional con múltiples hojas estilizadas
    (encabezado azul marino, filas alternadas, bordes suaves, panel congelado, autofiltro y ancho automático).
    hojas_lista: lista de tuplas (nombre_hoja, headers, rows)
    """
    import io
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    first = True
    fill_hdr = PatternFill(start_color="0F294A", end_color="0F294A", fill_type="solid")
    fill_zebra = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    font_hdr = Font(name="Calibri", size=10.5, bold=True, color="FFFFFF")
    font_cell = Font(name="Calibri", size=10, color="0F172A")
    side_thin = Side(border_style="thin", color="CBD5E1")
    border_cell = Border(left=side_thin, right=side_thin, top=side_thin, bottom=side_thin)
    align_hdr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    align_cell = Alignment(horizontal="left", vertical="center")

    usados = set()
    for nombre_raw, headers, rows in hojas_lista:
        clean_name = re.sub(r"[\\/*?:\[\]]", "_", str(nombre_raw or "Hoja")).strip()[:31] or "Hoja"
        base_n = clean_name
        suf = 2
        while clean_name in usados:
            clean_name = f"{base_n[:28]}_{suf}"
            suf += 1
        usados.add(clean_name)

        ws = wb.active if first else wb.create_sheet(title=clean_name)
        if first:
            ws.title = clean_name
            first = False

        ws.append(list(headers))
        ws.row_dimensions[1].height = 26
        for c_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=c_idx)
            cell.fill = fill_hdr
            cell.font = font_hdr
            cell.alignment = align_hdr
            cell.border = border_cell

        if rows:
            for r_i, row_vals in enumerate(rows, start=2):
                safe_row = [("" if v is None else v) for v in row_vals]
                ws.append(safe_row)
                for c_idx in range(1, len(headers) + 1):
                    cell = ws.cell(row=r_i, column=c_idx)
                    cell.font = font_cell
                    cell.alignment = align_cell
                    cell.border = border_cell
                    if r_i % 2 == 1:
                        cell.fill = fill_zebra

        ws.freeze_panes = "A2"
        if headers:
            last_col = get_column_letter(len(headers))
            last_row = max(1, len(rows) + 1)
            ws.auto_filter.ref = f"A1:{last_col}{last_row}"
            for c_idx, h_val in enumerate(headers, start=1):
                max_len = len(str(h_val or ""))
                for row_vals in rows[:200]:
                    if c_idx - 1 < len(row_vals) and row_vals[c_idx - 1] is not None:
                        max_len = max(max_len, len(str(row_vals[c_idx - 1])))
                ws.column_dimensions[get_column_letter(c_idx)].width = min(46, max(12, max_len + 3))

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()


def _preparar_filas_telemetria_excel(tel_rows, balizas_map):
    headers = [
        "ID Trama", "Recibido (UTC)", "Hora Trama", "Baliza / Nodo ID", "Cód. Equipo", "Equipo",
        "Área", "Sala", "Perfil", "Estado",
        "V-L1 (V)", "V-L2 (V)", "V-L3 (V)", "V Prom (V)", "Desb. V (%)",
        "I-L1 (A)", "I-L2 (A)", "I-L3 (A)", "I Prom (A)", "Desb. I (%)",
        "Potencia (kW)", "Factor Pot.", "Frecuencia (Hz)", "Energía Acum. (kWh)",
        "Horómetro (hrs)", "Arranques/h", "Vibración RMS (mm/s)",
        "PT100-1 / T. Motor-Agua (°C)", "PT100-2 / T. PCB (°C)",
        "Temp. Tablero (°C)", "Humedad Tablero (%)", "Punto Rocío (°C)",
        "pH", "ORP (mV)", "Conductividad (µS/cm)", "TDS (ppm)", "LSI", "RSI",
        "Corrosión LPR (mpy)", "Picadura", "Dosis CH1/CH2/CH3 (mL)", "Salidas Activas", "Modo Control",
        "ΔP (bar)", "Fouling (mbar/d)", "Días a CIP", "Diagnóstico EC-Diff",
        "VFD / Modbus / BLE", "Alertas"
    ]
    rows = []
    for t in tel_rows:
        bid_u = str(t.get("baliza_id") or "").strip().upper()
        b_cfg = balizas_map.get(bid_u)
        m_hw = db.normalizar_modo_hardware(
            (b_cfg or {}).get("modo_hardware"), bid_u, t.get("perfil_equipo", "")
        )
        ph_v = orp_v = ec_v = tds_v = lsi_v = rsi_v = ""
        if m_hw == "ec_hydro":
            hd = db.parsear_datos_ec_hydro(t, baliza_cfg=b_cfg)
            ph_v = hd["ph"] if hd["ph"] is not None else ""
            orp_v = hd["orp_mv"] if hd["orp_mv"] is not None else ""
            ec_v = hd["ec_us_cm"] if hd["ec_us_cm"] is not None else ""
            tds_v = hd["tds_ppm"] if hd["tds_ppm"] is not None else ""
            if hd.get("lsi_info"):
                lsi_v = hd["lsi_info"]["lsi"]
                rsi_v = hd["lsi_info"]["rsi"]

        mb = t.get("modbus_data") or {}
        mb_str = " | ".join(f"{k}: {v}" for k, v in mb.items()) if isinstance(mb, dict) and mb else ""
        als = t.get("alertas") or []
        al_str = " ; ".join(str(x) for x in als) if isinstance(als, list) and als else ""

        rows.append([
            t.get("id", ""), t.get("recibido_en", ""), t.get("timestamp", ""),
            t.get("baliza_id", ""), t.get("codigo_equipo", ""), t.get("equipo", ""),
            t.get("area", ""), t.get("sala", ""), t.get("perfil_equipo", ""), t.get("estado", ""),
            t.get("v_l1_l2", 0.0), t.get("v_l2_l3", 0.0), t.get("v_l3_l1", 0.0), t.get("voltaje_prom", 0.0), t.get("desequilibrio_v_pct", 0.0),
            t.get("i_l1", 0.0), t.get("i_l2", 0.0), t.get("i_l3", 0.0), t.get("corriente_prom", 0.0), t.get("desbalance_i_pct", 0.0),
            t.get("potencia_kw", 0.0), t.get("factor_potencia", 0.0), t.get("frecuencia_hz", 60.0), t.get("kwh_acum", 0.0),
            t.get("horometro_hrs", 0.0), t.get("arranques_hr", 0), t.get("vibracion_rms", 0.0),
            t.get("pt100_1", 0.0), t.get("pt100_2", 0.0),
            t.get("temp_tablero", 0.0), t.get("humedad_tablero", 0.0), t.get("punto_rocio", 0.0),
            ph_v, orp_v, ec_v, tds_v, lsi_v, rsi_v,
            mb.get("Corrosion LPR (mpy)", ""), mb.get("Indice Picadura", ""),
            mb.get("Dosis Hoy CH1/CH2/CH3 (mL)", ""), mb.get("Salidas Activas", ""), mb.get("Modo Control", ""),
            mb.get("Delta P (bar)", ""), mb.get("Tasa Ensuciamiento (mbar/dia)", ""),
            mb.get("Dias a CIP / Cambio", ""), mb.get("Diagnostico Edge", ""),
            mb_str, al_str
        ])
    return headers, rows


def _idx_anio_actual(lista_anios):
    """Retorna el índice del año actual en lista_anios (o el último si no está)."""
    cur_y = str(datetime.now().year)
    if cur_y in lista_anios:
        return lista_anios.index(cur_y)
    return max(0, len(lista_anios) - 1)


def _match_fecha_periodo(fecha_raw, sel_year, sel_mes_num):
    """Evalúa si una fecha en formato ISO (YYYY-MM-DD...) o dd/mm/YYYY pertenece al año y mes elegidos."""
    s = str(fecha_raw or "").strip()
    if not s:
        return False
    y_str = str(sel_year).strip()
    # Formato ISO: YYYY-MM-DD o YYYY-MM-DD HH:MM
    if len(s) >= 4 and s[:4].isdigit() and (len(s) == 4 or s[4] in ("-", "/")):
        if s[:4] != y_str:
            return False
        if sel_mes_num is None:
            return True
        return len(s) >= 7 and s[5:7] == f"{int(sel_mes_num):02d}"
    # Formato latino: dd/mm/YYYY
    m_lat = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m_lat:
        if m_lat.group(3) != y_str:
            return False
        if sel_mes_num is None:
            return True
        return int(m_lat.group(2)) == int(sel_mes_num)
    return False


@st.dialog("📊 Centro de Exportación Integral (Excel .xlsx + Gráficos)", width="large")
def modal_exportar_excel():
    matriz = db.get_matriz_solicitudes()
    cfg = db.get_config()
    base_areas = list(cfg["equiposPorArea"].keys())
    anios = db.get_anios_disponibles(matriz)
    sedes_list, sede_por_area = db.get_sedes_config(cfg)

    fc1, fc2 = st.columns([1.0, 1.2])
    sel_year = fc1.selectbox("📅 Año a Exportar", anios, index=_idx_anio_actual(anios), key="exp_sel_year")
    opts_mes_exp = ["Todos (Año completo)"] + logic.NOMBRES_MESES
    sel_mes = fc2.selectbox("🗓️ Mes a Exportar", opts_mes_exp, index=0, key="exp_sel_mes")

    es_todo_anio = (sel_mes == "Todos (Año completo)")
    sel_mes_num = None if es_todo_anio else db.mes_a_numero(sel_mes)
    mes_param_db = "Todos" if es_todo_anio else sel_mes
    periodo_tag = f"{sel_year}" if es_todo_anio else f"{sel_mes}_{sel_year}"
    periodo_lbl = f"Todo el año {sel_year}" if es_todo_anio else f"{sel_mes} {sel_year}"

    # Invalidar buffer del respaldo completo si cambió el periodo elegido
    if st.session_state.get("exp_full_xlsx_period") != periodo_tag:
        st.session_state.pop("exp_full_xlsx_bytes", None)
        st.session_state.pop("exp_full_xlsx_name", None)
        st.session_state["exp_full_xlsx_period"] = periodo_tag

    st.caption(
        f"🔎 **Periodo activo de exportación:** `{periodo_lbl}` — Todos los reportes con fecha/mes se filtrarán automáticamente a este periodo "
        "(los catálogos maestros como Equipos, Fichas Técnicas, Balizas, Repuestos, Herramientas, Técnicos y Usuarios exportan el estado actual)."
    )

    # Filtrar datasets principales por Año y Mes seleccionados
    all_t_cerrados = db.get_tickets("Cerrado")
    all_fallas = db.get_historial_fallas()

    t_activos = [
        t for t in db.get_tickets("Abierto")
        if str(t.get("anio")) == str(sel_year) and (es_todo_anio or t.get("mes") == sel_mes)
    ]
    t_resueltos = [
        t for t in all_t_cerrados
        if str(t.get("anio")) == str(sel_year) and (es_todo_anio or t.get("mes") == sel_mes)
    ]
    fallas = [
        f for f in all_fallas
        if str(f.get("anio")) == str(sel_year) and (es_todo_anio or f.get("mes") == sel_mes)
    ]
    balizas_all = db.get_balizas_config(solo_activas=False)
    balizas_map = {str(b["baliza_id"]).strip().upper(): b for b in balizas_all}
    fichas_map = db.get_all_equipos_fichas()
    tecs_all = db.get_tecnicos_planta(solo_activos=False)
    reps_inv = db.get_repuestos_inventario()
    rep_inv_by_id = {r["id"]: r for r in reps_inv}
    rep_inv_by_cod = {(r.get("codigo") or "").strip().lower(): r for r in reps_inv}

    # Preparar datasets reutilizables entre las pestañas y el Respaldo Completo
    h1 = [
        'Código Ticket', 'Prioridad', 'Técnico Asignado', 'Fecha Ingreso', 'Hora Ingreso',
        'Sede', 'Área', 'Sala', 'Equipo', 'Cód. Equipo', 'Departamento', 'Solicitante', 'Descripción'
    ]
    r1 = [[
        t['codigo'], t.get('prioridad', 'Media'), t.get('tecnico_asignado', '') or 'Sin asignar',
        t['fecha_visual'], t['hora_visual'], sede_por_area.get(t.get('area', ''), sedes_list[0]['nombre']),
        t['area'], t['sala'], t['equipo'], t['codigo_equipo'], t['origen'], t['solicitante'], t['descripcion']
    ] for t in t_activos]

    h2 = [
        'Código Ticket', 'Prioridad', 'Mes', 'Año', 'Sede', 'Área', 'Sala', 'Equipo', 'Cód. Equipo',
        'Departamento', 'Solicitante', 'Tipo Tarea', 'Tipo Falla', 'Hora Inicio', 'Hora Fin',
        'Tiempo Total', 'Técnico', 'Acción Tomada'
    ]
    r2 = [[
        t['codigo'], t.get('prioridad', 'Media'), t['mes'], t['anio'],
        sede_por_area.get(t.get('area', ''), sedes_list[0]['nombre']),
        t['area'], t['sala'], t['equipo'], t['codigo_equipo'],
        t.get('origen', ''), t.get('solicitante', ''),
        t['tipo_tarea'], t['tipo_falla'], t.get('hora_inicio', ''), t.get('hora_fin', ''),
        t['tiempo_total'], t['tecnico'], t.get('accion_tomada', '')
    ] for t in t_resueltos]

    meses_eval = logic.NOMBRES_MESES if es_todo_anio else [sel_mes]
    h3 = ['Año', 'Mes', 'Sede', 'Área', 'Creadas', 'Resueltas', 'Pendientes', 'Prev. Prog.', 'Prev. Real.', 'Corr. Real.']
    r3 = []
    for m in meses_eval:
        for item in matriz.get(sel_year, {}).get(m, []):
            cre = item.get('creadas', 0)
            res = item.get('resueltas', 0)
            r3.append([
                sel_year, m, sede_por_area.get(item['area'], sedes_list[0]['nombre']),
                item['area'], cre, res, max(0, cre - res),
                item.get('prevProgramados', 0), item.get('prevRealizados', 0), item.get('corrRealizados', 0)
            ])

    h4 = ['Mes', 'Año', 'Sede', 'Área', 'Sala', 'Equipo', 'Cód. Equipo', 'Detalle / Falla', 'Cant. Averías', 'Tiempo Perdido (hrs)', 'Impacto']
    r4 = [[
        f['mes'], f['anio'], sede_por_area.get(f.get('area', ''), sedes_list[0]['nombre']),
        f['area'], f['sala'], f['equipo'], f['codigo_equipo'], f['detalle'], f['averias'], f['tiempo'], f['impacto']
    ] for f in fallas]

    if es_todo_anio:
        h5 = [f"Área \ Mes ({sel_year})"] + logic.NOMBRES_MESES
        r5 = []
        for area in base_areas:
            row = [area]
            for m in logic.NOMBRES_MESES:
                d = next((x for x in matriz.get(sel_year, {}).get(m, []) if x['area'] == area), {})
                prog, real = d.get('prevProgramados', 0), d.get('prevRealizados', 0)
                row.append(f"{round((real/prog)*100)}% ({real}/{prog})" if prog > 0 else "N/A")
            r5.append(row)
    else:
        h5 = [f"Área ({sel_mes} {sel_year})", "Prev. Programados", "Prev. Realizados", "Pendientes (Backlog)", "Cumplimiento (%)"]
        r5 = []
        for area in base_areas:
            d = next((x for x in matriz.get(sel_year, {}).get(sel_mes, []) if x['area'] == area), {})
            prog, real = d.get('prevProgramados', 0), d.get('prevRealizados', 0)
            r5.append([area, prog, real, max(0, prog - real), f"{round((real/prog)*100)}%" if prog > 0 else "N/A"])

    # Pre-cargar inspecciones del periodo (usadas en Control Gerencial y en Plan/Calidad)
    chks_exec = [
        x for x in db.get_checklist_ejecuciones(limite=1500)
        if str(x.get("anio")) == str(sel_year) and (es_todo_anio or x.get("mes") == sel_mes)
    ]

    tab_tkt, tab_ger, tab_iot, tab_plan, tab_all = st.tabs([
        "🎫 Tickets, Fallas y Gráficos",
        "📊 Control Gerencial y Herramientas",
        "📡 Telemetría IoT y Alarmas",
        "🗓️ Plan, Repuestos y Calidad",
        "📦 Maestros, Auditoría y Respaldo",
    ])

    # ------------------------------------------------------------------
    # TAB 1: TICKETS, FALLAS Y GRÁFICOS NATIVOS DE EXCEL (1 - 9)
    # ------------------------------------------------------------------
    with tab_tkt:
        st.markdown(f"#### 1. Reportes de Datos Principales ({periodo_lbl})")
        c1, c2 = st.columns(2)
        with c1:
            st.download_button(f"📥 1. Solicitudes Activas ({len(r1)})", charts.build_excel_buffer(h1, r1, "Activas"), f"Solicitudes_Activas_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_1")
            st.download_button(f"📥 3. Matriz Solicitudes ({periodo_lbl})", charts.build_excel_buffer(h3, r3, "Matriz_General"), f"Matriz_Solicitudes_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_3")
            st.download_button(f"📥 5. Cumplimiento PMP ({periodo_lbl})", charts.build_excel_buffer(h5, r5, "Matriz_PMP"), f"Cumplimiento_PMP_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_5")
        with c2:
            st.download_button(f"📥 2. Solicitudes Resueltas ({len(r2)})", charts.build_excel_buffer(h2, r2, "Resueltas"), f"Solicitudes_Resueltas_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_2")
            st.download_button(f"📥 4. Registro Detallado de Averías ({len(r4)})", charts.build_excel_buffer(h4, r4, "Averias"), f"Registro_Averias_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_4")

        st.markdown(f"#### 2. Reportes Visuales (Tabla + Gráfico Nativo de Excel)")
        g1, g2 = st.columns(2)
        with g1:
            hg1 = ['Mes', 'Creadas', 'Resueltas', 'Pendientes']
            rg1 = []
            for m in logic.NOMBRES_MESES:
                items = matriz.get(sel_year, {}).get(m, [])
                cre = sum(x.get('creadas', 0) for x in items)
                res = sum(x.get('resueltas', 0) for x in items)
                rg1.append([m, cre, res, max(0, cre - res)])
            st.download_button(f"📊 6. Gráfico Tendencia Mensual {sel_year}", charts.build_excel_buffer(hg1, rg1, "Tendencia", "bar", f"Tendencia Mensual {sel_year}"), f"Grafico_Tendencia_Mensual_{sel_year}.xlsx", use_container_width=True, key="exp_dl_6")

            hg3 = ['Mes', 'Prev. Prog.', 'Prev. Real.', 'Cumplimiento (%)']
            rg3 = []
            for m in logic.NOMBRES_MESES:
                items = matriz.get(sel_year, {}).get(m, [])
                prog = sum(x.get('prevProgramados', 0) for x in items)
                real = sum(x.get('prevRealizados', 0) for x in items)
                rg3.append([m, prog, real, round((real/prog)*100) if prog > 0 else 0])
            st.download_button(f"📊 8. Gráfico Tendencia Global PMP {sel_year}", charts.build_excel_buffer(hg3, rg3, "PMP_Global", "bar", f"Cumplimiento PMP {sel_year}"), f"Grafico_Tendencia_Global_PMP_{sel_year}.xlsx", use_container_width=True, key="exp_dl_8")

        with g2:
            hg2 = ['Área', 'Creadas', 'Resueltas', 'Pendientes']
            rg2 = []
            for area in base_areas:
                cre = sum(next((x.get('creadas', 0) for x in matriz.get(sel_year, {}).get(m, []) if x['area'] == area), 0) for m in meses_eval)
                res = sum(next((x.get('resueltas', 0) for x in matriz.get(sel_year, {}).get(m, []) if x['area'] == area), 0) for m in meses_eval)
                rg2.append([area, cre, res, max(0, cre - res)])
            st.download_button(f"📊 7. Gráfico Distribución por Área ({periodo_lbl})", charts.build_excel_buffer(hg2, rg2, "Por_Area", "bar", f"Distribución por Área ({periodo_lbl})"), f"Grafico_Distribucion_Area_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_7")

            hg4 = ['Mes'] + base_areas
            rg4 = []
            for m in logic.NOMBRES_MESES:
                row = [m]
                for area in base_areas:
                    d = next((x for x in matriz.get(sel_year, {}).get(m, []) if x['area'] == area), {})
                    prog, real = d.get('prevProgramados', 0), d.get('prevRealizados', 0)
                    row.append(round((real/prog)*100) if prog > 0 else 0)
                rg4.append(row)
            st.download_button(f"📈 9. Gráfica Líneas Evolución PMP {sel_year}", charts.build_excel_buffer(hg4, rg4, "Lineas_PMP", "line", f"Evolución PMP por Área {sel_year}"), f"Grafica_Lineas_PMP_{sel_year}.xlsx", use_container_width=True, key="exp_dl_9")

    # ------------------------------------------------------------------
    # TAB 2: CONTROL GERENCIAL Y HERRAMIENTAS (10 - 19)
    # ------------------------------------------------------------------
    with tab_ger:
        # 2.1 Costos y Presupuesto
        res_costos = db.calcular_resumen_costos(sel_year, mes=mes_param_db, area="Todas")
        pres_info = res_costos.get("presupuesto") or {}
        moneda_lbl = pres_info.get("moneda", "USD")
        simb_mon = pres_info.get("simbolo", "$")
        tarifa_def_c = float(pres_info.get("tarifa_default") or 25.0)

        h_pres = [
            "Mes", f"Presupuesto ({moneda_lbl})", f"Gasto Real ({moneda_lbl})",
            f"Variación / Saldo ({moneda_lbl})", "% Ejecución",
            f"Presupuesto Acum. ({moneda_lbl})", f"Gasto Acum. ({moneda_lbl})"
        ]
        r_pres = []
        tot_p_m = 0.0
        tot_g_m = 0.0
        for mr in res_costos.get("mensual_rows", []):
            p_v = float(mr.get("Presupuesto") or 0.0)
            g_v = float(mr.get("Gasto Real") or 0.0)
            if not es_todo_anio and mr.get("Mes") != sel_mes:
                continue
            tot_p_m += p_v
            tot_g_m += g_v
            pct_ej = round((g_v / p_v) * 100.0, 1) if p_v > 0 else 0.0
            r_pres.append([
                mr.get("Mes", ""), round(p_v, 2), round(g_v, 2),
                round(p_v - g_v, 2), pct_ej,
                round(float(mr.get("Presupuesto Acum.") or 0.0), 2),
                round(float(mr.get("Gasto Acum.") or 0.0), 2),
            ])
        if len(r_pres) > 1:
            r_pres.append([
                "TOTAL", round(tot_p_m, 2), round(tot_g_m, 2),
                round(tot_p_m - tot_g_m, 2),
                round((tot_g_m / tot_p_m) * 100.0, 1) if tot_p_m > 0 else 0.0,
                round(tot_p_m, 2), round(tot_g_m, 2),
            ])

        h_cost_cat = ["Dimensión", "Concepto", f"Monto ({moneda_lbl})", "% del Total"]
        r_cost_cat = []
        gasto_tot_per = float(res_costos.get("gasto_periodo") or 0.0)
        for k_c, v_c in sorted((res_costos.get("por_categoria") or {}).items(), key=lambda kv: -kv[1]):
            r_cost_cat.append(["Categoría", k_c, round(v_c, 2), round((v_c / gasto_tot_per) * 100.0, 1) if gasto_tot_per > 0 else 0.0])
        for k_t, v_t in (res_costos.get("por_tipo") or {}).items():
            r_cost_cat.append(["Tipo Tarea", k_t, round(v_t, 2), round((v_t / gasto_tot_per) * 100.0, 1) if gasto_tot_per > 0 else 0.0])
        for k_a, v_a in (res_costos.get("por_area") or []):
            r_cost_cat.append(["Área", k_a, round(v_a, 2), round((v_a / gasto_tot_per) * 100.0, 1) if gasto_tot_per > 0 else 0.0])
        for k_e, v_e in (res_costos.get("por_equipo") or []):
            r_cost_cat.append(["Top Equipo", k_e, round(v_e, 2), round((v_e / gasto_tot_per) * 100.0, 1) if gasto_tot_per > 0 else 0.0])

        h_cost_lib = ["Fecha", "Mes", "Sede", "Área", "Equipo", "Categoría", "Tipo", "Referencia", "Detalle", f"Monto ({moneda_lbl})"]
        r_cost_lib = [[
            x.get("Fecha", ""), x.get("Mes", ""),
            sede_por_area.get(x.get("Área", ""), sedes_list[0]["nombre"]),
            x.get("Área", ""), x.get("Equipo", ""), x.get("Categoría", ""),
            x.get("Tipo", ""), x.get("Referencia", ""), x.get("Detalle", ""),
            round(float(x.get("Monto") or 0.0), 2),
        ] for x in res_costos.get("libro", [])]

        gastos_dir_rows = db.get_gastos_mantenimiento(anio=sel_year, mes=mes_param_db, limite=2000)
        h_gdir = [
            "ID", "Fecha", "Año", "Mes", "Sede", "Área", "Cód. Equipo", "Equipo",
            "Categoría", "Tipo Tarea", "Proveedor", "Factura", "OT Código", "Descripción",
            f"Monto ({moneda_lbl})", "Usuario"
        ]
        r_gdir = [[
            g.get("id", ""), g.get("fecha", ""), g.get("anio", ""), g.get("mes", ""),
            sede_por_area.get(g.get("area", ""), sedes_list[0]["nombre"]),
            g.get("area", ""), g.get("codigo_equipo", ""), g.get("equipo", ""),
            g.get("categoria", ""), g.get("tipo_tarea", ""), g.get("proveedor", ""),
            g.get("factura", ""), g.get("ot_codigo", ""), g.get("descripcion", ""),
            round(float(g.get("monto") or 0.0), 2), g.get("usuario", "")
        ] for g in gastos_dir_rows]

        # 2.2 KPIs Gerenciales de Confiabilidad y Gestión
        meta_mttr_g = db.get_meta_mttr("GLOBAL")
        h_kpi_ger = [
            "Año", "Mes", "Disponibilidad (%)", "MTBF (hrs)", "MTTR (hrs)", "Meta MTTR (hrs)",
            "MTTF (hrs)", "Cumplimiento PMP (%)", "Backlog (OT)", "% Preventivo",
            "% Correctivo", "% Mejora", "Score Preventivo (%)", "Score MTTR (%)", "Desempeño General (%)"
        ]
        r_kpi_ger = []
        for m_k in meses_eval:
            mej_m = sum(
                1 for t in all_t_cerrados
                if str(t.get("anio")) == str(sel_year) and t.get("mes") == m_k and (t.get("tipo_tarea") or "").strip() == "Mejora"
            )
            kp = logic.calcular_kpis_visor(matriz, all_fallas, sel_year, m_k, meta_mttr_g, mejoras_realizadas=mej_m)
            r_kpi_ger.append([
                sel_year, m_k,
                kp.get("disponibilidad", 100.0),
                kp.get("mtbf") if kp.get("mtbf") is not None else "N/A",
                kp.get("mttr", 0.0),
                round(float(meta_mttr_g), 2),
                kp.get("mttf") if kp.get("mttf") is not None else "N/A",
                kp.get("pmp", 0.0),
                kp.get("backlog", 0),
                kp.get("prev_pct", 0.0),
                kp.get("corr_pct", 0.0),
                kp.get("mej_pct", 0.0),
                kp.get("score_prev", 0.0),
                kp.get("score_mttr", 0.0),
                kp.get("desempeno_general", 0.0),
            ])

        # 2.3 Desempeño y Carga de Personal Técnico
        carga_abierta = db.get_ots_abiertas_por_tecnico(anio=sel_year, mes=mes_param_db)
        carga_map = {c_o["Técnico"].strip().lower(): c_o for c_o in carga_abierta}
        h_desemp_tec = [
            "Código Emp.", "Técnico", "Especialidad", "Turno", "Estado",
            "Tickets Abiertos", "PMs Pendientes", "Total Sin Cerrar",
            "OTs Cerradas (Periodo)", "Checklists / Inspecciones",
            "Horas Trabajadas (OT)", f"Tarifa/Hora ({moneda_lbl})", f"Costo Mano Obra Est. ({moneda_lbl})",
            "Certificaciones Vigentes", "Ausencias Programadas"
        ]
        r_desemp_tec = []
        for t_p in tecs_all:
            tn_low = (t_p["nombre"] or "").strip().lower()
            c_info = carga_map.get(tn_low, {})
            ots_c_t = [
                tk for tk in t_resueltos
                if tn_low and (tn_low in (tk.get("tecnico") or "").strip().lower() or (tk.get("tecnico") or "").strip().lower() in tn_low and (tk.get("tecnico") or "").strip())
            ]
            hrs_t = round(sum(db._parse_horas_decimal_costos(tk.get("tiempo_total", "")) for tk in ots_c_t), 2)
            chks_t = sum(
                1 for ck in chks_exec
                if tn_low and (tn_low in (ck.get("tecnico") or "").strip().lower() or (ck.get("tecnico") or "").strip().lower() in tn_low and (ck.get("tecnico") or "").strip())
            )
            tar_t = float(t_p.get("tarifa_hora") or 0.0)
            tar_ef = tar_t if tar_t > 0 else tarifa_def_c
            r_desemp_tec.append([
                t_p.get("codigo_empleado", ""), t_p["nombre"], t_p.get("especialidad", ""),
                t_p.get("turno", ""), "Activo" if t_p.get("activo") else "Inactivo",
                int(c_info.get("Tickets Abiertos", 0)), int(c_info.get("PMs Pendientes", 0)),
                int(c_info.get("Total Sin Cerrar", 0)),
                len(ots_c_t), chks_t, hrs_t, round(tar_ef, 2), round(hrs_t * tar_ef, 2),
                len(t_p.get("certificaciones") or []), len(t_p.get("ausencias") or [])
            ])

        # 2.4 Comparativo por Sede / Multi-Planta
        h_sedes = [
            "Sede / Planta", "Ciudad", "Áreas Asignadas", "Cant. Equipos",
            "Tickets Creados", "Tickets Resueltos", "Tickets Pendientes",
            "Prev. Programados", "Prev. Realizados", "Cumplimiento PMP (%)",
            "Averías", "Horas Parada", f"Gasto Real Periodo ({moneda_lbl})"
        ]
        r_sedes = []
        for sd in sedes_list:
            s_nom = sd["nombre"]
            areas_sd = [a for a in base_areas if sede_por_area.get(a) == s_nom]
            areas_sd_set = set(areas_sd)
            n_eq_sd = sum(len(cfg.get("equiposPorArea", {}).get(a, [])) for a in areas_sd)
            cre_sd = res_sd = pp_sd = pr_sd = 0
            for m_s in meses_eval:
                for it_m in matriz.get(sel_year, {}).get(m_s, []):
                    if it_m.get("area") in areas_sd_set:
                        cre_sd += int(it_m.get("creadas", 0))
                        res_sd += int(it_m.get("resueltas", 0))
                        pp_sd += int(it_m.get("prevProgramados", 0))
                        pr_sd += int(it_m.get("prevRealizados", 0))
            av_sd = sum(int(f.get("averias", 1)) for f in fallas if f.get("area") in areas_sd_set)
            hp_sd = round(sum(float(f.get("tiempo", 0.0)) for f in fallas if f.get("area") in areas_sd_set), 2)
            g_sd = round(sum(float(x.get("Monto") or 0.0) for x in res_costos.get("libro", []) if x.get("Área") in areas_sd_set), 2)
            pmp_sd = round((pr_sd / pp_sd) * 100.0, 1) if pp_sd > 0 else 0.0
            r_sedes.append([
                s_nom, sd.get("ciudad", ""), ", ".join(areas_sd), n_eq_sd,
                cre_sd, res_sd, max(0, cre_sd - res_sd),
                pp_sd, pr_sd, pmp_sd, av_sd, hp_sd, g_sd
            ])

        # 2.5 Fichas Técnicas de Máquinas y Horómetros de Uso
        h_fichas = [
            "Sede", "Área", "Sala", "Equipo", "Código Equipo", "Estado Operativo", "Criticidad (ABC)",
            "Marca", "Modelo", "N° Serie", "Año Fab.", "Potencia", "Proveedor",
            "Fecha Compra", "Garantía Hasta", f"Valor Reposición ({moneda_lbl})", "Vida Útil (años)",
            "Unidad Uso", "Lectura Uso Actual", "Intervalo PM Uso", "Último PM Uso",
            "Calibraciones / Certif.", "Subcomponentes", "Notas", "Última Actualización"
        ]
        r_fichas = []
        for a_k, eqs_l in cfg.get("equiposPorArea", {}).items():
            s_a = sede_por_area.get(a_k, sedes_list[0]["nombre"])
            for e_o in eqs_l:
                ekey = db.make_equipo_ficha_key(a_k, e_o.get("nombre", ""), e_o.get("codigo", ""))
                fi = fichas_map.get(ekey) or {}
                cals_s = " | ".join(
                    f"{c_i.get('nombre','')} (vence {c_i.get('vencimiento','')})"
                    for c_i in (fi.get("calibraciones") or [])
                )
                subs_s = " | ".join(
                    f"{s_i.get('nombre','')} [{s_i.get('estado','Operando')}]"
                    for s_i in (fi.get("subcomponentes") or [])
                )
                r_fichas.append([
                    s_a, a_k, e_o.get("sala", ""), e_o.get("nombre", ""), e_o.get("codigo", ""),
                    fi.get("estado_operativo", "Operando"), fi.get("criticidad", "B"),
                    fi.get("marca", ""), fi.get("modelo", ""), fi.get("num_serie", ""),
                    fi.get("anio_fabricacion", ""), fi.get("potencia", ""), fi.get("proveedor", ""),
                    fi.get("fecha_compra", ""), fi.get("fecha_garantia", ""),
                    round(float(fi.get("valor_reposicion") or 0.0), 2), int(fi.get("vida_util_anios") or 10),
                    fi.get("unidad_uso", "hrs"), round(float(fi.get("lectura_uso_actual") or 0.0), 2),
                    round(float(fi.get("intervalo_pm_uso") or 250.0), 2), round(float(fi.get("ultima_lectura_pm_uso") or 0.0), 2),
                    cals_s, subs_s, fi.get("notas", ""), fi.get("ultima_actualizacion", "")
                ])

        horo_logs = [
            h_l for h_l in db.get_lecturas_uso_maquina(limite=2000)
            if _match_fecha_periodo(h_l.get("fecha", ""), sel_year, sel_mes_num)
        ]
        h_horo = ["ID", "Fecha", "Sede", "Área", "Cód. Equipo", "Equipo", "Lectura Anterior", "Lectura Nueva", "Delta Uso", "Unidad", "Técnico", "Observaciones"]
        r_horo = [[
            hl.get("id", ""), hl.get("fecha", ""),
            sede_por_area.get(hl.get("area", ""), sedes_list[0]["nombre"]),
            hl.get("area", ""), hl.get("codigo_equipo", ""), hl.get("equipo", ""),
            round(float(hl.get("lectura_anterior") or 0.0), 2),
            round(float(hl.get("lectura_nueva") or 0.0), 2),
            round(float(hl.get("delta_uso") or 0.0), 2),
            hl.get("unidad", "hrs"), hl.get("tecnico", ""), hl.get("observaciones", "")
        ] for hl in horo_logs]

        # 2.6 Inventario y Movimientos de Herramientas (Pañol)
        herr_inv = db.get_herramientas_inventario()
        h_herr = [
            "Código", "Nombre", "Categoría", "Marca / Modelo", "N° Serie", "Ubicación",
            "Estado", "Técnico Asignado", "Fecha Asignación", "Requiere Calibración",
            "Fecha Calibración", "Vencimiento Calibración", "Notas"
        ]
        r_herr = [[
            hr.get("codigo", ""), hr.get("nombre", ""), hr.get("categoria", ""),
            hr.get("marca_modelo", ""), hr.get("num_serie", ""), hr.get("ubicacion", ""),
            hr.get("estado", ""), hr.get("tecnico_asignado", ""), hr.get("fecha_asignacion", ""),
            "Sí" if hr.get("requiere_calibracion") else "No",
            hr.get("fecha_calibracion", ""), hr.get("vencimiento_calibracion", ""), hr.get("notas", "")
        ] for hr in herr_inv]

        herr_movs = [
            hm for hm in db.get_herramientas_movimientos(limite=2000)
            if _match_fecha_periodo(hm.get("fecha", ""), sel_year, sel_mes_num)
        ]
        h_hmov = ["ID", "Fecha", "Acción", "Código Herr.", "Herramienta", "Técnico", "OT Referencia", "Usuario", "Nota"]
        r_hmov = [[
            hm.get("id", ""), hm.get("fecha", ""), hm.get("accion", ""),
            hm.get("codigo_herramienta", ""), hm.get("nombre_herramienta", ""),
            hm.get("tecnico", ""), hm.get("ot_referencia", ""), hm.get("usuario", ""), hm.get("nota", "")
        ] for hm in herr_movs]

        st.markdown(f"#### 💰 Control de Costos y Presupuesto ({periodo_lbl} • {moneda_lbl})")
        cg1, cg2 = st.columns(2)
        buf_pres_multi = _build_excel_multihoja_buffer([
            ("Presupuesto_vs_Real", h_pres, r_pres),
            ("Resumen_Categorias", h_cost_cat, r_cost_cat),
            ("Libro_Costos_Detalle", h_cost_lib, r_cost_lib),
        ])
        cg1.download_button(
            f"📥 10. Presupuesto vs. Gasto Real ({simb_mon}{gasto_tot_per:,.2f} • 3 hojas)",
            buf_pres_multi,
            f"Presupuesto_y_Costos_{periodo_tag}.xlsx",
            type="primary",
            use_container_width=True,
            key="exp_dl_pres"
        )
        cg2.download_button(
            f"📥 11. Libro Consolidado de Costos ({len(r_cost_lib)} registros)",
            charts.build_excel_buffer(h_cost_lib, r_cost_lib, "Libro_Costos"),
            f"Libro_Costos_Mantenimiento_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_cost_lib"
        )
        st.download_button(
            f"📥 12. Gastos Directos y Facturas Externas ({len(r_gdir)})",
            charts.build_excel_buffer(h_gdir, r_gdir, "Gastos_Directos"),
            f"Gastos_Directos_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_gdir"
        )

        st.markdown(f"#### 📊 KPIs Gerenciales, Personal Técnico y Sedes ({periodo_lbl})")
        kp1, kp2 = st.columns(2)
        kp1.download_button(
            f"📥 13. KPIs Confiabilidad y Gestión ({len(r_kpi_ger)} mes/es)",
            charts.build_excel_buffer(h_kpi_ger, r_kpi_ger, "KPIs_Gerenciales"),
            f"KPIs_Gerenciales_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_kpis_ger"
        )
        kp2.download_button(
            f"📥 14. Desempeño y Carga de Personal ({len(r_desemp_tec)} técnicos)",
            charts.build_excel_buffer(h_desemp_tec, r_desemp_tec, "Desempeno_Tecnicos"),
            f"Desempeno_Personal_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_desemp_tec"
        )
        st.download_button(
            f"📥 15. Comparativo por Sede / Multi-Planta ({len(r_sedes)} sede/s)",
            charts.build_excel_buffer(h_sedes, r_sedes, "Comparativo_Sedes"),
            f"Comparativo_Sedes_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_sedes"
        )

        st.markdown("#### 🏭 Control de Máquinas y 🧰 Control de Herramientas")
        mh1, mh2 = st.columns(2)
        mh1.download_button(
            f"📥 16. Fichas Técnicas de Máquinas ({len(r_fichas)} equipos)",
            charts.build_excel_buffer(h_fichas, r_fichas, "Fichas_Maquinas"),
            "Fichas_Tecnicas_Maquinas.xlsx",
            use_container_width=True,
            key="exp_dl_fichas"
        )
        mh2.download_button(
            f"📥 17. Historial de Horómetros / Uso ({len(r_horo)} lecturas)",
            charts.build_excel_buffer(h_horo, r_horo, "Horometros_Uso"),
            f"Historial_Horometros_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_horo"
        )
        mh1.download_button(
            f"📥 18. Inventario de Herramientas ({len(r_herr)} ítems)",
            charts.build_excel_buffer(h_herr, r_herr, "Herramientas_Stock"),
            "Inventario_Herramientas.xlsx",
            use_container_width=True,
            key="exp_dl_herr"
        )
        mh2.download_button(
            f"📥 19. Movimientos de Pañol ({len(r_hmov)} registros)",
            charts.build_excel_buffer(h_hmov, r_hmov, "Herramientas_Movs"),
            f"Movimientos_Herramientas_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_hmov"
        )

    # ------------------------------------------------------------------
    # TAB 3: TELEMETRÍA IOT (BALIZAS, EC-AIR, EC-HYDRO) Y ALARMAS (20 - 24)
    # ------------------------------------------------------------------
    with tab_iot:
        st.markdown(f"#### 📡 Telemetría en Vivo e Histórica ({periodo_lbl})")
        opts_blz_exp = {"ALL": f"Todas las balizas y sensores ({len(balizas_all)})"}
        for b in balizas_all:
            opts_blz_exp[b["baliza_id"]] = f"{b['equipo']} [{b['baliza_id']}] — {b['area']}"
        ic1, ic2 = st.columns([2.1, 0.9])
        sel_blz_exp = ic1.selectbox(
            "Filtrar equipo / nodo IoT",
            list(opts_blz_exp.keys()),
            format_func=lambda k: opts_blz_exp[k],
            key="exp_tel_blz_sel"
        )
        lim_tel_exp = ic2.selectbox("Máx. lecturas", [200, 500, 1000, 2500, 5000], index=1, key="exp_tel_lim")

        tel_rows = db.get_telemetria_export(
            baliza_id=None if sel_blz_exp == "ALL" else sel_blz_exp,
            limite=int(lim_tel_exp),
            anio=sel_year,
            mes_num=sel_mes_num,
        )
        h_tel, r_tel = _preparar_filas_telemetria_excel(tel_rows, balizas_map)
        fname_tel = f"Telemetria_IoT_Todas_{periodo_tag}.xlsx" if sel_blz_exp == "ALL" else f"Telemetria_IoT_{sel_blz_exp}_{periodo_tag}.xlsx"

        # Catálogo de balizas y jerarquía Padre -> Hijo
        h_blz = [
            "Baliza / Nodo ID", "Baliza Padre", "Equipo", "Cód. Equipo", "Área", "Sala",
            "Arquitectura Hardware", "Perfil", "Voltaje Nom. (V)", "CT Ratio",
            "Marca VFD", "Slave ID", "Dureza Ca²⁺ (mg/L)", "Alcalinidad (mg/L)",
            "Config. EC-Dose / EC-Diff",
            "Intervalo PM (hrs)", "Horómetro Base", "Módulos Activos", "Demo"
        ]
        r_blz = []
        for b in balizas_all:
            mods_on = ", ".join(k for k, v in (b.get("modulos") or {}).items() if v)
            dc_exp = b.get("dose_config") or {}
            mh_exp = b.get("modo_hardware", "baliza_cableada")
            if mh_exp == "ec_dose":
                chs_on = [c_t for c_t, k_t in [("CH1", "ch1_activo"), ("CH2", "ch2_activo"), ("CH3", "ch3_activo")] if dc_exp.get(k_t, True)]
                cfg_extra = f"Canales: {'+'.join(chs_on) or 'Ninguno'} | LPR: {'Sí' if dc_exp.get('lpr_activo', True) else 'No'}"
            elif mh_exp == "ec_diff":
                cfg_extra = f"{dc_exp.get('diff_variante', 'Tri-Clamp')} | CIP: {dc_exp.get('diff_cip_bar', 1.2):.2f} bar"
            else:
                cfg_extra = ""
            r_blz.append([
                b["baliza_id"], b.get("baliza_padre_id") or "Independiente",
                b["equipo"], b.get("codigo_equipo", ""), b["area"], b.get("sala", ""),
                db.MODOS_HARDWARE_BALIZA.get(mh_exp, {}).get("corto", mh_exp),
                b.get("perfil_equipo", ""), b.get("voltaje_nom", 480.0), b.get("ct_ratio", ""),
                b.get("vfd_marca", "ninguno"), b.get("modbus_slave_id", 1),
                b.get("agua_dureza_ca", 120.0), b.get("agua_alcalinidad", 110.0),
                cfg_extra,
                b.get("pm_intervalo_hrs", 2000.0), b.get("horometro_base", 0.0),
                mods_on, "Sí" if b.get("es_demo", 0) == 1 else "No"
            ])

        # Datasets dedicados para KPIs Ósmosis BWT (EC-Diff) y Control Químico (Hydro + Dose)
        h_osm_exp = [
            "Recibido (UTC)", "Nodo ID", "Estado", "Potencia (kW)", "Temp. Agua (°C)",
            "ΔP Medida (bar)", "ΔP Norm. 20 °C (bar)", "Presión HP (bar)", "Presión LP (bar)",
            "Fouling Rate (mbar/d)", "Días a CIP", "Caudal Permeado (L/h)", "Caudal Alim. (L/h)",
            "Recuperación WCF (%)", "SEC (kWh/m³)", "Diagnóstico Edge"
        ]
        r_osm_exp = []
        h_hd_exp = [
            "Recibido (UTC)", "Nodo ID", "Perfil", "Estado", "Temp. Agua (°C)",
            "pH", "ORP (mV)", "Conductividad (µS/cm)", "TDS (ppm)", "LSI",
            "Corrosión LPR (mpy)", "Picadura", "Dosis CH1/CH2/CH3 (mL)",
            "Salidas Activas", "Modo Control", "Flujo OK", "Tanques OK (1/2/3)"
        ]
        r_hd_exp = []
        for t in tel_rows:
            bid_u = str(t.get("baliza_id") or "").strip().upper()
            perf_l = str(t.get("perfil_equipo") or "").strip().lower()
            mb = t.get("modbus_data") or {}
            if not isinstance(mb, dict):
                mb = {}
            if bid_u.startswith(("EC-DIFF", "EC-FLOW")) or perf_l in ("ec_diff", "ec_flow", "osmosis"):
                dp_v = modulo_kpi_osmosis._to_float(mb.get("Delta P (bar)"))
                tc_v = modulo_kpi_osmosis._to_float(t.get("pt100_1"))
                dp_n = modulo_kpi_osmosis.normalize_dp_20c(dp_v, tc_v)
                qp_v = modulo_kpi_osmosis._to_float(mb.get("Caudal Permeado (L/h)") or mb.get("Caudal (L/h)"))
                qf_v = modulo_kpi_osmosis._to_float(mb.get("Caudal Alimentacion (L/h)"))
                kw_v = modulo_kpi_osmosis._to_float(t.get("potencia_kw"))
                wcf_v = round((qp_v / qf_v) * 100.0, 1) if (pd.notna(qp_v) and pd.notna(qf_v) and qf_v > 0) else ""
                sec_v = round(kw_v / (qp_v / 1000.0), 2) if (pd.notna(kw_v) and pd.notna(qp_v) and qp_v > 50) else ""
                r_osm_exp.append([
                    t.get("recibido_en", ""), bid_u, t.get("estado", ""), t.get("potencia_kw", ""),
                    t.get("pt100_1", ""), mb.get("Delta P (bar)", ""),
                    round(dp_n, 3) if pd.notna(dp_n) else "",
                    mb.get("Presion Entrada HP (bar)", ""), mb.get("Presion Salida LP (bar)", ""),
                    mb.get("Tasa Ensuciamiento (mbar/dia)", ""), mb.get("Dias a CIP / Cambio", ""),
                    mb.get("Caudal Permeado (L/h)", ""), mb.get("Caudal Alimentacion (L/h)", ""),
                    wcf_v, sec_v, mb.get("Diagnostico Edge", "")
                ])
            if bid_u.startswith(("EC-HYDRO", "EC-DOSE")) or perf_l in ("ec_hydro", "ec_dose"):
                r_hd_exp.append([
                    t.get("recibido_en", ""), bid_u, perf_l, t.get("estado", ""), t.get("pt100_1", ""),
                    mb.get("pH", mb.get("pH Agua", "")), mb.get("ORP (mV)", mb.get("ORP (Redox)", "")),
                    mb.get("Conductividad (uS/cm)", mb.get("Conductividad", "")),
                    mb.get("TDS (ppm)", mb.get("TDS", "")), mb.get("LSI", ""),
                    mb.get("Corrosion LPR (mpy)", ""), mb.get("Indice Picadura", ""),
                    mb.get("Dosis Hoy CH1/CH2/CH3 (mL)", ""), mb.get("Salidas Activas", ""),
                    mb.get("Modo Control", ""), mb.get("Flujo OK", ""), mb.get("Tanques OK (1/2/3)", "")
                ])

        # Centro de Alarmas filtrado por Año y Mes
        alertas_exp = [
            a for a in db.get_alertas_automaticas_live(solo_activas=False, limite=2000)
            if _match_fecha_periodo(a.get("timestamp", ""), sel_year, sel_mes_num)
        ]
        h_al = ["ID", "Fecha / Hora", "Estado", "Severidad", "Tipo / Origen", "Referencia", "Título", "Detalle", "Canal"]
        r_al = [[
            a.get("id", ""), a.get("timestamp", ""), a.get("estado", ""), a.get("severidad", ""),
            a.get("tipo", ""), a.get("referencia", ""), a.get("titulo", ""), a.get("detalle", ""), a.get("canal_enviado", "")
        ] for a in alertas_exp]

        it1, it2 = st.columns(2)
        it1.download_button(
            f"📥 20. Telemetría IoT ({len(r_tel)} lecturas)",
            charts.build_excel_buffer(h_tel, r_tel, "Telemetria_IoT"),
            fname_tel,
            type="primary",
            use_container_width=True,
            key="exp_dl_tel"
        )
        it2.download_button(
            f"📥 21. Centro de Alarmas ({len(r_al)} alertas)",
            charts.build_excel_buffer(h_al, r_al, "Alarmas"),
            f"Centro_de_Alarmas_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_al"
        )
        st.download_button(
            f"📥 22. Catálogo de Balizas, EC-Air, EC-Hydro, EC-Dose y EC-Diff ({len(r_blz)} dispositivos)",
            charts.build_excel_buffer(h_blz, r_blz, "Balizas_IoT"),
            "Catalogo_Balizas_IoT.xlsx",
            use_container_width=True,
            key="exp_dl_blz"
        )
        it3, it4 = st.columns(2)
        it3.download_button(
            f"💧 23. KPIs Ósmosis BWT / EC-Diff ({len(r_osm_exp)} lecturas)",
            charts.build_excel_buffer(h_osm_exp, r_osm_exp, "KPIs_Osmosis_BWT"),
            f"KPIs_Osmosis_BWT_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_osm"
        )
        it4.download_button(
            f"🧪 24. Control Químico Hydro + Dose ({len(r_hd_exp)} lecturas)",
            charts.build_excel_buffer(h_hd_exp, r_hd_exp, "Control_Quimico_HD"),
            f"Control_Quimico_Hydro_Dose_{periodo_tag}.xlsx",
            use_container_width=True,
            key="exp_dl_hd"
        )

    # ------------------------------------------------------------------
    # TAB 4: PLAN PREVENTIVO, PRODUCCIÓN, REPUESTOS, INSPECCIONES Y RCA (25 - 33)
    # ------------------------------------------------------------------
    with tab_plan:
        items_plan_y = db.get_plan_items(sel_year)
        items_plan_filt = items_plan_y if es_todo_anio else [it for it in items_plan_y if it.get("mes") == sel_mes]
        bloq_prod_filt = [
            b for b in db.get_produccion_bloqueos_anio(sel_year)
            if es_todo_anio or b.get("mes") == sel_mes
        ]
        cambios_pm = db.get_solicitudes_cambio_pm(anio=sel_year, mes=None if es_todo_anio else sel_mes)
        reps_bajos = [r for r in reps_inv if r["stock_actual"] <= r["stock_minimo"]]
        reps_movs = [
            m for m in db.get_repuestos_movimientos(limite=2000)
            if _match_fecha_periodo(m.get("fecha", ""), sel_year, sel_mes_num)
        ]
        rcas_all = [
            r for r in db.get_analisis_rca(limite=1000)
            if _match_fecha_periodo(r.get("fecha", ""), sel_year, sel_mes_num)
        ]

        h_blq = ["Año", "Mes", "Fecha", "Hora Inicio", "Hora Fin", "Área", "Sala", "Cód. Equipo", "Equipo", "Actividad / Lote", "Formato Origen"]
        r_blq = [[b.get("anio", ""), b.get("mes", ""), b.get("fecha", ""), b.get("hora_inicio", ""), b.get("hora_fin", ""), b.get("area", ""), b.get("sala", ""), b.get("codigo_equipo", ""), b.get("equipo", ""), b.get("actividad", ""), b.get("origen_formato", "")] for b in bloq_prod_filt]

        h_cam = ["ID", "Fecha Solicitud", "Año", "Mes", "Área", "Equipo", "Cód. Equipo", "Fecha Original", "Hora Original", "Solicitante", "Departamento", "Motivo", "Estado", "Nueva Fecha", "Resuelto Por"]
        r_cam = [[s.get("id", ""), s.get("fecha_creacion", ""), s.get("anio", ""), s.get("mes", ""), s.get("area", ""), s.get("equipo", ""), s.get("codigo_equipo", ""), s.get("fecha_actual", ""), s.get("hora_actual", ""), s.get("solicitante", ""), s.get("departamento", ""), s.get("motivo", ""), s.get("estado", ""), s.get("nueva_fecha_asignada", ""), s.get("resuelto_por", "")] for s in cambios_pm]

        h_rep = ["Código", "Nombre", "Categoría", "Unidad", "Stock Actual", "Stock Mínimo", "Estado", f"Costo Unit. ({moneda_lbl})", f"Valor Stock ({moneda_lbl})", "Ubicación", "Equipos Asociados", "Frecuencias PM"]
        r_rep = [[r["codigo"], r["nombre"], r["categoria"], r["unidad"], r["stock_actual"], r["stock_minimo"], r["estado_stock"], r["costo_unitario"], round(r["stock_actual"] * r["costo_unitario"], 2), r["ubicacion"], r["equipos_asociados"], r["frecuencias_pm"]] for r in reps_inv]

        h_mov = ["Fecha", "Tipo", "Código Rep.", "Repuesto", "Cantidad", f"Costo Unit. ({moneda_lbl})", f"Costo Total ({moneda_lbl})", "OT / Referencia", "Equipo", "Usuario", "Nota"]
        r_mov = []
        for m in reps_movs:
            c_u_m = float(m.get("costo_unitario") or 0.0)
            if c_u_m <= 0:
                r_ref = rep_inv_by_id.get(m.get("repuesto_id")) or rep_inv_by_cod.get((m.get("codigo_repuesto") or "").strip().lower())
                c_u_m = float((r_ref or {}).get("costo_unitario") or 0.0)
            qty_m = float(m.get("cantidad") or 0.0)
            r_mov.append([
                m.get("fecha", ""), m.get("tipo", ""), m.get("codigo_repuesto", ""), m.get("nombre_repuesto", ""),
                qty_m, round(c_u_m, 2), round(qty_m * c_u_m, 2),
                m.get("referencia_ot", ""), m.get("equipo", ""), m.get("usuario", ""), m.get("nota", "")
            ])

        h_chk = [
            "ID", "Fecha Ejecución", "Año", "Mes", "Tipo Inspección", "Origen Ejecución",
            "Sede", "Área", "Sala", "Cód. Equipo", "Equipo", "Tipo PM", "Checklist",
            "Ticket OT", "Ticket Generado", "Técnico", "Firma Digital", "Resultado",
            "Versión", "Bloqueado", "Fotos", "Observaciones"
        ]
        r_chk = [[
            x.get("id", ""), x.get("fecha_ejecucion", ""), x.get("anio", ""), x.get("mes", ""),
            x.get("tipo_inspeccion", "Preventivo"), x.get("origen_ejecucion", "Manual"),
            sede_por_area.get(x.get("area", ""), sedes_list[0]["nombre"]),
            x.get("area", ""), x.get("sala", ""), x.get("codigo_equipo", ""), x.get("equipo", ""),
            x.get("tipo_pm", ""), x.get("titulo_checklist", ""), x.get("ticket_codigo", ""),
            x.get("ticket_generado_codigo", ""), x.get("tecnico", ""), x.get("firma_digital", ""),
            x.get("resultado", ""), int(x.get("version_num") or 1),
            "Sí" if int(x.get("bloqueado") if x.get("bloqueado") is not None else 1) else "No",
            len(x.get("fotos") or []), x.get("observaciones", "")
        ] for x in chks_exec]

        h_rca = ["ID", "Fecha", "Área", "Cód. Equipo", "Equipo", "Problema", "1° Por qué", "2° Por qué", "3° Por qué", "4° Por qué", "5° Por qué", "Causa Raíz", "Acción Correctiva", "Ajuste PM", "Responsable", "Estado"]
        r_rca = [[r.get("id", ""), r.get("fecha", ""), r.get("area", ""), r.get("codigo_equipo", ""), r.get("equipo", ""), r.get("problema", ""), r.get("porque_1", ""), r.get("porque_2", ""), r.get("porque_3", ""), r.get("porque_4", ""), r.get("porque_5", ""), r.get("causa_raiz", ""), r.get("accion_correctiva", ""), r.get("ajuste_pm_sugerido", ""), r.get("responsable", ""), r.get("estado", "")] for r in rcas_all]

        st.markdown(f"#### 🗓️ Plan Preventivo y Cruce con Producción ({periodo_lbl})")
        p_c1, p_c2 = st.columns(2)
        p_c1.download_button(f"📥 25. Plan Preventivo ({periodo_lbl} • {len(items_plan_filt)} tareas)", charts.build_excel_plan_anual_actual(items_plan_filt, sel_year), f"Programa_Mantenimiento_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_plan_y")
        mes_ag_lbl = "Anual" if es_todo_anio else sel_mes
        p_c2.download_button(f"📥 26. Agenda Fechada ({periodo_lbl} • {len(items_plan_filt)} tareas)", charts.build_excel_agenda_mensual(items_plan_filt, sel_year, mes_ag_lbl), f"Agenda_Mantenimiento_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_plan_m")
        p_c1.download_button(f"📥 27. Bloqueos de Producción ({len(r_blq)})", charts.build_excel_buffer(h_blq, r_blq, "Bloqueos_Prod"), f"Bloqueos_Produccion_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_blq")
        p_c2.download_button(f"📥 28. Solicitudes de Cambio PM ({len(r_cam)})", charts.build_excel_buffer(h_cam, r_cam, "Cambios_PM"), f"Solicitudes_Cambio_PM_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_cam")

        st.markdown(f"#### 📦 Repuestos, Inspecciones Digitales y Análisis 5 Porqués ({periodo_lbl})")
        q_c1, q_c2 = st.columns(2)
        q_c1.download_button(f"📥 29. Inventario de Repuestos ({len(r_rep)})", charts.build_excel_buffer(h_rep, r_rep, "Inventario_Rep"), "Inventario_Repuestos.xlsx", use_container_width=True, key="exp_dl_rep")
        q_c2.download_button(f"📥 30. Requisición Stock Bajo ({len(reps_bajos)})", charts.build_excel_requisicion_repuestos(reps_bajos), "Requisicion_Repuestos_StockBajo.xlsx", use_container_width=True, key="exp_dl_req")
        q_c1.download_button(f"📥 31. Movimientos de Almacén ({len(r_mov)})", charts.build_excel_buffer(h_mov, r_mov, "Mov_Almacen"), f"Movimientos_Almacen_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_mov")
        q_c2.download_button(f"📥 32. Inspecciones y Checklists Digitales ({len(r_chk)})", charts.build_excel_buffer(h_chk, r_chk, "Inspecciones_Chk"), f"Inspecciones_Checklists_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_chk")
        st.download_button(f"📥 33. Análisis Causa Raíz — 5 Porqués ({len(r_rca)})", charts.build_excel_buffer(h_rca, r_rca, "Analisis_RCA"), f"Analisis_RCA_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_rca")

    # ------------------------------------------------------------------
    # TAB 5: MAESTROS, AUDITORÍA Y RESPALDO CONSOLIDADO COMPLETO (34 - 38)
    # ------------------------------------------------------------------
    with tab_all:
        h_eq = ["Sede", "Área", "Sala / Ubicación", "Equipo / Activo", "Código Equipo", "Estado Operativo", "Criticidad", "Perfil IoT"]
        r_eq = []
        for area_k, eqs_l in cfg.get("equiposPorArea", {}).items():
            s_eq = sede_por_area.get(area_k, sedes_list[0]["nombre"])
            for e in eqs_l:
                ekey_m = db.make_equipo_ficha_key(area_k, e.get("nombre", ""), e.get("codigo", ""))
                fi_m = fichas_map.get(ekey_m) or {}
                r_eq.append([
                    s_eq, area_k, e.get("sala", ""), e.get("nombre", ""), e.get("codigo", ""),
                    fi_m.get("estado_operativo", "Operando"), fi_m.get("criticidad", "B"),
                    e.get("perfil", "motor")
                ])

        h_tec = [
            "ID", "Código Emp.", "Nombre", "Especialidad", "Turno", "Estado",
            f"Tarifa/Hora ({moneda_lbl})", "Usuario Vinculado",
            "Teléfono", "Email", "Fecha Ingreso", "Certificaciones PRL", "Ausencias Programadas"
        ]
        r_tec = [[
            t["id"], t.get("codigo_empleado", ""), t["nombre"], t["especialidad"], t["turno"],
            "Activo" if t["activo"] else "Inactivo",
            round(float(t.get("tarifa_hora") or 0.0), 2), t.get("usuario_vinculado", ""),
            t.get("telefono", ""), t.get("email", ""), t.get("fecha_ingreso", ""),
            " | ".join(f"{c.get('nombre','')} (vence {c.get('vencimiento','')})" for c in (t.get("certificaciones") or [])),
            " | ".join(f"{a.get('desde','')} a {a.get('hasta','')} ({a.get('motivo','')})" for a in (t.get("ausencias") or []))
        ] for t in tecs_all]

        docs_all = db.get_all_documentos_equipos(limite=500)
        h_doc = ["ID", "Fecha Carga", "Área", "Cód. Equipo", "Equipo", "Tipo Doc.", "Título", "URL / Referencia", "Notas"]
        r_doc = [[d.get("id", ""), d.get("fecha_carga", ""), d.get("area", ""), d.get("codigo_equipo", ""), d.get("equipo", ""), d.get("tipo_doc", ""), d.get("titulo", ""), d.get("url_referencia", ""), d.get("notas", "")] for d in docs_all]

        users_all = db.get_all_users()
        h_usr = ["Usuario", "Nombre Completo", "Cód. Empleado", "Departamento", "Rol"]
        r_usr = [[u["username"], u["name"], u.get("codigo_empleado", ""), u["departamento"], u.get("role", "usuario")] for u in users_all]

        logs_all = [
            l for l in db.get_login_history()
            if _match_fecha_periodo(l.get("date", ""), sel_year, sel_mes_num)
        ]
        h_log = ["ID", "Usuario", "Nombre", "Departamento", "Fecha", "Hora"]
        r_log = [[l["id"], l["username"], l["name"], l["departamento"], l["date"], l["time"]] for l in logs_all]

        st.markdown("#### 🗂️ Catálogos Maestros y Auditoría")
        m_c1, m_c2 = st.columns(2)
        m_c1.download_button(f"📥 34. Catálogo Maestro de Equipos ({len(r_eq)})", charts.build_excel_buffer(h_eq, r_eq, "Catalogo_Equipos"), "Catalogo_Maestro_Equipos.xlsx", use_container_width=True, key="exp_dl_eq")
        m_c2.download_button(f"📥 35. Equipo Técnico y Ausencias ({len(r_tec)})", charts.build_excel_buffer(h_tec, r_tec, "Tecnicos"), "Equipo_Tecnico_Planta.xlsx", use_container_width=True, key="exp_dl_tec")
        m_c1.download_button(f"📥 36. Documentos Hoja de Vida ({len(r_doc)})", charts.build_excel_buffer(h_doc, r_doc, "Documentos_HV"), "Documentos_Hoja_Vida.xlsx", use_container_width=True, key="exp_dl_doc")
        m_c2.download_button(f"📥 37. Usuarios Registrados ({len(r_usr)})", charts.build_excel_buffer(h_usr, r_usr, "Usuarios"), "Usuarios_Registrados.xlsx", use_container_width=True, key="exp_dl_usr")
        st.download_button(f"📥 38. Historial de Accesos ({periodo_lbl} • {len(r_log)})", charts.build_excel_buffer(h_log, r_log, "Historial_Accesos"), f"Historial_Accesos_{periodo_tag}.xlsx", use_container_width=True, key="exp_dl_log")

        st.divider()
        st.markdown(f"#### 🌟 Respaldo Consolidado Completo ({periodo_lbl} en 1 Solo Excel)")
        st.caption(
            f"Genera un único archivo `.xlsx` con **32 pestañas** estilizadas que reúne toda la información de **{periodo_lbl}**: "
            "Tickets, Matriz KPI, Averías, PMP, KPIs Gerenciales, Presupuesto, Costos, Gastos Directos, Desempeño Técnico, Comparativo por Sede, "
            "Fichas de Máquinas, Horómetros, Herramientas y Pañol, Plan Preventivo, Bloqueos, Cambios PM, Repuestos, Movimientos, Inspecciones/Checklists, "
            "RCA, Telemetría IoT, Ósmosis BWT, Control Químico Hydro+Dose, Balizas, Alarmas, Catálogo, Equipo Técnico, Documentos, Usuarios y Auditoría."
        )
        if st.button(f"⚡ Generar Libro Consolidado Completo ({periodo_lbl} • 32 Pestañas)", type="primary", use_container_width=True, key="btn_gen_full_backup_xlsx"):
            h_pl_raw = ["Año", "Mes", "Sede", "Área", "Sala", "Cód. Equipo", "Equipo", "Tipo PM", "Frecuencia", "Estado", "Fecha Prog.", "Hora Ini", "Hora Fin", "Técnico", "Handover", "Origen", "Observaciones"]
            r_pl_raw = [[
                it.get("anio", ""), it.get("mes", ""),
                sede_por_area.get(it.get("area", ""), sedes_list[0]["nombre"]),
                it.get("area", ""), it.get("sala", ""),
                it.get("codigo_equipo", ""), it.get("equipo", ""), it.get("tipo_pm", ""), it.get("codigo_frec", ""),
                it.get("estado", ""), it.get("fecha_programada", ""), it.get("hora_inicio", ""), it.get("hora_fin", ""),
                it.get("tecnico_slot", ""), it.get("estado_handover", ""), it.get("origen", ""), it.get("observaciones", "")
            ] for it in items_plan_filt]

            tel_full = db.get_telemetria_export(baliza_id=None, limite=1500, anio=sel_year, mes_num=sel_mes_num)
            h_tf, r_tf = _preparar_filas_telemetria_excel(tel_full, balizas_map)

            hojas_master = [
                ("Tickets_Activos", h1, r1),
                ("Tickets_Resueltos", h2, r2),
                ("Matriz_Solicitudes", h3, r3),
                ("Registro_Averias", h4, r4),
                (f"PMP_{periodo_tag}", h5, r5),
                ("KPIs_Gerenciales", h_kpi_ger, r_kpi_ger),
                ("Presupuesto_Mensual", h_pres, r_pres),
                ("Costos_Consolidados", h_cost_lib, r_cost_lib),
                ("Gastos_Directos", h_gdir, r_gdir),
                ("Desempeno_Tecnicos", h_desemp_tec, r_desemp_tec),
                ("Comparativo_Sedes", h_sedes, r_sedes),
                ("Fichas_Maquinas", h_fichas, r_fichas),
                ("Horometros_Uso", h_horo, r_horo),
                ("Herramientas_Stock", h_herr, r_herr),
                ("Herramientas_Movs", h_hmov, r_hmov),
                (f"Plan_{periodo_tag}", h_pl_raw, r_pl_raw),
                ("Bloqueos_Prod", h_blq, r_blq),
                ("Cambios_PM", h_cam, r_cam),
                ("Repuestos_Stock", h_rep, r_rep),
                ("Mov_Almacen", h_mov, r_mov),
                ("Inspecciones_Checklists", h_chk, r_chk),
                ("Analisis_RCA", h_rca, r_rca),
                ("Telemetria_IoT", h_tf, r_tf),
                ("KPIs_Osmosis_BWT", h_osm_exp, r_osm_exp),
                ("Control_Quimico_HD", h_hd_exp, r_hd_exp),
                ("Balizas_IoT", h_blz, r_blz),
                ("Centro_Alarmas", h_al, r_al),
                ("Catalogo_Equipos", h_eq, r_eq),
                ("Equipo_Tecnico", h_tec, r_tec),
                ("Documentos_HV", h_doc, r_doc),
                ("Usuarios_Portal", h_usr, r_usr),
                ("Accesos_Auditoria", h_log, r_log),
            ]
            st.session_state["exp_full_xlsx_bytes"] = _build_excel_multihoja_buffer(hojas_master)
            st.session_state["exp_full_xlsx_name"] = f"Respaldo_Portal_{periodo_tag}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

        if st.session_state.get("exp_full_xlsx_bytes"):
            st.download_button(
                f"⬇️ Descargar {st.session_state['exp_full_xlsx_name']}",
                data=st.session_state["exp_full_xlsx_bytes"],
                file_name=st.session_state["exp_full_xlsx_name"],
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
                key="dl_full_backup_xlsx_ready"
            )
# ==========================================
# AUXILIARES VISUALES — SCADA DARK BALIZA REV. 2.1
# ==========================================
def _cerrar_modal_checklist_pm():
    st.session_state["pm_checklist_modal_item"] = None


@st.dialog("📋 Checklist Digital de Mantenimiento Preventivo", width="large", on_dismiss=_cerrar_modal_checklist_pm)
def modal_checklist_pm(plan_item, user):
    plantillas = db.get_checklist_plantillas()
    tpl_auto = db.obtener_checklist_para_item(plan_item)
    titulos_tpl = [t["titulo"] for t in plantillas]
    idx_tpl = titulos_tpl.index(tpl_auto["titulo"]) if tpl_auto.get("titulo") in titulos_tpl else 0

    cod_lbl = f" ({plan_item['codigo_equipo']})" if plan_item.get("codigo_equipo") else ""
    st.markdown(
        f"**Equipo:** `{plan_item['equipo']}{cod_lbl}` &nbsp;•&nbsp; **Área:** {plan_item['area']} "
        f"&nbsp;•&nbsp; **PM:** {plan_item.get('tipo_pm', 'Mensual')} ({plan_item['mes']} {plan_item['anio']})"
    )

    sel_tpl_lbl = st.selectbox(
        "Plantilla de Checklist",
        titulos_tpl,
        index=idx_tpl,
        key=f"chk_tpl_sel_{plan_item['id']}"
    )
    tpl_sel = next((t for t in plantillas if t["titulo"] == sel_tpl_lbl), tpl_auto)

    st.divider()
    st.markdown("**Puntos de Inspección y Ejecución:**")
    respuestas = []
    for idx_i, tarea in enumerate(tpl_sel.get("items") or []):
        rc1, rc2, rc3 = st.columns([2.7, 1.0, 1.3], vertical_alignment="center")
        rc1.markdown(f"<span style='font-size:13px; color:#0f172a;'><b>{idx_i + 1}.</b> {html.escape(tarea)}</span>", unsafe_allow_html=True)
        est_i = rc2.selectbox(
            "Estado",
            ["OK", "Observación", "N/A"],
            label_visibility="collapsed",
            key=f"chk_st_{plan_item['id']}_{idx_i}"
        )
        nota_i = rc3.text_input(
            "Medición / Nota",
            placeholder="Ej. 480V / 1.8 mm/s...",
            label_visibility="collapsed",
            key=f"chk_nt_{plan_item['id']}_{idx_i}"
        )
        respuestas.append({"tarea": tarea, "estado": est_i, "nota": nota_i.strip()})

    st.divider()
    # Repuesto opcional usado durante el PM (descuento automático de inventario)
    repuestos_inv = db.get_repuestos_inventario()
    rep_opts = ["(Seleccione un repuesto...)"] + [
        f"{r['codigo']} — {r['nombre']} (Stock: {r['stock_actual']:g} {r['unidad']})"
        for r in repuestos_inv
    ]
    chk_cart_key = f"chk_reps_lista_{plan_item['id']}"
    st.session_state.setdefault(chk_cart_key, [])
    rp1, rp2, rp3 = st.columns([2.2, 0.85, 0.75], vertical_alignment="bottom")
    sel_rep_lbl = rp1.selectbox("📦 Repuestos / Consumibles usados (puedes añadir varios)", rep_opts, key=f"chk_rep_{plan_item['id']}")
    cant_rep = rp2.number_input("Cantidad", min_value=0.0, step=1.0, value=1.0, key=f"chk_rep_qty_{plan_item['id']}")
    if rp3.button("➕ Añadir", use_container_width=True, key=f"btn_chk_add_rep_{plan_item['id']}"):
        if sel_rep_lbl != rep_opts[0] and cant_rep > 0:
            r_add_chk = repuestos_inv[rep_opts.index(sel_rep_lbl) - 1]
            l_chk = list(st.session_state.get(chk_cart_key) or [])
            ex_c = next((x for x in l_chk if x["id"] == r_add_chk["id"]), None)
            if ex_c:
                ex_c["cantidad"] = round(float(ex_c["cantidad"]) + float(cant_rep), 2)
            else:
                l_chk.append({
                    "id": r_add_chk["id"],
                    "codigo": r_add_chk["codigo"],
                    "nombre": r_add_chk["nombre"],
                    "unidad": r_add_chk["unidad"],
                    "cantidad": float(cant_rep),
                })
            st.session_state[chk_cart_key] = l_chk
            st.rerun()

    l_chk_vis = st.session_state.get(chk_cart_key) or []
    if l_chk_vis:
        st.caption(f"🧾 **Repuestos añadidos ({len(l_chk_vis)}):**")
        for idx_ck, rck in enumerate(l_chk_vis):
            ck1, ck2 = st.columns([4.4, 0.6], vertical_alignment="center")
            ck1.markdown(f"• `{rck['codigo']}` **{rck['nombre']}** — **{rck['cantidad']:g} {rck['unidad']}**")
            if ck2.button("✖️", key=f"btn_chk_del_rep_{plan_item['id']}_{idx_ck}", help="Quitar"):
                l_chk_vis.pop(idx_ck)
                st.session_state[chk_cart_key] = l_chk_vis
                st.rerun()

    # Datos de cierre y firma digital
    tecs_reales = [t["nombre"] for t in db.get_tecnicos_planta(solo_activos=True)]
    tec_def = (plan_item.get("tecnico_slot") or user.get("name") or "").strip()
    if tec_def and tec_def not in tecs_reales:
        tecs_reales.insert(0, tec_def)
    if not tecs_reales:
        tecs_reales = [user.get("name", "Técnico")]

    fc1, fc2, fc3 = st.columns([1.3, 1.3, 0.9])
    tec_exec = fc1.selectbox("Técnico Ejecutor *", tecs_reales, index=0, key=f"chk_tec_{plan_item['id']}")
    firma_dig = fc2.text_input("✍️ Firma Digital (Nombre completo / Cód.) *", value=user.get("name", ""), key=f"chk_firma_{plan_item['id']}")
    dur_real = fc3.number_input("Tiempo real (hrs)", min_value=0.25, max_value=16.0, value=float(plan_item.get("duracion_hrs") or 2.0), step=0.25, key=f"chk_dur_{plan_item['id']}")
    obs_gen = st.text_area("Observaciones Generales / Recomendaciones", placeholder="Hallazgos, mediciones finales, recomendaciones...", height=75, key=f"chk_obs_{plan_item['id']}")

    bc1, bc2 = st.columns([1.6, 0.9])
    if bc1.button("✅ Firmar, Completar PM y Generar Comprobante", type="primary", use_container_width=True, key=f"chk_submit_{plan_item['id']}"):
        if not firma_dig.strip():
            st.error("Ingresa tu Firma Digital para completar el registro auditable.")
        else:
            reps_usados = list(st.session_state.get(chk_cart_key) or [])
            if not reps_usados and sel_rep_lbl != rep_opts[0] and cant_rep > 0:
                idx_r_sel = rep_opts.index(sel_rep_lbl) - 1
                r_sel = repuestos_inv[idx_r_sel]
                reps_usados.append({
                    "id": r_sel["id"],
                    "codigo": r_sel["codigo"],
                    "nombre": r_sel["nombre"],
                    "unidad": r_sel["unidad"],
                    "cantidad": float(cant_rep),
                })

            h_tot = int(dur_real)
            m_tot = int(round((dur_real - h_tot) * 60))
            ok_chk, msg_chk, exec_id = db.completar_checklist_pm(
                plan_item_id=plan_item["id"],
                tecnico=tec_exec,
                firma_digital=firma_dig.strip(),
                titulo_checklist=tpl_sel["titulo"],
                respuestas_lista=respuestas,
                observaciones=obs_gen,
                repuestos_usados=reps_usados,
                hora_inicio_str=plan_item.get("hora_inicio") or "08:00 AM",
                hora_fin_str=plan_item.get("hora_fin") or "10:00 AM",
                tiempo_total_str=f"{h_tot}h {m_tot}m",
                tiempo_dec=float(dur_real),
            )
            if ok_chk:
                st.session_state["pm_checklist_modal_item"] = None
                st.session_state["last_checklist_exec_id"] = exec_id
                st.session_state["plan_feedback_msg"] = f"✅ {msg_chk}"
                st.rerun()
            else:
                st.error(msg_chk)
    if bc2.button("Cancelar", use_container_width=True, key=f"chk_cancel_{plan_item['id']}"):
        st.session_state["pm_checklist_modal_item"] = None
        st.rerun()


def _cerrar_modal_ot_scada():
    st.session_state["scada_ot_modal_open"] = False


@st.dialog("📋 Crear Orden de Trabajo / Solicitud de Mantenimiento", width="large", on_dismiss=_cerrar_modal_ot_scada)
def modal_crear_ot_scada(eq_sel, perfil_cfg, user, modulos=None, modo_hardware="baliza_cableada"):
    now_t = datetime.now()
    next_c = db.get_next_ticket_code()
    alertas = eq_sel.get("alertas") or []
    es_falla = eq_sel.get("estado") in ("ALARMA", "ADVERTENCIA")
    mods = modulos or db.get_default_modulos(eq_sel.get("perfil_equipo", "motor"))
    modo_hw = db.normalizar_modo_hardware(modo_hardware, eq_sel.get("baliza_id", ""), eq_sel.get("perfil_equipo", ""))

    partes_tel = [f"Horómetro: {eq_sel.get('horometro_hrs', 0.0)} hrs"]
    if mods.get("electrico", True) and modo_hw != "ec_hydro":
        partes_tel.append(f"V={eq_sel['voltaje_prom']}V (Desb.{eq_sel['desequilibrio_v_pct']}%) / I={eq_sel['corriente_prom']}A (Desb.{eq_sel['desbalance_i_pct']}%) / {eq_sel['potencia_kw']} kW")
    if mods.get("analogico", False) and modo_hw != "ec_hydro":
        ai1_cfg = perfil_cfg["ai"]["ai1"]
        ai1_val = db.escalar_4_20ma(eq_sel.get("ai1_ma", 4.0), ai1_cfg["min"], ai1_cfg["max"])
        ai1_str = "LAZO ABIERTO" if ai1_val is None else f"{ai1_val} {ai1_cfg['unit']}"
        partes_tel.append(f"{ai1_cfg['label']}={ai1_str}")
    if mods.get("rtd", True):
        if modo_hw in ("ec_air", "hibrido"):
            partes_tel.append(f"Temp. Contacto TMP117={eq_sel.get('pt100_1')}°C (PCB={eq_sel.get('pt100_2')}°C)")
        else:
            partes_tel.append(f"PT100=({eq_sel.get('pt100_1')}°C / {eq_sel.get('pt100_2')}°C)")
    if mods.get("vibracion", True):
        partes_tel.append(f"Vib={eq_sel['vibracion_rms']} mm/s")
    if modo_hw in ("ec_air", "hibrido"):
        sal = db.parsear_salud_ec_air(eq_sel)
        if sal["vib_xyz"]:
            partes_tel.append(f"Ejes X/Y/Z={sal['vib_xyz']}")
        if sal["peak_freq_hz"] is not None or sal["kurtosis"] is not None:
            f_t = f"{sal['peak_freq_hz']:.1f}Hz" if sal["peak_freq_hz"] is not None else "-"
            k_t = f"K={sal['kurtosis']:.1f}" if sal["kurtosis"] is not None else "-"
            partes_tel.append(f"FFT={f_t} / {k_t}")
        if sal["batt_v"] is not None:
            partes_tel.append(f"Batería EC-Air={sal['batt_v']:.2f}V ({sal['batt_pct']}%)")
        if sal["rssi_dbm"] is not None:
            partes_tel.append(f"BLE={sal['rssi_dbm']}dBm")
    if modo_hw == "ec_hydro":
        hd_ot = db.parsear_datos_ec_hydro(eq_sel)
        if hd_ot["ph"] is not None:
            partes_tel.append(f"pH={hd_ot['ph']:.2f}")
        if hd_ot["ec_us_cm"] is not None:
            partes_tel.append(f"EC={hd_ot['ec_us_cm']:.0f}µS/cm (TDS={hd_ot['tds_ppm']:.0f}ppm)")
        if hd_ot["orp_mv"] is not None:
            partes_tel.append(f"ORP={hd_ot['orp_mv']}mV")
        if hd_ot["lsi_info"]:
            partes_tel.append(f"LSI={hd_ot['lsi_info']['lsi']:+.2f} ({hd_ot['lsi_info']['clasificacion']})")
    if modo_hw in ("baliza_cableada", "ec_air", "hibrido"):
        partes_tel.append(f"Tablero SHT40={eq_sel.get('temp_tablero')}°C / {eq_sel.get('humedad_tablero')}%HR")

    pref_disp = "SENSOR EC-HYDRO" if modo_hw == "ec_hydro" else ("SENSOR EC-AIR" if modo_hw == "ec_air" else ("BALIZA HÍBRIDA" if modo_hw == "hibrido" else "BALIZA"))
    if alertas:
        resumen_default = f"[ALERTA {pref_disp} {eq_sel['baliza_id']}] " + " | ".join(alertas) + " || " + " | ".join(partes_tel)
    else:
        resumen_default = f"[INSPECCIÓN PREVENTIVA {pref_disp} {eq_sel['baliza_id']}] " + " | ".join(partes_tel)

    st.caption(f"Ticket generado desde Telemetría en Vivo • Baliza `{eq_sel['baliza_id']}` • {now_t.strftime('%d/%m/%Y %I:%M %p')}")
    c1, c2, c3 = st.columns(3)
    c1.text_input("Código OT / Ticket", value=next_c, disabled=True)
    c2.text_input("Equipo", value=eq_sel["equipo"], disabled=True)
    c3.text_input("Área / Sala", value=f"{eq_sel['area']} • {eq_sel.get('sala', 'Planta')}", disabled=True)

    c4, c5 = st.columns(2)
    tipo_ot = c4.selectbox(
        "Tipo de Tarea",
        ["Correctivo", "Preventivo", "Mejora"],
        index=0 if es_falla else 1,
        key="scada_ot_tipo"
    )
    solicitante_ot = c5.text_input(
        "Solicitante",
        value=f"{user['name']} (Baliza {eq_sel['baliza_id']})",
        key="scada_ot_sol"
    )
    desc_ot = st.text_area("Descripción Técnica y Instantánea de Telemetría", value=resumen_default, height=110, key="scada_ot_desc")

    col_ok, col_cancel = st.columns(2)
    if col_ok.button("✅ Confirmar y Registrar OT en Portal", type="primary", use_container_width=True):
        ok, msg = db.create_ticket({
            "codigo": next_c,
            "anio": str(now_t.year),
            "mes": logic.NOMBRES_MESES[now_t.month - 1],
            "fechaVisual": now_t.strftime("%d/%m/%Y"),
            "horaVisual": now_t.strftime("%I:%M %p").lstrip("0"),
            "area": eq_sel["area"],
            "sala": eq_sel.get("sala") or "Planta",
            "equipo": eq_sel["equipo"],
            "codigoEquipo": eq_sel["codigo_equipo"],
            "solicitante": solicitante_ot.strip() or f"Baliza {eq_sel['baliza_id']}",
            "codigoEmpleado": "IOT-REV21",
            "origen": "Mantenimiento",
            "tipoTarea": tipo_ot,
            "descripcion": desc_ot.strip()
        })
        if ok:
            st.session_state["scada_ots_sesion"] = st.session_state.get("scada_ots_sesion", 0) + 1
            st.session_state["scada_ot_msg"] = f"✅ Orden de Trabajo **{next_c}** registrada exitosamente en el Portal de Mantenimiento."
            st.session_state["scada_ot_modal_open"] = False
            st.rerun()
        else:
            st.error(msg)
    if col_cancel.button("Cancelar", use_container_width=True):
        st.session_state["scada_ot_modal_open"] = False
        st.rerun()


def _html_compact(html_str):
    """Elimina líneas en blanco e indentación para evitar que Markdown/CommonMark convierta HTML en bloques de código."""
    return "\n".join(line.strip() for line in html_str.splitlines() if line.strip())


def _render_tabla_industrial(df, heatmap_cols=None, highlight_first_col=False, max_height=420, center_cols=None):
    """Renderiza un DataFrame con encabezados corporativos Energy & Control y soporte de mapa de calor."""
    heatmap_set = set(heatmap_cols or [])
    center_set = set(center_cols or [])
    cols = list(df.columns)

    th_cells = []
    for idx_c, col in enumerate(cols):
        cls_attr = ' class="ec-th-area"' if (highlight_first_col and idx_c == 0) else ""
        align_style = ' style="text-align:center;"' if (col in heatmap_set or col in center_set) else ""
        th_cells.append(f"<th{cls_attr}{align_style}>{html.escape(str(col))}</th>")

    body_rows = []
    for _, row in df.iterrows():
        tds = []
        for idx_c, col in enumerate(cols):
            raw_val = row[col]
            val_str = "" if pd.isna(raw_val) else str(raw_val)
            safe_val = html.escape(val_str)

            if highlight_first_col and idx_c == 0:
                tds.append(f'<td class="ec-col-area">{safe_val}</td>')
            elif col in heatmap_set:
                if val_str == "N/A" or "%" not in val_str:
                    st_cell = "background-color:#f8fafc; color:#94a3b8; text-align:center; font-weight:500;"
                else:
                    try:
                        pct = int(val_str.split("%")[0])
                    except Exception:
                        pct = 0
                    if pct >= 90:
                        st_cell = "background-color:#dcfce7; color:#166534; text-align:center; font-weight:700;"
                    elif pct >= 70:
                        st_cell = "background-color:#fef3c7; color:#92400e; text-align:center; font-weight:700;"
                    else:
                        st_cell = "background-color:#fee2e2; color:#991b1b; text-align:center; font-weight:700;"
                tds.append(f'<td style="{st_cell}">{safe_val}</td>')
            else:
                align_style = ' style="text-align:center;"' if col in center_set else ""
                tds.append(f"<td{align_style}>{safe_val}</td>")
        body_rows.append(f"<tr>{''.join(tds)}</tr>")

    table_html = _html_compact(f"""
    <div class="ec-table-wrap" style="max-height:{max_height}px;">
        <table class="ec-table">
            <thead><tr>{''.join(th_cells)}</tr></thead>
            <tbody>{''.join(body_rows)}</tbody>
        </table>
    </div>
    """)
    st.markdown(table_html, unsafe_allow_html=True)


def _badge_tipo_pm_html(tipo_pm, codigo_frec=""):
    """Retorna píldoras HTML de alto contraste para los tipos de mantenimiento preventivo (M, B, T, S, A, W)."""
    estilos = {
        "W": ("#ecfeff", "#a5f3fc", "#0e7490", "Semanal"),
        "M": ("#e0f2fe", "#7dd3fc", "#0369a1", "Mensual"),
        "B": ("#faf5ff", "#e9d5ff", "#7e22ce", "Bimensual"),
        "T": ("#fff7ed", "#fed7aa", "#c2410c", "Trimestral"),
        "S": ("#ecfdf5", "#a7f3d0", "#047857", "Semestral"),
        "A": ("#fef2f2", "#fecaca", "#b91c1c", "Anual"),
        "P": ("#f1f5f9", "#cbd5e1", "#334155", "Preventivo"),
    }
    cods = [c.strip().upper() for c in str(codigo_frec or "").split("+") if c.strip()]
    if not cods:
        cod_p, _ = db.parse_frecuencia_pm(tipo_pm)
        cods = [c.strip().upper() for c in str(cod_p or "P").split("+") if c.strip()]

    pills = []
    for c in cods:
        bg, bd, fg, lbl = estilos.get(c, ("#f1f5f9", "#cbd5e1", "#334155", str(tipo_pm or "Preventivo")))
        pills.append(
            f'<span style="display:inline-flex; align-items:center; gap:4px; background:{bg}; border:1px solid {bd}; '
            f'color:{fg}; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700; white-space:nowrap;">'
            f'{html.escape(lbl)} ({html.escape(c)})</span>'
        )
    return " ".join(pills)


def _inject_scada_css():
    st.markdown(_html_compact("""
    <style>
        /* Ocultar el espacio vertical de los marcadores de Monitorización */
        div[data-testid="stElementContainer"]:has(.scada-root-marker),
        div[data-testid="stElementContainer"]:has(.scada-ot-box),
        div.element-container:has(.scada-root-marker),
        div.element-container:has(.scada-ot-box) {
            height: 0 !important;
            min-height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
            overflow: hidden !important;
        }
        /* Contenedor raíz Monitorización en Vivo (Claro Industrial Pulido) */
        div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"] > div > div[data-testid="stMarkdown"] .scada-root-marker),
        div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-root-marker),
        div[data-testid="stVerticalBlock"]:has(> div > div.stMarkdown .scada-root-marker) {
            background-color: #f8fafc !important;
            border: 1px solid #cbd5e1 !important;
            border-radius: 18px !important;
            padding: 20px 22px 20px 22px !important;
            box-shadow: 0 4px 20px rgba(15, 23, 42, 0.05) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] > div > div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-root-marker) {
            border: none !important;
            padding: 0 !important;
            box-shadow: none !important;
            border-radius: 0 !important;
            background-color: transparent !important;
        }
        .scada-mono {
            font-family: 'JetBrains Mono', 'Fira Code', 'Consolas', monospace !important;
        }
        /* Selector de equipo Claro Industrial (44px, borde definido, foco cian) */
        .st-key-scada_eq_selector [data-baseweb="select"] > div {
            background-color: #ffffff !important;
            border: 1.5px solid #94a3b8 !important;
            border-radius: 10px !important;
            min-height: 44px !important;
            height: 44px !important;
            color: #0f172a !important;
            font-weight: 700 !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05) !important;
        }
        .st-key-scada_eq_selector [data-baseweb="select"] > div:hover,
        .st-key-scada_eq_selector [data-baseweb="select"] > div:focus-within {
            border-color: #0284c7 !important;
            box-shadow: 0 0 0 2px rgba(2, 132, 199, 0.16) !important;
        }
        .st-key-scada_eq_selector [data-testid="stSelectbox"] span,
        .st-key-scada_eq_selector [data-testid="stSelectbox"] input {
            color: #0f172a !important;
            font-weight: 700 !important;
        }
        /* Botón rápido Configurar Balizas (44px, solo Admin) */
        .st-key-btn_scada_cfg_balizas button {
            background-color: #ffffff !important;
            border: 1.5px solid #cbd5e1 !important;
            color: #0f294a !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            min-height: 44px !important;
            height: 44px !important;
        }
        .st-key-btn_scada_cfg_balizas button:hover {
            border-color: #0284c7 !important;
            background-color: #e0f2fe !important;
        }
        /* Botón Pausar / Reanudar Telemetría (44px) */
        .st-key-btn_scada_pause button {
            background-color: #ffffff !important;
            border: 1.5px solid #cbd5e1 !important;
            color: #0f172a !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            min-height: 44px !important;
            height: 44px !important;
        }
        .st-key-btn_scada_pause button p {
            color: #0f172a !important;
            font-weight: 700 !important;
        }
        .st-key-btn_scada_pause button:hover {
            border-color: #0284c7 !important;
            background-color: #f0f9ff !important;
        }
        /* Botón Simular Falla Crítica (Rojo-Naranja de alerta real) */
        .st-key-btn_scada_fault button {
            background: linear-gradient(90deg, #dc2626 0%, #ea580c 100%) !important;
            border: none !important;
            color: #ffffff !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
            min-height: 44px !important;
            height: 44px !important;
            box-shadow: 0 4px 14px rgba(220, 38, 38, 0.28) !important;
        }
        .st-key-btn_scada_fault button p {
            color: #ffffff !important;
            font-weight: 700 !important;
        }
        .st-key-btn_scada_fault button:hover {
            filter: brightness(1.06) !important;
        }
        /* Tarjetas de Gráficos Claro Industrial */
        div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"] > div > div[data-testid="stMarkdown"] .scada-chart-card),
        div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-chart-card),
        div[data-testid="stVerticalBlock"]:has(> div > div.stMarkdown .scada-chart-card) {
            background-color: #ffffff !important;
            border: 1px solid #e2e8f0 !important;
            border-radius: 14px !important;
            padding: 16px 18px 8px 18px !important;
            margin-top: 8px !important;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] > div > div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-chart-card) {
            border: none !important;
            padding: 0 !important;
            margin: 0 !important;
            box-shadow: none !important;
        }
        /* Tarjeta Diagnóstico Automático y Botón Crear OT */
        div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"] > div > div[data-testid="stMarkdown"] .scada-ot-box),
        div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-ot-box),
        div[data-testid="stVerticalBlock"]:has(> div > div.stMarkdown .scada-ot-box) {
            background-color: #ffffff !important;
            border: 1px solid #cbd5e1 !important;
            border-left: 4px solid #0284c7 !important;
            border-radius: 14px !important;
            padding: 16px 20px !important;
            margin-top: 8px !important;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05) !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] > div > div[data-testid="stVerticalBlock"]:has(> div > div[data-testid="stMarkdown"] .scada-ot-box) {
            border: none !important;
            padding: 0 !important;
            margin: 0 !important;
            box-shadow: none !important;
        }
        .st-key-btn_scada_crear_ot button {
            background: linear-gradient(135deg, #0f294a 0%, #0284c7 100%) !important;
            border: none !important;
            color: #ffffff !important;
            font-weight: 800 !important;
            border-radius: 12px !important;
            min-height: 48px !important;
            height: 48px !important;
            box-shadow: 0 4px 14px rgba(2, 132, 199, 0.28) !important;
        }
        .st-key-btn_scada_crear_ot button p {
            color: #ffffff !important;
            font-weight: 800 !important;
        }
        /* Tarjetas HTML puras Claro Industrial */
        .sc-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 14px;
            color: #0f172a;
            box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        }
        .sc-subcard {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 12px 14px;
        }
        .sc-mini {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 9px;
            padding: 10px 8px;
            text-align: center;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        .sc-pill-ok {
            display: inline-flex; align-items: center; gap: 6px;
            background: #ecfdf5;
            border: 1px solid #a7f3d0;
            color: #047857;
            padding: 4px 11px; border-radius: 999px;
            font-size: 11px; font-weight: 700; letter-spacing: 0.4px;
        }
        .sc-pill-warn {
            display: inline-flex; align-items: center; gap: 6px;
            background: #fffbeb;
            border: 1px solid #fde68a;
            color: #b45309;
            padding: 4px 11px; border-radius: 999px;
            font-size: 11px; font-weight: 700; letter-spacing: 0.4px;
        }
        .sc-pill-err {
            display: inline-flex; align-items: center; gap: 6px;
            background: #fef2f2;
            border: 1px solid #fecaca;
            color: #b91c1c;
            padding: 4px 11px; border-radius: 999px;
            font-size: 11px; font-weight: 700; letter-spacing: 0.4px;
        }
        .sc-pill-cyan {
            display: inline-flex; align-items: center; gap: 6px;
            background: #e0f2fe;
            border: 1px solid #7dd3fc;
            color: #0369a1;
            padding: 4px 11px; border-radius: 999px;
            font-size: 11px; font-weight: 700; letter-spacing: 0.4px;
        }
        .sc-pill-slate {
            display: inline-flex; align-items: center; gap: 5px;
            background: #f1f5f9;
            border: 1px solid #cbd5e1;
            color: #334155;
            padding: 3px 9px; border-radius: 7px;
            font-size: 11px; font-weight: 600;
        }
        .sc-pill-offline {
            display: inline-flex; align-items: center; gap: 6px;
            background: #1e293b;
            border: 1px solid #475569;
            color: #f8fafc;
            padding: 4px 12px; border-radius: 999px;
            font-size: 11px; font-weight: 800; letter-spacing: 0.4px;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.18);
        }
        .sc-pill-new {
            display: inline-flex; align-items: center; gap: 6px;
            background: #ecfeff;
            border: 1px solid #22d3ee;
            color: #0e7490;
            padding: 3px 10px; border-radius: 999px;
            font-size: 11px; font-weight: 700;
        }
        .sc-bar-track {
            width: 100%; height: 8px; background: #e2e8f0;
            border-radius: 999px; overflow: hidden; margin: 9px 0 7px 0;
        }
        .sc-bar-fill {
            height: 100%; border-radius: 999px;
            transition: width 0.35s ease;
        }
        .sc-led-off {
            width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0;
            background: radial-gradient(circle at 35% 35%, #cbd5e1, #94a3b8);
            border: 1px solid #cbd5e1;
        }
        .sc-led-green {
            width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0;
            background: radial-gradient(circle at 35% 35%, #34d399, #059669);
            box-shadow: 0 0 8px rgba(16, 185, 129, 0.55);
        }
        .sc-led-red {
            width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0;
            background: radial-gradient(circle at 35% 35%, #f87171, #dc2626);
            box-shadow: 0 0 10px rgba(220, 38, 38, 0.65);
        }
        .sc-led-amber {
            width: 12px; height: 12px; border-radius: 50%; flex-shrink: 0;
            background: radial-gradient(circle at 35% 35%, #fbbf24, #d97706);
            box-shadow: 0 0 8px rgba(217, 119, 6, 0.55);
        }
        .sc-grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
        .sc-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
        .sc-grid-ai { display: grid; grid-template-columns: 195px 1fr; gap: 14px; align-items: stretch; }
        @media (max-width: 900px) {
            .sc-grid-2, .sc-grid-3, .sc-grid-ai { grid-template-columns: 1fr; }
        }
    </style>
    """), unsafe_allow_html=True)


def _scada_status_color_ai(val, cfg_ai):
    if val is None:
        return "#dc2626", "LAZO ABIERTO"
    if ("alarm_low" in cfg_ai and val <= cfg_ai["alarm_low"]) or ("alarm_high" in cfg_ai and val >= cfg_ai["alarm_high"]):
        return "#dc2626", "CRÍTICO"
    if ("warn_low" in cfg_ai and val <= cfg_ai["warn_low"]) or ("warn_high" in cfg_ai and val >= cfg_ai["warn_high"]):
        return "#d97706", "ADVERTENCIA"
    return "#059669", "ÓPTIMO"


def _render_scada_header_html(estado, pausado, online=True, texto_edad="", modo_hardware="baliza_cableada"):
    if pausado:
        pill = '<span class="sc-pill-warn scada-mono"><span style="width:8px;height:8px;border-radius:50%;background:#d97706;display:inline-block;"></span> PAUSADO</span>'
    elif not online:
        edad_tag = f" • {html.escape(texto_edad)}" if texto_edad else ""
        pill = f'<span class="sc-pill-offline scada-mono"><span style="width:8px;height:8px;border-radius:50%;background:#ef4444;display:inline-block;"></span> SIN CONEXIÓN (OFFLINE){edad_tag}</span>'
    elif estado == "ALARMA":
        pill = '<span class="sc-pill-err scada-mono"><span style="width:8px;height:8px;border-radius:50%;background:#dc2626;box-shadow:0 0 6px rgba(220,38,38,0.6);display:inline-block;"></span> ALARMA CRÍTICA</span>'
    elif estado == "ADVERTENCIA":
        pill = '<span class="sc-pill-warn scada-mono"><span style="width:8px;height:8px;border-radius:50%;background:#d97706;box-shadow:0 0 6px rgba(217,119,6,0.5);display:inline-block;"></span> ADVERTENCIA</span>'
    else:
        pill = '<span class="sc-pill-ok scada-mono"><span style="width:8px;height:8px;border-radius:50%;background:#10b981;box-shadow:0 0 6px rgba(16,185,129,0.6);display:inline-block;"></span> EN LÍNEA</span>'

    return _html_compact(f"""
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; padding-bottom:14px; border-bottom:1px solid #e2e8f0; margin-bottom:14px;">
        <div style="display:flex; align-items:center; gap:12px;">
            <div style="width:42px; height:42px; border-radius:11px; background:linear-gradient(135deg,#0f294a 0%,#0284c7 100%); display:flex; align-items:center; justify-content:center; box-shadow:0 3px 10px rgba(2,132,199,0.25);">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                    <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
                </svg>
            </div>
            <div>
                <div style="display:flex; align-items:center; gap:9px; flex-wrap:wrap;">
                    <span style="font-size:1.25rem; font-weight:800; color:#0f172a; letter-spacing:-0.2px;">Energy &amp; Control</span>
                    <span class="sc-pill-cyan scada-mono" style="padding:2px 9px; font-size:10.5px;">{db.MODOS_HARDWARE_BALIZA.get(modo_hardware, db.MODOS_HARDWARE_BALIZA['baliza_cableada'])['corto']}</span>
                </div>
                <div style="font-size:12px; color:#64748b; margin-top:2px;">Ingeniería • Automatización • Diagnóstico</div>
            </div>
        </div>
        <div>{pill}</div>
    </div>
    """)


def _render_scada_top_kpis_html(item, pausado, conn_info=None, modo_hardware="baliza_cableada", baliza_cfg=None):
    modo_hw = db.normalizar_modo_hardware(modo_hardware, item.get("baliza_id", ""), item.get("perfil_equipo", ""))
    _, etiqueta_red, _ = db.evaluar_nivel_tension(item["voltaje_prom"])
    freq = round(float(item.get("frecuencia_hz", 60.0)))
    horo = float(item.get("horometro_hrs", 0.0))
    pm_int = float(item.get("pm_intervalo_hrs", 2000.0))
    rest = max(0.0, round(pm_int - horo, 1))
    pct_pm = min(100.0, max(0.0, (horo / pm_int) * 100.0)) if pm_int > 0 else 0.0

    if rest <= 50.0:
        pm_pill = '<span class="sc-pill-err scada-mono">PM VENCIDO</span>'
    elif rest <= 150.0:
        pm_pill = '<span class="sc-pill-warn scada-mono">PM PRÓXIMO</span>'
    else:
        pm_pill = '<span class="sc-pill-ok scada-mono">PMP AL DÍA</span>'

    arr = int(item.get("arranques_hr", 0))
    if arr >= 7:
        arr_pill = '<span class="sc-pill-err">Alto (Ciclado)</span>'
    elif arr >= 5:
        arr_pill = '<span class="sc-pill-warn">Elevado</span>'
    else:
        arr_pill = '<span class="sc-pill-ok">Normal</span>'

    trama_id_lbl = f" #{item['id']}" if item.get("id") else ""
    if conn_info:
        edad_str = conn_info.get("texto_edad", "")
        hora_tr = conn_info.get("hora_trama") or item.get("timestamp", "")
        if pausado:
            sync_txt = f"Pausado • trama{trama_id_lbl} ({hora_tr})"
            sync_color = "#b45309"
        elif not conn_info.get("en_linea", True):
            sync_txt = f"SIN CONEXIÓN • {edad_str} (trama{trama_id_lbl})"
            sync_color = "#dc2626"
        else:
            sync_txt = f"{edad_str} (trama{trama_id_lbl} • {hora_tr})"
            sync_color = "#0284c7"
    else:
        sync_txt = f"Pausado ({item['timestamp']})" if pausado else f"Trama{trama_id_lbl} ({item.get('timestamp', '')})"
        sync_color = "#b45309" if pausado else "#0284c7"

    # Tarjeta 1 (ID de Baliza / Nodo) y Tarjeta 3 (Detección de Arranques)
    if modo_hw == "ec_hydro":
        hd_top = db.parsear_datos_ec_hydro(item, baliza_cfg=baliza_cfg)
        pill_top1 = f"BLE 5.0 • {hd_top['fuente_alim']}"
        sub_hw_1 = "Sondas: pH + ORP + EC/PT1000"
        lbl_arr_det = "Ciclos / Eventos Agua"
    elif modo_hw == "ec_air":
        pill_top1 = f"{etiqueta_red} • {freq}Hz + BLE"
        ec_pair_id = (baliza_cfg or {}).get("ec_air_node_id") or item.get("baliza_id", "EC-AIR")
        sub_hw_1 = f"CT: {item.get('ct_ratio', '100A / 333mV')} • EC-Air: {ec_pair_id}"
        lbl_arr_det = "Inrush + Vibración EC-Air"
    elif modo_hw == "hibrido":
        pill_top1 = f"{etiqueta_red} • {freq}Hz + BLE"
        ec_pair_id = (baliza_cfg or {}).get("ec_air_node_id") or "EC-AIR"
        sub_hw_1 = f"CT: {item.get('ct_ratio', '100A / 333mV')} • EC-Air: {ec_pair_id}"
        lbl_arr_det = "Inrush + Vibración"
    else:
        pill_top1 = f"{etiqueta_red} • {freq}Hz"
        sub_hw_1 = f"CT: {item.get('ct_ratio', '100A / 333mV')}"
        lbl_arr_det = "Detección Inrush"

    # Tarjeta 4: Ambiente Tablero (SHT40) vs Salud EC-Air vs Salud EC-Hydro
    if modo_hw == "ec_hydro":
        hd4 = db.parsear_datos_ec_hydro(item, baliza_cfg=baliza_cfg)
        bv = hd4["batt_v"]
        bp = hd4["batt_pct"]
        rssi = hd4["rssi_dbm"]
        ph_h = hd4["probe_health"]
        cal_d = hd4["cal_days"]

        if (bv is not None and hd4["fuente_alim"] != "Externa 24V DC" and bv <= 2.75):
            salud_pill = '<span class="sc-pill-err scada-mono">BATERÍA CRÍTICA</span>'
        elif (cal_d is not None and cal_d > 60) or (ph_h is not None and ph_h < 75) or (rssi is not None and rssi < -90):
            salud_pill = '<span class="sc-pill-warn scada-mono">REVISAR SONDAS</span>'
        else:
            salud_pill = '<span class="sc-pill-ok scada-mono">SONDAS ÓPTIMAS</span>'

        if hd4["fuente_alim"] == "Externa 24V DC":
            alim_lbl = "Fuente 24V"
            alim_val = f"{bv:.1f}V" if bv is not None else "24.0V"
        else:
            alim_lbl = f"Batería ({bp}%)" if bp is not None else "Batería 2×AA"
            alim_val = f"{bv:.2f}V" if bv is not None else "N/D"
        rssi_disp = f"{rssi} dBm" if rssi is not None else "N/D"
        ble_col_k, _, ble_lbl, ble_hex = _evaluar_esfera_ble(rssi)
        esf_ble_h = _esfera_3d_html(ble_col_k, size=9)
        cal_disp = f"{cal_d} d" if cal_d is not None else "OK"

        card4_html = f"""
        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #0284c7;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">SALUD TRANSMISOR (EC-HYDRO)</span>
                {salud_pill}
            </div>
            <div class="sc-grid-3">
                <div class="sc-mini" style="background:#f0fdf4; border-color:#bbf7d0;">
                    <div style="font-size:10.5px; color:#166534; margin-bottom:4px;">{alim_lbl}</div>
                    <div class="scada-mono" style="font-size:1.02rem; font-weight:800; color:#059669;">{alim_val}</div>
                </div>
                <div class="sc-mini" style="background:#f0f9ff; border-color:#bae6fd;">
                    <div style="font-size:10.5px; color:#0369a1; margin-bottom:3px;">Señal BLE</div>
                    <div class="scada-mono" style="font-size:0.98rem; font-weight:800; color:{ble_hex};">{rssi_disp}</div>
                    <div style="display:inline-flex; align-items:center; gap:4px; font-size:10.5px; font-weight:700; color:{ble_hex}; margin-top:2px;">{esf_ble_h} <span>{ble_lbl}</span></div>
                </div>
                <div class="sc-mini" style="background:#f8fafc;">
                    <div style="font-size:10.5px; color:#64748b; margin-bottom:4px;">Últ. Calibr.</div>
                    <div class="scada-mono" style="font-size:1.02rem; font-weight:800; color:#0f172a;">{cal_disp}</div>
                </div>
            </div>
        </div>
        """
    elif False:  # En v8 EC-Air muestra Ambiente Tablero (SHT40) arriba y Salud EC-Air abajo
        sal = db.parsear_salud_ec_air(item)
        bv = sal["batt_v"]
        bp = sal["batt_pct"]
        rssi = sal["rssi_dbm"]
        t_pcb = sal["temp_pcb_c"]

        if bv is not None and bv <= 2.75:
            salud_pill = '<span class="sc-pill-err scada-mono">BATERÍA CRÍTICA</span>'
        elif (bv is not None and bv <= 2.95) or (rssi is not None and rssi < -90) or t_pcb >= 80.0:
            salud_pill = '<span class="sc-pill-warn scada-mono">ATENCIÓN NODO</span>'
        else:
            salud_pill = '<span class="sc-pill-ok scada-mono">NODO ÓPTIMO</span>'

        bat_disp = f"{bv:.2f}V" if bv is not None else "N/D"
        bat_sub = f" ({bp}%)" if bp is not None else ""
        bat_col = "#dc2626" if (bv is not None and bv <= 2.75) else ("#d97706" if (bv is not None and bv <= 2.95) else "#059669")
        rssi_disp = f"{rssi} dBm" if rssi is not None else "N/D"
        ble_col_a, _, ble_lbl_a, ble_hex_a = _evaluar_esfera_ble(rssi)
        esf_ble_a = _esfera_3d_html(ble_col_a, size=9)

        card4_html = f"""
        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #10b981;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">SALUD DEL NODO (EC-AIR BLE)</span>
                {salud_pill}
            </div>
            <div class="sc-grid-3">
                <div class="sc-mini" style="background:#f0fdf4; border-color:#bbf7d0;">
                    <div style="font-size:10.5px; color:#166534; margin-bottom:4px;">Batería{bat_sub}</div>
                    <div class="scada-mono" style="font-size:1.02rem; font-weight:800; color:{bat_col};">{bat_disp}</div>
                </div>
                <div class="sc-mini" style="background:#f0f9ff; border-color:#bae6fd;">
                    <div style="font-size:10.5px; color:#0369a1; margin-bottom:3px;">Señal BLE</div>
                    <div class="scada-mono" style="font-size:0.98rem; font-weight:800; color:{ble_hex_a};">{rssi_disp}</div>
                    <div style="display:inline-flex; align-items:center; gap:4px; font-size:10.5px; font-weight:700; color:{ble_hex_a}; margin-top:2px;">{esf_ble_a} <span>{ble_lbl_a}</span></div>
                </div>
                <div class="sc-mini" style="background:#f8fafc;">
                    <div style="font-size:10.5px; color:#64748b; margin-bottom:4px;">Temp. PCB</div>
                    <div class="scada-mono" style="font-size:1.02rem; font-weight:800; color:#0f172a;">{t_pcb:.1f}°C</div>
                </div>
            </div>
        </div>
        """
    else:
        t_tab = float(item.get("temp_tablero", 28.0))
        rh_tab = float(item.get("humedad_tablero", 50.0))
        dp_tab = float(item.get("punto_rocio", 16.5))
        margen_dp = round(t_tab - dp_tab, 1)
        if margen_dp <= 2.5:
            cond_pill = '<span class="sc-pill-err scada-mono">RIESGO CONDENSACIÓN</span>'
        elif margen_dp <= 5.0:
            cond_pill = '<span class="sc-pill-warn scada-mono">HUMEDAD ALTA</span>'
        else:
            cond_pill = '<span class="sc-pill-ok scada-mono">SIN CONDENSACIÓN</span>'

        card4_html = f"""
        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #10b981;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">AMBIENTE TABLERO (SHT40)</span>
                {cond_pill}
            </div>
            <div class="sc-grid-3">
                <div class="sc-mini" style="background:#f8fafc;">
                    <div style="font-size:10.5px; color:#64748b; margin-bottom:4px;">Temp.</div>
                    <div class="scada-mono" style="font-size:1.05rem; font-weight:800; color:#0f172a;">{t_tab:.1f}°C</div>
                </div>
                <div class="sc-mini" style="background:#f8fafc;">
                    <div style="font-size:10.5px; color:#64748b; margin-bottom:4px;">Humedad</div>
                    <div class="scada-mono" style="font-size:1.05rem; font-weight:800; color:#0f172a;">{rh_tab:.1f}%</div>
                </div>
                <div class="sc-mini" style="background:#f0f9ff; border-color:#bae6fd;">
                    <div style="font-size:10.5px; color:#0369a1; margin-bottom:4px;">Pto. Rocío</div>
                    <div class="scada-mono" style="font-size:1.05rem; font-weight:800; color:#0284c7;">{dp_tab:.1f}°C</div>
                </div>
            </div>
        </div>
        """

    return _html_compact(f"""
    <div class="sc-grid-2" style="margin-bottom:14px;">
        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #0f294a;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">ID DE BALIZA / NODO</span>
                <span class="sc-pill-cyan scada-mono">{html.escape(pill_top1)}</span>
            </div>
            <div class="scada-mono" style="font-size:1.35rem; font-weight:800; color:#0f172a; margin-bottom:12px;">{html.escape(str(item['baliza_id']))}</div>
            <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
                <span class="sc-pill-slate">Área: {html.escape(str(item.get('sala') or item['area']))}</span>
                <span class="scada-mono" style="font-size:11.5px; color:#64748b;">{html.escape(sub_hw_1)}</span>
            </div>
        </div>

        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #0284c7;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">HORÓMETRO REAL (PMP)</span>
                {pm_pill}
            </div>
            <div style="display:flex; align-items:baseline; gap:7px; margin-bottom:8px;">
                <span class="scada-mono" style="font-size:1.55rem; font-weight:800; color:#0f172a;">{horo:,.1f}</span>
                <span style="font-size:12.5px; color:#64748b;">hrs</span>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:11.5px; margin-bottom:4px;">
                <span style="color:#64748b;">Próximo PM ({pm_int:,.0f} h)</span>
                <span class="scada-mono" style="color:#0284c7; font-weight:700;">{rest:,.1f} h rest.</span>
            </div>
            <div class="sc-bar-track" style="margin:4px 0 0 0;">
                <div class="sc-bar-fill" style="width:{pct_pm:.1f}%; background:linear-gradient(90deg,#0284c7,#10b981);"></div>
            </div>
        </div>

        <div class="sc-card" style="margin-bottom:0; border-top:3px solid #0ea5e9;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <span style="font-size:11px; font-weight:700; color:#64748b; letter-spacing:0.7px;">ARRANQUES / HORA</span>
                <span style="font-size:11.5px; color:#64748b;">{lbl_arr_det}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                <div style="display:flex; align-items:baseline; gap:7px;">
                    <span class="scada-mono" style="font-size:1.55rem; font-weight:800; color:#0f172a;">{arr}</span>
                    <span style="font-size:12.5px; color:#64748b;">arranques/h</span>
                </div>
                {arr_pill}
            </div>
            <div style="font-size:11.5px; color:#64748b;">
                Última trama recibida: <span class="scada-mono" style="color:{sync_color}; font-weight:700;">{html.escape(sync_txt)}</span>
            </div>
        </div>

        {card4_html}
    </div>
    """)


def _render_scada_electric_html(item):
    dv = float(item["desequilibrio_v_pct"])
    di = float(item["desbalance_i_pct"])
    if dv > 2.0 or di > 10.0:
        nema_pill = '<span class="sc-pill-err scada-mono">NEMA MG-1: ALARMA</span>'
    elif dv >= 1.0 or di >= 5.0:
        nema_pill = '<span class="sc-pill-warn scada-mono">NEMA MG-1: ADVERTENCIA</span>'
    else:
        nema_pill = '<span class="sc-pill-ok scada-mono">NEMA MG-1: ÓPTIMO</span>'

    col_dv = "#dc2626" if dv > 2.0 else ("#d97706" if dv >= 1.0 else "#059669")
    col_di = "#dc2626" if di > 10.0 else ("#d97706" if di >= 5.0 else "#059669")
    freq = float(item.get("frecuencia_hz", 60.0))
    kwh = float(item.get("kwh_acum", 14598.0))

    return _html_compact(f"""
    <div class="sc-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div style="display:flex; align-items:center; gap:11px;">
                <div style="width:36px; height:36px; border-radius:9px; background:#e0f2fe; border:1px solid #7dd3fc; display:flex; align-items:center; justify-content:center;">
                    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2.2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon></svg>
                </div>
                <div>
                    <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                        Bloque Eléctrico Trifásico <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#0284c7;">(ATM90E32AS • Aislado 6.4 mm)</span>
                    </div>
                    <div style="font-size:11.8px; color:#64748b;">Monitoreo RMS de fases L1/L2/L3, desbalance NEMA MG-1 y calidad de energía</div>
                </div>
            </div>
            {nema_pill}
        </div>

        <div class="sc-grid-2">
            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                    <span style="font-size:12.5px; font-weight:700; color:#334155;">Voltajes Línea-Línea (V)</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">AC RMS</span>
                </div>
                <div class="sc-grid-3">
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#0284c7; font-weight:700;">V-L1</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['v_l1_l2']:.1f}</div>
                    </div>
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#059669; font-weight:700;">V-L2</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['v_l2_l3']:.1f}</div>
                    </div>
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#d97706; font-weight:700;">V-L3</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['v_l3_l1']:.1f}</div>
                    </div>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                    <span style="font-size:12.5px; font-weight:700; color:#334155;">Corrientes por Fase (A)</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">CTs 333 mV</span>
                </div>
                <div class="sc-grid-3">
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#0284c7; font-weight:700;">I-L1</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['i_l1']:.1f}</div>
                    </div>
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#059669; font-weight:700;">I-L2</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['i_l2']:.1f}</div>
                    </div>
                    <div class="sc-mini">
                        <div class="scada-mono" style="font-size:10.5px; color:#d97706; font-weight:700;">I-L3</div>
                        <div class="scada-mono" style="font-size:1.18rem; font-weight:800; color:#0f172a; margin-top:3px;">{item['i_l3']:.1f}</div>
                    </div>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                    <span style="font-size:12.5px; font-weight:700; color:#334155;">Desbalance de Fases</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">NEMA MG-1</span>
                </div>
                <div class="sc-grid-2" style="gap:10px;">
                    <div class="sc-mini" style="text-align:left; padding:10px 14px;">
                        <div style="font-size:11px; color:#64748b;">Desb. Voltaje</div>
                        <div class="scada-mono" style="font-size:1.25rem; font-weight:800; color:{col_dv}; margin-top:3px;">{dv:.2f}%</div>
                    </div>
                    <div class="sc-mini" style="text-align:left; padding:10px 14px;">
                        <div style="font-size:11px; color:#64748b;">Desb. Corriente</div>
                        <div class="scada-mono" style="font-size:1.25rem; font-weight:800; color:{col_di}; margin-top:3px;">{di:.2f}%</div>
                    </div>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                    <span style="font-size:12.5px; font-weight:700; color:#334155;">Potencia y Energía</span>
                    <span class="scada-mono" style="font-size:11.5px; font-weight:700; color:#0284c7;">{freq:.2f} Hz</span>
                </div>
                <div class="sc-grid-3">
                    <div class="sc-mini">
                        <div style="font-size:10.5px; color:#64748b;">Activa</div>
                        <div class="scada-mono" style="font-size:1.12rem; font-weight:800; color:#0f172a; margin-top:2px;">{item['potencia_kw']:.1f}</div>
                        <div style="font-size:10px; color:#64748b;">kW</div>
                    </div>
                    <div class="sc-mini">
                        <div style="font-size:10.5px; color:#64748b;">F. Pot.</div>
                        <div class="scada-mono" style="font-size:1.12rem; font-weight:800; color:#059669; margin-top:2px;">{item['factor_potencia']:.2f}</div>
                        <div style="font-size:10px; color:#64748b;">cos φ</div>
                    </div>
                    <div class="sc-mini">
                        <div style="font-size:10.5px; color:#64748b;">Acum.</div>
                        <div class="scada-mono" style="font-size:1.12rem; font-weight:800; color:#0284c7; margin-top:2px;">{kwh:,.0f}</div>
                        <div style="font-size:10px; color:#64748b;">kWh</div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    """)


def _render_scada_analog_html(item, perfil_cfg, mostrar_tanque=True):
    ai1_cfg = perfil_cfg["ai"]["ai1"]
    ma1 = float(item.get("ai1_ma", 4.0))
    val1 = db.escalar_4_20ma(ma1, ai1_cfg["min"], ai1_cfg["max"])
    col1, _ = _scada_status_color_ai(val1, ai1_cfg)

    span1 = max(0.001, ai1_cfg["max"] - ai1_cfg["min"])
    fill_pct = 0.0 if val1 is None else max(3.0, min(100.0, ((val1 - ai1_cfg["min"]) / span1) * 100.0))
    high_pos = max(5.0, min(95.0, ((perfil_cfg.get("tank_high", ai1_cfg["max"] * 0.85) - ai1_cfg["min"]) / span1) * 100.0))
    low_pos = max(5.0, min(95.0, ((perfil_cfg.get("tank_low", ai1_cfg["min"] + span1 * 0.2) - ai1_cfg["min"]) / span1) * 100.0))

    if col1 == "#dc2626":
        liq_grad = "linear-gradient(180deg, #f87171 0%, #dc2626 100%)"
        pill_cls = "sc-pill-err"
        pill_txt = "NIVEL CRÍTICO" if perfil_cfg.get("widget_tipo") == "tank" else "ALARMA AI1"
    elif col1 == "#d97706":
        liq_grad = "linear-gradient(180deg, #fbbf24 0%, #d97706 100%)"
        pill_cls = "sc-pill-warn"
        pill_txt = "PRECAUCIÓN"
    else:
        liq_grad = "linear-gradient(180deg, #38bdf8 0%, #0284c7 100%)"
        pill_cls = "sc-pill-ok"
        pill_txt = "NIVEL ÓPTIMO" if perfil_cfg.get("widget_tipo") == "tank" else "RANGO ÓPTIMO"

    val1_disp = "ERR" if val1 is None else (f"{val1:.1f}{ai1_cfg['unit']}" if ai1_cfg["unit"] == "%" else f"{val1:.1f} {ai1_cfg['unit']}")

    ai_cards = []
    for k in ["ai1", "ai2", "ai3", "ai4"]:
        c_ai = perfil_cfg["ai"][k]
        ma = float(item.get(f"{k}_ma", 4.0))
        v = db.escalar_4_20ma(ma, c_ai["min"], c_ai["max"])
        col, _ = _scada_status_color_ai(v, c_ai)
        span = max(0.001, c_ai["max"] - c_ai["min"])
        pct = 0.0 if v is None else max(0.0, min(100.0, ((v - c_ai["min"]) / span) * 100.0))

        if v is None:
            v_str = "LAZO AB."
        elif c_ai["max"] >= 500:
            v_str = f"{v:,.0f}"
        elif c_ai["max"] >= 80:
            v_str = f"{v:.0f}"
        else:
            v_str = f"{v:.1f}"

        bar_bg = "linear-gradient(90deg, #0284c7, #10b981)" if col == "#059669" else (
            "linear-gradient(90deg, #d97706, #fbbf24)" if col == "#d97706" else "linear-gradient(90deg, #dc2626, #f87171)"
        )

        ai_cards.append(f"""
        <div class="sc-subcard" style="display:flex; flex-direction:column; justify-content:space-between;">
            <div>
                <div style="display:flex; justify-content:space-between; align-items:flex-start;">
                    <div>
                        <div class="scada-mono" style="font-size:11px; font-weight:700; color:#0284c7;">{k.upper()}</div>
                        <div style="font-size:13px; font-weight:700; color:#0f172a; margin-top:2px;">{c_ai['label']}</div>
                    </div>
                    <div style="display:flex; align-items:baseline; gap:4px;">
                        <span class="scada-mono" style="font-size:1.35rem; font-weight:800; color:{'#dc2626' if col=='#dc2626' else '#0f172a'};">{v_str}</span>
                        <span style="font-size:11.5px; color:#64748b;">{c_ai['unit']}</span>
                    </div>
                </div>
                <div class="sc-bar-track">
                    <div class="sc-bar-fill" style="width:{pct:.1f}%; background:{bar_bg};"></div>
                </div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:11px; color:#64748b;">
                <span class="scada-mono">Lazo: <b style="color:#334155;">{ma:.2f} mA</b></span>
                <span class="scada-mono">{c_ai['min']:g}-{c_ai['max']:g} {c_ai['unit']}</span>
            </div>
        </div>
        """)

    if mostrar_tanque:
        body_ai = f"""
        <div class="sc-grid-ai">
            <div class="sc-subcard" style="display:flex; flex-direction:column; align-items:center; justify-content:space-between; padding:14px 12px;">
                <div style="text-align:center;">
                    <div class="scada-mono" style="font-size:10.5px; font-weight:800; color:#0284c7; letter-spacing:0.6px;">{perfil_cfg.get('widget_titulo', 'NIVEL PROCESO')}</div>
                    <div class="scada-mono" style="font-size:1.55rem; font-weight:800; color:#0f172a; margin-top:2px;">{val1_disp}</div>
                </div>
                <div style="position:relative; width:104px; height:158px; border:2px solid #94a3b8; border-radius:14px; background:#ffffff; overflow:hidden; margin:12px 0; box-shadow:inset 0 2px 6px rgba(15,23,42,0.06);">
                    <div style="position:absolute; bottom:0; left:0; right:0; height:{fill_pct:.1f}%; background:{liq_grad}; border-top:3px solid rgba(255,255,255,0.65); transition:height 0.4s ease;"></div>
                    <div style="position:absolute; bottom:{high_pos:.1f}%; left:0; right:0; border-top:1.5px dashed #d97706;">
                        <span class="scada-mono" style="position:absolute; right:4px; bottom:2px; font-size:9px; font-weight:800; color:#b45309; background:rgba(255,255,255,0.85); padding:0 3px; border-radius:3px;">{perfil_cfg.get('tank_high_label', 'ALTO')}</span>
                    </div>
                    <div style="position:absolute; bottom:{low_pos:.1f}%; left:0; right:0; border-top:1.5px dashed #dc2626;">
                        <span class="scada-mono" style="position:absolute; right:4px; bottom:2px; font-size:9px; font-weight:800; color:#b91c1c; background:rgba(255,255,255,0.85); padding:0 3px; border-radius:3px;">{perfil_cfg.get('tank_low_label', 'BAJO')}</span>
                    </div>
                </div>
                <div style="text-align:center;">
                    <span class="{pill_cls} scada-mono" style="font-size:10px; padding:3px 10px;">{pill_txt}</span>
                    <div class="scada-mono" style="font-size:11px; color:#64748b; margin-top:6px;">{ma1:.2f} mA</div>
                </div>
            </div>

            <div class="sc-grid-2">
                {''.join(ai_cards)}
            </div>
        </div>
        """
    else:
        body_ai = f"""
        <div class="sc-grid-2">
            {''.join(ai_cards)}
        </div>
        """

    return _html_compact(f"""
    <div class="sc-card">
        <div style="margin-bottom:14px;">
            <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                Entradas Analógicas Universales <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#0284c7;">(AI1–AI4 • ADS1115 16-bit)</span>
            </div>
            <div style="font-size:11.8px; color:#64748b;">Lazo industrial 4–20 mA con alimentación interna 24 V DC</div>
        </div>
        {body_ai}
    </div>
    """)


def _esfera_3d_html(color_key, size=11):
    """Renderiza una esfera 3D brillante (roja, amarilla, verde, azul o gris) en HTML inline."""
    grads = {
        "red":   ("radial-gradient(circle at 35% 32%, #fca5a5 0%, #ef4444 45%, #b91c1c 100%)", "rgba(220,38,38,0.42)"),
        "amber": ("radial-gradient(circle at 35% 32%, #fef08a 0%, #f59e0b 48%, #b45309 100%)", "rgba(217,119,6,0.42)"),
        "green": ("radial-gradient(circle at 35% 32%, #86efac 0%, #22c55e 48%, #15803d 100%)", "rgba(22,163,74,0.42)"),
        "blue":  ("radial-gradient(circle at 35% 32%, #93c5fd 0%, #3b82f6 48%, #1d4ed8 100%)", "rgba(37,99,235,0.42)"),
        "slate": ("radial-gradient(circle at 35% 32%, #e2e8f0 0%, #94a3b8 100%)", "rgba(100,116,139,0.30)"),
    }
    bg, sh = grads.get(color_key, grads["slate"])
    return (
        f'<span style="display:inline-block; width:{size}px; height:{size}px; border-radius:50%; '
        f'background:{bg}; box-shadow:0 1px 4px {sh}; vertical-align:middle; flex-shrink:0;"></span>'
    )


def _evaluar_esfera_ble(rssi_dbm):
    """Retorna (color_key, emoji, etiqueta, color_hex) para la señal inalámbrica BLE (RSSI en dBm)."""
    if rssi_dbm is None:
        return "slate", "⚪", "Sin señal", "#64748b"
    r = float(rssi_dbm)
    if r > -70.0:
        return "green", "🟢", "Óptima", "#059669"
    if r >= -85.0:
        return "blue", "🔵", "Buena", "#0284c7"
    if r >= -90.0:
        return "amber", "🟡", "Regular", "#d97706"
    return "amber", "🟡", "Débil", "#d97706"


def _evaluar_esfera_rsi(rsi_val):
    """Retorna (color_key, emoji, etiqueta, idx_fila) para el Índice de Estabilidad de Ryznar (RSI)."""
    if rsi_val is None:
        return "slate", "⚪", "Sin datos", -1
    r = float(rsi_val)
    if r < 5.5:
        return "red", "🔴", "Incrustación severa", 0
    if r < 6.2:
        return "amber", "🟡", "Ligeramente incrustante", 1
    if r <= 6.8:
        return "green", "🟢", "Equilibrada", 2
    if r <= 7.5:
        return "amber", "🟡", "Ligeramente corrosiva / transición", 3
    return "red", "🔴", "Corrosión severa", 4


def _evaluar_esfera_lsi(lsi_val):
    """Retorna (color_key, emoji, etiqueta, idx_fila) para el Índice de Saturación de Langelier (LSI)."""
    if lsi_val is None:
        return "slate", "⚪", "Sin datos", -1
    v = float(lsi_val)
    if v <= -1.0:
        return "red", "🔴", "Corrosiva severa", 0
    if v < -0.5:
        return "amber", "🟡", "Ligeramente corrosiva", 1
    if v <= 0.5:
        return "green", "🟢", "Equilibrada (Óptima)", 2
    if v < 1.0:
        return "amber", "🟡", "Ligeramente incrustante", 3
    return "red", "🔴", "Incrustante severa", 4


def _render_scada_hydro_html(item, baliza_cfg=None):
    hd = db.parsear_datos_ec_hydro(item, baliza_cfg=baliza_cfg)
    lsi_i = hd.get("lsi_info")

    ph_val = f"{hd['ph']:.2f}" if hd["ph"] is not None else "N/D"
    ec_val = f"{hd['ec_us_cm']:,.0f}" if hd["ec_us_cm"] is not None else "N/D"
    tds_val = f"{hd['tds_ppm']:,.0f}" if hd["tds_ppm"] is not None else "N/D"
    orp_val = f"{hd['orp_mv']}" if hd["orp_mv"] is not None else "N/D"
    t_ag = f"{hd['temp_agua_c']:.1f}"

    if lsi_i:
        lsi_num = lsi_i["lsi"]
        rsi_num = lsi_i["rsi"]
        lsi_txt = f"{lsi_num:+.2f}"
        rsi_txt = f"{rsi_num:.2f}"
        phs_txt = f"{lsi_i['phs']:.2f}"
        lsi_col_k, _, lsi_lbl, _ = _evaluar_esfera_lsi(lsi_num)
        rsi_col_k, _, rsi_lbl, _ = _evaluar_esfera_rsi(rsi_num)
        if lsi_i["severidad"] == 2:
            lsi_pill = f'<span class="sc-pill-err scada-mono">{html.escape(lsi_i["clasificacion"].upper())}</span>'
        elif lsi_i["severidad"] == 1:
            lsi_pill = f'<span class="sc-pill-warn scada-mono">{html.escape(lsi_i["clasificacion"].upper())}</span>'
        else:
            lsi_pill = '<span class="sc-pill-ok scada-mono">AGUA EQUILIBRADA (ÓPTIMA)</span>'
        # Mapear LSI [-2.5, +2.5] a [2%, 98%] en barra visual
        cursor_pct = max(2.0, min(98.0, ((lsi_num + 2.5) / 5.0) * 100.0))
    else:
        lsi_txt, rsi_txt, phs_txt = "N/D", "N/D", "N/D"
        lsi_col_k, lsi_lbl, rsi_col_k, rsi_lbl = "slate", "Sin datos", "slate", "Sin datos"
        lsi_pill = '<span class="sc-pill-slate scada-mono">SIN DATOS LSI</span>'
        cursor_pct = 50.0

    esf_lsi = _esfera_3d_html(lsi_col_k, size=11)
    esf_rsi = _esfera_3d_html(rsi_col_k, size=11)
    rsi_title_attr = html.escape(f"RSI (Ryznar): {rsi_txt} — {rsi_lbl}" if rsi_lbl else "RSI (Ryznar)")
    ph_h_txt = f"{hd['probe_health']}%" if hd["probe_health"] is not None else "N/D"
    cal_txt = f"Hace {hd['cal_days']} días" if hd["cal_days"] is not None else "Al día"

    return _html_compact(f"""
    <div class="sc-card" style="border-top:3px solid #0284c7; margin-bottom:8px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div>
                <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                    Calidad de Agua y Equilibrio Químico <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#0284c7;">(EC-Hydro • 3 Islas Aisladas 1500 Vrms)</span>
                </div>
                <div style="font-size:11.8px; color:#64748b;">Diagnóstico continuo de riesgo de corrosión e incrustación (sarro) en calderas y chillers</div>
            </div>
            {lsi_pill}
        </div>

        <div class="sc-grid-2" style="margin-bottom:12px;">
            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="scada-mono" style="font-size:11px; font-weight:700; color:#0284c7;">pH AGUA</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">Óptimo: 6.8–8.5</span>
                </div>
                <div style="display:flex; align-items:baseline; gap:5px; margin-top:5px;">
                    <span class="scada-mono" style="font-size:1.6rem; font-weight:800; color:#0f172a;">{ph_val}</span>
                    <span style="font-size:12px; color:#64748b;">pH (pHs: {phs_txt})</span>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="scada-mono" style="font-size:11px; font-weight:700; color:#0f766e;">CONDUCTIVIDAD / TDS</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">TDS: {tds_val} ppm</span>
                </div>
                <div style="display:flex; align-items:baseline; gap:5px; margin-top:5px;">
                    <span class="scada-mono" style="font-size:1.6rem; font-weight:800; color:#0f172a;">{ec_val}</span>
                    <span style="font-size:12px; color:#64748b;">µS/cm</span>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="scada-mono" style="font-size:11px; font-weight:700; color:#b45309;">POTENCIAL REDOX (ORP)</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">Óptimo: 250–750 mV</span>
                </div>
                <div style="display:flex; align-items:baseline; gap:5px; margin-top:5px;">
                    <span class="scada-mono" style="font-size:1.6rem; font-weight:800; color:#0f172a;">{orp_val}</span>
                    <span style="font-size:12px; color:#64748b;">mV</span>
                </div>
            </div>

            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="scada-mono" style="font-size:11px; font-weight:700; color:#d97706;">TEMP. AGUA (PT1000)</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">ATC activa</span>
                </div>
                <div style="display:flex; align-items:baseline; gap:5px; margin-top:5px;">
                    <span class="scada-mono" style="font-size:1.6rem; font-weight:800; color:#0f172a;">{t_ag}</span>
                    <span style="font-size:12px; color:#64748b;">°C</span>
                </div>
            </div>
        </div>

        <div class="sc-subcard" style="background:#f8fafc;">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
                <div style="display:flex; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; font-weight:800; color:#0f172a;">
                    <span style="display:inline-flex; align-items:center; flex-wrap:wrap; gap:6px;">
                        Índice de Saturación de Langelier (LSI):
                        <span class="scada-mono" style="color:#0284c7; font-size:1.15rem;">{lsi_txt}</span>
                        {esf_lsi}
                        <span style="font-size:11.5px; font-weight:700; color:#334155;">{html.escape(lsi_lbl)}</span>
                    </span>
                    <span title="{rsi_title_attr}" style="display:inline-flex; align-items:center; flex-wrap:wrap; gap:6px; background:#ffffff; border:1px solid #cbd5e1; border-radius:999px; padding:3px 11px; font-size:11.5px; color:#334155;">
                        <span style="font-weight:700;">RSI (Ryznar):</span>
                        <span class="scada-mono" style="font-weight:800; color:#0f172a;">{rsi_txt}</span>
                        {esf_rsi}
                        <span style="font-weight:700; color:#334155;">{html.escape(rsi_lbl)}</span>
                    </span>
                </div>
                <span class="scada-mono" style="font-size:11px; color:#64748b;">Base: Ca²⁺ {hd['dureza_ca_ppm']:.0f} mg/L • Alc. {hd['alcalinidad_ppm']:.0f} mg/L</span>
            </div>
            <div style="position:relative; height:12px; border-radius:999px; overflow:visible; display:flex;">
                <div style="width:30%; background:#dc2626; border-radius:999px 0 0 999px;"></div>
                <div style="width:10%; background:#f59e0b;"></div>
                <div style="width:20%; background:#10b981;"></div>
                <div style="width:10%; background:#f59e0b;"></div>
                <div style="width:30%; background:#ea580c; border-radius:0 999px 999px 0;"></div>
                <div style="position:absolute; left:{cursor_pct:.1f}%; top:-4px; width:8px; height:20px; background:#0f172a; border:2px solid #ffffff; border-radius:4px; box-shadow:0 2px 6px rgba(15,23,42,0.45); transform:translateX(-50%);"></div>
            </div>
            <div class="scada-mono" style="display:flex; justify-content:space-between; font-size:10.5px; color:#64748b; margin-top:7px;">
                <span>-2.5 (Corrosión)</span>
                <span>-0.5</span>
                <span>0.0 (Equilibrada)</span>
                <span>+0.5</span>
                <span>+2.5 (Sarro)</span>
            </div>
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-top:9px; padding-top:8px; border-top:1px dashed #cbd5e1; font-size:11.5px; color:#475569;">
                <span>🧪 <b>Salud electrodo pH:</b> <span class="scada-mono">{ph_h_txt}</span></span>
                <span>🗓️ <b>Última calibración:</b> <span class="scada-mono">{cal_txt}</span></span>
                <span>⚡ <b>Alimentación:</b> <span class="scada-mono">{html.escape(hd['fuente_alim'])}</span></span>
            </div>
        </div>
    </div>
    """)


def _render_scada_hydro_info_expanders(item, baliza_cfg=None):
    """
    Desplegables interactivos bajo la tarjeta EC-Hydro:
      - Izquierda: Escala de diagnóstico del Índice de Saturación de Langelier (LSI)
      - Derecha: Explicación, fórmula y escala del Índice de Estabilidad de Ryznar (RSI)
    Resalta automáticamente la fila correspondiente a la lectura en vivo actual.
    """
    hd = db.parsear_datos_ec_hydro(item, baliza_cfg=baliza_cfg)
    lsi_i = hd.get("lsi_info")
    lsi_val = lsi_i["lsi"] if lsi_i else None
    rsi_val = lsi_i["rsi"] if lsi_i else None
    phs_val = lsi_i["phs"] if lsi_i else None
    ph_val = hd.get("ph")

    _, lsi_emo, _, lsi_idx_act = _evaluar_esfera_lsi(lsi_val)
    _, rsi_emo, _, rsi_idx_act = _evaluar_esfera_rsi(rsi_val)

    lsi_btn_lbl = (
        f"{lsi_emo} Índice de Saturación de Langelier (LSI: {lsi_val:+.2f}) — Ver escala de diagnóstico"
        if lsi_val is not None else
        "ℹ️ Índice de Saturación de Langelier (LSI) — Ver escala de diagnóstico"
    )
    rsi_btn_lbl = (
        f"{rsi_emo} Índice de Estabilidad de Ryznar (RSI: {rsi_val:.2f}) — Ver explicación y escala"
        if rsi_val is not None else
        "ℹ️ Índice de Estabilidad de Ryznar (RSI) — Ver explicación y escala"
    )

    c_lsi_exp, c_rsi_exp = st.columns(2, gap="small")

    with c_lsi_exp:
        with st.expander(lsi_btn_lbl, expanded=False):
            st.markdown(
                "El **Índice de Saturación de Langelier (LSI)** indica la tendencia del agua a "
                "**depositar carbonato de calcio (sarro)** cuando es positivo o a **corroer tuberías metálicas** cuando es negativo."
            )
            st.latex(r"\text{LSI} = \text{pH}_{\text{real}} - \text{pH}_s")
            if lsi_val is not None and ph_val is not None and phs_val is not None:
                st.caption(f"Cálculo actual: `LSI = {ph_val:.2f} − {phs_val:.2f} = {lsi_val:+.2f}`")

            filas_lsi = [
                ("≤ −1,0", "red", "Corrosiva severa", "Alto riesgo de picadura y perforación de tuberías"),
                ("−1,0 a −0,5", "amber", "Ligeramente corrosiva", "Tendencia moderada a atacar metal; vigilar pH/alcalinidad"),
                ("−0,5 a +0,5", "green", "Equilibrada (Óptima)", "Agua estable, sin formación de sarro ni corrosión"),
                ("+0,5 a +1,0", "amber", "Ligeramente incrustante", "Inicio de formación de sarro; revisar purga"),
                ("≥ +1,0", "red", "Incrustante severa", "Formación rápida de sarro en tubos e intercambiadores"),
            ]
            tr_lsi = []
            for idx_f, (rng_s, col_k, diag_s, desc_s) in enumerate(filas_lsi):
                es_act = (idx_f == lsi_idx_act)
                bg_row = "background-color:#eff6ff; font-weight:700;" if es_act else ""
                tag_act = f' <span style="background:#dbeafe; color:#1d4ed8; padding:1px 6px; border-radius:6px; font-size:10.5px; font-weight:800;">tu caso: {lsi_val:+.2f}</span>' if es_act else ""
                tr_lsi.append(
                    f'<tr style="{bg_row}">'
                    f'<td style="padding:7px 9px; border-bottom:1px solid #e2e8f0; white-space:nowrap; font-family:monospace; font-weight:700;">{html.escape(rng_s)}</td>'
                    f'<td style="padding:7px 9px; border-bottom:1px solid #e2e8f0; white-space:nowrap;">{_esfera_3d_html(col_k, 10)} <b style="margin-left:4px;">{html.escape(diag_s)}</b>{tag_act}</td>'
                    f'<td style="padding:7px 9px; border-bottom:1px solid #e2e8f0; color:#475569; font-size:11.8px;">{html.escape(desc_s)}</td>'
                    f'</tr>'
                )
            st.markdown(_html_compact(f"""
            <table style="width:100%; border-collapse:collapse; font-size:12px; color:#0f172a;">
                <thead>
                    <tr style="background:#f1f5f9; text-align:left; font-size:11px; color:#475569;">
                        <th style="padding:7px 9px; border-bottom:1.5px solid #cbd5e1;">Rango de LSI</th>
                        <th style="padding:7px 9px; border-bottom:1.5px solid #cbd5e1;">Diagnóstico en Portal</th>
                        <th style="padding:7px 9px; border-bottom:1.5px solid #cbd5e1;">Significado práctico</th>
                    </tr>
                </thead>
                <tbody>{''.join(tr_lsi)}</tbody>
            </table>
            """), unsafe_allow_html=True)

    with c_rsi_exp:
        with st.expander(rsi_btn_lbl, expanded=False):
            st.markdown(
                "El **Índice de Estabilidad de Ryznar (RSI)** es un indicador complementario al **LSI** que mide la "
                "**intensidad real** de incrustación o corrosión del agua. Mientras el LSI te dice *hacia qué lado* se inclina "
                "el agua (positivo = sarro, negativo = corrosión), el RSI —que siempre es un número positivo— es más estricto "
                "para cuantificar qué tan agresivo es ese comportamiento en tuberías e intercambiadores de calor."
            )
            st.latex(r"\text{RSI} = 2 \cdot \text{pH}_s - \text{pH}_{\text{real}}")
            if rsi_val is not None and ph_val is not None and phs_val is not None:
                st.caption(f"Cálculo actual: `RSI = 2 × {phs_val:.2f} − {ph_val:.2f} = {rsi_val:.2f}`")

            filas_rsi = [
                ("< 5,5", "red", "Incrustación severa", "(formación rápida de sarro)"),
                ("5,5 a 6,2", "amber", "Ligeramente incrustante", ""),
                ("6,2 a 6,8", "green", "Equilibrada", "(zona neutra ideal)"),
                ("6,8 a 7,5", "amber", "Ligeramente corrosiva / transición", ""),
                ("> 7,5", "red", "Corrosión severa", "(ataque activo al acero y cobre)"),
            ]
            tr_rsi = []
            for idx_f, (rng_s, col_k, diag_s, desc_s) in enumerate(filas_rsi):
                es_act = (idx_f == rsi_idx_act)
                bg_row = "background-color:#eff6ff; font-weight:700;" if es_act else ""
                tag_act = f' <span style="background:#dbeafe; color:#1d4ed8; padding:1px 6px; border-radius:6px; font-size:10.5px; font-weight:800;">tu caso: {rsi_val:.2f}</span>' if es_act else ""
                desc_html = f' <span style="color:#475569; font-weight:400;">{html.escape(desc_s)}</span>' if desc_s else ""
                tr_rsi.append(
                    f'<tr style="{bg_row}">'
                    f'<td style="padding:7px 9px; border-bottom:1px solid #e2e8f0; white-space:nowrap; font-family:monospace; font-weight:700;">{html.escape(rng_s)}</td>'
                    f'<td style="padding:7px 9px; border-bottom:1px solid #e2e8f0;">{_esfera_3d_html(col_k, 10)} <b style="margin-left:4px;">{html.escape(diag_s)}</b>{desc_html}{tag_act}</td>'
                    f'</tr>'
                )
            st.markdown(_html_compact(f"""
            <table style="width:100%; border-collapse:collapse; font-size:12px; color:#0f172a;">
                <thead>
                    <tr style="background:#f1f5f9; text-align:left; font-size:11px; color:#475569;">
                        <th style="padding:7px 9px; border-bottom:1.5px solid #cbd5e1;">Rango de RSI</th>
                        <th style="padding:7px 9px; border-bottom:1.5px solid #cbd5e1;">Comportamiento del agua</th>
                    </tr>
                </thead>
                <tbody>{''.join(tr_rsi)}</tbody>
            </table>
            """), unsafe_allow_html=True)


def _render_scada_rtd_html(item, perfil_cfg, modo_hardware="baliza_cableada"):
    es_air_temp = modo_hardware in ("ec_air", "hibrido")
    if es_air_temp:
        t_carcasa = float(item.get("pt100_1") or item.get("temperatura") or 0.0)
        t_devanado_est = round(t_carcasa + 18.0, 1) if t_carcasa > 0 else 0.0
        tarjetas_temp = [
            ("TMP117 • CARCASA", "Temp. Superficial Motor (Carcasa)", t_carcasa, 75.0, 85.0, 130.0, "Máx: 85 °C"),
            ("ESTIMADO (+18 °C)", "Temp. Devanado Motor (Estimada)", t_devanado_est, 95.0, 110.0, 155.0, "Clase F: 110 °C"),
        ]
        rtd_cards = []
        for tag, lbl, val, wn_hi, al_hi, max_sc, rango_txt in tarjetas_temp:
            pct = max(3.0, min(100.0, (val / max_sc) * 100.0))
            if val >= al_hi:
                val_col, grad = "#dc2626", "linear-gradient(90deg, #f59e0b, #dc2626)"
            elif val >= wn_hi:
                val_col, grad = "#d97706", "linear-gradient(90deg, #fbbf24, #d97706)"
            else:
                val_col, grad = "#0f172a", "linear-gradient(90deg, #0284c7, #10b981)"
            rtd_cards.append(f"""
            <div class="sc-subcard">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <span class="scada-mono" style="font-size:11px; font-weight:700; color:#d97706;">{tag}</span>
                    <span class="scada-mono" style="font-size:10.5px; color:#64748b;">{rango_txt}</span>
                </div>
                <div style="font-size:13px; font-weight:700; color:#0f172a; margin-top:3px;">{lbl}</div>
                <div style="display:flex; align-items:baseline; gap:5px; margin-top:6px;">
                    <span class="scada-mono" style="font-size:1.55rem; font-weight:800; color:{val_col};">{val:.1f}</span>
                    <span style="font-size:12px; color:#64748b;">°C</span>
                </div>
                <div class="sc-bar-track" style="margin-bottom:0;">
                    <div class="sc-bar-fill" style="width:{pct:.1f}%; background:{grad};"></div>
                </div>
            </div>
            """)
        return _html_compact(f"""
        <div class="sc-card">
            <div style="margin-bottom:12px;">
                <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                    Temperatura de Motor <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#d97706;">(EC-Air • TI TMP117 ±0.1 °C)</span>
                </div>
                <div style="font-size:11.8px; color:#64748b;">Medición directa en carcasa + estimación térmica de devanado (+18 °C)</div>
            </div>
            <div class="sc-grid-2">{''.join(rtd_cards)}</div>
        </div>
        """)
    tags_rtd = [("pt100_1", "PT100-1"), ("pt100_2", "PT100-2")]
    rtd_cards = []
    for pt_k, tag in tags_rtd:
        c_pt = perfil_cfg["pt100"][pt_k]
        val = float(item.get(pt_k, 0.0))
        al_lo = c_pt.get("alarm_low")
        wn_lo = c_pt.get("warn_low")
        wn_hi = c_pt.get("warn_high")
        al_hi = c_pt.get("alarm_high")

        min_sc = float(c_pt.get("min_scale", -40.0 if (al_lo is not None and float(al_lo) < 0) else 0.0))
        max_sc = float(c_pt.get("max_scale", 300.0))
        if max_sc <= min_sc:
            max_sc = min_sc + 100.0
        pct = max(3.0, min(100.0, ((val - min_sc) / (max_sc - min_sc)) * 100.0))

        is_al = (al_hi is not None and val >= float(al_hi)) or (al_lo is not None and val <= float(al_lo))
        is_wn = (not is_al) and ((wn_hi is not None and val >= float(wn_hi)) or (wn_lo is not None and val <= float(wn_lo)))

        if is_al:
            val_col = "#dc2626"
            grad = "linear-gradient(90deg, #f59e0b, #dc2626)"
        elif is_wn:
            val_col = "#d97706"
            grad = "linear-gradient(90deg, #fbbf24, #d97706)"
        else:
            val_col = "#0f172a"
            grad = "linear-gradient(90deg, #0284c7, #10b981)"

        if al_lo is not None and al_hi is not None:
            rango_txt = f"Seguro: {float(al_lo):g} a {float(al_hi):g} °C"
        elif al_lo is not None:
            rango_txt = f"Mín: {float(al_lo):g} °C"
        elif al_hi is not None:
            rango_txt = f"Máx: {float(al_hi):g} °C"
        else:
            rango_txt = "RTD 3-hilos"

        rtd_cards.append(f"""
        <div class="sc-subcard">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span class="scada-mono" style="font-size:11px; font-weight:700; color:#d97706;">{tag}</span>
                <span class="scada-mono" style="font-size:10.5px; color:#64748b;">{rango_txt}</span>
            </div>
            <div style="font-size:13px; font-weight:700; color:#0f172a; margin-top:3px;">{c_pt['label']}</div>
            <div style="display:flex; align-items:baseline; gap:5px; margin-top:6px;">
                <span class="scada-mono" style="font-size:1.55rem; font-weight:800; color:{val_col};">{val:.1f}</span>
                <span style="font-size:12px; color:#64748b;">°C</span>
            </div>
            <div class="sc-bar-track" style="margin-bottom:0;">
                <div class="sc-bar-fill" style="width:{pct:.1f}%; background:{grad};"></div>
            </div>
        </div>
        """)

    return _html_compact(f"""
    <div class="sc-card">
        <div style="margin-bottom:12px;">
            <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                {"Temperatura de Contacto Inalámbrica" if es_air_temp else "Temperatura Industrial RTD"} <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#d97706;">{"(EC-Air • TI TMP117 ±0.1 °C)" if es_air_temp else "(2× MAX31865 • Cableado)"}</span>
            </div>
            <div style="font-size:11.8px; color:#64748b;">{"Acoplamiento térmico directo al pedestal AISI 316L (-55 a +150 °C)" if es_air_temp else "Sondas PT100 de alta precisión (-50 a +400 °C)"}</div>
        </div>
        <div class="sc-grid-2">
            {''.join(rtd_cards)}
        </div>
    </div>
    """)


def _render_scada_vib_html(item, modo_hardware="baliza_cableada"):
    vib = float(item.get("vibracion_rms", 0.0))
    if vib < 1.8:
        z_pill = '<span class="sc-pill-ok scada-mono">ZONA A — ÓPTIMO</span>'
    elif vib < 4.5:
        z_pill = '<span class="sc-pill-cyan scada-mono">ZONA B — SATISFACTORIO</span>'
    elif vib < 7.1:
        z_pill = '<span class="sc-pill-warn scada-mono">ZONA C — RESTRINGIDO</span>'
    else:
        z_pill = '<span class="sc-pill-err scada-mono">ZONA D — DAÑO INMINENTE</span>'

    cursor_pct = max(1.0, min(98.5, (vib / 10.0) * 100.0))

    return _html_compact(f"""
    <div class="sc-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px;">
            <div>
                <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                    {"Vibración Triaxial RMS" if modo_hardware in ("ec_air", "hibrido") else "Vibración RMS"} <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#059669;">{"(EC-Air • IIS3DWB • ISO 20816)" if modo_hardware in ("ec_air", "hibrido") else "(ISO 20816 • Cableado)"}</span>
                </div>
                <div style="font-size:11.8px; color:#64748b;">{"Acelerómetro MEMS 6 kHz acoplado rígidamente en carcasa/rodamientos" if modo_hardware in ("ec_air", "hibrido") else "Velocidad de vibración en carcasa/rodamientos"}</div>
            </div>
            {z_pill}
        </div>
        <div style="display:flex; align-items:baseline; gap:8px; margin:8px 0 12px 0;">
            <span class="scada-mono" style="font-size:1.85rem; font-weight:800; color:{'#dc2626' if vib>=7.1 else '#0f172a'};">{vib:.2f}</span>
            <span class="scada-mono" style="font-size:12.5px; color:#64748b;">mm/s RMS</span>
        </div>
        <div style="position:relative; height:12px; border-radius:999px; overflow:visible; display:flex;">
            <div style="width:18%; background:#10b981; border-radius:999px 0 0 999px;"></div>
            <div style="width:27%; background:#0284c7;"></div>
            <div style="width:26%; background:#f59e0b;"></div>
            <div style="width:29%; background:#dc2626; border-radius:0 999px 999px 0;"></div>
            <div style="position:absolute; left:{cursor_pct:.1f}%; top:-4px; width:8px; height:20px; background:#0f172a; border:2px solid #ffffff; border-radius:4px; box-shadow:0 2px 6px rgba(15,23,42,0.45); transform:translateX(-50%);"></div>
        </div>
        <div class="scada-mono" style="display:flex; justify-content:space-between; font-size:10.5px; color:#64748b; margin-top:8px;">
            <span>0.0 (A)</span>
            <span>1.8 (B)</span>
            <span>4.5 (C)</span>
            <span>7.1 (D)</span>
            <span>10+ mm/s</span>
        </div>
    </div>
    """)


def _render_scada_ec_air_salud_html(item):
    sal = db.parsear_salud_ec_air(item)
    bv, bp, rssi, t_pcb = sal["batt_v"], sal["batt_pct"], sal["rssi_dbm"], sal["temp_pcb_c"]
    ble_col_k, _, ble_lbl, ble_hex = _evaluar_esfera_ble(rssi)
    esf_ble = _esfera_3d_html(ble_col_k, size=9)

    bat_disp = f"{bv:.2f} V ({bp}%)" if (bv is not None and bp is not None) else (f"{bv:.2f} V" if bv is not None else "N/D")
    bat_col = "#dc2626" if (bv is not None and bv <= 2.75) else ("#d97706" if (bv is not None and bv <= 2.95) else "#059669")
    rssi_disp = f"{rssi} dBm" if rssi is not None else "N/D"
    xyz_disp = sal["vib_xyz"] or "N/D"
    fft_disp = f"{sal['peak_freq_hz']:.1f} Hz" if sal["peak_freq_hz"] is not None else "N/D"
    kurt_disp = f"K = {sal['kurtosis']:.1f}" if sal["kurtosis"] is not None else "N/D"

    return _html_compact(f"""
    <div class="sc-card" style="border-top:3px solid #10b981;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:12px;">
            <div>
                <div style="font-size:1.02rem; font-weight:800; color:#0f172a;">
                    Salud y Espectro del Nodo Inalámbrico <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#059669;">(EC-Air BLE 5.0 • IIS3DWB)</span>
                </div>
                <div style="font-size:11.6px; color:#64748b;">Diagnóstico triaxial, frecuencia dominante FFT, curtosis de rodamientos y estado del nodo</div>
            </div>
            <span class="sc-pill-ok scada-mono">BLE 5.0 ACTIVO</span>
        </div>
        <div class="sc-grid-3" style="margin-bottom:10px;">
            <div class="sc-subcard">
                <div style="font-size:10.8px; color:#64748b;">Vibración Ejes X / Y / Z</div>
                <div class="scada-mono" style="font-size:0.98rem; font-weight:800; color:#0f172a; margin-top:3px;">{html.escape(xyz_disp)}</div>
            </div>
            <div class="sc-subcard">
                <div style="font-size:10.8px; color:#64748b;">Pico FFT / Curtosis</div>
                <div class="scada-mono" style="font-size:0.98rem; font-weight:800; color:#0284c7; margin-top:3px;">{fft_disp} • {kurt_disp}</div>
            </div>
            <div class="sc-subcard">
                <div style="font-size:10.8px; color:#64748b;">Temp. Interna PCB Nodo</div>
                <div class="scada-mono" style="font-size:0.98rem; font-weight:800; color:#0f172a; margin-top:3px;">{t_pcb:.1f} °C</div>
            </div>
        </div>
        <div class="sc-grid-2">
            <div class="sc-mini" style="background:#f0fdf4; border-color:#bbf7d0;">
                <div style="font-size:10.5px; color:#166534;">Batería Pila 1/2 AA (3.6 V)</div>
                <div class="scada-mono" style="font-size:1.05rem; font-weight:800; color:{bat_col}; margin-top:2px;">{bat_disp}</div>
            </div>
            <div class="sc-mini" style="background:#f0f9ff; border-color:#bae6fd;">
                <div style="font-size:10.5px; color:#0369a1;">Señal Inalámbrica BLE</div>
                <div class="scada-mono" style="font-size:1.02rem; font-weight:800; color:{ble_hex}; margin-top:2px;">
                    {rssi_disp} &nbsp; {esf_ble} <span>{ble_lbl}</span>
                </div>
            </div>
        </div>
    </div>
    """)


def _render_scada_digital_html(item, perfil_cfg):
    di_cards = []
    for k in ["di1", "di2", "di3", "di4"]:
        c_di = perfil_cfg["di"][k]
        val = int(item.get(k, 0))
        dtype = c_di.get("type", "info")

        if dtype == "alarm_on" and val == 1:
            led_cls, st_txt, st_col = "sc-led-red", "ALARMA (1)", "#dc2626"
        elif dtype == "alarm_off" and val == 0:
            led_cls, st_txt, st_col = "sc-led-red", "FALLA (0)", "#dc2626"
        elif dtype == "warn_on" and val == 1:
            led_cls, st_txt, st_col = "sc-led-amber", "AVISO (1)", "#d97706"
        elif val == 1:
            led_cls, st_txt, st_col = "sc-led-green", "ACTIVO (1)", "#059669"
        else:
            led_cls, st_txt, st_col = "sc-led-off", "NORMAL (0)", "#059669"

        di_cards.append(f"""
        <div class="sc-subcard" style="display:flex; justify-content:space-between; align-items:center; padding:12px 15px;">
            <div style="display:flex; align-items:center; gap:12px;">
                <span class="{led_cls}"></span>
                <div>
                    <div class="scada-mono" style="font-size:10.5px; color:#64748b; font-weight:700;">{k.upper()}</div>
                    <div style="font-size:13px; font-weight:700; color:#0f172a;">{c_di['label']}</div>
                </div>
            </div>
            <span class="scada-mono" style="font-size:11.5px; font-weight:700; color:{st_col};">{st_txt}</span>
        </div>
        """)

    return _html_compact(f"""
    <div class="sc-card">
        <div style="margin-bottom:12px;">
            <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                Entradas Digitales <span class="scada-mono" style="font-size:0.82rem; font-weight:600; color:#059669;">(DI1–DI4 • LTV-847)</span>
            </div>
            <div style="font-size:11.8px; color:#64748b;">Contactos secos / 24 V DC aislados ópticamente</div>
        </div>
        <div class="sc-grid-2">
            {''.join(di_cards)}
        </div>
    </div>
    """)


def _render_scada_modbus_html(item, perfil_cfg, baliza_cfg=None):
    modbus = item.get("modbus_data") or {}
    mb_cards = []
    ok_safe_mb = ("SIN FALLA", "NINGUNA", "NORMAL", "OK", "RUN AUTO", "CONFORME", "EN FUEGO", "LISTO")
    err_tokens_mb = ("CORTE", "FALLA", "FAULT", "TRIP", "ERROR", "BAJA", "ALTA", "CAVIT", "DESVIAC", "ALARMA", "OVERHEAT", "SOBRE", "OC ", "OV ", "OH ", "GFF", "LU ")
    _claves_ec_air_ya_mostradas = {"Batería EC-Air", "Batería Nodo", "Señal RF (RSSI)", "Señal BLE (RSSI)", "Vib. X/Y/Z", "Vibración X/Y/Z", "Pico FFT / Curtosis", "FFT / Curtosis"}
    _modo_hw_f = db.normalizar_modo_hardware((baliza_cfg or {}).get("modo_hardware"), item.get("baliza_id", ""), item.get("perfil_equipo", ""))
    for mk, mv in modbus.items():
        if _modo_hw_f in ("ec_air", "hibrido") and str(mk) in _claves_ec_air_ya_mostradas:
            continue
        mv_str = str(mv)
        up_mv = mv_str.upper()
        es_safe = any(s in up_mv for s in ok_safe_mb)
        es_err_mb = (not es_safe) and any(w in up_mv for w in err_tokens_mb)
        mb_cards.append(f"""
        <div class="sc-subcard" style="padding:12px 14px;">
            <div style="font-size:11px; color:#64748b; margin-bottom:4px;">{html.escape(str(mk))}</div>
            <div class="scada-mono" style="font-size:1.05rem; font-weight:800; color:{'#dc2626' if es_err_mb else '#0f172a'};">{html.escape(mv_str)}</div>
        </div>
        """)

    if not mb_cards:
        mb_cards.append('<div class="sc-subcard"><div style="color:#64748b; font-size:12px;">Sin registros Modbus RTU configurados en este nodo.</div></div>')

    modo_hw_mb = db.normalizar_modo_hardware(
        (baliza_cfg or {}).get("modo_hardware"), item.get("baliza_id", ""), item.get("perfil_equipo", "")
    )
    mb_label = perfil_cfg.get("modbus_label", "Controlador Industrial")
    mb_meta = perfil_cfg.get("modbus_meta", "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01")
    mb_title_pref = "Bus RS-485 Modbus RTU"
    mb_rx_badge = "• TX/RX ACTIVO"

    vfd_k_cfg = ((baliza_cfg or {}).get("vfd_marca") or "ninguno").strip()
    if modo_hw_mb == "ec_air":
        if vfd_k_cfg != "ninguno" and vfd_k_cfg in db.VFD_MARCAS_MODBUS:
            vi = db.VFD_MARCAS_MODBUS[vfd_k_cfg]
            mb_title_pref = "Bus RS-485 Modbus RTU (VFD)"
            mb_label = f"{vi['nombre']} ({vi['series']})"
            mb_meta = f"SP3485 / ISO3082 • {vi['baud']} • Slave ID: {int((baliza_cfg or {}).get('modbus_slave_id') or 1):02d} • vía Baliza Padre"
            mb_rx_badge = "• RS-485 VFD"
        else:
            mb_title_pref = "Telemetría Inalámbrica BLE 5.0"
            mb_label = "Diagnóstico Espectral & Salud EC-Air"
            mb_meta = "Raytac MDBT50-512K (nRF52833) • Trama 24 B CRC8 • Gateway BLE → Supabase"
            mb_rx_badge = "• BLE 5.0 RX"
    else:
        if baliza_cfg:
            vfd_k = (baliza_cfg.get("vfd_marca") or "ninguno").strip()
            if vfd_k != "ninguno" and vfd_k in db.VFD_MARCAS_MODBUS:
                vi = db.VFD_MARCAS_MODBUS[vfd_k]
                mb_label = f"{vi['nombre']} ({vi['series']})"
                mb_meta = f"SP3485 / ISO3082 • {vi['baud']} • Slave ID: {int(baliza_cfg.get('modbus_slave_id') or 1):02d}"
        if modo_hw_mb == "hibrido":
            mb_title_pref = "Bus RS-485 + Telemetría EC-Air BLE"
            ec_p = (baliza_cfg or {}).get("ec_air_node_id") or "EC-AIR"
            mb_meta = f"{mb_meta}  |  BLE 5.0: {ec_p}"
            mb_rx_badge = "• RS-485 + BLE"

    return _html_compact(f"""
    <div class="sc-card">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:14px;">
            <div style="display:flex; align-items:center; gap:11px;">
                <div style="width:36px; height:36px; border-radius:9px; background:#eef2ff; border:1px solid #c7d2fe; display:flex; align-items:center; justify-content:center;">
                    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="#4f46e5" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <polyline points="17 1 21 5 17 9"></polyline><path d="M3 11V9a4 4 0 0 1 4-4h14"></path>
                        <polyline points="7 23 3 19 7 15"></polyline><path d="M21 13v2a4 4 0 0 1-4 4H3"></path>
                    </svg>
                </div>
                <div>
                    <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">
                        {html.escape(mb_title_pref)} — <span style="color:#0284c7;">{html.escape(mb_label)}</span>
                    </div>
                    <div class="scada-mono" style="font-size:11px; color:#64748b;">{html.escape(mb_meta)}</div>
                </div>
            </div>
            <span class="sc-pill-cyan scada-mono">{mb_rx_badge}</span>
        </div>
        <div class="sc-grid-3">
            {''.join(mb_cards)}
        </div>
    </div>
    """)


# ==========================================
# DASHBOARD PRINCIPAL
# ==========================================
def _reproducir_voz_alerta_ticket(texto_voz, nonce_id, tipo_tono="ticket", auto_arm_after=False):
    """
    Reproduce el tono de alerta industrial y el anuncio por voz a través del motor unificado de BETA
    (evita bloqueos de speechSynthesis en Chrome y permite responder por voz a las opciones en pantalla).
    """
    try:
        jcfg_v = db.get_beta_config()
    except Exception:
        jcfg_v = {}
    modulo_beta.reproducir_voz_beta_js(
        texto_voz,
        nonce_id,
        con_chime=True,
        jcfg=jcfg_v,
        forzar_completo=True,
        tone_kind=tipo_tono or "ticket",
        auto_arm_after=bool(auto_arm_after),
    )


def _render_bloque_salud_plan_vencimiento(items, titulo_scope):
    """Bloque 3: Porcentaje del plan sin vencer y vencido (sobre pendientes y total)."""
    sal = db.calcular_salud_plan_vencimiento(items)
    if sal["total"] == 0:
        return
    pct_sv = sal["pct_sin_vencer"]
    pct_vn = sal["pct_vencido"]
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(
            f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">'
            f'<span style="font-size:1.0rem; font-weight:800; color:#0f294a;">📊 Estado de Vencimiento del Plan ({html.escape(str(titulo_scope))})</span>'
            f'<span style="font-size:12px; font-weight:700; color:#475569;">Pendientes: {sal["pendientes"]} de {sal["total"]} tareas • Ejecutadas: {sal["ejecutados"]} ({sal["pct_ejecutado_tot"]:.1f}%)</span>'
            f'</div>',
            unsafe_allow_html=True,
        )
        c1, c2, c3 = st.columns(3)
        c1.metric("🟢 Plan Sin Vencer (A Tiempo)", f"{pct_sv:.1f}%", f"{sal['sin_vencer']} tarea(s) pendientes a tiempo")
        c2.metric("🔴 Plan Vencido (Atrasado)", f"{pct_vn:.1f}%", f"{sal['vencidos']} tarea(s) vencidas", delta_color="inverse")
        c3.metric("✅ Avance Ejecutado", f"{sal['pct_ejecutado_tot']:.1f}%", f"{sal['ejecutados']} / {sal['total']} completadas")

        w_sv = max(0.0, min(100.0, pct_sv))
        w_vn = max(0.0, min(100.0, pct_vn))
        st.markdown(_html_compact(f"""
        <div style="margin-top:4px;">
            <div style="display:flex; width:100%; height:14px; border-radius:999px; overflow:hidden; background:#e2e8f0; border:1px solid #cbd5e1;">
                <div style="width:{w_sv:.1f}%; background:linear-gradient(90deg, #10b981, #059669);" title="Sin vencer: {pct_sv:.1f}%"></div>
                <div style="width:{w_vn:.1f}%; background:linear-gradient(90deg, #ef4444, #dc2626);" title="Vencido: {pct_vn:.1f}%"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:11.5px; font-weight:700; margin-top:5px;">
                <span style="color:#059669;">🟢 Sin vencer: {pct_sv:.1f}% ({sal['sin_vencer']})</span>
                <span style="color:#dc2626;">🔴 Vencido: {pct_vn:.1f}% ({sal['vencidos']})</span>
            </div>
        </div>
        """), unsafe_allow_html=True)


def _render_bloque_proximos_7_dias(max_height=310):
    """Bloque 4: Próximos mantenimientos de la siguiente semana (7 días)."""
    prox = db.get_proximos_mantenimientos_semana(dias=7)
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**📆 Próximos Mantenimientos — Siguientes 7 Días ({len(prox)} programados)**")
        if prox:
            df_px = pd.DataFrame(prox)[["Fecha", "Horario", "Equipo", "Área", "Actividad", "Técnico", "Estado"]]
            _render_tabla_industrial(df_px, center_cols=["Fecha", "Horario", "Actividad", "Estado"], max_height=max_height)
        else:
            st.info("No hay mantenimientos preventivos agendados para los próximos 7 días. Puedes agendar fechas desde el Autoprogramador.")


def _render_bloque_solicitudes_urgentes(anio=None, mes=None, can_reassign=False, key_prefix="urg", max_height=310):
    """Bloque 1: Solicitudes más urgentes (activo, técnico, prioridad, estado) + reasignación 1 clic."""
    urgs = db.get_solicitudes_urgentes(limite=12, anio=anio, mes=mes)
    prio_icon = {"Crítica": "🔴 Crítica", "Alta": "🟠 Alta", "Media": "🟡 Media", "Baja": "🟢 Baja"}
    with st.container(border=True):
        st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
        st.markdown(f"**🔥 Solicitudes Más Urgentes ({len(urgs)} abiertas)**")
        if urgs:
            df_u = pd.DataFrame([
                {
                    "Código": u["codigo"],
                    "Prioridad": prio_icon.get(u["prioridad"], u["prioridad"]),
                    "Activo": u["activo"],
                    "Técnico": u["tecnico"],
                    "Estado": u["estado"],
                    "Abierto (h)": f"{u['horas_abierto']:.1f} h",
                }
                for u in urgs
            ])
            _render_tabla_industrial(df_u, center_cols=["Código", "Prioridad", "Estado", "Abierto (h)"], max_height=max_height)

            if can_reassign:
                tecs_act_u = [t["nombre"] for t in db.get_tecnicos_planta(solo_activos=True)]
                with st.expander("🔄 Reasignar Técnico o Prioridad (1 clic)", expanded=False):
                    rc1, rc2, rc3, rc4 = st.columns([1.1, 1.5, 1.0, 0.9], vertical_alignment="bottom")
                    cods_u = [u["codigo"] for u in urgs]
                    sel_cod_u = rc1.selectbox("Ticket", cods_u, key=f"{key_prefix}_cod")
                    u_obj = next((x for x in urgs if x["codigo"] == sel_cod_u), urgs[0])
                    opts_t_u = [""] + tecs_act_u
                    if u_obj["tecnico"] != "Sin asignar" and u_obj["tecnico"] not in opts_t_u:
                        opts_t_u.append(u_obj["tecnico"])
                    cur_t_u = "" if u_obj["tecnico"] == "Sin asignar" else u_obj["tecnico"]
                    sel_tec_u = rc2.selectbox(
                        "Técnico Asignado",
                        opts_t_u,
                        index=opts_t_u.index(cur_t_u) if cur_t_u in opts_t_u else 0,
                        format_func=lambda x: "Sin asignar" if x == "" else x,
                        key=f"{key_prefix}_tec"
                    )
                    sel_pr_u = rc3.selectbox(
                        "Prioridad",
                        db.PRIORIDADES_TICKET,
                        index=db.PRIORIDADES_TICKET.index(u_obj["prioridad"]) if u_obj["prioridad"] in db.PRIORIDADES_TICKET else 2,
                        key=f"{key_prefix}_prio"
                    )
                    if rc4.button("💾 Aplicar", type="primary", use_container_width=True, key=f"{key_prefix}_btn"):
                        ok_r, msg_r = db.update_ticket_asignacion(sel_cod_u, tecnico_asignado=sel_tec_u, prioridad=sel_pr_u)
                        if ok_r:
                            st.success(f"✅ {msg_r}")
                            st.rerun()
                        else:
                            st.error(msg_r)
        else:
            st.success("✅ No hay solicitudes urgentes abiertas en este momento.")


def _render_pantalla_inicio_sin_beta(user, cfg, tabs_perm, w_perm, grupo_dept, sede_activa="Todas las Sedes", multi_sede_activo=False):
    """
    Pantalla de Inicio limpia (sin esfera ni micrófono de BETA) para cuentas
    que tienen habilitada 🏠 Pantalla de Inicio pero NO tienen habilitado el uso de 💠 BETA.
    """
    now_h = datetime.now()
    anio_h = str(now_h.year)
    mes_h = logic.NOMBRES_MESES[now_h.month - 1]
    areas_f = set(db.get_areas_de_sede(sede_activa, cfg)) if multi_sede_activo else None

    nivel_lbl = {
        "gerencial": "🏛️ Nivel Gerencial",
        "admin_interno": "👔 Administrador Interno",
        "custom": "🎛️ Acceso Personalizado",
        "mantenimiento": "🔧 Mantenimiento",
        "otros": f"🏢 {user.get('departamento', 'Planta')}",
    }.get(grupo_dept, f"🏢 {user.get('departamento', 'Planta')}")

    st.markdown(_html_compact(f"""
    <div style="background:linear-gradient(135deg,#0f294a 0%,#163b69 65%,#0284c7 100%);
                border-radius:16px; padding:20px 24px; color:#ffffff; margin-bottom:14px;
                box-shadow:0 4px 16px rgba(15,41,74,0.14);">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
            <div>
                <div style="font-size:1.35rem; font-weight:900; letter-spacing:-0.2px;">
                    🏠 Bienvenido, {html.escape(str(user.get('name', 'Usuario')))}
                </div>
                <div style="font-size:0.88rem; color:#bae6fd; margin-top:4px;">
                    Resumen Operativo de Planta • {mes_h} {anio_h} {f'• {html.escape(sede_activa)}' if multi_sede_activo else ''}
                </div>
            </div>
            <span style="background:rgba(255,255,255,0.16); border:1px solid rgba(255,255,255,0.35);
                         padding:5px 12px; border-radius:999px; font-size:0.8rem; font-weight:700;">
                {html.escape(nivel_lbl)}
            </span>
        </div>
    </div>
    """), unsafe_allow_html=True)

    accesos_cand = [
        (SECCIONES_MENU[0], "📝 Nueva Solicitud"),
        (SECCIONES_MENU[1], "📋 Visor de Solicitudes"),
        (SECCIONES_MENU[3], "🗓️ Plan Preventivo"),
        (SECCIONES_MENU[5], "📊 Visor de Resultados"),
        (SECCIONES_MENU[13], "🏭 Control de Máquinas"),
        (SECCIONES_MENU[12], "💰 Control de Costos"),
    ]
    accesos_ok = [(k, lbl) for k, lbl in accesos_cand if tabs_perm.get(k, False)][:4]
    if accesos_ok:
        q_cols = st.columns(len(accesos_ok))
        for q_c, (sec_k, sec_lbl) in zip(q_cols, accesos_ok):
            if q_c.button(sec_lbl, use_container_width=True, key=f"home_nobeta_go_{sec_k}"):
                st.session_state.seccion_activa = sec_k
                st.rerun()

    if w_perm.get("home_kpis_vivo", True):
        abiertos = [t for t in db.get_tickets("Abierto") if areas_f is None or t.get("area") in areas_f]
        crit_ab = sum(1 for t in abiertos if (t.get("prioridad") or "") == "Crítica")
        alarmas_act = db.get_alertas_automaticas_live(solo_activas=True, limite=100)
        prox_7 = db.get_proximos_mantenimientos_semana(dias=7)
        if areas_f is not None:
            prox_7 = [p for p in prox_7 if p.get("Área") in areas_f]
        reps_bajos = [r for r in db.get_repuestos_inventario() if r["stock_actual"] <= r["stock_minimo"]]

        k1, k2, k3, k4 = st.columns(4)
        k1.metric("🎫 OTs Abiertas", len(abiertos), delta=f"{crit_ab} críticas" if crit_ab else "Sin críticas", delta_color="inverse" if crit_ab else "normal")
        k2.metric("🚨 Alarmas Activas", len(alarmas_act))
        k3.metric("📆 PMs Próx. 7 Días", len(prox_7))
        k4.metric("📦 Repuestos Stock Bajo", len(reps_bajos))

    if w_perm.get("home_kpis_pmp", True):
        matriz_h = db.get_matriz_solicitudes()
        filas_m = [x for x in matriz_h.get(anio_h, {}).get(mes_h, []) if areas_f is None or x.get("area") in areas_f]
        p_prog = sum(int(x.get("prevProgramados", 0)) for x in filas_m)
        p_real = sum(int(x.get("prevRealizados", 0)) for x in filas_m)
        p_pend = max(0, p_prog - p_real)
        pct_pmp = round((p_real / p_prog) * 100.0, 1) if p_prog > 0 else 0.0
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("🗓️ PMs Programados", p_prog)
        m2.metric("✅ PMs Ejecutados", p_real)
        m3.metric("⏳ Pendientes (Backlog)", p_pend)
        m4.metric("📈 Cumplimiento PMP", f"{pct_pmp:.1f}%")

    if w_perm.get("home_urgentes", True):
        _render_bloque_solicitudes_urgentes(anio=anio_h, mes=mes_h, can_reassign=False, key_prefix="home_nb_urg", max_height=420)

    if w_perm.get("home_prox_7d", True):
        _render_bloque_proximos_7_dias(max_height=420)


def render_dashboard():
    user = st.session_state.current_user
    user_role = get_user_role(user)
    is_superadmin = (user_role == "superadmin")
    is_admin_interno = (user_role == "admin_interno")
    is_admin = is_superadmin or is_admin_interno
    can_close_tickets = is_admin or (user.get("departamento") == "Mantenimiento")

    # Registrar actividad humana real (las ejecuciones de fragmentos en segundo plano no reinician este reloj)
    if not st.session_state.pop("_skip_activity_bump", False):
        st.session_state["last_human_activity_ts"] = time.time()

    # Modo Pantalla Taller: oculta la barra lateral y optimiza legibilidad a distancia
    if st.session_state.get("modo_pantalla_taller", False):
        st.markdown("""
        <style>
            section[data-testid="stSidebar"],
            [data-testid="stSidebarCollapsedControl"] {
                display: none !important;
            }
            .block-container {
                max-width: 100% !important;
                padding-left: 1.6rem !important;
                padding-right: 1.6rem !important;
            }
            div[data-testid="stMetricValue"] {
                font-size: 2.15rem !important;
            }
            .ec-table {
                font-size: 14px !important;
            }
        </style>
        """, unsafe_allow_html=True)

    cfg = db.get_config()
    permisos = get_permisos_portal(cfg)
    grupo_dept, tabs_perm, w_perm = resolver_permisos_usuario(permisos, user)
    allow_export_global = bool(w_perm.get("_allow_export_global", True))
    if not allow_export_global:
        st.markdown("""
        <style>
            [data-testid="stElementToolbar"] button[title*="Download"],
            [data-testid="stElementToolbar"] button[title*="Descargar"],
            [data-testid="stElementToolbar"] button[aria-label*="Download"],
            [data-testid="stElementToolbar"] button[aria-label*="Descargar"],
            .modebar-btn[data-title*="Download"],
            .modebar-btn[data-title*="Descargar"],
            .modebar-btn[data-attr="toImage"] {
                display: none !important;
            }
        </style>
        """, unsafe_allow_html=True)
    iot_visible = _iot_visible_en_portal(permisos, user=user)
    base_areas = list(cfg["equiposPorArea"].keys())
    departamentos = cfg["departamentos"]

    # Procesar acción QR escaneada desde el celular (precarga Ticket o abre Hoja de Vida)
    qr_act = st.session_state.pop("qr_pending_action", None)
    if qr_act:
        q_modo = qr_act.get("modo")
        q_area = qr_act.get("area", "")
        q_sala = qr_act.get("sala", "")
        q_eq = qr_act.get("equipo", "")
        q_cod = qr_act.get("codigo", "")
        # Si solo vino código, resolver área/sala/equipo desde el catálogo maestro
        if q_cod and (not q_area or not q_eq):
            for a_k, eqs_l in cfg.get("equiposPorArea", {}).items():
                for e_o in eqs_l:
                    if (e_o.get("codigo") or "").strip().lower() == q_cod.lower():
                        q_area = a_k
                        q_sala = e_o.get("sala", "") or q_sala
                        q_eq = e_o.get("nombre", "")
                        break
        if q_modo == "ticket" and tabs_perm.get(SECCIONES_MENU[0], True):
            st.session_state.seccion_activa = SECCIONES_MENU[0]
            if q_area in base_areas:
                st.session_state["reg_area"] = q_area
                salas_q = cfg["salasPorArea"].get(q_area, [])
                if q_sala in salas_q:
                    st.session_state["reg_sala"] = q_sala
                elif salas_q:
                    st.session_state["reg_sala"] = salas_q[0]
                if q_eq:
                    st.session_state["reg_equipo"] = q_eq
                if q_cod:
                    st.session_state["reg_cod_eq"] = q_cod
                st.session_state["qr_ticket_banner"] = f"📱 **Equipo cargado desde Código QR:** {q_eq or q_cod} ({q_area} • {st.session_state.get('reg_sala', '')}). Solo describe la falla y pulsa Registrar Ticket."
        elif q_modo == "hoja_vida" and tabs_perm.get(SECCIONES_MENU[13], True):
            st.session_state.seccion_activa = SECCIONES_MENU[13]
            st.session_state["hv_area_qr"] = q_area
            st.session_state["hv_eq_qr"] = q_eq
            st.session_state["hv_cod_qr"] = q_cod

    multi_sede_activo = bool(permisos.get("habilitar_control_sede", False))
    if not multi_sede_activo and st.session_state.get("seccion_activa") == "🏢 Control por Sede":
        st.session_state.seccion_activa = "🧭 Empieza aquí"

    # Garantizar que la pestaña activa esté habilitada para el perfil / permisos del usuario
    _beta_ok_usr = bool(
        modulo_beta.usuario_puede_usar_beta(
            user,
            db.get_beta_config(cfg),
            is_admin=is_admin,
            is_superadmin=is_superadmin,
            tab_beta_permitido=bool(tabs_perm.get(SECCIONES_MENU[19], True)),
        )
    )
    if (
        not tabs_perm.get(st.session_state.get("seccion_activa"), True)
        or (st.session_state.get("seccion_activa") == SECCIONES_MENU[18] and not is_superadmin)
        or (st.session_state.get("seccion_activa") == SECCIONES_MENU[19] and not _beta_ok_usr)
    ):
        if tabs_perm.get("🧭 Empieza aquí", True):
            st.session_state.seccion_activa = "🧭 Empieza aquí"
        else:
            st.session_state.seccion_activa = next(
                (
                    s for s in SECCIONES_MENU
                    if tabs_perm.get(s)
                    and (multi_sede_activo or s != "🏢 Control por Sede")
                    and (s != SECCIONES_MENU[19] or _beta_ok_usr)
                ),
                SECCIONES_MENU[0],
            )

    # --- IDENTIDAD DE MARCA Y USUARIO (INTEGRADA EN EL LATERAL IZQUIERDO PARA LIBERAR EL LIENZO PRINCIPAL) ---
    logo_data = cfg.get("logo_data")
    logo_h_eff = min(100, max(44, int(cfg.get("logo_height", 74) or 74)))
    if logo_data:
        brand_sb_html = f'<img src="{logo_data}" style="max-height:{logo_h_eff}px; max-width:100%; object-fit:contain; margin:0 auto; mix-blend-mode:multiply; display:block;">'
        brand_top_html = f'<img src="{logo_data}" style="max-height:{min(70, logo_h_eff)}px; max-width:190px; object-fit:contain; mix-blend-mode:multiply; display:block;">'
    else:
        brand_sb_html = '<span style="font-size:1.05rem; font-weight:900; color:#0f294a; letter-spacing:-0.2px;">🔧 Dashboard de Mantenimiento</span>'
        brand_top_html = '<span style="font-size:1.12rem; font-weight:900; color:#0f294a; letter-spacing:-0.2px;">🔧 Dashboard de Mantenimiento</span>'

    u_name_esc = html.escape(str(user.get("name", "")))
    u_user_esc = html.escape(str(user.get("username", "")))
    u_cod_emp_sb = (user.get("codigo_empleado") or "").strip()
    u_depto_base = "Acceso Global (Sin departamento)" if is_superadmin else str(user.get("departamento", ""))
    u_depto_esc = html.escape(f"{u_depto_base} • 🪪 {u_cod_emp_sb}" if u_cod_emp_sb else u_depto_base)
    if is_superadmin:
        rol_pill_html = '<span style="display:inline-block; margin-top:6px; background:#fef3c7; color:#92400e; border:1px solid #fcd34d; padding:2px 9px; border-radius:999px; font-size:0.72rem; font-weight:800;">👑 Admin Principal</span>'
    elif is_admin_interno:
        _sub_p = " • 🎛️ Custom" if grupo_dept == "custom" else (" • 🏛️ Gerencial" if grupo_dept == "gerencial" else "")
        rol_pill_html = f'<span style="display:inline-block; margin-top:6px; background:#eef2ff; color:#3730a3; border:1px solid #c7d2fe; padding:2px 9px; border-radius:999px; font-size:0.72rem; font-weight:800;">👔 Admin Interno{_sub_p}</span>'
    elif grupo_dept == "gerencial":
        rol_pill_html = '<span style="display:inline-block; margin-top:6px; background:#ecfdf5; color:#065f46; border:1px solid #6ee7b7; padding:2px 9px; border-radius:999px; font-size:0.72rem; font-weight:800;">🏛️ Nivel Gerencial</span>'
    elif grupo_dept == "custom":
        rol_pill_html = '<span style="display:inline-block; margin-top:6px; background:#f0f9ff; color:#0369a1; border:1px solid #7dd3fc; padding:2px 9px; border-radius:999px; font-size:0.72rem; font-weight:800;">🎛️ Acceso Personalizado</span>'
    else:
        rol_pill_html = ''
    rev_pill_sb_html = '<div class="ec-sb-rev">Rev. 2.1</div>' if iot_visible else ''
    rev_pill_top_html = (
        '<span style="background:#e0f2fe; color:#0369a1; border:1px solid #7dd3fc; padding:2px 8px; border-radius:999px; font-size:0.76rem; font-weight:800;">Rev. 2.1</span>'
        if iot_visible else ''
    )
    resumen_lbl = "📈 Resumen de KPIs y Telemetría Industrial" if iot_visible else "📈 Resumen Operativo y KPIs de Mantenimiento"

    # En Modo Pantalla Taller el lateral está oculto; mostramos la franja superior compacta como respaldo
    # (excepto en Pantalla de Inicio / BETA, donde el HUD holográfico ocupa toda la ventana e incluye su propio botón ☰ Menú)
    _sec_actual_top = st.session_state.get("seccion_activa")
    if st.session_state.get("modo_pantalla_taller", False) and not (_beta_ok_usr and _sec_actual_top in (SECCIONES_MENU[14], SECCIONES_MENU[19])):
        st.markdown(_html_compact(f"""
        <div class="ec-topbar">
            <div class="ec-topbar-brand">{brand_top_html}</div>
            <div class="ec-topbar-meta">
                <div class="ec-topbar-row">
                    <span style="color:#0f294a; font-weight:700;">{resumen_lbl}</span>
                    {rev_pill_top_html}
                </div>
                <div class="ec-topbar-row">
                    <span style="color:#0f172a; font-weight:800;">👤 {u_name_esc}</span>
                    <span style="background:#f1f5f9; color:#0f294a; border:1px solid #cbd5e1; padding:2px 8px; border-radius:7px; font-size:0.80rem; font-weight:700; font-family:'JetBrains Mono','Consolas',monospace;">@{u_user_esc}</span>
                    <span style="color:#0284c7; font-weight:800;">•</span>
                    <span style="color:#1e293b; font-weight:700;">{u_depto_esc}</span>
                </div>
            </div>
        </div>
        """), unsafe_allow_html=True)
        # Botón de respaldo para volver a mostrar el menú lateral o regresar a la Pantalla de Inicio (BETA)
        _tb_sp, _tb_m1, _tb_m2 = st.columns([3.8, 1.0, 1.0])
        if _tb_m1.button("☰ Mostrar Menú", use_container_width=True, key="btn_global_show_menu_taller"):
            st.session_state["modo_pantalla_taller"] = False
            st.rerun()
        if _tb_m2.button("🏠 Pantalla de Inicio", type="primary", use_container_width=True, key="btn_global_back_beta_taller"):
            modulo_beta.limpiar_estado_consultas_beta()
            st.session_state.seccion_activa = SECCIONES_MENU[14]
            st.rerun()

    # --- MENÚ LATERAL IZQUIERDO (LOGO + RESUMEN ARRIBA DE NAVEGACIÓN + PERFIL AL PIE) ---
    sede_activa_sb = "Todas las Sedes"
    with st.sidebar:
        st.markdown(_html_compact(f"""
        <div class="ec-sb-brand">
            {brand_sb_html}
            <div class="ec-sb-brand-sub">{resumen_lbl}</div>
            {rev_pill_sb_html}
        </div>
        """), unsafe_allow_html=True)
        st.markdown("### 🧭 Navegación")
        if multi_sede_activo:
            sedes_sb, _ = db.get_sedes_config(cfg)
            opts_sedes_sb = ["Todas las Sedes"] + [s["nombre"] for s in sedes_sb]
            if st.session_state.get("sede_activa_global") not in opts_sedes_sb:
                st.session_state["sede_activa_global"] = "Todas las Sedes"
            sede_activa_sb = st.selectbox("🏢 Sede / Planta Activa", opts_sedes_sb, key="sede_activa_global")

        modo_bloq = permisos.get("modo_bloqueo", "ocultar")
        n_alarmas_activas_sb = db.get_conteo_alertas_activas_live()
        sb_exp_cmd = st.session_state.get("sb_expand_grupos")

        def _sb_grupo_expandido(titulo_g: str, default_val: bool) -> bool:
            if isinstance(sb_exp_cmd, list) and sb_exp_cmd:
                if "ALL" in sb_exp_cmd:
                    return True
                if "NONE" in sb_exp_cmd:
                    return False
                return titulo_g in sb_exp_cmd
            return bool(default_val)

        for idx_g, (titulo_grupo, secs_grupo) in enumerate(GRUPOS_MENU_SIDEBAR):
            # Filtrar "🏢 Control por Sede" si el modo multi-sede está desactivado
            secs_disp = [s for s in secs_grupo if (s != "🏢 Control por Sede" or multi_sede_activo)]
            secs_visibles = [s for s in secs_disp if tabs_perm.get(s, True) or modo_bloq == "bloquear"]
            if not secs_visibles:
                continue
            contiene_activa = st.session_state.seccion_activa in secs_visibles
            exp_def = _sb_grupo_expandido(titulo_grupo, contiene_activa or (idx_g == 0))
            with st.expander(titulo_grupo, expanded=exp_def):
                for sec in secs_visibles:
                    habilitada = tabs_perm.get(sec, True)
                    disp_name = ETIQUETAS_MENU.get(sec, sec)
                    if not habilitada:
                        lbl_bloq = f"🔒 {disp_name.split(' ', 1)[1] if ' ' in disp_name else disp_name}"
                        st.button(
                            lbl_bloq,
                            key=f"nav_{sec}",
                            type="secondary",
                            disabled=True,
                            help="Módulo deshabilitado por el Administrador",
                            use_container_width=True
                        )
                        continue
                    es_activa = (st.session_state.seccion_activa == sec)
                    if sec == "🚨 Centro de Alarmas":
                        lbl_nav = f"🚨 Centro de Alarmas ({n_alarmas_activas_sb})" if n_alarmas_activas_sb > 0 else "🔔 Centro de Alarmas"
                    else:
                        lbl_nav = disp_name
                    if st.button(
                        lbl_nav,
                        key=f"nav_{sec}",
                        type="primary" if es_activa else "secondary",
                        use_container_width=True
                    ):
                        modulo_beta.limpiar_estado_consultas_beta(limpiar_auth=True)
                        st.session_state.pop("sb_expand_grupos", None)
                        st.session_state.seccion_activa = sec
                        st.rerun()
        # Bloque desplegable ⚙️ Configuración (exclusivo del Administrador Principal; independiente del permiso de uso de BETA)
        st.session_state.setdefault("mant_voz_activa", True)
        if is_superadmin:
            sec_beta_sb = "💠 BETA"
            sec_voz_sb = "🔊 Alertas por Voz"
            voz_cfg_sb = db.get_alertas_voz_config(cfg)
            puede_voz_tkts = db.usuario_habilitado_alerta_voz(user, "tickets", cfg=cfg, voz_cfg=voz_cfg_sb, es_superadmin=True)
            puede_voz_crit = db.usuario_habilitado_alerta_voz(user, "criticos", cfg=cfg, voz_cfg=voz_cfg_sb, es_superadmin=True)
            puede_escuchar_voz = puede_voz_tkts or puede_voz_crit

            exp_cfg_sb = _sb_grupo_expandido("⚙️ Configuración", st.session_state.seccion_activa in (sec_beta_sb, sec_voz_sb))
            with st.expander("⚙️ Configuración", expanded=exp_cfg_sb):
                # 1. Control de escucha continua de BETA (solo Administrador Principal)
                modulo_beta.render_beta_sidebar_control(db=db, cfg=cfg, user=user, is_admin=True, is_superadmin=True, mostrar_divider=False)

                st.divider()

                # 2. Todo lo relacionado a Alertas por Voz (botón + controles de audio y ntfy)
                disp_voz = ETIQUETAS_MENU.get(sec_voz_sb, sec_voz_sb)
                es_act_v = (st.session_state.seccion_activa == sec_voz_sb)
                if st.button(
                    disp_voz,
                    key=f"nav_{sec_voz_sb}",
                    type="primary" if es_act_v else "secondary",
                    use_container_width=True
                ):
                    st.session_state.seccion_activa = sec_voz_sb
                    st.rerun()

                if puede_escuchar_voz:
                    st.checkbox(
                        "🔊 Alerta por voz activa",
                        key="mant_voz_activa",
                        help="Control local de tu navegador para activar o silenciar los avisos hablados."
                    )
                    alcance_v = []
                    if puede_voz_tkts:
                        alcance_v.append("Tickets")
                    if puede_voz_crit:
                        alcance_v.append("Equipos Críticos")
                    st.caption(f"🎧 Escuchando: **{' + '.join(alcance_v)}**")
                    if voz_cfg_sb.get("ntfy_habilitado", False):
                        _tema_sb = db.resolver_tema_ntfy_departamento(user.get("departamento", ""), voz_cfg=voz_cfg_sb)
                        if _tema_sb:
                            st.caption(f"📲 Push ntfy: `{_tema_sb}`")
                    if st.button("🔈 Probar / Activar Voz", use_container_width=True, key="btn_test_voz_mant", help="Pulsa una vez para desbloquear el audio en Chrome/Edge y comprobar la voz"):
                        st.session_state["mant_test_voz_nonce"] = f"test_{datetime.now().strftime('%H%M%S%f')}"

        # Bloque desplegable 🛠️ Administración (botones reubicados del encabezado superior)
        if is_admin:
            with st.expander("🛠️ Administración", expanded=_sb_grupo_expandido("🛠️ Administración", False)):
                if st.button("➕ Activo / Área", key="btn_sb_activos", use_container_width=True, help="Gestionar equipos, técnicos, balizas, perfiles, salas, áreas y logo"):
                    st.session_state["modal_accesos_abierto"] = False
                    st.session_state["modal_activos_abierto"] = True
                lbl_btn_admin = "🛡️ Panel Admin" if is_superadmin else "📜 Accesos y Usuarios"
                hlp_btn_admin = (
                    "Administrador Principal: módulos/gráficos por depto., admins internos, limpieza, usuarios y auditoría"
                    if is_superadmin else
                    "Administrador Interno: código de invitación, usuarios estándar e historial de accesos"
                )
                if st.button(lbl_btn_admin, key="btn_sb_admin", use_container_width=True, help=hlp_btn_admin):
                    st.session_state["modal_activos_abierto"] = False
                    st.session_state["modal_accesos_abierto"] = True
                if allow_export_global:
                    if st.button("📊 Exportar Excel", key="btn_sb_excel", use_container_width=True, help="Centro de exportación integral (.xlsx + gráficos)"):
                        st.session_state["modal_activos_abierto"] = False
                        st.session_state["modal_accesos_abierto"] = False
                        st.session_state["modal_excel_abierto"] = True

                if is_superadmin:
                    n_m_sb = sum(1 for s, v in permisos["tabs"].items() if s != "🔊 Alertas por Voz" and v["mantenimiento"])
                    n_o_sb = sum(1 for s, v in permisos["tabs"].items() if s != "🔊 Alertas por Voz" and v["otros"])
                    n_ai_sb = sum(1 for s, v in permisos["tabs"].items() if s != "🔊 Alertas por Voz" and v["admin_interno"])
                    n_g_sb = sum(1 for s, v in permisos["tabs"].items() if s != "🔊 Alertas por Voz" and v["gerencial"])
                    n_ov_sb = len(permisos.get("usuarios_override") or {})
                    st.caption(
                        f"🎛️ Mant:{n_m_sb} • Demás:{n_o_sb} • AI:{n_ai_sb} • Ger:{n_g_sb}"
                        + (f" • {n_ov_sb} indiv." if n_ov_sb else "")
                    )

        st.divider()
        st.markdown(_html_compact(f"""
        <div class="ec-sb-user">
            <div class="ec-sb-user-top">
                <span>👤 {u_name_esc}</span>
                <span class="ec-sb-user-handle">@{u_user_esc}</span>
            </div>
            <div class="ec-sb-user-depto">{u_depto_esc}</div>
            {rol_pill_html}
        </div>
        """), unsafe_allow_html=True)
        if st.button("🚪 Cerrar Sesión", key="btn_sb_salir", use_container_width=True):
            st.session_state.authenticated = False
            st.session_state.current_user = None
            st.session_state["modo_pantalla_taller"] = False
            st.session_state.seccion_activa = "🧭 Empieza aquí"
            for _bk in (
                "beta_login_greeting_pending", "beta_login_greeting_done_sig",
                "beta_login_greeting_card", "beta_login_speak_nonce",
                "beta_global_response", "beta_messages", "beta_hist_loaded_user", "beta_logout_auth_pending", "beta_login_flow", "beta_login_ui_feedback", "beta_login_ui_speak", "sb_expand_grupos", "sb_expand_nonce",
                "reg_prefill_sig", "reg_cod_emp", "reg_solicitante", "reg_origen",
            ):
                st.session_state.pop(_bk, None)
            try:
                if "kiosk" in st.query_params:
                    del st.query_params["kiosk"]
            except Exception:
                pass
            st.rerun()
        # Espaciador inferior para que el botón flotante Beta Atento no tape Cerrar Sesión
        st.markdown('<div style="height:78px;"></div>', unsafe_allow_html=True)

        # Sincronización garantizada en DOM cuando BETA despliega o contrae opciones del menú lateral
        _sb_nonce = st.session_state.pop("sb_expand_nonce", None)
        if _sb_nonce and isinstance(sb_exp_cmd, list):
            _sb_targets_js = json.dumps(sb_exp_cmd, ensure_ascii=False).replace("</", "<\/")
            _sb_nonce_js = json.dumps(str(_sb_nonce), ensure_ascii=False)
            components.html(
                f"""<script>
                (function() {{
                    try {{
                        var W = window.parent || window;
                        var D = W.document;
                        var nonce = {_sb_nonce_js};
                        if (W.sessionStorage && W.sessionStorage.getItem("ec_sb_exp_nonce") === nonce) return;
                        if (W.sessionStorage) W.sessionStorage.setItem("ec_sb_exp_nonce", nonce);
                        var targets = {_sb_targets_js};
                        function syncSb() {{
                            var sb = D.querySelector('section[data-testid="stSidebar"]');
                            if (!sb) return;
                            var dets = sb.querySelectorAll('[data-testid="stExpander"] details');
                            var firstOpened = null;
                            for (var i = 0; i < dets.length; i++) {{
                                var det = dets[i];
                                var sum = det.querySelector('summary');
                                var txt = (sum ? sum.innerText : "").trim();
                                var wantOpen = false;
                                if (targets.indexOf("ALL") !== -1) {{
                                    wantOpen = true;
                                }} else if (targets.indexOf("NONE") !== -1) {{
                                    wantOpen = false;
                                }} else {{
                                    for (var t = 0; t < targets.length; t++) {{
                                        var cleanT = String(targets[t] || "").replace(/^[^\wÁÉÍÓÚáéíóúñÑ]+\s*/, "").trim().toLowerCase();
                                        if (cleanT && txt.toLowerCase().indexOf(cleanT) !== -1) {{
                                            wantOpen = true;
                                            break;
                                        }}
                                    }}
                                }}
                                if (Boolean(det.open) !== wantOpen && sum) {{
                                    sum.click();
                                }}
                                if (wantOpen && !firstOpened) firstOpened = det;
                            }}
                            if (firstOpened && firstOpened.scrollIntoView) {{
                                firstOpened.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
                            }}
                        }}
                        W.setTimeout(syncSb, 120);
                        W.setTimeout(syncSb, 420);
                    }} catch (eSb) {{}}
                }})();
                </script>""",
                height=0,
                width=0,
            )

    # Apertura de modales administrativos fuera del contexto sidebar (estabilidad @st.dialog)
    if is_admin:
        if st.session_state.get("modal_activos_abierto", False):
            modal_gestion_activos()
        elif st.session_state.get("modal_accesos_abierto", False):
            modal_historial_accesos()
        elif st.session_state.pop("modal_excel_abierto", False) or st.session_state.pop("beta_open_excel_req", False):
            modal_exportar_excel()

    # --- MONITOR GLOBAL EN SEGUNDO PLANO: AUTO-OT IOT + ALERTAS POR VOZ (TICKETS Y EQUIPOS CRÍTICOS) ---
    areas_sede_monitor = db.get_areas_de_sede(sede_activa_sb, cfg) if multi_sede_activo else None
    modal_abierto_global = (
        st.session_state.get("scada_ot_modal_open", False)
        or st.session_state.get("modal_activos_abierto", False)
        or st.session_state.get("modal_accesos_abierto", False)
        or st.session_state.get("modal_ejemplos_prod_abierto", False)
        or bool(st.session_state.get("pm_checklist_modal_item"))
    )

    if st.session_state.get("mant_test_voz_nonce"):
        _n_test = st.session_state.pop("mant_test_voz_nonce")
        _dep_t = user.get("departamento") or "planta"
        _reproducir_voz_alerta_ticket(
            f"Audio activado para {_dep_t}. El portal anunciará automáticamente las alertas configuradas para tu departamento.",
            _n_test,
            tipo_tono="ticket",
        )

    @st.fragment(run_every=None if modal_abierto_global else 8)
    def _monitor_global_ot_y_alertas():
        cfg_live = db.get_config()
        notif_live = cfg_live.get("notificaciones_cfg") or {}
        voz_cfg_live = db.get_alertas_voz_config(cfg_live)

        # 0. Control automático de inactividad de sesión (Cerrar sesión vs Volver a Pantalla de Inicio)
        pol_ses = db.resolver_politica_sesion_usuario(user, cfg=cfg_live)
        idle_sec = time.time() - float(st.session_state.get("last_human_activity_ts", time.time()))
        if pol_ses["accion_expiracion"] == "inicio":
            limit_ini_sec = (
                pol_ses["timeout_min"] * 60
                if pol_ses["timeout_min"] > 0 else
                (pol_ses["retorno_inicio_min"] * 60 if pol_ses["retorno_inicio_min"] > 0 else 0)
            )
            if limit_ini_sec > 0 and idle_sec >= limit_ini_sec:
                _dest_ini_idle = "🧭 Empieza aquí"
                en_otra_vista = (st.session_state.get("seccion_activa") != _dest_ini_idle) or modal_abierto_global or bool(st.session_state.get("beta_hud_active_view"))
                if en_otra_vista:
                    modulo_beta.limpiar_estado_consultas_beta()
                    st.session_state.seccion_activa = _dest_ini_idle
                    st.session_state["modal_activos_abierto"] = False
                    st.session_state["modal_accesos_abierto"] = False
                    st.session_state["modal_ejemplos_prod_abierto"] = False
                    st.session_state["scada_ot_modal_open"] = False
                    st.session_state["pm_checklist_modal_item"] = None
                    st.session_state["limpiar_registro_pendiente"] = True
                    st.session_state["limpiar_cierre_pendiente"] = True
                    if pol_ses.get("modo_taller_auto"):
                        st.session_state["modo_pantalla_taller"] = True
                    st.session_state["_skip_activity_bump"] = True
                    st.session_state["last_human_activity_ts"] = time.time()
                    st.rerun(scope="app")
        elif pol_ses["accion_expiracion"] == "logout" and pol_ses["timeout_min"] > 0:
            if idle_sec >= pol_ses["timeout_min"] * 60:
                st.session_state.authenticated = False
                st.session_state.current_user = None
                st.session_state["modo_pantalla_taller"] = False
                for _bk in (
                    "beta_login_greeting_pending", "beta_login_greeting_done_sig",
                    "beta_login_greeting_card", "beta_login_speak_nonce",
                    "beta_global_response", "beta_messages", "beta_hist_loaded_user", "beta_logout_auth_pending", "sb_expand_grupos", "sb_expand_nonce",
                    "reg_prefill_sig", "reg_cod_emp", "reg_solicitante", "reg_origen",
                ):
                    st.session_state.pop(_bk, None)
                st.session_state["auth_timeout_msg"] = f"⏱️ Sesión cerrada automáticamente tras {pol_ses['timeout_min']} minutos de inactividad."
                try:
                    if "kiosk" in st.query_params:
                        del st.query_params["kiosk"]
                except Exception:
                    pass
                st.rerun(scope="app")

        # 1. Escaneo automático de TODAS las balizas, EC-Air y EC-Hydro en línea (aunque se esté en otra pestaña)
        if bool(notif_live.get("auto_ot_iot_alarma", False)) or bool(notif_live.get("auto_ot_iot_horometro", False)):
            ots_iot_nuevas = db.escanear_todas_balizas_auto_ot(cfg_notif=notif_live, umbral_offline_seg=90)
            if ots_iot_nuevas:
                st.session_state["scada_ots_sesion"] = st.session_state.get("scada_ots_sesion", 0) + len(ots_iot_nuevas)

        # 1b. Despacho Push ntfy en servidor para Equipos Críticos (cubre teléfonos sin sesión iniciada, con cooldown en BD)
        if voz_cfg_live.get("ntfy_habilitado", False) and voz_cfg_live.get("ntfy_enviar_criticos", True) and voz_cfg_live.get("habilitada_criticos", True):
            try:
                db.notificar_ntfy_equipos_criticos(cfg=cfg_live, voz_cfg=voz_cfg_live, async_send=True)
            except Exception:
                pass

        puede_tkt_live = db.usuario_habilitado_alerta_voz(user, "tickets", cfg=cfg_live, voz_cfg=voz_cfg_live, es_superadmin=is_superadmin)
        puede_crit_live = db.usuario_habilitado_alerta_voz(user, "criticos", cfg=cfg_live, voz_cfg=voz_cfg_live, es_superadmin=is_superadmin)
        voz_local_activa = bool(st.session_state.get("mant_voz_activa", True))
        depto_usr_live = (user.get("departamento") or "Mantenimiento").strip()
        voz_reproducida_ciclo = False

        # 2. MONITOR DE NUEVOS TICKETS / OTs (Para los departamentos habilitados en 🔊 Alertas por Voz)
        if puede_tkt_live:
            abiertos_now = db.get_tickets_abiertos_live()
            if areas_sede_monitor is not None:
                areas_m_set = set(areas_sede_monitor)
                abiertos_now = [t for t in abiertos_now if t.get("area") in areas_m_set]
            vistos = st.session_state.get("mant_tickets_vistos_codes")
            if vistos is None:
                st.session_state["mant_tickets_vistos_codes"] = {t["codigo"] for t in abiertos_now}
                st.session_state.setdefault("mant_alertas_nuevos_tickets", [])
            else:
                nuevos = [t for t in abiertos_now if t["codigo"] not in vistos]
                if nuevos:
                    for nt in nuevos:
                        vistos.add(nt["codigo"])
                    cola = st.session_state.setdefault("mant_alertas_nuevos_tickets", [])
                    cods_en_cola = {x["codigo"] for x in cola}
                    for nt in nuevos:
                        if nt["codigo"] not in cods_en_cola:
                            cola.insert(0, {
                                "codigo": nt["codigo"],
                                "equipo": nt.get("equipo") or nt.get("sala") or "Equipo de Planta",
                                "area": nt.get("area") or "Planta",
                                "sala": nt.get("sala") or "",
                                "solicitante": nt.get("solicitante") or "Sistema",
                                "origen": nt.get("origen") or "Mantenimiento",
                                "tipo_tarea": nt.get("tipo_tarea") or "Solicitud",
                                "prioridad": nt.get("prioridad") or "Media",
                                "tecnico_asignado": nt.get("tecnico_asignado") or "",
                                "descripcion": nt.get("descripcion") or "",
                                "hora": nt.get("hora_visual") or datetime.now().strftime("%I:%M %p").lstrip("0"),
                                "es_iot": str(nt.get("codigo_empleado") or "").upper() in ("AUTO-IOT", "IOT-REV21"),
                            })
                    prios_voz = set(voz_cfg_live.get("prioridades_tickets") or db.PRIORIDADES_TICKET)
                    nuevos_voz = [nt for nt in nuevos if (nt.get("prioridad") or "Media") in prios_voz]
                    if nuevos_voz:
                        t_top = nuevos_voz[0]
                        tec_voz_s = f" Asignado a {t_top['tecnico_asignado']}." if (t_top.get("tecnico_asignado") or "").strip() else ""
                        tono_tkt = "critico" if (t_top.get("prioridad") == "Crítica" and voz_cfg_live.get("tono_urgente_criticos", True)) else "ticket"
                        st.session_state["mant_voz_pendiente"] = {
                            "nonce": f"{t_top['codigo']}_{len(nuevos_voz)}",
                            "tono": tono_tkt,
                            "auto_arm_after": True,
                            "texto": (
                                f"Atención {depto_usr_live}. Se ha generado un nuevo ticket, código {t_top['codigo'].replace('-', ' ')}, "
                                f"prioridad {t_top.get('prioridad') or 'Media'}, "
                                f"para {t_top.get('equipo') or t_top.get('sala') or 'un equipo de planta'}, "
                                f"en el área de {t_top.get('area') or 'planta'}.{tec_voz_s} "
                                f"¿Qué opción deseas seleccionar? Puedes decirme: Atender en Registro de Solicitudes, Abrir Centro de Alarmas o Enterado."
                                if len(nuevos_voz) == 1 else
                                f"Atención {depto_usr_live}. Se han generado {len(nuevos_voz)} nuevos tickets. "
                                f"El más reciente es {t_top['codigo'].replace('-', ' ')} para {t_top.get('equipo') or 'un equipo'}.{tec_voz_s} "
                                f"¿Qué opción deseas seleccionar? Puedes decirme: Atender en Registro de Solicitudes, Abrir Centro de Alarmas o Enterado."
                            ),
                        }

            cola_act = st.session_state.get("mant_alertas_nuevos_tickets") or []
            if cola_act:
                voz_pend = st.session_state.pop("mant_voz_pendiente", None)
                if voz_pend and voz_local_activa:
                    _reproducir_voz_alerta_ticket(
                        voz_pend["texto"],
                        voz_pend["nonce"],
                        tipo_tono=voz_pend.get("tono", "ticket"),
                        auto_arm_after=bool(voz_pend.get("auto_arm_after", True)),
                    )
                    voz_reproducida_ciclo = True

                items_html = []
                for al in cola_act[:4]:
                    tag_orig = "🤖 AUTO-OT IOT" if al["es_iot"] else f"📝 {html.escape(al['origen'].upper())}"
                    desc_corta = (al["descripcion"][:150] + "...") if len(al["descripcion"]) > 150 else al["descripcion"]
                    items_html.append(
                        f'<div style="background:rgba(255,255,255,0.96); border:1.5px solid #fca5a5; border-radius:10px; padding:10px 14px; margin-top:8px; color:#0f172a;">'
                        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">'
                        f'<span style="font-size:1.05rem; font-weight:900; color:#b91c1c;">🎫 {html.escape(al["codigo"])} — {html.escape(al["equipo"])}</span>'
                        f'<span style="background:#fee2e2; color:#991b1b; border:1px solid #fca5a5; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:800;">{tag_orig} • {html.escape(al["hora"])}</span>'
                        f'</div>'
                        f'<div style="font-size:12.5px; color:#334155; margin-top:4px;">'
                        f'<b>Área:</b> {html.escape(al["area"])}'
                        f'{(" • <b>Sala:</b> " + html.escape(al["sala"])) if al["sala"] else ""}'
                        f' • <b>Solicitante:</b> {html.escape(al["solicitante"])}'
                        f'{(" • <b>Prioridad:</b> " + html.escape(al.get("prioridad", "Media")))}'
                        f'{(" • <b>Técnico:</b> " + html.escape(al["tecnico_asignado"])) if al.get("tecnico_asignado") else ""}'
                        f'</div>'
                        f'<div style="font-size:12.2px; color:#475569; margin-top:3px;">{html.escape(desc_corta)}</div>'
                        f'</div>'
                    )

                n_al = len(cola_act)
                tit_al = (
                    f"🚨 ¡NUEVO TICKET / ORDEN DE TRABAJO GENERADO! ({cola_act[0]['codigo']})"
                    if n_al == 1 else
                    f"🚨 ¡SE HAN GENERADO {n_al} NUEVOS TICKETS / ÓRDENES DE TRABAJO!"
                )
                st.markdown(_html_compact(f"""
                <style>
                    @keyframes ecPulseAlert {{
                        0% {{ box-shadow: 0 0 0 0 rgba(220, 38, 38, 0.45); }}
                        70% {{ box-shadow: 0 0 0 12px rgba(220, 38, 38, 0); }}
                        100% {{ box-shadow: 0 0 0 0 rgba(220, 38, 38, 0); }}
                    }}
                </style>
                <div style="background:linear-gradient(135deg, #991b1b 0%, #dc2626 55%, #ea580c 100%);
                            border:2px solid #fecaca; border-radius:16px; padding:18px 22px; margin:6px 0 12px 0;
                            color:#ffffff; animation:ecPulseAlert 2s infinite;">
                    <div style="font-size:1.32rem; font-weight:900; letter-spacing:-0.2px; display:flex; align-items:center; gap:10px;">
                        <span>{html.escape(tit_al)}</span>
                    </div>
                    <div style="font-size:13px; color:#fee2e2; margin-top:3px; font-weight:600;">
                        Atención {html.escape(depto_usr_live)}: revisa y atiende esta orden de trabajo de inmediato.
                    </div>
                    {''.join(items_html)}
                </div>
                """), unsafe_allow_html=True)

                ab1, ab2, ab3 = st.columns([1.3, 1.1, 0.9])
                if ab1.button("📋 Atender en Registro de Solicitudes", type="primary", use_container_width=True, key="btn_go_new_tkt_alert"):
                    st.session_state["prefill_cierre_ticket_code"] = cola_act[0]["codigo"]
                    st.session_state["mant_alertas_nuevos_tickets"] = []
                    st.session_state.seccion_activa = SECCIONES_MENU[0]
                    st.rerun(scope="app")
                if ab2.button("🚨 Abrir Centro de Alarmas", use_container_width=True, key="btn_go_alarm_center_alert"):
                    st.session_state["mant_alertas_nuevos_tickets"] = []
                    st.session_state.seccion_activa = SECCIONES_MENU[7]
                    st.rerun(scope="app")
                if ab3.button("✅ Enterado", use_container_width=True, key="btn_dismiss_new_tkt_alert"):
                    st.session_state["mant_alertas_nuevos_tickets"] = []
                    st.session_state["beta_global_stop_nonce"] = f"ack_tkt_{datetime.now().strftime('%H%M%S%f')}"
                    st.rerun(scope="app")
                st.caption("🎙️ También puedes indicarle a **BETA** por voz: **«Atender en Registro de Solicitudes»**, **«Abrir Centro de Alarmas»** o **«Enterado»**.")

        # 3. MONITOR DE EQUIPOS CRÍTICOS / IMPORTANTES EN ALERTA O ALARMA (IoT + Máquinas + Centro de Alarmas)
        if puede_crit_live:
            crit_live = db.escanear_equipos_criticos_en_alerta(
                cfg=cfg_live, voz_cfg=voz_cfg_live, areas_filtro=areas_sede_monitor, umbral_offline_seg=90
            )
            tracker = st.session_state.setdefault("voz_criticos_tracker", {})
            ahora_epoch = datetime.now().timestamp()
            cooldown_sec = max(60, int(voz_cfg_live.get("cooldown_min", 15)) * 60)

            # Limpiar equipos que ya volvieron a estado normal
            claves_activas = {a["equipo_key"] for a in crit_live}
            for k_old in list(tracker.keys()):
                if k_old not in claves_activas:
                    tracker.pop(k_old, None)

            alertas_no_ack = []
            alertas_para_voz = []
            for al_c in crit_live:
                ek = al_c["equipo_key"]
                prev_t = tracker.get(ek)
                es_nueva = prev_t is None
                es_escalada = (prev_t is not None and prev_t.get("nivel") != "ALARMA" and al_c["nivel"] == "ALARMA")
                esta_ack = (prev_t is not None and prev_t.get("ack_firma") == al_c["firma_estado"] and not es_escalada)

                if not esta_ack:
                    alertas_no_ack.append(al_c)
                    paso_cooldown = (
                        prev_t is None
                        or (ahora_epoch - float(prev_t.get("last_spoken_ts") or 0.0)) >= cooldown_sec
                    )
                    if es_nueva or es_escalada or paso_cooldown:
                        alertas_para_voz.append(al_c)

            if alertas_para_voz and voz_local_activa and not voz_reproducida_ciclo:
                txt_crit, tono_crit = modulo_alertas_voz.construir_texto_voz_criticos(
                    alertas_para_voz,
                    depto_usuario=depto_usr_live,
                    tono_urgente_criticos=bool(voz_cfg_live.get("tono_urgente_criticos", True)),
                )
                nonce_crit = f"crit_{alertas_para_voz[0]['equipo_key']}_{alertas_para_voz[0]['nivel']}_{int(ahora_epoch)}"
                _reproducir_voz_alerta_ticket(txt_crit, nonce_crit, tipo_tono=tono_crit)
                for al_v in alertas_para_voz:
                    ek = al_v["equipo_key"]
                    prev_t = tracker.get(ek) or {}
                    tracker[ek] = {
                        "nivel": al_v["nivel"],
                        "last_spoken_ts": ahora_epoch,
                        "ack_firma": prev_t.get("ack_firma", "") if prev_t.get("nivel") == al_v["nivel"] else "",
                    }
            else:
                for al_c in alertas_no_ack:
                    ek = al_c["equipo_key"]
                    if ek not in tracker:
                        tracker[ek] = {"nivel": al_c["nivel"], "last_spoken_ts": 0.0, "ack_firma": ""}

            if alertas_no_ack:
                hay_al_c = any(a["nivel"] == "ALARMA" for a in alertas_no_ack)
                bg_grad = (
                    "linear-gradient(135deg, #7f1d1d 0%, #b91c1c 55%, #dc2626 100%)"
                    if hay_al_c else
                    "linear-gradient(135deg, #92400e 0%, #d97706 60%, #f59e0b 100%)"
                )
                bdr_c = "#fecaca" if hay_al_c else "#fde68a"
                tit_c = (
                    f"🚨 ¡ALARMA EN EQUIPO CRÍTICO / IMPORTANTE! ({alertas_no_ack[0]['equipo']})"
                    if (len(alertas_no_ack) == 1 and hay_al_c) else (
                        f"⚠️ ADVERTENCIA EN EQUIPO VIGILADO ({alertas_no_ack[0]['equipo']})"
                        if len(alertas_no_ack) == 1 else
                        f"{'🚨' if hay_al_c else '⚠️'} {len(alertas_no_ack)} EQUIPOS VIGILADOS EN {'ALARMA / ALERTA' if hay_al_c else 'ADVERTENCIA'}"
                    )
                )
                rows_c_html = []
                for ac in alertas_no_ack[:4]:
                    is_al_i = (ac["nivel"] == "ALARMA")
                    c_fg = "#991b1b" if is_al_i else "#92400e"
                    c_bg = "#fee2e2" if is_al_i else "#fef3c7"
                    c_bd = "#fca5a5" if is_al_i else "#fcd34d"
                    rows_c_html.append(
                        f'<div style="background:rgba(255,255,255,0.96); border:1.5px solid {c_bd}; border-radius:10px; padding:9px 13px; margin-top:7px; color:#0f172a;">'
                        f'<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">'
                        f'<span style="font-size:1.02rem; font-weight:900; color:{c_fg};">{"🔴" if is_al_i else "🟡"} [Crit. {html.escape(ac["criticidad"])}] {html.escape(ac["equipo"])}</span>'
                        f'<span style="background:{c_bg}; color:{c_fg}; border:1px solid {c_bd}; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:800;">{html.escape(ac["nivel"])} • {html.escape(", ".join(ac["fuentes"][:2]))}</span>'
                        f'</div>'
                        f'<div style="font-size:12.4px; color:#334155; margin-top:3px;">'
                        f'<b>Área:</b> {html.escape(ac["area"])}'
                        f'{(" • <b>Código:</b> " + html.escape(ac["codigo_equipo"])) if ac.get("codigo_equipo") else ""}'
                        f' • <b>Motivo:</b> {html.escape(ac["motivo_principal"][:150])}'
                        f'</div></div>'
                    )

                st.markdown(_html_compact(f"""
                <div style="background:{bg_grad}; border:2px solid {bdr_c}; border-radius:16px; padding:16px 20px; margin:6px 0 12px 0; color:#ffffff;">
                    <div style="font-size:1.22rem; font-weight:900; letter-spacing:-0.2px;">{html.escape(tit_c)}</div>
                    <div style="font-size:12.6px; color:#fffbeb; margin-top:2px; font-weight:600;">
                        Vigilancia de equipos importantes/críticos ({html.escape(depto_usr_live)}) • Cooldown: {int(voz_cfg_live.get("cooldown_min", 15))} min.
                    </div>
                    {''.join(rows_c_html)}
                </div>
                """), unsafe_allow_html=True)

                if is_superadmin:
                    cb1, cb2, cb3 = st.columns([1.25, 1.15, 0.9])
                else:
                    cb1, cb3 = st.columns([1.45, 1.0])
                    cb2 = None
                if cb1.button("📡 Ver en Monitorización", type="primary", use_container_width=True, key="btn_go_mon_crit_alert"):
                    st.session_state.seccion_activa = SECCIONES_MENU[6]
                    st.rerun(scope="app")
                if cb2 is not None and cb2.button("🔊 Configurar Alertas Voz", use_container_width=True, key="btn_go_cfg_voz_alert"):
                    st.session_state.seccion_activa = SECCIONES_MENU[18]
                    st.rerun(scope="app")
                if cb3.button("✅ Enterado", use_container_width=True, key="btn_ack_crit_alert"):
                    for ac in alertas_no_ack:
                        ek = ac["equipo_key"]
                        tracker[ek] = {
                            "nivel": ac["nivel"],
                            "last_spoken_ts": ahora_epoch,
                            "ack_firma": ac["firma_estado"],
                        }
                    st.session_state["beta_global_stop_nonce"] = f"ack_crit_{datetime.now().strftime('%H%M%S%f')}"
                    st.rerun(scope="app")

        # 4. AUTO-ACTUALIZACIÓN EN VIVO DEL HUD DE BETA (Flota, OTs por técnico, Alarmas, IoT, Stock)
        #    Solo refresca la pantalla si realmente cambió alguna condición en la BD (cero parpadeo en reposo).
        _en_vista_beta_hud = _beta_ok_usr and (st.session_state.get("seccion_activa") in (SECCIONES_MENU[14], SECCIONES_MENU[19]))
        _sin_flujo_activo = (
            not modal_abierto_global
            and not st.session_state.get("beta_ticket_wizard")
            and not st.session_state.get("beta_cierre_wizard")
            and not st.session_state.get("beta_logout_auth_pending")
            and not st.session_state.get("mant_alertas_nuevos_tickets")
        )
        if _en_vista_beta_hud and _sin_flujo_activo:
            try:
                _af_hud = set(areas_sede_monitor) if areas_sede_monitor is not None else None
                _ab_hud = [t for t in db.get_tickets("Abierto") if _af_hud is None or t.get("area") in _af_hud]
                _blz_hud = [b for b in db.get_balizas_config(solo_activas=True) if _af_hud is None or b.get("area") in _af_hud]
                _tel_hud = db.get_ultima_telemetria_por_balizas()
                _iot_on_l = 0
                for _bh in _blz_hud:
                    _trh = _tel_hud.get(_bh["baliza_id"].upper())
                    if not _trh:
                        continue
                    _umbh = db.MODOS_HARDWARE_BALIZA.get(_bh.get("modo_hardware", "baliza_cableada"), {}).get("offline_default_seg", 90)
                    if db.evaluar_conectividad_baliza(_trh, umbral_offline_seg=_umbh).get("en_linea"):
                        _iot_on_l += 1
                _fl_hud = modulo_beta._compilar_estado_flota_hud(
                    db, cfg_live, areas_filtro=_af_hud, abiertos_list=_ab_hud, balizas_list=_blz_hud, ult_tel_map=_tel_hud
                )
                _al_hud = db.get_alertas_automaticas_live(solo_activas=True, limite=100)
                _cr_hud = db.escanear_equipos_criticos_en_alerta(
                    cfg=cfg_live, areas_filtro=list(_af_hud) if _af_hud is not None else None, umbral_offline_seg=90
                )
                _rp_hud = [r for r in db.get_repuestos_inventario() if r["stock_actual"] <= r["stock_minimo"]]
                _new_sig = (
                    tuple(sorted((str(t.get("codigo") or ""), str(t.get("tecnico_asignado") or ""), str(t.get("prioridad") or "")) for t in _ab_hud)),
                    _fl_hud["sig"],
                    len(_al_hud),
                    len(_cr_hud),
                    _iot_on_l,
                    len(_rp_hud),
                )
                _prev_sig = st.session_state.get("beta_hud_live_sig")
                if _prev_sig is not None and _new_sig != _prev_sig:
                    st.session_state["beta_hud_live_sig"] = _new_sig
                    st.session_state["_skip_activity_bump"] = True
                    st.rerun(scope="app")
            except Exception:
                pass

    _monitor_global_ot_y_alertas()
    if _beta_ok_usr:
        modulo_beta.render_beta_global_overlay(
            db, logic, cfg=cfg, user=user, is_admin=is_admin, is_superadmin=is_superadmin,
            sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            tab_beta_key=SECCIONES_MENU[14],
            allow_export_pdf=bool(w_perm.get("beta_exportar_pdf", True) and allow_export_global),
            tabs_perm=tabs_perm,
        )
    else:
        modulo_beta._inject_beta_wake_word_js(False)

    seccion_activa = st.session_state.seccion_activa

    # Capturador global RFID USB manos libres (activo en cualquier página sin hacer clic)
    modulo_asistencia_extras.render_rfid_global_listener(
        db_module=db,
        user=user,
        cfg=cfg,
        modo_taller_on=bool(st.session_state.get("modo_pantalla_taller", False)),
        seccion_activa=seccion_activa,
        home_key=SECCIONES_MENU[14],
    )

    # ==========================================================
    # PESTAÑA 1: REGISTRO DE SOLICITUDES (CREAR + CERRAR + ACTIVAS)
    # ==========================================================
    if seccion_activa == SECCIONES_MENU[0]:
        ver_reg_crear = w_perm.get('reg_crear', True)
        if not any([ver_reg_crear, w_perm.get('reg_cierre', True), w_perm.get('reg_activas', True)]):
            st.info('🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.')
        if ver_reg_crear:
            st.subheader("🟠 Crear Nueva Solicitud (Ticket)")
            now = datetime.now()
            anio_actual = str(now.year)
            mes_actual = logic.NOMBRES_MESES[now.month - 1]
            fecha_visual = now.strftime("%d/%m/%Y")
            hora_visual = now.strftime("%I:%M %p").lstrip("0")
            next_code = db.get_next_ticket_code()

            u_cod_emp_def = (user.get("codigo_empleado") or "").strip()
            u_nombre_def = (user.get("name") or "").strip()
            u_depto_def = (user.get("departamento") or "").strip()
            u_origen_def = u_depto_def if u_depto_def in departamentos else ""
            u_prefill_sig = f"{user.get('username', '')}|{u_cod_emp_def}|{u_nombre_def}|{u_origen_def}"

            if st.session_state.pop("limpiar_registro_pendiente", False):
                st.session_state["reg_area"] = ""
                st.session_state["reg_sala"] = ""
                st.session_state["reg_equipo"] = ""
                st.session_state["reg_cod_eq"] = ""
                st.session_state["reg_cod_emp"] = u_cod_emp_def
                st.session_state["reg_solicitante"] = u_nombre_def
                st.session_state["reg_origen"] = u_origen_def
                st.session_state["reg_prefill_sig"] = u_prefill_sig
                st.session_state["reg_tipo_tarea"] = ""
                st.session_state["reg_prioridad"] = "Media"
                st.session_state.pop("reg_tec_asig", None)
                st.session_state.pop("reg_tec_auto_sig", None)
                st.session_state["reg_desc"] = ""
            elif st.session_state.get("reg_prefill_sig") != u_prefill_sig:
                st.session_state["reg_cod_emp"] = u_cod_emp_def
                st.session_state["reg_solicitante"] = u_nombre_def
                st.session_state["reg_origen"] = u_origen_def
                st.session_state["reg_prefill_sig"] = u_prefill_sig

            if st.session_state.get("registro_ticket_msg"):
                st.success(st.session_state.pop("registro_ticket_msg"))

            if st.session_state.get("qr_ticket_banner"):
                st.info(st.session_state.pop("qr_ticket_banner"))

            c_top1, c_top2, c_top3 = st.columns(3)
            c_top1.text_input("Código Ticket (Auto)", value=next_code, disabled=True)
            c_top2.text_input("Fecha de Ingreso", value=fecha_visual, disabled=True)
            c_top3.text_input("Hora de Ingreso", value=hora_visual, disabled=True)

            c_loc1, c_loc2, c_loc3, c_loc4 = st.columns(4)
            sel_area = c_loc1.selectbox("Área *", [""] + base_areas, format_func=lambda x: "Seleccione..." if x == "" else x, key="reg_area")
            salas_disp = cfg["salasPorArea"].get(sel_area, []) if sel_area else []
            sel_sala = c_loc2.selectbox("Sala / Ubicación *", [""] + salas_disp, disabled=not bool(sel_area), format_func=lambda x: "Seleccione..." if x == "" else x, key="reg_sala")

            equipos_area = cfg["equiposPorArea"].get(sel_area, []) if sel_area else []
            equipos_disp = [
                e for e in equipos_area
                if sel_sala and (e.get("sala") == sel_sala or not e.get("sala"))
            ]
            nombres_eq = [e["nombre"] for e in equipos_disp]
            sel_equipo = c_loc3.selectbox(
                "Equipo / Máquina",
                [""] + nombres_eq,
                disabled=not bool(sel_sala),
                format_func=lambda x: "Seleccione..." if x == "" else x,
                key="reg_equipo"
            )

            cod_auto = next((e["codigo"] for e in equipos_disp if e["nombre"] == sel_equipo), "")
            st.session_state["reg_cod_eq"] = cod_auto
            cod_equipo = c_loc4.text_input(
                "Código del Equipo",
                disabled=True,
                placeholder="Autocompletado",
                key="reg_cod_eq"
            )

            c_emp1, c_emp2, c_emp3, c_emp4 = st.columns(4)
            cod_empleado = c_emp1.text_input("Cód. Empleado *", placeholder="Ej. EMP-123", key="reg_cod_emp")
            solicitante = c_emp2.text_input("Solicitante *", placeholder="Ej. Juan Pérez", key="reg_solicitante")
            origen = c_emp3.selectbox("Departamento *", [""] + departamentos, format_func=lambda x: "Seleccione..." if x == "" else x, key="reg_origen")

            tarea_disabled = (origen != "" and origen != "Mantenimiento")
            tipo_tarea = c_emp4.selectbox(
                "Tipo de Tarea",
                ["", "Preventivo", "Correctivo", "Mejora"],
                disabled=tarea_disabled,
                format_func=lambda x: "Seleccione..." if x == "" else ("Mejora de Proceso" if x == "Mejora" else x),
                key="reg_tipo_tarea"
            )
            if u_cod_emp_def:
                st.caption(f"✨ **Datos autocompletados con tu sesión activa:** `@{user.get('username', '')}` • 🪪 `{u_cod_emp_def}` (editables si registras a nombre de otra persona).")
            else:
                st.caption("ℹ️ Esta cuenta no tiene **Código de Empleado** registrado (ej. cuenta compartida de taller); complétalo manualmente para registrar la solicitud.")

            # Prioridad + Técnico Asignado según rol (solo Administradores pueden elegir; demás usuarios = Automático)
            if is_admin:
                tecs_act_reg = [t["nombre"] for t in db.get_tecnicos_planta(solo_activos=True)]
                sug_reg = db.sugerir_tecnico_ot(
                    area=sel_area, equipo=sel_equipo, sala=sel_sala, tipo_falla=tipo_tarea
                )
                sug_tec_nom = sug_reg.get("tecnico", "")
                sig_ctx = f"{sel_area}|{sel_sala}|{sel_equipo}|{tipo_tarea}"
                if st.session_state.get("reg_tec_auto_sig") != sig_ctx:
                    st.session_state["reg_tec_auto_sig"] = sig_ctx
                    if sug_tec_nom in tecs_act_reg:
                        st.session_state["reg_tec_asig"] = sug_tec_nom
                opts_tec_reg = ["AUTO"] + tecs_act_reg
                if st.session_state.get("reg_tec_asig") not in opts_tec_reg:
                    st.session_state["reg_tec_asig"] = sug_tec_nom if sug_tec_nom in opts_tec_reg else "AUTO"

                c_pr1, c_pr2 = st.columns([1.0, 2.0])
                sel_prioridad = c_pr1.selectbox(
                    "Prioridad *",
                    db.PRIORIDADES_TICKET,
                    index=2,
                    key="reg_prioridad"
                )
                sel_tec_asig = c_pr2.selectbox(
                    "👷 Técnico Asignado (Sugerido automáticamente — editable)",
                    opts_tec_reg,
                    format_func=lambda x: f"🤖 Automático ({sug_tec_nom or 'Mejor disponible'})" if x == "AUTO" else x,
                    key="reg_tec_asig"
                )
                if sug_tec_nom:
                    st.caption(f"🤖 **Sugerencia inteligente:** `{sug_tec_nom}` — {sug_reg.get('motivo', '')}")
            else:
                c_pr1, c_pr2 = st.columns([1.0, 2.0])
                sel_prioridad = c_pr1.selectbox(
                    "Prioridad *",
                    db.PRIORIDADES_TICKET,
                    index=2,
                    key="reg_prioridad"
                )
                c_pr2.text_input(
                    "👷 Técnico Asignado",
                    value="🤖 Automático",
                    disabled=True,
                    help="El sistema asignará automáticamente al técnico disponible más adecuado según especialidad, turno y carga. Solo un Administrador puede reasignarlo.",
                    key="reg_tec_auto_readonly"
                )
                sel_tec_asig = "AUTO"

            c_desc, c_btn = st.columns([4, 1], vertical_alignment="bottom")
            descripcion = c_desc.text_input("Descripción Breve *", placeholder="Ej. El motor principal se detuvo repentinamente...", key="reg_desc")

            if c_btn.button("➕ Registrar Ticket", type="primary", use_container_width=True):
                if not sel_area or not sel_sala or not cod_empleado.strip() or not solicitante.strip() or not origen or not descripcion.strip():
                    st.error("Completa todos los campos obligatorios marcados con *.")
                elif origen == "Mantenimiento" and not tipo_tarea:
                    st.error("Si el departamento es Mantenimiento, debes seleccionar el Tipo de Tarea.")
                else:
                    ok, msg = db.create_ticket({
                        "codigo": next_code,
                        "anio": anio_actual,
                        "mes": mes_actual,
                        "fechaVisual": fecha_visual,
                        "horaVisual": hora_visual,
                        "area": sel_area,
                        "sala": sel_sala,
                        "equipo": sel_equipo,
                        "codigoEquipo": cod_equipo,
                        "solicitante": solicitante.strip(),
                        "codigoEmpleado": cod_empleado.strip(),
                        "origen": origen,
                        "tipoTarea": "" if tarea_disabled else tipo_tarea,
                        "prioridad": sel_prioridad,
                        "tecnicoAsignado": sel_tec_asig,
                        "descripcion": descripcion.strip()
                    })
                    if ok:
                        st.session_state.limpiar_registro_pendiente = True
                        st.session_state.registro_ticket_msg = f"✅ {msg} ({next_code})"
                        st.rerun()
                    else:
                        st.error(msg)


        if w_perm.get('reg_cierre', True):
            st.divider()

            st.subheader("🟢 Cierre de Solicitud (Completar Ticket)")
            if not can_close_tickets:
                st.warning("🔒 **Acceso Restringido:** Solo los usuarios pertenecientes al departamento de **Mantenimiento** (o el administrador) pueden cerrar tickets técnicos.")
            else:
                def set_cierre_fields(tkt):
                    st.session_state["c_f_ing"] = tkt["fecha_visual"] if tkt else ""
                    st.session_state["c_h_ing"] = tkt["hora_visual"] if tkt else ""
                    st.session_state["c_area"] = tkt["area"] if tkt else ""
                    st.session_state["c_sala"] = tkt["sala"] if tkt else ""
                    st.session_state["c_eq"] = tkt["equipo"] if tkt else ""
                    st.session_state["c_codeq"] = tkt["codigo_equipo"] if tkt else ""
                    tipo_pref = tkt["tipo_tarea"] if (tkt and tkt.get("tipo_tarea")) else ""
                    st.session_state["c_tipo"] = tipo_pref if tipo_pref in ["", "Preventivo", "Correctivo", "Mejora"] else ""
                    if tkt and (tkt.get("tecnico_asignado") or "").strip():
                        st.session_state["c_tecnico"] = tkt["tecnico_asignado"].strip()

                def reset_horas_cierre():
                    for k in ["c_hi_h", "c_hi_m", "c_hi_ampm", "c_hf_h", "c_hf_m", "c_hf_ampm"]:
                        st.session_state[k] = None
                    st.session_state["c_t_tot"] = ""

                if st.session_state.pop("limpiar_cierre_pendiente", False):
                    st.session_state.ticket_encontrado = None
                    st.session_state.cierre_busq_msg = None
                    st.session_state["cierre_busq"] = ""
                    st.session_state["c_tecnico"] = ""
                    st.session_state["c_accion"] = ""
                    st.session_state["c_repuestos_lista"] = []
                    set_cierre_fields(None)
                    reset_horas_cierre()

                prefill_cod = st.session_state.pop("prefill_cierre_ticket_code", None)
                if prefill_cod:
                    tkt_pf = db.get_ticket_by_code(prefill_cod)
                    st.session_state["cierre_busq"] = prefill_cod
                    if tkt_pf:
                        st.session_state.ticket_encontrado = tkt_pf
                        st.session_state.cierre_busq_msg = ("success", f"Ticket {prefill_cod} cargado automáticamente desde el Centro de Alarmas.")
                        set_cierre_fields(tkt_pf)
                    else:
                        st.session_state.ticket_encontrado = None
                        st.session_state.cierre_busq_msg = ("error", f"El ticket {prefill_cod} ya fue cerrado o no existe.")
                        set_cierre_fields(None)

                b_col1, b_col2, b_col3 = st.columns([3, 1, 1], vertical_alignment="bottom")
                cod_busqueda = b_col1.text_input(
                    "Buscar Ticket Abierto (Autocompletar)",
                    placeholder="Ingrese código (ej. TKT-001)",
                    key="cierre_busq"
                ).strip().upper()

                if b_col2.button("🔍 Buscar", use_container_width=True):
                    tkt = db.get_ticket_by_code(cod_busqueda)
                    if tkt:
                        st.session_state.ticket_encontrado = tkt
                        st.session_state.cierre_busq_msg = ("success", "Ticket encontrado. Ubicación de equipo bloqueada por seguridad.")
                        set_cierre_fields(tkt)
                        st.rerun()
                    else:
                        st.session_state.ticket_encontrado = None
                        st.session_state.cierre_busq_msg = ("error", "Ticket no encontrado o ya fue cerrado.")
                        set_cierre_fields(None)
                        st.rerun()

                if b_col3.button("🧹 Limpiar", use_container_width=True):
                    st.session_state.ticket_encontrado = None
                    st.session_state.cierre_busq_msg = None
                    st.session_state["cierre_busq"] = ""
                    set_cierre_fields(None)
                    reset_horas_cierre()
                    st.rerun()

                if st.session_state.get("cierre_busq_msg"):
                    tipo_msg, txt_msg = st.session_state.cierre_busq_msg
                    if tipo_msg == "success":
                        st.success(txt_msg)
                    else:
                        st.error(txt_msg)

                tkt_enc = st.session_state.get("ticket_encontrado", None)

                r1_1, r1_2, r1_3 = st.columns(3)
                r1_1.text_input("Fecha de Ingreso", disabled=True, placeholder="Autocompletado", key="c_f_ing")
                r1_2.text_input("Hora de Ingreso", disabled=True, placeholder="Autocompletado", key="c_h_ing")
                r1_3.text_input("Área", disabled=True, placeholder="Autocompletado", key="c_area")

                r2_1, r2_2, r2_3 = st.columns(3)
                r2_1.text_input("Sala / Ubicación", disabled=True, placeholder="Autocompletado", key="c_sala")
                r2_2.text_input("Equipo / Máquina", disabled=True, placeholder="Autocompletado", key="c_eq")
                r2_3.text_input("Código del Equipo", disabled=True, placeholder="Autocompletado", key="c_codeq")

                r3_1, r3_2, r3_3 = st.columns(3)
                origen_tkt = tkt_enc["origen"] if tkt_enc else ""
                opciones_tipo = ["", "Preventivo", "Correctivo", "Mejora"]

                c_tipo = r3_1.selectbox(
                    "Tipo de Tarea Atendida *",
                    opciones_tipo,
                    disabled=bool(tkt_enc and origen_tkt == "Mantenimiento"),
                    format_func=lambda x: "Seleccione..." if x == "" else ("Mejora de Proceso" if x == "Mejora" else x),
                    key="c_tipo"
                )

                falla_disabled = (c_tipo != "Correctivo")
                c_falla = r3_2.selectbox(
                    "Tipo de Falla Real",
                    ["N/A", "Mecánica", "Eléctrica", "Neumática", "Operacional", "Otra"] if not falla_disabled else ["N/A"],
                    disabled=falla_disabled,
                    key="c_falla"
                )
                c_tecnico = r3_3.text_input("Técnico Responsable *", placeholder="Nombre del técnico...", key="c_tecnico")

                horas_12 = [f"{h:02d}" for h in range(1, 13)]
                minutos_60 = [f"{m:02d}" for m in range(0, 60)]
                periodos_ampm = ["AM", "PM"]

                r4_1, r4_2, r4_3 = st.columns([1.3, 1.3, 1])

                with r4_1:
                    st.markdown('<span style="font-size:12px; font-weight:700; color:#475569;">🕒 HORA DE INICIO *</span>', unsafe_allow_html=True)
                    hi_c1, hi_c2, hi_c3 = st.columns(3)
                    hi_h = hi_c1.selectbox("Hora Ini", horas_12, index=None, placeholder="HH", label_visibility="collapsed", key="c_hi_h")
                    hi_m = hi_c2.selectbox("Min Ini", minutos_60, index=None, placeholder="MM", label_visibility="collapsed", key="c_hi_m")
                    hi_p = hi_c3.selectbox("AM/PM Ini", periodos_ampm, index=None, placeholder="AM/PM", label_visibility="collapsed", key="c_hi_ampm")

                with r4_2:
                    st.markdown('<span style="font-size:12px; font-weight:700; color:#475569;">⏱️ HORA DE FINALIZACIÓN *</span>', unsafe_allow_html=True)
                    hf_c1, hf_c2, hf_c3 = st.columns(3)
                    hf_h = hf_c1.selectbox("Hora Fin", horas_12, index=None, placeholder="HH", label_visibility="collapsed", key="c_hf_h")
                    hf_m = hf_c2.selectbox("Min Fin", minutos_60, index=None, placeholder="MM", label_visibility="collapsed", key="c_hf_m")
                    hf_p = hf_c3.selectbox("AM/PM Fin", periodos_ampm, index=None, placeholder="AM/PM", label_visibility="collapsed", key="c_hf_ampm")

                h_ini_str = f"{hi_h}:{hi_m} {hi_p}" if (hi_h and hi_m and hi_p) else ""
                h_fin_str = f"{hf_h}:{hf_m} {hf_p}" if (hf_h and hf_m and hf_p) else ""

                tiempo_str, tiempo_dec = logic.calcular_tiempo(h_ini_str, h_fin_str)
                st.session_state["c_t_tot"] = tiempo_str

                with r4_3:
                    st.markdown('<span style="font-size:12px; font-weight:700; color:#475569;">TIEMPO TOTAL TOMADO</span>', unsafe_allow_html=True)
                    st.text_input(
                        "Tiempo Total Tomado",
                        disabled=True,
                        placeholder="Calculado auto.",
                        label_visibility="collapsed",
                        key="c_t_tot"
                    )

                rep_inv_c = db.get_repuestos_inventario()
                rep_opts_c = ["(Seleccione un repuesto...)"] + [
                    f"{r['codigo']} — {r['nombre']} (Stock: {r['stock_actual']:g} {r['unidad']})"
                    for r in rep_inv_c
                ]
                st.session_state.setdefault("c_repuestos_lista", [])
                rp_c1, rp_c2, rp_c3 = st.columns([2.3, 0.85, 0.75], vertical_alignment="bottom")
                c_rep_sel = rp_c1.selectbox("📦 Repuestos utilizados (opcional — puedes añadir varios)", rep_opts_c, key="c_rep_sel")
                c_rep_qty = rp_c2.number_input("Cantidad usada", min_value=0.0, step=1.0, value=1.0, key="c_rep_qty")
                if rp_c3.button("➕ Añadir", use_container_width=True, key="btn_c_add_rep"):
                    if c_rep_sel != rep_opts_c[0] and c_rep_qty > 0:
                        r_obj_add = rep_inv_c[rep_opts_c.index(c_rep_sel) - 1]
                        lista_cur = list(st.session_state.get("c_repuestos_lista") or [])
                        encontrado = next((x for x in lista_cur if x["id"] == r_obj_add["id"]), None)
                        if encontrado:
                            encontrado["cantidad"] = round(float(encontrado["cantidad"]) + float(c_rep_qty), 2)
                        else:
                            lista_cur.append({
                                "id": r_obj_add["id"],
                                "codigo": r_obj_add["codigo"],
                                "nombre": r_obj_add["nombre"],
                                "unidad": r_obj_add["unidad"],
                                "costo_unitario": float(r_obj_add.get("costo_unitario") or 0.0),
                                "cantidad": float(c_rep_qty),
                            })
                        st.session_state["c_repuestos_lista"] = lista_cur
                        st.rerun()
                    else:
                        st.warning("Selecciona un repuesto válido y una cantidad mayor a 0.")

                lista_reps_c = st.session_state.get("c_repuestos_lista") or []
                if lista_reps_c:
                    st.caption(f"🧾 **Repuestos añadidos a esta OT ({len(lista_reps_c)}):**")
                    for idx_lr, lr in enumerate(lista_reps_c):
                        lc1, lc2 = st.columns([4.4, 0.6], vertical_alignment="center")
                        sub_c = float(lr["cantidad"]) * float(lr.get("costo_unitario") or 0.0)
                        lc1.markdown(
                            f"• `{lr['codigo']}` **{lr['nombre']}** — **{lr['cantidad']:g} {lr['unidad']}** "
                            f"*(est. {sub_c:,.2f})*"
                        )
                        if lc2.button("✖️", key=f"btn_c_del_rep_{idx_lr}", help="Quitar repuesto"):
                            lista_reps_c.pop(idx_lr)
                            st.session_state["c_repuestos_lista"] = lista_reps_c
                            st.rerun()

                r5_1, r5_2 = st.columns([3, 1], vertical_alignment="bottom")
                c_accion = r5_1.text_input("Acción Tomada / Solución Realizada *", placeholder="Ej. Se reemplazó el sensor defectuoso y se calibró...", key="c_accion")

                if r5_2.button("✅ Ejecutar Cierre", type="primary", use_container_width=True):
                    if not tkt_enc:
                        st.error("Primero busca y selecciona un ticket abierto válido.")
                    elif not c_tipo or not c_tecnico.strip() or not h_ini_str or not h_fin_str or not c_accion.strip():
                        st.error("Completa todos los campos obligatorios para cerrar el ticket.")
                    else:
                        db.close_ticket({
                            "codigo": tkt_enc["codigo"],
                            "anio": tkt_enc["anio"],
                            "mes": tkt_enc["mes"],
                            "area": tkt_enc["area"],
                            "sala": tkt_enc["sala"],
                            "equipo": tkt_enc["equipo"],
                            "codigoEquipo": tkt_enc["codigo_equipo"],
                            "tipo": c_tipo,
                            "tipoFalla": c_falla if c_tipo == "Correctivo" else "N/A",
                            "tecnico": c_tecnico.strip(),
                            "accionTomada": c_accion.strip(),
                            "horaInicio": h_ini_str,
                            "horaFin": h_fin_str,
                            "tiempoTotal": tiempo_str or "0h 0m"
                        }, tiempo_dec)
                        reps_a_descontar = list(st.session_state.get("c_repuestos_lista") or [])
                        if not reps_a_descontar and c_rep_sel != rep_opts_c[0] and c_rep_qty > 0:
                            r_obj_c = rep_inv_c[rep_opts_c.index(c_rep_sel) - 1]
                            reps_a_descontar.append({
                                "id": r_obj_c["id"],
                                "cantidad": float(c_rep_qty),
                            })
                        msgs_rep = []
                        for r_item_d in reps_a_descontar:
                            ok_rc, msg_rc, bajo_rc = db.registrar_consumo_repuesto(
                                r_item_d["id"], float(r_item_d["cantidad"]),
                                referencia_ot=tkt_enc["codigo"],
                                equipo=tkt_enc["equipo"],
                                usuario=c_tecnico.strip(),
                                nota=f"Cierre {c_tipo} {tkt_enc['codigo']}"
                            )
                            if ok_rc:
                                msgs_rep.append(msg_rc + (" ⚠️" if bajo_rc else ""))
                        extra_rep_msg = (" | 📦 " + " • ".join(msgs_rep)) if msgs_rep else ""
                        st.session_state.limpiar_cierre_pendiente = True
                        if c_tipo == "Correctivo":
                            st.session_state.cierre_busq_msg = ("success", f"Ticket cerrado. +{tiempo_dec} hrs sumadas al tiempo detenido global.{extra_rep_msg}")
                        else:
                            st.session_state.cierre_busq_msg = ("success", f"Ticket cerrado exitosamente.{extra_rep_msg}")
                        st.rerun()

        if w_perm.get('reg_activas', True):
            st.divider()

            activos = db.get_tickets("Abierto")
            st.subheader(f"🔵 Solicitudes Activas (Pendientes de Cierre) — Total Abiertas: {len(activos)}")
            if activos:
                prio_emo = {"Crítica": "🔴 Crítica", "Alta": "🟠 Alta", "Media": "🟡 Media", "Baja": "🟢 Baja"}
                df_act = pd.DataFrame([
                    {
                        "Código": t["codigo"],
                        "Prioridad": prio_emo.get(t.get("prioridad") or "Media", t.get("prioridad") or "Media"),
                        "Técnico Asignado": (t.get("tecnico_asignado") or "").strip() or "Sin asignar",
                        "Fecha": t["fecha_visual"],
                        "Hora": t["hora_visual"],
                        "Área": t["area"],
                        "Sala": t["sala"],
                        "Equipo": t["equipo"],
                        "Departamento": t["origen"],
                        "Solicitante": t["solicitante"],
                        "Descripción": t["descripcion"],
                    }
                    for t in activos
                ])
                _render_tabla_industrial(df_act, center_cols=["Código", "Prioridad", "Fecha", "Hora"], max_height=380)

                if is_admin and w_perm.get("reg_reasignar", True):
                    tecs_act_r = [t["nombre"] for t in db.get_tecnicos_planta(solo_activos=True)]
                    with st.expander("🔄 Reasignación Rápida de Técnico / Prioridad (1 clic)", expanded=False):
                        rr1, rr2, rr3, rr4 = st.columns([1.1, 1.6, 1.0, 0.9], vertical_alignment="bottom")
                        cods_act = [t["codigo"] for t in activos]
                        sel_cod_r = rr1.selectbox("Ticket Abierto", cods_act, key="reasig_act_cod")
                        t_r_obj = next((x for x in activos if x["codigo"] == sel_cod_r), activos[0])
                        cur_tr = (t_r_obj.get("tecnico_asignado") or "").strip()
                        opts_tr = [""] + tecs_act_r
                        if cur_tr and cur_tr not in opts_tr:
                            opts_tr.append(cur_tr)
                        sel_tec_r = rr2.selectbox(
                            "Nuevo Técnico Asignado",
                            opts_tr,
                            index=opts_tr.index(cur_tr) if cur_tr in opts_tr else 0,
                            format_func=lambda x: "Sin asignar" if x == "" else x,
                            key="reasig_act_tec"
                        )
                        cur_pr_r = (t_r_obj.get("prioridad") or "Media").strip()
                        sel_pr_r = rr3.selectbox(
                            "Prioridad",
                            db.PRIORIDADES_TICKET,
                            index=db.PRIORIDADES_TICKET.index(cur_pr_r) if cur_pr_r in db.PRIORIDADES_TICKET else 2,
                            key="reasig_act_prio"
                        )
                        if rr4.button("💾 Reasignar", type="primary", use_container_width=True, key="btn_reasig_act"):
                            ok_ra, msg_ra = db.update_ticket_asignacion(sel_cod_r, tecnico_asignado=sel_tec_r, prioridad=sel_pr_r)
                            if ok_ra:
                                st.success(f"✅ {msg_ra}")
                                st.rerun()
                            else:
                                st.error(msg_ra)
            else:
                st.info("No hay solicitudes activas en este momento. Todas las solicitudes creadas han sido cerradas.")

    # ==========================================================
    # PESTAÑA 2: VISOR DE SOLICITUDES
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[1]:
        matriz = db.get_matriz_solicitudes()
        anios_disp = db.get_anios_disponibles(matriz)
        f_col1, f_col2 = st.columns(2)
        anio_visor = f_col1.selectbox("Filtrar Año", anios_disp, index=_idx_anio_actual(anios_disp), key="visor_sol_anio")
        mes_visor = f_col2.selectbox("Filtrar Mes", ["Todos"] + logic.NOMBRES_MESES, key="visor_sol_mes")

        mensual_rows = []
        for m in logic.NOMBRES_MESES:
            items = matriz.get(anio_visor, {}).get(m, [])
            cre = sum(x.get("creadas", 0) for x in items)
            res = sum(x.get("resueltas", 0) for x in items)
            mensual_rows.append({"Mes": m, "Creadas": cre, "Resueltas": res, "Pendientes": max(0, cre - res)})
        df_mensual = pd.DataFrame(mensual_rows)

        tot_creadas = int(df_mensual["Creadas"].sum())
        tot_resueltas = int(df_mensual["Resueltas"].sum())
        tot_pendientes = tot_creadas - tot_resueltas
        tasa_res = round((tot_resueltas / tot_creadas) * 100) if tot_creadas > 0 else 0

        ver_vs_kpis = w_perm.get("vs_kpis", True)
        ver_vs_gm = w_perm.get("vs_graf_mensual", True)
        ver_vs_ga = w_perm.get("vs_graf_area", True)
        ver_vs_urg = w_perm.get("vs_urgentes", True)
        ver_vs_ots = w_perm.get("vs_ots_tecnico", True)
        ver_vs_hist = w_perm.get("vs_historial", True)

        if not any([ver_vs_kpis, ver_vs_gm, ver_vs_ga, ver_vs_urg, ver_vs_ots, ver_vs_hist]):
            st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")

        if ver_vs_kpis:
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Total Solicitudes Creadas", tot_creadas, f"Año {anio_visor}")
            k2.metric("Solicitudes Resueltas", tot_resueltas, f"Año {anio_visor}")
            k3.metric("No Resueltas (Pendientes)", tot_pendientes, "En atraso", delta_color="inverse")
            k4.metric("Tasa de Resolución", f"{tasa_res}%", "Eficiencia")

        def _render_graf_mensual_vs():
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.plotly_chart(charts.plot_solicitudes_mensuales(df_mensual, anio_visor), use_container_width=True)

        def _render_graf_area_vs():
            area_rows = []
            for area in base_areas:
                if mes_visor != "Todos":
                    d = next((x for x in matriz.get(anio_visor, {}).get(mes_visor, []) if x["area"] == area), {})
                    cre, res = d.get("creadas", 0), d.get("resueltas", 0)
                else:
                    cre = sum(next((x.get("creadas", 0) for x in matriz.get(anio_visor, {}).get(m, []) if x["area"] == area), 0) for m in logic.NOMBRES_MESES)
                    res = sum(next((x.get("resueltas", 0) for x in matriz.get(anio_visor, {}).get(m, []) if x["area"] == area), 0) for m in logic.NOMBRES_MESES)
                area_rows.append({"Área": area, "Creadas": cre, "Resueltas": res, "Pendientes": max(0, cre - res)})
            df_area = pd.DataFrame(area_rows)
            titulo_p = f"Todo el {anio_visor}" if mes_visor == "Todos" else f"{mes_visor} {anio_visor}"
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.plotly_chart(charts.plot_solicitudes_area(df_area, titulo_p), use_container_width=True)

        if ver_vs_gm and ver_vs_ga:
            g_col1, g_col2 = st.columns(2)
            with g_col1:
                _render_graf_mensual_vs()
            with g_col2:
                _render_graf_area_vs()
        elif ver_vs_gm:
            _render_graf_mensual_vs()
        elif ver_vs_ga:
            _render_graf_area_vs()

        # Bloques 1 y 2 (ancho completo, uno debajo del otro): Solicitudes Más Urgentes + OTs sin cerrar por técnico
        if ver_vs_urg:
            _render_bloque_solicitudes_urgentes(
                anio=anio_visor, mes=mes_visor, can_reassign=False, key_prefix="vs_urg"
            )
        if ver_vs_ots:
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                ots_vs_data = db.get_ots_abiertas_por_tecnico(anio=anio_visor, mes=mes_visor)
                df_ots_vs = pd.DataFrame(ots_vs_data) if ots_vs_data else pd.DataFrame()
                if not df_ots_vs.empty and df_ots_vs["Total Sin Cerrar"].sum() > 0:
                    fig_ots_vs = charts.plot_ots_abiertas_por_tecnico(
                        df_ots_vs,
                        titulo=f"📌 OTs sin Cerrar por Técnico ({mes_visor} {anio_visor})"
                    )
                    if fig_ots_vs is not None:
                        fig_ots_vs.update_layout(
                            title=dict(y=0.96, yanchor="top"),
                            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
                            margin=dict(t=64, b=36, l=20, r=95),
                        )
                        st.plotly_chart(fig_ots_vs, use_container_width=True)
                else:
                    st.markdown("**📌 OTs sin Cerrar por Técnico**")
                    st.success(f"🎉 Sin OTs abiertas ni PMs pendientes para **{mes_visor} {anio_visor}**.")

        if ver_vs_hist:
            st.subheader("🟢 Historial de Solicitudes Resueltas (Últimos Cierres)")
            resueltos = db.get_tickets("Cerrado")
            if resueltos:
                df_res = pd.DataFrame(resueltos)[[
                    "codigo", "mes", "anio", "area", "sala", "equipo", "codigo_equipo", "tipo_tarea", "tipo_falla", "tiempo_total", "tecnico"
                ]]
                df_res.columns = ["Código", "Mes", "Año", "Área", "Sala", "Equipo", "Cód. Equipo", "Tipo", "Falla", "Tiempo Total", "Técnico"]
                _render_tabla_industrial(df_res, center_cols=["Código", "Mes", "Año", "Tiempo Total"], max_height=380)
            else:
                st.info("Aún no se han cerrado tickets. Los tickets cerrados aparecerán aquí con su detalle de tiempo y técnico responsable.")

    # ==========================================================
    # PESTAÑA 3: ANÁLISIS DE FALLAS
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[2]:
        matriz = db.get_matriz_solicitudes()
        fallas_all = db.get_historial_fallas()

        ver_af_vg = w_perm.get("af_var_global", True)
        ver_af_va = w_perm.get("af_var_area", True)
        ver_af_hx = w_perm.get("af_horas_extras", True)
        ver_af_rgt = w_perm.get("af_regimen_turnos", True)
        ver_af_top = w_perm.get("af_top_criticos", True)
        ver_af_dist = w_perm.get("af_dist_fallas", True)
        ver_af_reg = w_perm.get("af_registro", True)

        vf1, vf2 = st.columns(2)
        filtro_var_mes = vf1.selectbox("Mes", ["Todos"] + logic.NOMBRES_MESES, key="var_mes")
        anios_fallas = db.get_anios_disponibles(matriz)
        filtro_var_anio = vf2.selectbox("Año", anios_fallas, index=_idx_anio_actual(anios_fallas), key="var_anio")

        fallas_filt = [
            f for f in fallas_all
            if (filtro_var_mes == "Todos" or f["mes"] == filtro_var_mes) and f["anio"] == filtro_var_anio
        ]
        det_ht_global = db.calcular_horas_operativas_programadas(filtro_var_mes, filtro_var_anio, area=None, cfg=cfg)
        ht_global = det_ht_global["horas_totales"]
        ht_global_str = f"{ht_global:,.1f}" if (ht_global % 1) else f"{int(ht_global):,}"
        sub_ht_global = det_ht_global["regimen_lbl"] + (f" • +{det_ht_global['horas_extras']:g}h extra" if det_ht_global["horas_extras"] > 0 else "")
        hp_global = sum(f["tiempo"] for f in fallas_filt)
        na_global = sum(f["averias"] for f in fallas_filt)
        meta_global = db.get_meta_mttr("GLOBAL")

        if not any([ver_af_vg, ver_af_va, ver_af_hx, ver_af_rgt, ver_af_top, ver_af_dist, ver_af_reg, w_perm.get("af_malos_actores", True)]):
            st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")

        if ver_af_vg:
            st.subheader("🧮 Variables Operativas Globales")
            vg1, vg2, vg3, vg4 = st.columns(4)
            vg1.metric("Horas Totales Prog. (Auto)", f"{ht_global_str} hrs", sub_ht_global)
            vg2.metric("Horas Parada (Auto filtrado)", f"{hp_global:.1f} hrs")
            vg3.metric("Número Averías (Auto filtrado)", na_global)
            nueva_meta_g = vg4.number_input("Meta MTTR (hrs)", min_value=0.1, step=0.1, value=meta_global, disabled=not is_admin, key="meta_g")
            if is_admin and nueva_meta_g != meta_global:
                db.set_meta_mttr("GLOBAL", nueva_meta_g)

        if ver_af_va:
            st.subheader("🏭 Variables Operativas Específicas (Por Área)")
            area_espec = st.selectbox("Seleccionar Área", base_areas, key="var_area_espec")
            det_ht_area = db.calcular_horas_operativas_programadas(filtro_var_mes, filtro_var_anio, area=area_espec, cfg=cfg)
            ht_area = det_ht_area["horas_totales"]
            ht_area_str = f"{ht_area:,.1f}" if (ht_area % 1) else f"{int(ht_area):,}"
            sub_ht_area = det_ht_area["regimen_lbl"] + (f" • +{det_ht_area['horas_extras']:g}h extra" if det_ht_area["horas_extras"] > 0 else "")
            fallas_area = [f for f in fallas_filt if f["area"] == area_espec]
            hp_area = sum(f["tiempo"] for f in fallas_area)
            na_area = sum(f["averias"] for f in fallas_area)
            meta_area = db.get_meta_mttr(area_espec)

            va1, va2, va3, va4 = st.columns(4)
            va1.metric("Horas Totales Prog. (Área)", f"{ht_area_str} hrs", sub_ht_area)
            va2.metric("Horas Parada (Área)", f"{hp_area:.1f} hrs")
            va3.metric("Número Averías (Área)", na_area)
            nueva_meta_a = va4.number_input("Meta MTTR Área (hrs)", min_value=0.1, step=0.1, value=meta_area, disabled=not is_admin, key="meta_a")
            if is_admin and nueva_meta_a != meta_area:
                db.set_meta_mttr(area_espec, nueva_meta_a)

        if ver_af_hx or ver_af_rgt:
            modulo_asistencia_extras.render_bloque_regimen_y_horas_extras(
                db_module=db,
                logic_module=logic,
                sel_anio=filtro_var_anio,
                sel_mes=filtro_var_mes,
                base_areas=base_areas,
                cfg=cfg,
                is_admin=is_admin,
                user=user,
                show_horas_extras=ver_af_hx,
                show_regimen=ver_af_rgt,
            )

        def _render_af_top_criticos():
            with st.container(border=True):
                st.markdown("#### 🚨 Top Equipos Críticos")
                if fallas_filt:
                    eq_map = {}
                    for f in fallas_filt:
                        eq = f["equipo"] or "Sin especificar"
                        eq_map.setdefault(eq, {"Área": f["area"], "Equipo": eq, "Averías": 0, "T. Detenido": 0.0})
                        eq_map[eq]["Averías"] += f["averias"]
                        eq_map[eq]["T. Detenido"] += f["tiempo"]
                    top_list = sorted(eq_map.values(), key=lambda x: x["T. Detenido"], reverse=True)[:4]
                    for item in top_list:
                        t = item["T. Detenido"]
                        item["Impacto"] = "🔴 Alto" if t > 6 else ("🟡 Medio" if t > 3 else "🟢 Bajo")
                        item["T. Detenido (hrs)"] = f"{t:.1f} hrs"
                    df_top = pd.DataFrame(top_list)[["Área", "Equipo", "Averías", "T. Detenido (hrs)", "Impacto"]]
                    _render_tabla_industrial(df_top, center_cols=["Averías", "T. Detenido (hrs)", "Impacto"], max_height=280)
                else:
                    st.markdown(
                        '<p style="text-align:center; color:#64748b; padding:32px 0; font-size:0.88rem;">'
                        'No hay equipos con averías registradas. Crea un ticket correctivo para iniciar el análisis.'
                        '</p>',
                        unsafe_allow_html=True
                    )

                st.markdown("""
                <div style="margin-top: 14px; padding-top: 12px; border-top: 1px solid #f1f5f9;
                            display: flex; flex-wrap: wrap; justify-content: center; align-items: center;
                            gap: 14px; font-size: 12px; color: #64748b; font-weight: 500;">
                    <span style="color: #334155; font-weight: 700;">Impacto por tiempo acumulado:</span>
                    <span style="display: inline-flex; align-items: center; gap: 5px;">
                        <span style="width: 9px; height: 9px; border-radius: 50%; background-color: #ef4444; display: inline-block;"></span>
                        Alto (&gt; 6 hrs)
                    </span>
                    <span style="display: inline-flex; align-items: center; gap: 5px;">
                        <span style="width: 9px; height: 9px; border-radius: 50%; background-color: #f59e0b; display: inline-block;"></span>
                        Medio (3 a 6 hrs)
                    </span>
                    <span style="display: inline-flex; align-items: center; gap: 5px;">
                        <span style="width: 9px; height: 9px; border-radius: 50%; background-color: #10b981; display: inline-block;"></span>
                        Bajo (&le; 3 hrs)
                    </span>
                </div>
                """, unsafe_allow_html=True)

        def _render_af_dist_fallas():
            with st.container(border=True):
                st.markdown("#### 📊 Distribución por Tipo de Falla")
                if fallas_filt:
                    f_map = {}
                    for f in fallas_filt:
                        det = f["detalle"] or "Otra"
                        if det != "N/A":
                            f_map[det] = f_map.get(det, 0) + f["averias"]

                    if f_map:
                        color_fallas = {
                            "Mecánica": "#ef4444",
                            "Eléctrica": "#f59e0b",
                            "Neumática": "#3b82f6",
                            "Operacional": "#64748b",
                            "Otra": "#a855f7"
                        }
                        ordenado = sorted(f_map.items(), key=lambda x: x[1], reverse=True)
                        max_f = max(v for _, v in ordenado) or 1

                        items_html = []
                        for tipo_f, cant in ordenado:
                            pct_w = round((cant / max_f) * 100, 1)
                            bar_color = color_fallas.get(tipo_f, "#64748b")
                            etiqueta_falla = "falla" if cant == 1 else "fallas"
                            items_html.append(
                                f'<div style="margin-bottom:14px;">'
                                f'<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">'
                                f'<span style="font-size:14px; font-weight:700; color:#334155;">{tipo_f}</span>'
                                f'<span style="font-size:13px; font-weight:700; color:#64748b;">{cant} {etiqueta_falla}</span>'
                                f'</div>'
                                f'<div style="width:100%; height:14px; background-color:#f1f5f9; border-radius:999px; overflow:hidden;">'
                                f'<div style="width:{pct_w}%; height:100%; background-color:{bar_color}; border-radius:999px;"></div>'
                                f'</div>'
                                f'</div>'
                            )

                        barras_html = f'<div style="padding: 10px 4px 8px 4px;">{"".join(items_html)}</div>'
                        st.markdown(barras_html, unsafe_allow_html=True)
                    else:
                        st.markdown('<p style="text-align:center; color:#64748b; padding:32px 0; font-size:0.88rem;">No hay fallas para este periodo.</p>', unsafe_allow_html=True)
                else:
                    st.markdown('<p style="text-align:center; color:#64748b; padding:32px 0; font-size:0.88rem;">No hay fallas para este periodo.</p>', unsafe_allow_html=True)

        if ver_af_top or ver_af_dist:
            if ver_af_vg or ver_af_va:
                st.divider()
            if ver_af_top and ver_af_dist:
                col_top, col_par = st.columns(2)
                with col_top:
                    _render_af_top_criticos()
                with col_par:
                    _render_af_dist_fallas()
            elif ver_af_top:
                _render_af_top_criticos()
            else:
                _render_af_dist_fallas()

        if ver_af_reg:
            st.subheader("📋 Registro Detallado de Averías por Equipo")
            if fallas_filt:
                df_fallas = pd.DataFrame(fallas_filt)[["mes", "area", "sala", "equipo", "codigo_equipo", "detalle", "averias", "tiempo", "impacto"]]
                df_fallas.columns = ["Mes", "Área", "Sala", "Equipo", "Cód. Equipo", "Detalle / Falla", "Cant. Averías", "Tiempo Perdido (hrs)", "Impacto"]
                _render_tabla_industrial(df_fallas, center_cols=["Mes", "Cant. Averías", "Tiempo Perdido (hrs)", "Impacto"], max_height=380)
            else:
                st.info("No hay averías críticas registradas para este periodo.")

        if w_perm.get("af_malos_actores", True):
            st.divider()
            st.subheader("🕵️ Detector Automático de Reincidencia (Malos Actores) y 5 Porqués (RCA)")
            ma_f1, ma_f2 = st.columns([2.2, 1.0], vertical_alignment="center")
            ma_f1.caption(
                "Detecta automáticamente equipos que repiten averías en el periodo evaluado y sugiere ajustes preventivos "
                "para abrir un Análisis Causa Raíz (5 Porqués)."
            )
            umbral_ma = ma_f2.number_input("Umbral reincidencia (averías)", min_value=2, max_value=10, value=3, step=1, key="af_umbral_ma")

            malos_act = db.detectar_malos_actores(filtro_var_anio, filtro_var_mes, umbral_fallas=int(umbral_ma))
            if malos_act:
                for idx_ma, ma in enumerate(malos_act):
                    c_ma1, c_ma2 = st.columns([3.4, 1.1], vertical_alignment="center")
                    c_ma1.markdown(_html_compact(f"""
                    <div style="background:#fef2f2; border:1px solid #fecaca; border-left:4px solid #dc2626; border-radius:10px; padding:10px 14px; margin-bottom:6px;">
                        <div style="font-size:13.5px; font-weight:800; color:#991b1b;">
                            🚨 {html.escape(ma['equipo'])} <span style="font-weight:600; color:#b91c1c;">({html.escape(ma['area'])})</span>
                            — {ma['averias']} averías • {ma['tiempo_hrs']} hrs • Modo: {html.escape(ma['modo_predominante'])}
                        </div>
                        <div style="font-size:12px; color:#7f1d1d; margin-top:3px;">
                            💡 <b>Acción sugerida al PM:</b> {html.escape(ma['recomendacion_pm'])}
                        </div>
                    </div>
                    """), unsafe_allow_html=True)
                    if c_ma2.button("🧠 Abrir 5 Porqués", key=f"btn_prefill_rca_{idx_ma}", use_container_width=True):
                        st.session_state["rca_prefill"] = ma
                        st.rerun()
            else:
                st.success(f"✅ Sin equipos reincidentes (≥ {int(umbral_ma)} averías o ≥ 8 hrs de parada) en el periodo seleccionado.")

            if st.session_state.get("rca_feedback_msg"):
                st.success(st.session_state.pop("rca_feedback_msg"))

            pref_rca = st.session_state.pop("rca_prefill", None)
            if pref_rca:
                st.session_state["rca_area_in"] = pref_rca["area"]
                st.session_state["rca_eq_in"] = pref_rca["equipo"]
                st.session_state["rca_cod_in"] = pref_rca.get("codigo_equipo", "")
                st.session_state["rca_prob_in"] = f"Reincidencia ({pref_rca['averias']} fallas / {pref_rca['tiempo_hrs']} hrs) — Modo predominante: {pref_rca['modo_predominante']}"
                st.session_state["rca_pm_in"] = pref_rca.get("recomendacion_pm", "")

            with st.expander("🧠 Registrar Nuevo Análisis Causa Raíz (5 Porqués — RCA)", expanded=bool(pref_rca)):
                rc1, rc2, rc3 = st.columns([1.2, 1.4, 0.9])
                rca_area = rc1.text_input("Área", value=st.session_state.get("rca_area_in", base_areas[0] if base_areas else ""), key="rca_area_in")
                rca_eq = rc2.text_input("Equipo *", placeholder="Ej. Bomba Centrífuga #05", key="rca_eq_in")
                rca_cod = rc3.text_input("Código", placeholder="Ej. BOM-01", key="rca_cod_in")
                rca_prob = st.text_input("Problema / Falla Reincidente *", placeholder="Ej. Fuga repetitiva en sello mecánico cada 3 semanas", key="rca_prob_in")
                p1_q = st.text_input("1° ¿Por qué ocurrió?", key="rca_p1")
                p2_q = st.text_input("2° ¿Por qué?", key="rca_p2")
                p3_q = st.text_input("3° ¿Por qué?", key="rca_p3")
                p4_q = st.text_input("4° ¿Por qué?", key="rca_p4")
                p5_q = st.text_input("5° ¿Por qué?", key="rca_p5")
                rc4, rc5 = st.columns(2)
                rca_cr = rc4.text_input("🎯 Causa Raíz Identificada *", placeholder="Ej. Desalineación eje-motor por base floja", key="rca_cr_in")
                rca_ac = rc5.text_input("🛠️ Acción Correctiva Definitiva *", placeholder="Ej. Reparar base + alineación láser", key="rca_ac_in")
                rc6, rc7 = st.columns([1.6, 1.0])
                rca_pm = rc6.text_input("📅 Ajuste sugerido al Plan Preventivo", key="rca_pm_in")
                rca_resp = rc7.text_input("Responsable", value=user.get("name", ""), key="rca_resp_in")

                if st.button("💾 Guardar Análisis RCA (5 Porqués)", type="primary", use_container_width=True, key="btn_save_rca"):
                    ok_rca, msg_rca = db.save_analisis_rca({
                        "area": rca_area, "equipo": rca_eq, "codigo_equipo": rca_cod,
                        "problema": rca_prob, "porque_1": p1_q, "porque_2": p2_q,
                        "porque_3": p3_q, "porque_4": p4_q, "porque_5": p5_q,
                        "causa_raiz": rca_cr, "accion_correctiva": rca_ac,
                        "ajuste_pm_sugerido": rca_pm, "responsable": rca_resp,
                    })
                    if ok_rca:
                        st.session_state["rca_feedback_msg"] = f"✅ {msg_rca}"
                        st.rerun()
                    else:
                        st.error(msg_rca)

            rcas_saved = db.get_analisis_rca(limite=20)
            if rcas_saved:
                with st.expander(f"📚 Historial de Análisis Causa Raíz — 5 Porqués ({len(rcas_saved)})", expanded=False):
                    for rca in rcas_saved:
                        col_r1, col_r2 = st.columns([4.2, 0.9], vertical_alignment="center")
                        st_r = "✅ Cerrado" if rca["estado"] == "Cerrado" else "🟡 Abierto"
                        col_r1.markdown(
                            f"**{rca['fecha']} • {rca['equipo']}** ({rca['area']}) — _{st_r}_  \n"
                            f"🎯 **Causa Raíz:** {rca['causa_raiz']} | 🛠️ **Acción:** {rca['accion_correctiva'] or '-'}"
                        )
                        if is_admin:
                            next_st_r = "Cerrado" if rca["estado"] != "Cerrado" else "Abierto"
                            if col_r2.button("Cerrar" if next_st_r == "Cerrado" else "Reabrir", key=f"tog_rca_{rca['id']}", use_container_width=True):
                                db.update_rca_estado(rca["id"], next_st_r)
                                st.rerun()

    # ==========================================================
    # PESTAÑA 4: PLAN DE MANTENIMIENTO (AUTOMATIZADO ANUAL + REPROGRAMACIÓN)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[3]:
        matriz = db.get_matriz_solicitudes()
        anios_base = db.get_anios_disponibles(matriz)

        # Permitir enfocar el año recién importado si existe
        anio_sugerido = st.session_state.pop("plan_anio_focus", None)
        if anio_sugerido and anio_sugerido in anios_base:
            st.session_state["plan_anio"] = anio_sugerido
        elif "plan_anio" not in st.session_state or st.session_state["plan_anio"] not in anios_base:
            cur_y = str(datetime.now().year)
            st.session_state["plan_anio"] = cur_y if cur_y in anios_base else anios_base[-1]

        p1, p2 = st.columns(2, vertical_alignment="bottom")
        anio_plan = p1.selectbox("Año del Plan", anios_base, key="plan_anio")
        mes_plan = p2.selectbox(
            "Mes del Plan",
            logic.NOMBRES_MESES,
            index=datetime.now().month - 1,
            key="plan_mes"
        )

        # Garantizar filas de matriz para el año seleccionado
        if anio_plan not in matriz:
            db.ensure_anio_en_matriz(anio_plan)
            matriz = db.get_matriz_solicitudes()

        if st.session_state.get("plan_feedback_msg"):
            st.success(st.session_state.pop("plan_feedback_msg"))
        ver_pm_exp = bool(w_perm.get("pm_exportar", True) and allow_export_global)
        last_chk_id = st.session_state.get("last_checklist_exec_id")
        if last_chk_id and ver_pm_exp:
            chks_last = [x for x in db.get_checklist_ejecuciones(limite=10) if x["id"] == last_chk_id]
            if chks_last:
                c_dl1, c_dl2 = st.columns([2.2, 0.8], vertical_alignment="center")
                c_dl1.download_button(
                    f"📄 Descargar Comprobante PDF de Checklist — {chks_last[0]['equipo']}",
                    data=charts.build_pdf_comprobante_checklist(chks_last[0]),
                    file_name=f"Comprobante_PM_{chks_last[0].get('codigo_equipo') or chks_last[0]['id']}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                    key=f"dl_last_chk_pdf_{last_chk_id}"
                )
                if c_dl2.button("Ocultar aviso", use_container_width=True, key="btn_hide_last_chk"):
                    st.session_state["last_checklist_exec_id"] = None
                    st.rerun()
        if st.session_state.get("plan_error_msg"):
            st.error(st.session_state.pop("plan_error_msg"))

        items_anio_all = db.get_plan_items(anio_plan)
        items_mes_plan = [it for it in items_anio_all if it["mes"] == mes_plan]
        bloqueos_prod_mes = db.get_produccion_bloqueos(anio_plan, mes_plan)

        # Barra de acceso rápido a ejemplos de formatos de Producción (visible para Producción, Mantenimiento y Admin)
        if w_perm.get("pm_autoprogramador", True):
            bar_ej1, bar_ej2 = st.columns([2.4, 1.35], vertical_alignment="center")
            bar_ej1.caption(
                "📘 ¿Producción necesita preparar el cronograma del mes para cruzarlo con Mantenimiento? "
                "Consulta los **2 formatos aceptados** (Lista de Corridas o Matriz Días 1–31) y descarga sus plantillas."
            )
            if bar_ej2.button("📖 Ver Ejemplos de Formatos de Producción", use_container_width=True, key="btn_open_ejemplos_prod"):
                st.session_state["modal_ejemplos_prod_abierto"] = True

            if st.session_state.get("modal_ejemplos_prod_abierto", False):
                modal_ejemplos_produccion(anio_plan, mes_plan, items_mes_plan, allow_export=ver_pm_exp)

        # --- PANEL 1 (ADMIN): IMPORTAR PROGRAMA ANUAL DESDE EXCEL / CSV (FOR-MAN-102) ---
        if is_admin:
            if w_perm.get("pm_carga_anual", True):
             with st.expander("📂 Cargar / Exportar Programa Anual de Mantenimiento (Excel / CSV — FOR-MAN-102)", expanded=(len(items_anio_all) == 0)):
                st.caption(
                    "Adjunta tu cronograma anual con columnas de equipos y meses (ENE–DIC) usando códigos "
                    "**M** (Mensual), **B** (Bimensual), **T** (Trimestral), **S** (Semestral), **A** (Anual), **W** (Semanal) o combinados (ej. `M+A`, `T+A`). "
                    "Al cambiar el mes abajo, el portal cargará automáticamente los equipos programados."
                )

                dl_c1, dl_c2, dl_c3 = st.columns([1.35, 1.35, 1.0])
                if ver_pm_exp:
                    dl_c1.download_button(
                        "📥 Descargar Plantilla Excel (FOR-MAN-102)",
                        data=charts.build_plantilla_pmp_excel(anio_plan),
                        file_name=f"Plantilla_Programa_PM_{anio_plan}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                    dl_c2.download_button(
                        f"📤 Exportar Plan {anio_plan} Actual (.xlsx)",
                        data=charts.build_excel_plan_anual_actual(items_anio_all, anio_plan),
                        file_name=f"Programa_Mantenimiento_{anio_plan}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        disabled=(len(items_anio_all) == 0),
                        use_container_width=True
                    )
                if dl_c3.button(
                    f"🗑️ Vaciar {anio_plan}",
                    disabled=(len(items_anio_all) == 0),
                    use_container_width=True,
                    key="btn_ask_vaciar_plan"
                ):
                    st.session_state["confirm_vaciar_plan_anio"] = anio_plan
                    st.rerun()

                if st.session_state.get("confirm_vaciar_plan_anio") == anio_plan:
                    st.warning(f"⚠️ ¿Seguro que deseas eliminar todas las tareas programadas del año **{anio_plan}** ({len(items_anio_all)} registros)?")
                    vc1, vc2 = st.columns(2)
                    if vc1.button("✅ Sí, vaciar año", type="primary", use_container_width=True, key="btn_yes_vaciar_plan"):
                        db.vaciar_plan_anio(anio_plan)
                        st.session_state["confirm_vaciar_plan_anio"] = None
                        st.session_state["plan_feedback_msg"] = f"🧹 Se vació el programa preventivo del año {anio_plan}."
                        st.rerun()
                    if vc2.button("❌ Cancelar", use_container_width=True, key="btn_no_vaciar_plan"):
                        st.session_state["confirm_vaciar_plan_anio"] = None
                        st.rerun()

                st.divider()
                archivo_pm = st.file_uploader(
                    "Adjuntar archivo del Programa Anual (.xlsx o .csv)",
                    type=["xlsx", "xlsm", "csv"],
                    key="uploader_plan_anual"
                )
                opt_c1, opt_c2 = st.columns(2)
                omitir_fs = opt_c1.checkbox(
                    "Omitir equipos marcados como FUERA DE SERVICIO / FUERA DE USO",
                    value=True,
                    key="chk_omitir_fs"
                )
                reg_maestros = opt_c2.checkbox(
                    "Registrar automáticamente áreas y equipos nuevos en el catálogo maestro",
                    value=True,
                    key="chk_reg_maestros"
                )

                if archivo_pm is not None:
                    res_parse = db.parse_programa_mantenimiento_archivo(
                        archivo_pm.getvalue(),
                        archivo_pm.name,
                        areas_existentes=base_areas,
                        omitir_fuera_servicio=omitir_fs
                    )
                    if not res_parse.get("ok"):
                        st.error(f"❌ {res_parse.get('error', 'No se pudo procesar el archivo.')}")
                    else:
                        parsed_items = res_parse["items"]
                        eq_unicos = res_parse["equipos_unicos"]
                        anio_det = res_parse.get("anio_detectado") or anio_plan

                        st.success(
                            f"✅ Archivo leído correctamente: **{len(eq_unicos)} equipos activos** con "
                            f"**{len(parsed_items)} tareas preventivas** distribuidas en **{len(res_parse['meses_detectados'])} meses** "
                            f"(Omitidos fuera de servicio: {res_parse['omitidos_fuera_servicio']})."
                        )

                        # Vista previa compacta (primeras 20 tareas)
                        df_prev = pd.DataFrame([
                            {
                                "Mes": x["mes"],
                                "Área": x["area"],
                                "Código": x["codigo_equipo"],
                                "Equipo": x["equipo"],
                                "Ubicación": x["sala"],
                                "Tipo PM": x["tipo_pm"],
                                "Observaciones": x["observaciones"],
                            }
                            for x in parsed_items[:25]
                        ])
                        with st.expander(f"👁️ Vista previa de tareas detectadas (mostrando {len(df_prev)} de {len(parsed_items)})", expanded=False):
                            _render_tabla_industrial(df_prev, center_cols=["Mes", "Código", "Tipo PM"], max_height=260)

                        imp_c1, imp_c2, imp_c3 = st.columns([1.0, 1.5, 1.4], vertical_alignment="bottom")
                        anios_imp = sorted(list(set(anios_base + [anio_det])))
                        anio_destino = imp_c1.selectbox(
                            "Año destino de carga",
                            anios_imp,
                            index=anios_imp.index(anio_det),
                            key="imp_anio_dest"
                        )
                        modo_imp = imp_c2.radio(
                            "Modo de importación",
                            ["Reemplazar plan del año", "Combinar con lo existente"],
                            horizontal=True,
                            key="imp_modo_carga"
                        )
                        if imp_c3.button("✅ Importar y Programar Todo el Año", type="primary", use_container_width=True, key="btn_confirm_import_pm"):
                            stats = db.importar_plan_anual_items(
                                anio_destino,
                                parsed_items,
                                equipos_unicos=eq_unicos,
                                reemplazar_anio=(modo_imp == "Reemplazar plan del año"),
                                registrar_maestros=reg_maestros
                            )
                            st.session_state["plan_anio_focus"] = anio_destino
                            st.session_state["plan_feedback_msg"] = (
                                f"🎉 Programa {anio_destino} importado: **{stats['insertados']} tareas preventivas** programadas automáticamente"
                                + (f" | +{stats['areas_nuevas']} áreas y +{stats['equipos_nuevos']} equipos agregados al catálogo." if reg_maestros and (stats["areas_nuevas"] or stats["equipos_nuevos"]) else ".")
                            )
                            st.rerun()

            if w_perm.get('pm_autoprogramador', True):
                # --- PANEL 2 (ADMIN): AUTOPROGRAMADOR INTELIGENTE (CRUCE CON PRODUCCIÓN) ---
                n_ag_lv_cur = sum(1 for it in items_mes_plan if (it.get("fecha_programada") or "").strip() and not int(it.get("es_fin_de_semana") or 0))
                n_ag_fds_cur = sum(1 for it in items_mes_plan if (it.get("fecha_programada") or "").strip() and int(it.get("es_fin_de_semana") or 0) == 1)
                n_sin_hueco_cur = sum(1 for it in items_mes_plan if (it.get("estado_agenda") or "") == "Sin disponibilidad")
                prop_actual = st.session_state.get("plan_propuesta_agenda")
                hay_prop_mes = bool(prop_actual and prop_actual.get("anio") == str(anio_plan) and prop_actual.get("mes") == mes_plan)

                with st.expander(
                    f"🤖 Autoprogramar Fechas y Horarios de {mes_plan} {anio_plan} (Cruce con Producción • {n_ag_lv_cur + n_ag_fds_cur}/{len(items_mes_plan)} agendados)",
                    expanded=hay_prop_mes
                ):
                    st.caption(
                        f"Sube el cronograma de **Producción** de **{mes_plan} {anio_plan}** (en **Formato 1: Lista de Corridas** o **Formato 2: Matriz Días 1–31**). "
                        "El sistema cruzará ambos archivos, respetará tus **5 técnicos simultáneos** y asignará fechas y horas exactas "
                        "(**L–V 08:00–17:00** prioritario y **Sáb/Dom 08:00–17:00** cuando un equipo esté ocupado toda la semana)."
                    )

                    # Botones de plantillas y guía visual
                    ap_b1, ap_b2, ap_b3, ap_b4 = st.columns([1.1, 1.15, 1.15, 0.9])
                    if ap_b1.button("📖 Ver Ejemplos", use_container_width=True, key="btn_ejemplos_inside_sched"):
                        st.session_state["modal_ejemplos_prod_abierto"] = True
                        st.rerun()
                    if ver_pm_exp:
                        ap_b2.download_button(
                            "📥 Plantilla 1 (Lista)",
                            data=charts.build_plantilla_produccion_lista_excel(anio_plan, mes_plan, equipos_muestra=items_mes_plan),
                            file_name=f"Plantilla_Produccion_Lista_{mes_plan}_{anio_plan}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True,
                            key="dl_prod_tpl1_panel"
                        )
                        ap_b3.download_button(
                            "📥 Plantilla 2 (Matriz 1–31)",
                            data=charts.build_plantilla_produccion_matriz_excel(anio_plan, mes_plan, equipos_muestra=items_mes_plan),
                            file_name=f"Plantilla_Produccion_Matriz_{mes_plan}_{anio_plan}.xlsx",
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            use_container_width=True,
                            key="dl_prod_tpl2_panel"
                        )
                    if ap_b4.button(
                        "🗑️ Limpiar Fechas",
                        disabled=(n_ag_lv_cur + n_ag_fds_cur + n_sin_hueco_cur + len(bloqueos_prod_mes) == 0),
                        use_container_width=True,
                        key="btn_limpiar_agenda_mes"
                    ):
                        db.limpiar_agenda_mes(anio_plan, mes_plan, limpiar_produccion=True)
                        st.session_state.pop("plan_propuesta_agenda", None)
                        st.session_state["plan_feedback_msg"] = f"🧹 Se limpiaron las fechas asignadas y bloqueos de Producción de {mes_plan} {anio_plan}."
                        st.rerun()

                    st.divider()

                    # Cargador de archivo de Producción
                    archivo_prod = st.file_uploader(
                        f"Adjuntar cronograma de actividades de Producción para {mes_plan} {anio_plan} (.xlsx o .csv — opcional si ya está cargado)",
                        type=["xlsx", "xlsm", "csv"],
                        key=f"uploader_prod_{anio_plan}_{mes_plan}"
                    )

                    bloqueos_usar = bloqueos_prod_mes
                    prod_parse_ok = True
                    if archivo_prod is not None:
                        res_prod = db.parse_programa_produccion_archivo(
                            archivo_prod.getvalue(),
                            archivo_prod.name,
                            anio_ref=anio_plan,
                            mes_ref=mes_plan
                        )
                        if not res_prod.get("ok"):
                            prod_parse_ok = False
                            st.error(f"❌ {res_prod.get('error')}")
                        else:
                            bloqueos_usar = res_prod["bloqueos"]
                            st.success(
                                f"✅ Archivo de Producción leído (**{res_prod['formato_detectado']}**): "
                                f"**{len(bloqueos_usar)} ventanas ocupadas** en **{res_prod['dias_con_actividad']} días** "
                                f"para **{res_prod['equipos_en_prod']} equipos/salas**."
                                + (f" *(Omitidas {res_prod['filas_fuera_de_mes']} filas de otros meses).* " if res_prod.get("filas_fuera_de_mes") else "")
                            )
                            if bloqueos_usar:
                                df_bprev = pd.DataFrame([
                                    {
                                        "Fecha": db.formatear_fecha_corta_es(b["fecha"]),
                                        "Horario Ocupado": f"{b['hora_inicio']}–{b['hora_fin']}",
                                        "Área": b.get("area", ""),
                                        "Sala": b.get("sala", ""),
                                        "Código": b.get("codigo_equipo", ""),
                                        "Equipo": b.get("equipo", ""),
                                        "Actividad / Lote": b.get("actividad", ""),
                                    }
                                    for b in bloqueos_usar[:20]
                                ])
                                with st.expander(f"👁️ Vista previa de bloqueos de Producción (mostrando {len(df_bprev)} de {len(bloqueos_usar)})", expanded=False):
                                    _render_tabla_industrial(df_bprev, center_cols=["Fecha", "Horario Ocupado", "Código"], max_height=220)
                    elif bloqueos_prod_mes:
                        st.info(f"📌 Hay **{len(bloqueos_prod_mes)} ventanas ocupadas de Producción** guardadas previamente para **{mes_plan} {anio_plan}**. Puedes reutilizarlas o subir un archivo actualizado arriba.")
                    else:
                        st.caption("ℹ️ Sin archivo de Producción cargado aún: si generas la agenda ahora, el sistema asumirá planta disponible y balanceará la carga entre tus 5 técnicos.")

                    # Parámetros del motor de asignación
                    sp1, sp2, sp3 = st.columns([0.95, 1.25, 1.25], vertical_alignment="center")
                    num_tecs_cfg = sp1.number_input(
                        "👷 Técnicos simultáneos",
                        min_value=1, max_value=20, value=db.DEFAULT_TECNICOS_SIMULTANEOS, step=1,
                        key="sched_num_tecs"
                    )
                    perm_fds_cfg = sp2.checkbox(
                        "📅 Habilitar Sáb/Dom (08:00–17:00) si no hay hueco L–V",
                        value=True,
                        key="sched_perm_fds"
                    )
                    resp_alm_cfg = sp3.checkbox(
                        "🍽️ Respetar almuerzo (12:00–13:00)",
                        value=True,
                        key="sched_resp_alm"
                    )

                    sp4, sp5, sp6 = st.columns(3)
                    bloq_sala_cfg = sp4.checkbox(
                        "🚪 Bloquear sala completa al coincidir sala",
                        value=False,
                        help="Útil en áreas estériles/limpias donde no puede entrar mantenimiento si la sala está en corrida.",
                        key="sched_bloq_sala"
                    )
                    solo_sin_f_cfg = sp5.checkbox(
                        "🔒 Mantener fechas ya asignadas",
                        value=False,
                        help="Solo asigna fecha a los equipos pendientes que aún no tienen horario.",
                        key="sched_solo_sin_f"
                    )
                    prio_fds_cfg = sp6.checkbox(
                        "⚙️ Priorizar Sáb/Dom para Anual/Semestral y Servicios",
                        value=False,
                        help="Intenta ubicar primero en fin de semana los PMs largos (S/A) y equipos de Servicios Industriales.",
                        key="sched_prio_fds"
                    )

                    with st.expander("⏱️ Duración estimada por tipo de mantenimiento (horas)", expanded=False):
                        dc1, dc2, dc3, dc4, dc5, dc6 = st.columns(6)
                        dur_w = dc1.number_input("Semanal (W)", min_value=0.5, max_value=8.0, value=1.0, step=0.5, key="dur_pm_W")
                        dur_m = dc2.number_input("Mensual (M)", min_value=0.5, max_value=8.0, value=2.0, step=0.5, key="dur_pm_M")
                        dur_b = dc3.number_input("Bimensual (B)", min_value=0.5, max_value=8.0, value=3.0, step=0.5, key="dur_pm_B")
                        dur_t = dc4.number_input("Trimestral (T)", min_value=0.5, max_value=8.0, value=4.0, step=0.5, key="dur_pm_T")
                        dur_s = dc5.number_input("Semestral (S)", min_value=1.0, max_value=8.0, value=6.0, step=0.5, key="dur_pm_S")
                        dur_a = dc6.number_input("Anual (A)", min_value=1.0, max_value=8.0, value=8.0, step=0.5, key="dur_pm_A")
                    duraciones_cfg = {"W": dur_w, "M": dur_m, "B": dur_b, "T": dur_t, "S": dur_s, "A": dur_a, "P": dur_m}
                    tecs_reales_act = db.get_tecnicos_planta(solo_activos=True)
                    usar_tecs_reales_cfg = st.checkbox(
                        f"👷 Asignar por Técnicos Reales, Especialidad y Vacaciones ({len(tecs_reales_act)} activos en ➕ Activo/Área → 👷 Técnicos)",
                        value=bool(tecs_reales_act),
                        disabled=(len(tecs_reales_act) == 0),
                        key="sched_usar_tecs_reales"
                    )

                    if st.button(
                        f"⚡ Generar Propuesta de Agenda para {mes_plan} {anio_plan} ({len(items_mes_plan)} equipos)",
                        type="primary",
                        disabled=(len(items_mes_plan) == 0 or not prod_parse_ok),
                        use_container_width=True,
                        key="btn_generar_propuesta_agenda"
                    ):
                        prop = db.generar_propuesta_agenda_mes_inteligente(
                            anio=anio_plan,
                            mes=mes_plan,
                            bloqueos_prod=bloqueos_usar,
                            num_tecnicos=int(num_tecs_cfg),
                            permitir_fines_semana=bool(perm_fds_cfg),
                            respetar_almuerzo=bool(resp_alm_cfg),
                            bloquear_por_sala=bool(bloq_sala_cfg),
                            duraciones_pm=duraciones_cfg,
                            solo_sin_fecha=bool(solo_sin_f_cfg),
                            priorizar_fds_mayores=bool(prio_fds_cfg),
                            usar_tecnicos_reales=bool(usar_tecs_reales_cfg),
                        )
                        if not prop.get("ok"):
                            st.error(prop.get("error", "No se pudo generar la propuesta."))
                        else:
                            st.session_state["plan_propuesta_agenda"] = prop
                            st.rerun()

                    # Mostrar vista previa y confirmación si hay propuesta generada para este mes
                    prop_actual = st.session_state.get("plan_propuesta_agenda")
                    if prop_actual and prop_actual.get("anio") == str(anio_plan) and prop_actual.get("mes") == mes_plan:
                        st.divider()
                        st_p = prop_actual["stats"]
                        st.markdown(f"**📋 Vista Previa de Agenda Propuesta — {mes_plan} {anio_plan}** *(sin guardar todavía)*")
                        pm1, pm2, pm3, pm4 = st.columns(4)
                        pm1.metric("Laboral (L–V)", st_p["agendados_lv"], "08:00–17:00")
                        pm2.metric("Fin de Semana", st_p["agendados_fds"], "Sáb/Dom 08:00–17:00")
                        pm3.metric("Sin Hueco", st_p["sin_disponibilidad"], "Negociar con Prod." if st_p["sin_disponibilidad"] > 0 else "Sin conflictos")
                        pm4.metric("Máx. PMs / Día", st_p["max_pms_en_un_dia"], f"{st_p['dias_usados']} días usados")

                        df_prop = pd.DataFrame([
                            {
                                "Fecha": db.formatear_fecha_corta_es(a["fecha_programada"]) if a["fecha_programada"] else "⚠️ Sin hueco",
                                "Horario": f"{a['hora_inicio']}–{a['hora_fin']}" if a["hora_inicio"] else "-",
                                "Técnico": a["tecnico_slot"] or "-",
                                "Jornada": "🟠 Fin de semana" if a["es_fin_de_semana"] else ("🔵 L–V" if a["fecha_programada"] else "🔴 Conflicto"),
                                "Área": a["item"]["area"],
                                "Código": a["item"].get("codigo_equipo", ""),
                                "Equipo": a["item"]["equipo"],
                                "Tipo PM": a["item"]["tipo_pm"],
                                "Nota": a["nota_agenda"],
                            }
                            for a in prop_actual["asignaciones"]
                        ])
                        _render_tabla_industrial(
                            df_prop,
                            center_cols=["Fecha", "Horario", "Técnico", "Jornada", "Código", "Tipo PM"],
                            max_height=310
                        )

                        cf_a1, cf_a2 = st.columns([2.0, 1.0])
                        if cf_a1.button("✅ Confirmar y Guardar Agenda del Mes", type="primary", use_container_width=True, key="btn_confirmar_agenda_mes"):
                            n_upd = db.guardar_agenda_y_produccion(
                                anio_plan,
                                mes_plan,
                                prop_actual["bloqueos_prod"],
                                prop_actual["asignaciones"]
                            )
                            st.session_state.pop("plan_propuesta_agenda", None)
                            st.session_state["plan_feedback_msg"] = (
                                f"🎉 Agenda de **{mes_plan} {anio_plan}** guardada para **{n_upd} equipos** "
                                f"({st_p['agendados_lv']} en L–V • {st_p['agendados_fds']} en fin de semana"
                                + (f" • {st_p['sin_disponibilidad']} sin hueco disponible)." if st_p["sin_disponibilidad"] else ").")
                            )
                            st.rerun()
                        if cf_a2.button("❌ Descartar Propuesta", use_container_width=True, key="btn_descartar_propuesta"):
                            st.session_state.pop("plan_propuesta_agenda", None)
                            st.rerun()

            # --- PANEL 3 (ADMIN): AGREGAR O REPROGRAMAR EQUIPO MANUALMENTE EN ESTE MES ---
            if w_perm.get("pm_agregar_manual", True):
             with st.expander(f"➕ Agregar / Reprogramar Equipo Manualmente en {mes_plan} {anio_plan}", expanded=False):
                st.caption(
                    f"Usa esta opción si un equipo no estaba previsto en el archivo para **{mes_plan}** "
                    "(por ejemplo, si quedó pendiente el mes pasado y deseas añadirlo aquí para no dejarlo sin mantenimiento)."
                )
                ma1, ma2, ma3 = st.columns([1.2, 1.6, 1.2])
                add_area = ma1.selectbox("Área *", base_areas, key="pm_add_area")
                eqs_cat = cfg["equiposPorArea"].get(add_area, [])
                opciones_cat = [
                    f"{e['nombre']} ({e['codigo']})" if e.get("codigo") else e["nombre"]
                    for e in eqs_cat
                ] + ["✍️ Otro equipo (escribir manualmente)"]
                sel_eq_add = ma2.selectbox("Equipo *", opciones_cat, key="pm_add_eq_sel")

                tipo_labels_opt = [lbl for lbl, _ in db.OPCIONES_TIPO_PM]
                tipo_map_cod = {lbl: cod for lbl, cod in db.OPCIONES_TIPO_PM}
                sel_tipo_add = ma3.selectbox("Tipo de Mantenimiento *", tipo_labels_opt, key="pm_add_tipo")

                ma4, ma5, ma6 = st.columns([1.5, 1.2, 1.3])
                if sel_eq_add == "✍️ Otro equipo (escribir manualmente)":
                    eq_manual_nom = ma4.text_input("Nombre del Equipo *", placeholder="Ej. Envasadora Línea 2", key="pm_add_nom_man")
                    eq_manual_cod = ma5.text_input("Código (opcional)", placeholder="Ej. EQU-PRO-099", key="pm_add_cod_man")
                    eq_sala_auto = ""
                else:
                    eq_obj_sel = next(
                        (e for e in eqs_cat if (f"{e['nombre']} ({e['codigo']})" if e.get("codigo") else e["nombre"]) == sel_eq_add),
                        {}
                    )
                    eq_manual_nom = eq_obj_sel.get("nombre", sel_eq_add)
                    eq_manual_cod = eq_obj_sel.get("codigo", "")
                    eq_sala_auto = eq_obj_sel.get("sala", "")
                    ma4.text_input("Ubicación / Sala", value=eq_sala_auto or "General", disabled=True, key="pm_add_sala_ro")
                    ma5.text_input("Código Equipo", value=eq_manual_cod or "N/A", disabled=True, key="pm_add_cod_ro")

                origen_add = ma6.selectbox(
                    "Motivo / Origen",
                    ["Reprogramado", "Manual"],
                    format_func=lambda x: "🔄 Reprogramado (de mes anterior)" if x == "Reprogramado" else "✍️ Adicional / Manual",
                    key="pm_add_origen"
                )
                obs_add = st.text_input(
                    "Observación / Nota (opcional)",
                    placeholder=f"Ej. No se pudo intervenir en mes anterior por corrida de producción",
                    key="pm_add_obs"
                )

                if st.button(f"➕ Agregar Equipo a {mes_plan} {anio_plan}", type="primary", use_container_width=True, key="btn_add_pm_item"):
                    if not eq_manual_nom.strip():
                        st.error("Ingresa o selecciona el nombre del equipo.")
                    else:
                        db.add_plan_item(
                            anio=anio_plan,
                            mes=mes_plan,
                            area=add_area,
                            equipo=eq_manual_nom.strip(),
                            tipo_pm=sel_tipo_add,
                            codigo_frec=tipo_map_cod.get(sel_tipo_add, "M"),
                            codigo_equipo=eq_manual_cod.strip(),
                            sala=eq_sala_auto,
                            origen=origen_add,
                            estado="Pendiente",
                            observaciones=obs_add.strip()
                        )
                        st.session_state["plan_feedback_msg"] = f"✅ **{eq_manual_nom.strip()}** ({sel_tipo_add}) agregado a **{mes_plan} {anio_plan}**."
                        st.rerun()

        # --- RESUMEN DEL MES Y FILTROS RÁPIDOS ---
        items_mes_mat = matriz.get(anio_plan, {}).get(mes_plan, [])
        tot_pp = len(items_mes_plan)
        tot_pr = sum(x.get("prevRealizados", 0) for x in items_mes_mat)
        tot_cr = sum(x.get("corrRealizados", 0) for x in items_mes_mat)
        pct_mes = round((tot_pr / tot_pp) * 100, 1) if tot_pp > 0 else 0.0

        if w_perm.get('pm_resumen', True):
            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Prev. Programados", tot_pp, f"{mes_plan} {anio_plan}")
            r2.metric("Preventivos Realizados", tot_pr, f"{mes_plan} {anio_plan}")
            r3.metric("Correctivos Realizados", tot_cr, f"{mes_plan} {anio_plan}")
            r4.metric("Cumplimiento del Mes", f"{pct_mes}%", "PMP Mensual")

            # Bloque 3 y 4: Estado del Plan (Sin vencer vs Vencido) + Próximos 7 Días
            if w_perm.get("pm_salud_vencimiento", True):
                _render_bloque_salud_plan_vencimiento(items_mes_plan, f"{mes_plan} {anio_plan}")
            if w_perm.get("pm_prox_7d", True):
                _render_bloque_proximos_7_dias()

            # Resumen visual por tipo de frecuencia en el mes
            cnt_frec = {"M": 0, "B": 0, "T": 0, "S": 0, "A": 0, "W": 0}
            cnt_reprog = 0
            for it in items_mes_plan:
                if it.get("origen") == "Reprogramado":
                    cnt_reprog += 1
                for part in str(it.get("codigo_frec", "")).split("+"):
                    p_c = part.strip().upper()
                    if p_c in cnt_frec:
                        cnt_frec[p_c] += 1

            if items_mes_plan:
                resumen_badges = []
                for cod_k, (bg, bd, fg, lbl) in [
                    ("M", ("#e0f2fe", "#7dd3fc", "#0369a1", "Mensual")),
                    ("B", ("#faf5ff", "#e9d5ff", "#7e22ce", "Bimensual")),
                    ("T", ("#fff7ed", "#fed7aa", "#c2410c", "Trimestral")),
                    ("S", ("#ecfdf5", "#a7f3d0", "#047857", "Semestral")),
                    ("A", ("#fef2f2", "#fecaca", "#b91c1c", "Anual")),
                    ("W", ("#ecfeff", "#a5f3fc", "#0e7490", "Semanal")),
                ]:
                    if cnt_frec[cod_k] > 0:
                        resumen_badges.append(
                            f'<span style="background:{bg}; border:1px solid {bd}; color:{fg}; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700;">'
                            f'{lbl}: {cnt_frec[cod_k]}</span>'
                        )
                if cnt_reprog > 0:
                    resumen_badges.append(
                        f'<span style="background:#fffbeb; border:1px solid #fde68a; color:#b45309; padding:3px 10px; border-radius:999px; font-size:12px; font-weight:700;">'
                        f'🔄 Reprogramados: {cnt_reprog}</span>'
                    )
                if resumen_badges:
                    st.markdown(
                        '<div style="display:flex; flex-wrap:wrap; align-items:center; gap:8px; margin:8px 0 6px 0;">'
                        '<span style="font-size:12.5px; font-weight:700; color:#475569;">Distribución del mes:</span>'
                        + "".join(resumen_badges) + '</div>',
                        unsafe_allow_html=True
                    )

        # --- AGENDA FECHADA VISUAL DEL MES (VISIBLE PARA TODOS LOS USUARIOS) ---
        items_con_fecha = [it for it in items_mes_plan if (it.get("fecha_programada") or "").strip()]
        items_conflicto = [it for it in items_mes_plan if (it.get("estado_agenda") or "") == "Sin disponibilidad"]
        if w_perm.get("pm_agenda_visual", True) and (items_con_fecha or items_conflicto):
            n_fds_vis = sum(1 for it in items_con_fecha if int(it.get("es_fin_de_semana") or 0) == 1)
            n_lv_vis = len(items_con_fecha) - n_fds_vis
            exp_ag_lbl = (
                f"📅 Agenda Fechada de {mes_plan} {anio_plan} — "
                f"{len(items_con_fecha)}/{tot_pp} agendados ({n_lv_vis} L–V • {n_fds_vis} Sáb/Dom"
                + (f" • {len(items_conflicto)} sin hueco)" if items_conflicto else ")")
            )
            with st.expander(exp_ag_lbl, expanded=True):
                ag_f1, ag_f2, ag_f3 = st.columns([1.2, 1.1, 1.3], vertical_alignment="bottom")
                filtro_jor = ag_f1.selectbox(
                    "Filtrar Jornada",
                    ["Todas", "Laboral (L–V)", "Fin de semana (Sáb/Dom)", "Sin disponibilidad"],
                    key="ag_filtro_jornada"
                )
                tecs_disp = sorted(list({(it.get("tecnico_slot") or "").strip() for it in items_con_fecha if (it.get("tecnico_slot") or "").strip()}))
                filtro_tec = ag_f2.selectbox(
                    "Filtrar Técnico",
                    ["Todos"] + tecs_disp,
                    key="ag_filtro_tec"
                )
                if ver_pm_exp:
                    ag_f3.download_button(
                        f"📤 Exportar Agenda {mes_plan} {anio_plan} (.xlsx)",
                        data=charts.build_excel_agenda_mensual(items_mes_plan, anio_plan, mes_plan),
                        file_name=f"Agenda_Mantenimiento_{mes_plan}_{anio_plan}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        key="dl_agenda_fechada_mes"
                    )

                items_ag_vis = []
                for it in items_mes_plan:
                    f_it = (it.get("fecha_programada") or "").strip()
                    est_ag_it = it.get("estado_agenda") or ""
                    if not f_it and est_ag_it != "Sin disponibilidad":
                        continue
                    es_fds_it = int(it.get("es_fin_de_semana") or 0) == 1
                    if filtro_jor == "Laboral (L–V)" and (not f_it or es_fds_it):
                        continue
                    elif filtro_jor == "Fin de semana (Sáb/Dom)" and (not f_it or not es_fds_it):
                        continue
                    elif filtro_jor == "Sin disponibilidad" and est_ag_it != "Sin disponibilidad":
                        continue
                    if filtro_tec != "Todos" and (it.get("tecnico_slot") or "").strip() != filtro_tec:
                        continue
                    items_ag_vis.append(it)

                fig_gantt = charts.plot_agenda_mensual_gantt(items_ag_vis, anio_plan, mes_plan)
                if fig_gantt is not None:
                    st.plotly_chart(fig_gantt, use_container_width=True)

                if items_ag_vis:
                    items_ag_ord = sorted(
                        items_ag_vis,
                        key=lambda x: (
                            0 if (x.get("fecha_programada") or "").strip() else 1,
                            x.get("fecha_programada") or "9999-99-99",
                            x.get("hora_inicio") or "99:99",
                            x.get("tecnico_slot") or "ZZ",
                        )
                    )
                    df_ag = pd.DataFrame([
                        {
                            "Fecha": db.formatear_fecha_corta_es(it["fecha_programada"]) if (it.get("fecha_programada") or "").strip() else "⚠️ Sin hueco",
                            "Horario": f"{it.get('hora_inicio')}–{it.get('hora_fin')}" if (it.get("hora_inicio") or "").strip() else "-",
                            "Técnico": it.get("tecnico_slot") or "-",
                            "Jornada": "🟠 Fin de semana" if int(it.get("es_fin_de_semana") or 0) == 1 else ("🔵 L–V" if (it.get("fecha_programada") or "").strip() else "🔴 Sin hueco"),
                            "Área": it.get("area", ""),
                            "Sala": it.get("sala", "") or "General",
                            "Código": it.get("codigo_equipo", ""),
                            "Equipo": it.get("equipo", ""),
                            "Tipo PM": it.get("tipo_pm", ""),
                            "Estado": "✅ Ejecutado" if it.get("estado") == "Ejecutado" else "⏳ Pendiente",
                            "Nota": it.get("nota_agenda", ""),
                        }
                        for it in items_ag_ord
                    ])
                    _render_tabla_industrial(
                        df_ag,
                        center_cols=["Fecha", "Horario", "Técnico", "Jornada", "Código", "Tipo PM", "Estado"],
                        max_height=340
                    )
                else:
                    st.info("No hay actividades que coincidan con el filtro de agenda seleccionado.")

                # --- REUBICACIÓN RÁPIDA POR URGENCIA DE PRODUCCIÓN (FECHAS DISPONIBLES DEL SISTEMA) ---
                if is_admin:
                    items_pend_mov = [it for it in items_mes_plan if it.get("estado") != "Ejecutado"]
                    if items_pend_mov:
                        st.divider()
                        st.markdown("#### 🔄 Mover Equipo a Otra Fecha Disponible (Urgencia de Producción / Pedido de Cliente)")
                        st.caption(
                            "Si Producción autorizó una fecha pero luego necesita el equipo por una solicitud importante del cliente, "
                            "selecciona el equipo para elegir otra fecha y horario realmente libre (sin chocar con Producción ni saturar a los técnicos)."
                        )

                        def _fmt_item_mov(it_m):
                            cod_s = f"[{it_m['codigo_equipo']}] " if it_m.get("codigo_equipo") else ""
                            f_m = (it_m.get("fecha_programada") or "").strip()
                            if f_m:
                                h_m = f" • {it_m.get('hora_inicio', '')}–{it_m.get('hora_fin', '')}" if it_m.get("hora_inicio") else ""
                                f_tag = f"Actual: {db.formatear_fecha_corta_es(f_m)}{h_m}"
                            else:
                                f_tag = "Actual: Sin fecha"
                            return f"{cod_s}{it_m['equipo']} ({it_m['area']}) — {f_tag}"

                        items_pend_ord = sorted(
                            items_pend_mov,
                            key=lambda x: (
                                0 if (x.get("fecha_programada") or "").strip() else 1,
                                x.get("fecha_programada") or "9999-99-99",
                                x.get("area") or "",
                                x.get("equipo") or "",
                            )
                        )
                        mapa_mov = {_fmt_item_mov(x): x for x in items_pend_ord}
                        sel_mov_lbl = st.selectbox(
                            "Equipo que Producción necesita liberar",
                            list(mapa_mov.keys()),
                            key=f"ag_mov_eq_sel_{anio_plan}_{mes_plan}"
                        )
                        it_mov = mapa_mov[sel_mov_lbl]
                        f_mov_act = (it_mov.get("fecha_programada") or "").strip()

                        mv_o1, mv_o2, mv_o3 = st.columns(3)
                        excluir_act_mv = mv_o1.checkbox(
                            "Excluir fecha actual (equipo requerido ese día)",
                            value=bool(f_mov_act),
                            disabled=not bool(f_mov_act),
                            key=f"ag_mov_excl_{it_mov['id']}"
                        )
                        inc_fds_mv = mv_o2.checkbox(
                            "Incluir fines de semana (Sáb/Dom)",
                            value=bool(st.session_state.get("sched_perm_fds", True)),
                            key=f"ag_mov_fds_{it_mov['id']}"
                        )
                        bloq_sala_mv = mv_o3.checkbox(
                            "Respetar bloqueo por sala completa",
                            value=bool(st.session_state.get("sched_bloq_sala", False)),
                            key=f"ag_mov_sala_{it_mov['id']}"
                        )

                        n_tecs_ref = int(st.session_state.get("sched_num_tecs", db.DEFAULT_TECNICOS_SIMULTANEOS))
                        resp_alm_ref = bool(st.session_state.get("sched_resp_alm", True))

                        res_slots_ag = db.get_slots_disponibles_plan_item(
                            item_id=it_mov["id"],
                            num_tecnicos=n_tecs_ref,
                            permitir_fines_semana=inc_fds_mv,
                            respetar_almuerzo=resp_alm_ref,
                            bloquear_por_sala=bloq_sala_mv,
                            excluir_fecha_actual=excluir_act_mv,
                        )
                        slots_ag = res_slots_ag.get("slots", [])

                        if not slots_ag:
                            st.warning(
                                "⚠️ No se encontraron fechas disponibles dentro de este mes con las reglas actuales. "
                                "Prueba activando fines de semana, ajusta manualmente desde **📅 Fecha → 🛠️ Ajuste Manual**, "
                                "o usa **⏭️ Reprogramar** para pasarlo al mes siguiente."
                            )
                        else:
                            st.caption(
                                f"✅ **{res_slots_ag['total_lv']} opciones en horario laboral (L–V)** y "
                                f"**{res_slots_ag['total_fds']} opciones en fin de semana (Sáb/Dom)** disponibles "
                                f"(duración estimada: **{res_slots_ag['duracion_hrs']} h** • capacidad: **{n_tecs_ref} técnicos**)."
                            )
                            mapa_sl_ag = {s["label"]: s for s in slots_ag}
                            ms1, ms2 = st.columns([2.2, 0.9])
                            sel_sl_lbl_ag = ms1.selectbox(
                                "Nueva fecha y horario disponible (ordenado por menor carga)",
                                list(mapa_sl_ag.keys()),
                                key=f"ag_mov_slot_sel_{it_mov['id']}"
                            )
                            slot_pick_ag = mapa_sl_ag[sel_sl_lbl_ag]
                            tec_pick_ag = ms2.selectbox(
                                "Técnico libre",
                                slot_pick_ag["tecnicos_libres"],
                                index=0,
                                key=f"ag_mov_tec_sel_{it_mov['id']}"
                            )

                            mr1, mr2, mr3 = st.columns([1.6, 1.25, 1.15], vertical_alignment="bottom")
                            motivo_ag = mr1.text_input(
                                "Motivo del cambio (trazabilidad)",
                                value="Solicitud urgente de cliente (Producción)",
                                key=f"ag_mov_motivo_{it_mov['id']}"
                            )
                            bloq_ant_ag = mr2.checkbox(
                                f"📌 Bloquear {db.formatear_fecha_corta_es(f_mov_act)} para Producción" if f_mov_act else "📌 Bloquear fecha anterior",
                                value=bool(f_mov_act),
                                disabled=not bool(f_mov_act),
                                help="Registra la fecha original como ocupada por Producción para evitar que se vuelva a programar allí.",
                                key=f"ag_mov_bloq_{it_mov['id']}"
                            )
                            alcance_bloq_ag = mr3.selectbox(
                                "Alcance bloqueo",
                                ["Todo el día (08:00–17:00)", "Solo franja anterior"],
                                disabled=not (bloq_ant_ag and bool(f_mov_act)),
                                key=f"ag_mov_alc_{it_mov['id']}"
                            )

                            if st.button(
                                f"✅ Mover '{it_mov['equipo']}' a {slot_pick_ag['fecha_corta']} ({slot_pick_ag['hora_inicio']}–{slot_pick_ag['hora_fin']})",
                                type="primary",
                                use_container_width=True,
                                key=f"btn_exec_mov_ag_{it_mov['id']}"
                            ):
                                ok_m, msg_m = db.mover_plan_item_a_slot_disponible(
                                    item_id=it_mov["id"],
                                    nueva_fecha=slot_pick_ag["fecha"],
                                    nueva_hora_ini=slot_pick_ag["hora_inicio"],
                                    nueva_hora_fin=slot_pick_ag["hora_fin"],
                                    nuevo_tecnico_slot=tec_pick_ag,
                                    motivo=motivo_ag,
                                    bloquear_fecha_anterior_prod=bool(bloq_ant_ag and f_mov_act),
                                    bloqueo_dia_completo=(alcance_bloq_ag.startswith("Todo")),
                                )
                                if ok_m:
                                    st.session_state["plan_feedback_msg"] = f"🔄 {msg_m}"
                                    st.rerun()
                                else:
                                    st.error(msg_m)

        # --- SOLICITUDES PENDIENTES DE CAMBIO DE FECHA POR PRODUCCIÓN (APROBACIÓN 1 CLIC) ---
        sols_cambio_pend = db.get_solicitudes_cambio_pm(anio_plan, mes_plan, estado="Pendiente")
        if sols_cambio_pend and is_admin and w_perm.get("pm_solicitudes_cambio", True):
            with st.expander(f"📩 Solicitudes Pendientes de Producción para Mover Fecha ({len(sols_cambio_pend)})", expanded=True):
                for sol_c in sols_cambio_pend:
                    st.markdown(_html_compact(f"""
                    <div style="background:#fffbeb; border:1px solid #fcd34d; border-left:4px solid #d97706; border-radius:10px; padding:10px 13px; margin-bottom:6px;">
                        <div style="font-size:13px; font-weight:800; color:#92400e;">
                            📩 {html.escape(sol_c['equipo'])} ({html.escape(sol_c['area'])}) — Fecha actual: {html.escape(db.formatear_fecha_corta_es(sol_c['fecha_actual']) or 'Sin fecha')} {html.escape(sol_c.get('hora_actual',''))}
                        </div>
                        <div style="font-size:12px; color:#78350f; margin-top:2px;">
                            Solicita: <b>{html.escape(sol_c['solicitante'])}</b> ({html.escape(sol_c.get('departamento',''))}) • Motivo: <i>{html.escape(sol_c['motivo'])}</i>
                        </div>
                    </div>
                    """), unsafe_allow_html=True)
                    sl_res = db.get_slots_disponibles_plan_item(
                        sol_c["plan_item_id"],
                        num_tecnicos=int(st.session_state.get("sched_num_tecs", db.DEFAULT_TECNICOS_SIMULTANEOS)),
                        permitir_fines_semana=True,
                        excluir_fecha_actual=True,
                    )
                    slots_s = sl_res.get("slots", [])
                    sc_1, sc_2, sc_3 = st.columns([2.2, 0.9, 0.7], vertical_alignment="bottom")
                    if slots_s:
                        map_s = {s["label"]: s for s in slots_s}
                        pick_s_lbl = sc_1.selectbox("Nueva fecha libre sugerida", list(map_s.keys()), key=f"sol_pick_sl_{sol_c['id']}")
                        if sc_2.button("✅ Aprobar y Mover", type="primary", use_container_width=True, key=f"sol_ok_{sol_c['id']}"):
                            ok_r, msg_r = db.resolver_solicitud_cambio_pm(sol_c["id"], "Aprobar", user["name"], slot_nuevo=map_s[pick_s_lbl], bloquear_fecha_anterior=True)
                            st.session_state["plan_feedback_msg" if ok_r else "plan_error_msg"] = msg_r
                            st.rerun()
                    else:
                        sc_1.warning("Sin huecos libres este mes; usa Reprogramar al mes siguiente.")
                    if sc_3.button("❌ Rechazar", use_container_width=True, key=f"sol_rej_{sol_c['id']}"):
                        ok_r, msg_r = db.resolver_solicitud_cambio_pm(sol_c["id"], "Rechazar", user["name"])
                        st.session_state["plan_feedback_msg"] = msg_r
                        st.rerun()

        # --- BARRA DE AUTONOMÍA DEL PLAN: GENERAR OTs PREVENTIVAS + KITS PM FALTANTES ---
        if is_admin and items_mes_plan and w_perm.get("pm_auto_ots", True):
            ao1, ao2, ao3 = st.columns([1.3, 1.3, 1.4], vertical_alignment="center")
            if ao1.button("⚡ Generar OTs (Próximos 7 días)", use_container_width=True, key="btn_auto_ot_7d", help="Crea tickets preventivos abiertos para los PMs agendados en los próximos 7 días sin duplicar"):
                res_ot = db.generar_ots_preventivas_desde_agenda(anio_plan, mes_plan, solo_proximos_7_dias=True, creado_por=user["name"])
                st.session_state["plan_feedback_msg"] = f"⚡ Auto-OTs (7 días): **{len(res_ot['creados'])} OT(s) creadas** ({res_ot['omitidos']} ya existían)."
                st.rerun()
            if ao2.button(f"⚡ Generar OTs de Todo {mes_plan}", use_container_width=True, key="btn_auto_ot_mes", help="Crea tickets preventivos abiertos para todos los PMs pendientes del mes sin duplicar"):
                res_ot = db.generar_ots_preventivas_desde_agenda(anio_plan, mes_plan, solo_proximos_7_dias=False, creado_por=user["name"])
                st.session_state["plan_feedback_msg"] = f"⚡ Auto-OTs ({mes_plan}): **{len(res_ot['creados'])} OT(s) creadas** ({res_ot['omitidos']} ya existían)."
                st.rerun()
            kits_falt = db.verificar_kits_pm_proximos(anio_plan, mes_plan)
            if kits_falt:
                ao3.warning(f"📦 **{len(kits_falt)} kit(s)/repuesto(s) PM en stock bajo** (revisa en 📦 Repuestos)")
            else:
                ao3.success("📦 Kits y repuestos PM del mes en orden")

        if w_perm.get("pm_lista_equipos", True):
            st.subheader(f"🗓️ Equipos Programados por Área ({mes_plan} - {anio_plan})")
            if not is_admin:
                st.caption("🔒 Solo el administrador puede cargar el programa anual, agregar, reprogramar o eliminar equipos. Los realizados se actualizan al cerrar tickets preventivos.")

            # Filtros rápidos del mes
            flt1, flt2 = st.columns([1.2, 2.0])
            filtro_tipo_pm = flt1.selectbox(
                "Filtrar por tipo de mantenimiento",
                ["Todos", "Mensual", "Bimensual", "Trimestral", "Semestral", "Anual", "Semanal", "Reprogramados", "Fin de semana", "Sin fecha"],
                key="plan_filtro_tipo"
            )
            filtro_busq_pm_raw = flt2.text_input(
                "Buscar equipo, código o ubicación",
                placeholder="Ej. Caldera, EQU-MAN-030, Tableteadora...",
                key="plan_filtro_busq"
            ).strip()
            filtro_busq_pm = filtro_busq_pm_raw.lower()

            def _cumple_filtro_pm(it):
                if filtro_tipo_pm == "Reprogramados" and it.get("origen") != "Reprogramado":
                    return False
                elif filtro_tipo_pm == "Fin de semana" and int(it.get("es_fin_de_semana") or 0) != 1:
                    return False
                elif filtro_tipo_pm == "Sin fecha" and bool((it.get("fecha_programada") or "").strip()):
                    return False
                elif filtro_tipo_pm not in ("Todos", "Reprogramados", "Fin de semana", "Sin fecha") and filtro_tipo_pm.lower() not in (it.get("tipo_pm") or "").lower():
                    return False
                if filtro_busq_pm:
                    blob = f"{it.get('codigo_equipo','')} {it.get('equipo','')} {it.get('sala','')} {it.get('marca','')} {it.get('observaciones','')} {it.get('fecha_programada','')} {it.get('tecnico_slot','')}".lower()
                    if filtro_busq_pm not in blob:
                        return False
                return True

            # Construir lista completa de áreas a mostrar (catálogo + matriz + items importados)
            areas_orden = list(base_areas)
            for x in items_mes_mat:
                if x["area"] not in areas_orden:
                    areas_orden.append(x["area"])
            for it in items_mes_plan:
                if it["area"] not in areas_orden:
                    areas_orden.append(it["area"])

            hay_filtro_activo = (filtro_tipo_pm != "Todos" or bool(filtro_busq_pm))
            mostradas = 0

            for area_n in areas_orden:
                mat_area = next((x for x in items_mes_mat if x["area"] == area_n), {})
                items_area_all = [it for it in items_mes_plan if it["area"] == area_n]
                items_area_vis = [it for it in items_area_all if _cumple_filtro_pm(it)]

                if hay_filtro_activo and not items_area_vis:
                    continue
                mostradas += 1

                equipos_cat_area = cfg["equiposPorArea"].get(area_n, [])
                max_eq = len(equipos_cat_area)
                n_prog = len(items_area_all)
                n_exec = sum(1 for it in items_area_all if it.get("estado") == "Ejecutado")
                n_pend = max(0, n_prog - n_exec)
                n_real_area = mat_area.get("prevRealizados", n_exec)

                col_a, col_pp, col_pr, col_cr = st.columns([2.6, 0.85, 0.85, 0.85], vertical_alignment="center")
                with col_a:
                    lbl_prog = "programado" if n_prog == 1 else "programados"
                    lbl_exec = "ejecutado" if n_exec == 1 else "ejecutados"
                    lbl_pend = "pendiente" if n_pend == 1 else "pendientes"
                    sub_info = (
                        f"{max_eq} equipos en catálogo • {n_prog} {lbl_prog} ({n_exec} {lbl_exec} • {n_pend} {lbl_pend})"
                        if n_prog > 0 else f"{max_eq} equipos en catálogo"
                    )
                    st.markdown(
                        f"**{area_n}**  \n"
                        f"<span style='font-size:12px;color:#64748b;'>{sub_info}</span>",
                        unsafe_allow_html=True
                    )
                    partes_filtro = []
                    if filtro_tipo_pm != "Todos":
                        partes_filtro.append(filtro_tipo_pm)
                    elif not filtro_busq_pm_raw:
                        partes_filtro.append("Todos")
                    if filtro_busq_pm_raw:
                        partes_filtro.append(f'"{filtro_busq_pm_raw}"')
                    etiqueta_filtro = " • ".join(partes_filtro)
                    exp_lbl = f"📋 Equipos programados en {mes_plan} — Filtro: {etiqueta_filtro} ({len(items_area_vis)} de {n_prog})"
                    with st.expander(exp_lbl, expanded=(hay_filtro_activo and len(items_area_vis) > 0)):
                        if not items_area_vis:
                            st.caption(f"No hay equipos programados para **{area_n}** en **{mes_plan} {anio_plan}**.")
                        else:
                            for idx_it, it in enumerate(items_area_vis):
                                badges_pm = _badge_tipo_pm_html(it.get("tipo_pm"), it.get("codigo_frec"))
                                es_exec = it.get("estado") == "Ejecutado"
                                st_pill = (
                                    '<span style="background:#dcfce7; border:1px solid #86efac; color:#166534; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">✅ Ejecutado</span>'
                                    if es_exec else
                                    '<span style="background:#fef9c3; border:1px solid #fde047; color:#854d0e; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">⏳ Pendiente</span>'
                                )
                                orig = it.get("origen", "Archivo")
                                orig_pill = ""
                                if orig == "Reprogramado":
                                    orig_pill = '<span style="background:#e0f2fe; border:1px solid #7dd3fc; color:#0369a1; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">🔄 Reprogramado</span>'
                                elif orig == "Manual":
                                    orig_pill = '<span style="background:#eef2ff; border:1px solid #c7d2fe; color:#4338ca; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">✍️ Manual</span>'

                                cod_txt = f"<code style='font-size:11.5px; color:#0369a1; background:#f0f9ff; padding:1px 6px; border-radius:5px;'>{html.escape(it['codigo_equipo'])}</code> " if it.get("codigo_equipo") else ""
                                meta_parts = []
                                if it.get("sala"):
                                    meta_parts.append(f"📍 {html.escape(it['sala'])}")
                                if it.get("marca"):
                                    meta_parts.append(f"🏷️ {html.escape(it['marca'])}")
                                if it.get("observaciones"):
                                    meta_parts.append(f"📝 {html.escape(it['observaciones'])}")
                                meta_html = f"<div style='font-size:11.5px; color:#64748b; margin-top:4px;'>{' &nbsp;•&nbsp; '.join(meta_parts)}</div>" if meta_parts else ""

                                f_prog_it = (it.get("fecha_programada") or "").strip()
                                h_ini_it = (it.get("hora_inicio") or "").strip()
                                h_fin_it = (it.get("hora_fin") or "").strip()
                                tec_it = (it.get("tecnico_slot") or "").strip()
                                es_fds_it = int(it.get("es_fin_de_semana") or 0) == 1
                                est_ag_it = (it.get("estado_agenda") or "").strip()

                                if f_prog_it:
                                    f_corta = db.formatear_fecha_corta_es(f_prog_it)
                                    h_txt = f" • {h_ini_it}–{h_fin_it}" if (h_ini_it and h_fin_it) else ""
                                    t_txt = f" • {html.escape(tec_it)}" if tec_it else ""
                                    if es_fds_it:
                                        agenda_pill = f'<span style="background:#fffbeb; border:1px solid #fcd34d; color:#b45309; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">📅 {html.escape(f_corta)}{h_txt} (Fin de semana){t_txt}</span>'
                                    else:
                                        agenda_pill = f'<span style="background:#eff6ff; border:1px solid #93c5fd; color:#1d4ed8; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">📅 {html.escape(f_corta)}{h_txt}{t_txt}</span>'
                                elif est_ag_it == "Sin disponibilidad":
                                    agenda_pill = '<span style="background:#fef2f2; border:1px solid #fca5a5; color:#b91c1c; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">⚠️ Sin hueco disponible</span>'
                                else:
                                    agenda_pill = '<span style="background:#f1f5f9; border:1px solid #cbd5e1; color:#64748b; padding:2px 9px; border-radius:999px; font-size:10.5px; font-weight:600;">🗓️ Sin fecha</span>'

                                borde_estado = "#16a34a" if es_exec else ("#f59e0b" if es_fds_it else "#eab308")
                                card_item_html = _html_compact(f"""
                                <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid {borde_estado};
                                            border-radius:10px; padding:10px 13px; margin-bottom:6px;">
                                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px;">
                                        <div style="font-size:13.5px; font-weight:700; color:#0f172a;">
                                            {cod_txt}{html.escape(it['equipo'])}
                                        </div>
                                        <div style="display:flex; align-items:center; flex-wrap:wrap; gap:5px;">
                                            {badges_pm} {orig_pill} {st_pill}
                                        </div>
                                    </div>
                                    <div style="margin-top:5px; display:flex; align-items:center; flex-wrap:wrap; gap:6px;">
                                        {agenda_pill}
                                        <span style="background:#f0fdf4; border:1px solid #bbf7d0; color:#15803d; padding:2px 9px; border-radius:999px; font-size:10.5px; font-weight:700;">🤝 {html.escape(it.get('estado_handover') or 'Programado')}</span>
                                        {(f"<span style='background:#fef3c7; border:1px solid #fde68a; color:#92400e; padding:2px 8px; border-radius:999px; font-size:10.5px; font-weight:700;'>⏱️ Espera Prod.: {it.get('espera_prod_hrs')}h</span>") if float(it.get('espera_prod_hrs') or 0) > 0 else ""}
                                        {(f"<span style='background:#e0f2fe; border:1px solid #bae6fd; color:#0369a1; padding:2px 8px; border-radius:999px; font-size:10.5px; font-weight:700;'>🔧 Real: {it.get('ejecucion_real_hrs')}h</span>") if float(it.get('ejecucion_real_hrs') or 0) > 0 else ""}
                                    </div>
                                    {meta_html}
                                </div>
                                """)
                                st.markdown(card_item_html, unsafe_allow_html=True)

                                if is_admin:
                                    cb_st, cb_dt, cb_mv, cb_del = st.columns([1.05, 0.85, 1.1, 0.9], gap="small")
                                    if es_exec:
                                        if cb_st.button(
                                            "⏳ Pendiente",
                                            key=f"pm_btn_pend_{it['id']}",
                                            help="Volver esta actividad a estado Pendiente (descuenta de Prev. Realizados)",
                                            use_container_width=True
                                        ):
                                            db.update_plan_item_estado(it["id"], "Pendiente")
                                            st.rerun()
                                    else:
                                        if cb_st.button(
                                            "✅ Ejecutado",
                                            key=f"pm_btn_exec_{it['id']}",
                                            help="Marcar actividad como Ejecutada (suma a Prev. Realizados)",
                                            use_container_width=True
                                        ):
                                            db.update_plan_item_estado(it["id"], "Ejecutado")
                                            st.rerun()

                                    edit_dt_key = f"pm_edit_dt_{it['id']}"
                                    if cb_dt.button(
                                        "📅 Fecha",
                                        key=f"pm_btn_fecha_{it['id']}",
                                        help="Asignar o ajustar manualmente la fecha, horario y técnico",
                                        use_container_width=True
                                    ):
                                        st.session_state["pm_edit_fecha_id"] = None if st.session_state.get("pm_edit_fecha_id") == it["id"] else it["id"]
                                        st.rerun()

                                    if cb_mv.button(
                                        "⏭️ Reprogramar",
                                        key=f"pm_btn_reprog_{it['id']}",
                                        help="Mover / Reprogramar al mes siguiente (si no se pudo realizar este mes)",
                                        use_container_width=True
                                    ):
                                        ok_mv, msg_mv = db.reprogramar_plan_item_mes_siguiente(it["id"])
                                        if ok_mv:
                                            st.session_state["plan_feedback_msg"] = f"⏭️ {msg_mv}"
                                        else:
                                            st.session_state["plan_error_msg"] = msg_mv
                                        st.rerun()

                                    if cb_del.button(
                                        "🗑️ Eliminar",
                                        key=f"pm_btn_del_{it['id']}",
                                        help=f"Eliminar de {mes_plan} {anio_plan}",
                                        use_container_width=True
                                    ):
                                        db.delete_plan_item(it["id"])
                                        st.session_state["plan_feedback_msg"] = f"🗑️ '{it['equipo']}' eliminado de {mes_plan} {anio_plan}."
                                        st.rerun()

                                    # Editor inline de fecha/hora: Fechas Disponibles Sugeridas + Ajuste Manual Libre
                                    if st.session_state.get("pm_edit_fecha_id") == it["id"]:
                                        anio_i_ed = int(anio_plan)
                                        mes_i_ed = db.mes_a_numero(mes_plan)
                                        ult_d_ed = calendar.monthrange(anio_i_ed, mes_i_ed)[1]
                                        d_min_ed = date(anio_i_ed, mes_i_ed, 1)
                                        d_max_ed = date(anio_i_ed, mes_i_ed, ult_d_ed)
                                        try:
                                            d_def_ed = datetime.strptime(f_prog_it[:10], "%Y-%m-%d").date() if f_prog_it else d_min_ed
                                            if d_def_ed < d_min_ed or d_def_ed > d_max_ed:
                                                d_def_ed = d_min_ed
                                        except Exception:
                                            d_def_ed = d_min_ed

                                        horas_opts_ed = [f"{h:02d}:00" for h in range(8, 18)]
                                        idx_hi_ed = horas_opts_ed.index(h_ini_it) if h_ini_it in horas_opts_ed else 0
                                        idx_hf_ed = horas_opts_ed.index(h_fin_it) if h_fin_it in horas_opts_ed else min(len(horas_opts_ed) - 1, idx_hi_ed + 2)
                                        tecs_opts_ed = [f"Técnico {i}" for i in range(1, max(db.DEFAULT_TECNICOS_SIMULTANEOS, 10) + 1)]
                                        idx_tc_ed = tecs_opts_ed.index(tec_it) if tec_it in tecs_opts_ed else 0

                                        with st.container(border=True):
                                            st.caption(f"📅 **Reubicación y Programación — {it['equipo']}** (L–V o Sáb/Dom 08:00–17:00)")
                                            tab_disp_it, tab_man_it = st.tabs([
                                                "✨ Fechas Disponibles (Mover por Urgencia)",
                                                "🛠️ Ajuste Manual Libre"
                                            ])

                                            with tab_disp_it:
                                                st.caption(
                                                    "El sistema muestra solo fechas y horarios **libres de Producción** con **técnico disponible**."
                                                )
                                                co1, co2 = st.columns(2)
                                                excl_card = co1.checkbox(
                                                    "Excluir fecha actual (Producción necesita el equipo)",
                                                    value=bool(f_prog_it),
                                                    disabled=not bool(f_prog_it),
                                                    key=f"card_mov_excl_{it['id']}"
                                                )
                                                fds_card = co2.checkbox(
                                                    "Incluir Sáb/Dom (08:00–17:00)",
                                                    value=bool(st.session_state.get("sched_perm_fds", True)),
                                                    key=f"card_mov_fds_{it['id']}"
                                                )

                                                n_tecs_c = int(st.session_state.get("sched_num_tecs", db.DEFAULT_TECNICOS_SIMULTANEOS))
                                                resp_alm_c = bool(st.session_state.get("sched_resp_alm", True))
                                                bloq_sala_c = bool(st.session_state.get("sched_bloq_sala", False))

                                                res_sl_card = db.get_slots_disponibles_plan_item(
                                                    item_id=it["id"],
                                                    num_tecnicos=n_tecs_c,
                                                    permitir_fines_semana=fds_card,
                                                    respetar_almuerzo=resp_alm_c,
                                                    bloquear_por_sala=bloq_sala_c,
                                                    excluir_fecha_actual=excl_card,
                                                )
                                                slots_card = res_sl_card.get("slots", [])

                                                if not slots_card:
                                                    st.warning(
                                                        "⚠️ No hay otras fechas libres este mes con estas reglas. "
                                                        "Activa Sáb/Dom, usa **🛠️ Ajuste Manual Libre** o **⏭️ Reprogramar** al mes siguiente."
                                                    )
                                                    if st.button("Cerrar", use_container_width=True, key=f"card_mov_close_empty_{it['id']}"):
                                                        st.session_state["pm_edit_fecha_id"] = None
                                                        st.rerun()
                                                else:
                                                    mapa_sl_c = {s["label"]: s for s in slots_card}
                                                    sc1, sc2 = st.columns([2.1, 0.9])
                                                    sl_lbl_c = sc1.selectbox(
                                                        f"Fechas disponibles ({res_sl_card['total_lv']} L–V • {res_sl_card['total_fds']} Sáb/Dom)",
                                                        list(mapa_sl_c.keys()),
                                                        key=f"card_mov_sl_{it['id']}"
                                                    )
                                                    sl_pick_c = mapa_sl_c[sl_lbl_c]
                                                    tec_pick_c = sc2.selectbox(
                                                        "Técnico libre",
                                                        sl_pick_c["tecnicos_libres"],
                                                        index=0,
                                                        key=f"card_mov_tec_{it['id']}"
                                                    )
                                                    motivo_c = st.text_input(
                                                        "Motivo del cambio",
                                                        value="Solicitud urgente de cliente (Producción)",
                                                        key=f"card_mov_mot_{it['id']}"
                                                    )
                                                    bc1, bc2 = st.columns([1.3, 1.1])
                                                    bloq_ant_c = bc1.checkbox(
                                                        f"📌 Bloquear {db.formatear_fecha_corta_es(f_prog_it)} para Producción" if f_prog_it else "📌 Bloquear fecha anterior",
                                                        value=bool(f_prog_it),
                                                        disabled=not bool(f_prog_it),
                                                        key=f"card_mov_blq_{it['id']}"
                                                    )
                                                    alc_blq_c = bc2.selectbox(
                                                        "Alcance bloqueo",
                                                        ["Todo el día (08:00–17:00)", "Solo franja anterior"],
                                                        disabled=not (bloq_ant_c and bool(f_prog_it)),
                                                        key=f"card_mov_alc_{it['id']}"
                                                    )

                                                    bm1, bm2 = st.columns([1.5, 0.9])
                                                    if bm1.button(
                                                        f"✅ Mover a {sl_pick_c['fecha_corta']} ({sl_pick_c['hora_inicio']}–{sl_pick_c['hora_fin']})",
                                                        type="primary",
                                                        use_container_width=True,
                                                        key=f"card_mov_ok_{it['id']}"
                                                    ):
                                                        ok_mc, msg_mc = db.mover_plan_item_a_slot_disponible(
                                                            item_id=it["id"],
                                                            nueva_fecha=sl_pick_c["fecha"],
                                                            nueva_hora_ini=sl_pick_c["hora_inicio"],
                                                            nueva_hora_fin=sl_pick_c["hora_fin"],
                                                            nuevo_tecnico_slot=tec_pick_c,
                                                            motivo=motivo_c,
                                                            bloquear_fecha_anterior_prod=bool(bloq_ant_c and f_prog_it),
                                                            bloqueo_dia_completo=(alc_blq_c.startswith("Todo")),
                                                        )
                                                        if ok_mc:
                                                            st.session_state["pm_edit_fecha_id"] = None
                                                            st.session_state["plan_feedback_msg"] = f"🔄 {msg_mc}"
                                                            st.rerun()
                                                        else:
                                                            st.error(msg_mc)
                                                    if bm2.button("Cancelar", use_container_width=True, key=f"card_mov_cn_{it['id']}"):
                                                        st.session_state["pm_edit_fecha_id"] = None
                                                        st.rerun()

                                            with tab_man_it:
                                                ed_c1, ed_c2, ed_c3, ed_c4 = st.columns([1.2, 0.9, 0.9, 1.0])
                                                f_sel_ed = ed_c1.date_input("Fecha", value=d_def_ed, min_value=d_min_ed, max_value=d_max_ed, key=f"ed_dt_f_{it['id']}")
                                                hi_sel_ed = ed_c2.selectbox("Inicio", horas_opts_ed[:-1], index=min(idx_hi_ed, len(horas_opts_ed) - 2), key=f"ed_dt_hi_{it['id']}")
                                                hf_sel_ed = ed_c3.selectbox("Fin", horas_opts_ed[1:], index=max(0, idx_hf_ed - 1), key=f"ed_dt_hf_{it['id']}")
                                                tc_sel_ed = ed_c4.selectbox("Técnico", tecs_opts_ed, index=idx_tc_ed, key=f"ed_dt_tc_{it['id']}")
                                                nota_sel_ed = st.text_input("Nota (opcional)", value=it.get("nota_agenda") or "", key=f"ed_dt_nt_{it['id']}")

                                                # Verificación instantánea de choque con Producción
                                                f_iso_chk = f_sel_ed.strftime("%Y-%m-%d")
                                                confl = db.verificar_conflicto_produccion(
                                                    anio_plan, mes_plan, it, f_iso_chk, hi_sel_ed, hf_sel_ed,
                                                    bloquear_por_sala=False, bloqueos_cache=bloqueos_prod_mes
                                                )
                                                if confl:
                                                    st.warning(f"⚠️ **Choque con Producción detectado:** {' • '.join(confl)}")
                                                elif f_sel_ed.weekday() >= 5:
                                                    st.info("🟠 Fecha seleccionada en **Fin de semana (Sábado/Domingo)**.")

                                                bt_s1, bt_s2, bt_s3 = st.columns([1.2, 1.0, 0.9])
                                                if bt_s1.button("💾 Guardar Fecha", type="primary", use_container_width=True, key=f"ed_dt_sv_{it['id']}"):
                                                    ok_dt, msg_dt = db.update_plan_item_agenda_manual(
                                                        it["id"], f_iso_chk, hi_sel_ed, hf_sel_ed, tc_sel_ed, nota_sel_ed
                                                    )
                                                    if ok_dt:
                                                        st.session_state["pm_edit_fecha_id"] = None
                                                        st.session_state["plan_feedback_msg"] = f"📅 {msg_dt}"
                                                        st.rerun()
                                                    else:
                                                        st.error(msg_dt)
                                                if bt_s2.button("🧹 Quitar Fecha", use_container_width=True, key=f"ed_dt_clr_{it['id']}"):
                                                    db.update_plan_item_agenda_manual(it["id"], "", "", "", limpiar=True)
                                                    st.session_state["pm_edit_fecha_id"] = None
                                                    st.rerun()
                                                if bt_s3.button("Cancelar", use_container_width=True, key=f"ed_dt_cn_{it['id']}"):
                                                    st.session_state["pm_edit_fecha_id"] = None
                                                    st.rerun()

                                # Barra secundaria de Autonomía en tarjeta: Checklist Digital + Handover + Solicitud Cambio (Producción)
                                au_c1, au_c2, au_c3 = st.columns([1.15, 1.15, 1.15], gap="small")
                                if can_close_tickets:
                                    if au_c1.button("📋 Checklist PM", key=f"pm_btn_chk_{it['id']}", help="Abrir checklist digital auditable con firma y descuento de repuestos", use_container_width=True):
                                        st.session_state["pm_checklist_modal_item"] = it
                                        st.rerun()
                                else:
                                    chks_it = db.get_checklist_ejecuciones(plan_item_id=it["id"], limite=1) if ver_pm_exp else []
                                    if chks_it and ver_pm_exp:
                                        au_c1.download_button(
                                            "📄 Comprobante PDF",
                                            data=charts.build_pdf_comprobante_checklist(chks_it[0], it),
                                            file_name=f"Comprobante_PM_{it.get('codigo_equipo') or it['id']}.pdf",
                                            mime="application/pdf",
                                            use_container_width=True,
                                            key=f"dl_chk_usr_{it['id']}"
                                        )

                                if au_c2.button("🤝 Handover", key=f"pm_btn_ho_{it['id']}", help="Registrar entrega/liberación entre Producción y Mantenimiento", use_container_width=True):
                                    st.session_state["pm_handover_id"] = None if st.session_state.get("pm_handover_id") == it["id"] else it["id"]
                                    st.rerun()

                                if not es_exec:
                                    if au_c3.button("📩 Solicitar Cambio", key=f"pm_btn_solc_{it['id']}", help="Producción solicita mover esta fecha por pedido urgente de cliente", use_container_width=True):
                                        st.session_state["pm_solcambio_id"] = None if st.session_state.get("pm_solcambio_id") == it["id"] else it["id"]
                                        st.rerun()
                                else:
                                    chks_it_ad = db.get_checklist_ejecuciones(plan_item_id=it["id"], limite=1) if ver_pm_exp else []
                                    if chks_it_ad and can_close_tickets and ver_pm_exp:
                                        au_c3.download_button(
                                            "📄 Comprobante PDF",
                                            data=charts.build_pdf_comprobante_checklist(chks_it_ad[0], it),
                                            file_name=f"Comprobante_PM_{it.get('codigo_equipo') or it['id']}.pdf",
                                            mime="application/pdf",
                                            use_container_width=True,
                                            key=f"dl_chk_adm_{it['id']}"
                                        )

                                # Panel inline de Handover Digital
                                if st.session_state.get("pm_handover_id") == it["id"]:
                                    with st.container(border=True):
                                        est_ho_cur = it.get("estado_handover") or "Programado"
                                        st.caption(f"🤝 **Flujo Handover Producción ↔ Mantenimiento** — Estado actual: **{est_ho_cur}**")
                                        ho1, ho2, ho3, ho4 = st.columns(4)
                                        if ho1.button("📦 Entregado por Prod.", use_container_width=True, key=f"ho_s1_{it['id']}"):
                                            _, m_ho = db.actualizar_handover_plan_item(it["id"], "Entregado por Producción", user["name"])
                                            st.session_state["pm_handover_id"] = None
                                            st.session_state["plan_feedback_msg"] = f"🤝 {m_ho}"
                                            st.rerun()
                                        if ho2.button("🔒 LOTO / Interv.", disabled=not can_close_tickets, use_container_width=True, key=f"ho_s2_{it['id']}"):
                                            _, m_ho = db.actualizar_handover_plan_item(it["id"], "LOTO / En intervención", user["name"])
                                            st.session_state["pm_handover_id"] = None
                                            st.session_state["plan_feedback_msg"] = f"🤝 {m_ho}"
                                            st.rerun()
                                        if ho3.button("🔓 Liberado a Prod.", disabled=not can_close_tickets, use_container_width=True, key=f"ho_s3_{it['id']}"):
                                            _, m_ho = db.actualizar_handover_plan_item(it["id"], "Liberado a Producción", user["name"])
                                            st.session_state["pm_handover_id"] = None
                                            st.session_state["plan_feedback_msg"] = f"🤝 {m_ho}"
                                            st.rerun()
                                        if ho4.button("✅ Verificado", use_container_width=True, key=f"ho_s4_{it['id']}"):
                                            _, m_ho = db.actualizar_handover_plan_item(it["id"], "Verificado", user["name"])
                                            st.session_state["pm_handover_id"] = None
                                            st.session_state["plan_feedback_msg"] = f"🤝 {m_ho}"
                                            st.rerun()

                                # Panel inline de Solicitud de Cambio de Fecha por Producción
                                if st.session_state.get("pm_solcambio_id") == it["id"]:
                                    with st.container(border=True):
                                        st.caption(f"📩 **Solicitar Cambio de Fecha a Mantenimiento — {it['equipo']}**")
                                        mot_sc = st.text_input(
                                            "Motivo / Pedido urgente del cliente *",
                                            placeholder="Ej. Cliente XYZ adelantó entrega de lote prioritario para ese día",
                                            key=f"inp_solc_{it['id']}"
                                        )
                                        scb1, scb2 = st.columns([1.4, 0.8])
                                        if scb1.button("📨 Enviar Solicitud a Mantenimiento", type="primary", use_container_width=True, key=f"send_solc_{it['id']}"):
                                            ok_sc, msg_sc = db.crear_solicitud_cambio_pm(it["id"], user["name"], user.get("departamento", ""), mot_sc)
                                            if ok_sc:
                                                st.session_state["pm_solcambio_id"] = None
                                                st.session_state["plan_feedback_msg"] = f"📩 {msg_sc}"
                                                st.rerun()
                                            else:
                                                st.error(msg_sc)
                                        if scb2.button("Cancelar", use_container_width=True, key=f"cn_solc_{it['id']}"):
                                            st.session_state["pm_solcambio_id"] = None
                                            st.rerun()

                                if idx_it < len(items_area_vis) - 1:
                                    st.markdown('<div style="height:6px; border-bottom:1px dashed #e2e8f0; margin-bottom:10px;"></div>', unsafe_allow_html=True)

                col_pp.metric("Prev. Prog.", n_prog)
                col_pr.metric("Prev. Realizados", n_real_area)
                col_cr.metric("Corr. Realizados", mat_area.get("corrRealizados", 0))

            if hay_filtro_activo and mostradas == 0:
                st.info(f"No se encontraron equipos con el filtro aplicado en **{mes_plan} {anio_plan}**.")


        if st.session_state.get("pm_checklist_modal_item"):
            modal_checklist_pm(st.session_state["pm_checklist_modal_item"], user)

    # ==========================================================
    # PESTAÑA 5: VISOR CUMPLIMIENTO PREVENTIVO (PMP)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[4]:
        matriz = db.get_matriz_solicitudes()
        anios_pmp = db.get_anios_disponibles(matriz)
        anio_pmp = st.selectbox("Año de Evaluación PMP", anios_pmp, index=_idx_anio_actual(anios_pmp), key="pmp_anio")

        ver_pmp_sal = w_perm.get("pmp_salud_plan", True)
        ver_pmp_g = w_perm.get("pmp_graf_global", True)
        ver_pmp_mc = w_perm.get("pmp_mapa_calor", True)
        ver_pmp_lin = w_perm.get("pmp_graf_lineas", True)

        if not any([ver_pmp_sal, ver_pmp_g, ver_pmp_mc, ver_pmp_lin]):
            st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")

        # Bloque 3: Porcentaje del plan anual sin vencer vs vencido
        if ver_pmp_sal:
            _render_bloque_salud_plan_vencimiento(db.get_plan_items(anio_pmp), f"Plan Anual {anio_pmp}")

        if ver_pmp_g:
            pmp_rows = []
            for m in logic.NOMBRES_MESES:
                items = matriz.get(anio_pmp, {}).get(m, [])
                prog = sum(x.get("prevProgramados", 0) for x in items)
                real = sum(x.get("prevRealizados", 0) for x in items)
                pct = round((real / prog) * 100) if prog > 0 else 0
                pmp_rows.append({"Mes": m, "Prev. Prog.": prog, "Prev. Real.": real, "Cumplimiento (%)": pct})
            df_pmp = pd.DataFrame(pmp_rows)
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.plotly_chart(charts.plot_pmp_global(df_pmp, anio_pmp), use_container_width=True)

        if ver_pmp_mc or ver_pmp_lin:
            matrix_rows = []
            line_rows = {m: {"Mes": m} for m in logic.NOMBRES_MESES}

            for area in base_areas:
                row_dict = {"Área \\ Mes": area}
                for m in logic.NOMBRES_MESES:
                    d = next((x for x in matriz.get(anio_pmp, {}).get(m, []) if x["area"] == area), {})
                    prog, real = d.get("prevProgramados", 0), d.get("prevRealizados", 0)
                    if prog > 0:
                        pct = round((real / prog) * 100)
                        row_dict[m] = f"{pct}% ({real}/{prog})"
                        line_rows[m][area] = pct
                    else:
                        row_dict[m] = "N/A"
                        line_rows[m][area] = None
                matrix_rows.append(row_dict)

            if ver_pmp_mc:
                st.subheader("🗺️ Matriz de Cumplimiento por Área (Mapa de Calor)")
                df_heatmap = pd.DataFrame(matrix_rows)
                _render_tabla_industrial(
                    df_heatmap,
                    heatmap_cols=logic.NOMBRES_MESES,
                    highlight_first_col=True,
                    max_height=460
                )

            if ver_pmp_lin:
                with st.expander("📈 Ver Gráfica de Líneas: Evolución por Área", expanded=(not ver_pmp_mc)):
                    df_lineas = pd.DataFrame(list(line_rows.values()))
                    st.plotly_chart(charts.plot_pmp_lineas_areas(df_lineas, anio_pmp), use_container_width=True)

    # ==========================================================
    # PESTAÑA 6: VISOR DE RESULTADOS (KPIs + DESEMPEÑO)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[5]:
        matriz = db.get_matriz_solicitudes()
        fallas_all = db.get_historial_fallas()
        v1, v2 = st.columns(2, vertical_alignment="bottom")
        anios_res = db.get_anios_disponibles(matriz)
        anio_res = v1.selectbox("Año a Evaluar", anios_res, index=_idx_anio_actual(anios_res), key="res_anio")
        mes_res = v2.selectbox(
            "Mes a Evaluar",
            logic.NOMBRES_MESES,
            index=datetime.now().month - 1,
            key="res_mes"
        )

        mejoras_mes_cnt = sum(
            1 for t in db.get_tickets("Cerrado")
            if str(t.get("anio")) == str(anio_res)
            and t.get("mes") == mes_res
            and (t.get("tipo_tarea") or "").strip() == "Mejora"
        )
        kpis = logic.calcular_kpis_visor(
            matriz, fallas_all, anio_res, mes_res, db.get_meta_mttr("GLOBAL"),
            mejoras_realizadas=mejoras_mes_cnt
        )

        ver_r_conf = w_perm.get("res_kpis_conf", True)
        ver_r_gest = w_perm.get("res_kpis_gest", True)
        ver_r_don = w_perm.get("res_donut", True)
        ver_r_des = w_perm.get("res_desempeno", True)
        ver_r_urg = w_perm.get("res_urgentes", True)
        ver_r_p7 = w_perm.get("res_prox_7d", True)
        ver_r_pdf = bool(w_perm.get("res_pdf_ejecutivo", True) and allow_export_global)

        if ver_r_pdf:
            rp_b1, rp_b2 = st.columns([2.3, 1.3], vertical_alignment="center")
            rp_b1.caption(f"📄 **Informe Ejecutivo de Comité ({mes_res} {anio_res}):** KPIs, cumplimiento PMP por área, equipos críticos, malos actores y repuestos.")
            pdf_key_actual = f"{anio_res}_{mes_res}"
            if rp_b2.button(f"⚙️ Preparar Reporte PDF ({mes_res} {anio_res})", type="primary", use_container_width=True, key="btn_prep_pdf_ej"):
                fallas_res_mes = [f for f in fallas_all if str(f.get("anio")) == str(anio_res) and f.get("mes") == mes_res]
                eq_m_pdf = {}
                f_tipo_pdf = {}
                for f in fallas_res_mes:
                    eq_k = f.get("equipo") or "Sin especificar"
                    eq_m_pdf.setdefault(eq_k, {"Área": f.get("area", ""), "Equipo": eq_k, "Averías": 0, "T. Detenido": 0.0})
                    eq_m_pdf[eq_k]["Averías"] += int(f.get("averias") or 1)
                    eq_m_pdf[eq_k]["T. Detenido"] += float(f.get("tiempo") or 0.0)
                    det_k = f.get("detalle") or "Otra"
                    if det_k != "N/A":
                        f_tipo_pdf[det_k] = f_tipo_pdf.get(det_k, 0) + int(f.get("averias") or 1)
                top_pdf = sorted(eq_m_pdf.values(), key=lambda x: -x["T. Detenido"])[:6]
                for it_p in top_pdf:
                    t_d = it_p["T. Detenido"]
                    it_p["Impacto"] = "Alto" if t_d > 6 else ("Medio" if t_d > 3 else "Bajo")
                areas_pmp_pdf = []
                for ar_item in matriz.get(anio_res, {}).get(mes_res, []):
                    pr_p, rl_p, cr_p = ar_item.get("prevProgramados", 0), ar_item.get("prevRealizados", 0), ar_item.get("corrRealizados", 0)
                    areas_pmp_pdf.append({
                        "area": ar_item["area"], "prog": pr_p, "real": rl_p, "corr": cr_p,
                        "pct_txt": f"{round((rl_p / pr_p) * 100)}%" if pr_p > 0 else "N/A"
                    })
                malos_pdf = db.detectar_malos_actores(anio_res, mes_res, umbral_fallas=2)
                reps_bajos_pdf = [r for r in db.get_repuestos_inventario() if r["stock_actual"] <= r["stock_minimo"]]
                st.session_state["pdf_ej_cache"] = (
                    pdf_key_actual,
                    charts.build_pdf_reporte_ejecutivo(
                        anio=anio_res, mes=mes_res, kpis=kpis,
                        top_criticos=top_pdf, fallas_por_tipo=f_tipo_pdf,
                        resumen_areas_pmp=areas_pmp_pdf, malos_actores=malos_pdf,
                        repuestos_bajos=reps_bajos_pdf
                    ),
                )
            cached_pdf = st.session_state.get("pdf_ej_cache")
            if cached_pdf and cached_pdf[0] == pdf_key_actual:
                st.download_button(
                    f"📥 Descargar Reporte Ejecutivo ({mes_res} {anio_res}).pdf",
                    data=cached_pdf[1],
                    file_name=f"Reporte_Ejecutivo_Mantenimiento_{mes_res}_{anio_res}.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                    key="dl_pdf_ejecutivo_res"
                )

        if not any([ver_r_conf, ver_r_gest, ver_r_don, ver_r_des, ver_r_urg, ver_r_p7, ver_r_pdf]):
            st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")

        if ver_r_conf:
            row1_1, row1_2, row1_3 = st.columns(3)
            with row1_1:
                st.metric("MTTF (Tiempo Hasta Falla)", f"{kpis['mttf']} hrs" if kpis['mttf'] is not None else "N/A")
                if st.button("ℹ️ Fórmula MTTF", key="btn_mttf", use_container_width=True):
                    modal_info_kpi("mttf")
            with row1_2:
                st.metric("MTTR (Tiempo de Reparación)", f"{kpis['mttr']} hrs")
                if st.button("ℹ️ Fórmula MTTR", key="btn_mttr", use_container_width=True):
                    modal_info_kpi("mttr")
            with row1_3:
                st.metric("MTBF (Tiempo Entre Fallas)", f"{kpis['mtbf']} hrs" if kpis['mtbf'] is not None else "N/A")
                if st.button("ℹ️ Fórmula MTBF", key="btn_mtbf", use_container_width=True):
                    modal_info_kpi("mtbf")

        if ver_r_gest:
            row2_1, row2_2, row2_3 = st.columns(3)
            with row2_1:
                st.metric("Disponibilidad de Equipos", f"{kpis['disponibilidad']}%")
                if st.button("ℹ️ Fórmula Disponibilidad", key="btn_disp", use_container_width=True):
                    modal_info_kpi("disponibilidad")
            with row2_2:
                st.metric("Cumplimiento Prev. (PMP)", f"{kpis['pmp']}%")
                if st.button("ℹ️ Fórmula PMP", key="btn_pmp", use_container_width=True):
                    modal_info_kpi("pmp")
            with row2_3:
                st.metric("Backlog (Prev. Pendientes)", f"{kpis['backlog']} OT")
                if st.button("ℹ️ Fórmula Backlog", key="btn_backlog", use_container_width=True):
                    modal_info_kpi("backlog")

        def _render_res_donut():
            with st.container(border=True):
                st.markdown('<div class="ec-donut-marker"></div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="font-size:1.2rem; font-weight:800; color:#0f294a; margin-bottom:2px;">📊 Relación Mantenimiento</div>'
                    f'<div style="font-size:0.84rem; color:#475569; margin-bottom:6px;">Distribución de carga de trabajo ({mes_res} - {anio_res})</div>',
                    unsafe_allow_html=True
                )
                st.plotly_chart(
                    charts.plot_donut_mantenimiento(kpis["prev_pct"], kpis["corr_pct"], kpis.get("mej_pct", 0)),
                    use_container_width=True,
                    config={"displayModeBar": False}
                )

        def _render_res_desempeno():
            with st.container(border=True):
                st.markdown('<div class="ec-card-marker"></div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="font-size:1.2rem; font-weight:800; color:#0f294a; margin-bottom:10px;">🏆 Evaluación de Desempeño Técnico ({mes_res} - {anio_res})</div>',
                    unsafe_allow_html=True
                )
                st.metric("Índice Global de Desempeño", f"{kpis['desempeno_general']}%")
                st.write(f"**Cumplimiento Preventivo (PMP):** {kpis['score_prev']}%")
                st.progress(kpis["score_prev"] / 100.0)
                st.write(f"**Eficiencia de Reparación (MTTR real vs Meta):** {kpis['score_mttr']}%")
                st.progress(kpis["score_mttr"] / 100.0)
                st.info(f"📋 **Notas para el Comité:** Desempeño técnico en **{kpis['desempeno_general']}%** | Disponibilidad global en **{kpis['disponibilidad']}%**.")

        if ver_r_don or ver_r_des:
            if ver_r_conf or ver_r_gest:
                st.divider()
            if ver_r_don and ver_r_des:
                d_col1, d_col2 = st.columns([1, 1.4])
                with d_col1:
                    _render_res_donut()
                with d_col2:
                    _render_res_desempeno()
            elif ver_r_don:
                _render_res_donut()
            else:
                _render_res_desempeno()

        if ver_r_urg or ver_r_p7:
            st.divider()
            # Ancho completo, uno debajo del otro, para visualizar todos los campos y la tabla completa
            if ver_r_urg:
                _render_bloque_solicitudes_urgentes(
                    anio=anio_res, mes=mes_res, can_reassign=False, key_prefix="res_urg", max_height=560
                )
            if ver_r_p7:
                _render_bloque_proximos_7_dias(max_height=560)

    # ==========================================================
    # PESTAÑA 7: MONITORIZACIÓN EN TIEMPO REAL (BALIZA UNIVERSAL REV. 2.1 — DINÁMICA)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[6]:
        _inject_scada_css()

        # Inicializar estados de sesión de Monitorización
        if "scada_pausado" not in st.session_state:
            st.session_state.scada_pausado = False
        if "scada_falla_activa" not in st.session_state:
            st.session_state.scada_falla_activa = False
        if "scada_ots_sesion" not in st.session_state:
            st.session_state.scada_ots_sesion = 0
        if "scada_ot_modal_open" not in st.session_state:
            st.session_state.scada_ot_modal_open = False

        if st.session_state.get("scada_ot_msg"):
            st.success(st.session_state.pop("scada_ot_msg"))

        balizas_activas_raw = db.get_balizas_config(solo_activas=True)
        hab_ec_air_live = permisos.get("habilitar_ec_air", True)
        hab_ec_hydro_live = permisos.get("habilitar_ec_hydro", True)
        balizas_activas = [
            b for b in balizas_activas_raw
            if not (b.get("modo_hardware") == "ec_air" and not hab_ec_air_live)
            and not (b.get("modo_hardware") == "ec_hydro" and not hab_ec_hydro_live)
        ]

        with st.container(border=True):
            st.markdown('<div class="scada-root-marker"></div>', unsafe_allow_html=True)

            # Estado vacío limpio para clientes nuevos (sin inyectar caldera ni equipos ficticios)
            if not balizas_activas:
                st.markdown(_render_scada_header_html("OPERANDO", True), unsafe_allow_html=True)
                st.markdown(_html_compact("""
                <div class="sc-card" style="text-align:center; padding:34px 24px; margin-top:8px;">
                    <div style="font-size:2.4rem; margin-bottom:10px;">📡</div>
                    <div style="font-size:1.2rem; font-weight:800; color:#0f172a; margin-bottom:6px;">
                        No hay balizas IoT vinculadas en esta planta
                    </div>
                    <div style="font-size:0.92rem; color:#475569; max-width:620px; margin:0 auto 14px auto; line-height:1.55;">
                        Vincula tus balizas <b>B3P-UNI Rev. 2.1</b> a los equipos reales de esta empresa y selecciona únicamente
                        los módulos de sensores instalados en cada máquina (Eléctrico 3Φ, 4–20 mA, Tanque, PT100, Vibración, DI1–DI4 o RS-485).
                    </div>
                </div>
                """), unsafe_allow_html=True)

                if is_superadmin:
                    ec1, ec2, ec3, ec4 = st.columns([0.6, 1.4, 1.4, 0.6])
                    if ec2.button("⚙️ Vincular Balizas a Equipos Reales", type="primary", use_container_width=True, key="btn_empty_cfg_blz"):
                        st.session_state["tab_modal_activos"] = "📡 Balizas"
                        st.session_state["modal_activos_abierto"] = True
                        st.rerun()
                    if ec3.button("🧪 Cargar 6 Balizas Demo (Presentación)", type="secondary", use_container_width=True, key="btn_empty_load_demo"):
                        db.cargar_balizas_demo(n_puntos=14)
                        st.rerun()
                else:
                    st.info("🔒 Solicita al **Administrador Principal** vincular las balizas IoT en **➕ Activo/Área → 📡 Balizas**.")
            else:
                # Placeholder del Header (se actualiza con el estado en vivo dentro del fragment)
                header_slot = st.empty()

                perfiles_live = db.get_all_perfiles()
                ultimas_tel_map = db.get_ultima_telemetria_por_balizas()

                def _semaforo_nodo_scada(b_obj):
                    bid_u = b_obj["baliza_id"].upper()
                    raw_t = ultimas_tel_map.get(bid_u)
                    if not raw_t:
                        return "⚪", 0
                    m_hw_n = db.normalizar_modo_hardware(
                        b_obj.get("modo_hardware"), b_obj["baliza_id"], b_obj.get("perfil_equipo", "")
                    )
                    est_n, _ = db.evaluar_telemetria_rev21(raw_t, modulos=b_obj["modulos"], modo_hardware=m_hw_n, baliza_cfg=b_obj)
                    if est_n == "ALARMA":
                        return "🔴", 3
                    if est_n == "ADVERTENCIA":
                        return "🟡", 2
                    return "🟢", 1

                # Agrupar jerarquía Padre -> Hijos (EC-Air / EC-Hydro)
                padres_validos_live = {
                    b["baliza_id"].upper() for b in balizas_activas
                    if b.get("modo_hardware") not in ("ec_air", "ec_hydro")
                }
                hijos_live_map = {}
                principales_live = []
                for b in balizas_activas:
                    pid_b = (b.get("baliza_padre_id") or "").strip().upper()
                    if b.get("modo_hardware") in ("ec_air", "ec_hydro") and pid_b and pid_b in padres_validos_live:
                        hijos_live_map.setdefault(pid_b, []).append(b)
                    else:
                        principales_live.append(b)

                # Filtro por Área y Búsqueda Rápida (para escalar a 170+ equipos sin listas interminables)
                areas_live_opts = sorted(list({b["area"] for b in balizas_activas if b.get("area")}))
                if len(areas_live_opts) > 1 or len(balizas_activas) > 6:
                    mf1, mf2 = st.columns([1.2, 1.8], gap="small")
                    scada_flt_area = mf1.selectbox(
                        "Filtrar Área",
                        ["Todas las áreas"] + areas_live_opts,
                        label_visibility="collapsed",
                        key="scada_flt_area"
                    )
                    scada_flt_q = mf2.text_input(
                        "Buscar equipo o sensor",
                        placeholder="🔍 Buscar sistema, bomba, EC-Air, EC-Hydro o ID...",
                        label_visibility="collapsed",
                        key="scada_flt_q"
                    ).strip().lower()
                else:
                    scada_flt_area = "Todas las áreas"
                    scada_flt_q = ""

                def _match_scada_item(b_obj):
                    if scada_flt_area != "Todas las áreas" and b_obj.get("area") != scada_flt_area:
                        return False
                    if scada_flt_q:
                        bl = f"{b_obj.get('equipo','')} {b_obj.get('baliza_id','')} {b_obj.get('codigo_equipo','')} {b_obj.get('sala','')} {b_obj.get('area','')}".lower()
                        if scada_flt_q not in bl:
                            return False
                    return True

                principales_filtrados = []
                for bp in principales_live:
                    hijos_bp = hijos_live_map.get(bp["baliza_id"].upper(), [])
                    if _match_scada_item(bp) or any(_match_scada_item(h) for h in hijos_bp):
                        principales_filtrados.append(bp)
                if not principales_filtrados:
                    principales_filtrados = principales_live

                conteo_nombres_p = {}
                for bp in principales_filtrados:
                    conteo_nombres_p[bp["equipo"]] = conteo_nombres_p.get(bp["equipo"], 0) + 1

                opciones_principales = {}
                for bp in principales_filtrados:
                    hijos_bp = hijos_live_map.get(bp["baliza_id"].upper(), [])
                    ic_b = perfiles_live.get(bp["perfil_equipo"], {}).get("icono", "⚙️")
                    sem_p, sev_p = _semaforo_nodo_scada(bp)
                    max_sev = sev_p
                    for h_b in hijos_bp:
                        _, sev_h = _semaforo_nodo_scada(h_b)
                        if sev_h > max_sev:
                            max_sev = sev_h
                    sem_grp = "🔴" if max_sev == 3 else ("🟡" if max_sev == 2 else ("🟢" if max_sev == 1 else "⚪"))
                    base_lbl = f"{sem_grp} {ic_b} {bp['equipo']}"
                    if conteo_nombres_p[bp["equipo"]] > 1:
                        base_lbl = f"{base_lbl} ({bp['baliza_id']})"
                    if hijos_bp:
                        lbl = f"{base_lbl} — {len(hijos_bp)} {'sensor' if len(hijos_bp) == 1 else 'sensores'}"
                    else:
                        lbl = base_lbl
                    opciones_principales[lbl] = bp

                etiquetas_principales = list(opciones_principales.keys())

                if is_superadmin:
                    c_sel, c_pause, c_fault, c_cfg = st.columns([2.1, 1.0, 1.1, 0.34], gap="small", vertical_alignment="center")
                else:
                    c_sel, c_pause, c_fault = st.columns([2.2, 1.05, 1.15], gap="small", vertical_alignment="center")
                    c_cfg = None

                sel_label = c_sel.selectbox(
                    "Sistema / Equipo Principal",
                    etiquetas_principales,
                    label_visibility="collapsed",
                    key="scada_eq_selector"
                )
                baliza_padre_sel = opciones_principales[sel_label]
                hijos_del_sel = sorted(
                    hijos_live_map.get(baliza_padre_sel["baliza_id"].upper(), []),
                    key=lambda x: (0 if x.get("modo_hardware") == "ec_air" else 1, x["equipo"].lower())
                )

                # Si la baliza seleccionada tiene sensores EC-Air / EC-Hydro asociados, mostrar sub-selector desplegable con semáforo
                if hijos_del_sel:
                    sem_p0, _ = _semaforo_nodo_scada(baliza_padre_sel)
                    ic_p0 = perfiles_live.get(baliza_padre_sel["perfil_equipo"], {}).get("icono", "🔌")
                    sub_opts = {
                        f"{sem_p0} 🔌 Baliza Principal — {baliza_padre_sel['equipo']} ({baliza_padre_sel['baliza_id']})": baliza_padre_sel
                    }
                    for ch in hijos_del_sel:
                        sem_ch, _ = _semaforo_nodo_scada(ch)
                        tag_ch = "📡 EC-Air" if ch.get("modo_hardware") == "ec_air" else "💧 EC-Hydro"
                        sub_opts[f"{sem_ch} {tag_ch} — {ch['equipo']} ({ch['baliza_id']})"] = ch
                    sub_keys = list(sub_opts.keys())
                    # Si el usuario buscó un hijo concreto en el buscador, preseleccionarlo automáticamente
                    if scada_flt_q and not _match_scada_item(baliza_padre_sel):
                        match_sub = next((k for k, v in sub_opts.items() if v["baliza_id"] != baliza_padre_sel["baliza_id"] and _match_scada_item(v)), sub_keys[0])
                        if st.session_state.get("scada_sub_last_q") != (baliza_padre_sel["baliza_id"], scada_flt_q):
                            st.session_state["scada_sub_selector"] = match_sub
                            st.session_state["scada_sub_last_q"] = (baliza_padre_sel["baliza_id"], scada_flt_q)
                    if st.session_state.get("scada_sub_selector") not in sub_keys:
                        st.session_state["scada_sub_selector"] = sub_keys[0]

                    sub_lbl = st.selectbox(
                        f"🔗 Nodos asociados a {baliza_padre_sel['equipo']} ({len(sub_keys)} equipos)",
                        sub_keys,
                        key="scada_sub_selector"
                    )
                    baliza_sel = sub_opts[sub_lbl]
                else:
                    baliza_sel = baliza_padre_sel

                sel_baliza_id = baliza_sel["baliza_id"]
                es_baliza_demo = (int(baliza_sel.get("es_demo", 0)) == 1)
                sel_modo_hw = db.normalizar_modo_hardware(
                    baliza_sel.get("modo_hardware"), sel_baliza_id, baliza_sel.get("perfil_equipo", "")
                )

                lbl_pause = "▶  Reanudar Telemetría" if st.session_state.scada_pausado else "⏸  Pausar Telemetría"
                if c_pause.button(lbl_pause, type="secondary", use_container_width=True, key="btn_scada_pause"):
                    st.session_state.scada_pausado = not st.session_state.scada_pausado
                    st.rerun()

                if es_baliza_demo:
                    if w_perm.get("iot_simular", True):
                        lbl_fault = "✅  Restaurar Operación Normal" if st.session_state.scada_falla_activa else "⚠  Simular Falla Crítica"
                        if c_fault.button(lbl_fault, type="primary", use_container_width=True, key="btn_scada_fault"):
                            st.session_state.scada_falla_activa = not st.session_state.scada_falla_activa
                            db.simular_lectura_balizas(
                                forzar_falla=st.session_state.scada_falla_activa,
                                baliza_id_objetivo=sel_baliza_id
                            )
                            st.rerun()
                else:
                    if c_fault.button("🔄  Leer Baliza Real", type="primary", use_container_width=True, key="btn_scada_fault", help="Consulta inmediatamente la última trama enviada por el ESP32-S3 a la base de datos"):
                        st.session_state.setdefault("scada_hist_cache", {}).pop(sel_baliza_id, None)
                        st.rerun()

                if c_cfg is not None:
                    if c_cfg.button("⚙️", type="secondary", use_container_width=True, key="btn_scada_cfg_balizas", help="Configurar balizas y módulos visibles"):
                        st.session_state["tab_modal_activos"] = "📡 Balizas"
                        st.session_state["modal_activos_abierto"] = True
                        st.rerun()

                if es_baliza_demo:
                    umbral_offline_sel = 90
                    st.caption("🧪 **Modo Demostración Comercial:** generando lecturas sintéticas cada 5 s para esta baliza demo.")
                else:
                    cap_c1, cap_c2 = st.columns([2.6, 1.15], vertical_alignment="center")
                    opts_timeout = [30, 60, 90, 180, 300, 1800]
                    lbls_timeout = {
                        30: "30 s (pruebas rápidas)",
                        60: "60 s",
                        90: "90 s (ESP32-S3 cableada)",
                        180: "3 min",
                        300: "5 min",
                        1800: "30 min (EC-Air batería)",
                    }
                    # Al cambiar de equipo, ajustar automáticamente el umbral OFFLINE recomendado (30 min para EC-Air, 90 s para cableada/híbrido)
                    default_to = db.MODOS_HARDWARE_BALIZA.get(sel_modo_hw, {}).get("offline_default_seg", 90)
                    if st.session_state.get("scada_last_timeout_baliza") != sel_baliza_id:
                        st.session_state["scada_offline_timeout"] = default_to
                        st.session_state["scada_last_timeout_baliza"] = sel_baliza_id

                    umbral_offline_sel = cap_c2.selectbox(
                        "Umbral OFFLINE",
                        opts_timeout,
                        index=opts_timeout.index(default_to) if default_to in opts_timeout else 2,
                        format_func=lambda s: f"⏱️ Offline > {lbls_timeout[s]}",
                        label_visibility="collapsed",
                        key="scada_offline_timeout",
                        help="Tiempo máximo sin recibir nueva trama antes de marcar la baliza como SIN CONEXIÓN (OFFLINE)",
                    )
                    hw_meta_sel = db.MODOS_HARDWARE_BALIZA.get(sel_modo_hw, db.MODOS_HARDWARE_BALIZA["baliza_cableada"])
                    cap_c1.caption(
                        f"{hw_meta_sel['icono']} **{hw_meta_sel['corto']} (Hardware Real):** monitoreando `{sel_baliza_id}` cada 5 s. "
                        f"Actualiza al entrar una lectura nueva y marca **SIN CONEXIÓN** tras > {lbls_timeout[umbral_offline_sel]} sin datos."
                    )

                st.markdown('<div style="height:4px;"></div>', unsafe_allow_html=True)

                modal_abierto_ahora = (
                    st.session_state.get("scada_ot_modal_open", False)
                    or st.session_state.get("modal_activos_abierto", False)
                    or st.session_state.get("modal_accesos_abierto", False)
                )
                intervalo_scada = None if (st.session_state.scada_pausado or modal_abierto_ahora) else 5

                @st.fragment(run_every=intervalo_scada)
                def render_scada_live_body():
                    # Releer configuración fresca de la baliza (por si se editaron módulos o modo hardware)
                    b_actual = db.get_baliza_by_id(sel_baliza_id) or baliza_sel
                    mods = b_actual["modulos"]
                    es_demo_act = (int(b_actual.get("es_demo", 0)) == 1)
                    modo_hw_act = db.normalizar_modo_hardware(
                        b_actual.get("modo_hardware"), b_actual.get("baliza_id", ""), b_actual.get("perfil_equipo", "")
                    )

                    hist_cache = st.session_state.setdefault("scada_hist_cache", {})
                    last_change_map = st.session_state.setdefault("scada_last_change", {})
                    auto_ot_checked = st.session_state.setdefault("scada_auto_ot_trama", {})
                    es_trama_recien_llegada = False

                    # Solo las balizas DEMO (es_demo=1) generan datos sintéticos automáticamente.
                    # Las balizas REALES (es_demo=0) muestran exclusivamente tramas reales del ESP32-S3 / Supabase.
                    if es_demo_act:
                        db.asegurar_historial_baliza(b_actual, n_puntos=12)
                        if not st.session_state.scada_pausado and not modal_abierto_ahora:
                            db.simular_lectura_balizas(
                                forzar_falla=st.session_state.scada_falla_activa,
                                baliza_id_objetivo=sel_baliza_id
                            )
                        hist = db.get_historico_telemetria_por_baliza(sel_baliza_id, limite=18)
                    else:
                        # Consulta ligera (1 fila) para verificar si entró una trama nueva en Supabase
                        meta_now = db.get_ultima_trama_meta_baliza(sel_baliza_id)
                        if not meta_now:
                            hist_cache.pop(sel_baliza_id, None)
                            hist = []
                        else:
                            cached_entry = hist_cache.get(sel_baliza_id)
                            prev_cached_id = cached_entry["last_id"] if cached_entry else None
                            if cached_entry is None or prev_cached_id != meta_now["id"]:
                                hist = db.get_historico_telemetria_por_baliza(sel_baliza_id, limite=18)
                                hist_cache[sel_baliza_id] = {"last_id": meta_now["id"], "hist": hist}
                                if prev_cached_id is not None and prev_cached_id != meta_now["id"]:
                                    es_trama_recien_llegada = True
                            else:
                                hist = cached_entry["hist"]

                    if not hist:
                        header_slot.markdown(
                            _render_scada_header_html("OPERANDO", False, online=False, texto_edad="Sin tramas", modo_hardware=modo_hw_act),
                            unsafe_allow_html=True
                        )
                        st.markdown(_html_compact(f"""
                        <div class="sc-card" style="text-align:center; padding:28px 22px; border-left:4px solid #0284c7;">
                            <div style="font-size:2.1rem; margin-bottom:8px;">📡</div>
                            <div style="font-size:1.12rem; font-weight:800; color:#0f172a; margin-bottom:6px;">
                                Esperando primera trama real de la baliza <span class="scada-mono" style="color:#0284c7;">{html.escape(sel_baliza_id)}</span>
                            </div>
                            <div style="font-size:0.9rem; color:#475569; max-width:650px; margin:0 auto; line-height:1.55;">
                                Esta baliza está configurada en <b>Modo Hardware Real</b>. Verifica que el ESP32-S3 tenga conexión Wi-Fi,
                                que <code>BALIZA_ID</code> sea exactamente <code>{html.escape(sel_baliza_id)}</code> y que la URL/Anon Key de Supabase
                                estén cargadas en el firmware. También puedes validar la conexión desde tu PC con <code>test_ingesta_baliza_vfd.py</code>.
                            </div>
                        </div>
                        """), unsafe_allow_html=True)
                        if is_superadmin:
                            tc1, tc2, tc3 = st.columns([1.0, 1.4, 1.0])
                            if tc2.button("🧪 Inyectar 1 Trama de Comisionamiento", use_container_width=True, key=f"btn_seed_1_{sel_baliza_id}"):
                                db.simular_lectura_balizas(forzar_falla=False, baliza_id_objetivo=sel_baliza_id)
                                hist_cache.pop(sel_baliza_id, None)
                                st.rerun(scope="app")
                        return

                    item = dict(hist[-1])
                    item["baliza_id"] = b_actual["baliza_id"]
                    item["codigo_equipo"] = b_actual["codigo_equipo"]
                    item["equipo"] = b_actual["equipo"]
                    item["area"] = b_actual["area"]
                    item["sala"] = b_actual.get("sala", "")
                    item["perfil_equipo"] = b_actual["perfil_equipo"]
                    item["ct_ratio"] = b_actual["ct_ratio"]
                    item["pm_intervalo_hrs"] = b_actual["pm_intervalo_hrs"]

                    # Reevaluar estado respetando únicamente los módulos habilitados y el modo hardware
                    estado_eval, alertas_eval = db.evaluar_telemetria_rev21(item, modulos=mods, modo_hardware=modo_hw_act, baliza_cfg=b_actual)
                    item["estado"] = estado_eval
                    item["alertas"] = alertas_eval

                    perfil_cfg = db.get_perfil_config(item["perfil_equipo"])

                    # Evaluar conectividad real (EN LÍNEA vs SIN CONEXIÓN / OFFLINE)
                    if es_demo_act:
                        conn_info = db.evaluar_conectividad_baliza(item, umbral_offline_seg=90)
                        conn_info["en_linea"] = True
                    else:
                        conn_info = db.evaluar_conectividad_baliza(item, umbral_offline_seg=umbral_offline_sel)

                    esta_en_linea = bool(conn_info.get("en_linea", True))

                    # Detectar cambios respecto a la lectura inmediatamente anterior (hist[-2])
                    prev_item_cmp = hist[-2] if len(hist) >= 2 else None
                    curr_trama_id = item.get("id")
                    prev_trama_id = prev_item_cmp.get("id") if prev_item_cmp else None
                    if prev_item_cmp is not None:
                        cached_diff = last_change_map.get(sel_baliza_id)
                        if not cached_diff or cached_diff.get("trama_id") != curr_trama_id:
                            diff_res = db.comparar_lecturas_telemetria(
                                prev_item_cmp, item, modulos=mods, perfil_cfg=perfil_cfg, modo_hardware=modo_hw_act
                            )
                            last_change_map[sel_baliza_id] = {
                                "trama_id": curr_trama_id,
                                "prev_id": prev_trama_id,
                                "hora": item.get("timestamp", ""),
                                "cambio_detectado": diff_res["cambio_detectado"],
                                "resumen_chips": diff_res["resumen_chips"],
                                "total_cambios": len(diff_res["cambios"]),
                            }
                    diff_actual = last_change_map.get(sel_baliza_id)

                    # Auto-OT IoT: solo evaluar si está EN LÍNEA y una sola vez por trama nueva
                    if (es_demo_act or esta_en_linea) and auto_ot_checked.get(sel_baliza_id) != curr_trama_id:
                        auto_ot_checked[sel_baliza_id] = curr_trama_id
                        ot_auto_cod = db.verificar_y_crear_ot_automatica_iot(item, cfg.get("notificaciones_cfg"))
                        if ot_auto_cod:
                            st.session_state["scada_ots_sesion"] = st.session_state.get("scada_ots_sesion", 0) + 1
                            st.warning(f"🤖 **Auto-OT IoT generada:** se creó automáticamente el ticket **{ot_auto_cod}** para **{item['equipo']}**.")

                    # 1. Header con estado real (EN LÍNEA / ALARMA / PAUSADO / SIN CONEXIÓN)
                    header_slot.markdown(
                        _render_scada_header_html(
                            item["estado"],
                            st.session_state.scada_pausado,
                            online=esta_en_linea,
                            texto_edad=conn_info.get("texto_edad", ""),
                            modo_hardware=modo_hw_act,
                        ),
                        unsafe_allow_html=True
                    )

                    # 1b. Aviso prominente de pérdida de conexión (OFFLINE) o banner de nueva lectura con cambios
                    if not es_demo_act and not esta_en_linea:
                        detalle_off = (
                            "Esta lectura es anterior al registro de hora UTC; envía una trama nueva desde el ESP32-S3 para validar la conexión en vivo."
                            if conn_info.get("es_legacy") else
                            f"No se han recibido nuevas lecturas desde <b>{html.escape(conn_info['texto_edad'])}</b> (límite configurado: {conn_info['umbral_seg']} s). Verifica alimentación eléctrica del tablero o cobertura Wi-Fi del ESP32-S3."
                        )
                        st.markdown(_html_compact(f"""
                        <div style="background:#fef2f2; border:1px solid #fca5a5; border-left:4px solid #dc2626; border-radius:12px; padding:12px 16px; margin-bottom:14px;">
                            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                <div style="font-size:0.95rem; font-weight:800; color:#991b1b;">
                                    ⚫ BALIZA SIN CONEXIÓN (OFFLINE) — {html.escape(sel_baliza_id)}
                                </div>
                                <span class="sc-pill-offline scada-mono">{html.escape(conn_info['texto_edad'])}</span>
                            </div>
                            <div style="font-size:12.2px; color:#7f1d1d; margin-top:4px; line-height:1.45;">
                                {detalle_off} Los valores mostrados abajo corresponden a la <b>última lectura recibida</b> (Trama #{curr_trama_id or '-'} • {html.escape(conn_info['hora_trama'])}).
                            </div>
                        </div>
                        """), unsafe_allow_html=True)
                    elif not es_demo_act and diff_actual:
                        if diff_actual.get("cambio_detectado"):
                            chips_html = " ".join(
                                f'<span class="sc-pill-new scada-mono">{html.escape(ch)}</span>'
                                for ch in diff_actual.get("resumen_chips", [])
                            )
                            etq_novedad = "🆕 NUEVA LECTURA DIFERENTE RECIBIDA" if es_trama_recien_llegada else "🔄 ÚLTIMA LECTURA CON CAMBIOS RESPECTO A LA ANTERIOR"
                            st.markdown(_html_compact(f"""
                            <div style="background:#f0f9ff; border:1px solid #7dd3fc; border-left:4px solid #0284c7; border-radius:12px; padding:10px 14px; margin-bottom:14px;">
                                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:6px; margin-bottom:6px;">
                                    <span style="font-size:12px; font-weight:800; color:#0369a1; letter-spacing:0.3px;">
                                        {etq_novedad} — Trama #{diff_actual.get('trama_id')} ({html.escape(diff_actual.get('hora', ''))}) vs. #{diff_actual.get('prev_id')}
                                    </span>
                                    <span class="sc-pill-ok scada-mono">{html.escape(conn_info['texto_edad'])}</span>
                                </div>
                                <div style="display:flex; flex-wrap:wrap; gap:6px;">{chips_html}</div>
                            </div>
                            """), unsafe_allow_html=True)
                        else:
                            st.markdown(_html_compact(f"""
                            <div style="background:#f8fafc; border:1px solid #cbd5e1; border-left:4px solid #10b981; border-radius:10px; padding:8px 14px; margin-bottom:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                <span style="font-size:12px; color:#334155;">
                                    ✓ <b>Trama #{diff_actual.get('trama_id')}</b> ({html.escape(diff_actual.get('hora', ''))}) recibida — lecturas estables sin variación respecto a la trama anterior (#{diff_actual.get('prev_id')}).
                                </span>
                                <span class="sc-pill-ok scada-mono">{html.escape(conn_info['texto_edad'])}</span>
                            </div>
                            """), unsafe_allow_html=True)

                    # 2. Cuadrícula superior 2x2 adaptada al método hardware (Baliza Cableada / EC-Air / Híbrido)
                    st.markdown(
                        _render_scada_top_kpis_html(
                            item, st.session_state.scada_pausado,
                            conn_info=conn_info, modo_hardware=modo_hw_act, baliza_cfg=b_actual
                        ),
                        unsafe_allow_html=True
                    )

                    # 2b. Bloque Nativo de Calidad de Agua EC-Hydro (pH / ORP / Conductividad / TDS / LSI + RSI)
                    if modo_hw_act == "ec_hydro":
                        st.markdown(_render_scada_hydro_html(item, baliza_cfg=b_actual), unsafe_allow_html=True)
                        _render_scada_hydro_info_expanders(item, baliza_cfg=b_actual)

                    # 3. Bloque Eléctrico Trifásico (condicional según checkbox en 📡 Balizas)
                    if mods.get("electrico", True) and modo_hw_act != "ec_hydro":
                        st.markdown(_render_scada_electric_html(item), unsafe_allow_html=True)

                    # 4. Entradas Analógicas 4–20 mA (condicional, con o sin tanque vertical)
                    if mods.get("analogico", False) and modo_hw_act != "ec_hydro":
                        st.markdown(
                            _render_scada_analog_html(item, perfil_cfg, mostrar_tanque=mods.get("tanque", False)),
                            unsafe_allow_html=True
                        )

                    # 5. Temperatura Industrial (RTD PT100 cableada o Motor EC-Air TMP117 + Devanado estimado)
                    if mods.get("rtd", True) and modo_hw_act != "ec_hydro":
                        st.markdown(_render_scada_rtd_html(item, perfil_cfg, modo_hardware=modo_hw_act), unsafe_allow_html=True)

                    # 6. Vibración RMS ISO 20816 (Cableada o Triaxial EC-Air IIS3DWB) + Tarjeta Salud y Espectro EC-Air
                    if mods.get("vibracion", True) and modo_hw_act != "ec_hydro":
                        st.markdown(_render_scada_vib_html(item, modo_hardware=modo_hw_act), unsafe_allow_html=True)
                    if modo_hw_act in ("ec_air", "hibrido"):
                        st.markdown(_render_scada_ec_air_salud_html(item), unsafe_allow_html=True)

                    # 7. Entradas Digitales DI1–DI4 (condicional según checkbox en 📡 Balizas)
                    if mods.get("digital", True) and modo_hw_act != "ec_hydro":
                        st.markdown(_render_scada_digital_html(item, perfil_cfg), unsafe_allow_html=True)

                    # 8. Bus RS-485 Modbus RTU / Telemetría Inalámbrica BLE (en EC-Hydro los datos químicos ya están en su tarjeta dedicada)
                    if mods.get("modbus", False) and modo_hw_act != "ec_hydro":
                        st.markdown(_render_scada_modbus_html(item, perfil_cfg, baliza_cfg=b_actual), unsafe_allow_html=True)

                    # 9. Gráficas en Vivo adaptadas a los módulos activos
                    df_tel = pd.DataFrame(hist)

                    if w_perm.get("iot_graficas", True) and mods.get("electrico", True):
                        with st.container(border=True):
                            sub_corr_live = (
                                "Historial deslizante L1, L2, L3 — modo demo (cada 5 s)"
                                if es_demo_act else (
                                    f"Historial deslizante L1, L2, L3 — última trama: {conn_info['texto_edad']}"
                                    if esta_en_linea else
                                    f"Historial deslizante L1, L2, L3 — SIN CONEXIÓN ({conn_info['texto_edad']})"
                                )
                            )
                            st.markdown(_html_compact(f"""
                            <div class="scada-chart-card" style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:2px;">
                                <div>
                                    <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">Corrientes Trifásicas en Vivo (A)</div>
                                    <div style="font-size:11.8px; color:#64748b;">{html.escape(sub_corr_live)}</div>
                                </div>
                                <span class="sc-pill-slate scada-mono">ATM90E32AS</span>
                            </div>
                            """), unsafe_allow_html=True)
                            st.plotly_chart(
                                charts.plot_corrientes_vivo_scada(df_tel),
                                use_container_width=True,
                                config={"displayModeBar": False}
                            )

                    tiene_ana = mods.get("analogico", False)
                    tiene_vib = mods.get("vibracion", True)
                    if w_perm.get("iot_graficas", True) and (tiene_ana or tiene_vib):
                        ai1_cfg = perfil_cfg["ai"]["ai1"]
                        fig_g2 = charts.plot_proceso_vs_vibracion_scada(df_tel, perfil_cfg)
                        if tiene_ana and tiene_vib:
                            titulo_g2 = f"{ai1_cfg['label']} ({ai1_cfg['unit']}) vs. Vibración RMS (mm/s)"
                            sub_g2 = "Correlación en vivo de variable crítica de proceso y salud mecánica"
                            badge_g2 = "Doble Eje"
                        elif tiene_vib:
                            titulo_g2 = "Vibración RMS en Vivo (mm/s — ISO 20816)"
                            sub_g2 = "Tendencia deslizante de salud mecánica en carcasa y rodamientos"
                            badge_g2 = "ISO 20816"
                            trace_vib = fig_g2.data[1]
                            trace_vib.yaxis = "y"
                            fig_g2.data = (trace_vib,)
                            fig_g2.update_layout(
                                yaxis=dict(title=dict(text="<b>Vibración (mm/s)</b>", font=dict(color="#e11d48", size=11)), range=[0, 10], showgrid=True, gridcolor="#e2e8f0", tickfont=dict(color="#e11d48", size=10.5)),
                                yaxis2=dict(visible=False)
                            )
                        else:
                            titulo_g2 = f"{ai1_cfg['label']} ({ai1_cfg['unit']}) en Vivo"
                            sub_g2 = "Tendencia deslizante del canal principal 4–20 mA (ADS1115)"
                            badge_g2 = "4–20 mA"
                            fig_g2.data = (fig_g2.data[0],)
                            fig_g2.update_layout(yaxis2=dict(visible=False))

                        with st.container(border=True):
                            st.markdown(_html_compact(f"""
                            <div class="scada-chart-card" style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:2px;">
                                <div>
                                    <div style="font-size:1.05rem; font-weight:800; color:#0f172a;">{titulo_g2}</div>
                                    <div style="font-size:11.8px; color:#64748b;">{sub_g2}</div>
                                </div>
                                <span class="sc-pill-slate scada-mono">{badge_g2}</span>
                            </div>
                            """), unsafe_allow_html=True)
                            st.plotly_chart(
                                fig_g2,
                                use_container_width=True,
                                config={"displayModeBar": False}
                            )

                    # 10. Tarjeta de Diagnóstico Automático + Botón Crear Orden de Trabajo
                    alertas = item.get("alertas") or []
                    es_alarma = item["estado"] == "ALARMA"
                    es_adv = item["estado"] == "ADVERTENCIA"
                    ots_cnt = st.session_state.get("scada_ots_sesion", 0)

                    mod_desc_list = []
                    if mods.get("electrico", True):
                        mod_desc_list.append("canales eléctricos (ATM90E32AS)")
                    if mods.get("analogico", False):
                        mod_desc_list.append("lazos 4–20 mA")
                    if mods.get("rtd", True):
                        mod_desc_list.append("sondas PT100")
                    if mods.get("vibracion", True):
                        mod_desc_list.append("vibración ISO 20816")
                    if mods.get("modbus", False):
                        mod_desc_list.append("bus RS-485")
                    resumen_mods = ", ".join(mod_desc_list) if mod_desc_list else "sensores internos del tablero (SHT40)"

                    if not es_demo_act and not esta_en_linea:
                        icon_bg, icon_bd, icon_col = "#f1f5f9", "#94a3b8", "#334155"
                        svg_diag = '<line x1="1" y1="1" x2="23" y2="23"></line><path d="M16.72 11.06A10.94 10.94 0 0 1 19 12.55"></path><path d="M5 12.55a10.94 10.94 0 0 1 5.17-2.39"></path><path d="M10.71 5.05A16 16 0 0 1 22.58 9"></path><path d="M1.42 9a15.91 15.91 0 0 1 4.7-2.88"></path><line x1="12" y1="20" x2="12.01" y2="20"></line>'
                        diag_titulo = f"Pérdida de Comunicación (OFFLINE) — {item['equipo']}"
                        ult_al = (" | Últimas alertas registradas: " + " • ".join(alertas)) if alertas else ""
                        diag_desc = f"Sin datos nuevos desde {conn_info['texto_edad']} (última trama #{curr_trama_id or '-'} a las {conn_info['hora_trama']}). Revisa alimentación del tablero o enlace Wi-Fi del ESP32-S3.{ult_al}"
                    elif es_alarma:
                        icon_bg, icon_bd, icon_col = "#fef2f2", "#fecaca", "#dc2626"
                        svg_diag = '<circle cx="12" cy="12" r="10"></circle><line x1="12" y1="8" x2="12" y2="12"></line><line x1="12" y1="16" x2="12.01" y2="16"></line>'
                        diag_titulo = f"Falla Crítica Detectada — {item['equipo']}"
                        diag_desc = " • ".join(alertas)
                    elif es_adv:
                        icon_bg, icon_bd, icon_col = "#fffbeb", "#fde68a", "#d97706"
                        svg_diag = '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line>'
                        diag_titulo = f"Advertencia Operativa — {item['equipo']}"
                        diag_desc = " • ".join(alertas)
                    else:
                        icon_bg, icon_bd, icon_col = "#ecfdf5", "#a7f3d0", "#059669"
                        svg_diag = '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline>'
                        diag_titulo = f"Diagnóstico estable — {item['equipo']}"
                        diag_desc = f"Todos los módulos activos ({resumen_mods}) operan en rangos seguros. Horómetro sincronizado con el PMP."

                    with st.container(border=True):
                        st.markdown('<div class="scada-ot-box"></div>', unsafe_allow_html=True)
                        d_left, d_right = st.columns([1.65, 1.15], vertical_alignment="center")
                        with d_left:
                            st.markdown(_html_compact(f"""
                            <div style="display:flex; align-items:flex-start; gap:14px;">
                                <div style="width:42px; height:42px; border-radius:11px; flex-shrink:0; background:{icon_bg}; border:1px solid {icon_bd}; display:flex; align-items:center; justify-content:center;">
                                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="{icon_col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{svg_diag}</svg>
                                </div>
                                <div>
                                    <div class="scada-mono" style="font-size:11px; font-weight:800; color:#0284c7; letter-spacing:0.6px; margin-bottom:5px;">
                                        DIAGNÓSTICO AUTOMÁTICO • PORTAL DE MANTENIMIENTO
                                    </div>
                                    <span class="sc-pill-slate scada-mono" style="margin-bottom:8px;">{ots_cnt} OTs creadas en sesión</span>
                                    <div style="font-size:1.05rem; font-weight:800; color:#0f172a; margin:6px 0 5px 0;">{diag_titulo}</div>
                                    <div style="font-size:12.5px; color:#475569; line-height:1.5;">{diag_desc}</div>
                                </div>
                            </div>
                            """), unsafe_allow_html=True)

                        with d_right:
                            if w_perm.get("iot_crear_ot", True) and st.button("＋  Crear Orden de Trabajo / Solicitud de Mantenimiento", type="primary", use_container_width=True, key="btn_scada_crear_ot"):
                                st.session_state["scada_ot_payload"] = (item, perfil_cfg, mods, modo_hw_act)
                                st.session_state["scada_ot_modal_open"] = True
                                st.rerun(scope="app")

                    # 11. Pie técnico adaptado al método hardware activo
                    if modo_hw_act == "ec_hydro":
                        hw_footer_txt = "Hardware: Transmisor Calidad de Agua EC-Hydro (Raytac MDBT50-512K BLE 5.0 + 3 Islas Aisladas pH/ORP/EC + PT1000 + LSI)"
                    elif modo_hw_act == "ec_air":
                        hw_footer_txt = "Hardware: Sensor Inalámbrico EC-Air SW 41 mm (Raytac MDBT50-512K BLE 5.0 + IIS3DWB + TMP117 + ER14250)"
                    elif modo_hw_act == "hibrido":
                        hw_footer_txt = "Hardware Híbrido: Baliza B3P-UNI Rev. 2.1 (Tablero ESP32-S3) + Sensor EC-Air BLE 5.0 (Vibración y Temp. Motor)"
                    else:
                        hw_footer_txt = "Hardware: Baliza Universal B3P-UNI Rev. 2.1 (ESP32-S3 + ATM90E32AS + ADS1115 + MAX31865 + SHT40)"
                    st.markdown(_html_compact(f"""
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; border-top:1px solid #e2e8f0; margin-top:14px; padding-top:12px; font-size:11px; color:#64748b;">
                        <span>Energy &amp; Control — Plataforma de Telemetría IoT Industrial &amp; Gestión de Mantenimiento</span>
                        <span class="scada-mono">{hw_footer_txt}</span>
                    </div>
                    """), unsafe_allow_html=True)

                render_scada_live_body()

                # Abrir diálogo de OT fuera del fragment
                if st.session_state.get("scada_ot_modal_open") and st.session_state.get("scada_ot_payload"):
                    pl_ot = st.session_state["scada_ot_payload"]
                    eq_p, perf_p, mods_p = pl_ot[0], pl_ot[1], pl_ot[2]
                    mh_p = pl_ot[3] if len(pl_ot) > 3 else "baliza_cableada"
                    modal_crear_ot_scada(eq_p, perf_p, user, modulos=mods_p, modo_hardware=mh_p)


    # ==========================================================
    # PESTAÑA 8: CENTRO DE ALARMAS, DESPACHO 48H Y CONFIG. AUTO-OT
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[7]:
        ver_al_act = w_perm.get("al_activas", True)
        ver_al_mttr = w_perm.get("al_mttr", True)
        ver_al_hist = w_perm.get("al_historial", True)
        ver_al_not = w_perm.get("auto_notifs", True)

        if st.session_state.get("alarmas_feedback_msg"):
            st.success(st.session_state.pop("alarmas_feedback_msg"))
        if st.session_state.get("alarmas_error_msg"):
            st.error(st.session_state.pop("alarmas_error_msg"))

        tiene_bloque_alarmas = any([ver_al_act, ver_al_mttr, ver_al_hist])
        if not tiene_bloque_alarmas and not ver_al_not:
            st.info("🔒 Todas las secciones de esta pestaña fueron ocultadas por el Administrador.")
        else:
            def _render_centro_alarmas_operativo():
                alertas_all_live = db.get_alertas_automaticas_live(solo_activas=False, limite=150)
                alertas_activas_all = [a for a in alertas_all_live if a.get("estado") == "Activa"]
                alertas_atendidas_all = [a for a in alertas_all_live if a.get("estado") != "Activa"]
                n_crit_al = sum(1 for a in alertas_activas_all if a.get("severidad") == "Alta")
                n_warn_al = len(alertas_activas_all) - n_crit_al

                meta_g_al = db.get_meta_mttr("GLOBAL")
                escalados_al = db.detectar_escalamientos_mttr(horas_limite=meta_g_al)

                # KPIs superiores del Centro de Alarmas
                ak1, ak2, ak3, ak4 = st.columns(4)
                ak1.metric("🚨 Alarmas Activas", len(alertas_activas_all), "Pendientes de atención")
                ak2.metric("🔴 Severidad Crítica", n_crit_al, "Prioridad inmediata")
                ak3.metric("🟡 Advertencias", n_warn_al, "Seguimiento operativo")
                ak4.metric("⏱️ Tickets > Meta MTTR", len(escalados_al), f"Límite: {meta_g_al} hrs")

                if ver_al_act:
                    st.divider()
                    st.subheader(f"🔔 Centro de Alertas Activas ({len(alertas_activas_all)})")

                    tipos_disp = ["Todos"] + sorted(list({str(a.get("tipo") or "General") for a in alertas_activas_all}))
                    af1, af2, af3, af4 = st.columns([1.0, 1.1, 1.5, 1.1], vertical_alignment="bottom")
                    flt_sev = af1.selectbox("Severidad", ["Todas", "Alta", "Media"], format_func=lambda x: "Todas" if x == "Todas" else ("🔴 Crítica (Alta)" if x == "Alta" else "🟡 Advertencia (Media)"), key="al_flt_sev")
                    flt_tipo = af2.selectbox("Origen / Tipo", tipos_disp, key="al_flt_tipo")
                    flt_busq = af3.text_input("Buscar equipo, ticket o detalle", placeholder="Ej. Bomba #3, TKT-005, Vibración...", key="al_flt_busq").strip().lower()

                    if can_close_tickets and alertas_activas_all:
                        if af4.button("✅ Atender Todas", use_container_width=True, key="btn_al_ack_all", help="Marca como atendidas todas las alertas que coincidan con el filtro actual"):
                            n_cerr = db.marcar_todas_alertas_atendidas(tipo=flt_tipo, severidad=flt_sev)
                            st.session_state["alarmas_feedback_msg"] = f"✅ Se marcaron **{n_cerr}** alerta(s) como atendidas."
                            st.rerun()

                    alertas_filtradas = []
                    for al in alertas_activas_all:
                        if flt_sev != "Todas" and al.get("severidad") != flt_sev:
                            continue
                        if flt_tipo != "Todos" and al.get("tipo") != flt_tipo:
                            continue
                        if flt_busq:
                            blob_al = f"{al.get('tipo','')} {al.get('titulo','')} {al.get('detalle','')} {al.get('referencia','')}".lower()
                            if flt_busq not in blob_al:
                                continue
                        alertas_filtradas.append(al)

                    if alertas_filtradas:
                        abiertos_cods_al = {t["codigo"].upper() for t in db.get_tickets_abiertos_live()}
                        for al in alertas_filtradas:
                            es_alta = (al.get("severidad") == "Alta")
                            borde_c = "#dc2626" if es_alta else "#f59e0b"
                            bg_badge = "#fee2e2" if es_alta else "#fef3c7"
                            fg_badge = "#991b1b" if es_alta else "#92400e"
                            lbl_sev = "🔴 CRÍTICA" if es_alta else "🟡 ADVERTENCIA"
                            ref_str = str(al.get("referencia") or "").strip().upper()
                            tiene_tkt_abierto = ref_str.startswith("TKT-") and ref_str in abiertos_cods_al

                            st.markdown(_html_compact(f"""
                            <div style="background:#ffffff; border:1px solid #e2e8f0; border-left:5px solid {borde_c};
                                        border-radius:12px; padding:12px 16px; margin-bottom:6px; box-shadow:0 2px 6px rgba(15,23,42,0.04);">
                                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                                    <div style="font-size:14px; font-weight:800; color:#0f172a;">
                                        {html.escape(str(al.get('titulo') or ''))}
                                    </div>
                                    <div style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
                                        <span style="background:{bg_badge}; color:{fg_badge}; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:800;">{lbl_sev}</span>
                                        <span style="background:#e0f2fe; color:#0369a1; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700;">{html.escape(str(al.get('tipo') or 'Sistema'))}</span>
                                        <span class="scada-mono" style="font-size:11px; color:#64748b;">🕒 {html.escape(str(al.get('timestamp') or ''))}</span>
                                    </div>
                                </div>
                                <div style="font-size:12.6px; color:#475569; margin-top:6px; line-height:1.45;">
                                    {html.escape(str(al.get('detalle') or ''))}
                                </div>
                            </div>
                            """), unsafe_allow_html=True)

                            if can_close_tickets:
                                if tiene_tkt_abierto:
                                    bc_1, bc_2, _ = st.columns([1.2, 1.0, 2.2])
                                    if bc_1.button(f"📋 Atender {ref_str}", type="primary", key=f"al_go_tkt_{al['id']}", use_container_width=True):
                                        st.session_state["prefill_cierre_ticket_code"] = ref_str
                                        st.session_state.seccion_activa = SECCIONES_MENU[0]
                                        st.rerun()
                                    if bc_2.button("✅ Atendida", key=f"al_ack_{al['id']}", use_container_width=True):
                                        db.marcar_alerta_atendida(al["id"])
                                        st.rerun()
                                else:
                                    bc_1, _ = st.columns([1.0, 3.4])
                                    if bc_1.button("✅ Atendida", key=f"al_ack_{al['id']}", use_container_width=True):
                                        db.marcar_alerta_atendida(al["id"])
                                        st.rerun()
                    else:
                        st.success("✅ No hay alarmas activas pendientes con los filtros seleccionados. Toda la planta opera sin alertas abiertas.")

                if ver_al_mttr:
                    st.divider()
                    st.subheader(f"⏱️ Escalamiento Automático MTTR (Tickets Abiertos > {meta_g_al} hrs)")
                    notif_cfg_al = cfg.get("notificaciones_cfg") or {}
                    if escalados_al:
                        st.error(f"⚠️ **{len(escalados_al)} ticket(s) abierto(s)** superan la Meta MTTR global de **{meta_g_al} hrs**:")
                        df_esc_al = pd.DataFrame(escalados_al)
                        df_esc_al.columns = ["Código", "Área", "Equipo", "Tipo", "Horas Abierto", "Límite (h)", "Solicitante"]
                        _render_tabla_industrial(df_esc_al, center_cols=["Código", "Tipo", "Horas Abierto", "Límite (h)"], max_height=240)
                        txt_esc_al = "🚨 ESCALAMIENTO MTTR — Tickets vencidos:\n" + "\n".join(
                            f"• {e['codigo']} ({e['area']} - {e['equipo']}): {e['horas_abierto']}h abierto (meta {e['limite_hrs']}h)"
                            for e in escalados_al
                        )
                        es1, es2 = st.columns(2)
                        es1.link_button("💬 Escalar por WhatsApp", f"https://wa.me/?text={urllib.parse.quote(txt_esc_al)}", use_container_width=True)
                        if es2.button("📧 Escalar a Supervisión (SMTP)", use_container_width=True, key="btn_esc_smtp_alarm_tab"):
                            ok_es, msg_es = db.enviar_correo_smtp(
                                notif_cfg_al, notif_cfg_al.get("correo_supervision", ""),
                                f"ESCALAMIENTO MTTR ({len(escalados_al)} tickets vencidos)", txt_esc_al
                            )
                            st.session_state["alarmas_feedback_msg" if ok_es else "alarmas_error_msg"] = msg_es
                            st.rerun()
                    else:
                        st.success(f"✅ Ningún ticket abierto supera actualmente la Meta MTTR de **{meta_g_al} hrs**.")

                if ver_al_hist:
                    st.divider()
                    with st.expander(f"📜 Historial de Alertas Atendidas ({len(alertas_atendidas_all)})", expanded=False):
                        if alertas_atendidas_all:
                            df_al_h = pd.DataFrame([
                                {
                                    "Fecha / Hora": a.get("timestamp", ""),
                                    "Severidad": "🔴 Alta" if a.get("severidad") == "Alta" else "🟡 Media",
                                    "Origen": a.get("tipo", ""),
                                    "Referencia": a.get("referencia", ""),
                                    "Título": a.get("titulo", ""),
                                    "Detalle": a.get("detalle", ""),
                                }
                                for a in alertas_atendidas_all[:60]
                            ])
                            _render_tabla_industrial(df_al_h, center_cols=["Fecha / Hora", "Severidad", "Origen", "Referencia"], max_height=320)
                        else:
                            st.info("Todavía no hay alertas atendidas en el historial.")

            def _render_despacho_y_auto_ot():
                notif_cfg = cfg.get("notificaciones_cfg") or {}
                cur_y_n = str(datetime.now().year)
                cur_m_n = logic.NOMBRES_MESES[datetime.now().month - 1]

                st.markdown("#### 📨 Despacho Automático de Aviso a Producción (Próximas 48h / Semana)")
                dp1, dp2 = st.columns([2.2, 1.0], vertical_alignment="center")
                dp1.caption("Genera automáticamente la lista de equipos agendados próximos a mantenimiento para enviar a Producción por WhatsApp, Correo o Telegram.")
                dias_aviso = dp2.selectbox("Ventana de aviso", [2, 3, 7], format_func=lambda d: f"Próximas {d*24} horas ({d} días)", key="desp_dias_sel")

                res_48 = db.generar_resumen_despacho_48h(cur_y_n, cur_m_n, dias_adelante=int(dias_aviso))
                st.text_area("Mensaje listo para despachar a Producción", value=res_48["texto"], height=145, key="txt_despacho_48h")

                wa_url = f"https://wa.me/?text={urllib.parse.quote(res_48['texto'])}"
                db_c1, db_c2, db_c3 = st.columns(3)
                db_c1.link_button("💬 Abrir en WhatsApp", wa_url, use_container_width=True)
                if db_c2.button("📧 Enviar por Correo (SMTP)", use_container_width=True, key="btn_send_48_smtp"):
                    ok_e, msg_e = db.enviar_correo_smtp(
                        notif_cfg, notif_cfg.get("correo_produccion", ""),
                        f"Aviso Preventivo Mantenimiento ({cur_m_n} {cur_y_n})", res_48["texto"]
                    )
                    st.session_state["alarmas_feedback_msg" if ok_e else "alarmas_error_msg"] = msg_e
                    st.rerun()
                if db_c3.button("✈️ Enviar por Telegram", use_container_width=True, key="btn_send_48_tg"):
                    ok_tg, msg_tg = db.enviar_mensaje_telegram(
                        notif_cfg.get("telegram_token", ""), notif_cfg.get("telegram_chat_id", ""), res_48["texto"]
                    )
                    st.session_state["alarmas_feedback_msg" if ok_tg else "alarmas_error_msg"] = msg_tg
                    st.rerun()

                if is_admin:
                    st.divider()
                    with st.expander("⚙️ Configuración de Canales (SMTP / Telegram) y Reglas Auto-OT IoT", expanded=True):
                        nc1, nc2, nc3 = st.columns(3)
                        auto_iot_al = nc1.checkbox("🤖 Auto-OT al entrar Baliza en ALARMA", value=bool(notif_cfg.get("auto_ot_iot_alarma", False)), key="cfg_auto_iot_al")
                        auto_iot_pm = nc2.checkbox("⏱️ Auto-OT al superar % Horómetro PM", value=bool(notif_cfg.get("auto_ot_iot_horometro", False)), key="cfg_auto_iot_pm")
                        auto_iot_pct = nc3.number_input("Umbral Horómetro (%)", min_value=50.0, max_value=100.0, value=float(notif_cfg.get("auto_ot_iot_horometro_pct", 90.0)), step=5.0, key="cfg_auto_iot_pct")

                        st.markdown("**Correo Saliente (SMTP):**")
                        sm1, sm2, sm3, sm4 = st.columns([1.4, 0.7, 1.3, 1.2])
                        s_host = sm1.text_input("Servidor SMTP", value=notif_cfg.get("smtp_host", "smtp.gmail.com"), key="cfg_smtp_h")
                        s_port = sm2.number_input("Puerto", min_value=25, max_value=65535, value=int(notif_cfg.get("smtp_port", 587)), key="cfg_smtp_p")
                        s_user = sm3.text_input("Correo remitente", value=notif_cfg.get("smtp_user", ""), key="cfg_smtp_u")
                        s_pass = sm4.text_input("Contraseña / App Password", value=notif_cfg.get("smtp_pass", ""), type="password", key="cfg_smtp_pw")
                        sm5, sm6 = st.columns(2)
                        s_prod = sm5.text_input("Correos Producción (separados por coma)", value=notif_cfg.get("correo_produccion", ""), key="cfg_c_prod")
                        s_sup = sm6.text_input("Correos Supervisión / Escalamiento", value=notif_cfg.get("correo_supervision", ""), key="cfg_c_sup")

                        st.markdown("**Telegram Bot (Opcional):**")
                        tg1, tg2 = st.columns(2)
                        t_tok = tg1.text_input("Bot Token", value=notif_cfg.get("telegram_token", ""), type="password", key="cfg_tg_tok")
                        t_cid = tg2.text_input("Chat ID / Grupo", value=notif_cfg.get("telegram_chat_id", ""), key="cfg_tg_cid")

                        if st.button("💾 Guardar Configuración de Notificaciones y Auto-OT", type="primary", use_container_width=True, key="btn_save_notif_cfg"):
                            cfg["notificaciones_cfg"] = {
                                "auto_ot_iot_alarma": bool(auto_iot_al),
                                "auto_ot_iot_horometro": bool(auto_iot_pm),
                                "auto_ot_iot_horometro_pct": float(auto_iot_pct),
                                "smtp_host": s_host.strip(),
                                "smtp_port": int(s_port),
                                "smtp_user": s_user.strip(),
                                "smtp_pass": s_pass.strip(),
                                "correo_produccion": s_prod.strip(),
                                "correo_supervision": s_sup.strip(),
                                "telegram_token": t_tok.strip(),
                                "telegram_chat_id": t_cid.strip(),
                            }
                            db.save_config(cfg)
                            st.session_state["alarmas_feedback_msg"] = "✅ Configuración de canales y reglas Auto-OT IoT guardada."
                            st.rerun()

            if tiene_bloque_alarmas and ver_al_not:
                t_al_1, t_al_2 = st.tabs([
                    "🚨 Alarmas Activas y Escalamiento MTTR",
                    "📨 Despacho 48h y Config. Auto-OT",
                ])
                with t_al_1:
                    _render_centro_alarmas_operativo()
                with t_al_2:
                    _render_despacho_y_auto_ot()
            elif tiene_bloque_alarmas:
                _render_centro_alarmas_operativo()
            else:
                _render_despacho_y_auto_ot()

    # ==========================================================
    # PESTAÑA 9: ALMACÉN DE REPUESTOS CRÍTICOS Y KITS PM
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[8]:
        ver_a_rep = w_perm.get("auto_repuestos", True)
        ver_rep_kits = w_perm.get("rep_kits_faltantes", True)
        ver_rep_mov = w_perm.get("rep_movimientos_form", True)
        ver_rep_hist = w_perm.get("rep_historial_movs", True)
        ver_rep_exp = bool(w_perm.get("rep_exportar", True) and allow_export_global)

        if st.session_state.get("auto_feedback_msg"):
            st.success(st.session_state.pop("auto_feedback_msg"))
        if st.session_state.get("auto_error_msg"):
            st.error(st.session_state.pop("auto_error_msg"))

        if not any([ver_a_rep, ver_rep_kits, ver_rep_mov, ver_rep_hist]):
            st.info("🔒 Esta sección fue ocultada por el Administrador.")
        else:
            st.subheader("📦 Repuestos Críticos, Kits PM y Requisición")
            repuestos_all = db.get_repuestos_inventario()
            reps_bajos = [r for r in repuestos_all if r["stock_actual"] <= r["stock_minimo"]]
            val_inv = sum(r["stock_actual"] * r["costo_unitario"] for r in repuestos_all)

            n_tot_rep = len(repuestos_all)
            n_baj_rep = len(reps_bajos)
            n_opt_rep = n_tot_rep - n_baj_rep
            rep_kpis = [
                (
                    "Total Repuestos",
                    f"{n_tot_rep}",
                    "Ítems en almacén",
                    "#0284c7",
                    "#475569",
                    "transparent",
                ),
                (
                    "Stock Óptimo",
                    f"{n_opt_rep}",
                    "Por encima del mínimo",
                    "#059669",
                    "#047857",
                    "transparent",
                ),
                (
                    "Stock Bajo / Crítico",
                    f"{n_baj_rep}",
                    "↑ Requieren compra" if n_baj_rep > 0 else "✓ Al día",
                    "#dc2626" if n_baj_rep > 0 else "#059669",
                    "#b91c1c" if n_baj_rep > 0 else "#047857",
                    "#fef2f2" if n_baj_rep > 0 else "#ecfdf5",
                ),
                (
                    "Valor Inventario Est.",
                    f"${val_inv:,.2f}",
                    "Valor total en stock",
                    "#0f294a",
                    "#475569",
                    "transparent",
                ),
            ]
            rep_cards_html = []
            for lbl_r, val_r, sub_r, top_c, sub_c, sub_bg in rep_kpis:
                if sub_bg != "transparent":
                    sub_html = (
                        f'<span style="display:inline-block; background:{sub_bg}; color:{sub_c}; '
                        f'padding:2px 9px; border-radius:999px; font-size:0.75rem; font-weight:700;">'
                        f'{html.escape(sub_r)}</span>'
                    )
                else:
                    sub_html = (
                        f'<span style="color:{sub_c}; font-size:0.76rem; font-weight:600;">'
                        f'{html.escape(sub_r)}</span>'
                    )
                rep_cards_html.append(
                    f'<div style="background:#ffffff; border:1px solid #e2e8f0; border-top:3px solid {top_c}; '
                    f'border-radius:12px; padding:14px 16px; box-shadow:0 2px 8px rgba(15,23,42,0.04); '
                    f'display:flex; flex-direction:column; justify-content:space-between; min-height:112px;">'
                    f'<div style="color:#475569; font-size:0.82rem; font-weight:600; margin-bottom:6px;">{html.escape(lbl_r)}</div>'
                    f'<div style="color:#0f172a; font-size:clamp(1.25rem, 1.75vw, 1.7rem); font-weight:800; line-height:1.15; white-space:nowrap;">{html.escape(val_r)}</div>'
                    f'<div style="margin-top:8px;">{sub_html}</div>'
                    f'</div>'
                )
            st.markdown(
                f'<div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(195px, 1fr)); '
                f'gap:12px; align-items:stretch; margin:6px 0 14px 0;">{"".join(rep_cards_html)}</div>',
                unsafe_allow_html=True,
            )

            # Requisición Automática de Compra (Excel + PDF)
            if reps_bajos and ver_rep_exp:
                st.warning(f"⚠️ **{len(reps_bajos)} repuesto(s) en stock mínimo o agotados.** Genera la Requisición Automática de Compra en un clic:")
                rq1, rq2 = st.columns(2)
                rq1.download_button(
                    f"📥 Descargar Requisición Excel ({len(reps_bajos)} ítems).xlsx",
                    data=charts.build_excel_requisicion_repuestos(reps_bajos),
                    file_name=f"Requisicion_Repuestos_{datetime.now().strftime('%Y%m%d')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                    use_container_width=True,
                    key="dl_req_xlsx"
                )
                rq2.download_button(
                    f"📄 Descargar Requisición PDF ({len(reps_bajos)} ítems).pdf",
                    data=charts.build_pdf_requisicion_compra(reps_bajos),
                    file_name=f"Requisicion_Repuestos_{datetime.now().strftime('%Y%m%d')}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                    key="dl_req_pdf"
                )

            # Alerta de Kits faltantes para PMs del mes actual
            cur_y_rep = str(datetime.now().year)
            cur_m_rep = logic.NOMBRES_MESES[datetime.now().month - 1]
            kits_m = db.verificar_kits_pm_proximos(cur_y_rep, cur_m_rep)
            if ver_rep_kits and kits_m:
                with st.expander(f"⚠️ Kits PM con Repuestos Faltantes para {cur_m_rep} {cur_y_rep} ({len(kits_m)})", expanded=True):
                    df_km = pd.DataFrame(kits_m)[["fecha_programada", "equipo", "tipo_pm", "repuesto", "stock_actual", "stock_minimo", "estado"]]
                    df_km.columns = ["Fecha PM", "Equipo", "Tipo PM", "Repuesto Asociado", "Actual", "Mínimo", "Estado"]
                    _render_tabla_industrial(df_km, center_cols=["Fecha PM", "Tipo PM", "Actual", "Mínimo", "Estado"], max_height=220)

            # Tabla de Inventario
            if ver_a_rep and repuestos_all:
                df_rep = pd.DataFrame([
                    {
                        "Código": r["codigo"], "Repuesto": r["nombre"], "Categoría": r["categoria"],
                        "Stock": f"{r['stock_actual']:g} {r['unidad']}", "Mínimo": f"{r['stock_minimo']:g}",
                        "Estado": r["estado_stock"], "Costo ($)": f"${r['costo_unitario']:,.2f}",
                        "Ubicación": r["ubicacion"], "Equipos / Códigos": r["equipos_asociados"],
                    }
                    for r in repuestos_all
                ])
                _render_tabla_industrial(df_rep, center_cols=["Código", "Stock", "Mínimo", "Estado", "Costo ($)"], max_height=340)

            # Movimientos rápidos (Ingreso / Consumo)
            if ver_rep_mov and can_close_tickets and repuestos_all:
                with st.expander("🔄 Registrar Ingreso (Compra) o Consumo Rápido", expanded=False):
                    map_r_mv = {f"{r['codigo']} — {r['nombre']} (Stock: {r['stock_actual']:g} {r['unidad']})": r for r in repuestos_all}
                    rm1, rm2, rm3, rm4 = st.columns([2.0, 0.9, 0.8, 1.3])
                    r_mv_lbl = rm1.selectbox("Repuesto", list(map_r_mv.keys()), key="rep_mv_sel")
                    r_mv_tipo = rm2.selectbox("Movimiento", ["Entrada (+)", "Consumo (-)"], key="rep_mv_tipo")
                    r_mv_qty = rm3.number_input("Cantidad", min_value=0.5, value=1.0, step=1.0, key="rep_mv_qty")
                    r_mv_nota = rm4.text_input("Nota / OT", placeholder="Ej. Compra OC-44 / TKT-012", key="rep_mv_nota")
                    if st.button("✅ Aplicar Movimiento de Stock", type="primary", use_container_width=True, key="btn_apply_rep_mv"):
                        r_sel_m = map_r_mv[r_mv_lbl]
                        if r_mv_tipo.startswith("Entrada"):
                            ok_rm, msg_rm = db.registrar_entrada_repuesto(r_sel_m["id"], float(r_mv_qty), user["name"], r_mv_nota or "Reposición")
                        else:
                            ok_rm, msg_rm, _ = db.registrar_consumo_repuesto(r_sel_m["id"], float(r_mv_qty), r_mv_nota, "", user["name"], "Consumo directo")
                        st.session_state["auto_feedback_msg" if ok_rm else "auto_error_msg"] = msg_rm
                        st.rerun()

            # Alta de nuevo repuesto (Admin)
            if ver_rep_mov and is_admin:
                with st.expander("➕ Agregar Nuevo Repuesto Crítico al Inventario", expanded=False):
                    nr1, nr2, nr3, nr4 = st.columns([1.0, 1.8, 1.1, 0.7])
                    n_cod = nr1.text_input("Código *", placeholder="Ej. REP-ROD-002", key="nr_cod")
                    n_nom = nr2.text_input("Descripción *", placeholder="Ej. Rodamiento 6205-2RS", key="nr_nom")
                    n_cat = nr3.text_input("Categoría", value="Mecánica", key="nr_cat")
                    n_und = nr4.text_input("Unidad", value="Und", key="nr_und")
                    nr5, nr6, nr7, nr8 = st.columns(4)
                    n_stk = nr5.number_input("Stock Actual", min_value=0.0, value=4.0, step=1.0, key="nr_stk")
                    n_min = nr6.number_input("Stock Mínimo", min_value=0.0, value=2.0, step=1.0, key="nr_min")
                    n_cos = nr7.number_input("Costo Unit. ($)", min_value=0.0, value=25.0, step=1.0, key="nr_cos")
                    n_ubi = nr8.text_input("Ubicación", value="Almacén Mant.", key="nr_ubi")
                    nr9, nr10 = st.columns([2.0, 1.0])
                    n_eqs = nr9.text_input("Códigos/Nombres de Equipos Asociados (separados por coma)", placeholder="Ej. BOM-01, CMP-01", key="nr_eqs")
                    n_frq = nr10.text_input("Frecuencias PM", value="M,T,S,A", key="nr_frq")
                    if st.button("💾 Guardar Repuesto", type="primary", use_container_width=True, key="btn_save_new_rep"):
                        ok_nr, msg_nr = db.save_repuesto_inventario({
                            "codigo": n_cod, "nombre": n_nom, "categoria": n_cat, "unidad": n_und,
                            "stock_actual": n_stk, "stock_minimo": n_min, "costo_unitario": n_cos,
                            "ubicacion": n_ubi, "equipos_asociados": n_eqs, "frecuencias_pm": n_frq
                        })
                        st.session_state["auto_feedback_msg" if ok_nr else "auto_error_msg"] = msg_nr
                        st.rerun()

            movs_r = db.get_repuestos_movimientos(limite=30) if ver_rep_hist else []
            if ver_rep_hist and movs_r:
                with st.expander(f"📜 Historial Reciente de Movimientos ({len(movs_r)})", expanded=False):
                    df_mv = pd.DataFrame([
                        {"Fecha": m["fecha"], "Tipo": m["tipo"], "Código": m["codigo_repuesto"], "Repuesto": m["nombre_repuesto"],
                         "Cant.": m["cantidad"], "OT / Ref.": m["referencia_ot"], "Equipo": m["equipo"], "Usuario": m["usuario"]}
                        for m in movs_r
                    ])
                    _render_tabla_industrial(df_mv, center_cols=["Fecha", "Tipo", "Código", "Cant.", "OT / Ref."], max_height=240)

    # ==========================================================
    # PESTAÑA 10: KPIs ÓSMOSIS BWT (kWh/m³, WCF Y FOULING RATE)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[9]:
        with _bloquear_download_buttons_si(not allow_export_global):
            modulo_kpi_osmosis.render_kpi_osmosis_tab(db)

    # ==========================================================
    # PESTAÑA 11: CONTROL QUÍMICO LAZO CERRADO (EC-HYDRO + EC-DOSE)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[10]:
        with _bloquear_download_buttons_si(not allow_export_global):
            modulo_hydro_dose.render_hydro_dose_tab(db)

    # ==========================================================
    # PESTAÑA 12: CONTROL DE PERSONAL DE MANTENIMIENTO (TÉCNICOS)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[11]:
        modulo_control_personal.render_control_personal_tab(
            db, logic, charts_module=charts, is_admin=is_admin, user=user, w_perm=w_perm
        )

    # ==========================================================
    # PESTAÑA 13: CONTROL DE COSTOS Y PRESUPUESTO
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[12]:
        modulo_control_costos.render_control_costos_tab(
            db, logic, charts_module=charts, is_admin=is_admin, can_edit=can_close_tickets, user=user, w_perm=w_perm
        )

    # ==========================================================
    # PESTAÑA 14: CONTROL DE MÁQUINAS (CON ÁRBOL DE EQUIPOS Y HORAS/KM)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[13]:
        modulo_control_maquinas.render_control_maquinas_tab(
            db, logic, charts_module=charts, is_admin=is_admin, is_superadmin=is_superadmin,
            can_edit=can_close_tickets, user=user,
            sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            show_qr_hv=w_perm.get("auto_qr", True), w_perm=w_perm,
        )

    # ==========================================================
    # PESTAÑA 15: PANTALLA DE INICIO (BETA — HUD HOLOGRÁFICO A PANTALLA COMPLETA)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[14]:
        if _beta_ok_usr:
            modulo_beta.render_beta_tab(
                db, logic, is_admin=is_admin, is_superadmin=is_superadmin,
                user=user, sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
                w_perm=w_perm, tabs_perm=tabs_perm,
            )
        else:
            _render_pantalla_inicio_sin_beta(
                user=user, cfg=cfg, tabs_perm=tabs_perm, w_perm=w_perm,
                grupo_dept=grupo_dept, sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            )

    # ==========================================================
    # PESTAÑA 16: CONTROL DE HERRAMIENTAS E INSTRUMENTOS
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[15]:
        modulo_guia_herramientas.render_control_herramientas_tab(
            db, logic, charts_module=charts, is_admin=is_admin, can_edit=can_close_tickets, user=user, w_perm=w_perm,
        )

    # ==========================================================
    # PESTAÑA 17: CONTROL POR SEDE (MULTI-PLANTA)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[16]:
        modulo_guia_herramientas.render_control_por_sede_tab(
            db, logic, charts_module=charts, is_admin=is_admin, user=user, w_perm=w_perm,
        )

    # ==========================================================
    # PESTAÑA 18: INSPECCIÓN DE EQUIPOS Y CHECKLISTS DIGITALES
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[17]:
        bloquear_pdf_insp = not bool(w_perm.get("insp_exportar_pdf", True) and allow_export_global)
        with _bloquear_download_buttons_si(bloquear_pdf_insp):
            modulo_inspeccion_equipos.render_inspeccion_equipos_tab(
                db, logic, charts_module=charts, is_admin=is_admin, can_edit=can_close_tickets,
                user=user, w_perm=w_perm, sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            )

    # ==========================================================
    # PESTAÑA 19: ALERTAS POR VOZ (POR DEPARTAMENTO Y CRÍTICOS)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[18]:
        if not is_superadmin:
            st.warning("🔒 La sección de **⚙️ Configuración / Alertas por Voz** es exclusiva del Administrador Principal.")
        else:
            modulo_alertas_voz.render_alertas_voz_tab(
                db, is_admin=is_admin, is_superadmin=is_superadmin,
                user=user, sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            )

    # ==========================================================
    # PESTAÑA 20: ASISTENTE INTELIGENTE BETA (FASE 1 — GEMINI + VOZ)
    # ==========================================================
    elif seccion_activa == SECCIONES_MENU[19]:
        modulo_beta.render_beta_tab(
            db, logic, is_admin=is_admin, is_superadmin=is_superadmin,
            user=user, sede_activa=sede_activa_sb, multi_sede_activo=multi_sede_activo,
            w_perm=w_perm, tabs_perm=tabs_perm,
        )


# Punto de entrada
if not st.session_state.authenticated:
    render_auth_screen()
else:
    render_dashboard()