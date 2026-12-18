import sqlite3
import json
import math
import os
import calendar
from datetime import datetime, date, time, timedelta, timezone
import streamlit as st
import random
import re
import unicodedata

DB_FILE = "mantenimiento.db"

DEFAULT_DEPARTAMENTOS = [
    'Mantenimiento', 'Producción', 'Control de Calidad', 'Desarrollo Galénico', 'Almacén'
]

# ==============================================================================
# PERFILES DE EQUIPOS — BALIZA UNIVERSAL REV. 2.1
# Define el mapeo de canales 4-20 mA (AI1-AI4), RTD (PT100_1/2), DI1-DI4 y RS-485
# ==============================================================================
PERFILES_BALIZA = {
    "caldera": {
        "nombre": "Caldera Industrial",
        "icono": "🔥",
        "widget_tipo": "tank",
        "widget_titulo": "NIVEL CALDERA",
        "tank_high": 85.0,
        "tank_low": 20.0,
        "tank_low_label": "LWCO 20%",
        "tank_high_label": "ALTO 85%",
        "ai": {
            "ai1": {"label": "Nivel de Agua", "unit": "%", "min": 0.0, "max": 100.0, "alarm_low": 20.0, "warn_low": 30.0, "warn_high": 80.0, "alarm_high": 85.0},
            "ai2": {"label": "Presión de Vapor", "unit": "bar", "min": 0.0, "max": 16.0, "warn_high": 11.0, "alarm_high": 12.5},
            "ai3": {"label": "Flujo Agua Alimentación", "unit": "m³/h", "min": 0.0, "max": 25.0},
            "ai4": {"label": "Conductividad Purga", "unit": "µS/cm", "min": 0.0, "max": 5000.0, "warn_high": 3500.0, "alarm_high": 4200.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Chimenea", "unit": "°C", "max_scale": 400.0, "warn_high": 230.0, "alarm_high": 260.0},
            "pt100_2": {"label": "Temp. Agua Alimentación", "unit": "°C", "max_scale": 160.0, "warn_high": 115.0, "alarm_high": 130.0},
        },
        "di": {
            "di1": {"label": "1er Bajo Nivel / LWCO", "type": "alarm_on"},
            "di2": {"label": "Alto Nivel Agua", "type": "alarm_on"},
            "di3": {"label": "Estado Llama / Quemador", "type": "info"},
            "di4": {"label": "Bomba Alimentación", "type": "info"},
        },
        "modbus_label": "Controlador Quemador",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01",
    },
    "compresor": {
        "nombre": "Compresor de Aire",
        "icono": "💨",
        "widget_tipo": "pressure",
        "widget_titulo": "PRESIÓN DESCARGA",
        "tank_high": 11.5,
        "tank_low": 5.0,
        "tank_low_label": "BAJA 5.0 bar",
        "tank_high_label": "ALTA 11.5 bar",
        "ai": {
            "ai1": {"label": "Presión Descarga", "unit": "bar", "min": 0.0, "max": 16.0, "warn_low": 6.0, "alarm_low": 5.0, "warn_high": 10.5, "alarm_high": 11.5},
            "ai2": {"label": "ΔP Filtro Separador", "unit": "bar", "min": 0.0, "max": 2.0, "warn_high": 0.8, "alarm_high": 1.1},
            "ai3": {"label": "Presión Red Planta", "unit": "bar", "min": 0.0, "max": 16.0, "warn_low": 5.8, "alarm_low": 4.8},
            "ai4": {"label": "Caudal Aire", "unit": "CFM", "min": 0.0, "max": 500.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Aceite Tornillo", "unit": "°C", "max_scale": 140.0, "warn_high": 92.0, "alarm_high": 102.0},
            "pt100_2": {"label": "Temp. Aire Descarga", "unit": "°C", "max_scale": 120.0, "warn_high": 65.0, "alarm_high": 75.0},
        },
        "di": {
            "di1": {"label": "Válvula en Carga", "type": "info"},
            "di2": {"label": "Disparo Térmico Motor", "type": "alarm_on"},
            "di3": {"label": "Secador Refrigerativo OK", "type": "alarm_off"},
            "di4": {"label": "Parada de Emergencia", "type": "alarm_on"},
        },
        "modbus_label": "Controlador Compresor",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 02",
    },
    "generador": {
        "nombre": "Generador (600 kVA+)",
        "icono": "⚡",
        "widget_tipo": "tank",
        "widget_titulo": "NIVEL COMBUSTIBLE",
        "tank_high": 95.0,
        "tank_low": 20.0,
        "tank_low_label": "BAJO 20%",
        "tank_high_label": "LLENO 95%",
        "ai": {
            "ai1": {"label": "Nivel Combustible", "unit": "%", "min": 0.0, "max": 100.0, "warn_low": 30.0, "alarm_low": 20.0},
            "ai2": {"label": "Presión Aceite", "unit": "bar", "min": 0.0, "max": 10.0, "warn_low": 3.0, "alarm_low": 2.2},
            "ai3": {"label": "Presión Turbo", "unit": "bar", "min": 0.0, "max": 4.0},
            "ai4": {"label": "Carga Alternador", "unit": "%", "min": 0.0, "max": 100.0, "warn_high": 85.0, "alarm_high": 95.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Refrigerante", "unit": "°C", "max_scale": 130.0, "warn_high": 92.0, "alarm_high": 98.0},
            "pt100_2": {"label": "Temp. Gases Escape", "unit": "°C", "max_scale": 600.0, "warn_high": 480.0, "alarm_high": 530.0},
        },
        "di": {
            "di1": {"label": "Motor en Marcha", "type": "info"},
            "di2": {"label": "Alarma Común EMCP", "type": "alarm_on"},
            "di3": {"label": "Bajo Nivel Combustible", "type": "alarm_on"},
            "di4": {"label": "Breaker / ATS Cerrado", "type": "info"},
        },
        "modbus_label": "Caterpillar EMCP 4.2",
        "modbus_meta": "SP3485 / ISO3082 • 19200 bps 8N1 • Slave ID: 03",
    },
    "chiller": {
        "nombre": "Chiller / Sistema HVAC",
        "icono": "❄️",
        "widget_tipo": "delta_t",
        "widget_titulo": "ΔP FILTROS HEPA",
        "tank_high": 350.0,
        "tank_low": 40.0,
        "tank_low_label": "MIN 40 Pa",
        "tank_high_label": "SAT. 350 Pa",
        "ai": {
            "ai1": {"label": "ΔP Filtros HEPA", "unit": "Pa", "min": 0.0, "max": 500.0, "warn_high": 280.0, "alarm_high": 350.0},
            "ai2": {"label": "Presión Baja Refrig.", "unit": "bar", "min": 0.0, "max": 16.0, "warn_low": 3.2, "alarm_low": 2.5},
            "ai3": {"label": "Presión Alta Refrig.", "unit": "bar", "min": 0.0, "max": 30.0, "warn_high": 22.0, "alarm_high": 25.0},
            "ai4": {"label": "Flujo Agua Helada", "unit": "GPM", "min": 0.0, "max": 600.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Agua Suministro", "unit": "°C", "max_scale": 30.0, "warn_high": 10.5, "alarm_high": 13.0},
            "pt100_2": {"label": "Temp. Agua Retorno", "unit": "°C", "max_scale": 30.0, "warn_high": 17.0, "alarm_high": 20.0},
        },
        "di": {
            "di1": {"label": "Flujo Evaporador OK", "type": "alarm_off"},
            "di2": {"label": "Alarma Alta Presión", "type": "alarm_on"},
            "di3": {"label": "Compresor Etapa 1", "type": "info"},
            "di4": {"label": "Compresor Etapa 2", "type": "info"},
        },
        "modbus_label": "Controlador Chiller",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 04",
    },
    "bomba": {
        "nombre": "Bomba de Agua / Proceso",
        "icono": "💧",
        "widget_tipo": "pressure",
        "widget_titulo": "PRESIÓN DESCARGA",
        "tank_high": 12.0,
        "tank_low": 2.0,
        "tank_low_label": "BAJA 2 bar",
        "tank_high_label": "ALTA 12 bar",
        "ai": {
            "ai1": {"label": "Presión Descarga", "unit": "bar", "min": 0.0, "max": 16.0, "warn_low": 3.0, "alarm_low": 2.0, "warn_high": 10.5, "alarm_high": 12.0},
            "ai2": {"label": "Presión Succión", "unit": "bar", "min": 0.0, "max": 10.0, "warn_low": 0.8, "alarm_low": 0.4},
            "ai3": {"label": "Caudal Agua Proceso", "unit": "GPM", "min": 0.0, "max": 500.0},
            "ai4": {"label": "Nivel Cisterna", "unit": "%", "min": 0.0, "max": 100.0, "warn_low": 25.0, "alarm_low": 15.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Rodamiento", "unit": "°C", "max_scale": 120.0, "warn_high": 75.0, "alarm_high": 88.0},
            "pt100_2": {"label": "Temp. Sello / Carcasa", "unit": "°C", "max_scale": 120.0, "warn_high": 70.0, "alarm_high": 85.0},
        },
        "di": {
            "di1": {"label": "Interruptor de Flujo", "type": "alarm_off"},
            "di2": {"label": "Bajo Nivel Cisterna", "type": "alarm_on"},
            "di3": {"label": "Disparo Térmico", "type": "alarm_on"},
            "di4": {"label": "Selector Modo Auto", "type": "info"},
        },
        "modbus_label": "Variador VFD Bomba",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 05",
    },
    "farmaceutica": {
        "nombre": "Farmacéutica / Sala Limpia",
        "icono": "💊",
        "widget_tipo": "pressure",
        "widget_titulo": "ΔP SALA LIMPIA",
        "tank_high": 45.0,
        "tank_low": 10.0,
        "tank_low_label": "MIN 10 Pa",
        "tank_high_label": "MAX 45 Pa",
        "ai": {
            "ai1": {"label": "ΔP Sala Limpia", "unit": "Pa", "min": 0.0, "max": 60.0, "warn_low": 12.0, "alarm_low": 10.0},
            "ai2": {"label": "Presión Cámara", "unit": "bar", "min": 0.0, "max": 5.0, "warn_high": 2.6, "alarm_high": 3.2},
            "ai3": {"label": "Conductividad PW", "unit": "µS/cm", "min": 0.0, "max": 5.0, "warn_high": 1.1, "alarm_high": 1.3},
            "ai4": {"label": "Vel. Flujo Laminar", "unit": "m/s", "min": 0.0, "max": 1.0, "warn_low": 0.36, "alarm_low": 0.30},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Cámara Esteril.", "unit": "°C", "max_scale": 160.0, "warn_high": 126.0, "alarm_high": 132.0},
            "pt100_2": {"label": "Temp. Sala Limpia", "unit": "°C", "max_scale": 40.0, "warn_high": 24.0, "alarm_high": 26.0},
        },
        "di": {
            "di1": {"label": "Puerta Esclusa Cerrada", "type": "alarm_off"},
            "di2": {"label": "Ciclo Esteril. Activo", "type": "info"},
            "di3": {"label": "Desviación GMP", "type": "alarm_on"},
            "di4": {"label": "Pulso Lote / OEE", "type": "info"},
        },
        "modbus_label": "PLC / VFD Farmacéutico",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 06",
    },
    "motor": {
        "nombre": "Motor / Equipo General",
        "icono": "⚙️",
        "widget_tipo": "pressure",
        "widget_titulo": "PRESIÓN NEUMÁTICA",
        "tank_high": 10.0,
        "tank_low": 4.0,
        "tank_low_label": "BAJA 4 bar",
        "tank_high_label": "MAX 10 bar",
        "ai": {
            "ai1": {"label": "Presión Neumática", "unit": "bar", "min": 0.0, "max": 12.0, "warn_low": 5.0, "alarm_low": 4.0},
            "ai2": {"label": "Nivel de Carga", "unit": "%", "min": 0.0, "max": 100.0},
            "ai3": {"label": "Entrada AI3", "unit": "%", "min": 0.0, "max": 100.0},
            "ai4": {"label": "Entrada AI4", "unit": "%", "min": 0.0, "max": 100.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Devanado", "unit": "°C", "max_scale": 140.0, "warn_high": 75.0, "alarm_high": 88.0},
            "pt100_2": {"label": "Temp. Rodamiento", "unit": "°C", "max_scale": 120.0, "warn_high": 70.0, "alarm_high": 85.0},
        },
        "di": {
            "di1": {"label": "Disparo Térmico", "type": "alarm_on"},
            "di2": {"label": "Puerta Tablero", "type": "warn_on"},
            "di3": {"label": "En Marcha", "type": "info"},
            "di4": {"label": "Paro Emergencia", "type": "alarm_on"},
        },
        "modbus_label": "Variador VFD",
        "modbus_meta": "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 07",
    },
    "motor_vfd": {
        "nombre": "Motor Trifásico + Variador VFD",
        "icono": "🎛️",
        "widget_tipo": "pressure",
        "widget_titulo": "CARGA / TORQUE VFD",
        "tank_high": 95.0,
        "tank_low": 10.0,
        "tank_low_label": "MIN 10%",
        "tank_high_label": "SOBRECARGA 95%",
        "ai": {
            "ai1": {"label": "Carga / Torque VFD (4-20mA)", "unit": "%", "min": 0.0, "max": 100.0, "warn_high": 85.0, "alarm_high": 95.0},
            "ai2": {"label": "Frecuencia Salida (4-20mA)", "unit": "Hz", "min": 0.0, "max": 60.0},
            "ai3": {"label": "Presión / Proceso Aux.", "unit": "bar", "min": 0.0, "max": 16.0},
            "ai4": {"label": "Entrada Auxiliar AI4", "unit": "%", "min": 0.0, "max": 100.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Rodamiento Lado Carga", "unit": "°C", "max_scale": 130.0, "warn_high": 75.0, "alarm_high": 88.0},
            "pt100_2": {"label": "Temp. Carcasa / Devanado", "unit": "°C", "max_scale": 140.0, "warn_high": 80.0, "alarm_high": 95.0},
        },
        "di": {
            "di1": {"label": "Falla Variador VFD (Relé)", "type": "alarm_on"},
            "di2": {"label": "Paro de Emergencia / STO", "type": "alarm_on"},
            "di3": {"label": "Variador en Marcha (RUN)", "type": "info"},
            "di4": {"label": "Ventilador Tablero VFD OK", "type": "alarm_off"},
        },
        "modbus_label": "Variador de Frecuencia (VFD)",
        "modbus_meta": "SP3485 / ISO3082 • Modbus RTU RS-485 • Slave ID: 01",
    },
    "ec_air": {
        "nombre": "Sensor Inalámbrico EC-Air (BLE 5.0)",
        "icono": "📡",
        "widget_tipo": "pressure",
        "widget_titulo": "SEÑAL / SALUD NODO",
        "tank_high": 100.0,
        "tank_low": 20.0,
        "tank_low_label": "BAT BAJA 20%",
        "tank_high_label": "ÓPTIMO 100%",
        "ai": {
            "ai1": {"label": "Nivel Batería", "unit": "%", "min": 0.0, "max": 100.0, "warn_low": 25.0, "alarm_low": 15.0},
            "ai2": {"label": "Entrada AI2", "unit": "%", "min": 0.0, "max": 100.0},
            "ai3": {"label": "Entrada AI3", "unit": "%", "min": 0.0, "max": 100.0},
            "ai4": {"label": "Entrada AI4", "unit": "%", "min": 0.0, "max": 100.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Superficial Motor (TMP117)", "unit": "°C", "max_scale": 130.0, "warn_high": 75.0, "alarm_high": 85.0},
            "pt100_2": {"label": "Temp. Interna Nodo (PCB)", "unit": "°C", "max_scale": 110.0, "warn_high": 80.0, "alarm_high": 95.0},
        },
        "di": {
            "di1": {"label": "Alarma Vibración", "type": "alarm_on"},
            "di2": {"label": "Alarma Temperatura", "type": "alarm_on"},
            "di3": {"label": "Motor en Marcha (Vib.)", "type": "info"},
            "di4": {"label": "Batería Baja (<2.95V)", "type": "warn_on"},
        },
        "modbus_label": "Telemetría Inalámbrica EC-Air (BLE 5.0)",
        "modbus_meta": "Raytac MDBT50-512K (nRF52833) • IIS3DWB + TMP117 • Pila 1/2 AA 3.6 V",
    },
    "ec_hydro": {
        "nombre": "Calidad de Agua EC-Hydro (pH / ORP / EC / LSI)",
        "icono": "💧",
        "widget_tipo": "pressure",
        "widget_titulo": "CONDUCTIVIDAD AGUA",
        "tank_high": 4200.0,
        "tank_low": 50.0,
        "tank_low_label": "MÍN 50 µS/cm",
        "tank_high_label": "PURGA 4200",
        "ai": {
            "ai1": {"label": "Conductividad Agua", "unit": "µS/cm", "min": 0.0, "max": 5000.0, "warn_high": 3500.0, "alarm_high": 4200.0},
            "ai2": {"label": "pH Agua", "unit": "pH", "min": 0.0, "max": 14.0, "warn_low": 6.8, "alarm_low": 6.5, "warn_high": 8.5, "alarm_high": 9.0},
            "ai3": {"label": "ORP (Redox)", "unit": "mV", "min": -1000.0, "max": 1000.0},
            "ai4": {"label": "TDS Estimado", "unit": "ppm", "min": 0.0, "max": 3500.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Agua Circulación (PT1000)", "unit": "°C", "max_scale": 120.0, "warn_high": 75.0, "alarm_high": 90.0},
            "pt100_2": {"label": "Temp. Interna Transmisor", "unit": "°C", "max_scale": 90.0, "warn_high": 65.0, "alarm_high": 80.0},
        },
        "di": {
            "di1": {"label": "Alarma Corrosión / Incrustación", "type": "alarm_on"},
            "di2": {"label": "Calibración Sonda Requerida", "type": "warn_on"},
            "di3": {"label": "Flujo en Bypass OK", "type": "alarm_off"},
            "di4": {"label": "Alimentación Externa 24V", "type": "info"},
        },
        "modbus_label": "Transmisor Multiparamétrico EC-Hydro (BLE 5.0)",
        "modbus_meta": "Raytac MDBT50-512K (nRF52833) • 3 Islas Aisladas (pH/ORP/EC+PT1000) • LSI Automático",
    },
    "ec_dose": {
        "nombre": "Dosificación y Corrosión EC-Dose (3 Canales + LPR)",
        "icono": "🧪",
        "widget_tipo": "pressure",
        "widget_titulo": "CORROSIÓN LPR",
        "tank_high": 5.0,
        "tank_low": 0.0,
        "tank_low_label": "ÓPTIMO < 1 mpy",
        "tank_high_label": "ALTA > 2 mpy",
        "ai": {
            "ai1": {"label": "Corrosión LPR", "unit": "mpy", "min": 0.0, "max": 10.0, "warn_high": 1.5, "alarm_high": 2.0},
            "ai2": {"label": "Índice Picadura", "unit": "idx", "min": 0.0, "max": 255.0, "warn_high": 45.0, "alarm_high": 60.0},
            "ai3": {"label": "Caudal Pulsos", "unit": "L/min", "min": 0.0, "max": 200.0},
            "ai4": {"label": "Alimentación 24V", "unit": "V", "min": 0.0, "max": 30.0, "warn_low": 22.0, "alarm_low": 20.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Proceso", "unit": "°C", "max_scale": 100.0, "warn_high": 65.0, "alarm_high": 80.0},
            "pt100_2": {"label": "Temp. Interna PCB", "unit": "°C", "max_scale": 90.0, "warn_high": 65.0, "alarm_high": 80.0},
        },
        "di": {
            "di1": {"label": "Interruptor Flujo (Flow Switch)", "type": "alarm_off"},
            "di2": {"label": "Nivel Bajo Tanque Químico", "type": "alarm_on"},
            "di3": {"label": "Modo Fail-Safe Activo", "type": "alarm_on"},
            "di4": {"label": "Lazo Cerrado EC-Hydro OK", "type": "info"},
        },
        "modbus_label": "Controlador Químico EC-Dose (BLE 5.0)",
        "modbus_meta": "Raytac MDBT50-512K (nRF52833) • 3 Salidas Aisladas + LPR ±10 mV • 24 V DC",
    },
    "ec_diff": {
        "nombre": "Presión Diferencial EC-Diff (ΔP 0–5 bar + PT1000)",
        "icono": "⚖️",
        "widget_tipo": "pressure",
        "widget_titulo": "ΔP MEMBRANAS / FILTRO",
        "tank_high": 1.2,
        "tank_low": 0.1,
        "tank_low_label": "BYPASS < 0.2",
        "tank_high_label": "CIP 1.20 bar",
        "ai": {
            "ai1": {"label": "Presión Diferencial ΔP", "unit": "bar", "min": 0.0, "max": 5.0, "warn_high": 0.8, "alarm_high": 1.2},
            "ai2": {"label": "Presión Entrada HP", "unit": "bar", "min": 0.0, "max": 25.0},
            "ai3": {"label": "Presión Salida LP", "unit": "bar", "min": 0.0, "max": 25.0},
            "ai4": {"label": "Fouling Rate", "unit": "mbar/d", "min": 0.0, "max": 100.0, "warn_high": 25.0, "alarm_high": 40.0},
        },
        "pt100": {
            "pt100_1": {"label": "Temp. Fluido (PT1000)", "unit": "°C", "max_scale": 100.0, "warn_high": 75.0, "alarm_high": 88.0},
            "pt100_2": {"label": "Temp. PCB (Barrera PEEK)", "unit": "°C", "max_scale": 90.0, "warn_high": 65.0, "alarm_high": 80.0},
        },
        "di": {
            "di1": {"label": "Alarma ΔP / CIP Requerido", "type": "alarm_on"},
            "di2": {"label": "Rotura Cartucho / Bypass", "type": "alarm_on"},
            "di3": {"label": "Sanitización Térmica 85 °C", "type": "info"},
            "di4": {"label": "Zero-Tare NFC OK", "type": "info"},
        },
        "modbus_label": "Transmisor Diferencial EC-Diff (BLE 5.0)",
        "modbus_meta": "Raytac MDBT50-512K (nRF52833) • ADS1220 24-bit • Wet/Wet 316L + PT1000",
    },
}

DEFAULT_MODULOS_POR_PERFIL = {
    "caldera":      {"electrico": True, "analogico": True,  "tanque": True,  "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "compresor":    {"electrico": True, "analogico": True,  "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "generador":    {"electrico": True, "analogico": True,  "tanque": True,  "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "chiller":      {"electrico": True, "analogico": True,  "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "bomba":        {"electrico": True, "analogico": True,  "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "farmaceutica": {"electrico": True, "analogico": True,  "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "motor":        {"electrico": True, "analogico": False, "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": False},
    "motor_vfd":    {"electrico": True, "analogico": False, "tanque": False, "rtd": True, "vibracion": True, "digital": True, "modbus": True},
    "ec_air":       {"electrico": True,  "analogico": False, "tanque": False, "rtd": True, "vibracion": True, "digital": True,  "modbus": True},
    "ec_hydro":     {"electrico": False, "analogico": False, "tanque": False, "rtd": True,  "vibracion": False, "digital": False, "modbus": True},
    "ec_dose":      {"electrico": False, "analogico": False, "tanque": False, "rtd": False, "vibracion": False, "digital": True,  "modbus": True},
    "ec_diff":      {"electrico": False, "analogico": False, "tanque": False, "rtd": True,  "vibracion": False, "digital": False, "modbus": True},
}

# Catálogo oficial de arquitecturas / métodos de sensado seleccionables por equipo en el portal
MODOS_HARDWARE_BALIZA = {
    "baliza_cableada": {
        "nombre": "Baliza B3P-UNI Rev. 2.1 (Sensores cableados independientes)",
        "corto": "BALIZA REV. 2.1",
        "icono": "🔌",
        "offline_default_seg": 90,
        "descripcion": "Sensores cableados directamente a la baliza en tablero (PT100 MAX31865, vibración cableada, 3Φ ATM90E32AS, 4–20 mA, DI1–DI4, RS-485 y SHT40).",
    },
    "ec_air": {
        "nombre": "Baliza Rev. 2.1 + Sensor Inalámbrico EC-Air (Motor)",
        "corto": "BALIZA REV. 2.1 + EC-AIR",
        "icono": "📡",
        "offline_default_seg": 90,
        "descripcion": "Baliza B3P-UNI Rev. 2.1 en tablero (3Φ, VFD RS-485, DI1–DI4, 4–20 mA, SHT40 y Arranques) + nodo inalámbrico EC-Air SW 41 mm en el motor (Vibración triaxial IIS3DWB + Temp. Carcasa TMP117).",
    },
    "hibrido": {
        "nombre": "Híbrido: Baliza Rev. 2.1 (Tablero) + EC-Air BLE (Vibración y Temp. Motor)",
        "corto": "HÍBRIDO REV. 2.1 + EC-AIR",
        "icono": "🔗",
        "offline_default_seg": 90,
        "descripcion": "Baliza cableada en tablero (3Φ, VFD RS-485, DI, 4–20 mA, SHT40) recibiendo vibración triaxial y temperatura de carcasa sin cables desde un EC-Air BLE.",
    },
    "ec_hydro": {
        "nombre": "Sensor Calidad de Agua EC-Hydro (BLE 5.0 — pH / ORP / EC / LSI)",
        "corto": "EC-HYDRO BLE 5.0",
        "icono": "💧",
        "offline_default_seg": 1800,
        "descripcion": "Transmisor IP67 aislado (2× AA batería sin cables o 24 V DC opcional) con 3 sondas separadas en bypass (pH, ORP, Conductividad + PT1000) y cálculo LSI anti-corrosión/sarro.",
    },
    "ec_dose": {
        "nombre": "Controlador Dosificación y Corrosión EC-Dose (BLE 5.0 — 3 Canales + LPR)",
        "corto": "EC-DOSE BLE 5.0",
        "icono": "🧪",
        "offline_default_seg": 300,
        "descripcion": "Controlador 24 V DC IP67 en lazo cerrado con EC-Hydro: hasta 3 canales aislados configurables (bombas dosificadoras y/o válvula de purga), sonda de corrosión LPR (mpy) y enclavamientos Fail-Safe.",
    },
    "ec_diff": {
        "nombre": "Sensor Presión Diferencial EC-Diff (BLE 5.0 — ΔP 0–5 bar + PT1000)",
        "corto": "EC-DIFF BLE 5.0",
        "icono": "⚖️",
        "offline_default_seg": 1800,
        "descripcion": "Transmisor diferencial Wet/Wet 316L (Industrial 1/4\" NPT o Sanitario Tri-Clamp 85 °C) con PT1000 integrado, normalización de viscosidad a 20 °C, Fouling Rate y predicción de días a CIP.",
    },
}

DEFAULT_DOSE_CONFIG = {
    "ch1_activo": True,
    "ch1_funcion": "Biocida (Control ORP / Biofilm)",
    "ch2_activo": True,
    "ch2_funcion": "Inhibidor Corrosión / Antiincrustante (LPR + LSI)",
    "ch3_activo": True,
    "ch3_funcion": "Válvula de Purga (Conductividad)",
    "lpr_activo": True,
    "flow_switch": True,
    "diff_variante": "Sanitario Tri-Clamp (85 °C)",
    "diff_cip_bar": 1.20,
}

DOSE_FUNCIONES_CANAL = [
    "Biocida (Control ORP / Biofilm)",
    "Inhibidor Corrosión / Antiincrustante (LPR + LSI)",
    "Válvula de Purga (Conductividad)",
    "Alcalinizante / Secuestrante (Control pH)",
    "Aminas Filmantes / Inhibidor Caldera",
    "Hipoclorito / Cloración (Cisterna Cruda)",
    "Bisulfito / Decloración (Control ORP)",
    "Antiincrustante Sílice (Proporcional a Caudal)",
    "Ajuste de pH (Ácido / Sosa)",
    "Producto Químico Auxiliar",
]

# Catálogo oficial de marcas de Variadores de Frecuencia (VFD) soportadas por RS-485 Modbus RTU
VFD_MARCAS_MODBUS = {
    "ninguno": {
        "nombre": "Sin Variador / Controlador Genérico",
        "series": "Modbus RTU Estándar",
        "baud": "9600 bps 8N1",
        "fw_define": "VFD_GENERICO",
    },
    "abb_acs": {
        "nombre": "ABB — Serie ACS",
        "series": "ACS580 / ACS355 / ACS880",
        "baud": "9600 bps 8N1",
        "fw_define": "VFD_ABB_ACS",
    },
    "siemens_sinamics": {
        "nombre": "Siemens — SINAMICS",
        "series": "SINAMICS V20 / G120",
        "baud": "9600 bps 8E1",
        "fw_define": "VFD_SIEMENS_SINAMICS",
    },
    "schneider_altivar": {
        "nombre": "Schneider Electric — Altivar",
        "series": "ATV320 / ATV630 / ATV312",
        "baud": "19200 bps 8E1",
        "fw_define": "VFD_SCHNEIDER_ALTIVAR",
    },
    "danfoss_vlt": {
        "nombre": "Danfoss — Serie VLT",
        "series": "VLT FC51 / HVAC FC102 / FC302",
        "baud": "9600 bps 8E1",
        "fw_define": "VFD_DANFOSS_VLT",
    },
    "delta_ms300": {
        "nombre": "Delta — VFD Industrial",
        "series": "MS300 / VFD-E / C2000",
        "baud": "9600 bps 8N1",
        "fw_define": "VFD_DELTA_MS300",
    },
    "yaskawa_ga500": {
        "nombre": "Yaskawa — Drives Industriales",
        "series": "GA500 / V1000 / A1000",
        "baud": "9600 bps 8N1",
        "fw_define": "VFD_YASKAWA_GA500",
    },
    "mitsubishi_fr": {
        "nombre": "Mitsubishi Electric — Serie FR",
        "series": "FR-D700 / FR-E700 / FR-A800",
        "baud": "19200 bps 8E1",
        "fw_define": "VFD_MITSUBISHI_FR",
    },
    "rockwell_powerflex": {
        "nombre": "Rockwell Automation (Allen-Bradley)",
        "series": "PowerFlex 525 / PowerFlex 4M",
        "baud": "19200 bps 8N1",
        "fw_define": "VFD_ROCKWELL_POWERFLEX",
    },
}

CT_RATIOS_OPCIONES = [
    "60A / 333mV",
    "100A / 333mV",
    "150A / 333mV",
    "250A / 333mV",
    "400A / 333mV",
    "600A / 333mV",
    "1000A / 333mV",
    "1500A / 333mV",
    "2000A / 333mV",
]

VOLTAJES_NOM_OPCIONES = [208.0, 400.0, 460.0, 480.0]

ICONOS_PERFILES = [
    ("🔥", "Fuego — Caldera / Horno / Quemador"),
    ("💨", "Aire — Compresor / Soplador / Neumática"),
    ("⚡", "Rayo — Generador / Tablero / Transformador"),
    ("❄️", "Frío — Chiller / HVAC / Refrigeración"),
    ("🧊", "Hielo — Cámara Congelación / Túnel Frío"),
    ("💧", "Agua — Bomba / Hidráulica / Tratamiento"),
    ("🥛", "Lácteos — Pasteurizador / Bebidas / Tanque"),
    ("🥫", "Alimentos — Envasado / Conservas / Autoclave"),
    ("🍞", "Panadería — Horno Alimentario / Fermentación"),
    ("⚗️", "Proceso — Reactor / Mezclador / Estación CIP"),
    ("💊", "Farmacéutica — Sala Limpia / GMP / Estéril"),
    ("⚙️", "Engranaje — Motor / Equipo Industrial General"),
    ("🌡️", "Termómetro — Cámara Térmica / Maduración"),
    ("🛢️", "Tanque — Silo / Cisterna / Combustible"),
    ("🌀", "Turbina — Ventilación / Extractor / UMA"),
    ("🏭", "Planta — Línea de Producción / Empaque"),
    ("📦", "Caja — Empacadora / Paletizadora / Logística"),
    ("🧪", "Laboratorio — Instrumento / Control Calidad"),
    ("🔋", "Energía — UPS / Banco Baterías / Solar"),
    ("🎛️", "Variador VFD — Motor con Control de Frecuencia"),
    ("🔧", "Auxiliar — Equipo de Servicio / Utilitario"),
]


DEFAULT_EQUIPOS_POR_AREA = {
    'Servicios Industriales': [
        {'nombre': 'Caldera Industrial #01 (Vapor 150 BHP)', 'codigo': 'CAL-01', 'sala': 'Sala de Calderas', 'perfil': 'caldera'},
        {'nombre': 'Compresor de Aire #02 (Tornillo 75 HP)', 'codigo': 'CMP-01', 'sala': 'Sala de Compresores', 'perfil': 'compresor'},
        {'nombre': 'Generador Caterpillar #03 (600 kVA)', 'codigo': 'GEN-CAT-600', 'sala': 'Caseta de Generación', 'perfil': 'generador'},
        {'nombre': 'Chiller Agua Helada #04 (120 TR)', 'codigo': 'CHL-01', 'sala': 'Planta de Chillers', 'perfil': 'chiller'},
        {'nombre': 'Bomba Centrífuga #05 (Agua Proceso)', 'codigo': 'BOM-01', 'sala': 'Cuarto de Bombas', 'perfil': 'bomba'}
    ],
    'Sólido': [
        {'nombre': 'Mezclador V', 'codigo': 'MEZ-V-01', 'sala': 'Mezclado', 'perfil': 'motor'},
        {'nombre': 'Tableteadora 1', 'codigo': 'TAB-01', 'sala': 'Compresión 1', 'perfil': 'farmaceutica'},
        {'nombre': 'Tableteadora 2', 'codigo': 'TAB-02', 'sala': 'Compresión 2', 'perfil': 'farmaceutica'},
        {'nombre': 'Recubridora', 'codigo': 'REC-01', 'sala': 'Recubrimiento', 'perfil': 'motor'},
        {'nombre': 'Granulador', 'codigo': 'GRA-01', 'sala': 'Granulado', 'perfil': 'motor'}
    ],
    'Líquido': [
        {'nombre': 'Tanque Mezclador L1', 'codigo': 'TML-01', 'sala': 'Preparación 1', 'perfil': 'motor'},
        {'nombre': 'Tanque Mezclador L2', 'codigo': 'TML-02', 'sala': 'Preparación 2', 'perfil': 'motor'},
        {'nombre': 'Tanque de Almacenamiento', 'codigo': 'TAL-01', 'sala': 'Almacenamiento', 'perfil': 'motor'},
        {'nombre': 'Llenadora de Frascos', 'codigo': 'LLF-01', 'sala': 'Llenado Sintético', 'perfil': 'motor'},
        {'nombre': 'Marmita 1', 'codigo': 'MAR-01', 'sala': 'Preparación 1', 'perfil': 'motor'}
    ],
    'Semisólido': [
        {'nombre': 'Mezclador Planetario', 'codigo': 'MEZ-P-01', 'sala': 'Preparación', 'perfil': 'motor'},
        {'nombre': 'Llenadora de Tubos', 'codigo': 'LLT-01', 'sala': 'Llenado de Crema', 'perfil': 'motor'},
        {'nombre': 'Marmita 2', 'codigo': 'MAR-02', 'sala': 'Preparación', 'perfil': 'motor'},
        {'nombre': 'Emulsionador', 'codigo': 'EMU-01', 'sala': 'Preparación', 'perfil': 'motor'}
    ],
    'Empaque': [
        {'nombre': 'Estuchadora A', 'codigo': 'EST-A-01', 'sala': 'Área de Estuchado', 'perfil': 'motor'},
        {'nombre': 'Estuchadora B', 'codigo': 'EST-B-01', 'sala': 'Área de Estuchado', 'perfil': 'motor'},
        {'nombre': 'Blistera 1', 'codigo': 'BLI-01', 'sala': 'Línea de Blíster 1', 'perfil': 'motor'},
        {'nombre': 'Blistera 2', 'codigo': 'BLI-02', 'sala': 'Línea de Blíster 1', 'perfil': 'motor'},
        {'nombre': 'Etiquetadora', 'codigo': 'ETI-01', 'sala': 'Área de Estuchado', 'perfil': 'motor'}
    ],
    'Pesadas': [
        {'nombre': 'Balanza Analítica 1', 'codigo': 'BAL-A-01', 'sala': 'Cuarto de Pesadas A', 'perfil': 'farmaceutica'},
        {'nombre': 'Balanza Analítica 2', 'codigo': 'BAL-A-02', 'sala': 'Cuarto de Pesadas B', 'perfil': 'farmaceutica'},
        {'nombre': 'Cabina de Flujo Laminar', 'codigo': 'CFL-01', 'sala': 'Cuarto de Pesadas A', 'perfil': 'farmaceutica'},
        {'nombre': 'Báscula de Piso', 'codigo': 'BAS-P-01', 'sala': 'Cuarto de Pesadas B', 'perfil': 'motor'}
    ],
    'D. Galénico': [
        {'nombre': 'Mini Mezclador V', 'codigo': 'MMV-01', 'sala': 'Laboratorio Piloto 1', 'perfil': 'motor'},
        {'nombre': 'Prensa Piloto', 'codigo': 'PRE-P-01', 'sala': 'Laboratorio Piloto 1', 'perfil': 'motor'},
        {'nombre': 'Agitador Magnético', 'codigo': 'AGI-M-01', 'sala': 'Laboratorio Piloto 1', 'perfil': 'motor'},
        {'nombre': 'Campana de Extracción', 'codigo': 'CAM-E-01', 'sala': 'Laboratorio Piloto 1', 'perfil': 'farmaceutica'}
    ],
    'Lab. Fisicoquímico': [
        {'nombre': 'HPLC 1', 'codigo': 'HPLC-01', 'sala': 'Sala de Instrumentos', 'perfil': 'farmaceutica'},
        {'nombre': 'HPLC 2', 'codigo': 'HPLC-02', 'sala': 'Sala de Instrumentos', 'perfil': 'farmaceutica'},
        {'nombre': 'Espectrofotómetro', 'codigo': 'ESP-01', 'sala': 'Sala de Instrumentos', 'perfil': 'farmaceutica'},
        {'nombre': 'Cámara de Estabilidad', 'codigo': 'CAM-EST-01', 'sala': 'Área de Muestras', 'perfil': 'farmaceutica'},
        {'nombre': 'Disolutor', 'codigo': 'DIS-01', 'sala': 'Área de Muestras', 'perfil': 'farmaceutica'}
    ],
    'Microbiología': [
        {'nombre': 'Autoclave / Sala Limpia #06 (GMP)', 'codigo': 'AUT-01', 'sala': 'Área Estéril', 'perfil': 'farmaceutica'},
        {'nombre': 'Incubadora 1', 'codigo': 'INC-01', 'sala': 'Sala de Incubadoras', 'perfil': 'farmaceutica'},
        {'nombre': 'Cabina de Bioseguridad', 'codigo': 'CAB-B-01', 'sala': 'Área Estéril', 'perfil': 'farmaceutica'},
        {'nombre': 'Microscopio', 'codigo': 'MIC-01', 'sala': 'Sala de Incubadoras', 'perfil': 'motor'},
        {'nombre': 'Horno de Despirogenización', 'codigo': 'HOR-D-01', 'sala': 'Área Estéril', 'perfil': 'farmaceutica'}
    ],
    'Almacén': [
        {'nombre': 'Montacargas 1', 'codigo': 'MON-01', 'sala': 'Recepción', 'perfil': 'motor'},
        {'nombre': 'Montacargas 2', 'codigo': 'MON-02', 'sala': 'Producto Terminado', 'perfil': 'motor'},
        {'nombre': 'Apilador Eléctrico', 'codigo': 'API-E-01', 'sala': 'Cuarentena', 'perfil': 'motor'},
        {'nombre': 'Transpaleta Eléctrica', 'codigo': 'TRA-E-01', 'sala': 'Recepción', 'perfil': 'motor'},
        {'nombre': 'Banda Transportadora', 'codigo': 'BAN-T-01', 'sala': 'Producto Terminado', 'perfil': 'motor'}
    ]
}

DEFAULT_SALAS_POR_AREA = {
    'Servicios Industriales': ['Sala de Calderas', 'Sala de Compresores', 'Cuarto de Bombas', 'Planta de Chillers', 'Caseta de Generación'],
    'Sólido': ['Compresión 1', 'Compresión 2', 'Ensobradora', 'Blíster', 'Recubrimiento', 'Granulado', 'Mezclado', 'Control de Proceso'],
    'Líquido': ['Preparación 1', 'Preparación 2', 'Almacenamiento', 'Llenado Sintético', 'Llenado Naturales', 'Llenado Manual', 'Control de Proceso'],
    'Semisólido': ['Preparación', 'Llenado de Crema', 'Óvulo', 'Control de Proceso'],
    'Empaque': ['Línea de Blíster 1', 'Área de Estuchado'],
    'Pesadas': ['Cuarto de Pesadas A', 'Cuarto de Pesadas B'],
    'D. Galénico': ['Laboratorio Piloto 1'],
    'Lab. Fisicoquímico': ['Sala de Instrumentos', 'Área de Muestras'],
    'Microbiología': ['Área Estéril', 'Sala de Incubadoras'],
    'Almacén': ['Recepción', 'Cuarentena', 'Producto Terminado']
}

NOMBRES_MESES = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic']
ANIOS_PORTAL = [str(y) for y in range(2025, 2031)]


def get_anios_disponibles(matriz=None):
    """Retorna la lista ordenada de años habilitados en el portal (2025–2030 + cualquier año con datos)."""
    anios_set = set(ANIOS_PORTAL)
    anios_set.add(str(datetime.now().year))
    if isinstance(matriz, dict):
        anios_set.update(str(k) for k in matriz.keys() if str(k).strip())
    return sorted(anios_set)



ESPECIALIDADES_TECNICOS = [
    "Eléctrica",
    "Mecánica",
    "Mecatrónica",
    "Electromecánica",
    "Frigorista / Refrigeración",
    "HVAC / Servicios",
    "Instrumentación / Automatización",
    "Calderas / Vapor",
    "Soldadura / Metalmecánica",
    "Auxiliar de Mantenimiento",
    "Multidisciplinario",
]

TURNOS_TECNICOS = [
    "L–V Diurno (08:00–17:00)",
    "L–V + Fin de Semana (Bajo programación)",
    "Mixto / Rotativo",
    "Nocturno",
    "Fin de Semana / Guardia",
]

MOTIVOS_AUSENCIA = [
    "Vacaciones",
    "Permiso programado",
    "Licencia médica",
    "Capacitación / Curso",
    "Compensatorio / Día libre",
    "Permiso personal / Calamidad",
    "Comisión / Viaje técnico",
    "Otro (especificar)",
]

PRIORIDADES_TICKET = ["Crítica", "Alta", "Media", "Baja"]
PRIORIDAD_ORDEN = {"Crítica": 0, "Alta": 1, "Media": 2, "Baja": 3}

MONEDAS_PORTAL = {
    "USD": "$",
    "EUR": "€",
    "DOP": "RD$",
    "MXN": "MX$",
    "COP": "COP$",
    "PEN": "S/",
}

CATEGORIAS_GASTO = [
    "Repuestos / Piezas",
    "Mano de Obra Interna",
    "Servicios Externos / Contratistas",
    "Materiales y Consumibles",
    "Calibraciones / Certificaciones",
    "Mejoras / Proyectos",
    "Otros",
]

ESTADOS_MAQUINA = [
    "Operando",
    "Con observación",
    "En mantenimiento",
    "Detenida por falla",
    "Fuera de servicio",
]

CRITICIDADES_MAQUINA = ["A", "B", "C"]

CATEGORIAS_HERRAMIENTAS = [
    "Instrumentación / Medición Calibrada",
    "Eléctrica / Electrónica",
    "Mecánica / Ajuste",
    "Neumática / Hidráulica",
    "Seguridad / Bloqueo LOTO",
    "Diagnóstico Predictivo",
    "General Taller",
]

ESTADOS_HERRAMIENTA = [
    "Disponible",
    "En uso",
    "En calibración",
    "Dañada / En reparación",
]

ESTADOS_CAJA_HERRAMIENTA = [
    "Conforme",
    "Desgaste normal",
    "Dañada",
    "Extraviada",
]

_DEFAULT_KIT_BASICO_CAJA = [
    ("Juego de Destornilladores Aislados 1000V (6 pzs)", "Eléctrica / Electrónica", "Klein / Stanley", 1.0, 32.0),
    ("Pinza Universal / Alicate Aislado 8\"", "Eléctrica / Electrónica", "Knipex / Stanley", 1.0, 24.0),
    ("Pinza de Corte Diagonal 7\"", "Eléctrica / Electrónica", "Knipex / Stanley", 1.0, 22.0),
    ("Juego de Llaves Combinadas Métricas (8–19 mm)", "Mecánica / Ajuste", "Truper / Stanley", 1.0, 45.0),
    ("Juego de Llaves Allen / Hexagonales (1.5–10 mm)", "Mecánica / Ajuste", "Bondhus / Stanley", 1.0, 18.0),
    ("Llave Ajustable (Francesa) 10\"", "Mecánica / Ajuste", "Bahco / Stanley", 1.0, 26.0),
    ("Flexómetro / Cinta Métrica Industrial 5 m", "General Taller", "Stanley PowerLock", 1.0, 12.0),
    ("Linterna LED Recargable + Candado LOTO Personal", "Seguridad / Bloqueo LOTO", "Master Lock / Ledlenser", 1.0, 35.0),
]

UNIDADES_USO_MAQUINA = ["hrs", "km", "ciclos"]

TIPOS_INSPECCION_CHECKLIST = [
    "Inspección Diaria",
    "Preventivo",
    "Correctivo",
]

DEFAULT_ALERTAS_VOZ_CFG = {
    "habilitada_tickets": True,
    "departamentos_tickets": ["Mantenimiento"],
    "prioridades_tickets": ["Crítica", "Alta", "Media", "Baja"],
    "habilitada_criticos": True,
    "departamentos_criticos": ["Mantenimiento"],
    "criticidades_vigiladas": ["A", "B"],
    "estados_iot_voz": ["ALARMA", "ADVERTENCIA"],
    "incluir_maquina_detenida": True,
    "incluir_alertas_centro": True,
    "equipos_vigilados_keys": [],
    "cooldown_min": 15,
    "tono_urgente_criticos": True,
    "incluir_superadmin_siempre": True,
    "ntfy_habilitado": False,
    "ntfy_servidor": "https://ntfy.sh",
    "ntfy_prefijo_tema": "",
    "ntfy_token": "",
    "ntfy_enviar_tickets": True,
    "ntfy_enviar_criticos": True,
    "ntfy_url_portal": "",
    "ntfy_temas_por_depto": {},
}

MODOS_PUNTO_CHECKLIST = {
    "manual": "👤 Manual (técnico en sitio)",
    "auto_iot": "📡 Automático IoT (prellenado por sensor)",
    "auditado_iot": "🔄 Auditado IoT (maniobra física + lectura en vivo)",
}

METRICAS_IOT_CHECKLIST = {
    "": "— Sin vínculo IoT (Manual)",
    "elec_salud_nema": "⚡ Baliza 3Φ — Salud Eléctrica (Voltaje, Corriente, Desbalance NEMA)",
    "arranques_hr": "🔄 Baliza 3Φ — Arranques / Hora (Ciclado)",
    "tablero_ambiente": "🌡️ Baliza SHT40 — Ambiente Tablero / Condensación",
    "ai1": "🎛️ Baliza 4–20 mA — Entrada AI1 (Variable Principal del Perfil)",
    "ai2": "🎛️ Baliza 4–20 mA — Entrada AI2 (Presión / Secundaria del Perfil)",
    "ai3": "🎛️ Baliza 4–20 mA — Entrada AI3 (Flujo / Proceso del Perfil)",
    "ai4": "🎛️ Baliza 4–20 mA — Entrada AI4 (Conductividad / Auxiliar)",
    "pt100_1": "🌡️ Baliza RTD — Sonda PT100-1 (Temp. Principal)",
    "pt100_2": "🌡️ Baliza RTD — Sonda PT100-2 (Temp. Secundaria)",
    "delta_t_pt100": "❄️ Baliza RTD — Temperaturas + Salto Térmico ΔT (PT100-1 / PT100-2)",
    "di1": "🔌 Baliza Digital — Entrada DI1 (Seguridad / Flujo / LWCO)",
    "di2": "🔌 Baliza Digital — Entrada DI2 (Alarma / Nivel / Presión)",
    "di3": "🔌 Baliza Digital — Entrada DI3 (Marcha / Llama / Etapa 1)",
    "di4": "🔌 Baliza Digital — Entrada DI4 (Bomba / ATS / Auxiliar)",
    "modbus_vfd_control": "🔗 Baliza RS-485 — Estado Controlador / VFD (Fallas, IGBT, Bus DC)",
    "modbus_emcp_bateria": "🔋 Baliza RS-485 — Batería Arranque EMCP (24 V DC)",
    "vibracion_rms": "📳 EC-Air / Baliza — Vibración RMS ISO 20816 (mm/s)",
    "ec_air_temp": "🌡️ EC-Air — Temp. Superficial Motor TMP117 (°C)",
    "ec_air_kurtosis": "📈 EC-Air — Curtosis Rodamientos K (FFT)",
    "hydro_ph": "💧 EC-Hydro — pH del Agua",
    "hydro_ec": "💧 EC-Hydro — Conductividad y TDS (µS/cm)",
    "hydro_orp": "💧 EC-Hydro — Potencial Redox ORP (mV)",
    "hydro_lsi": "🧪 EC-Hydro — Equilibrio Químico LSI (Corrosión / Sarro)",
    "dose_lpr_mpy": "🧪 EC-Dose — Corrosión LPR (mpy)",
    "dose_enclavamientos": "🧪 EC-Dose — Enclavamientos (Flow Switch / Nivel Químico / Fail-Safe)",
    "diff_dp_bar": "⚖️ EC-Diff — Presión Diferencial ΔP (Filtros / Membranas)",
    "diff_fouling": "⚖️ EC-Diff — Tasa Ensuciamiento (Fouling Rate mbar/d)",
}

_DEFAULT_REGLAS_IOT_DIARIA_POR_PERFIL = {
    "caldera": [
        {"idx": 0, "modo": "auditado_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auto_iot", "metrica": "ai2", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auditado_iot", "metrica": "modbus_vfd_control", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auditado_iot", "metrica": "di4", "usar_umbrales_perfil": True},
        {"idx": 4, "modo": "auditado_iot", "metrica": "ai4", "usar_umbrales_perfil": True},
    ],
    "chiller": [
        {"idx": 0, "modo": "auto_iot", "metrica": "delta_t_pt100", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auto_iot", "metrica": "ai3", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auditado_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auditado_iot", "metrica": "vibracion_rms", "usar_umbrales_perfil": True},
    ],
    "compresor": [
        {"idx": 0, "modo": "auto_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auditado_iot", "metrica": "ai2", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auto_iot", "metrica": "di3", "usar_umbrales_perfil": True},
    ],
    "generador": [
        {"idx": 0, "modo": "auto_iot", "metrica": "di2", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auditado_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auto_iot", "metrica": "modbus_emcp_bateria", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auditado_iot", "metrica": "di4", "usar_umbrales_perfil": True},
    ],
    "bomba": [
        {"idx": 0, "modo": "auto_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auto_iot", "metrica": "vibracion_rms", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auto_iot", "metrica": "elec_salud_nema", "usar_umbrales_perfil": True},
    ],
    "motor_vfd": [
        {"idx": 0, "modo": "auto_iot", "metrica": "modbus_vfd_control", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auditado_iot", "metrica": "di4", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "auto_iot", "metrica": "vibracion_rms", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
    ],
    "farmaceutica": [
        {"idx": 0, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auditado_iot", "metrica": "di1", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "auditado_iot", "metrica": "di3", "usar_umbrales_perfil": True},
        {"idx": 4, "modo": "auto_iot", "metrica": "ai1", "usar_umbrales_perfil": True},
        {"idx": 5, "modo": "auto_iot", "metrica": "vibracion_rms", "usar_umbrales_perfil": True},
    ],
    "motor": [
        {"idx": 0, "modo": "auto_iot", "metrica": "vibracion_rms", "usar_umbrales_perfil": True},
        {"idx": 1, "modo": "auto_iot", "metrica": "pt100_1", "usar_umbrales_perfil": True},
        {"idx": 2, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 3, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
        {"idx": 4, "modo": "auto_iot", "metrica": "elec_salud_nema", "usar_umbrales_perfil": True},
        {"idx": 5, "modo": "manual", "metrica": "", "usar_umbrales_perfil": True},
    ],
}

_DEFAULT_INSPECCION_DIARIA_PLANTILLAS = [
    {
        "clave_perfil": "motor",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Equipo Industrial / Motor General",
        "documento_ref": "",
        "items": [
            "Verificar ausencia de ruidos anormales, golpeteos o vibración excesiva",
            "Comprobar temperatura superficial normal al tacto / pirómetro (sin sobrecalentamiento)",
            "Inspeccionar ausencia de fugas de aceite, grasa, aire comprimido o agua",
            "Verificar estado de guardas de seguridad, paros de emergencia y señalización",
            "Comprobar presión neumática / indicadores de tablero dentro de rango nominal",
            "Verificar limpieza general y orden alrededor del equipo",
        ],
    },
    {
        "clave_perfil": "farmaceutica",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Equipo Farmacéutico / Sala Limpia (GMP)",
        "documento_ref": "",
        "items": [
            "Verificar despeje de línea, limpieza sanitaria exterior y ausencia de contaminación",
            "Comprobar guardas de seguridad, interlocks de puertas y paros de emergencia",
            "Verificar presión neumática de línea (FRL) y ausencia de fugas de aire o lubricante NSF H1",
            "Comprobar estado de sensores, fotoceldas, pantalla HMI y alarmas activas",
            "Verificar presión diferencial de sala (ΔP), temperatura y humedad dentro de rango GMP",
            "Escuchar operación mecánica sin ruidos anormales ni vibraciones en punzones / transmisiones",
        ],
    },
    {
        "clave_perfil": "caldera",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Caldera Industrial",
        "documento_ref": "",
        "items": [
            "Verificar nivel de agua en mirilla y realizar purga de columna / prueba LWCO",
            "Registrar presión de vapor y temperatura de chimenea dentro de rango operativo",
            "Comprobar estabilidad de llama en visor del quemador y presión de combustible",
            "Verificar funcionamiento de bomba de alimentación y ausencia de fugas en bridas",
            "Ejecutar purga de fondo diaria y revisar conductividad / ablandador",
        ],
    },
    {
        "clave_perfil": "compresor",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Compresor de Aire y Secador",
        "documento_ref": "",
        "items": [
            "Registrar presión de descarga, temperatura de aceite y horas en carga",
            "Verificar nivel de aceite lubricante en visor y ausencia de fugas",
            "Comprobar purga automática de condensados en tanque pulmón y filtros de línea",
            "Verificar punto de rocío y operación normal del secador refrigerativo",
        ],
    },
    {
        "clave_perfil": "generador",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Generador Eléctrico",
        "documento_ref": "",
        "items": [
            "Verificar selector en modo AUTOMÁTICO y ausencia de alarmas en panel EMCP",
            "Comprobar nivel de combustible, aceite lubricante y refrigerante en mirillas",
            "Verificar tensión de cargador de baterías (24–27 V DC) y temperatura de precalentador",
            "Inspeccionar ausencia de fugas bajo el motor y estado del tablero de transferencia (ATS)",
        ],
    },
    {
        "clave_perfil": "chiller",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Chiller / Sistema HVAC",
        "documento_ref": "",
        "items": [
            "Registrar temperatura de agua helada (suministro/retorno) y ΔT operativo",
            "Verificar presiones de alta/baja de refrigerante y estado de compresores",
            "Comprobar ΔP de filtros HEPA / prefiltros y drenaje libre de condensados",
            "Verificar ausencia de ruidos anormales en ventiladores, bombas y alarmas en controlador",
        ],
    },
    {
        "clave_perfil": "bomba",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Bomba Centrífuga / Agua de Proceso",
        "documento_ref": "",
        "items": [
            "Registrar presión de succión/descarga y confirmar caudal estable sin cavitación",
            "Inspeccionar sello mecánico / empaquetadura verificando ausencia de fugas",
            "Verificar temperatura de rodamientos y ausencia de vibración o ruido anormal",
            "Comprobar nivel de cisterna/tanque y parámetros normales en tablero o VFD",
        ],
    },
    {
        "clave_perfil": "motor_vfd",
        "frecuencia": "D",
        "tipo_inspeccion": "Inspección Diaria",
        "titulo": "Ronda Diaria — Motor Trifásico + Variador VFD",
        "documento_ref": "",
        "items": [
            "Registrar frecuencia (Hz), corriente (A) y ausencia de códigos de falla en el VFD",
            "Verificar funcionamiento de ventiladores del gabinete VFD y limpieza de rejillas",
            "Comprobar temperatura y vibración normal en rodamientos y carcasa del motor",
            "Verificar guardas de acople, fijación de base y orden del área",
        ],
    },
    {
        "clave_perfil": "motor",
        "frecuencia": "C",
        "tipo_inspeccion": "Correctivo",
        "titulo": "Checklist de Verificación Post-Correctivo (Liberación)",
        "documento_ref": "",
        "items": [
            "Confirmar causa raíz corregida y apriete mecánico / eléctrico verificado",
            "Verificar retiro de herramientas, piezas sustituidas y limpieza de zona",
            "Retirar bloqueo y etiquetado (LOTO) y restablecer guardas de seguridad",
            "Ejecutar prueba en vacío y con carga validando corriente, temperatura y vibración",
            "Entrega formal del equipo operativo a Producción / Supervisor",
        ],
    },
]

_DEFAULT_HERRAMIENTAS_STARTER = [
    ("HER-001", "Megóhmetro Digital 1000V", "Instrumentación / Medición Calibrada", "Fluke 1507", "FLK-1507-882", "Pañol Instrumentos", "Disponible", "", "", 1, "2026-01-15", "2027-01-15", "Aislamiento de motores y devanados"),
    ("HER-002", "Multímetro Industrial True-RMS", "Instrumentación / Medición Calibrada", "Fluke 87V", "FLK-87V-319", "Pañol Instrumentos", "Disponible", "", "", 1, "2026-02-10", "2027-02-10", "Con pinza amperimétrica i400"),
    ("HER-003", "Torquímetro Digital 1/2 pulg (20–200 Nm)", "Instrumentación / Medición Calibrada", "Snap-on TechAngle", "SNP-200-441", "Gaveta Mecánica 1", "Disponible", "", "", 1, "2025-12-01", "2026-12-01", "Apriete crítico de bridas y bancadas"),
    ("HER-004", "Termómetro Infrarrojo / Cámara Térmica", "Diagnóstico Predictivo", "FLIR E5-XT", "FLR-E5-907", "Pañol Instrumentos", "Disponible", "", "", 1, "2026-03-01", "2027-03-01", "Inspección termográfica de tableros"),
    ("HER-005", "Kit Bloqueo y Etiquetado LOTO (12 candados)", "Seguridad / Bloqueo LOTO", "Master Lock S1010", "MLK-1010-01", "Estación LOTO Central", "Disponible", "", "", 0, "", "", "Candados dieléctricos y pinzas múltiples"),
    ("HER-006", "Manómetro Patrón Digital 0–16 bar", "Instrumentación / Medición Calibrada", "Wika CPG1500", "WIK-1500-72", "Pañol Instrumentos", "Disponible", "", "", 1, "2026-01-20", "2027-01-20", "Verificación de calderas y compresores"),
]

ESTADOS_HANDOVER = [
    "Programado",
    "Entregado por Producción",
    "LOTO / En intervención",
    "Liberado a Producción",
    "Verificado",
]

_DEFAULT_CHECKLIST_PLANTILLAS = [
    {
        "clave_perfil": "caldera",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Caldera Industrial",
        "items": [
            "Aplicar bloqueo y etiquetado (LOTO) y verificar presión cero / enfriamiento seguro",
            "Probar columna de nivel y corte por bajo nivel de agua (LWCO)",
            "Inspeccionar quemador, electrodo de ignición y fotocelda UV de llama",
            "Verificar purga de fondo, conductividad del agua y válvulas de seguridad",
            "Comprobar temperatura de chimenea, empaques de puerta y hermeticidad de gas",
            "Verificar tablero eléctrico, contactores, apriete de bornes y consumo en amperios",
            "Limpieza de área, retiro de LOTO y prueba de arranque controlado",
        ],
    },
    {
        "clave_perfil": "compresor",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Compresor de Aire",
        "items": [
            "Aplicar LOTO y despresurizar completamente el tanque separador",
            "Inspeccionar/limpiar filtro de admisión de aire y prefiltro de cabina",
            "Verificar nivel y estado del aceite lubricante y ΔP del separador",
            "Revisar tensión y desgaste de correas o acople flexible motor-tornillo",
            "Limpiar radiador/enfriador de aceite y verificar purga automática de condensado",
            "Medir corrientes trifásicas, temperatura de descarga y vibración en carcasa",
            "Verificar secador refrigerativo, presión de carga/descarga y limpieza final",
        ],
    },
    {
        "clave_perfil": "generador",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Generador Eléctrico",
        "items": [
            "Colocar selector en OFF/BLOQUEO y verificar batería de arranque (tensión y bornes)",
            "Revisar nivel y calidad de aceite lubricante, refrigerante y combustible diario",
            "Inspeccionar filtros de aire, combustible, trampa de agua y mangueras",
            "Verificar tensión de correas del ventilador/alternador y precalentador de camisas",
            "Inspeccionar tablero EMCP, transferencia automática (ATS) y apriete de barras",
            "Ejecutar prueba en vacío / carga verificando frecuencia (60 Hz), voltaje y presión de aceite",
            "Restaurar selector en AUTOMÁTICO y registrar lectura del horómetro",
        ],
    },
    {
        "clave_perfil": "chiller",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Chiller / Sistema HVAC",
        "items": [
            "Aplicar LOTO en seccionador principal antes de intervenir ventiladores o bombas",
            "Limpiar serpentines de condensador/evaporador y revisar aletas",
            "Verificar presión diferencial (ΔP) y estado de filtros HEPA / prefiltros",
            "Comprobar presiones de alta/baja de refrigerante y ausencia de fugas",
            "Verificar temperaturas de agua de suministro/retorno y sensor de flujo",
            "Revisar amperajes de compresores, contactores y drenaje de bandeja de condensados",
            "Verificar operación estable en modo automático y parámetros en controlador",
        ],
    },
    {
        "clave_perfil": "bomba",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Bomba Centrífuga / Proceso",
        "items": [
            "Aplicar LOTO y cerrar válvulas de succión y descarga",
            "Inspeccionar sello mecánico o empaquetadura verificando ausencia de fugas",
            "Verificar alineación eje-motor, estado del acople y lubricación de rodamientos",
            "Limpiar filtro/canasta de succión y revisar válvulas check y manómetros",
            "Medir resistencia de aislamiento (Megger) si aplica y revisar conexiones en caja bornera",
            "Poner en marcha y validar presión de descarga, caudal, temperatura y vibración RMS",
        ],
    },
    {
        "clave_perfil": "farmaceutica",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Equipo Farmacéutico / Sala Limpia (GMP)",
        "items": [
            "Verificar despeje de línea, autorización de Producción y aplicar bloqueo LOTO",
            "Inspeccionar guardas de seguridad, paros de emergencia e interlocks de puertas",
            "Lubricar mecanismos con lubricante grado alimenticio (NSF H1) según carta",
            "Revisar sellos sanitarios, empaques, neumáticos (FRL) y ausencia de contaminación",
            "Verificar calibración/respuesta de sensores de temperatura, presión y fotoceldas",
            "Revisar tablero eléctrico, PLC/VFD, limpieza interna y respaldo de parámetros",
            "Retirar herramientas (conteo 100%), liberar equipo para sanitización y firmar registro GMP",
        ],
    },
    {
        "clave_perfil": "motor",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Equipo Industrial / Motor General",
        "items": [
            "Aplicar procedimiento LOTO y confirmar energía cero",
            "Inspección visual de carcasa, base de anclaje, tornillería y guardas de protección",
            "Revisar y lubricar rodamientos/chumaceras según especificación del fabricante",
            "Inspeccionar transmisión mecánica (correas, cadenas, poleas, reductores y nivel de aceite)",
            "Revisar tablero de control, apriete de terminales, protecciones térmicas y limpieza",
            "Verificar parámetros eléctricos (V, I), temperatura y vibración en marcha normal",
            "Limpieza del puesto de trabajo y entrega conforme a Producción",
        ],
    },
    {
        "clave_perfil": "motor_vfd",
        "frecuencia": "ALL",
        "titulo": "Checklist Preventivo — Motor Trifásico + Variador VFD (IEC 61800)",
        "items": [
            "Aplicar LOTO y esperar mínimo 5–10 minutos la descarga de capacitores del Bus DC (verificar < 5 V DC)",
            "Limpiar disipadores, rejillas y filtros del gabinete VFD; comprobar giro libre de ventiladores internos",
            "Reapretar borneras de potencia (entrada L1/L2/L3, salida U/V/W, tierra PE) y verificar malla apantallada del cable motor",
            "Inspeccionar parámetros del VFD (historial de fallas OC/OV/OH/GFF, corriente nominal FLA y rampa)",
            "Inspeccionar rodamientos del motor, lubricación, alineación de acople y anclaje mecánico",
            "Verificar aislamiento de devanados (Megger solo con cables U/V/W desconectados del VFD para no dañar los IGBT)",
            "Poner en marcha verificando frecuencia (Hz), Bus DC, Temp. IGBT, vibración RMS y enlace RS-485 con la baliza",
        ],
    },
]

_DEFAULT_REPUESTOS_STARTER = [
    ("REP-FIL-001", "Filtro de Aire Compresor Tornillo", "Filtración", "Und", 4.0, 2.0, 48.0, "Estante A-1", "CMP-01", "T,S,A"),
    ("REP-FIL-002", "Filtro HEPA H14 (610x610mm)", "HVAC / Salas Limpias", "Und", 2.0, 2.0, 165.0, "Estante B-2", "CHL-01,AUT-01", "S,A"),
    ("REP-ROD-001", "Rodamiento 6308-2RS SKF", "Mecánica", "Und", 6.0, 4.0, 24.5, "Estante C-1", "BOM-01,MEZ-V-01", "S,A"),
    ("REP-ACE-001", "Aceite Sintético Compresor ISO VG 46", "Lubricación", "Gal", 3.0, 2.0, 62.0, "Cuarto Lubricantes", "CMP-01", "T,S,A"),
    ("REP-ACE-002", "Grasa Grado Alimenticio NSF H1 (Cartucho)", "Lubricación GMP", "Und", 8.0, 4.0, 18.0, "Cuarto Lubricantes", "TAB-01,TAB-02,EST-A-01", "M,T,S,A"),
    ("REP-SEL-001", "Sello Mecánico Bomba 1.5 pulg", "Hidráulica", "Und", 1.0, 2.0, 85.0, "Estante C-3", "BOM-01", "S,A"),
    ("REP-COR-001", "Juego Correas Dentadas Perfil B-68", "Transmisión", "Jgo", 3.0, 2.0, 32.0, "Estante D-1", "CMP-01,EST-A-01", "T,S,A"),
    ("REP-ELE-001", "Contactor Trifásico 40A Bobina 110V", "Eléctrica", "Und", 2.0, 2.0, 54.0, "Gabinete Eléctrico", "CAL-01,CHL-01,GEN-CAT-600", "S,A"),
]

import time as _time


@st.cache_resource(show_spinner=False)
def _get_pg_pool_state(cloud_url):
    from psycopg2 import pool as pg_pool_mod
    pg_pool = pg_pool_mod.ThreadedConnectionPool(
        minconn=1,
        maxconn=15,
        dsn=cloud_url,
        connect_timeout=10,
        keepalives=1,
        keepalives_idle=30,
        keepalives_interval=10,
        keepalives_count=5,
    )
    return {"pool": pg_pool, "last_used": {}}


class PooledConnection:
    """Envuelve una conexión del pool para devolverla limpia cuando el código llama a conn.close()."""

    def __init__(self, pg_pool, conn, last_used_map):
        self._pool = pg_pool
        self._conn = conn
        self._last_used = last_used_map
        self._returned = False

    def close(self):
        if self._returned:
            return
        self._returned = True
        try:
            from psycopg2.extensions import STATUS_READY
            if self._conn.closed:
                self._last_used.pop(id(self._conn), None)
                self._pool.putconn(self._conn, close=True)
            else:
                if self._conn.status != STATUS_READY:
                    self._conn.rollback()
                self._last_used[id(self._conn)] = _time.monotonic()
                self._pool.putconn(self._conn)
        except Exception:
            try:
                self._last_used.pop(id(self._conn), None)
                self._pool.putconn(self._conn, close=True)
            except Exception:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    def __getattr__(self, name):
        return getattr(self._conn, name)


def get_connection():
    """Retorna conexión SQLite local o conexión reutilizada del pool PostgreSQL (Supabase)."""
    cloud_url = None
    try:
        cloud_url = st.secrets.get("CLOUD_DB_URL", None)
    except Exception:
        cloud_url = None

    if cloud_url:
        from psycopg2.extensions import STATUS_READY
        state = _get_pg_pool_state(cloud_url)
        pg_pool = state["pool"]
        last_used = state["last_used"]
        now_m = _time.monotonic()

        for _ in range(2):
            conn = pg_pool.getconn()
            if conn.closed:
                last_used.pop(id(conn), None)
                pg_pool.putconn(conn, close=True)
                continue
            if (now_m - last_used.get(id(conn), now_m)) > 45.0:
                try:
                    with conn.cursor() as cur_chk:
                        cur_chk.execute("SELECT 1")
                    if conn.status != STATUS_READY:
                        conn.rollback()
                except Exception:
                    last_used.pop(id(conn), None)
                    pg_pool.putconn(conn, close=True)
                    continue
            last_used[id(conn)] = now_m
            return PooledConnection(pg_pool, conn, last_used), "postgres"

        _get_pg_pool_state.clear()
        state = _get_pg_pool_state(cloud_url)
        conn = state["pool"].getconn()
        state["last_used"][id(conn)] = now_m
        return PooledConnection(state["pool"], conn, state["last_used"]), "postgres"

    return sqlite3.connect(DB_FILE, check_same_thread=False), "sqlite"


def _ph(db_type):
    return "%s" if db_type == "postgres" else "?"


def _migrar_columnas_telemetria(c, db_type):
    """Agrega de forma segura las columnas de la Baliza Rev. 2.1 a tablas ya existentes."""
    nuevas_cols = [
        ("perfil_equipo", "TEXT", "'motor'"),
        ("frecuencia_hz", "REAL", "60.0"),
        ("horometro_hrs", "REAL", "0.0"),
        ("pm_intervalo_hrs", "REAL", "2000.0"),
        ("kwh_acum", "REAL", "14598.0"),
        ("ct_ratio", "TEXT", "'100A / 333mV'"),
        ("arranques_hr", "INTEGER", "0"),
        ("ai1_ma", "REAL", "4.0"),
        ("ai2_ma", "REAL", "4.0"),
        ("ai3_ma", "REAL", "4.0"),
        ("ai4_ma", "REAL", "4.0"),
        ("pt100_1", "REAL", "0.0"),
        ("pt100_2", "REAL", "0.0"),
        ("di1", "INTEGER", "0"),
        ("di2", "INTEGER", "0"),
        ("di3", "INTEGER", "0"),
        ("di4", "INTEGER", "0"),
        ("temp_tablero", "REAL", "28.0"),
        ("humedad_tablero", "REAL", "50.0"),
        ("punto_rocio", "REAL", "16.5"),
        ("modbus_json", "TEXT", "'{}'"),
        ("alertas_json", "TEXT", "'[]'"),
    ]

    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'telemetria_equipos'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(telemetria_equipos)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(
                f"ALTER TABLE telemetria_equipos ADD COLUMN {col_name} {col_type} DEFAULT {default_val}"
            )

    # Columna UTC de recepción real en servidor (permite detectar OFFLINE exacto incluso con POST directo del ESP32-S3)
    if "recibido_en" not in existentes:
        if db_type == "postgres":
            # Se añade sin valor retroactivo para que tramas históricas previas queden marcadas como antiguas,
            # y luego se activa DEFAULT NOW() para que toda trama nueva del ESP32-S3 o REST API guarde hora UTC real.
            c.execute("ALTER TABLE telemetria_equipos ADD COLUMN recibido_en TIMESTAMPTZ")
            c.execute("ALTER TABLE telemetria_equipos ALTER COLUMN recibido_en SET DEFAULT NOW()")
        else:
            c.execute("ALTER TABLE telemetria_equipos ADD COLUMN recibido_en TEXT DEFAULT ''")


def _migrar_columnas_plan(c, db_type):
    """Agrega de forma segura las columnas de programación por fecha/hora a plan_mantenimiento_items."""
    nuevas_cols = [
        ("fecha_programada", "TEXT", "''"),
        ("hora_inicio", "TEXT", "''"),
        ("hora_fin", "TEXT", "''"),
        ("duracion_hrs", "REAL", "2.0"),
        ("es_fin_de_semana", "INTEGER", "0"),
        ("estado_agenda", "TEXT", "'Sin agendar'"),
        ("tecnico_slot", "TEXT", "''"),
        ("nota_agenda", "TEXT", "''"),
        ("estado_handover", "TEXT", "'Programado'"),
        ("ts_entregado", "TEXT", "''"),
        ("ts_inicio_loto", "TEXT", "''"),
        ("ts_liberado", "TEXT", "''"),
        ("ts_verificado", "TEXT", "''"),
        ("espera_prod_hrs", "REAL", "0.0"),
        ("ejecucion_real_hrs", "REAL", "0.0"),
    ]

    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'plan_mantenimiento_items'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(plan_mantenimiento_items)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(
                f"ALTER TABLE plan_mantenimiento_items ADD COLUMN {col_name} {col_type} DEFAULT {default_val}"
            )


_USERS_COLS_VERIFIED = False


def _migrar_columnas_users(c, db_type):
    """Agrega las columnas 'role' y 'codigo_empleado' a users y garantiza que 'admin' sea 'superadmin'."""
    global _USERS_COLS_VERIFIED
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'users'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(users)")
        existentes = {row[1].lower() for row in c.fetchall()}

    if "role" not in existentes:
        c.execute("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'usuario'")
    if "codigo_empleado" not in existentes:
        c.execute("ALTER TABLE users ADD COLUMN codigo_empleado TEXT DEFAULT ''")

    c.execute("UPDATE users SET role = 'superadmin' WHERE LOWER(username) = 'admin'")
    c.execute("UPDATE users SET role = 'usuario' WHERE role IS NULL OR TRIM(role) = ''")
    c.execute("UPDATE users SET codigo_empleado = '' WHERE codigo_empleado IS NULL")
    _USERS_COLS_VERIFIED = True


def _ensure_users_cols(conn, c, db_type):
    """Garantiza una vez por proceso que users tenga la columna codigo_empleado incluso sin reiniciar cache_resource."""
    global _USERS_COLS_VERIFIED
    if _USERS_COLS_VERIFIED:
        return
    try:
        _migrar_columnas_users(c, db_type)
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass


def _resolver_codigo_empleado_usuario(c, db_type, username, cod_raw=""):
    """Retorna el codigo_empleado guardado en users, o como respaldo el del técnico vinculado en tecnicos_planta."""
    cod = (cod_raw or "").strip()
    if cod:
        return cod
    u_clean = (username or "").strip()
    if not u_clean:
        return ""
    try:
        ph = _ph(db_type)
        c.execute(
            f"SELECT codigo_empleado FROM tecnicos_planta WHERE LOWER(usuario_vinculado) = LOWER({ph}) AND TRIM(COALESCE(codigo_empleado, '')) <> '' LIMIT 1",
            (u_clean,)
        )
        row_t = c.fetchone()
        if row_t and row_t[0]:
            return str(row_t[0]).strip()
    except Exception:
        pass
    return ""


def _migrar_columnas_balizas(c, db_type):
    """Agrega de forma segura vfd_marca, modbus_slave_id, modo_hardware y ec_air_node_id a balizas_config."""
    nuevas_cols = [
        ("vfd_marca", "TEXT", "'ninguno'"),
        ("modbus_slave_id", "INTEGER", "1"),
        ("modo_hardware", "TEXT", "'baliza_cableada'"),
        ("ec_air_node_id", "TEXT", "''"),
        ("agua_dureza_ca", "REAL", "120.0"),
        ("agua_alcalinidad", "REAL", "110.0"),
        ("baliza_padre_id", "TEXT", "''"),
        ("dose_config_json", "TEXT", "'{}'"),
    ]
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'balizas_config'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(balizas_config)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(f"ALTER TABLE balizas_config ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")


def _migrar_columnas_tecnicos(c, db_type):
    """Agrega campos de ficha ampliada y certificaciones/PRL a tecnicos_planta."""
    nuevas_cols = [
        ("codigo_empleado", "TEXT", "''"),
        ("telefono", "TEXT", "''"),
        ("email", "TEXT", "''"),
        ("fecha_ingreso", "TEXT", "''"),
        ("certificaciones_json", "TEXT", "'[]'"),
        ("tarifa_hora", "REAL", "0.0"),
        ("usuario_vinculado", "TEXT", "''"),
        ("pin_firma", "TEXT", "''"),
        ("codigo_rfid", "TEXT", "''"),
    ]
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'tecnicos_planta'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(tecnicos_planta)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(f"ALTER TABLE tecnicos_planta ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")


def _migrar_columnas_tickets(c, db_type):
    """Agrega campos prioridad y tecnico_asignado a la tabla tickets si no existen."""
    nuevas_cols = [
        ("prioridad", "TEXT", "'Media'"),
        ("tecnico_asignado", "TEXT", "''"),
    ]
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'tickets'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(tickets)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(f"ALTER TABLE tickets ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")


def _migrar_columnas_repuestos_mov(c, db_type):
    """Agrega costo_unitario a repuestos_movimientos para congelar el precio histórico en cada consumo."""
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'repuestos_movimientos'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(repuestos_movimientos)")
        existentes = {row[1].lower() for row in c.fetchall()}

    if "costo_unitario" not in existentes:
        c.execute("ALTER TABLE repuestos_movimientos ADD COLUMN costo_unitario REAL DEFAULT 0.0")


def _migrar_columnas_equipos_fichas(c, db_type):
    """Agrega subcomponentes (Árbol de Equipos) y control de horómetro/km manual a equipos_fichas."""
    nuevas_cols = [
        ("subcomponentes_json", "TEXT", "'[]'"),
        ("unidad_uso", "TEXT", "'hrs'"),
        ("lectura_uso_actual", "REAL", "0.0"),
        ("intervalo_pm_uso", "REAL", "250.0"),
        ("ultima_lectura_pm_uso", "REAL", "0.0"),
    ]
    if db_type == "postgres":
        c.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_name = 'equipos_fichas'
        """)
        existentes = {row[0].lower() for row in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(equipos_fichas)")
        existentes = {row[1].lower() for row in c.fetchall()}

    for col_name, col_type, default_val in nuevas_cols:
        if col_name.lower() not in existentes:
            c.execute(f"ALTER TABLE equipos_fichas ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")


def _migrar_columnas_checklists(c, db_type):
    """Extiende checklist_plantillas y checklist_ejecuciones para Inspección de Equipos (tablet, fotos, bloqueo y auditoría)."""
    if db_type == "postgres":
        c.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'checklist_plantillas'")
        ex_p = {r[0].lower() for r in c.fetchall()}
        c.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'checklist_ejecuciones'")
        ex_e = {r[0].lower() for r in c.fetchall()}
    else:
        c.execute("PRAGMA table_info(checklist_plantillas)")
        ex_p = {r[1].lower() for r in c.fetchall()}
        c.execute("PRAGMA table_info(checklist_ejecuciones)")
        ex_e = {r[1].lower() for r in c.fetchall()}

    for col_name, col_type, default_val in [
        ("tipo_inspeccion", "TEXT", "'Preventivo'"),
        ("documento_ref", "TEXT", "''"),
        ("area_asignada", "TEXT", "''"),
        ("equipo_asignado", "TEXT", "''"),
        ("codigo_equipo_asignado", "TEXT", "''"),
        ("reglas_iot_json", "TEXT", "'[]'"),
    ]:
        if col_name.lower() not in ex_p:
            c.execute(f"ALTER TABLE checklist_plantillas ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")

    for col_name, col_type, default_val in [
        ("tipo_inspeccion", "TEXT", "'Preventivo'"),
        ("bloqueado", "INTEGER", "1"),
        ("version_num", "INTEGER", "1"),
        ("edicion_habilitada_por", "TEXT", "''"),
        ("motivo_edicion", "TEXT", "''"),
        ("fecha_habilitacion_edicion", "TEXT", "''"),
        ("historial_ediciones_json", "TEXT", "'[]'"),
        ("fotos_json", "TEXT", "'[]'"),
        ("ticket_generado_codigo", "TEXT", "''"),
        ("origen_ejecucion", "TEXT", "'Manual'"),
        ("trazabilidad_iot_json", "TEXT", "'[]'"),
    ]:
        if col_name.lower() not in ex_e:
            c.execute(f"ALTER TABLE checklist_ejecuciones ADD COLUMN {col_name} {col_type} DEFAULT {default_val}")


def init_db():
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    pk_auto = "SERIAL PRIMARY KEY" if db_type == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"

    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL,
            name TEXT NOT NULL,
            departamento TEXT NOT NULL,
            role TEXT DEFAULT 'usuario',
            codigo_empleado TEXT DEFAULT ''
        )
    """)
    _migrar_columnas_users(c, db_type)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS login_history (
            id {pk_auto},
            username TEXT,
            name TEXT,
            departamento TEXT,
            date TEXT,
            time TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS matriz_solicitudes (
            anio TEXT,
            mes TEXT,
            area TEXT,
            creadas INTEGER DEFAULT 0,
            resueltas INTEGER DEFAULT 0,
            prev_programados INTEGER DEFAULT 0,
            prev_realizados INTEGER DEFAULT 0,
            corr_realizados INTEGER DEFAULT 0,
            PRIMARY KEY (anio, mes, area)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            codigo TEXT PRIMARY KEY,
            estado TEXT DEFAULT 'Abierto',
            anio TEXT,
            mes TEXT,
            fecha_visual TEXT,
            hora_visual TEXT,
            area TEXT,
            sala TEXT,
            equipo TEXT,
            codigo_equipo TEXT,
            solicitante TEXT,
            codigo_empleado TEXT,
            origen TEXT,
            tipo_tarea TEXT,
            descripcion TEXT,
            tipo_falla TEXT,
            tecnico TEXT,
            accion_tomada TEXT,
            hora_inicio TEXT,
            hora_fin TEXT,
            tiempo_total TEXT,
            prioridad TEXT DEFAULT 'Media',
            tecnico_asignado TEXT DEFAULT ''
        )
    """)
    _migrar_columnas_tickets(c, db_type)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS historial_fallas (
            id {pk_auto},
            anio TEXT,
            mes TEXT,
            area TEXT,
            sala TEXT,
            equipo TEXT,
            codigo_equipo TEXT,
            detalle TEXT,
            averias INTEGER DEFAULT 1,
            tiempo REAL DEFAULT 0.0,
            impacto TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS parametros (
            scope TEXT PRIMARY KEY,
            meta_mttr REAL DEFAULT 3.0
        )
    """)

    c.execute("SELECT COUNT(*) FROM users WHERE LOWER(username) = 'admin'")
    if c.fetchone()[0] == 0:
        c.execute(
            f"INSERT INTO users (username, password, name, departamento, role) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
            ('admin', '123', 'Administrador Principal', 'Mantenimiento', 'superadmin')
        )
    else:
        c.execute("UPDATE users SET role = 'superadmin' WHERE LOWER(username) = 'admin'")

    c.execute("SELECT COUNT(*) FROM config WHERE key = 'maestros'")
    if c.fetchone()[0] == 0:
        default_cfg = {
            "equiposPorArea": DEFAULT_EQUIPOS_POR_AREA,
            "salasPorArea": DEFAULT_SALAS_POR_AREA,
            "departamentos": DEFAULT_DEPARTAMENTOS
        }
        c.execute(f"INSERT INTO config (key, value) VALUES ('maestros', {ph})", (json.dumps(default_cfg),))
        conn.commit()

    c.execute("SELECT COUNT(*) FROM matriz_solicitudes")
    if c.fetchone()[0] == 0:
        areas = list(DEFAULT_EQUIPOS_POR_AREA.keys())
        for anio in ANIOS_PORTAL:
            for mes in NOMBRES_MESES:
                for area in areas:
                    c.execute(f"""
                        INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                        VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
                    """, (anio, mes, area))

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS telemetria_equipos (
            id {pk_auto},
            baliza_id TEXT NOT NULL,
            codigo_equipo TEXT NOT NULL,
            equipo TEXT NOT NULL,
            area TEXT NOT NULL,
            sala TEXT,
            perfil_equipo TEXT DEFAULT 'motor',
            timestamp TEXT NOT NULL,
            v_l1_l2 REAL DEFAULT 0.0,
            v_l2_l3 REAL DEFAULT 0.0,
            v_l3_l1 REAL DEFAULT 0.0,
            voltaje_prom REAL DEFAULT 0.0,
            desequilibrio_v_pct REAL DEFAULT 0.0,
            i_l1 REAL DEFAULT 0.0,
            i_l2 REAL DEFAULT 0.0,
            i_l3 REAL DEFAULT 0.0,
            corriente_prom REAL DEFAULT 0.0,
            desbalance_i_pct REAL DEFAULT 0.0,
            potencia_kw REAL DEFAULT 0.0,
            factor_potencia REAL DEFAULT 0.0,
            frecuencia_hz REAL DEFAULT 60.0,
            horometro_hrs REAL DEFAULT 0.0,
            pm_intervalo_hrs REAL DEFAULT 2000.0,
            kwh_acum REAL DEFAULT 14598.0,
            ct_ratio TEXT DEFAULT '100A / 333mV',
            arranques_hr INTEGER DEFAULT 0,
            temperatura REAL DEFAULT 0.0,
            vibracion_rms REAL DEFAULT 0.0,
            ai1_ma REAL DEFAULT 4.0,
            ai2_ma REAL DEFAULT 4.0,
            ai3_ma REAL DEFAULT 4.0,
            ai4_ma REAL DEFAULT 4.0,
            pt100_1 REAL DEFAULT 0.0,
            pt100_2 REAL DEFAULT 0.0,
            di1 INTEGER DEFAULT 0,
            di2 INTEGER DEFAULT 0,
            di3 INTEGER DEFAULT 0,
            di4 INTEGER DEFAULT 0,
            temp_tablero REAL DEFAULT 28.0,
            humedad_tablero REAL DEFAULT 50.0,
            punto_rocio REAL DEFAULT 16.5,
            modbus_json TEXT DEFAULT '{{}}',
            alertas_json TEXT DEFAULT '[]',
            estado TEXT DEFAULT 'OPERANDO',
            recibido_en {"TIMESTAMPTZ DEFAULT NOW()" if db_type == "postgres" else "TEXT DEFAULT ''"}
        )
    """)

    _migrar_columnas_telemetria(c, db_type)

    # Catálogo editable de perfiles de sensores (permite crear, clonar, editar y borrar por industria)
    c.execute("""
        CREATE TABLE IF NOT EXISTS perfiles_baliza (
            perfil_key TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            icono TEXT DEFAULT '⚙️',
            config_json TEXT NOT NULL,
            modulos_default_json TEXT NOT NULL,
            es_sistema INTEGER DEFAULT 0
        )
    """)

    c.execute("SELECT COUNT(*) FROM perfiles_baliza")
    if c.fetchone()[0] == 0:
        for p_key, p_cfg in PERFILES_BALIZA.items():
            mods_def = DEFAULT_MODULOS_POR_PERFIL.get(p_key, DEFAULT_MODULOS_POR_PERFIL["motor"])
            es_sist = 1 if p_key == "motor" else 0
            c.execute(
                f"INSERT INTO perfiles_baliza (perfil_key, nombre, icono, config_json, modulos_default_json, es_sistema) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (
                    p_key,
                    p_cfg["nombre"],
                    p_cfg.get("icono", "⚙️"),
                    json.dumps(p_cfg, ensure_ascii=False),
                    json.dumps(mods_def, ensure_ascii=False),
                    es_sist,
                )
            )

    # Garantizar que los perfiles nativos 'motor_vfd' y 'ec_air' existan también en bases de datos creadas previamente
    for _pk_native in ("motor_vfd", "ec_air", "ec_hydro", "ec_dose", "ec_diff"):
        c.execute(f"SELECT COUNT(*) FROM perfiles_baliza WHERE perfil_key = {ph}", (_pk_native,))
        if c.fetchone()[0] == 0 and _pk_native in PERFILES_BALIZA:
            c.execute(
                f"INSERT INTO perfiles_baliza (perfil_key, nombre, icono, config_json, modulos_default_json, es_sistema) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (
                    _pk_native,
                    PERFILES_BALIZA[_pk_native]["nombre"],
                    PERFILES_BALIZA[_pk_native]["icono"],
                    json.dumps(PERFILES_BALIZA[_pk_native], ensure_ascii=False),
                    json.dumps(DEFAULT_MODULOS_POR_PERFIL[_pk_native], ensure_ascii=False),
                    0,
                )
            )

    # Configuración de balizas IoT asignadas por equipo real (planta cliente o demo)
    c.execute("""
        CREATE TABLE IF NOT EXISTS balizas_config (
            baliza_id TEXT PRIMARY KEY,
            codigo_equipo TEXT NOT NULL,
            equipo TEXT NOT NULL,
            area TEXT NOT NULL,
            sala TEXT DEFAULT '',
            perfil_equipo TEXT DEFAULT 'motor',
            voltaje_nom REAL DEFAULT 480.0,
            ct_ratio TEXT DEFAULT '100A / 333mV',
            pm_intervalo_hrs REAL DEFAULT 2000.0,
            horometro_base REAL DEFAULT 0.0,
            modulos_json TEXT DEFAULT '{}',
            es_demo INTEGER DEFAULT 0,
            activa INTEGER DEFAULT 1,
            vfd_marca TEXT DEFAULT 'ninguno',
            modbus_slave_id INTEGER DEFAULT 1,
            modo_hardware TEXT DEFAULT 'baliza_cableada',
            ec_air_node_id TEXT DEFAULT '',
            agua_dureza_ca REAL DEFAULT 120.0,
            agua_alcalinidad REAL DEFAULT 110.0,
            baliza_padre_id TEXT DEFAULT '',
            dose_config_json TEXT DEFAULT '{}'
        )
    """)
    _migrar_columnas_balizas(c, db_type)

    c.execute("""
        CREATE TABLE IF NOT EXISTS plan_equipos_seleccionados (
            anio TEXT,
            mes TEXT,
            area TEXT,
            equipos_json TEXT DEFAULT '[]',
            PRIMARY KEY (anio, mes, area)
        )
    """)

    # Programa Anual de Mantenimiento Preventivo (importable desde Excel/CSV + editable/reprogramable por mes)
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS plan_mantenimiento_items (
            id {pk_auto},
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            area TEXT NOT NULL,
            sala TEXT DEFAULT '',
            codigo_equipo TEXT DEFAULT '',
            equipo TEXT NOT NULL,
            marca TEXT DEFAULT '',
            disciplina TEXT DEFAULT '',
            tipo_pm TEXT NOT NULL DEFAULT 'Mensual',
            codigo_frec TEXT DEFAULT 'M',
            origen TEXT DEFAULT 'Archivo',
            estado TEXT DEFAULT 'Pendiente',
            observaciones TEXT DEFAULT '',
            fecha_programada TEXT DEFAULT '',
            hora_inicio TEXT DEFAULT '',
            hora_fin TEXT DEFAULT '',
            duracion_hrs REAL DEFAULT 2.0,
            es_fin_de_semana INTEGER DEFAULT 0,
            estado_agenda TEXT DEFAULT 'Sin agendar',
            tecnico_slot TEXT DEFAULT '',
            nota_agenda TEXT DEFAULT ''
        )
    """)

    _migrar_columnas_plan(c, db_type)

    # Ventanas ocupadas / cronograma de Producción por mes para cruce automático
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS produccion_bloqueos (
            id {pk_auto},
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora_inicio TEXT NOT NULL,
            hora_fin TEXT NOT NULL,
            area TEXT DEFAULT '',
            sala TEXT DEFAULT '',
            codigo_equipo TEXT DEFAULT '',
            equipo TEXT DEFAULT '',
            actividad TEXT DEFAULT '',
            origen_formato TEXT DEFAULT ''
        )
    """)

    # Migración automática de selecciones heredadas (plan_equipos_seleccionados -> plan_mantenimiento_items)
    c.execute("SELECT COUNT(*) FROM plan_mantenimiento_items")
    if c.fetchone()[0] == 0:
        c.execute("SELECT anio, mes, area, equipos_json FROM plan_equipos_seleccionados")
        for leg_anio, leg_mes, leg_area, leg_json in c.fetchall():
            try:
                eq_list = json.loads(leg_json or "[]")
            except Exception:
                eq_list = []
            for eq_label in eq_list:
                eq_lbl = str(eq_label).strip()
                if not eq_lbl:
                    continue
                cod_eq = ""
                nom_eq = eq_lbl
                m_cod = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", eq_lbl)
                if m_cod:
                    nom_eq = m_cod.group(1).strip()
                    cod_eq = m_cod.group(2).strip()
                c.execute(f"""
                    INSERT INTO plan_mantenimiento_items (
                        anio, mes, area, sala, codigo_equipo, equipo, marca, disciplina,
                        tipo_pm, codigo_frec, origen, estado, observaciones
                    ) VALUES ({', '.join([ph]*13)})
                """, (
                    leg_anio, leg_mes, leg_area, "", cod_eq, nom_eq, "", "",
                    "Mensual", "M", "Manual", "Pendiente", ""
                ))

    # --- TABLAS DE AUTONOMÍA TOTAL (HANDOVER, CAMBIOS PM, TÉCNICOS REALES, CHECKLISTS, REPUESTOS, RCA, ALERTAS, DOCS) ---
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS solicitudes_cambio_pm (
            id {pk_auto},
            plan_item_id INTEGER NOT NULL,
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            equipo TEXT NOT NULL,
            codigo_equipo TEXT DEFAULT '',
            area TEXT DEFAULT '',
            fecha_actual TEXT DEFAULT '',
            hora_actual TEXT DEFAULT '',
            solicitante TEXT NOT NULL,
            departamento TEXT DEFAULT '',
            motivo TEXT NOT NULL,
            estado TEXT DEFAULT 'Pendiente',
            fecha_creacion TEXT NOT NULL,
            fecha_resolucion TEXT DEFAULT '',
            resuelto_por TEXT DEFAULT '',
            nueva_fecha_asignada TEXT DEFAULT ''
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS tecnicos_planta (
            id {pk_auto},
            nombre TEXT NOT NULL,
            especialidad TEXT NOT NULL DEFAULT 'Multidisciplinario',
            turno TEXT DEFAULT 'Diurno 08:00-17:00',
            activo INTEGER DEFAULT 1,
            ausencias_json TEXT DEFAULT '[]',
            codigo_empleado TEXT DEFAULT '',
            telefono TEXT DEFAULT '',
            email TEXT DEFAULT '',
            fecha_ingreso TEXT DEFAULT '',
            certificaciones_json TEXT DEFAULT '[]'
        )
    """)
    _migrar_columnas_tecnicos(c, db_type)

    c.execute("SELECT COUNT(*) FROM tecnicos_planta")
    if c.fetchone()[0] == 0:
        default_tecs = [
            ("Técnico 1 — Eléctrica", "Eléctrica", "Diurno 08:00-17:00", 1, "[]"),
            ("Técnico 2 — Mecánica", "Mecánica", "Diurno 08:00-17:00", 1, "[]"),
            ("Técnico 3 — Mecánica", "Mecánica", "Diurno 08:00-17:00", 1, "[]"),
            ("Técnico 4 — Instrumentación", "Instrumentación", "Diurno 08:00-17:00", 1, "[]"),
            ("Técnico 5 — HVAC / Servicios", "HVAC / Servicios", "Diurno 08:00-17:00", 1, "[]"),
        ]
        for row_t in default_tecs:
            c.execute(
                f"INSERT INTO tecnicos_planta (nombre, especialidad, turno, activo, ausencias_json) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
                row_t
            )

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS checklist_plantillas (
            id {pk_auto},
            clave_perfil TEXT NOT NULL,
            frecuencia TEXT NOT NULL DEFAULT 'ALL',
            titulo TEXT NOT NULL,
            items_json TEXT NOT NULL
        )
    """)

    c.execute("SELECT COUNT(*) FROM checklist_plantillas")
    if c.fetchone()[0] == 0:
        for tpl in _DEFAULT_CHECKLIST_PLANTILLAS:
            c.execute(
                f"INSERT INTO checklist_plantillas (clave_perfil, frecuencia, titulo, items_json) VALUES ({ph}, {ph}, {ph}, {ph})",
                (tpl["clave_perfil"], tpl["frecuencia"], tpl["titulo"], json.dumps(tpl["items"], ensure_ascii=False))
            )
    else:
        c.execute("SELECT COUNT(*) FROM checklist_plantillas WHERE clave_perfil = 'motor_vfd'")
        if c.fetchone()[0] == 0:
            tpl_vfd = next((t for t in _DEFAULT_CHECKLIST_PLANTILLAS if t["clave_perfil"] == "motor_vfd"), None)
            if tpl_vfd:
                c.execute(
                    f"INSERT INTO checklist_plantillas (clave_perfil, frecuencia, titulo, items_json) VALUES ({ph}, {ph}, {ph}, {ph})",
                    (tpl_vfd["clave_perfil"], tpl_vfd["frecuencia"], tpl_vfd["titulo"], json.dumps(tpl_vfd["items"], ensure_ascii=False))
                )

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS checklist_ejecuciones (
            id {pk_auto},
            plan_item_id INTEGER,
            ticket_codigo TEXT DEFAULT '',
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            area TEXT NOT NULL,
            sala TEXT DEFAULT '',
            codigo_equipo TEXT DEFAULT '',
            equipo TEXT NOT NULL,
            tipo_pm TEXT DEFAULT '',
            titulo_checklist TEXT DEFAULT '',
            tecnico TEXT NOT NULL,
            firma_digital TEXT DEFAULT '',
            fecha_ejecucion TEXT NOT NULL,
            resultado TEXT DEFAULT 'Conforme',
            observaciones TEXT DEFAULT '',
            respuestas_json TEXT NOT NULL,
            repuestos_json TEXT DEFAULT '[]'
        )
    """)
    _migrar_columnas_checklists(c, db_type)

    # Sembrar plantillas iniciales de Inspección Diaria y Correctivo faltantes por perfil (con reglas IoT base)
    for tpl_d in _DEFAULT_INSPECCION_DIARIA_PLANTILLAS:
        reglas_def = (
            _DEFAULT_REGLAS_IOT_DIARIA_POR_PERFIL.get(tpl_d["clave_perfil"], [])
            if tpl_d["tipo_inspeccion"] == "Inspección Diaria"
            else []
        )
        reglas_def_j = json.dumps(reglas_def, ensure_ascii=False)
        c.execute(
            f"SELECT id, reglas_iot_json FROM checklist_plantillas WHERE LOWER(clave_perfil) = LOWER({ph}) AND tipo_inspeccion = {ph}",
            (tpl_d["clave_perfil"], tpl_d["tipo_inspeccion"])
        )
        exist_rows_d = c.fetchall()
        if not exist_rows_d:
            c.execute(
                f"INSERT INTO checklist_plantillas (clave_perfil, frecuencia, titulo, items_json, tipo_inspeccion, documento_ref, reglas_iot_json) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (
                    tpl_d["clave_perfil"], tpl_d["frecuencia"], tpl_d["titulo"],
                    json.dumps(tpl_d["items"], ensure_ascii=False),
                    tpl_d["tipo_inspeccion"], tpl_d.get("documento_ref", ""),
                    reglas_def_j,
                )
            )
        elif reglas_def:
            # Si una plantilla semilla existente aún no tiene reglas IoT configuradas, cargar las por defecto sin pisar ediciones
            for r_id_d, r_iot_j in exist_rows_d:
                if not (r_iot_j or "").strip() or (r_iot_j or "").strip() == "[]":
                    c.execute(
                        f"UPDATE checklist_plantillas SET reglas_iot_json = {ph} WHERE id = {ph}",
                        (reglas_def_j, int(r_id_d))
                    )

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS repuestos_inventario (
            id {pk_auto},
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT DEFAULT 'General',
            unidad TEXT DEFAULT 'Und',
            stock_actual REAL DEFAULT 0.0,
            stock_minimo REAL DEFAULT 2.0,
            costo_unitario REAL DEFAULT 0.0,
            ubicacion TEXT DEFAULT 'Almacén Mant.',
            equipos_asociados TEXT DEFAULT '',
            frecuencias_pm TEXT DEFAULT 'M,T,S,A'
        )
    """)

    c.execute("SELECT COUNT(*) FROM repuestos_inventario")
    if c.fetchone()[0] == 0:
        for sp in _DEFAULT_REPUESTOS_STARTER:
            c.execute(f"""
                INSERT INTO repuestos_inventario (
                    codigo, nombre, categoria, unidad, stock_actual, stock_minimo,
                    costo_unitario, ubicacion, equipos_asociados, frecuencias_pm
                ) VALUES ({', '.join([ph]*10)})
            """, sp)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS repuestos_movimientos (
            id {pk_auto},
            repuesto_id INTEGER NOT NULL,
            codigo_repuesto TEXT DEFAULT '',
            nombre_repuesto TEXT DEFAULT '',
            tipo TEXT NOT NULL,
            cantidad REAL NOT NULL,
            referencia_ot TEXT DEFAULT '',
            equipo TEXT DEFAULT '',
            usuario TEXT DEFAULT '',
            fecha TEXT NOT NULL,
            nota TEXT DEFAULT '',
            costo_unitario REAL DEFAULT 0.0
        )
    """)
    _migrar_columnas_repuestos_mov(c, db_type)

    c.execute("""
        CREATE TABLE IF NOT EXISTS presupuesto_mantenimiento (
            anio TEXT PRIMARY KEY,
            moneda TEXT DEFAULT 'USD',
            simbolo TEXT DEFAULT '$',
            tarifa_default REAL DEFAULT 25.0,
            monto_anual REAL DEFAULT 0.0,
            mensual_json TEXT DEFAULT '{}',
            categorias_json TEXT DEFAULT '{}'
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS gastos_mantenimiento (
            id {pk_auto},
            fecha TEXT NOT NULL,
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            area TEXT DEFAULT '',
            equipo TEXT DEFAULT '',
            codigo_equipo TEXT DEFAULT '',
            categoria TEXT NOT NULL,
            tipo_tarea TEXT DEFAULT 'Correctivo',
            proveedor TEXT DEFAULT '',
            factura TEXT DEFAULT '',
            descripcion TEXT NOT NULL,
            monto REAL NOT NULL DEFAULT 0.0,
            ot_codigo TEXT DEFAULT '',
            usuario TEXT DEFAULT ''
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS analisis_rca (
            id {pk_auto},
            fecha TEXT NOT NULL,
            area TEXT NOT NULL,
            equipo TEXT NOT NULL,
            codigo_equipo TEXT DEFAULT '',
            problema TEXT NOT NULL,
            porque_1 TEXT DEFAULT '',
            porque_2 TEXT DEFAULT '',
            porque_3 TEXT DEFAULT '',
            porque_4 TEXT DEFAULT '',
            porque_5 TEXT DEFAULT '',
            causa_raiz TEXT NOT NULL,
            accion_correctiva TEXT NOT NULL,
            ajuste_pm_sugerido TEXT DEFAULT '',
            responsable TEXT DEFAULT '',
            estado TEXT DEFAULT 'Abierto'
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS alertas_automaticas (
            id {pk_auto},
            timestamp TEXT NOT NULL,
            tipo TEXT NOT NULL,
            severidad TEXT DEFAULT 'Media',
            titulo TEXT NOT NULL,
            detalle TEXT DEFAULT '',
            referencia TEXT DEFAULT '',
            estado TEXT DEFAULT 'Activa',
            canal_enviado TEXT DEFAULT 'Portal'
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS equipos_documentos (
            id {pk_auto},
            area TEXT NOT NULL,
            codigo_equipo TEXT DEFAULT '',
            equipo TEXT NOT NULL,
            titulo TEXT NOT NULL,
            tipo_doc TEXT DEFAULT 'Manual',
            url_referencia TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            fecha_carga TEXT NOT NULL
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS equipos_fichas (
            equipo_key TEXT PRIMARY KEY,
            area TEXT NOT NULL,
            sala TEXT DEFAULT '',
            equipo TEXT NOT NULL,
            codigo_equipo TEXT DEFAULT '',
            estado_operativo TEXT DEFAULT 'Operando',
            criticidad TEXT DEFAULT 'B',
            marca TEXT DEFAULT '',
            modelo TEXT DEFAULT '',
            num_serie TEXT DEFAULT '',
            anio_fabricacion TEXT DEFAULT '',
            potencia TEXT DEFAULT '',
            proveedor TEXT DEFAULT '',
            fecha_compra TEXT DEFAULT '',
            fecha_garantia TEXT DEFAULT '',
            valor_reposicion REAL DEFAULT 0.0,
            vida_util_anios INTEGER DEFAULT 10,
            calibraciones_json TEXT DEFAULT '[]',
            notas TEXT DEFAULT '',
            ultima_actualizacion TEXT DEFAULT '',
            subcomponentes_json TEXT DEFAULT '[]',
            unidad_uso TEXT DEFAULT 'hrs',
            lectura_uso_actual REAL DEFAULT 0.0,
            intervalo_pm_uso REAL DEFAULT 250.0,
            ultima_lectura_pm_uso REAL DEFAULT 0.0
        )
    """)
    _migrar_columnas_equipos_fichas(c, db_type)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS equipos_horometros_log (
            id {pk_auto},
            equipo_key TEXT NOT NULL,
            area TEXT NOT NULL,
            equipo TEXT NOT NULL,
            codigo_equipo TEXT DEFAULT '',
            fecha TEXT NOT NULL,
            lectura_anterior REAL DEFAULT 0.0,
            lectura_nueva REAL DEFAULT 0.0,
            delta_uso REAL DEFAULT 0.0,
            unidad TEXT DEFAULT 'hrs',
            tecnico TEXT DEFAULT '',
            observaciones TEXT DEFAULT ''
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS herramientas_inventario (
            id {pk_auto},
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            categoria TEXT DEFAULT 'General Taller',
            marca_modelo TEXT DEFAULT '',
            num_serie TEXT DEFAULT '',
            ubicacion TEXT DEFAULT 'Pañol Central',
            estado TEXT DEFAULT 'Disponible',
            tecnico_asignado TEXT DEFAULT '',
            fecha_asignacion TEXT DEFAULT '',
            requiere_calibracion INTEGER DEFAULT 0,
            fecha_calibracion TEXT DEFAULT '',
            vencimiento_calibracion TEXT DEFAULT '',
            notas TEXT DEFAULT ''
        )
    """)

    c.execute("SELECT COUNT(*) FROM herramientas_inventario")
    if c.fetchone()[0] == 0:
        for h_row in _DEFAULT_HERRAMIENTAS_STARTER:
            c.execute(f"""
                INSERT INTO herramientas_inventario (
                    codigo, nombre, categoria, marca_modelo, num_serie, ubicacion,
                    estado, tecnico_asignado, fecha_asignacion, requiere_calibracion,
                    fecha_calibracion, vencimiento_calibracion, notas
                ) VALUES ({', '.join([ph]*13)})
            """, h_row)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS herramientas_movimientos (
            id {pk_auto},
            herramienta_id INTEGER NOT NULL,
            codigo_herramienta TEXT DEFAULT '',
            nombre_herramienta TEXT DEFAULT '',
            accion TEXT NOT NULL,
            tecnico TEXT DEFAULT '',
            ot_referencia TEXT DEFAULT '',
            fecha TEXT NOT NULL,
            usuario TEXT DEFAULT '',
            nota TEXT DEFAULT ''
        )
    """)

    _ensure_cajas_herramientas_tables(c, db_type)
    _ensure_asistencia_extras_tables(c, db_type)

    # Sincronizar prev_programados y prev_realizados de cualquier año ya cargado en plan_mantenimiento_items
    c.execute("SELECT DISTINCT anio FROM plan_mantenimiento_items")
    anios_plan_exist = [r[0] for r in c.fetchall()]
    for a_sync in anios_plan_exist:
        _sync_matriz_prev_programados_conn(c, db_type, a_sync)

    # Índices de alto rendimiento para consultas frecuentes
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS beta_historial (
            id {pk_auto},
            timestamp TEXT NOT NULL,
            username TEXT DEFAULT '',
            nombre_usuario TEXT DEFAULT '',
            departamento TEXT DEFAULT '',
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            modelo TEXT DEFAULT '',
            tools_json TEXT DEFAULT '[]',
            origen TEXT DEFAULT 'chat'
        )
    """)

    indices_sql = [
        "CREATE INDEX IF NOT EXISTS idx_tel_baliza_id ON telemetria_equipos (baliza_id, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_tel_codigo_id ON telemetria_equipos (codigo_equipo, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_tickets_estado ON tickets (estado)",
        "CREATE INDEX IF NOT EXISTS idx_plan_anio_mes_area ON plan_mantenimiento_items (anio, mes, area)",
        "CREATE INDEX IF NOT EXISTS idx_prod_bloq_anio_mes ON produccion_bloqueos (anio, mes, fecha)",
        "CREATE INDEX IF NOT EXISTS idx_chk_exec_plan_item ON checklist_ejecuciones (plan_item_id, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_beta_hist_user ON beta_historial (username, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_caja_herr_tec ON herramientas_caja_tecnico (tecnico_id, activa)",
        "CREATE INDEX IF NOT EXISTS idx_actas_caja_tec ON herramientas_actas_caja (tecnico_id, version_num DESC)",
        "CREATE INDEX IF NOT EXISTS idx_arqueos_caja_tec ON herramientas_arqueos_caja (tecnico_id, id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_asist_tec_fecha ON asistencia_tecnicos (tecnico_id, fecha DESC)",
        "CREATE INDEX IF NOT EXISTS idx_asist_estado ON asistencia_tecnicos (estado, fecha DESC)",
        "CREATE INDEX IF NOT EXISTS idx_hextras_anio_mes ON horas_extras_registro (anio, mes, area)",
    ]
    for idx_q in indices_sql:
        try:
            c.execute(idx_q)
        except Exception:
            pass

    conn.commit()
    conn.close()


# --- FUNCIONES CRUD ---

def get_config():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT value FROM config WHERE key = 'maestros'")
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        return json.loads(row[0])
    return {
        "equiposPorArea": DEFAULT_EQUIPOS_POR_AREA,
        "salasPorArea": DEFAULT_SALAS_POR_AREA,
        "departamentos": DEFAULT_DEPARTAMENTOS
    }


def save_config(cfg_dict):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE config SET value = {ph} WHERE key = 'maestros'", (json.dumps(cfg_dict),))
    conn.commit()
    conn.close()


# ==============================================================================
# CONTROL DE SESIONES, MODO TALLER Y RECONEXIÓN PERSISTENTE
# ==============================================================================

DEFAULT_SESION_CFG = {
    "timeout_min": 30,             # 0 = Nunca cerrar sesión; >0 = minutos de inactividad
    "accion_expiracion": "logout", # "logout" (cerrar sesión) | "inicio" (volver a Pantalla de Inicio)
    "retorno_inicio_min": 5,       # Minutos para volver a Pantalla de Inicio si está en otra pestaña (0 = desactivado)
    "excepciones_usuario": {},     # {username_lower: {"username": str, "timeout_min": int, "accion_expiracion": str, "retorno_inicio_min": int, "modo_taller_auto": bool}}
}


def get_sesion_config(cfg=None):
    """Retorna la configuración normalizada de duración de sesión y modo taller."""
    if cfg is None:
        cfg = get_config()
    raw = cfg.get("sesion_cfg") if isinstance(cfg.get("sesion_cfg"), dict) else {}
    try:
        t_min = int(raw.get("timeout_min", 30))
    except Exception:
        t_min = 30
    if t_min < 0:
        t_min = 0

    accion = str(raw.get("accion_expiracion") or "logout").strip().lower()
    if accion not in ("logout", "inicio"):
        accion = "logout"

    try:
        ret_min = int(raw.get("retorno_inicio_min", 5))
    except Exception:
        ret_min = 5
    if ret_min < 0:
        ret_min = 0

    exc_clean = {}
    raw_exc = raw.get("excepciones_usuario") if isinstance(raw.get("excepciones_usuario"), dict) else {}
    for k_u, v_u in raw_exc.items():
        if not isinstance(v_u, dict):
            continue
        u_orig = str(v_u.get("username") or k_u or "").strip()
        if not u_orig:
            continue
        try:
            u_tmin = int(v_u.get("timeout_min", 0))
        except Exception:
            u_tmin = 0
        u_acc = str(v_u.get("accion_expiracion") or "inicio").strip().lower()
        if u_acc not in ("logout", "inicio"):
            u_acc = "inicio"
        try:
            u_ret = int(v_u.get("retorno_inicio_min", 5))
        except Exception:
            u_ret = 5
        exc_clean[u_orig.lower()] = {
            "username": u_orig,
            "timeout_min": max(0, u_tmin),
            "accion_expiracion": u_acc,
            "retorno_inicio_min": max(0, u_ret),
            "modo_taller_auto": bool(v_u.get("modo_taller_auto", False)),
        }

    return {
        "timeout_min": t_min,
        "accion_expiracion": accion,
        "retorno_inicio_min": ret_min,
        "excepciones_usuario": exc_clean,
    }


def save_sesion_config(sesion_dict):
    """Guarda la política global y excepciones por usuario de sesiones en config."""
    cfg = get_config()
    norm = get_sesion_config({"sesion_cfg": sesion_dict})
    cfg["sesion_cfg"] = norm
    save_config(cfg)
    return True, "Configuración de sesiones y Modo Taller guardada correctamente."


def resolver_politica_sesion_usuario(user, cfg=None):
    """Resuelve la política efectiva de sesión (timeout, acción y modo taller) para un usuario dado."""
    scfg = get_sesion_config(cfg)
    uname_l = str((user or {}).get("username") or "").strip().lower()
    exc = scfg["excepciones_usuario"].get(uname_l)
    if exc:
        return {
            "timeout_min": exc["timeout_min"],
            "accion_expiracion": exc["accion_expiracion"],
            "retorno_inicio_min": exc["retorno_inicio_min"],
            "modo_taller_auto": bool(exc.get("modo_taller_auto", False)),
            "es_excepcion": True,
        }
    return {
        "timeout_min": scfg["timeout_min"],
        "accion_expiracion": scfg["accion_expiracion"],
        "retorno_inicio_min": scfg["retorno_inicio_min"],
        "modo_taller_auto": False,
        "es_excepcion": False,
    }


def _get_or_create_kiosk_secret():
    """Obtiene o genera la clave secreta persistente para tokens de sesión de taller/quiosco."""
    cfg = get_config()
    sec = str(cfg.get("kiosk_secret_key") or "").strip()
    if len(sec) < 32:
        import secrets as _sec_mod
        sec = _sec_mod.token_hex(32)
        cfg["kiosk_secret_key"] = sec
        save_config(cfg)
    return sec


def generar_token_sesion_persistente(username):
    """Genera un token HMAC firmado para mantener abierta la sesión del taller ante recargas del navegador."""
    import base64 as _b64
    import hashlib as _hl
    import hmac as _hmac

    u_clean = str(username or "").strip()
    if not u_clean:
        return ""
    secret = _get_or_create_kiosk_secret()
    u_b64 = _b64.urlsafe_b64encode(u_clean.encode("utf-8")).decode("ascii").rstrip("=")
    sig = _hmac.new(secret.encode("utf-8"), u_clean.lower().encode("utf-8"), _hl.sha256).hexdigest()[:32]
    return f"{u_b64}.{sig}"


def verificar_token_sesion_persistente(token):
    """Valida el token persistente y retorna el diccionario del usuario activo en BD, o None si es inválido."""
    import base64 as _b64
    import hashlib as _hl
    import hmac as _hmac

    tok = str(token or "").strip()
    if "." not in tok:
        return None
    u_b64, sig_in = tok.split(".", 1)
    try:
        pad = "=" * ((4 - len(u_b64) % 4) % 4)
        u_clean = _b64.urlsafe_b64decode((u_b64 + pad).encode("ascii")).decode("utf-8").strip()
    except Exception:
        return None
    if not u_clean:
        return None
    secret = _get_or_create_kiosk_secret()
    expected_sig = _hmac.new(secret.encode("utf-8"), u_clean.lower().encode("utf-8"), _hl.sha256).hexdigest()[:32]
    if not _hmac.compare_digest(sig_in, expected_sig):
        return None

    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    ph = _ph(db_type)
    c.execute(
        f"SELECT username, name, departamento, role, COALESCE(codigo_empleado, '') FROM users WHERE LOWER(username) = LOWER({ph})",
        (u_clean,)
    )
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cod_emp = _resolver_codigo_empleado_usuario(c, db_type, row[0], row[4])
    conn.close()
    return {
        "username": row[0],
        "name": row[1],
        "departamento": row[2],
        "role": _normalizar_role(row[0], row[3]),
        "codigo_empleado": cod_emp,
    }


# ==============================================================================
# CONTROL POR SEDE / MULTI-PLANTA (ACTIVABLE Y DESACTIVABLE DESDE ADMIN)
# ==============================================================================

def get_sedes_config(cfg=None):
    """Retorna (lista_sedes, mapa_sede_por_area) compatible con plantas de una sola sede o multi-sede."""
    if cfg is None:
        cfg = get_config()
    raw_sedes = cfg.get("sedes")
    sedes = []
    if isinstance(raw_sedes, list):
        for s in raw_sedes:
            if isinstance(s, str) and s.strip():
                sedes.append({"nombre": s.strip(), "ciudad": "", "direccion": "", "activa": True})
            elif isinstance(s, dict) and (s.get("nombre") or "").strip():
                sedes.append({
                    "nombre": s["nombre"].strip(),
                    "ciudad": (s.get("ciudad") or "").strip(),
                    "direccion": (s.get("direccion") or "").strip(),
                    "activa": bool(s.get("activa", True)),
                })
    if not sedes:
        sedes = [{"nombre": "Sede Principal", "ciudad": "Planta Central", "direccion": "", "activa": True}]

    default_sede = sedes[0]["nombre"]
    raw_map = cfg.get("sedePorArea") if isinstance(cfg.get("sedePorArea"), dict) else {}
    sedes_validas = {s["nombre"] for s in sedes}
    sede_por_area = {}
    for a in (cfg.get("equiposPorArea") or {}).keys():
        asig = (raw_map.get(a) or default_sede).strip()
        sede_por_area[a] = asig if asig in sedes_validas else default_sede
    return sedes, sede_por_area


def get_areas_de_sede(sede_nombre, cfg=None):
    """Retorna las áreas pertenecientes a una Sede (o todas si sede_nombre es None / 'Todas' / 'Todas las Sedes')."""
    if cfg is None:
        cfg = get_config()
    todas = list((cfg.get("equiposPorArea") or {}).keys())
    if not sede_nombre or sede_nombre in ("Todas", "Todas las Sedes"):
        return todas
    _, spa = get_sedes_config(cfg)
    return [a for a in todas if spa.get(a) == sede_nombre]


def save_sede_maestra(nombre, ciudad="", direccion="", old_nombre=None):
    nom = (nombre or "").strip()
    if not nom:
        return False, "Ingresa el nombre de la Sede."
    cfg = get_config()
    sedes, spa = get_sedes_config(cfg)
    if old_nombre:
        if any(s["nombre"].lower() == nom.lower() and s["nombre"] != old_nombre for s in sedes):
            return False, f"Ya existe otra sede llamada '{nom}'."
        for s in sedes:
            if s["nombre"] == old_nombre:
                s["nombre"] = nom
                s["ciudad"] = (ciudad or "").strip()
                s["direccion"] = (direccion or "").strip()
        for a, sd in list(spa.items()):
            if sd == old_nombre:
                spa[a] = nom
        msg = f"Sede '{nom}' actualizada correctamente."
    else:
        if any(s["nombre"].lower() == nom.lower() for s in sedes):
            return False, f"La sede '{nom}' ya existe."
        sedes.append({"nombre": nom, "ciudad": (ciudad or "").strip(), "direccion": (direccion or "").strip(), "activa": True})
        msg = f"Sede '{nom}' agregada correctamente."
    cfg["sedes"] = sedes
    cfg["sedePorArea"] = spa
    save_config(cfg)
    return True, msg


def delete_sede_maestra(nombre):
    cfg = get_config()
    sedes, spa = get_sedes_config(cfg)
    if len(sedes) <= 1:
        return False, "Debe existir al menos una Sede principal en el sistema."
    restantes = [s for s in sedes if s["nombre"] != nombre]
    if len(restantes) == len(sedes):
        return False, "No se encontró la sede."
    fallback = restantes[0]["nombre"]
    for a, sd in list(spa.items()):
        if sd == nombre:
            spa[a] = fallback
    cfg["sedes"] = restantes
    cfg["sedePorArea"] = spa
    save_config(cfg)
    return True, f"Sede '{nombre}' eliminada (sus áreas pasaron a '{fallback}')."


def asignar_sede_a_area(area, sede_nombre):
    cfg = get_config()
    sedes, spa = get_sedes_config(cfg)
    if not any(s["nombre"] == sede_nombre for s in sedes):
        return False, "Sede no válida."
    spa[area] = sede_nombre
    cfg["sedes"] = sedes
    cfg["sedePorArea"] = spa
    save_config(cfg)
    return True, f"Área '{area}' asignada a '{sede_nombre}'."


def _normalizar_role(username, raw_role):
    if (username or "").strip().lower() == "admin":
        return "superadmin"
    r = (raw_role or "usuario").strip().lower()
    return r if r in ("superadmin", "admin_interno", "usuario") else "usuario"


def authenticate_user(username, password):
    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    ph = _ph(db_type)
    c.execute(
        f"SELECT username, password, name, departamento, role, COALESCE(codigo_empleado, '') FROM users WHERE LOWER(username) = LOWER({ph})",
        (username.strip(),)
    )
    row = c.fetchone()
    if row and row[1] == password:
        cod_emp = _resolver_codigo_empleado_usuario(c, db_type, row[0], row[5])
        conn.close()
        return {
            "username": row[0],
            "name": row[2],
            "departamento": row[3],
            "role": _normalizar_role(row[0], row[4]),
            "codigo_empleado": cod_emp,
        }
    conn.close()
    return None


def register_user(username, password, name, departamento, role="usuario", codigo_empleado=""):
    role_clean = role if role in ("usuario", "admin_interno") else "usuario"
    cod_clean = (codigo_empleado or "").strip().upper()
    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    ph = _ph(db_type)
    c.execute(f"SELECT COUNT(*) FROM users WHERE LOWER(username) = LOWER({ph})", (username.strip(),))
    if c.fetchone()[0] > 0:
        conn.close()
        return False, "El nombre de usuario ya existe. Elige otro."
    if cod_clean:
        c.execute(
            f"SELECT username FROM users WHERE LOWER(TRIM(COALESCE(codigo_empleado, ''))) = LOWER({ph}) LIMIT 1",
            (cod_clean,)
        )
        dup_c = c.fetchone()
        if dup_c:
            conn.close()
            return False, f"El Código de Empleado '{cod_clean}' ya está registrado en la cuenta '@{dup_c[0]}'."
    c.execute(
        f"INSERT INTO users (username, password, name, departamento, role, codigo_empleado) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
        (username.strip(), password, name.strip(), departamento, role_clean, cod_clean)
    )
    conn.commit()
    conn.close()
    if role_clean == "admin_interno":
        return True, f"Administrador Interno '{username.strip()}' creado exitosamente."
    return True, "¡Usuario registrado exitosamente! Ahora puedes iniciar sesión."


def create_admin_interno(username, password, name, departamento="Mantenimiento", codigo_empleado=""):
    """Crea un Administrador Interno de planta (solo invocable por el Administrador Principal)."""
    u_clean = (username or "").strip()
    p_clean = (password or "").strip()
    n_clean = (name or "").strip()
    d_clean = (departamento or "Mantenimiento").strip() or "Mantenimiento"
    cod_clean = (codigo_empleado or "").strip().upper()

    if not n_clean:
        return False, "Ingresa el nombre completo del Administrador Interno."
    if not u_clean or " " in u_clean or len(u_clean) < 3:
        return False, "El usuario debe tener al menos 3 caracteres y sin espacios (ej. C.Lopez)."
    if u_clean.lower() == "admin":
        return False, "El usuario 'admin' está reservado para el Administrador Principal."
    if len(p_clean) < 4:
        return False, "La contraseña/PIN debe tener al menos 4 caracteres."

    return register_user(u_clean, p_clean, n_clean, d_clean, role="admin_interno", codigo_empleado=cod_clean)


def update_user_codigo_empleado(username, codigo_empleado):
    """Permite asignar o actualizar el Código de Empleado de un usuario ya registrado."""
    u_clean = (username or "").strip()
    cod_clean = (codigo_empleado or "").strip().upper()
    if not u_clean:
        return False, "Usuario inválido."
    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    ph = _ph(db_type)
    if cod_clean:
        c.execute(
            f"SELECT username FROM users WHERE LOWER(TRIM(COALESCE(codigo_empleado, ''))) = LOWER({ph}) AND LOWER(username) <> LOWER({ph}) LIMIT 1",
            (cod_clean, u_clean)
        )
        dup_c = c.fetchone()
        if dup_c:
            conn.close()
            return False, f"El Código de Empleado '{cod_clean}' ya está asignado a '@{dup_c[0]}'."
    c.execute(
        f"UPDATE users SET codigo_empleado = {ph} WHERE LOWER(username) = LOWER({ph})",
        (cod_clean, u_clean)
    )
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, "Usuario no encontrado."
    if cod_clean:
        return True, f"Código de Empleado de '@{u_clean}' actualizado a '{cod_clean}'."
    return True, f"Código de Empleado de '@{u_clean}' limpiado."


def update_user_role(username, new_role):
    """Permite al Administrador Principal promover a 'admin_interno' o devolver a 'usuario'."""
    if (username or "").strip().lower() == "admin":
        return False, "No se puede modificar el rol del Administrador Principal."
    if new_role not in ("usuario", "admin_interno"):
        return False, "Rol inválido."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE users SET role = {ph} WHERE LOWER(username) = LOWER({ph})", (new_role, username.strip()))
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, "No se encontró el usuario indicado."
    etq = "Administrador Interno" if new_role == "admin_interno" else "Usuario Estándar"
    return True, f"Rol de '{username}' actualizado a {etq}."


def reset_user_password(username, new_password):
    """Permite al Administrador Principal restablecer la contraseña de un usuario o Admin Interno."""
    if (username or "").strip().lower() == "admin":
        return False, "Usa las credenciales maestras para la cuenta principal."
    p_clean = (new_password or "").strip()
    if len(p_clean) < 4:
        return False, "La nueva contraseña/PIN debe tener al menos 4 caracteres."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE users SET password = {ph} WHERE LOWER(username) = LOWER({ph})", (p_clean, username.strip()))
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, "Usuario no encontrado."
    return True, f"Contraseña de '{username}' actualizada correctamente."


def update_superadmin_password(new_password, current_password=None):
    """Permite al Administrador Principal (@admin) actualizar su propia contraseña de acceso."""
    p_new = (new_password or "").strip()
    if len(p_new) < 4:
        return False, "La nueva contraseña debe tener al menos 4 caracteres."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute("SELECT password FROM users WHERE LOWER(username) = 'admin' LIMIT 1")
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Cuenta de Administrador Principal no encontrada."
    if current_password is not None and row[0] != current_password:
        conn.close()
        return False, "La contraseña actual ingresada es incorrecta."
    c.execute(f"UPDATE users SET password = {ph} WHERE LOWER(username) = 'admin'", (p_new,))
    conn.commit()
    conn.close()
    return True, "Contraseña del Administrador Principal (@admin) actualizada correctamente."


def log_login(user):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    now = datetime.now()
    date_str = now.strftime("%d/%m/%Y")
    time_str = now.strftime("%I:%M %p").lstrip("0")
    c.execute(
        f"INSERT INTO login_history (username, name, departamento, date, time) VALUES ({ph}, {ph}, {ph}, {ph}, {ph})",
        (user["username"], user["name"], user.get("departamento", "No especificado"), date_str, time_str)
    )
    conn.commit()
    conn.close()


def get_login_history():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT id, username, name, departamento, date, time FROM login_history ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return [
        {"id": r[0], "username": r[1], "name": r[2], "departamento": r[3], "date": r[4], "time": r[5]}
        for r in rows
    ]


def get_next_ticket_code():
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute("SELECT COUNT(*) FROM tickets")
    count = c.fetchone()[0] + 1
    while True:
        code = f"TKT-{count:03d}"
        c.execute(f"SELECT COUNT(*) FROM tickets WHERE codigo = {ph}", (code,))
        if c.fetchone()[0] == 0:
            conn.close()
            return code
        count += 1


def create_ticket(ticket_data):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT COUNT(*) FROM tickets WHERE LOWER(codigo) = LOWER({ph})", (ticket_data["codigo"],))
    if c.fetchone()[0] > 0:
        conn.close()
        return False, "Este código de ticket ya está en uso."

    prio_raw = (ticket_data.get("prioridad") or "Media").strip()
    prio_clean = prio_raw if prio_raw in PRIORIDADES_TICKET else "Media"
    tec_asig = (ticket_data.get("tecnicoAsignado") or ticket_data.get("tecnico_asignado") or "").strip()
    auto_asig_flag = False
    if not tec_asig or tec_asig.upper() == "AUTO":
        sug = sugerir_tecnico_ot(
            area=ticket_data.get("area", ""),
            equipo=ticket_data.get("equipo", ""),
            sala=ticket_data.get("sala", ""),
            tipo_falla=ticket_data.get("tipoTarea", ""),
            descripcion=ticket_data.get("descripcion", ""),
        )
        tec_asig = sug.get("tecnico", "")
        auto_asig_flag = bool(tec_asig)

    c.execute(f"""
        INSERT INTO tickets (
            codigo, estado, anio, mes, fecha_visual, hora_visual,
            area, sala, equipo, codigo_equipo, solicitante, codigo_empleado,
            origen, tipo_tarea, descripcion, prioridad, tecnico_asignado
        ) VALUES ({ph}, 'Abierto', {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
    """, (
        ticket_data["codigo"], ticket_data["anio"], ticket_data["mes"],
        ticket_data["fechaVisual"], ticket_data["horaVisual"],
        ticket_data["area"], ticket_data["sala"], ticket_data["equipo"],
        ticket_data["codigoEquipo"], ticket_data["solicitante"],
        ticket_data["codigoEmpleado"], ticket_data["origen"],
        ticket_data["tipoTarea"], ticket_data["descripcion"],
        prio_clean, tec_asig
    ))

    c.execute(f"""
        SELECT COUNT(*) FROM matriz_solicitudes
        WHERE anio = {ph} AND mes = {ph} AND area = {ph}
    """, (ticket_data["anio"], ticket_data["mes"], ticket_data["area"]))
    if c.fetchone()[0] == 0:
        c.execute(f"""
            INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
            VALUES ({ph}, {ph}, {ph}, 1, 0, 0, 0, 0)
        """, (ticket_data["anio"], ticket_data["mes"], ticket_data["area"]))
    else:
        c.execute(f"""
            UPDATE matriz_solicitudes
            SET creadas = creadas + 1
            WHERE anio = {ph} AND mes = {ph} AND area = {ph}
        """, (ticket_data["anio"], ticket_data["mes"], ticket_data["area"]))

    conn.commit()
    conn.close()
    try:
        tkt_push = dict(ticket_data)
        tkt_push["prioridad"] = prio_clean
        tkt_push["tecnico_asignado"] = tec_asig
        notificar_ntfy_nuevo_ticket(tkt_push, async_send=True)
    except Exception:
        pass
    if tec_asig:
        tag_a = "auto-asignado a" if auto_asig_flag else "asignado a"
        return True, f"Solicitud registrada exitosamente ({tag_a} {tec_asig} • Prioridad {prio_clean})."
    return True, f"Solicitud registrada exitosamente (Prioridad {prio_clean})."


def get_tickets(estado="Abierto"):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    order_col = "codigo DESC" if db_type == "postgres" else "rowid DESC"
    c.execute(f"SELECT * FROM tickets WHERE estado = {ph} ORDER BY {order_col}", (estado,))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_ticket_by_code(codigo):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM tickets WHERE LOWER(codigo) = LOWER({ph}) AND estado = 'Abierto'", (codigo.strip(),))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cols = [desc[0] for desc in c.description]
    conn.close()
    return dict(zip(cols, row))


def close_ticket(cierre_data, tiempo_horas_dec):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    c.execute(f"SELECT COUNT(*) FROM tickets WHERE LOWER(codigo) = LOWER({ph}) AND estado = 'Abierto'", (cierre_data["codigo"],))
    exists = c.fetchone()[0] > 0

    if exists:
        c.execute(f"""
            UPDATE tickets
            SET estado = 'Cerrado', tipo_tarea = {ph}, tipo_falla = {ph}, tecnico = {ph},
                accion_tomada = {ph}, hora_inicio = {ph}, hora_fin = {ph}, tiempo_total = {ph}
            WHERE LOWER(codigo) = LOWER({ph})
        """, (
            cierre_data["tipo"], cierre_data["tipoFalla"], cierre_data["tecnico"],
            cierre_data["accionTomada"], cierre_data["horaInicio"], cierre_data["horaFin"],
            cierre_data["tiempoTotal"], cierre_data["codigo"]
        ))
    else:
        c.execute(f"""
            INSERT INTO tickets (
                codigo, estado, anio, mes, area, sala, equipo, codigo_equipo,
                tipo_tarea, tipo_falla, tecnico, accion_tomada, hora_inicio, hora_fin, tiempo_total
            ) VALUES ({ph}, 'Cerrado', {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
        """, (
            cierre_data["codigo"], cierre_data["anio"], cierre_data["mes"],
            cierre_data["area"], cierre_data["sala"], cierre_data["equipo"],
            cierre_data["codigoEquipo"], cierre_data["tipo"], cierre_data["tipoFalla"],
            cierre_data["tecnico"], cierre_data["accionTomada"], cierre_data["horaInicio"],
            cierre_data["horaFin"], cierre_data["tiempoTotal"]
        ))

    c.execute(f"""
        SELECT creadas, resueltas FROM matriz_solicitudes
        WHERE anio = {ph} AND mes = {ph} AND area = {ph}
    """, (cierre_data["anio"], cierre_data["mes"], cierre_data["area"]))
    row = c.fetchone()
    if row:
        creadas, resueltas = row
        if resueltas >= creadas:
            creadas = resueltas + 1
        resueltas += 1
        corr_inc = 1 if cierre_data["tipo"] == "Correctivo" else 0
        c.execute(f"""
            UPDATE matriz_solicitudes
            SET creadas = {ph}, resueltas = {ph},
                corr_realizados = corr_realizados + {ph}
            WHERE anio = {ph} AND mes = {ph} AND area = {ph}
        """, (creadas, resueltas, corr_inc, cierre_data["anio"], cierre_data["mes"], cierre_data["area"]))

    if cierre_data["tipo"] == "Preventivo":
        if cierre_data.get("equipo"):
            eq_target = cierre_data["equipo"].strip()
            cod_target = (cierre_data.get("codigoEquipo") or "").strip()
            if cod_target:
                c.execute(f"""
                    UPDATE plan_mantenimiento_items
                    SET estado = 'Ejecutado'
                    WHERE anio = {ph} AND mes = {ph} AND area = {ph}
                      AND (LOWER(codigo_equipo) = LOWER({ph}) OR LOWER(equipo) = LOWER({ph}))
                """, (cierre_data["anio"], cierre_data["mes"], cierre_data["area"], cod_target, eq_target))
            else:
                c.execute(f"""
                    UPDATE plan_mantenimiento_items
                    SET estado = 'Ejecutado'
                    WHERE anio = {ph} AND mes = {ph} AND area = {ph}
                      AND LOWER(equipo) = LOWER({ph})
                """, (cierre_data["anio"], cierre_data["mes"], cierre_data["area"], eq_target))
        _sync_matriz_prev_programados_conn(
            c, db_type, cierre_data["anio"], mes=cierre_data["mes"], area=cierre_data["area"]
        )

    if cierre_data["tipo"] == "Correctivo" and tiempo_horas_dec > 0:
        impacto = "Alto" if tiempo_horas_dec > 4 else ("Medio" if tiempo_horas_dec > 2 else "Bajo")
        detalle = cierre_data["tipoFalla"] if cierre_data["tipoFalla"] not in ("N/A", "") else "Falla General"
        c.execute(f"""
            INSERT INTO historial_fallas (anio, mes, area, sala, equipo, codigo_equipo, detalle, averias, tiempo, impacto)
            VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, 1, {ph}, {ph})
        """, (
            cierre_data["anio"], cierre_data["mes"], cierre_data["area"],
            cierre_data["sala"], cierre_data["equipo"], cierre_data["codigoEquipo"],
            detalle, tiempo_horas_dec, impacto
        ))

    # Autocerrar alerta automática vinculada a este ticket (evita alarmas fantasma)
    if cierre_data.get("codigo"):
        c.execute(
            f"UPDATE alertas_automaticas SET estado = 'Atendida' WHERE LOWER(referencia) = LOWER({ph}) AND estado = 'Activa'",
            (str(cierre_data["codigo"]).strip(),)
        )

    conn.commit()
    conn.close()


def get_matriz_solicitudes():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados FROM matriz_solicitudes")
    rows = c.fetchall()
    conn.close()

    matriz = {}
    for anio, mes, area, creadas, resueltas, pp, pr, cr in rows:
        matriz.setdefault(anio, {}).setdefault(mes, []).append({
            "area": area,
            "creadas": creadas,
            "resueltas": resueltas,
            "prevProgramados": pp,
            "prevRealizados": pr,
            "corrRealizados": cr
        })
    return matriz


def update_prev_programados(anio, mes, area, valor):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        UPDATE matriz_solicitudes
        SET prev_programados = {ph}
        WHERE anio = {ph} AND mes = {ph} AND area = {ph}
    """, (valor, anio, mes, area))
    conn.commit()
    conn.close()


def add_area_to_matriz(nombre_area):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute("SELECT DISTINCT anio FROM matriz_solicitudes")
    anios = sorted(list(set([r[0] for r in c.fetchall()] + ANIOS_PORTAL)))
    for anio in anios:
        for mes in NOMBRES_MESES:
            if db_type == "postgres":
                c.execute(f"""
                    INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
                    ON CONFLICT (anio, mes, area) DO NOTHING
                """, (anio, mes, nombre_area))
            else:
                c.execute(f"""
                    INSERT OR IGNORE INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
                """, (anio, mes, nombre_area))
    conn.commit()
    conn.close()


def get_historial_fallas():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM historial_fallas ORDER BY id DESC")
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_meta_mttr(scope="GLOBAL"):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT meta_mttr FROM parametros WHERE scope = {ph}", (scope,))
    row = c.fetchone()
    conn.close()
    return float(row[0]) if row else 3.0


def set_meta_mttr(scope, valor):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO parametros (scope, meta_mttr) VALUES ({ph}, {ph})
        ON CONFLICT(scope) DO UPDATE SET meta_mttr = excluded.meta_mttr
    """, (scope, valor))
    conn.commit()
    conn.close()


# ==============================================================================
# FUNCIONES DE CÁLCULO Y TELEMETRÍA — BALIZA UNIVERSAL REV. 2.1
# ==============================================================================

def calcular_desbalance_nema(val1, val2, val3):
    prom = (val1 + val2 + val3) / 3.0
    if prom <= 0:
        return 0.0, 0.0
    max_dev = max(abs(val1 - prom), abs(val2 - prom), abs(val3 - prom))
    pct = (max_dev / prom) * 100.0
    return round(prom, 2), round(pct, 2)


def evaluar_nivel_tension(v_prom):
    if v_prom < 260.0:
        v_nom = 208.0
        etiqueta_red = "208V 3P"
    elif v_prom < 430.0:
        v_nom = 400.0
        etiqueta_red = "400V 3P"
    else:
        v_nom = 480.0
        etiqueta_red = "480V 3P"

    desv_pct = round(((v_prom - v_nom) / v_nom) * 100.0, 2)
    return v_nom, etiqueta_red, desv_pct


def calcular_punto_rocio(temp_c, rh_pct):
    rh = max(1.0, min(100.0, float(rh_pct)))
    t = float(temp_c)
    a, b = 17.27, 237.7
    gamma = ((a * t) / (b + t)) + math.log(rh / 100.0)
    dp = (b * gamma) / (a - gamma)
    return round(dp, 1)


def escalar_4_20ma(ma_val, min_val, max_val):
    ma = float(ma_val)
    if ma < 3.5:
        return None
    frac = max(0.0, min(1.0, (ma - 4.0) / 16.0))
    return round(min_val + frac * (max_val - min_val), 2)


def valor_a_4_20ma(valor, min_val, max_val):
    if max_val <= min_val:
        return 4.0
    frac = max(0.0, min(1.0, (float(valor) - min_val) / (max_val - min_val)))
    return round(4.0 + frac * 16.0, 2)


def _slugify_perfil_key(nombre_str):
    limpio = "".join(
        c for c in unicodedata.normalize("NFD", str(nombre_str or "").strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    slug = re.sub(r"[^a-z0-9]+", "_", limpio).strip("_")
    return slug[:32] or "perfil_custom"


def _normalizar_num_opc(val):
    if val is None or val == "":
        return None
    try:
        return round(float(val), 2)
    except Exception:
        return None


def get_all_perfiles():
    """Retorna todos los perfiles de sensores almacenados en BD como dict ordenado {key: cfg}."""
    conn, _ = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT perfil_key, nombre, icono, config_json, modulos_default_json, es_sistema FROM perfiles_baliza ORDER BY es_sistema ASC, nombre ASC")
        rows = c.fetchall()
    except Exception:
        rows = []
    finally:
        conn.close()

    if not rows:
        out = {}
        for k, v in PERFILES_BALIZA.items():
            d = json.loads(json.dumps(v))
            d["perfil_key"] = k
            d["modulos_default"] = dict(DEFAULT_MODULOS_POR_PERFIL.get(k, DEFAULT_MODULOS_POR_PERFIL["motor"]))
            d["es_sistema"] = 1 if k == "motor" else 0
            out[k] = d
        return out

    # Mantener orden amigable: primero los base conocidos en su orden, luego los personalizados alfabéticamente
    orden_base = list(PERFILES_BALIZA.keys())
    parsed = {}
    for p_key, nombre, icono, cfg_json, mods_json, es_sist in rows:
        try:
            d = json.loads(cfg_json or "{}")
        except Exception:
            d = json.loads(json.dumps(PERFILES_BALIZA.get(p_key, PERFILES_BALIZA["motor"])))
        try:
            mods_def = json.loads(mods_json or "{}")
        except Exception:
            mods_def = dict(DEFAULT_MODULOS_POR_PERFIL.get(p_key, DEFAULT_MODULOS_POR_PERFIL["motor"]))
        d["perfil_key"] = p_key
        d["nombre"] = nombre or d.get("nombre", p_key)
        d["icono"] = icono or d.get("icono", "⚙️")
        d["modulos_default"] = mods_def
        d["es_sistema"] = int(es_sist or 0)
        parsed[p_key] = d

    ordered = {}
    for k in orden_base:
        if k in parsed:
            ordered[k] = parsed[k]
    for k in sorted(parsed.keys()):
        if k not in ordered:
            ordered[k] = parsed[k]
    return ordered


def get_perfil_config(perfil_key):
    perfiles = get_all_perfiles()
    if perfil_key and perfil_key in perfiles:
        return perfiles[perfil_key]
    if "motor" in perfiles:
        return perfiles["motor"]
    return next(iter(perfiles.values()), PERFILES_BALIZA["motor"])


def get_default_modulos(perfil_key):
    p_cfg = get_perfil_config(perfil_key)
    mods_def = p_cfg.get("modulos_default")
    if isinstance(mods_def, dict) and mods_def:
        base = dict(DEFAULT_MODULOS_POR_PERFIL["motor"])
        for k in base:
            if k in mods_def:
                base[k] = bool(mods_def[k])
        if not base["analogico"]:
            base["tanque"] = False
        return base
    base = DEFAULT_MODULOS_POR_PERFIL.get(perfil_key or "motor", DEFAULT_MODULOS_POR_PERFIL["motor"])
    return dict(base)


def save_perfil_config(perfil_data, modulos_default=None, old_perfil_key=None):
    """Crea o actualiza un perfil de sensores personalizado en perfiles_baliza."""
    nombre = (perfil_data.get("nombre") or "").strip()
    if not nombre:
        return False, "Ingresa un nombre para el perfil de sensores.", None

    icono = (perfil_data.get("icono") or "⚙️").strip() or "⚙️"
    if old_perfil_key:
        perfil_key = old_perfil_key.strip()
    else:
        base_key = _slugify_perfil_key(perfil_data.get("perfil_key") or nombre)
        existentes = get_all_perfiles()
        perfil_key = base_key
        idx = 2
        while perfil_key in existentes:
            perfil_key = f"{base_key}_{idx}"
            idx += 1

    # Normalizar canales AI1..AI4
    ai_in = perfil_data.get("ai") or {}
    ai_clean = {}
    for k in ["ai1", "ai2", "ai3", "ai4"]:
        src_ai = ai_in.get(k) or {}
        min_v = float(src_ai.get("min", 0.0))
        max_v = float(src_ai.get("max", 100.0))
        if max_v <= min_v:
            max_v = min_v + 10.0
        entry = {
            "label": (src_ai.get("label") or f"Entrada {k.upper()}").strip(),
            "unit": (src_ai.get("unit") or "%").strip(),
            "min": round(min_v, 2),
            "max": round(max_v, 2),
        }
        al_lo = _normalizar_num_opc(src_ai.get("alarm_low"))
        wn_lo = _normalizar_num_opc(src_ai.get("warn_low"))
        wn_hi = _normalizar_num_opc(src_ai.get("warn_high"))
        al_hi = _normalizar_num_opc(src_ai.get("alarm_high"))
        if al_lo is not None:
            entry["alarm_low"] = al_lo
        if wn_lo is not None:
            entry["warn_low"] = wn_lo
        elif al_lo is not None:
            entry["warn_low"] = round(min(max_v, al_lo + 0.08 * (max_v - min_v)), 2)
        if wn_hi is not None:
            entry["warn_high"] = wn_hi
        elif al_hi is not None:
            entry["warn_high"] = round(max(min_v, al_hi - 0.08 * (max_v - min_v)), 2)
        if al_hi is not None:
            entry["alarm_high"] = al_hi
        ai_clean[k] = entry

    # Normalizar sondas PT100-1 y PT100-2 (con soporte de alarma baja y alta para HACCP/alimentos)
    pt_in = perfil_data.get("pt100") or {}
    pt_clean = {}
    for k, def_lbl in [("pt100_1", "Temp. Principal"), ("pt100_2", "Temp. Secundaria")]:
        src_pt = pt_in.get(k) or {}
        entry_pt = {
            "label": (src_pt.get("label") or def_lbl).strip(),
            "unit": "°C",
            "max_scale": round(float(src_pt.get("max_scale", 150.0)), 1),
        }
        if src_pt.get("min_scale") is not None:
            entry_pt["min_scale"] = round(float(src_pt["min_scale"]), 1)
        for th_k in ("alarm_low", "warn_low", "warn_high", "alarm_high"):
            v_th = _normalizar_num_opc(src_pt.get(th_k))
            if v_th is not None:
                entry_pt[th_k] = v_th
        # Ajustar escala automáticamente si hay umbrales bajos negativos o altos mayores que max_scale
        if entry_pt.get("alarm_high") is not None and entry_pt["alarm_high"] >= entry_pt["max_scale"]:
            entry_pt["max_scale"] = round(entry_pt["alarm_high"] * 1.25, 1)
        if entry_pt.get("alarm_low") is not None and entry_pt["alarm_low"] < 0:
            entry_pt["min_scale"] = round(entry_pt["alarm_low"] - 10.0, 1)
        pt_clean[k] = entry_pt

    # Normalizar digitales DI1..DI4
    di_in = perfil_data.get("di") or {}
    di_clean = {}
    tipos_di_validos = {"alarm_on", "alarm_off", "warn_on", "info"}
    for k in ["di1", "di2", "di3", "di4"]:
        src_di = di_in.get(k) or {}
        dtype = src_di.get("type", "info")
        if dtype not in tipos_di_validos:
            dtype = "info"
        di_clean[k] = {
            "label": (src_di.get("label") or f"Entrada Digital {k.upper()}").strip(),
            "type": dtype,
        }

    ai1_c = ai_clean["ai1"]
    span1 = ai1_c["max"] - ai1_c["min"]
    tank_high = float(perfil_data.get("tank_high") if perfil_data.get("tank_high") is not None else ai1_c.get("alarm_high", ai1_c["min"] + 0.85 * span1))
    tank_low = float(perfil_data.get("tank_low") if perfil_data.get("tank_low") is not None else ai1_c.get("alarm_low", ai1_c["min"] + 0.20 * span1))

    clean_cfg = {
        "nombre": nombre,
        "icono": icono,
        "widget_tipo": perfil_data.get("widget_tipo", "tank"),
        "widget_titulo": (perfil_data.get("widget_titulo") or ai1_c["label"].upper()).strip(),
        "tank_high": round(tank_high, 2),
        "tank_low": round(tank_low, 2),
        "tank_high_label": (perfil_data.get("tank_high_label") or f"ALTO {tank_high:g} {ai1_c['unit']}".strip()).strip(),
        "tank_low_label": (perfil_data.get("tank_low_label") or f"BAJO {tank_low:g} {ai1_c['unit']}".strip()).strip(),
        "ai": ai_clean,
        "pt100": pt_clean,
        "di": di_clean,
        "modbus_label": (perfil_data.get("modbus_label") or "Controlador Industrial").strip(),
        "modbus_meta": (perfil_data.get("modbus_meta") or "SP3485 / ISO3082 • 9600 bps 8N1 • Slave ID: 01").strip(),
    }

    mods_clean = _normalizar_modulos(modulos_default, "motor")
    es_sist = 1 if perfil_key == "motor" else 0

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO perfiles_baliza (perfil_key, nombre, icono, config_json, modulos_default_json, es_sistema)
        VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})
        ON CONFLICT(perfil_key) DO UPDATE SET
            nombre = excluded.nombre,
            icono = excluded.icono,
            config_json = excluded.config_json,
            modulos_default_json = excluded.modulos_default_json
    """, (
        perfil_key,
        nombre,
        icono,
        json.dumps(clean_cfg, ensure_ascii=False),
        json.dumps(mods_clean, ensure_ascii=False),
        es_sist,
    ))
    conn.commit()
    conn.close()
    accion = "actualizado" if old_perfil_key else "creado"
    return True, f"Perfil '{icono} {nombre}' {accion} correctamente.", perfil_key


def get_uso_perfil(perfil_key):
    """Retorna las balizas y equipos registrados que utilizan actualmente un perfil."""
    balizas_uso = [
        f"{b['equipo']} ({b['baliza_id']})"
        for b in get_balizas_config(solo_activas=False)
        if b.get("perfil_equipo") == perfil_key
    ]
    cfg = get_config()
    equipos_uso = []
    for area, eqs in cfg.get("equiposPorArea", {}).items():
        for e in eqs:
            if e.get("perfil") == perfil_key:
                equipos_uso.append(f"{e['nombre']} [{area}]")
    return {"balizas": balizas_uso, "equipos": equipos_uso}


def delete_perfil_config(perfil_key):
    """Elimina un perfil si no es el perfil base 'motor' y no está asignado a ninguna baliza o equipo."""
    if perfil_key == "motor":
        return False, "El perfil base '⚙️ Motor / Equipo General' está protegido como respaldo del sistema."

    uso = get_uso_perfil(perfil_key)
    if uso["balizas"] or uso["equipos"]:
        detalles = []
        if uso["balizas"]:
            detalles.append(f"{len(uso['balizas'])} baliza(s): {', '.join(uso['balizas'][:3])}")
        if uso["equipos"]:
            detalles.append(f"{len(uso['equipos'])} equipo(s): {', '.join(uso['equipos'][:3])}")
        return False, f"No se puede eliminar este perfil porque está en uso por {' y '.join(detalles)}. Reasígnalos primero."

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM perfiles_baliza WHERE perfil_key = {ph}", (perfil_key,))
    conn.commit()
    conn.close()
    return True, "Perfil eliminado correctamente."


def restaurar_perfiles_base():
    """Restaura únicamente los perfiles base de fábrica que falten (sin sobrescribir ediciones personalizadas)."""
    existentes = get_all_perfiles()
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    agregados = 0
    for p_key, p_cfg in PERFILES_BALIZA.items():
        if p_key not in existentes:
            mods_def = DEFAULT_MODULOS_POR_PERFIL.get(p_key, DEFAULT_MODULOS_POR_PERFIL["motor"])
            es_sist = 1 if p_key == "motor" else 0
            c.execute(
                f"INSERT INTO perfiles_baliza (perfil_key, nombre, icono, config_json, modulos_default_json, es_sistema) VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
                (
                    p_key,
                    p_cfg["nombre"],
                    p_cfg.get("icono", "⚙️"),
                    json.dumps(p_cfg, ensure_ascii=False),
                    json.dumps(mods_def, ensure_ascii=False),
                    es_sist,
                )
            )
            agregados += 1
    conn.commit()
    conn.close()
    return agregados


def _normalizar_modulos(modulos_raw, perfil_key="motor"):
    defaults = get_default_modulos(perfil_key)
    if isinstance(modulos_raw, str):
        try:
            modulos_raw = json.loads(modulos_raw)
        except Exception:
            modulos_raw = {}
    if not isinstance(modulos_raw, dict):
        return defaults
    res = {}
    for k, dv in defaults.items():
        res[k] = bool(modulos_raw.get(k, dv))
    if not res["analogico"]:
        res["tanque"] = False
    return res


def normalizar_modo_hardware(modo_raw, baliza_id="", perfil_equipo=""):
    """Normaliza el modo de adquisición hardware: 'baliza_cableada', 'ec_air', 'hibrido', 'ec_hydro', 'ec_dose' o 'ec_diff'."""
    m = (modo_raw or "").strip().lower()
    bid_up = (baliza_id or "").strip().upper()
    pf_lo = (perfil_equipo or "").strip().lower()
    if m in MODOS_HARDWARE_BALIZA:
        if m == "baliza_cableada" and not modo_raw:
            if pf_lo == "ec_dose" or bid_up.startswith("EC-DOSE"):
                return "ec_dose"
            if pf_lo == "ec_diff" or bid_up.startswith("EC-DIFF"):
                return "ec_diff"
            if pf_lo == "ec_hydro" or bid_up.startswith("EC-HYDRO"):
                return "ec_hydro"
            if pf_lo == "ec_air" or bid_up.startswith("EC-AIR"):
                return "ec_air"
        return m
    if pf_lo == "ec_dose" or bid_up.startswith("EC-DOSE"):
        return "ec_dose"
    if pf_lo == "ec_diff" or bid_up.startswith("EC-DIFF"):
        return "ec_diff"
    if pf_lo == "ec_hydro" or bid_up.startswith("EC-HYDRO"):
        return "ec_hydro"
    if pf_lo == "ec_air" or bid_up.startswith("EC-AIR"):
        return "ec_air"
    return "baliza_cableada"


def _normalizar_dose_config(raw_cfg):
    res = dict(DEFAULT_DOSE_CONFIG)
    if isinstance(raw_cfg, str):
        try:
            raw_cfg = json.loads(raw_cfg)
        except Exception:
            raw_cfg = {}
    if isinstance(raw_cfg, dict):
        for k, dv in DEFAULT_DOSE_CONFIG.items():
            if k in raw_cfg and raw_cfg[k] is not None:
                if isinstance(dv, bool):
                    res[k] = bool(raw_cfg[k])
                elif isinstance(dv, float):
                    try:
                        res[k] = float(raw_cfg[k])
                    except Exception:
                        res[k] = dv
                else:
                    res[k] = str(raw_cfg[k]).strip() or dv
    return res


def calcular_indice_langelier(ph, ec_us_cm, temp_c, dureza_ca_ppm=120.0, alcalinidad_ppm=110.0, tds_factor=0.65):
    """
    Calcula el Índice de Saturación de Langelier (LSI) y el Índice de Estabilidad de Ryznar (RSI)
    para diagnosticar riesgo de corrosión (LSI < -0.5) o incrustación/sarro (LSI > +0.5) en calderas y chillers.
    """
    tds = max(10.0, float(ec_us_cm or 0.0) * float(tds_factor))
    temp_k = max(273.15, float(temp_c or 25.0) + 273.15)
    ca = max(1.0, float(dureza_ca_ppm or 120.0))
    alk = max(1.0, float(alcalinidad_ppm or 110.0))

    a_val = (math.log10(tds) - 1.0) / 10.0
    b_val = -13.12 * math.log10(temp_k) + 34.55
    c_val = math.log10(ca) - 0.4
    d_val = math.log10(alk)

    phs = (9.3 + a_val + b_val) - (c_val + d_val)
    lsi = float(ph) - phs
    rsi = 2.0 * phs - float(ph)

    if lsi >= 1.0:
        clasif, sev = "INCRUSTANTE SEVERA (Riesgo sarro)", 2
    elif lsi > 0.5:
        clasif, sev = "Ligeramente incrustante", 1
    elif lsi <= -1.0:
        clasif, sev = "CORROSIVA SEVERA (Riesgo picadura)", 2
    elif lsi < -0.5:
        clasif, sev = "Ligeramente corrosiva", 1
    else:
        clasif, sev = "EQUILIBRADA (Óptima)", 0

    return {
        "tds_ppm": round(tds, 0),
        "phs": round(phs, 2),
        "lsi": round(lsi, 2),
        "rsi": round(rsi, 2),
        "clasificacion": clasif,
        "severidad": sev,
    }


def parsear_datos_ec_hydro(item, baliza_cfg=None):
    """
    Extrae las lecturas químicas y de salud del transmisor EC-Hydro desde `modbus_data` y `pt100_1`/`pt100_2`,
    y calcula automáticamente el Índice de Langelier (LSI) usando dureza/alcalinidad base de la baliza.
    """
    mb = (item or {}).get("modbus_data") or {}
    if isinstance(mb, str):
        try:
            mb = json.loads(mb)
        except Exception:
            mb = {}

    def _num(raw):
        m = re.search(r"-?\d+(?:\.\d+)?", str(raw or "").replace(",", ""))
        return float(m.group(0)) if m else None

    ph = None
    for k in ("pH Agua", "pH", "ph"):
        if k in mb:
            ph = _num(mb[k]); break

    orp_mv = None
    for k in ("ORP (Redox)", "ORP", "orp_mv"):
        if k in mb:
            orp_mv = _num(mb[k]); break

    ec_us = None
    for k in ("Conductividad", "Conductividad Agua", "EC", "ec_us_cm"):
        if k in mb:
            ec_us = _num(mb[k]); break

    tds_ppm = None
    for k in ("TDS", "TDS Estimado", "tds_ppm"):
        if k in mb:
            tds_ppm = _num(mb[k]); break

    temp_agua = float((item or {}).get("pt100_1") or (item or {}).get("temperatura") or 25.0)
    temp_pcb = float((item or {}).get("pt100_2") or (item or {}).get("temp_tablero") or 28.0)

    dureza_ca = float((baliza_cfg or {}).get("agua_dureza_ca") or 120.0)
    alcalinidad = float((baliza_cfg or {}).get("agua_alcalinidad") or 110.0)

    lsi_info = None
    if ph is not None and ec_us is not None:
        lsi_info = calcular_indice_langelier(ph, ec_us, temp_agua, dureza_ca, alcalinidad)
        if tds_ppm is None:
            tds_ppm = lsi_info["tds_ppm"]

    # Salud alimentación (2x AA batería o 24V DC), RSSI BLE, calibración y electrodo
    batt_v = None
    batt_pct = None
    fuente_alim = "Batería 2×AA"
    for k in ("Alimentación", "Fuente", "Batería EC-Hydro", "Batería Nodo", "Batería EC-Air"):
        if k in mb:
            s = str(mb[k])
            if "24" in s and "V" in s.upper() and ("DC" in s.upper() or "EXT" in s.upper() or float(_num(s) or 0) > 10.0):
                fuente_alim = "Externa 24V DC"
                batt_v = _num(s)
            else:
                batt_v = _num(s)
                m_p = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
                if m_p:
                    batt_pct = int(round(float(m_p.group(1))))
            break
    if batt_v is not None and fuente_alim != "Externa 24V DC" and batt_pct is None:
        batt_pct = max(0, min(100, int(round((batt_v - 2.75) / (3.60 - 2.75) * 100.0))))

    rssi_dbm = None
    for k in ("Señal RF (RSSI)", "Señal BLE (RSSI)", "RSSI"):
        if k in mb:
            rssi_dbm = _num(mb[k]); break

    cal_days = None
    for k in ("Última Calibración", "Días Calibración", "cal_days"):
        if k in mb:
            cal_days = _num(mb[k]); break

    probe_health = None
    for k in ("Salud Sonda pH", "Salud Electrodo", "probe_health"):
        if k in mb:
            probe_health = _num(mb[k]); break

    return {
        "ph": round(ph, 2) if ph is not None else None,
        "orp_mv": int(round(orp_mv)) if orp_mv is not None else None,
        "ec_us_cm": round(ec_us, 0) if ec_us is not None else None,
        "tds_ppm": round(tds_ppm, 0) if tds_ppm is not None else None,
        "temp_agua_c": round(temp_agua, 1),
        "temp_pcb_c": round(temp_pcb, 1),
        "dureza_ca_ppm": dureza_ca,
        "alcalinidad_ppm": alcalinidad,
        "lsi_info": lsi_info,
        "fuente_alim": fuente_alim,
        "batt_v": batt_v,
        "batt_pct": batt_pct,
        "rssi_dbm": int(round(rssi_dbm)) if rssi_dbm is not None else None,
        "cal_days": int(round(cal_days)) if cal_days is not None else None,
        "probe_health": int(round(probe_health)) if probe_health is not None else None,
    }


def parsear_salud_ec_air(item):
    """
    Extrae de forma segura las métricas de salud del nodo inalámbrico EC-Air desde `modbus_data` y `pt100_2`/`temp_tablero`.
    Retorna dict con batt_v, batt_pct, rssi_dbm, kurtosis, peak_freq_hz, temp_pcb_c, vib_xyz, estado_motor.
    """
    mb = (item or {}).get("modbus_data") or {}
    if isinstance(mb, str):
        try:
            mb = json.loads(mb)
        except Exception:
            mb = {}

    def _num(raw):
        m = re.search(r"-?\d+(?:\.\d+)?", str(raw or "").replace(",", ""))
        return float(m.group(0)) if m else None

    batt_v = None
    batt_pct = None
    for k in ("Batería EC-Air", "Batería Nodo", "batt_v", "bateria_ec_air"):
        if k in mb:
            s = str(mb[k])
            batt_v = _num(s)
            m_p = re.search(r"(\d+(?:\.\d+)?)\s*%", s)
            if m_p:
                batt_pct = int(round(float(m_p.group(1))))
            break
    if batt_v is not None and batt_pct is None:
        batt_pct = max(0, min(100, int(round((batt_v - 2.75) / (3.60 - 2.75) * 100.0))))

    rssi_dbm = None
    for k in ("Señal RF (RSSI)", "Señal BLE (RSSI)", "RSSI", "rssi_dbm"):
        if k in mb:
            rssi_dbm = _num(mb[k])
            break

    kurtosis = None
    peak_hz = None
    for k in ("Pico FFT / Curtosis", "FFT / Curtosis", "Curtosis", "kurtosis"):
        if k in mb:
            s = str(mb[k])
            m_k = re.search(r"[Kk]\s*=\s*(\d+(?:\.\d+)?)", s)
            if m_k:
                kurtosis = float(m_k.group(1))
            elif k.lower() in ("curtosis", "kurtosis"):
                kurtosis = _num(s)
            m_f = re.search(r"(\d+(?:\.\d+)?)\s*[Hh][Zz]", s)
            if m_f:
                peak_hz = float(m_f.group(1))
            break

    vib_xyz = None
    for k in ("Vib. X/Y/Z", "Vibración X/Y/Z"):
        if k in mb:
            vib_xyz = str(mb[k]).strip()
            break

    estado_motor = str(mb.get("Estado Motor") or "").strip()
    temp_pcb = float((item or {}).get("pt100_2") or (item or {}).get("temp_tablero") or 28.0)

    return {
        "batt_v": batt_v,
        "batt_pct": batt_pct,
        "rssi_dbm": int(round(rssi_dbm)) if rssi_dbm is not None else None,
        "kurtosis": kurtosis,
        "peak_freq_hz": peak_hz,
        "temp_pcb_c": round(temp_pcb, 1),
        "vib_xyz": vib_xyz,
        "estado_motor": estado_motor,
    }


def get_balizas_config(solo_activas=True):
    conn, _ = get_connection()
    c = conn.cursor()
    if solo_activas:
        c.execute("SELECT * FROM balizas_config WHERE activa = 1 ORDER BY es_demo ASC, area ASC, equipo ASC, baliza_id ASC")
    else:
        c.execute("SELECT * FROM balizas_config ORDER BY es_demo ASC, area ASC, equipo ASC, baliza_id ASC")
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        d["perfil_equipo"] = d.get("perfil_equipo") or "motor"
        d["voltaje_nom"] = float(d.get("voltaje_nom") or 480.0)
        d["pm_intervalo_hrs"] = float(d.get("pm_intervalo_hrs") or 2000.0)
        d["horometro_base"] = float(d.get("horometro_base") or 0.0)
        d["ct_ratio"] = d.get("ct_ratio") or "100A / 333mV"
        d["es_demo"] = int(d.get("es_demo") or 0)
        d["activa"] = int(d.get("activa") if d.get("activa") is not None else 1)
        d["vfd_marca"] = (d.get("vfd_marca") or "ninguno").strip()
        d["modbus_slave_id"] = int(d.get("modbus_slave_id") or 1)
        d["modo_hardware"] = normalizar_modo_hardware(
            d.get("modo_hardware"), baliza_id=d.get("baliza_id"), perfil_equipo=d["perfil_equipo"]
        )
        d["ec_air_node_id"] = (d.get("ec_air_node_id") or "").strip().upper()
        d["agua_dureza_ca"] = float(d.get("agua_dureza_ca") or 120.0)
        d["agua_alcalinidad"] = float(d.get("agua_alcalinidad") or 110.0)
        d["baliza_padre_id"] = (d.get("baliza_padre_id") or "").strip().upper()
        d["modulos"] = _normalizar_modulos(d.get("modulos_json"), d["perfil_equipo"])
        d["dose_config"] = _normalizar_dose_config(d.get("dose_config_json"))
        rows.append(d)
    conn.close()
    return rows


def get_baliza_by_id(baliza_id):
    if not baliza_id:
        return None
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM balizas_config WHERE LOWER(baliza_id) = LOWER({ph})", (baliza_id.strip(),))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cols = [desc[0] for desc in c.description]
    conn.close()
    d = dict(zip(cols, row))
    d["perfil_equipo"] = d.get("perfil_equipo") or "motor"
    d["voltaje_nom"] = float(d.get("voltaje_nom") or 480.0)
    d["pm_intervalo_hrs"] = float(d.get("pm_intervalo_hrs") or 2000.0)
    d["horometro_base"] = float(d.get("horometro_base") or 0.0)
    d["ct_ratio"] = d.get("ct_ratio") or "100A / 333mV"
    d["es_demo"] = int(d.get("es_demo") or 0)
    d["activa"] = int(d.get("activa") if d.get("activa") is not None else 1)
    d["vfd_marca"] = (d.get("vfd_marca") or "ninguno").strip()
    d["modbus_slave_id"] = int(d.get("modbus_slave_id") or 1)
    d["modo_hardware"] = normalizar_modo_hardware(
        d.get("modo_hardware"), baliza_id=d.get("baliza_id"), perfil_equipo=d["perfil_equipo"]
    )
    d["ec_air_node_id"] = (d.get("ec_air_node_id") or "").strip().upper()
    d["agua_dureza_ca"] = float(d.get("agua_dureza_ca") or 120.0)
    d["agua_alcalinidad"] = float(d.get("agua_alcalinidad") or 110.0)
    d["baliza_padre_id"] = (d.get("baliza_padre_id") or "").strip().upper()
    d["modulos"] = _normalizar_modulos(d.get("modulos_json"), d["perfil_equipo"])
    d["dose_config"] = _normalizar_dose_config(d.get("dose_config_json"))
    return d


def save_baliza_config(cfg_data, old_baliza_id=None):
    """Guarda o actualiza la configuración de una baliza IoT vinculada a un equipo."""
    baliza_id = (cfg_data.get("baliza_id") or "").strip().upper()
    if not baliza_id:
        return False, "Ingresa un ID de baliza válido (ej. B3P-UNI-EMP01)."

    equipo = (cfg_data.get("equipo") or "").strip()
    area = (cfg_data.get("area") or "").strip()
    if not equipo or not area:
        return False, "Selecciona un Área y un Equipo para vincular la baliza."

    codigo_equipo = (cfg_data.get("codigo_equipo") or "").strip() or baliza_id
    sala = (cfg_data.get("sala") or "").strip()
    perfil = cfg_data.get("perfil_equipo") or "motor"
    voltaje_nom = float(cfg_data.get("voltaje_nom") or 480.0)
    ct_ratio = (cfg_data.get("ct_ratio") or "100A / 333mV").strip()
    pm_intervalo = max(50.0, float(cfg_data.get("pm_intervalo_hrs") or 2000.0))
    horometro_base = max(0.0, float(cfg_data.get("horometro_base") or 0.0))
    modulos = _normalizar_modulos(cfg_data.get("modulos"), perfil)
    es_demo = int(cfg_data.get("es_demo") or 0)
    activa = int(cfg_data.get("activa") if cfg_data.get("activa") is not None else 1)
    vfd_marca = (cfg_data.get("vfd_marca") or "ninguno").strip()
    if vfd_marca not in VFD_MARCAS_MODBUS:
        vfd_marca = "ninguno"
    modbus_slave_id = max(1, min(247, int(cfg_data.get("modbus_slave_id") or 1)))
    modo_hardware = normalizar_modo_hardware(
        cfg_data.get("modo_hardware"), baliza_id=baliza_id, perfil_equipo=perfil
    )
    ec_air_node_id = (cfg_data.get("ec_air_node_id") or "").strip().upper()
    if modo_hardware in ("ec_hydro", "ec_dose", "ec_diff"):
        vfd_marca = "ninguno"
        ec_air_node_id = baliza_id
    agua_dureza_ca = max(1.0, float(cfg_data.get("agua_dureza_ca") or 120.0))
    agua_alcalinidad = max(1.0, float(cfg_data.get("agua_alcalinidad") or 110.0))
    baliza_padre_id = (cfg_data.get("baliza_padre_id") or "").strip().upper()
    if modo_hardware not in ("ec_air", "ec_hydro", "ec_dose", "ec_diff") or baliza_padre_id == baliza_id:
        baliza_padre_id = ""
    dose_config = _normalizar_dose_config(cfg_data.get("dose_config"))

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    # Si cambió el baliza_id durante edición, verificar que el nuevo no exista en otra baliza
    if old_baliza_id and old_baliza_id.strip().upper() != baliza_id:
        c.execute(f"SELECT COUNT(*) FROM balizas_config WHERE LOWER(baliza_id) = LOWER({ph})", (baliza_id,))
        if c.fetchone()[0] > 0:
            conn.close()
            return False, f"Ya existe otra baliza registrada con el ID '{baliza_id}'."
        c.execute(f"DELETE FROM balizas_config WHERE LOWER(baliza_id) = LOWER({ph})", (old_baliza_id.strip(),))
        c.execute(
            f"UPDATE telemetria_equipos SET baliza_id = {ph}, codigo_equipo = {ph}, equipo = {ph}, area = {ph}, sala = {ph}, perfil_equipo = {ph} WHERE LOWER(baliza_id) = LOWER({ph})",
            (baliza_id, codigo_equipo, equipo, area, sala, perfil, old_baliza_id.strip())
        )
        c.execute(
            f"UPDATE balizas_config SET baliza_padre_id = {ph} WHERE LOWER(baliza_padre_id) = LOWER({ph})",
            (baliza_id, old_baliza_id.strip())
        )
    elif not old_baliza_id:
        c.execute(f"SELECT COUNT(*) FROM balizas_config WHERE LOWER(baliza_id) = LOWER({ph})", (baliza_id,))
        if c.fetchone()[0] > 0:
            conn.close()
            return False, f"El ID de baliza '{baliza_id}' ya está registrado. Edítalo desde la lista inferior o usa otro ID."

    c.execute(f"""
        INSERT INTO balizas_config (
            baliza_id, codigo_equipo, equipo, area, sala, perfil_equipo,
            voltaje_nom, ct_ratio, pm_intervalo_hrs, horometro_base,
            modulos_json, es_demo, activa, vfd_marca, modbus_slave_id,
            modo_hardware, ec_air_node_id, agua_dureza_ca, agua_alcalinidad,
            baliza_padre_id, dose_config_json
        ) VALUES ({', '.join([ph]*21)})
        ON CONFLICT(baliza_id) DO UPDATE SET
            codigo_equipo = excluded.codigo_equipo,
            equipo = excluded.equipo,
            area = excluded.area,
            sala = excluded.sala,
            perfil_equipo = excluded.perfil_equipo,
            voltaje_nom = excluded.voltaje_nom,
            ct_ratio = excluded.ct_ratio,
            pm_intervalo_hrs = excluded.pm_intervalo_hrs,
            horometro_base = excluded.horometro_base,
            modulos_json = excluded.modulos_json,
            es_demo = excluded.es_demo,
            activa = excluded.activa,
            vfd_marca = excluded.vfd_marca,
            modbus_slave_id = excluded.modbus_slave_id,
            modo_hardware = excluded.modo_hardware,
            ec_air_node_id = excluded.ec_air_node_id,
            agua_dureza_ca = excluded.agua_dureza_ca,
            agua_alcalinidad = excluded.agua_alcalinidad,
            baliza_padre_id = excluded.baliza_padre_id,
            dose_config_json = excluded.dose_config_json
    """, (
        baliza_id, codigo_equipo, equipo, area, sala, perfil,
        voltaje_nom, ct_ratio, pm_intervalo, horometro_base,
        json.dumps(modulos, ensure_ascii=False), es_demo, activa, vfd_marca, modbus_slave_id,
        modo_hardware, ec_air_node_id, agua_dureza_ca, agua_alcalinidad,
        baliza_padre_id, json.dumps(dose_config, ensure_ascii=False)
    ))

    # Si se editó una baliza existente, limpiar su historial previo si cambió de equipo/perfil/voltaje
    # para que el dashboard refleje de inmediato la nueva configuración
    if old_baliza_id:
        c.execute(
            f"UPDATE telemetria_equipos SET codigo_equipo = {ph}, equipo = {ph}, area = {ph}, sala = {ph}, perfil_equipo = {ph}, ct_ratio = {ph}, pm_intervalo_hrs = {ph} WHERE LOWER(baliza_id) = LOWER({ph})",
            (codigo_equipo, equipo, area, sala, perfil, ct_ratio, pm_intervalo, baliza_id)
        )

    conn.commit()
    conn.close()
    return True, f"Baliza '{baliza_id}' vinculada correctamente a '{equipo}'."


def delete_baliza_config(baliza_id, borrar_telemetria=True):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE balizas_config SET baliza_padre_id = '' WHERE LOWER(baliza_padre_id) = LOWER({ph})", (baliza_id.strip(),))
    c.execute(f"DELETE FROM balizas_config WHERE LOWER(baliza_id) = LOWER({ph})", (baliza_id.strip(),))
    if borrar_telemetria:
        c.execute(f"DELETE FROM telemetria_equipos WHERE LOWER(baliza_id) = LOWER({ph})", (baliza_id.strip(),))
    conn.commit()
    conn.close()


def evaluar_telemetria_rev21(data, modulos=None, modo_hardware=None, baliza_cfg=None):
    """
    Evalúa variables activas según los módulos habilitados y el modo hardware de la baliza:
      - 'baliza_cableada': sensores cableados + ambiente SHT40 de tablero.
      - 'ec_air': nodo inalámbrico autónomo (sin SHT40 de tablero; evalúa batería 3.6 V, RSSI BLE y curtosis).
      - 'hibrido': baliza en tablero (con SHT40) + EC-Air inalámbrico (evalúa ambos sin conflictos).
    """
    perfil_key = data.get("perfil_equipo", "motor")
    perfil = get_perfil_config(perfil_key)
    mods = _normalizar_modulos(modulos, perfil_key) if modulos is not None else get_default_modulos(perfil_key)
    modo_hw = normalizar_modo_hardware(
        modo_hardware or data.get("modo_hardware"),
        baliza_id=data.get("baliza_id", ""),
        perfil_equipo=perfil_key,
    )

    alertas = []
    nivel = 0

    def _add(sev, msg):
        nonlocal nivel
        nivel = max(nivel, sev)
        prefix = "🔴" if sev == 2 else "🟡"
        alertas.append(f"{prefix} {msg}")

    # 1. Bloque Eléctrico 3Φ (NEMA MG-1)
    if mods.get("electrico", True):
        deseq_v = float(data.get("desequilibrio_v_pct", 0.0))
        desb_i = float(data.get("desbalance_i_pct", 0.0))
        v_prom = float(data.get("voltaje_prom", 0.0))
        _, _, desv_v_pct = evaluar_nivel_tension(v_prom)

        if deseq_v > 2.0:
            _add(2, f"Desequilibrio Tensión crítico ({deseq_v}%)")
        elif deseq_v >= 1.0:
            _add(1, f"Desequilibrio Tensión elevado ({deseq_v}%)")

        if desb_i > 10.0:
            _add(2, f"Desbalance Corriente crítico ({desb_i}%)")
        elif desb_i >= 5.0:
            _add(1, f"Desbalance Corriente elevado ({desb_i}%)")

        if abs(desv_v_pct) > 10.0:
            _add(2, f"Voltaje fuera de banda nominal ({desv_v_pct:+.1f}%)")
        elif abs(desv_v_pct) >= 5.0:
            _add(1, f"Desviación de voltaje ({desv_v_pct:+.1f}%)")

    # 2. Vibración ISO 20816
    if mods.get("vibracion", True):
        vib = float(data.get("vibracion_rms", 0.0))
        if vib >= 7.1:
            _add(2, f"Vibración ISO 20816 Zona D crítica ({vib} mm/s)")
        elif vib >= 4.5:
            _add(1, f"Vibración ISO 20816 Zona C restringida ({vib} mm/s)")

    # 3. Canales Analógicos 4–20 mA (AI1–AI4)
    if mods.get("analogico", False):
        for ai_key, cfg_ai in perfil["ai"].items():
            ma_val = float(data.get(f"{ai_key}_ma", 4.0))
            val_esc = escalar_4_20ma(ma_val, cfg_ai["min"], cfg_ai["max"])
            if val_esc is None:
                _add(2, f"{cfg_ai['label']}: Lazo 4-20 mA abierto ({ma_val} mA)")
                continue
            if "alarm_low" in cfg_ai and val_esc <= cfg_ai["alarm_low"]:
                _add(2, f"{cfg_ai['label']} crítico bajo ({val_esc} {cfg_ai['unit']})")
            elif "warn_low" in cfg_ai and val_esc <= cfg_ai["warn_low"]:
                _add(1, f"{cfg_ai['label']} bajo ({val_esc} {cfg_ai['unit']})")
            if "alarm_high" in cfg_ai and val_esc >= cfg_ai["alarm_high"]:
                _add(2, f"{cfg_ai['label']} crítico alto ({val_esc} {cfg_ai['unit']})")
            elif "warn_high" in cfg_ai and val_esc >= cfg_ai["warn_high"]:
                _add(1, f"{cfg_ai['label']} alto ({val_esc} {cfg_ai['unit']})")

    # 4. Sondas RTD PT100 (soporta umbrales mínimos y máximos — ideal para industria alimentaria / HACCP)
    if mods.get("rtd", True):
        for pt_key, cfg_pt in perfil["pt100"].items():
            t_val = float(data.get(pt_key, 0.0))
            if cfg_pt.get("alarm_low") is not None and t_val <= float(cfg_pt["alarm_low"]):
                _add(2, f"{cfg_pt['label']} crítica baja ({t_val} °C)")
            elif cfg_pt.get("warn_low") is not None and t_val <= float(cfg_pt["warn_low"]):
                _add(1, f"{cfg_pt['label']} baja ({t_val} °C)")
            if cfg_pt.get("alarm_high") is not None and t_val >= float(cfg_pt["alarm_high"]):
                _add(2, f"{cfg_pt['label']} crítica alta ({t_val} °C)")
            elif cfg_pt.get("warn_high") is not None and t_val >= float(cfg_pt["warn_high"]):
                _add(1, f"{cfg_pt['label']} elevada ({t_val} °C)")

    # 5. Entradas Digitales Optoacopladas (DI1–DI4)
    if mods.get("digital", True):
        for di_key, cfg_di in perfil["di"].items():
            di_val = int(data.get(di_key, 0))
            di_type = cfg_di.get("type", "info")
            if di_type == "alarm_on" and di_val == 1:
                _add(2, f"Disparo digital: {cfg_di['label']}")
            elif di_type == "alarm_off" and di_val == 0:
                _add(2, f"Pérdida de señal: {cfg_di['label']}")
            elif di_type == "warn_on" and di_val == 1:
                _add(1, f"Aviso digital: {cfg_di['label']}")

    # 6. Ambiente Interno del Tablero (SHT40 — aplica en Baliza Cableada e Híbrida, NO en EC-Air autónomo)
    if modo_hw in ("baliza_cableada", "ec_air", "hibrido"):
        t_tab = float(data.get("temp_tablero", 28.0))
        dp_tab = float(data.get("punto_rocio", 16.0))
        margen_rocio = round(t_tab - dp_tab, 1)
        if margen_rocio <= 2.5:
            _add(2, f"Riesgo condensación en tablero (ΔRocío {margen_rocio}°C)")
        elif margen_rocio <= 5.0:
            _add(1, f"Humedad alta en tablero (ΔRocío {margen_rocio}°C)")
        if t_tab >= 55.0:
            _add(2, f"Sobretemperatura interna tablero ({t_tab}°C)")
        elif t_tab >= 45.0:
            _add(1, f"Temperatura elevada en tablero ({t_tab}°C)")

    # 6b. Salud y Diagnóstico Espectral del Sensor Inalámbrico EC-Air (aplica en modo 'ec_air' e 'hibrido')
    if modo_hw in ("ec_air", "hibrido"):
        salud_air = parsear_salud_ec_air(data)
        if modo_hw == "ec_air":
            t_pcb = salud_air["temp_pcb_c"]
            if t_pcb >= 95.0:
                _add(2, f"Sobretemperatura crítica PCB EC-Air ({t_pcb}°C)")
            elif t_pcb >= 80.0:
                _add(1, f"Temperatura elevada PCB EC-Air ({t_pcb}°C)")
        if salud_air["batt_v"] is not None:
            bv = salud_air["batt_v"]
            if bv <= 2.75:
                _add(2, f"Batería EC-Air crítica ({bv:.2f} V — sustituir pila 1/2 AA)")
            elif bv <= 2.95:
                _add(1, f"Batería EC-Air baja ({bv:.2f} V — programar cambio pila 1/2 AA)")
        if salud_air["rssi_dbm"] is not None and salud_air["rssi_dbm"] < -90:
            _add(1, f"Señal BLE débil en nodo EC-Air ({salud_air['rssi_dbm']} dBm)")
        if salud_air["kurtosis"] is not None:
            kv = salud_air["kurtosis"]
            if kv >= 7.5:
                _add(2, f"Curtosis severa en rodamiento (K={kv:.1f} — impactos repetitivos)")
            elif kv >= 5.0:
                _add(1, f"Curtosis elevada en rodamiento (K={kv:.1f} — desgaste incipiente)")

    # 6c. Calidad de Agua y Diagnóstico LSI (Corrosión / Incrustación) para EC-Hydro
    if modo_hw == "ec_hydro":
        hd = parsear_datos_ec_hydro(data, baliza_cfg=baliza_cfg)
        lsi_i = hd.get("lsi_info")
        if lsi_i:
            if lsi_i["severidad"] == 2:
                _add(2, f"Agua {lsi_i['clasificacion']} (LSI={lsi_i['lsi']:+.2f} • pHs={lsi_i['phs']:.2f})")
            elif lsi_i["severidad"] == 1:
                _add(1, f"Agua {lsi_i['clasificacion']} (LSI={lsi_i['lsi']:+.2f})")
        if hd["ph"] is not None:
            if hd["ph"] < 6.5 or hd["ph"] > 9.0:
                _add(2, f"pH fuera de rango crítico ({hd['ph']:.2f} pH)")
            elif hd["ph"] < 6.8 or hd["ph"] > 8.5:
                _add(1, f"pH fuera de banda óptima ({hd['ph']:.2f} pH)")
        if hd["ec_us_cm"] is not None:
            if hd["ec_us_cm"] >= 4200.0:
                _add(2, f"Conductividad crítica ({hd['ec_us_cm']:.0f} µS/cm — purga inmediata)")
            elif hd["ec_us_cm"] >= 3500.0:
                _add(1, f"Conductividad elevada ({hd['ec_us_cm']:.0f} µS/cm)")
        if hd["orp_mv"] is not None:
            if hd["orp_mv"] < 200 or hd["orp_mv"] > 800:
                _add(2, f"ORP crítico ({hd['orp_mv']} mV — riesgo biológico/oxidación)")
            elif hd["orp_mv"] < 250 or hd["orp_mv"] > 750:
                _add(1, f"ORP fuera de rango ({hd['orp_mv']} mV)")
        if hd["cal_days"] is not None and hd["cal_days"] > 60:
            _add(1, f"Calibración de sondas vencida ({hd['cal_days']} días — calibrar pH 4/7)")
        if hd["probe_health"] is not None and hd["probe_health"] < 75:
            _add(1, f"Desgaste de electrodo pH ({hd['probe_health']}% — planificar recambio)")
        if hd["fuente_alim"] != "Externa 24V DC" and hd["batt_v"] is not None:
            if hd["batt_v"] <= 2.75:
                _add(2, f"Batería EC-Hydro crítica ({hd['batt_v']:.2f} V — cambiar 2×AA)")
            elif hd["batt_v"] <= 2.95:
                _add(1, f"Batería EC-Hydro baja ({hd['batt_v']:.2f} V)")
        if hd["rssi_dbm"] is not None and hd["rssi_dbm"] < -90:
            _add(1, f"Señal BLE débil en EC-Hydro ({hd['rssi_dbm']} dBm)")

    # 7. Bus RS-485 Modbus RTU (Batería EMCP + Diagnóstico Inteligente de Variadores VFD)
    if mods.get("modbus", False):
        modbus = data.get("modbus_data") or {}
        if isinstance(modbus, str):
            try:
                modbus = json.loads(modbus)
            except Exception:
                modbus = {}

        def _extraer_num_mb(val_raw):
            m_n = re.search(r"-?\d+(?:\.\d+)?", str(val_raw or "").replace(",", ""))
            return float(m_n.group(0)) if m_n else None

        # 7a. Batería arranque generadores Caterpillar EMCP
        for k_bat in ("bateria_vdc", "Batería Arranque"):
            if k_bat in modbus:
                bat = _extraer_num_mb(modbus[k_bat])
                if bat is not None:
                    if bat < 22.5:
                        _add(2, f"Batería arranque EMCP crítica ({bat} V DC)")
                    elif bat < 24.0:
                        _add(1, f"Batería arranque EMCP baja ({bat} V DC)")

        # 7b. Temperatura IGBT / Disipador o Estado Térmico del Variador VFD
        for k_igbt in ("Temp. IGBT", "Temp. Disipador", "temp_igbt_c", "Estado Térmico VFD"):
            if k_igbt in modbus:
                raw_s = str(modbus[k_igbt])
                t_igbt = _extraer_num_mb(raw_s)
                if t_igbt is not None:
                    if "%" in raw_s or "Térmico" in k_igbt:
                        if t_igbt >= 105.0:
                            _add(2, f"Sobrecarga térmica VFD crítica ({t_igbt:.0f}%)")
                        elif t_igbt >= 90.0:
                            _add(1, f"Carga térmica VFD elevada ({t_igbt:.0f}%)")
                    else:
                        if t_igbt >= 85.0:
                            _add(2, f"Sobretemperatura crítica IGBT VFD ({t_igbt:.1f} °C)")
                        elif t_igbt >= 75.0:
                            _add(1, f"Temperatura IGBT VFD elevada ({t_igbt:.1f} °C)")

        # 7c. Torque / Carga del Motor en VFD
        for k_trq in ("Torque Motor", "Torque VFD", "torque_pct"):
            if k_trq in modbus:
                trq = _extraer_num_mb(modbus[k_trq])
                if trq is not None:
                    if trq >= 105.0:
                        _add(2, f"Sobrecarga severa de torque VFD ({trq:.1f}%)")
                    elif trq >= 90.0:
                        _add(1, f"Torque elevado en motor VFD ({trq:.1f}%)")

        # 7d. Tensión de Bus DC del Variador VFD (detecta sobretensión OV / subtensión LU)
        for k_dc in ("Bus DC", "Voltaje Bus DC", "bus_dc_v"):
            if k_dc in modbus:
                v_dc = _extraer_num_mb(modbus[k_dc])
                if v_dc is not None and v_dc > 50.0:
                    v_nom_ref, _, _ = evaluar_nivel_tension(float(data.get("voltaje_prom", 480.0)) or 480.0)
                    if v_nom_ref < 300.0:  # Red 208V-240V (Bus DC nominal ~295-340V)
                        if v_dc > 400.0:
                            _add(2, f"Sobretensión Bus DC VFD ({v_dc:.0f} V DC — riesgo OV)")
                        elif v_dc < 220.0:
                            _add(2, f"Subtensión Bus DC VFD ({v_dc:.0f} V DC — riesgo LU)")
                    else:  # Red 400V-480V (Bus DC nominal ~565-680V)
                        if v_dc > 780.0:
                            _add(2, f"Sobretensión Bus DC VFD ({v_dc:.0f} V DC — riesgo OV)")
                        elif v_dc < 480.0:
                            _add(2, f"Subtensión Bus DC VFD ({v_dc:.0f} V DC — riesgo LU)")
                        elif v_dc > 740.0 or v_dc < 515.0:
                            _add(1, f"Bus DC VFD fuera de banda nominal ({v_dc:.0f} V DC)")

        # 7e. Código de Falla / Estado del Variador VFD (OC, OV, OH, GFF, LU, etc.)
        ok_tokens = {"", "0", "0X0000", "NINGUNA", "SIN FALLA", "NO FAULT", "OK", "NORMAL", "RUN", "RUN AUTO", "LISTO", "STOP", "EN LÍNEA OK", "NONE"}
        ok_substrings = ("SIN FALLA", "NINGUNA", "NO FAULT", "NORMAL", "RUN AUTO", "EN LÍNEA OK", "CONFORME")
        for k_flt in ("Código Falla", "Falla VFD", "Estado VFD", "falla_vfd"):
            if k_flt in modbus:
                val_flt = str(modbus[k_flt]).strip()
                up_flt = val_flt.upper()
                if up_flt in ok_tokens or any(s in up_flt for s in ok_substrings):
                    continue
                if any(w in up_flt for w in ("FALLA", "FAULT", "TRIP", "ERROR", "ALARMA", "OC", "OV", "OH", "GFF", "LU", "CAVIT", "SOBRE", "CORTE", "E-")) or (k_flt in ("Código Falla", "Falla VFD", "falla_vfd") and up_flt not in ok_tokens):
                    _add(2, f"Variador VFD reporta {k_flt}: {val_flt}")

    estado = "ALARMA" if nivel == 2 else ("ADVERTENCIA" if nivel == 1 else "OPERANDO")
    return estado, alertas


def insert_telemetria(data):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    modbus_json = data.get("modbus_json")
    if modbus_json is None:
        modbus_json = json.dumps(data.get("modbus_data", {}), ensure_ascii=False)
    alertas_json = data.get("alertas_json")
    if alertas_json is None:
        alertas_json = json.dumps(data.get("alertas", []), ensure_ascii=False)

    cols = [
        "baliza_id", "codigo_equipo", "equipo", "area", "sala", "perfil_equipo", "timestamp",
        "v_l1_l2", "v_l2_l3", "v_l3_l1", "voltaje_prom", "desequilibrio_v_pct",
        "i_l1", "i_l2", "i_l3", "corriente_prom", "desbalance_i_pct",
        "potencia_kw", "factor_potencia", "frecuencia_hz", "horometro_hrs",
        "pm_intervalo_hrs", "kwh_acum", "ct_ratio", "arranques_hr",
        "temperatura", "vibracion_rms",
        "ai1_ma", "ai2_ma", "ai3_ma", "ai4_ma",
        "pt100_1", "pt100_2",
        "di1", "di2", "di3", "di4",
        "temp_tablero", "humedad_tablero", "punto_rocio",
        "modbus_json", "alertas_json", "estado", "recibido_en"
    ]
    vals = (
        data["baliza_id"], data["codigo_equipo"], data["equipo"],
        data["area"], data.get("sala", ""), data.get("perfil_equipo", "motor"), data["timestamp"],
        data["v_l1_l2"], data["v_l2_l3"], data["v_l3_l1"],
        data["voltaje_prom"], data["desequilibrio_v_pct"],
        data["i_l1"], data["i_l2"], data["i_l3"],
        data["corriente_prom"], data["desbalance_i_pct"],
        data["potencia_kw"], data["factor_potencia"],
        data.get("frecuencia_hz", 60.0), data.get("horometro_hrs", 0.0),
        data.get("pm_intervalo_hrs", 2000.0), data.get("kwh_acum", 14598.0),
        data.get("ct_ratio", "100A / 333mV"), data.get("arranques_hr", 0),
        data["temperatura"], data["vibracion_rms"],
        data.get("ai1_ma", 4.0), data.get("ai2_ma", 4.0), data.get("ai3_ma", 4.0), data.get("ai4_ma", 4.0),
        data.get("pt100_1", data["temperatura"]), data.get("pt100_2", 0.0),
        int(data.get("di1", 0)), int(data.get("di2", 0)), int(data.get("di3", 0)), int(data.get("di4", 0)),
        data.get("temp_tablero", 28.0), data.get("humedad_tablero", 50.0), data.get("punto_rocio", 16.5),
        modbus_json, alertas_json, data["estado"],
        data.get("recibido_en") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    c.execute(
        f"INSERT INTO telemetria_equipos ({', '.join(cols)}) VALUES ({', '.join([ph]*len(cols))})",
        vals
    )
    conn.commit()
    conn.close()


def ingestar_trama_baliza_json(payload, area=None, sala=None, equipo=None, codigo_equipo=None, perfil_equipo=None):
    """
    Ingesta una trama JSON estándar desde el ESP32-S3 (Rev. 2.1).
    Si el device_id está registrado en balizas_config, resuelve automáticamente
    el Área, Sala, Equipo, Perfil, CT, intervalo PM y módulos habilitados.
    """
    device_id = (payload.get("device_id") or "B3P-UNI-001").strip().upper()
    baliza_cfg = get_baliza_by_id(device_id)

    if baliza_cfg:
        area = area or baliza_cfg["area"]
        sala = sala if sala is not None else baliza_cfg["sala"]
        equipo = equipo or baliza_cfg["equipo"]
        codigo_equipo = codigo_equipo or baliza_cfg["codigo_equipo"]
        perfil_equipo = perfil_equipo or baliza_cfg["perfil_equipo"]
        ct_ratio = payload.get("ct_ratio") or baliza_cfg["ct_ratio"]
        pm_intervalo = baliza_cfg["pm_intervalo_hrs"]
        modulos = baliza_cfg["modulos"]
    else:
        area = area or "Servicios Industriales"
        sala = sala or "Planta"
        equipo = equipo or f"Equipo {device_id}"
        codigo_equipo = codigo_equipo or device_id
        perfil_equipo = perfil_equipo or "motor"
        ct_ratio = payload.get("ct_ratio", "100A / 333mV")
        pm_intervalo = float(payload.get("electric", {}).get("pm_interval_hrs", 2000.0))
        modulos = get_default_modulos(perfil_equipo)

    elec = payload.get("electric", {})
    v_arr = elec.get("v", [480.0, 480.0, 480.0])
    i_arr = elec.get("i", [0.0, 0.0, 0.0])
    v_prom, deseq_v = calcular_desbalance_nema(v_arr[0], v_arr[1], v_arr[2])
    i_prom, desb_i = calcular_desbalance_nema(i_arr[0], i_arr[1], i_arr[2])

    ai = payload.get("analog_ma", {})
    rtd = payload.get("rtd_c", {})
    dig = payload.get("digital", {})
    env = payload.get("panel_env", {})
    t_tab = float(env.get("temp_c", 28.0))
    rh_tab = float(env.get("rh_pct", 50.0))
    dp_tab = calcular_punto_rocio(t_tab, rh_tab)
    modbus_data = payload.get("modbus_rs485", {})

    registro = {
        "baliza_id": device_id,
        "codigo_equipo": codigo_equipo,
        "equipo": equipo,
        "area": area,
        "sala": sala,
        "perfil_equipo": perfil_equipo,
        "timestamp": payload.get("timestamp", datetime.now().strftime("%H:%M:%S")),
        "v_l1_l2": round(float(v_arr[0]), 1),
        "v_l2_l3": round(float(v_arr[1]), 1),
        "v_l3_l1": round(float(v_arr[2]), 1),
        "voltaje_prom": v_prom,
        "desequilibrio_v_pct": deseq_v,
        "i_l1": round(float(i_arr[0]), 2),
        "i_l2": round(float(i_arr[1]), 2),
        "i_l3": round(float(i_arr[2]), 2),
        "corriente_prom": i_prom,
        "desbalance_i_pct": desb_i,
        "potencia_kw": round(float(elec.get("kw", 0.0)), 2),
        "factor_potencia": round(float(elec.get("pf", 0.90)), 2),
        "frecuencia_hz": round(float(elec.get("freq_hz", 60.0)), 2),
        "horometro_hrs": round(float(elec.get("runtime_hrs", 0.0)), 1),
        "pm_intervalo_hrs": round(float(pm_intervalo), 1),
        "kwh_acum": round(float(elec.get("kwh_total", 0.0)), 1),
        "ct_ratio": ct_ratio,
        "arranques_hr": int(elec.get("starts_hr", 0)),
        "temperatura": round(float(rtd.get("pt100_1", 0.0)), 1),
        "vibracion_rms": round(float(payload.get("vibration_rms_mms", 0.0)), 2),
        "ai1_ma": round(float(ai.get("ai1", 4.0)), 2),
        "ai2_ma": round(float(ai.get("ai2", 4.0)), 2),
        "ai3_ma": round(float(ai.get("ai3", 4.0)), 2),
        "ai4_ma": round(float(ai.get("ai4", 4.0)), 2),
        "pt100_1": round(float(rtd.get("pt100_1", 0.0)), 1),
        "pt100_2": round(float(rtd.get("pt100_2", 0.0)), 1),
        "di1": int(dig.get("di1", 0)),
        "di2": int(dig.get("di2", 0)),
        "di3": int(dig.get("di3", 0)),
        "di4": int(dig.get("di4", 0)),
        "temp_tablero": t_tab,
        "humedad_tablero": rh_tab,
        "punto_rocio": dp_tab,
        "modbus_data": modbus_data,
    }
    modo_hw_ing = baliza_cfg.get("modo_hardware") if baliza_cfg else normalizar_modo_hardware(None, device_id, perfil_equipo)
    estado, alertas = evaluar_telemetria_rev21(registro, modulos=modulos, modo_hardware=modo_hw_ing)
    registro["estado"] = estado
    registro["alertas"] = alertas
    insert_telemetria(registro)
    if estado in ("ALARMA", "ADVERTENCIA"):
        try:
            notificar_ntfy_equipos_criticos(async_send=True)
        except Exception:
            pass
    return registro


def _hidratar_telemetria_row(row_dict):
    try:
        row_dict["modbus_data"] = json.loads(row_dict.get("modbus_json") or "{}")
    except Exception:
        row_dict["modbus_data"] = {}
    try:
        row_dict["alertas"] = json.loads(row_dict.get("alertas_json") or "[]")
    except Exception:
        row_dict["alertas"] = []
    row_dict["perfil_equipo"] = row_dict.get("perfil_equipo") or "motor"
    row_dict["pm_intervalo_hrs"] = float(row_dict.get("pm_intervalo_hrs") or 2000.0)
    row_dict["kwh_acum"] = float(row_dict.get("kwh_acum") or 14598.0)
    row_dict["ct_ratio"] = row_dict.get("ct_ratio") or "100A / 333mV"
    rec_raw = row_dict.get("recibido_en")
    if isinstance(rec_raw, datetime):
        if rec_raw.tzinfo is None:
            rec_raw = rec_raw.replace(tzinfo=timezone.utc)
        row_dict["recibido_en"] = rec_raw.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif rec_raw is None:
        row_dict["recibido_en"] = ""
    else:
        row_dict["recibido_en"] = str(rec_raw).strip()
    return row_dict


def get_ultima_telemetria_equipos():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT t1.*
        FROM telemetria_equipos t1
        INNER JOIN (
            SELECT codigo_equipo, MAX(id) AS max_id
            FROM telemetria_equipos
            GROUP BY codigo_equipo
        ) t2 ON t1.codigo_equipo = t2.codigo_equipo AND t1.id = t2.max_id
        ORDER BY t1.baliza_id, t1.equipo
    """)
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_telemetria_row(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return rows


def get_ultima_telemetria_por_balizas():
    """Retorna un dict {BALIZA_ID_UPPER: ultima_trama_hidratada} en una sola consulta SQL."""
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT t1.*
        FROM telemetria_equipos t1
        INNER JOIN (
            SELECT LOWER(baliza_id) AS b_key, MAX(id) AS max_id
            FROM telemetria_equipos
            GROUP BY LOWER(baliza_id)
        ) t2 ON LOWER(t1.baliza_id) = t2.b_key AND t1.id = t2.max_id
    """)
    cols = [desc[0] for desc in c.description]
    out = {}
    for r in c.fetchall():
        d = _hidratar_telemetria_row(dict(zip(cols, r)))
        bid = str(d.get("baliza_id") or "").strip().upper()
        if bid:
            out[bid] = d
    conn.close()
    return out


def get_tickets_abiertos_live():
    """Consulta directa (sin caché) de tickets abiertos para alertas inmediatas en pantalla y voz."""
    conn, db_type = get_connection()
    c = conn.cursor()
    order_col = "codigo DESC" if db_type == "postgres" else "rowid DESC"
    c.execute(f"SELECT * FROM tickets WHERE estado = 'Abierto' ORDER BY {order_col}")
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_historico_telemetria(codigo_equipo, limite=20):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT timestamp, perfil_equipo, v_l1_l2, v_l2_l3, v_l3_l1, voltaje_prom, desequilibrio_v_pct,
               i_l1, i_l2, i_l3, corriente_prom, desbalance_i_pct,
               potencia_kw, factor_potencia, frecuencia_hz, horometro_hrs,
               pm_intervalo_hrs, kwh_acum, ct_ratio, arranques_hr,
               temperatura, vibracion_rms,
               ai1_ma, ai2_ma, ai3_ma, ai4_ma,
               pt100_1, pt100_2,
               di1, di2, di3, di4,
               temp_tablero, humedad_tablero, punto_rocio,
               modbus_json, alertas_json, estado
        FROM telemetria_equipos
        WHERE codigo_equipo = {ph}
        ORDER BY id DESC
        LIMIT {ph}
    """, (codigo_equipo, limite))
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_telemetria_row(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return list(reversed(rows))


def get_ultima_trama_meta_baliza(baliza_id):
    """
    Consulta ultrarrápida (1 fila, 4 columnas) para detectar si llegó una nueva trama
    desde el ESP32-S3 / Supabase y calcular su antigüedad real sin descargar todo el historial.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT id, timestamp, recibido_en, estado
        FROM telemetria_equipos
        WHERE LOWER(baliza_id) = LOWER({ph})
        ORDER BY id DESC
        LIMIT 1
    """, (baliza_id.strip(),))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    rec_raw = row[2]
    if isinstance(rec_raw, datetime):
        if rec_raw.tzinfo is None:
            rec_raw = rec_raw.replace(tzinfo=timezone.utc)
        rec_str = rec_raw.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    elif rec_raw is None:
        rec_str = ""
    else:
        rec_str = str(rec_raw).strip()
    return {
        "id": int(row[0]),
        "timestamp": str(row[1] or ""),
        "recibido_en": rec_str,
        "estado": str(row[3] or "OPERANDO"),
    }


def _parse_utc_datetime(val):
    """Parsea un timestamp ISO / datetime (con o sin zona horaria) a datetime UTC aware."""
    if not val:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=timezone.utc) if val.tzinfo is None else val.astimezone(timezone.utc)
    s = str(val).strip()
    if not s:
        return None
    # Aceptar 'Z' final y formato con espacio de PostgreSQL/SQLite
    s_norm = s.replace(" ", "T")
    if s_norm.endswith("Z"):
        s_norm = s_norm[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s_norm)
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(s[:19], fmt).replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def formatear_tiempo_transcurrido_es(segundos):
    """Convierte segundos transcurridos en texto compacto en español (Hace 12s, Hace 3 min 10s, Hace 2 h 15 min)."""
    if segundos is None:
        return "Sin marca de fecha"
    s = max(0, int(segundos))
    if s < 60:
        return f"Hace {s}s"
    if s < 3600:
        mins, rem = divmod(s, 60)
        return f"Hace {mins} min {rem}s" if rem else f"Hace {mins} min"
    if s < 86400:
        hrs, rem = divmod(s, 3600)
        mins = rem // 60
        return f"Hace {hrs} h {mins} min" if mins else f"Hace {hrs} h"
    dias, rem = divmod(s, 86400)
    hrs = rem // 3600
    return f"Hace {dias} d {hrs} h" if hrs else f"Hace {dias} d"


def evaluar_conectividad_baliza(item, umbral_offline_seg=90, ahora_utc=None):
    """
    Calcula el tiempo real transcurrido desde la última trama recibida en BD y determina
    si la baliza está EN LÍNEA o SIN CONEXIÓN (OFFLINE).
    Si la trama es anterior a la migración (sin recibido_en ni fecha completa), la marca como histórica OFFLINE.
    """
    now_utc = ahora_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    umbral = max(10, int(umbral_offline_seg or 90))

    rec_str = (item or {}).get("recibido_en") or ""
    ts_str = str((item or {}).get("timestamp") or "").strip()

    dt_rec = _parse_utc_datetime(rec_str)
    es_legacy = False
    if dt_rec is None and ts_str and ("-" in ts_str or "/" in ts_str):
        dt_rec = _parse_utc_datetime(ts_str)

    if dt_rec is None:
        es_legacy = True
        return {
            "en_linea": False,
            "edad_seg": None,
            "texto_edad": f"Trama histórica ({ts_str or 'sin hora'})",
            "umbral_seg": umbral,
            "hora_trama": ts_str,
            "trama_id": (item or {}).get("id"),
            "es_legacy": es_legacy,
        }

    edad_seg = max(0, int((now_utc - dt_rec).total_seconds()))
    en_linea = (edad_seg <= umbral)
    return {
        "en_linea": en_linea,
        "edad_seg": edad_seg,
        "texto_edad": formatear_tiempo_transcurrido_es(edad_seg),
        "umbral_seg": umbral,
        "hora_trama": ts_str or dt_rec.strftime("%H:%M:%S"),
        "trama_id": (item or {}).get("id"),
        "es_legacy": es_legacy,
    }


def comparar_lecturas_telemetria(prev_item, curr_item, modulos=None, perfil_cfg=None, modo_hardware="baliza_cableada"):
    """
    Compara dos tramas consecutivas de una baliza y detecta únicamente las variables
    que cambiaron realmente respecto a la lectura anterior (evitando ruido mínimo).
    Retorna {'cambio_detectado': bool, 'cambios': list[dict], 'resumen_chips': list[str]}.
    """
    if not prev_item or not curr_item:
        return {"cambio_detectado": False, "cambios": [], "resumen_chips": []}

    mods = modulos or {}
    cambios = []

    def _cmp_num(clave, etiqueta, unidad, tol=0.1, dec=1):
        try:
            v1 = float(prev_item.get(clave, 0.0) or 0.0)
            v2 = float(curr_item.get(clave, 0.0) or 0.0)
        except Exception:
            return
        diff = v2 - v1
        if abs(diff) >= tol:
            signo = "+" if diff > 0 else ""
            fmt = f"{{:.{dec}f}}"
            u_sp = f" {unidad}" if unidad else ""
            cambios.append({
                "variable": etiqueta,
                "anterior": fmt.format(v1),
                "actual": fmt.format(v2),
                "delta": f"{signo}{fmt.format(diff)}{u_sp}",
                "texto": f"{etiqueta}: {fmt.format(v1)} → {fmt.format(v2)}{u_sp} ({signo}{fmt.format(diff)})",
            })

    # Estado global y ambiente tablero SHT40
    st1 = str(prev_item.get("estado") or "")
    st2 = str(curr_item.get("estado") or "")
    if st1 and st2 and st1 != st2:
        cambios.append({
            "variable": "Estado",
            "anterior": st1,
            "actual": st2,
            "delta": "",
            "texto": f"Estado: {st1} → {st2}",
        })

    _cmp_num("horometro_hrs", "Horómetro", "h", tol=0.1, dec=1)
    _cmp_num("arranques_hr", "Arranques/h", "", tol=1.0, dec=0)
    if modo_hardware != "ec_hydro":
        _cmp_num("temp_tablero", "Temp. Tablero", "°C", tol=0.2, dec=1)
        _cmp_num("humedad_tablero", "Hum. Tablero", "%", tol=0.5, dec=1)

    if mods.get("electrico", True):
        _cmp_num("voltaje_prom", "Voltaje prom.", "V", tol=0.2, dec=1)
        _cmp_num("corriente_prom", "Corriente prom.", "A", tol=0.1, dec=1)
        _cmp_num("potencia_kw", "Potencia", "kW", tol=0.1, dec=1)
        _cmp_num("desequilibrio_v_pct", "Desb. Voltaje", "%", tol=0.1, dec=2)
        _cmp_num("desbalance_i_pct", "Desb. Corriente", "%", tol=0.1, dec=2)

    if mods.get("vibracion", True):
        _cmp_num("vibracion_rms", "Vibración RMS", "mm/s", tol=0.05, dec=2)

    if mods.get("rtd", True):
        pt_cfg = (perfil_cfg or {}).get("pt100") or {}
        lbl_p1 = (pt_cfg.get("pt100_1") or {}).get("label", "PT100-1")
        lbl_p2 = (pt_cfg.get("pt100_2") or {}).get("label", "PT100-2")
        _cmp_num("pt100_1", lbl_p1, "°C", tol=0.2, dec=1)
        _cmp_num("pt100_2", lbl_p2, "°C", tol=0.2, dec=1)

    if mods.get("analogico", False):
        ai_cfg = (perfil_cfg or {}).get("ai") or {}
        for ak in ("ai1", "ai2", "ai3", "ai4"):
            lbl_a = (ai_cfg.get(ak) or {}).get("label", ak.upper())
            _cmp_num(f"{ak}_ma", f"{lbl_a} (lazo)", "mA", tol=0.05, dec=2)

    if mods.get("digital", True):
        di_cfg = (perfil_cfg or {}).get("di") or {}
        for dk in ("di1", "di2", "di3", "di4"):
            d1 = int(prev_item.get(dk, 0) or 0)
            d2 = int(curr_item.get(dk, 0) or 0)
            if d1 != d2:
                lbl_d = (di_cfg.get(dk) or {}).get("label", dk.upper())
                cambios.append({
                    "variable": lbl_d,
                    "anterior": str(d1),
                    "actual": str(d2),
                    "delta": "",
                    "texto": f"{lbl_d}: {d1} → {d2}",
                })

    if mods.get("modbus", False):
        mb1 = prev_item.get("modbus_data") or {}
        mb2 = curr_item.get("modbus_data") or {}
        for mk in sorted(set(list(mb1.keys()) + list(mb2.keys()))):
            v1 = str(mb1.get(mk, "-")).strip()
            v2 = str(mb2.get(mk, "-")).strip()
            if v1 != v2:
                cambios.append({
                    "variable": str(mk),
                    "anterior": v1,
                    "actual": v2,
                    "delta": "",
                    "texto": f"{mk}: {v1} → {v2}",
                })

    return {
        "cambio_detectado": len(cambios) > 0,
        "cambios": cambios,
        "resumen_chips": [c["texto"] for c in cambios[:8]],
    }


def get_historico_telemetria_por_baliza(baliza_id, limite=20):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT id, timestamp, recibido_en, baliza_id, codigo_equipo, equipo, area, sala,
               perfil_equipo, v_l1_l2, v_l2_l3, v_l3_l1, voltaje_prom, desequilibrio_v_pct,
               i_l1, i_l2, i_l3, corriente_prom, desbalance_i_pct,
               potencia_kw, factor_potencia, frecuencia_hz, horometro_hrs,
               pm_intervalo_hrs, kwh_acum, ct_ratio, arranques_hr,
               temperatura, vibracion_rms,
               ai1_ma, ai2_ma, ai3_ma, ai4_ma,
               pt100_1, pt100_2,
               di1, di2, di3, di4,
               temp_tablero, humedad_tablero, punto_rocio,
               modbus_json, alertas_json, estado
        FROM telemetria_equipos
        WHERE LOWER(baliza_id) = LOWER({ph})
        ORDER BY id DESC
        LIMIT {ph}
    """, (baliza_id.strip(), limite))
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_telemetria_row(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return list(reversed(rows))


def get_telemetria_export(baliza_id=None, limite=1000, anio=None, mes_num=None):
    """Retorna registros de telemetría (de todas las balizas o de una específica), opcionalmente filtrados por año y mes."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    lim = max(1, min(10000, int(limite or 1000)))
    conds = []
    params = []

    if baliza_id and str(baliza_id).strip():
        conds.append(f"LOWER(baliza_id) = LOWER({ph})")
        params.append(str(baliza_id).strip())

    if anio:
        anio_i = int(str(anio).strip())
        if mes_num:
            m_i = int(mes_num)
            ini_dt = datetime(anio_i, m_i, 1, tzinfo=timezone.utc)
            fin_dt = datetime(anio_i + (1 if m_i == 12 else 0), 1 if m_i == 12 else m_i + 1, 1, tzinfo=timezone.utc)
        else:
            ini_dt = datetime(anio_i, 1, 1, tzinfo=timezone.utc)
            fin_dt = datetime(anio_i + 1, 1, 1, tzinfo=timezone.utc)

        if db_type == "postgres":
            conds.append(f"recibido_en >= {ph} AND recibido_en < {ph}")
            params.extend([ini_dt, fin_dt])
        else:
            pref = f"{anio_i:04d}-{int(mes_num):02d}" if mes_num else f"{anio_i:04d}-"
            conds.append(f"recibido_en LIKE {ph}")
            params.append(f"{pref}%")

    where_sql = f"WHERE {' AND '.join(conds)}" if conds else ""
    c.execute(f"""
        SELECT * FROM telemetria_equipos
        {where_sql}
        ORDER BY id DESC
        LIMIT {ph}
    """, tuple(params + [lim]))
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_telemetria_row(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return rows


def _plantillas_equipos_demo(forzar_falla=False):
    return [
        {
            "baliza_id": "B3P-UNI-CALD01", "area": "Servicios Industriales", "sala": "Sala de Calderas",
            "equipo": "Caldera Industrial #01 (Vapor 150 BHP)", "codigo_equipo": "CAL-01", "perfil": "caldera",
            "v_base": 480.0, "i_base": 42.6, "vib_base": 6.4 if forzar_falla else 1.85,
            "horometro": 1843.1, "pm_intervalo": 2000.0, "kwh_acum": 14598.0, "ct_ratio": "100A / 333mV",
            "arranques": 8 if forzar_falla else 3,
            "ai_vals": (16.5, 13.4, 21.0, 4420.0) if forzar_falla else (61.8, 9.3, 8.4, 2204.0),
            "pt_vals": (274.5, 98.2) if forzar_falla else (184.4, 89.6),
            "di_vals": (1, 0, 0, 1) if forzar_falla else (0, 0, 1, 1),
            "env": (39.2, 82.0) if forzar_falla else (36.4, 54.2),
            "modbus": {
                "Modulación": "0 %" if forzar_falla else "68 %",
                "Secuencia Llama": "CORTE LWCO" if forzar_falla else "EN FUEGO",
                "Presión Gas": "245 mbar",
                "Señal UV Llama": "0 %" if forzar_falla else "88 %",
                "Horas Fuego": "1,610 h",
            },
            "falla_elec": False,
        },
        {
            "baliza_id": "B3P-UNI-COMP02", "area": "Servicios Industriales", "sala": "Sala de Compresores",
            "equipo": "Compresor de Aire #02 (Tornillo 75 HP)", "codigo_equipo": "CMP-01", "perfil": "compresor",
            "v_base": 480.0, "i_base": 86.2, "vib_base": 7.6 if forzar_falla else 2.15,
            "horometro": 3620.4, "pm_intervalo": 4000.0, "kwh_acum": 48920.0, "ct_ratio": "150A / 333mV",
            "arranques": 9 if forzar_falla else 3,
            "ai_vals": (4.6, 1.32, 4.4, 305.0) if forzar_falla else (8.4, 0.36, 8.1, 345.0),
            "pt_vals": (106.4, 78.5) if forzar_falla else (81.5, 48.2),
            "di_vals": (1, 1 if forzar_falla else 0, 1, 0),
            "env": (34.2, 58.0),
            "modbus": {
                "Estado Válvula": "DESCARGA" if forzar_falla else "EN CARGA",
                "Horas en Carga": "3,140 h",
                "Punto Consigna": "8.5 bar",
                "Presión Interna": "9.1 bar",
                "Código Falla": "E-04 ALTA T. ACEITE" if forzar_falla else "NINGUNA",
            },
            "falla_elec": forzar_falla,
        },
        {
            "baliza_id": "B3P-UNI-GEN03", "area": "Servicios Industriales", "sala": "Caseta de Generación",
            "equipo": "Generador Caterpillar #03 (600 kVA)", "codigo_equipo": "GEN-CAT-600", "perfil": "generador",
            "v_base": 480.0, "i_base": 512.0, "vib_base": 7.4 if forzar_falla else 2.65,
            "horometro": 1486.2, "pm_intervalo": 1500.0, "kwh_acum": 182450.0, "ct_ratio": "1000A / 333mV",
            "arranques": 2 if forzar_falla else 1,
            "ai_vals": (15.5, 2.0, 2.1, 96.0) if forzar_falla else (78.4, 4.8, 2.2, 70.5),
            "pt_vals": (101.2, 542.0) if forzar_falla else (86.5, 412.0),
            "di_vals": (1, 1 if forzar_falla else 0, 1 if forzar_falla else 0, 1),
            "env": (35.1, 55.4),
            "modbus": {
                "Batería Arranque": "21.6 V DC" if forzar_falla else "26.8 V DC",
                "Velocidad Motor": "1,800 RPM",
                "Presión Aceite": "2.0 bar" if forzar_falla else "4.8 bar",
                "Combustible EMCP": "15.5 %" if forzar_falla else "78.4 %",
                "Estado EMCP": "SPN 168 BAT BAJA" if forzar_falla else "EMCP 4.2 OK",
            },
            "falla_elec": False,
        },
        {
            "baliza_id": "B3P-UNI-CHIL04", "area": "Servicios Industriales", "sala": "Planta de Chillers",
            "equipo": "Chiller Agua Helada #04 (120 TR)", "codigo_equipo": "CHL-01", "perfil": "chiller",
            "v_base": 480.0, "i_base": 148.0, "vib_base": 5.8 if forzar_falla else 2.10,
            "horometro": 5412.6, "pm_intervalo": 6000.0, "kwh_acum": 96340.0, "ct_ratio": "250A / 333mV",
            "arranques": 4 if forzar_falla else 1,
            "ai_vals": (382.0, 2.3, 26.2, 310.0) if forzar_falla else (168.0, 4.8, 16.4, 385.0),
            "pt_vals": (13.8, 19.6) if forzar_falla else (7.2, 12.6),
            "di_vals": (1, 1 if forzar_falla else 0, 1, 1),
            "env": (31.0, 88.5) if forzar_falla else (29.5, 56.0),
            "modbus": {
                "COP Estimado": "2.9" if forzar_falla else "4.6",
                "Carga Compresor": "96 %" if forzar_falla else "74 %",
                "Subenfriamiento": "5.8 °C",
                "Etapas Activas": "2 / 2",
                "Alarma Chiller": "ALTA PRESIÓN + HEPA" if forzar_falla else "NORMAL",
            },
            "falla_elec": False,
        },
        {
            "baliza_id": "B3P-UNI-BOMB05", "area": "Servicios Industriales", "sala": "Cuarto de Bombas",
            "equipo": "Bomba Centrífuga #05 (Agua Proceso)", "codigo_equipo": "BOM-01", "perfil": "bomba",
            "v_base": 460.0, "i_base": 29.4, "vib_base": 7.5 if forzar_falla else 1.55,
            "horometro": 3190.8, "pm_intervalo": 3500.0, "kwh_acum": 22410.0, "ct_ratio": "100A / 333mV",
            "arranques": 6 if forzar_falla else 2,
            "ai_vals": (1.6, 0.25, 110.0, 12.0) if forzar_falla else (6.4, 1.8, 242.0, 78.0),
            "pt_vals": (91.4, 86.2) if forzar_falla else (58.0, 49.0),
            "di_vals": (0 if forzar_falla else 1, 1 if forzar_falla else 0, 0, 1),
            "env": (31.5, 60.0),
            "modbus": {
                "Frecuencia VFD": "54.5 Hz",
                "Torque Motor": "94 %" if forzar_falla else "71 %",
                "Temp. IGBT": "72.4 °C" if forzar_falla else "46.2 °C",
                "Velocidad": "1,635 RPM",
                "Estado VFD": "CAVITACIÓN / SECO" if forzar_falla else "RUN AUTO",
            },
            "falla_elec": False,
        },
        {
            "baliza_id": "B3P-UNI-FARM06", "area": "Microbiología", "sala": "Área Estéril",
            "equipo": "Autoclave / Sala Limpia #06 (GMP)", "codigo_equipo": "AUT-01", "perfil": "farmaceutica",
            "v_base": 480.0, "i_base": 24.5, "vib_base": 5.2 if forzar_falla else 1.25,
            "horometro": 2910.5, "pm_intervalo": 3000.0, "kwh_acum": 19840.0, "ct_ratio": "60A / 333mV",
            "arranques": 4 if forzar_falla else 2,
            "ai_vals": (6.5, 3.35, 1.48, 0.27) if forzar_falla else (18.5, 2.15, 0.82, 0.45),
            "pt_vals": (134.2, 26.8) if forzar_falla else (121.4, 21.2),
            "di_vals": (0 if forzar_falla else 1, 1, 1 if forzar_falla else 0, 1),
            "env": (24.5, 48.0),
            "modbus": {
                "Ciclos / Hora": "4",
                "OEE Lote": "78.4 %" if forzar_falla else "94.2 %",
                "Estado GMP": "DESVIACIÓN ΔP" if forzar_falla else "CONFORME GMP",
                "Lote Activo": "L-2026-418",
                "Validación": "21 CFR Part 11",
            },
            "falla_elec": False,
        },
    ]


def _parse_ct_amperaje(ct_ratio_str):
    """Extrae el amperaje primario de una cadena como '250A / 333mV' -> 250.0."""
    try:
        token = str(ct_ratio_str or "100A").split("/")[0].upper().replace("A", "").strip()
        return max(10.0, float(token))
    except Exception:
        return 100.0


def _construir_plantilla_desde_baliza(baliza_cfg, forzar_falla=False):
    """
    Construye una plantilla realista para cualquier equipo configurado en balizas_config,
    usando su voltaje real, relación de CT, perfil de sensores, horómetro y módulos habilitados.
    """
    perfil = baliza_cfg.get("perfil_equipo") or "motor"
    # Buscar referencia por perfil en las plantillas base (o motor por defecto)
    ref_por_perfil = {p["perfil"]: p for p in _plantillas_equipos_demo(forzar_falla=forzar_falla)}
    ct_amp = _parse_ct_amperaje(baliza_cfg.get("ct_ratio", "100A / 333mV"))
    i_est = round(ct_amp * 0.46, 1)

    if perfil in ref_por_perfil:
        base = dict(ref_por_perfil[perfil])
        # Si es un equipo personalizado (no el ID demo exacto), ajustar corriente al CT real elegido
        if baliza_cfg["baliza_id"] != base["baliza_id"]:
            base["i_base"] = i_est
    elif baliza_cfg.get("modo_hardware") == "ec_hydro" or perfil == "ec_hydro":
        base = {
            "vib_base": 0.0,
            "arranques": 0,
            "ai_vals": (1850.0, 8.35, 220.0, 1202.0) if forzar_falla else (650.0, 7.95, 420.0, 422.0),
            "pt_vals": (32.0, 38.0) if forzar_falla else (12.0, 29.0),
            "di_vals": (1, 1, 1, 0) if forzar_falla else (0, 0, 1, 0),
            "env": (38.0, 45.0) if forzar_falla else (29.0, 45.0),
            "modbus": {
                "pH Agua": "8.35 pH" if forzar_falla else "7.95 pH",
                "ORP (Redox)": "215 mV" if forzar_falla else "420 mV",
                "Conductividad": "1850 µS/cm" if forzar_falla else "650 µS/cm",
                "TDS": "1202 ppm" if forzar_falla else "422 ppm",
                "Alimentación": "2.89 V (16% • 2×AA)" if forzar_falla else "3.56 V (95% • 2×AA)",
                "Señal RF (RSSI)": "-68 dBm (Óptima)",
                "Última Calibración": "72 días" if forzar_falla else "14 días",
                "Salud Sonda pH": "71%" if forzar_falla else "96%",
            },
            "falla_elec": False,
            "i_base": 0.0,
        }
    elif baliza_cfg.get("modo_hardware") == "ec_air" or perfil == "ec_air":
        base = {
            "vib_base": 7.65 if forzar_falla else 1.84,
            "arranques": 6 if forzar_falla else 1,
            "ai_vals": (18.0, 0.0, 0.0, 0.0) if forzar_falla else (94.0, 0.0, 0.0, 0.0),
            "pt_vals": (89.2, 52.0) if forzar_falla else (56.4, 34.0),
            "di_vals": (1, 1, 1, 1) if forzar_falla else (0, 0, 1, 0),
            "env": (52.0, 45.0) if forzar_falla else (34.0, 45.0),
            "modbus": {
                "Batería EC-Air": "2.86 V (14%)" if forzar_falla else "3.58 V (94%)",
                "Señal RF (RSSI)": "-93 dBm (Débil)" if forzar_falla else "-66 dBm (Óptima)",
                "Vib. X/Y/Z": "5.90 / 3.85 / 3.12 mm/s" if forzar_falla else "1.42 / 0.98 / 1.15 mm/s",
                "Pico FFT / Curtosis": "119.4 Hz • K=7.8" if forzar_falla else "59.8 Hz • K=3.1",
                "Estado Motor": "EN MARCHA",
            },
            "falla_elec": False,
            "i_base": 0.0,
        }
    elif perfil == "motor_vfd":
        vfd_k = (baliza_cfg.get("vfd_marca") or "abb_acs").strip()
        vfd_info = VFD_MARCAS_MODBUS.get(vfd_k, VFD_MARCAS_MODBUS["abb_acs"])
        v_nom_t = float(baliza_cfg.get("voltaje_nom") or 480.0)
        bus_dc_ok = 315 if v_nom_t < 300.0 else 668
        bus_dc_err = 418 if v_nom_t < 300.0 else 795
        base = {
            "vib_base": 7.6 if forzar_falla else 1.65,
            "arranques": 7 if forzar_falla else 2,
            "ai_vals": (97.0, 58.5, 6.2, 50.0) if forzar_falla else (68.0, 52.4, 6.2, 48.0),
            "pt_vals": (91.5, 96.8) if forzar_falla else (61.2, 56.4),
            "di_vals": (1, 0, 0, 0) if forzar_falla else (0, 0, 1, 1),
            "env": (48.5, 76.0) if forzar_falla else (33.8, 49.5),
            "modbus": {
                "Marca VFD": vfd_info["nombre"],
                "Frecuencia Salida": "58.4 Hz" if forzar_falla else "52.4 Hz",
                "Corriente Motor": f"{round(i_est * 1.18, 1)} A" if forzar_falla else f"{i_est} A",
                "Torque Motor": "108.5 %" if forzar_falla else "68.2 %",
                "Bus DC": f"{bus_dc_err} V DC" if forzar_falla else f"{bus_dc_ok} V DC",
                "Temp. IGBT": "87.4 °C" if forzar_falla else "51.6 °C",
                "Código Falla": "OH / OVERHEAT + OV" if forzar_falla else "0 (SIN FALLA)",
            },
            "falla_elec": forzar_falla,
            "i_base": i_est,
        }
    else:
        p_cfg = get_perfil_config(perfil)
        # Generar valores AI realistas dentro del rango seguro (o fuera de umbral en falla)
        ai_vals_gen = []
        for idx_a, ak in enumerate(["ai1", "ai2", "ai3", "ai4"]):
            ca = p_cfg["ai"][ak]
            mn, mx = float(ca["min"]), float(ca["max"])
            span = max(0.01, mx - mn)
            lo_safe = float(ca.get("warn_low", ca.get("alarm_low", mn + 0.2 * span)))
            hi_safe = float(ca.get("warn_high", ca.get("alarm_high", mx - 0.2 * span)))
            if hi_safe <= lo_safe:
                lo_safe, hi_safe = mn + 0.25 * span, mx - 0.25 * span
            if forzar_falla and idx_a == 0:
                if ca.get("alarm_low") is not None:
                    v_a = max(mn, float(ca["alarm_low"]) - 0.08 * span)
                elif ca.get("alarm_high") is not None:
                    v_a = min(mx, float(ca["alarm_high"]) + 0.08 * span)
                else:
                    v_a = mn + 0.92 * span
            else:
                v_a = round((lo_safe + hi_safe) / 2.0, 2)
            ai_vals_gen.append(round(v_a, 2))

        # Generar valores PT100 realistas (soporta cámaras frías negativas y pasteurizadores/hornos)
        pt_vals_gen = []
        for idx_p, pk in enumerate(["pt100_1", "pt100_2"]):
            cp = p_cfg["pt100"][pk]
            al_lo = cp.get("alarm_low")
            wn_lo = cp.get("warn_low")
            wn_hi = cp.get("warn_high")
            al_hi = cp.get("alarm_high")
            if al_lo is not None and al_hi is not None:
                lo_s = float(wn_lo if wn_lo is not None else al_lo)
                hi_s = float(wn_hi if wn_hi is not None else al_hi)
                if forzar_falla and idx_p == 0:
                    v_p = round(float(al_hi) + max(2.0, abs(hi_s - lo_s) * 0.35), 1)
                else:
                    v_p = round((lo_s + hi_s) / 2.0, 1)
            elif al_lo is not None:
                lo_s = float(wn_lo if wn_lo is not None else al_lo)
                v_p = round(float(al_lo) - 3.0, 1) if (forzar_falla and idx_p == 0) else round(lo_s + 6.0, 1)
            elif al_hi is not None:
                hi_s = float(wn_hi if wn_hi is not None else al_hi)
                v_p = round(float(al_hi) + 6.0, 1) if (forzar_falla and idx_p == 0) else (round(hi_s - 6.0, 1) if hi_s <= 10.0 else round(hi_s * 0.72, 1))
            else:
                v_p = 75.0 if (forzar_falla and idx_p == 0) else (52.0 if idx_p == 0 else 44.0)
            pt_vals_gen.append(v_p)

        # Generar estados digitales coherentes con su comportamiento configurado
        di_vals_gen = []
        falla_di_disparada = False
        for dk in ["di1", "di2", "di3", "di4"]:
            dt = p_cfg["di"][dk].get("type", "info")
            if forzar_falla and not falla_di_disparada and dt in ("alarm_on", "alarm_off"):
                di_vals_gen.append(1 if dt == "alarm_on" else 0)
                falla_di_disparada = True
            else:
                di_vals_gen.append(1 if dt in ("alarm_off", "info") else 0)

        base = {
            "vib_base": 7.5 if forzar_falla else 1.75,
            "arranques": 8 if forzar_falla else 2,
            "ai_vals": tuple(ai_vals_gen),
            "pt_vals": tuple(pt_vals_gen),
            "di_vals": tuple(di_vals_gen),
            "env": (37.5, 84.0) if forzar_falla else (31.4, 54.0),
            "modbus": {
                "Estado Controlador": "ALARMA ACTIVA" if forzar_falla else "EN LÍNEA OK",
                "Modo Operación": "AUTOMÁTICO",
                "Consigna Activa": f"{pt_vals_gen[0]} °C",
                "Comunicación": "9600 bps OK",
            },
            "falla_elec": forzar_falla,
            "i_base": i_est,
        }

    # Si la baliza está en modo Híbrido (Rev. 2.1 + EC-Air BLE), enriquecer modbus con la salud del nodo EC-Air
    if baliza_cfg.get("modo_hardware") == "hibrido":
        mb_h = dict(base.get("modbus") or {})
        mb_h["Nodo EC-Air BLE"] = baliza_cfg.get("ec_air_node_id") or "EC-AIR-001"
        mb_h["Batería EC-Air"] = "2.88 V (16%)" if forzar_falla else "3.57 V (93%)"
        mb_h["Señal RF (RSSI)"] = "-92 dBm (Débil)" if forzar_falla else "-64 dBm (Óptima)"
        mb_h["Pico FFT / Curtosis"] = "118.2 Hz • K=6.4" if forzar_falla else "59.8 Hz • K=3.0"
        base["modbus"] = mb_h

    # Forzar falla eléctrica si el equipo tiene deshabilitados otros sensores de proceso
    mods = baliza_cfg.get("modulos") or get_default_modulos(perfil)
    falla_elec = bool(base.get("falla_elec", False)) or (forzar_falla and (perfil == "motor" or not mods.get("analogico", False)))

    horo_base = float(baliza_cfg.get("horometro_base") or 0.0)
    v_nom = float(baliza_cfg.get("voltaje_nom") or 480.0)
    kwh_est = round(max(120.0, horo_base * (1.732 * v_nom * base["i_base"] * 0.9 / 1000.0) * 0.35), 0)

    return {
        "baliza_id": baliza_cfg["baliza_id"],
        "area": baliza_cfg["area"],
        "sala": baliza_cfg.get("sala") or "",
        "equipo": baliza_cfg["equipo"],
        "codigo_equipo": baliza_cfg["codigo_equipo"],
        "perfil": perfil,
        "v_base": v_nom,
        "i_base": base["i_base"],
        "vib_base": base["vib_base"],
        "horometro": horo_base,
        "pm_intervalo": float(baliza_cfg.get("pm_intervalo_hrs") or 2000.0),
        "kwh_acum": kwh_est,
        "ct_ratio": baliza_cfg.get("ct_ratio") or "100A / 333mV",
        "arranques": base["arranques"],
        "ai_vals": base["ai_vals"],
        "pt_vals": base["pt_vals"],
        "di_vals": base["di_vals"],
        "env": base["env"],
        "modbus": base["modbus"],
        "falla_elec": falla_elec,
        "modulos": mods,
        "modo_hardware": baliza_cfg.get("modo_hardware", "baliza_cableada"),
    }


def _generar_registro_desde_plantilla(item, ts_str):
    perfil_cfg = get_perfil_config(item["perfil"])
    mods = item.get("modulos") or get_default_modulos(item["perfil"])
    v_base = item["v_base"]
    i_base = item["i_base"]

    if item["falla_elec"]:
        v12 = round(v_base + random.uniform(7.5, 12.5), 1)
        v23 = round(v_base - random.uniform(9.0, 14.5), 1)
        v31 = round(v_base + random.uniform(-2.0, 2.0), 1)
        i1 = round(i_base * random.uniform(1.09, 1.14), 2)
        i2 = round(i_base * random.uniform(0.84, 0.90), 2)
        i3 = round(i_base * random.uniform(0.98, 1.03), 2)
    else:
        v12 = round(v_base + random.uniform(-1.5, 1.6), 1)
        v23 = round(v_base + random.uniform(-1.5, 1.6), 1)
        v31 = round(v_base + random.uniform(-1.5, 1.6), 1)
        i1 = round(max(0.0, i_base + random.uniform(-0.6, 0.6)), 1)
        i2 = round(max(0.0, i_base + random.uniform(-0.6, 0.6)), 1)
        i3 = round(max(0.0, i_base + random.uniform(-0.6, 0.6)), 1)

    v_prom, deseq_v = calcular_desbalance_nema(v12, v23, v31)
    i_prom, desb_i = calcular_desbalance_nema(i1, i2, i3)
    pf = round(random.uniform(0.89, 0.92), 2)
    kw = round((1.73205 * v_prom * i_prom * pf) / 1000.0, 1)
    freq = round(60.0 + random.uniform(-0.04, 0.04), 2)
    vib = round(max(0.2, item["vib_base"] + random.uniform(-0.18, 0.22)), 2)

    ai_ma = {}
    for idx_ai, ai_k in enumerate(["ai1", "ai2", "ai3", "ai4"]):
        c_ai = perfil_cfg["ai"][ai_k]
        span = c_ai["max"] - c_ai["min"]
        val_jitter = item["ai_vals"][idx_ai] + random.uniform(-0.01 * span, 0.01 * span)
        ai_ma[f"{ai_k}_ma"] = valor_a_4_20ma(val_jitter, c_ai["min"], c_ai["max"])

    pt1 = round(item["pt_vals"][0] + random.uniform(-0.6, 0.7), 1)
    pt2 = round(item["pt_vals"][1] + random.uniform(-0.5, 0.5), 1)

    t_tab = round(item["env"][0] + random.uniform(-0.3, 0.4), 1)
    rh_tab = round(max(20.0, min(96.0, item["env"][1] + random.uniform(-0.8, 0.9))), 1)
    dp_tab = calcular_punto_rocio(t_tab, rh_tab)
    di1, di2, di3, di4 = item["di_vals"]

    registro = {
        "baliza_id": item["baliza_id"],
        "codigo_equipo": item["codigo_equipo"],
        "equipo": item["equipo"],
        "area": item["area"],
        "sala": item["sala"],
        "perfil_equipo": item["perfil"],
        "timestamp": ts_str,
        "v_l1_l2": v12, "v_l2_l3": v23, "v_l3_l1": v31,
        "voltaje_prom": v_prom, "desequilibrio_v_pct": deseq_v,
        "i_l1": i1, "i_l2": i2, "i_l3": i3,
        "corriente_prom": i_prom, "desbalance_i_pct": desb_i,
        "potencia_kw": kw, "factor_potencia": pf,
        "frecuencia_hz": freq,
        "horometro_hrs": round(item["horometro"] + random.uniform(0.0, 0.1), 1),
        "pm_intervalo_hrs": item["pm_intervalo"],
        "kwh_acum": round(item["kwh_acum"] + random.uniform(0.0, 2.0), 0),
        "ct_ratio": item["ct_ratio"],
        "arranques_hr": item["arranques"],
        "temperatura": pt1,
        "vibracion_rms": vib,
        "ai1_ma": ai_ma["ai1_ma"], "ai2_ma": ai_ma["ai2_ma"],
        "ai3_ma": ai_ma["ai3_ma"], "ai4_ma": ai_ma["ai4_ma"],
        "pt100_1": pt1, "pt100_2": pt2,
        "di1": di1, "di2": di2, "di3": di3, "di4": di4,
        "temp_tablero": t_tab, "humedad_tablero": rh_tab, "punto_rocio": dp_tab,
        "modbus_data": item["modbus"],
    }
    estado, alertas = evaluar_telemetria_rev21(registro, modulos=mods, modo_hardware=item.get("modo_hardware"))
    registro["estado"] = estado
    registro["alertas"] = alertas
    return registro


def asegurar_historial_baliza(baliza_cfg, n_puntos=12):
    """Si una baliza configurada aún no tiene historial, siembra n_puntos base para las gráficas en vivo."""
    hist = get_historico_telemetria_por_baliza(baliza_cfg["baliza_id"], limite=2)
    if len(hist) >= 2:
        return
    now = datetime.now()
    plantilla = _construir_plantilla_desde_baliza(baliza_cfg, forzar_falla=False)
    for step in range(n_puntos, 0, -1):
        ts = (now - timedelta(seconds=step * 2)).strftime("%H:%M:%S")
        reg = _generar_registro_desde_plantilla(plantilla, ts)
        insert_telemetria(reg)


def cargar_balizas_demo(n_puntos=14):
    """Registra las 6 balizas industriales de demostración (es_demo=1) y siembra historial suave."""
    plantillas = _plantillas_equipos_demo(forzar_falla=False)
    for p in plantillas:
        mods = get_default_modulos(p["perfil"])
        save_baliza_config({
            "baliza_id": p["baliza_id"],
            "codigo_equipo": p["codigo_equipo"],
            "equipo": p["equipo"],
            "area": p["area"],
            "sala": p["sala"],
            "perfil_equipo": p["perfil"],
            "voltaje_nom": p["v_base"],
            "ct_ratio": p["ct_ratio"],
            "pm_intervalo_hrs": p["pm_intervalo"],
            "horometro_base": p["horometro"],
            "modulos": mods,
            "es_demo": 1,
            "activa": 1,
        }, old_baliza_id=p["baliza_id"])
        baliza = get_baliza_by_id(p["baliza_id"])
        if baliza:
            asegurar_historial_baliza(baliza, n_puntos=n_puntos)


def vaciar_balizas_demo():
    """Elimina únicamente las balizas de demostración (es_demo=1) y su telemetría, conservando las reales."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute("SELECT baliza_id FROM balizas_config WHERE es_demo = 1")
    demo_ids = [r[0] for r in c.fetchall()]
    for bid in demo_ids:
        c.execute(f"DELETE FROM telemetria_equipos WHERE LOWER(baliza_id) = LOWER({ph})", (bid,))
    c.execute("DELETE FROM balizas_config WHERE es_demo = 1")
    conn.commit()
    conn.close()
    return len(demo_ids)


def asegurar_historial_demo_balizas(n_puntos=14):
    """Compatibilidad hacia atrás: carga las 6 balizas demo si se invoca explícitamente."""
    cargar_balizas_demo(n_puntos=n_puntos)


def simular_lectura_balizas(forzar_falla=False, codigo_objetivo=None, baliza_id_objetivo=None):
    """
    Inserta una lectura nueva en tiempo real para las balizas configuradas en balizas_config.
    Si baliza_id_objetivo o codigo_objetivo está definido, actualiza solo ese nodo.
    """
    now_str = datetime.now().strftime("%H:%M:%S")
    balizas = get_balizas_config(solo_activas=True)
    for b in balizas:
        if baliza_id_objetivo is not None and b["baliza_id"].lower() != baliza_id_objetivo.strip().lower():
            continue
        if codigo_objetivo is not None and b["codigo_equipo"].lower() != codigo_objetivo.strip().lower():
            continue
        plantilla = _construir_plantilla_desde_baliza(b, forzar_falla=forzar_falla)
        reg = _generar_registro_desde_plantilla(plantilla, now_str)
        insert_telemetria(reg)
    if forzar_falla:
        try:
            notificar_ntfy_equipos_criticos(async_send=True)
        except Exception:
            pass


def limpiar_telemetria():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM telemetria_equipos")
    conn.commit()
    conn.close()


# ==============================================================================
# PROGRAMA ANUAL DE MANTENIMIENTO PREVENTIVO (EXCEL / CSV FOR-MAN-102 + EDICIÓN)
# ==============================================================================

FRECUENCIAS_PM = {
    "W": "Semanal",
    "M": "Mensual",
    "B": "Bimensual",
    "T": "Trimestral",
    "S": "Semestral",
    "A": "Anual",
    "P": "Preventivo",
}

ORDEN_FRECUENCIAS = ["W", "M", "B", "T", "S", "A"]

OPCIONES_TIPO_PM = [
    ("Mensual", "M"),
    ("Bimensual", "B"),
    ("Trimestral", "T"),
    ("Semestral", "S"),
    ("Anual", "A"),
    ("Semanal", "W"),
    ("Mensual + Semestral", "M+S"),
    ("Mensual + Anual", "M+A"),
    ("Trimestral + Anual", "T+A"),
    ("Semestral + Anual", "S+A"),
]

_MAP_MESES_ALIAS = {
    "ene": "Ene", "enero": "Ene", "jan": "Ene", "january": "Ene",
    "feb": "Feb", "febrero": "Feb", "february": "Feb",
    "mar": "Mar", "marzo": "Mar", "march": "Mar",
    "abr": "Abr", "abril": "Abr", "apr": "Abr", "april": "Abr",
    "may": "May", "mayo": "May",
    "jun": "Jun", "junio": "Jun", "june": "Jun",
    "jul": "Jul", "julio": "Jul", "july": "Jul",
    "ago": "Ago", "agosto": "Ago", "aug": "Ago", "august": "Ago",
    "sep": "Sep", "sept": "Sep", "septiembre": "Sep", "set": "Sep", "setiembre": "Sep",
    "oct": "Oct", "octubre": "Oct", "october": "Oct",
    "nov": "Nov", "noviembre": "Nov", "november": "Nov",
    "dic": "Dic", "diciembre": "Dic", "dec": "Dic", "december": "Dic",
}


def _norm_txt_plan(val):
    if val is None:
        return ""
    s = str(val).strip()
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip()


def _detectar_mes_header(cell_val):
    norm = _norm_txt_plan(cell_val)
    if not norm:
        return None
    if norm in _MAP_MESES_ALIAS:
        return _MAP_MESES_ALIAS[norm]
    first_tok = re.split(r"[\s\-/_.,]+", norm)[0]
    return _MAP_MESES_ALIAS.get(first_tok)


def parse_frecuencia_pm(raw_val):
    """
    Convierte el contenido de una celda de mes ('M', 'T', 'S', 'A', 'B', 'W', 'MA', 'T/A',
    'Mensual', 'Trimestral', 'X', etc.) en (codigo_canonico, etiqueta_legible).
    Retorna (None, None) si la celda no representa una tarea preventiva.
    """
    if raw_val is None:
        return None, None
    txt = _norm_txt_plan(raw_val)
    if not txt or txt in ("nan", "none", "-", "--", "n/a", "na", "0", "no", "false"):
        return None, None

    found = []

    def _add(code):
        if code not in found:
            found.append(code)

    # Palabras completas primero
    word_map = [
        ("semanal", "W"),
        ("mensual", "M"),
        ("bimensual", "B"),
        ("bimestral", "B"),
        ("trimestral", "T"),
        ("semestral", "S"),
        ("anual", "A"),
    ]
    for word, code in word_map:
        if word in txt:
            _add(code)

    # Si no hubo palabras completas, analizar códigos cortos (ej. 'M', 'T', 'M/A', 'MA', 'T S')
    if not found:
        upper_clean = re.sub(r"[^A-Z0-9+/,\s]", "", str(raw_val).upper()).strip()
        if not upper_clean:
            return None, None
        tokens = [t for t in re.split(r"[\s/,+&-]+", upper_clean) if t]
        for tok in tokens:
            if tok in ("X", "SI", "YES", "1", "PM", "P", "OK"):
                _add("P")
            elif len(tok) <= 4 and all(ch in "WMBTSA" for ch in tok):
                for ch in tok:
                    _add(ch)
            elif tok in FRECUENCIAS_PM:
                _add(tok)

    if not found:
        return None, None

    # Si se encontraron frecuencias reales, descartar marcador genérico 'P'
    reales = [c for c in ORDEN_FRECUENCIAS if c in found]
    if reales:
        cod = "+".join(reales)
        lbl = " + ".join(FRECUENCIAS_PM[c] for c in reales)
        return cod, lbl

    if "P" in found:
        return "P", "Preventivo"
    return None, None


def _combinar_codigos_frec(lista_codigos):
    reales = []
    tiene_p = False
    for cod in lista_codigos:
        if not cod:
            continue
        for part in str(cod).split("+"):
            part = part.strip().upper()
            if part in ORDEN_FRECUENCIAS and part not in reales:
                reales.append(part)
            elif part == "P":
                tiene_p = True
    if reales:
        reales_ord = [c for c in ORDEN_FRECUENCIAS if c in reales]
        return "+".join(reales_ord), " + ".join(FRECUENCIAS_PM[c] for c in reales_ord)
    if tiene_p:
        return "P", "Preventivo"
    return None, None


def _resolver_area_maestra(area_raw, areas_existentes):
    """Empareja el área del archivo con las áreas del portal (ignorando tildes, mayúsculas y singular/plural)."""
    limpia = " ".join(str(area_raw or "").strip().split())
    if not limpia:
        return "General"
    norm_in = _norm_txt_plan(limpia)
    norm_in_sing = norm_in[:-1] if (len(norm_in) > 4 and norm_in.endswith("s")) else norm_in

    for a in areas_existentes:
        na = _norm_txt_plan(a)
        na_sing = na[:-1] if (len(na) > 4 and na.endswith("s")) else na
        if norm_in == na or norm_in_sing == na_sing:
            return a

    # Capitalización limpia para áreas nuevas (evitar TODO MAYÚSCULAS si viene así del Excel)
    if limpia.isupper() and len(limpia) > 3:
        return limpia.title()
    return limpia


def parse_programa_mantenimiento_archivo(file_bytes, filename, areas_existentes=None, omitir_fuera_servicio=True):
    """
    Lee un archivo Excel (.xlsx/.xlsm) o CSV (.csv) con formato FOR-MAN-102 o tabla anual estándar.
    Detecta automáticamente:
      - La fila de encabezados (aunque existan filas de título/logo arriba).
      - El año del documento si aparece en las filas superiores.
      - Columnas de metadatos (CÓDIGO, DESCRIPCIÓN/EQUIPO, MARCA, UBICACIÓN/SALA, ÁREA, DISCIPLINA, OBSERVACIONES).
      - Los 12 meses (tanto 1 columna por mes como encabezados combinados con sub-columnas semanales).
    Retorna un diccionario con 'anio_detectado', 'items', 'equipos_unicos', 'omitidos', 'errores'.
    """
    areas_existentes = list(areas_existentes or [])
    ext = os.path.splitext(filename or "")[1].lower()
    rows_matrix = []
    merged_header_spans = {}  # (row_idx_0, col_idx_0) -> end_col_idx_0

    if ext in (".xlsx", ".xlsm"):
        import io
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
        ws = wb.active

        # Registrar celdas combinadas (clave para encabezados mensuales con 4 sub-columnas semanales)
        merged_value_map = {}
        for rng in ws.merged_cells.ranges:
            top_val = ws.cell(rng.min_row, rng.min_col).value
            if rng.min_row == rng.max_row and rng.max_col > rng.min_col:
                merged_header_spans[(rng.min_row - 1, rng.min_col - 1)] = rng.max_col - 1
            for rr in range(rng.min_row, rng.max_row + 1):
                for cc in range(rng.min_col, rng.max_col + 1):
                    if rr != rng.min_row or cc != rng.min_col:
                        merged_value_map[(rr - 1, cc - 1)] = (rng.min_row - 1, rng.min_col - 1, top_val)

        max_r = ws.max_row or 0
        max_c = ws.max_column or 0
        for r_i in range(max_r):
            row_vals = []
            for c_i in range(max_c):
                val = ws.cell(r_i + 1, c_i + 1).value
                # Rellenar celdas combinadas verticalmente (ej. si Área o Equipo está combinado entre filas)
                if val is None and (r_i, c_i) in merged_value_map:
                    src_r, src_c, src_val = merged_value_map[(r_i, c_i)]
                    if src_c == c_i and src_r != r_i:
                        val = src_val
                row_vals.append(val)
            rows_matrix.append(row_vals)
    elif ext == ".csv":
        import csv
        import io
        text_decoded = None
        for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
            try:
                text_decoded = file_bytes.decode(enc)
                break
            except Exception:
                continue
        if text_decoded is None:
            return {"ok": False, "error": "No se pudo decodificar el archivo CSV."}
        sample = text_decoded[:2048]
        delim = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.reader(io.StringIO(text_decoded), delimiter=delim)
        rows_matrix = [list(r) for r in reader]
    else:
        return {"ok": False, "error": "Formato no soportado. Adjunta un archivo Excel (.xlsx) o CSV (.csv)."}

    if not rows_matrix:
        return {"ok": False, "error": "El archivo está vacío."}

    # 1. Buscar la fila que contiene los nombres de los meses (al menos 3 meses reconocidos)
    header_row_idx = None
    best_month_count = 0
    for r_i, row in enumerate(rows_matrix[:35]):
        meses_en_fila = {_detectar_mes_header(v) for v in row if _detectar_mes_header(v)}
        if len(meses_en_fila) >= 3 and len(meses_en_fila) > best_month_count:
            best_month_count = len(meses_en_fila)
            header_row_idx = r_i

    if header_row_idx is None:
        return {
            "ok": False,
            "error": "No se encontraron las columnas de los meses (ENE, FEB, MAR ... DIC). Descarga la plantilla modelo o verifica los encabezados."
        }

    # 2. Detectar año en las filas superiores o en la misma fila de cabecera
    anio_detectado = None
    for r_i in range(0, min(len(rows_matrix), header_row_idx + 1)):
        for v in rows_matrix[r_i]:
            if v is None:
                continue
            m_y = re.search(r"\b(202[0-9]|203[0-9])\b", str(v))
            if m_y:
                anio_detectado = m_y.group(1)

    # 3. Mapear columnas de meses (soporta 1 columna por mes o columnas combinadas por semanas)
    header_row = rows_matrix[header_row_idx]
    prev_header_row = rows_matrix[header_row_idx - 1] if header_row_idx > 0 else []

    month_cols = {}  # col_idx -> 'Ene'..'Dic'
    month_starts = []
    for c_i, val in enumerate(header_row):
        m_name = _detectar_mes_header(val)
        if m_name:
            month_starts.append((c_i, m_name))
            end_c = merged_header_spans.get((header_row_idx, c_i), c_i)
            for cc in range(c_i, end_c + 1):
                month_cols[cc] = m_name

    # Si no hubo merged_cells pero existen huecos en blanco entre meses consecutivos (ej. CSV exportado de tabla semanal),
    # asignar esas columnas intermedias vacías al mes inmediatamente anterior.
    if month_starts:
        for idx_ms, (c_start, m_name) in enumerate(month_starts):
            if idx_ms + 1 < len(month_starts):
                c_next = month_starts[idx_ms + 1][0]
                if c_next - c_start > 1 and all(
                    (header_row[cc] is None or str(header_row[cc]).strip() == "")
                    for cc in range(c_start + 1, c_next)
                ):
                    for cc in range(c_start, c_next):
                        month_cols[cc] = m_name

    # 4. Mapear columnas de metadatos (buscando en header_row y en header_row - 1 por si los meses están una fila debajo del año)
    col_map = {
        "codigo": None, "equipo": None, "marca": None,
        "ubicacion": None, "area": None, "disciplina": None, "observaciones": None
    }
    aliases_meta = {
        "codigo": ("codigo", "cod", "cod.", "code", "id equipo", "tag"),
        "equipo": ("descripcion", "equipo", "activo", "maquina", "nombre equipo", "equipo / maquina", "nombre"),
        "marca": ("marca", "fabricante", "brand"),
        "ubicacion": ("ubicacion", "sala", "sala / ubicacion", "localizacion", "lugar"),
        "area": ("area", "sector", "zona", "departamento", "linea"),
        "disciplina": ("disciplina", "categoria", "tipo"),
        "observaciones": ("observaciones", "observacion", "notas", "comentarios", "estado"),
    }

    for candidate_row in (header_row, prev_header_row):
        for c_i, val in enumerate(candidate_row):
            if c_i in month_cols:
                continue
            nv = _norm_txt_plan(val)
            if not nv:
                continue
            for field, keys in aliases_meta.items():
                if col_map[field] is not None:
                    continue
                if nv in keys or any(nv.startswith(k + " ") for k in keys):
                    col_map[field] = c_i

    if col_map["equipo"] is None:
        return {
            "ok": False,
            "error": "No se encontró la columna de equipo ('DESCRIPCIÓN' o 'EQUIPO'). Verifica los encabezados del archivo."
        }

    # 5. Leer filas de equipos debajo del encabezado
    items_parsed = []
    equipos_unicos = {}
    omitidos_fuera_serv = 0

    for r_i in range(header_row_idx + 1, len(rows_matrix)):
        row = rows_matrix[r_i]
        if not row or all(v is None or str(v).strip() == "" for v in row):
            continue

        def _get(field):
            idx = col_map.get(field)
            if idx is None or idx >= len(row) or row[idx] is None:
                return ""
            return " ".join(str(row[idx]).strip().split())

        equipo = _get("equipo")
        codigo = _get("codigo")
        marca = _get("marca")
        ubicacion = _get("ubicacion")
        area_raw = _get("area")
        disciplina = _get("disciplina")
        obs = _get("observaciones")

        # Detener o saltar filas de leyenda / pie de firma al final del documento
        norm_eq = _norm_txt_plan(equipo)
        norm_cod = _norm_txt_plan(codigo)
        if norm_cod in ("leyenda", "codigo", "aprobado por:", "elaborado por:") or norm_eq in ("leyenda", "descripcion", "equipo"):
            continue
        if any(w in norm_cod for w in ("mantenimiento anual", "mantenimiento mensual", "mantenimiento trimestral", "mantenimiento semestral", "aprobado por")):
            continue
        if not equipo:
            continue

        # Verificar estado Fuera de Servicio / Fuera de Uso
        norm_obs = _norm_txt_plan(obs)
        if omitir_fuera_servicio and any(flag in norm_obs for flag in ("fuera de servicio", "fuera de uso", "inactivo", "desincorporado", "dado de baja")):
            omitidos_fuera_serv += 1
            continue

        area_resuelta = _resolver_area_maestra(area_raw or disciplina or "General", areas_existentes)

        # Recolectar tareas por mes
        mes_codigos = {m: [] for m in NOMBRES_MESES}
        for c_i, m_name in month_cols.items():
            if c_i < len(row):
                cod_f, _ = parse_frecuencia_pm(row[c_i])
                if cod_f:
                    mes_codigos[m_name].append(cod_f)

        tiene_algun_pm = False
        for m_name in NOMBRES_MESES:
            if not mes_codigos[m_name]:
                continue
            cod_comb, lbl_comb = _combinar_codigos_frec(mes_codigos[m_name])
            if not cod_comb:
                continue
            tiene_algun_pm = True
            items_parsed.append({
                "mes": m_name,
                "area": area_resuelta,
                "sala": ubicacion,
                "codigo_equipo": codigo,
                "equipo": equipo,
                "marca": marca,
                "disciplina": disciplina,
                "tipo_pm": lbl_comb,
                "codigo_frec": cod_comb,
                "origen": "Archivo",
                "estado": "Pendiente",
                "observaciones": obs,
            })

        if tiene_algun_pm:
            eq_key = (area_resuelta, equipo.lower(), codigo.lower())
            equipos_unicos[eq_key] = {
                "area": area_resuelta,
                "sala": ubicacion,
                "nombre": equipo,
                "codigo": codigo,
            }

    if not items_parsed:
        return {
            "ok": False,
            "error": "No se detectaron tareas preventivas (M, B, T, S, A, W o nombres de frecuencia) en las columnas de los meses."
        }

    return {
        "ok": True,
        "anio_detectado": anio_detectado,
        "items": items_parsed,
        "equipos_unicos": list(equipos_unicos.values()),
        "omitidos_fuera_servicio": omitidos_fuera_serv,
        "meses_detectados": sorted(list(set(month_cols.values())), key=lambda m: NOMBRES_MESES.index(m)),
    }


def ensure_anio_en_matriz(anio, areas=None):
    """Garantiza que existan filas en matriz_solicitudes para el año indicado y todas las áreas."""
    anio_str = str(anio).strip()
    if areas is None:
        cfg = get_config()
        areas = list(cfg.get("equiposPorArea", {}).keys())
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    for mes in NOMBRES_MESES:
        for area in areas:
            if db_type == "postgres":
                c.execute(f"""
                    INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
                    ON CONFLICT (anio, mes, area) DO NOTHING
                """, (anio_str, mes, area))
            else:
                c.execute(f"""
                    INSERT OR IGNORE INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
                """, (anio_str, mes, area))
    conn.commit()
    conn.close()


def _sync_matriz_prev_programados_conn(c, db_type, anio, mes=None, area=None):
    """
    Recalcula prev_programados y prev_realizados en matriz_solicitudes y sincroniza plan_equipos_seleccionados.
    Combina tareas marcadas como 'Ejecutado' en el Plan Anual + tickets Preventivos cerrados de equipos fuera del plan,
    evitando doble conteo y actualizando automáticamente Visor de Resultados y Mapa de Calor PMP.
    """
    ph = _ph(db_type)
    anio_str = str(anio)

    meses_sync = [mes] if mes else list(NOMBRES_MESES)
    if area:
        areas_sync = [area]
    else:
        c.execute(f"SELECT DISTINCT area FROM matriz_solicitudes WHERE anio = {ph}", (anio_str,))
        areas_set = {r[0] for r in c.fetchall()}
        c.execute(f"SELECT DISTINCT area FROM plan_mantenimiento_items WHERE anio = {ph}", (anio_str,))
        areas_set.update(r[0] for r in c.fetchall())
        areas_sync = sorted(list(areas_set))

    for m in meses_sync:
        for a in areas_sync:
            c.execute(f"""
                SELECT equipo, codigo_equipo, tipo_pm, estado
                FROM plan_mantenimiento_items
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
                ORDER BY id ASC
            """, (anio_str, m, a))
            rows = c.fetchall()
            cnt_prog = len(rows)
            cnt_exec_plan = sum(1 for r in rows if (r[3] or "").strip() == "Ejecutado")

            plan_codes = {(r[1] or "").strip().lower() for r in rows if (r[1] or "").strip()}
            plan_names = {(r[0] or "").strip().lower() for r in rows if (r[0] or "").strip()}

            # Sumar tickets Preventivos cerrados que correspondan a equipos NO listados en el plan de ese mes
            c.execute(f"""
                SELECT codigo_equipo, equipo
                FROM tickets
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
                  AND estado = 'Cerrado' AND tipo_tarea = 'Preventivo'
            """, (anio_str, m, a))
            cnt_tickets_extra = 0
            for t_cod, t_eq in c.fetchall():
                c_l = (t_cod or "").strip().lower()
                e_l = (t_eq or "").strip().lower()
                if (c_l and c_l in plan_codes) or (e_l and e_l in plan_names):
                    continue
                cnt_tickets_extra += 1

            cnt_real = cnt_exec_plan + cnt_tickets_extra

            eq_labels = [
                f"{r[0]} ({r[1]}) — {r[2]}" if r[1] else f"{r[0]} — {r[2]}"
                for r in rows
            ]

            if db_type == "postgres":
                c.execute(f"""
                    INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, {ph}, {ph}, 0)
                    ON CONFLICT (anio, mes, area) DO UPDATE SET
                        prev_programados = excluded.prev_programados,
                        prev_realizados = excluded.prev_realizados
                """, (anio_str, m, a, cnt_prog, cnt_real))
            else:
                c.execute(f"""
                    INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
                    VALUES ({ph}, {ph}, {ph}, 0, 0, {ph}, {ph}, 0)
                    ON CONFLICT(anio, mes, area) DO UPDATE SET
                        prev_programados = excluded.prev_programados,
                        prev_realizados = excluded.prev_realizados
                """, (anio_str, m, a, cnt_prog, cnt_real))

            c.execute(f"""
                INSERT INTO plan_equipos_seleccionados (anio, mes, area, equipos_json)
                VALUES ({ph}, {ph}, {ph}, {ph})
                ON CONFLICT(anio, mes, area) DO UPDATE SET equipos_json = excluded.equipos_json
            """, (anio_str, m, a, json.dumps(eq_labels, ensure_ascii=False)))


def importar_plan_anual_items(anio, items, equipos_unicos=None, reemplazar_anio=True, registrar_maestros=True):
    """Guarda todo el programa anual parseado en BD, registra maestros nuevos si se pide y sincroniza KPIs."""
    anio_str = str(anio).strip()
    areas_nuevas = []
    equipos_nuevos = 0

    if registrar_maestros and equipos_unicos:
        cfg = get_config()
        eq_por_area = cfg.setdefault("equiposPorArea", {})
        salas_por_area = cfg.setdefault("salasPorArea", {})
        cambio_cfg = False

        for eq in equipos_unicos:
            a = eq["area"]
            if a not in eq_por_area:
                eq_por_area[a] = []
                salas_por_area.setdefault(a, [])
                areas_nuevas.append(a)
                cambio_cfg = True
            sala_eq = eq.get("sala", "")
            if sala_eq and sala_eq not in salas_por_area.setdefault(a, []):
                salas_por_area[a].append(sala_eq)
                cambio_cfg = True
            ya_existe = any(
                (e.get("codigo") and eq.get("codigo") and e["codigo"].strip().lower() == eq["codigo"].strip().lower())
                or e["nombre"].strip().lower() == eq["nombre"].strip().lower()
                for e in eq_por_area[a]
            )
            if not ya_existe:
                eq_por_area[a].append({
                    "nombre": eq["nombre"],
                    "codigo": eq.get("codigo", ""),
                    "sala": sala_eq,
                    "perfil": "motor",
                })
                equipos_nuevos += 1
                cambio_cfg = True

        if cambio_cfg:
            save_config(cfg)
            for a_new in areas_nuevas:
                add_area_to_matriz(a_new)

    ensure_anio_en_matriz(anio_str)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    if reemplazar_anio:
        c.execute(f"DELETE FROM plan_mantenimiento_items WHERE anio = {ph}", (anio_str,))

    insertados = 0
    for it in items:
        # En modo combinar, evitar duplicar mismo equipo+mes+tipo_pm
        if not reemplazar_anio:
            c.execute(f"""
                SELECT COUNT(*) FROM plan_mantenimiento_items
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
                  AND LOWER(equipo) = LOWER({ph}) AND LOWER(codigo_equipo) = LOWER({ph})
            """, (anio_str, it["mes"], it["area"], it["equipo"], it.get("codigo_equipo", "")))
            if c.fetchone()[0] > 0:
                continue

        c.execute(f"""
            INSERT INTO plan_mantenimiento_items (
                anio, mes, area, sala, codigo_equipo, equipo, marca, disciplina,
                tipo_pm, codigo_frec, origen, estado, observaciones
            ) VALUES ({', '.join([ph]*13)})
        """, (
            anio_str,
            it["mes"],
            it["area"],
            it.get("sala", ""),
            it.get("codigo_equipo", ""),
            it["equipo"],
            it.get("marca", ""),
            it.get("disciplina", ""),
            it.get("tipo_pm", "Mensual"),
            it.get("codigo_frec", "M"),
            it.get("origen", "Archivo"),
            it.get("estado", "Pendiente"),
            it.get("observaciones", ""),
        ))
        insertados += 1

    _sync_matriz_prev_programados_conn(c, db_type, anio_str)
    conn.commit()
    conn.close()
    return {
        "insertados": insertados,
        "areas_nuevas": len(areas_nuevas),
        "equipos_nuevos": equipos_nuevos,
    }


def get_plan_items(anio, mes=None, area=None):
    """Retorna la lista de tareas preventivas programadas para un año/mes/área."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds = [f"anio = {ph}"]
    params = [str(anio)]
    if mes:
        conds.append(f"mes = {ph}")
        params.append(mes)
    if area:
        conds.append(f"area = {ph}")
        params.append(area)
    sql = f"SELECT * FROM plan_mantenimiento_items WHERE {' AND '.join(conds)} ORDER BY area ASC, codigo_equipo ASC, equipo ASC, id ASC"
    c.execute(sql, tuple(params))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def add_plan_item(anio, mes, area, equipo, tipo_pm="Mensual", codigo_frec="M",
                  codigo_equipo="", sala="", marca="", disciplina="",
                  origen="Manual", estado="Pendiente", observaciones=""):
    """Agrega manualmente (o como reprogramado) un equipo al plan preventivo de un mes."""
    anio_str = str(anio).strip()
    ensure_anio_en_matriz(anio_str)
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO plan_mantenimiento_items (
            anio, mes, area, sala, codigo_equipo, equipo, marca, disciplina,
            tipo_pm, codigo_frec, origen, estado, observaciones
        ) VALUES ({', '.join([ph]*13)})
    """, (
        anio_str, mes, area, sala, codigo_equipo, equipo.strip(), marca, disciplina,
        tipo_pm, codigo_frec, origen, estado, observaciones
    ))
    _sync_matriz_prev_programados_conn(c, db_type, anio_str, mes=mes, area=area)
    conn.commit()
    conn.close()


def delete_plan_item(item_id):
    """Elimina un equipo programado de un mes y actualiza los contadores de cumplimiento."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT anio, mes, area FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    anio, mes, area = row
    c.execute(f"DELETE FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    _sync_matriz_prev_programados_conn(c, db_type, anio, mes=mes, area=area)
    conn.commit()
    conn.close()
    return True


def update_plan_item_estado(item_id, nuevo_estado):
    """Cambia el estado (Ejecutado / Pendiente) y actualiza al instante Prev. Realizados y Prev. Prog. en matriz_solicitudes."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT anio, mes, area FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    anio, mes, area = row
    c.execute(f"UPDATE plan_mantenimiento_items SET estado = {ph} WHERE id = {ph}", (nuevo_estado, int(item_id)))
    _sync_matriz_prev_programados_conn(c, db_type, anio, mes=mes, area=area)
    conn.commit()
    conn.close()
    return True


def reprogramar_plan_item_mes_siguiente(item_id):
    """
    Mueve una tarea preventiva que no pudo ejecutarse al mes siguiente
    (ej. Nov -> Dic, o Dic 2025 -> Ene 2026), conservando su tipo de mantenimiento
    y dejando trazabilidad de que fue reprogramada.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "No se encontró el registro."
    cols = [desc[0] for desc in c.description]
    item = dict(zip(cols, row))

    idx_mes = NOMBRES_MESES.index(item["mes"]) if item["mes"] in NOMBRES_MESES else 0
    if idx_mes == 11:
        mes_dest = "Ene"
        anio_dest = str(int(item["anio"]) + 1)
    else:
        mes_dest = NOMBRES_MESES[idx_mes + 1]
        anio_dest = str(item["anio"])

    conn.close()
    ensure_anio_en_matriz(anio_dest)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    nota_reprog = f"Reprogramado desde {item['mes']} {item['anio']}"
    obs_prev = (item.get("observaciones") or "").strip()
    obs_nueva = f"{nota_reprog} | {obs_prev}" if (obs_prev and nota_reprog not in obs_prev) else nota_reprog

    c.execute(f"""
        UPDATE plan_mantenimiento_items
        SET anio = {ph}, mes = {ph}, origen = 'Reprogramado', estado = 'Pendiente', observaciones = {ph},
            fecha_programada = '', hora_inicio = '', hora_fin = '', es_fin_de_semana = 0,
            estado_agenda = 'Sin agendar', tecnico_slot = '', nota_agenda = ''
        WHERE id = {ph}
    """, (anio_dest, mes_dest, obs_nueva, int(item_id)))

    _sync_matriz_prev_programados_conn(c, db_type, item["anio"], mes=item["mes"], area=item["area"])
    _sync_matriz_prev_programados_conn(c, db_type, anio_dest, mes=mes_dest, area=item["area"])
    conn.commit()
    conn.close()
    return True, f"'{item['equipo']}' ({item['tipo_pm']}) movido a {mes_dest} {anio_dest}."


def vaciar_plan_anio(anio):
    """Elimina toda la programación preventiva del año indicado y pone prev_programados en 0."""
    anio_str = str(anio)
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM plan_mantenimiento_items WHERE anio = {ph}", (anio_str,))
    _sync_matriz_prev_programados_conn(c, db_type, anio_str)
    conn.commit()
    conn.close()


def get_equipos_plan(anio, mes, area):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT equipos_json FROM plan_equipos_seleccionados
        WHERE anio = {ph} AND mes = {ph} AND area = {ph}
    """, (anio, mes, area))
    row = c.fetchone()
    conn.close()
    if row and row[0]:
        return json.loads(row[0])
    return []


def save_equipos_plan(anio, mes, area, lista_equipos):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO plan_equipos_seleccionados (anio, mes, area, equipos_json)
        VALUES ({ph}, {ph}, {ph}, {ph})
        ON CONFLICT(anio, mes, area) DO UPDATE SET equipos_json = excluded.equipos_json
    """, (anio, mes, area, json.dumps(lista_equipos)))
    conn.commit()
    conn.close()
    update_prev_programados(anio, mes, area, len(lista_equipos))


def get_all_users(include_password=False):
    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    c.execute("SELECT username, name, departamento, role, COALESCE(codigo_empleado, ''), password FROM users ORDER BY username ASC")
    rows = c.fetchall()
    conn.close()
    orden_rol = {"superadmin": 0, "admin_interno": 1, "usuario": 2}
    res = []
    for r in rows:
        item = {
            "username": r[0],
            "name": r[1],
            "departamento": r[2],
            "role": _normalizar_role(r[0], r[3]),
            "codigo_empleado": (r[4] or "").strip(),
        }
        if include_password:
            item["password"] = r[5] or ""
        res.append(item)
    res.sort(key=lambda u: (orden_rol.get(u["role"], 2), u["username"].lower()))
    return res


def delete_user(username, requester_role="superadmin"):
    if (username or "").strip().lower() == "admin":
        return False
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT role FROM users WHERE LOWER(username) = LOWER({ph})", (username.strip(),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False
    target_role = _normalizar_role(username, row[0])
    if target_role == "superadmin":
        conn.close()
        return False
    # Un Administrador Interno solo puede eliminar usuarios estándar, nunca a otro administrador
    if requester_role != "superadmin" and target_role == "admin_interno":
        conn.close()
        return False
    c.execute(f"DELETE FROM users WHERE LOWER(username) = LOWER({ph})", (username.strip(),))
    conn.commit()
    conn.close()
    return True


# ==============================================================================
# ADMINISTRACIÓN: RESUMEN Y LIMPIEZA SEGURA DE DATOS OPERATIVOS / PRUEBAS
# ==============================================================================

def get_resumen_datos_operativos():
    """Retorna contadores actuales de registros operativos para el panel de limpieza del Administrador."""
    conn, _ = get_connection()
    c = conn.cursor()

    def _cnt(sql):
        try:
            c.execute(sql)
            row = c.fetchone()
            return int(row[0] or 0) if row else 0
        except Exception:
            return 0

    res = {
        "tickets_abiertos": _cnt("SELECT COUNT(*) FROM tickets WHERE estado = 'Abierto'"),
        "tickets_cerrados": _cnt("SELECT COUNT(*) FROM tickets WHERE estado = 'Cerrado'"),
        "tickets_total": _cnt("SELECT COUNT(*) FROM tickets"),
        "historial_fallas": _cnt("SELECT COUNT(*) FROM historial_fallas"),
        "plan_items_total": _cnt("SELECT COUNT(*) FROM plan_mantenimiento_items"),
        "plan_items_ejecutados": _cnt("SELECT COUNT(*) FROM plan_mantenimiento_items WHERE estado = 'Ejecutado'"),
        "login_history": _cnt("SELECT COUNT(*) FROM login_history"),
        "telemetria_equipos": _cnt("SELECT COUNT(*) FROM telemetria_equipos"),
        "telemetria_balizas": _cnt("SELECT COUNT(DISTINCT LOWER(baliza_id)) FROM telemetria_equipos"),
        "alertas_activas": _cnt("SELECT COUNT(*) FROM alertas_automaticas WHERE estado = 'Activa'"),
        "alertas_atendidas": _cnt("SELECT COUNT(*) FROM alertas_automaticas WHERE estado != 'Activa'"),
        "repuestos_movimientos": _cnt("SELECT COUNT(*) FROM repuestos_movimientos"),
    }
    conn.close()
    return res


def limpiar_datos_operativos(
    limpiar_tickets_y_fallas=True,
    reiniciar_ejecutados_plan=False,
    limpiar_accesos=False,
    limpiar_telemetria_hist=False
):
    """
    Limpia de forma selectiva registros de prueba sin alterar el catálogo maestro
    (áreas, salas, equipos, departamentos, logo), el Plan Anual programado,
    las balizas configuradas, los perfiles de sensores, los usuarios ni las metas MTTR.
    Compatible con SQLite local y PostgreSQL (Supabase).
    """
    conn, db_type = get_connection()
    c = conn.cursor()

    resumen = {
        "db_type": db_type,
        "tickets_eliminados": 0,
        "fallas_eliminadas": 0,
        "plan_reiniciados": 0,
        "accesos_eliminados": 0,
        "telemetria_eliminada": 0,
    }

    if limpiar_tickets_y_fallas:
        c.execute("SELECT COUNT(*) FROM tickets")
        resumen["tickets_eliminados"] = int(c.fetchone()[0] or 0)
        c.execute("SELECT COUNT(*) FROM historial_fallas")
        resumen["fallas_eliminadas"] = int(c.fetchone()[0] or 0)

        c.execute("DELETE FROM tickets")
        c.execute("DELETE FROM historial_fallas")
        c.execute("""
            UPDATE matriz_solicitudes
            SET creadas = 0,
                resueltas = 0,
                prev_realizados = 0,
                corr_realizados = 0
        """)

    if reiniciar_ejecutados_plan:
        c.execute("SELECT COUNT(*) FROM plan_mantenimiento_items WHERE estado = 'Ejecutado'")
        resumen["plan_reiniciados"] = int(c.fetchone()[0] or 0)
        c.execute("UPDATE plan_mantenimiento_items SET estado = 'Pendiente' WHERE estado != 'Pendiente'")

    # Resincronizar Prev. Prog. y Prev. Realizados de todos los años con Plan Anual vigente
    if limpiar_tickets_y_fallas or reiniciar_ejecutados_plan:
        c.execute("SELECT DISTINCT anio FROM plan_mantenimiento_items")
        anios_plan = [r[0] for r in c.fetchall()]
        for anio in anios_plan:
            _sync_matriz_prev_programados_conn(c, db_type, anio)

    if limpiar_accesos:
        c.execute("SELECT COUNT(*) FROM login_history")
        resumen["accesos_eliminados"] = int(c.fetchone()[0] or 0)
        c.execute("DELETE FROM login_history")

    if limpiar_telemetria_hist:
        c.execute("SELECT COUNT(*) FROM telemetria_equipos")
        resumen["telemetria_eliminada"] = int(c.fetchone()[0] or 0)
        c.execute("DELETE FROM telemetria_equipos")

    conn.commit()
    conn.close()
    return resumen

def estimar_excedentes_purga(
    conservar_tel_por_baliza=500,
    conservar_accesos=500,
    conservar_alertas_atendidas=0,
    conservar_movimientos_rep=None,
):
    """
    Calcula cuántos registros antiguos se eliminarían con la purga inteligente
    conservando siempre los N más recientes (sin borrar nada todavía).
    """
    conn, _ = get_connection()
    c = conn.cursor()

    out = {
        "telemetria_excedente": 0,
        "accesos_excedente": 0,
        "alertas_atendidas_excedente": 0,
        "movimientos_excedente": 0,
    }

    try:
        if conservar_tel_por_baliza is not None:
            lim_t = max(1, int(conservar_tel_por_baliza))
            c.execute("SELECT LOWER(baliza_id), COUNT(*) FROM telemetria_equipos GROUP BY LOWER(baliza_id)")
            out["telemetria_excedente"] = sum(max(0, int(cnt or 0) - lim_t) for _, cnt in c.fetchall())
    except Exception:
        pass

    try:
        if conservar_accesos is not None:
            lim_a = max(1, int(conservar_accesos))
            c.execute("SELECT COUNT(*) FROM login_history")
            tot_a = int((c.fetchone() or [0])[0] or 0)
            out["accesos_excedente"] = max(0, tot_a - lim_a)
    except Exception:
        pass

    try:
        if conservar_alertas_atendidas is not None:
            lim_al = max(0, int(conservar_alertas_atendidas))
            c.execute("SELECT COUNT(*) FROM alertas_automaticas WHERE estado != 'Activa'")
            tot_al = int((c.fetchone() or [0])[0] or 0)
            out["alertas_atendidas_excedente"] = max(0, tot_al - lim_al)
    except Exception:
        pass

    try:
        if conservar_movimientos_rep is not None:
            lim_m = max(1, int(conservar_movimientos_rep))
            c.execute("SELECT COUNT(*) FROM repuestos_movimientos")
            tot_m = int((c.fetchone() or [0])[0] or 0)
            out["movimientos_excedente"] = max(0, tot_m - lim_m)
    except Exception:
        pass

    conn.close()
    out["total_excedente"] = (
        out["telemetria_excedente"]
        + out["accesos_excedente"]
        + out["alertas_atendidas_excedente"]
        + out["movimientos_excedente"]
    )
    return out


def purgar_datos_antiguos_inteligente(
    conservar_tel_por_baliza=500,
    conservar_accesos=500,
    limpiar_alertas_atendidas=True,
    conservar_alertas_atendidas=0,
    conservar_movimientos_rep=None,
):
    """
    Purga inteligente de espacio en la nube (PostgreSQL / SQLite):
    Elimina ÚNICAMENTE los registros más antiguos (menor id), conservando siempre
    los datos más recientes y activos para dejar espacio libre a la nueva información.
      - telemetria_equipos: conserva las últimas N lecturas por cada baliza_id.
      - login_history: conserva los últimos N inicios de sesión.
      - alertas_automaticas: limpia únicamente alertas atendidas (nunca alertas Activas).
      - repuestos_movimientos (opcional): conserva los últimos N movimientos.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    res = {
        "db_type": db_type,
        "telemetria_eliminada": 0,
        "accesos_eliminados": 0,
        "alertas_eliminadas": 0,
        "movimientos_eliminados": 0,
    }

    # 1. Telemetría IoT: conservar solo las últimas N lecturas por baliza (borrar las más antiguas)
    if conservar_tel_por_baliza is not None:
        lim_t = max(1, int(conservar_tel_por_baliza))
        if db_type == "postgres":
            c.execute(f"""
                WITH excedente AS (
                    SELECT id FROM (
                        SELECT id,
                               ROW_NUMBER() OVER (PARTITION BY LOWER(baliza_id) ORDER BY id DESC) AS rn
                        FROM telemetria_equipos
                    ) sub
                    WHERE rn > {ph}
                )
                DELETE FROM telemetria_equipos t
                USING excedente e
                WHERE t.id = e.id
            """, (lim_t,))
            res["telemetria_eliminada"] = max(0, c.rowcount or 0)
        else:
            c.execute("SELECT DISTINCT LOWER(baliza_id) FROM telemetria_equipos")
            balizas_ids = [r[0] for r in c.fetchall() if r[0] is not None]
            tot_del_t = 0
            for b_low in balizas_ids:
                c.execute(f"""
                    DELETE FROM telemetria_equipos
                    WHERE id IN (
                        SELECT id FROM telemetria_equipos
                        WHERE LOWER(baliza_id) = {ph}
                        ORDER BY id DESC
                        LIMIT -1 OFFSET {ph}
                    )
                """, (b_low, lim_t))
                tot_del_t += max(0, c.rowcount or 0)
            res["telemetria_eliminada"] = tot_del_t

    # 2. Historial de accesos: conservar los últimos N registros (borrar los más antiguos)
    if conservar_accesos is not None:
        lim_a = max(1, int(conservar_accesos))
        if db_type == "postgres":
            c.execute(f"""
                WITH excedente AS (
                    SELECT id FROM login_history
                    ORDER BY id DESC
                    OFFSET {ph}
                )
                DELETE FROM login_history l
                USING excedente e
                WHERE l.id = e.id
            """, (lim_a,))
            res["accesos_eliminados"] = max(0, c.rowcount or 0)
        else:
            c.execute(f"""
                DELETE FROM login_history
                WHERE id IN (
                    SELECT id FROM login_history
                    ORDER BY id DESC
                    LIMIT -1 OFFSET {ph}
                )
            """, (lim_a,))
            res["accesos_eliminados"] = max(0, c.rowcount or 0)

    # 3. Alertas automáticas atendidas: nunca toca alertas en estado 'Activa'
    if limpiar_alertas_atendidas:
        lim_al = max(0, int(conservar_alertas_atendidas or 0))
        if lim_al == 0:
            c.execute("DELETE FROM alertas_automaticas WHERE estado != 'Activa'")
            res["alertas_eliminadas"] = max(0, c.rowcount or 0)
        elif db_type == "postgres":
            c.execute(f"""
                WITH excedente AS (
                    SELECT id FROM alertas_automaticas
                    WHERE estado != 'Activa'
                    ORDER BY id DESC
                    OFFSET {ph}
                )
                DELETE FROM alertas_automaticas a
                USING excedente e
                WHERE a.id = e.id
            """, (lim_al,))
            res["alertas_eliminadas"] = max(0, c.rowcount or 0)
        else:
            c.execute(f"""
                DELETE FROM alertas_automaticas
                WHERE id IN (
                    SELECT id FROM alertas_automaticas
                    WHERE estado != 'Activa'
                    ORDER BY id DESC
                    LIMIT -1 OFFSET {ph}
                )
            """, (lim_al,))
            res["alertas_eliminadas"] = max(0, c.rowcount or 0)

    # 4. Movimientos de repuestos (opcional): conservar los últimos N registros
    if conservar_movimientos_rep is not None:
        lim_m = max(1, int(conservar_movimientos_rep))
        if db_type == "postgres":
            c.execute(f"""
                WITH excedente AS (
                    SELECT id FROM repuestos_movimientos
                    ORDER BY id DESC
                    OFFSET {ph}
                )
                DELETE FROM repuestos_movimientos rm
                USING excedente e
                WHERE rm.id = e.id
            """, (lim_m,))
            res["movimientos_eliminados"] = max(0, c.rowcount or 0)
        else:
            c.execute(f"""
                DELETE FROM repuestos_movimientos
                WHERE id IN (
                    SELECT id FROM repuestos_movimientos
                    ORDER BY id DESC
                    LIMIT -1 OFFSET {ph}
                )
            """, (lim_m,))
            res["movimientos_eliminados"] = max(0, c.rowcount or 0)

    conn.commit()
    conn.close()
    res["total_eliminado"] = (
        res["telemetria_eliminada"]
        + res["accesos_eliminados"]
        + res["alertas_eliminadas"]
        + res["movimientos_eliminados"]
    )
    return res


# ==============================================================================
# EDICIÓN EN CASCADA DE REGISTROS MAESTROS (EQUIPO, SALA, ÁREA, DEPARTAMENTO)
# ==============================================================================

def _asegurar_fila_matriz_conn(c, db_type, anio, mes, area):
    ph = _ph(db_type)
    if db_type == "postgres":
        c.execute(f"""
            INSERT INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
            VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
            ON CONFLICT (anio, mes, area) DO NOTHING
        """, (anio, mes, area))
    else:
        c.execute(f"""
            INSERT OR IGNORE INTO matriz_solicitudes (anio, mes, area, creadas, resueltas, prev_programados, prev_realizados, corr_realizados)
            VALUES ({ph}, {ph}, {ph}, 0, 0, 0, 0, 0)
        """, (anio, mes, area))


def update_equipo_maestro_cascada(
    old_area, old_nombre, old_codigo, old_sala,
    new_area, new_nombre, new_codigo, new_sala, new_perfil
):
    """
    Edita un equipo del catálogo maestro y propaga los cambios a tickets, historial de fallas,
    plan anual de mantenimiento, balizas IoT y telemetría sin perder historial.
    """
    new_area = (new_area or "").strip()
    new_nombre = (new_nombre or "").strip()
    new_codigo = (new_codigo or "").strip()
    new_sala = (new_sala or "").strip()
    new_perfil = (new_perfil or "motor").strip() or "motor"
    old_sala = (old_sala or "").strip()
    old_codigo = (old_codigo or "").strip()

    if not new_nombre:
        return False, "El nombre del equipo no puede estar vacío."
    if not new_area:
        return False, "Selecciona un área válida."

    cfg = get_config()
    eqs_old = cfg.get("equiposPorArea", {}).get(old_area, [])
    idx_target = None
    for i, e in enumerate(eqs_old):
        if (
            e.get("nombre", "") == old_nombre
            and (e.get("codigo", "") or "") == old_codigo
            and (e.get("sala", "") or "") == old_sala
        ):
            idx_target = i
            break
    if idx_target is None:
        return False, "No se encontró el equipo original en el catálogo."

    # Validar duplicado en el área destino (excluyendo el propio equipo editado)
    eqs_dest = cfg.setdefault("equiposPorArea", {}).setdefault(new_area, [])
    for i, e in enumerate(eqs_dest):
        if new_area == old_area and i == idx_target:
            continue
        if e.get("nombre", "").strip().lower() == new_nombre.lower() and (e.get("sala", "") or "").strip().lower() == new_sala.lower():
            return False, f"Ya existe otro equipo llamado '{new_nombre}' en esa misma área y sala."

    # Detectar si existía otro equipo con el mismo nombre en old_area (para afinar filtro SQL)
    mismo_nombre_en_area = sum(
        1 for e in eqs_old if e.get("nombre", "").strip().lower() == old_nombre.strip().lower()
    ) > 1

    # Actualizar catálogo maestro (conservando posición si permanece en la misma área)
    nuevo_obj = {
        "nombre": new_nombre,
        "codigo": new_codigo,
        "sala": new_sala,
        "perfil": new_perfil,
    }
    if new_area == old_area:
        eqs_old[idx_target] = nuevo_obj
    else:
        eqs_old.pop(idx_target)
        eqs_dest.append(nuevo_obj)
        if new_sala and new_sala not in cfg.setdefault("salasPorArea", {}).setdefault(new_area, []):
            cfg["salasPorArea"][new_area].append(new_sala)

    save_config(cfg)

    # Propagar cambios en cascada en todas las tablas operativas
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    where_base = f"area = {ph} AND LOWER(equipo) = LOWER({ph})"
    params_base = [old_area, old_nombre]
    if mismo_nombre_en_area and old_sala:
        where_base += f" AND sala = {ph}"
        params_base.append(old_sala)

    # Si el equipo cambió de área, ajustar contadores de matriz_solicitudes de tickets movidos
    if new_area != old_area:
        c.execute(f"SELECT anio, mes, estado, tipo_tarea FROM tickets WHERE {where_base}", tuple(params_base))
        moved_tkts = c.fetchall()
        delta_map = {}
        for t_anio, t_mes, t_est, t_tipo in moved_tkts:
            k = (t_anio, t_mes)
            d = delta_map.setdefault(k, [0, 0, 0])  # creadas, resueltas, corr_realizados
            d[0] += 1
            if t_est == "Cerrado":
                d[1] += 1
                if t_tipo == "Correctivo":
                    d[2] += 1
        for (t_anio, t_mes), (dc, dr, dcorr) in delta_map.items():
            _asegurar_fila_matriz_conn(c, db_type, t_anio, t_mes, new_area)
            c.execute(f"""
                UPDATE matriz_solicitudes
                SET creadas = CASE WHEN creadas >= {ph} THEN creadas - {ph} ELSE 0 END,
                    resueltas = CASE WHEN resueltas >= {ph} THEN resueltas - {ph} ELSE 0 END,
                    corr_realizados = CASE WHEN corr_realizados >= {ph} THEN corr_realizados - {ph} ELSE 0 END
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
            """, (dc, dc, dr, dr, dcorr, dcorr, t_anio, t_mes, old_area))
            c.execute(f"""
                UPDATE matriz_solicitudes
                SET creadas = creadas + {ph},
                    resueltas = resueltas + {ph},
                    corr_realizados = corr_realizados + {ph}
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
            """, (dc, dr, dcorr, t_anio, t_mes, new_area))

    def _run_upd(table, include_perfil=False, update_empty_sala=False):
        set_parts = [f"area = {ph}", f"equipo = {ph}", f"codigo_equipo = {ph}"]
        vals = [new_area, new_nombre, new_codigo]
        if new_sala != old_sala and (new_sala != "" or update_empty_sala):
            set_parts.append(f"sala = {ph}")
            vals.append(new_sala)
        if include_perfil:
            set_parts.append(f"perfil_equipo = {ph}")
            vals.append(new_perfil)
        c.execute(f"UPDATE {table} SET {', '.join(set_parts)} WHERE {where_base}", tuple(vals + params_base))
        return max(0, c.rowcount or 0)

    n_tkts = _run_upd("tickets", include_perfil=False, update_empty_sala=False)
    n_fallas = _run_upd("historial_fallas", include_perfil=False, update_empty_sala=False)
    n_plan = _run_upd("plan_mantenimiento_items", include_perfil=False, update_empty_sala=True)
    n_blz = _run_upd("balizas_config", include_perfil=True, update_empty_sala=True)
    _run_upd("telemetria_equipos", include_perfil=True, update_empty_sala=True)

    # Sincronizar plantillas de checklist específicas vinculadas a este equipo
    try:
        if old_codigo:
            c.execute(f"""
                UPDATE checklist_plantillas
                SET area_asignada = {ph}, equipo_asignado = {ph}, codigo_equipo_asignado = {ph}, clave_perfil = {ph}
                WHERE LOWER(codigo_equipo_asignado) = LOWER({ph})
                   OR (area_asignada = {ph} AND equipo_asignado = {ph})
            """, (new_area, new_nombre, new_codigo, new_perfil, old_codigo, old_area, old_nombre))
        else:
            c.execute(f"""
                UPDATE checklist_plantillas
                SET area_asignada = {ph}, equipo_asignado = {ph}, codigo_equipo_asignado = {ph}, clave_perfil = {ph}
                WHERE area_asignada = {ph} AND equipo_asignado = {ph}
            """, (new_area, new_nombre, new_codigo, new_perfil, old_area, old_nombre))
    except Exception:
        if db_type == "postgres":
            conn.rollback()

    # Resincronizar matriz y listas de plan para todos los años con programación
    c.execute("SELECT DISTINCT anio FROM plan_mantenimiento_items")
    anios_sync = [r[0] for r in c.fetchall()]
    for a_s in anios_sync:
        _sync_matriz_prev_programados_conn(c, db_type, a_s, area=old_area)
        if new_area != old_area:
            _sync_matriz_prev_programados_conn(c, db_type, a_s, area=new_area)

    conn.commit()
    conn.close()

    detalles = []
    if n_tkts:
        detalles.append(f"{n_tkts} ticket(s)")
    if n_fallas:
        detalles.append(f"{n_fallas} avería(s)")
    if n_plan:
        detalles.append(f"{n_plan} tarea(s) del plan")
    if n_blz:
        detalles.append(f"{n_blz} baliza(s)")
    sufijo = f" (historial sincronizado: {', '.join(detalles)})" if detalles else ""
    return True, f"Equipo '{new_nombre}' actualizado correctamente{sufijo}."


def rename_sala_cascada(area, old_sala, new_sala):
    """Renombra una sala dentro de un área y actualiza todos los equipos e historiales asociados."""
    area = (area or "").strip()
    old_sala = (old_sala or "").strip()
    new_sala = (new_sala or "").strip()

    if not new_sala:
        return False, "El nombre de la sala no puede estar vacío."
    if new_sala == old_sala:
        return True, "No se realizaron cambios en la sala."

    cfg = get_config()
    salas = cfg.get("salasPorArea", {}).get(area, [])
    if old_sala not in salas:
        return False, "No se encontró la sala original en esta área."

    if any(s.strip().lower() == new_sala.lower() and s != old_sala for s in salas):
        return False, f"Ya existe una sala llamada '{new_sala}' en el área '{area}'."

    # Reemplazar en su misma posición
    cfg["salasPorArea"][area] = [new_sala if s == old_sala else s for s in salas]

    # Actualizar la sala en todos los equipos de esa área dentro del catálogo
    n_eqs_cfg = 0
    for eq in cfg.get("equiposPorArea", {}).get(area, []):
        if (eq.get("sala") or "").strip() == old_sala:
            eq["sala"] = new_sala
            n_eqs_cfg += 1
    save_config(cfg)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    tot_bd = 0
    for tbl in ("tickets", "historial_fallas", "plan_mantenimiento_items", "balizas_config", "telemetria_equipos"):
        c.execute(
            f"UPDATE {tbl} SET sala = {ph} WHERE area = {ph} AND sala = {ph}",
            (new_sala, area, old_sala)
        )
        if tbl != "telemetria_equipos":
            tot_bd += max(0, c.rowcount or 0)

    conn.commit()
    conn.close()

    det = []
    if n_eqs_cfg:
        det.append(f"{n_eqs_cfg} equipo(s) en catálogo")
    if tot_bd:
        det.append(f"{tot_bd} registro(s) históricos")
    suf = f" ({', '.join(det)} actualizados)" if det else ""
    return True, f"Sala renombrada de '{old_sala}' a '{new_sala}'{suf}."


def rename_area_cascada(old_area, new_area):
    """Renombra un área del catálogo maestro y propaga el cambio a todas las tablas operativas y KPIs."""
    old_area = (old_area or "").strip()
    new_area = (new_area or "").strip()

    if not new_area:
        return False, "El nombre del área no puede estar vacío."
    if new_area == old_area:
        return True, "No se realizaron cambios en el área."

    cfg = get_config()
    eq_map = cfg.get("equiposPorArea", {})
    salas_map = cfg.get("salasPorArea", {})
    if old_area not in eq_map:
        return False, "No se encontró el área original en el catálogo."

    if any(a.strip().lower() == new_area.lower() and a != old_area for a in eq_map.keys()):
        return False, f"Ya existe un área llamada '{new_area}'."

    # Reconstruir diccionarios conservando el orden exacto de áreas
    new_eq_map = {}
    for k, v in eq_map.items():
        new_eq_map[new_area if k == old_area else k] = v
    new_salas_map = {}
    for k, v in salas_map.items():
        new_salas_map[new_area if k == old_area else k] = v
    if new_area not in new_salas_map:
        new_salas_map[new_area] = []

    cfg["equiposPorArea"] = new_eq_map
    cfg["salasPorArea"] = new_salas_map
    save_config(cfg)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    # 1. matriz_solicitudes (manejar posibles filas huérfanas con new_area)
    c.execute(f"""
        SELECT anio, mes, creadas, resueltas, prev_programados, prev_realizados, corr_realizados
        FROM matriz_solicitudes WHERE area = {ph}
    """, (old_area,))
    old_mat_rows = c.fetchall()
    for anio, mes, cre, res, pp, pr, cr in old_mat_rows:
        c.execute(
            f"SELECT COUNT(*) FROM matriz_solicitudes WHERE anio = {ph} AND mes = {ph} AND area = {ph}",
            (anio, mes, new_area)
        )
        if c.fetchone()[0] > 0:
            c.execute(f"""
                UPDATE matriz_solicitudes
                SET creadas = creadas + {ph},
                    resueltas = resueltas + {ph},
                    prev_programados = prev_programados + {ph},
                    prev_realizados = prev_realizados + {ph},
                    corr_realizados = corr_realizados + {ph}
                WHERE anio = {ph} AND mes = {ph} AND area = {ph}
            """, (cre, res, pp, pr, cr, anio, mes, new_area))
            c.execute(
                f"DELETE FROM matriz_solicitudes WHERE anio = {ph} AND mes = {ph} AND area = {ph}",
                (anio, mes, old_area)
            )
        else:
            c.execute(
                f"UPDATE matriz_solicitudes SET area = {ph} WHERE anio = {ph} AND mes = {ph} AND area = {ph}",
                (new_area, anio, mes, old_area)
            )

    # 2. plan_equipos_seleccionados (PK: anio, mes, area)
    c.execute(f"SELECT anio, mes, equipos_json FROM plan_equipos_seleccionados WHERE area = {ph}", (old_area,))
    for anio, mes, eq_j in c.fetchall():
        c.execute(
            f"DELETE FROM plan_equipos_seleccionados WHERE anio = {ph} AND mes = {ph} AND area = {ph}",
            (anio, mes, new_area)
        )
        c.execute(
            f"UPDATE plan_equipos_seleccionados SET area = {ph} WHERE anio = {ph} AND mes = {ph} AND area = {ph}",
            (new_area, anio, mes, old_area)
        )

    # 3. parametros (Meta MTTR por área)
    c.execute(f"SELECT meta_mttr FROM parametros WHERE scope = {ph}", (old_area,))
    row_meta = c.fetchone()
    if row_meta is not None:
        c.execute(f"DELETE FROM parametros WHERE scope = {ph}", (new_area,))
        c.execute(f"UPDATE parametros SET scope = {ph} WHERE scope = {ph}", (new_area, old_area))

    # 4. Resto de tablas operativas
    conteos = {}
    for tbl in ("tickets", "historial_fallas", "plan_mantenimiento_items", "balizas_config", "telemetria_equipos"):
        c.execute(f"UPDATE {tbl} SET area = {ph} WHERE area = {ph}", (new_area, old_area))
        conteos[tbl] = max(0, c.rowcount or 0)
    try:
        c.execute(f"UPDATE checklist_plantillas SET area_asignada = {ph} WHERE area_asignada = {ph}", (new_area, old_area))
    except Exception:
        if db_type == "postgres":
            conn.rollback()

    # Resincronizar plan anual
    c.execute("SELECT DISTINCT anio FROM plan_mantenimiento_items")
    for (a_sync,) in c.fetchall():
        _sync_matriz_prev_programados_conn(c, db_type, a_sync, area=new_area)

    conn.commit()
    conn.close()

    det = []
    if conteos.get("tickets"):
        det.append(f"{conteos['tickets']} ticket(s)")
    if conteos.get("historial_fallas"):
        det.append(f"{conteos['historial_fallas']} avería(s)")
    if conteos.get("plan_mantenimiento_items"):
        det.append(f"{conteos['plan_mantenimiento_items']} tarea(s) del plan")
    if conteos.get("balizas_config"):
        det.append(f"{conteos['balizas_config']} baliza(s)")
    suf = f" (historial sincronizado: {', '.join(det)})" if det else ""
    return True, f"Área renombrada de '{old_area}' a '{new_area}'{suf}."


def rename_departamento_cascada(old_dept, new_dept):
    """Renombra un departamento del catálogo maestro y actualiza usuarios, historial de accesos y tickets."""
    old_dept = (old_dept or "").strip()
    new_dept = (new_dept or "").strip()

    if not new_dept:
        return False, "El nombre del departamento no puede estar vacío."
    if new_dept == old_dept:
        return True, "No se realizaron cambios en el departamento."

    cfg = get_config()
    deptos = cfg.get("departamentos", [])
    if old_dept not in deptos:
        return False, "No se encontró el departamento original."

    if any(d.strip().lower() == new_dept.lower() and d != old_dept for d in deptos):
        return False, f"Ya existe un departamento llamado '{new_dept}'."

    cfg["departamentos"] = [new_dept if d == old_dept else d for d in deptos]
    voz_raw = cfg.get("alertas_voz_cfg")
    if isinstance(voz_raw, dict):
        for k_dl in ("departamentos_tickets", "departamentos_criticos"):
            if isinstance(voz_raw.get(k_dl), list):
                voz_raw[k_dl] = [
                    new_dept if str(d).strip().lower() == old_dept.lower() else d
                    for d in voz_raw[k_dl]
                ]
        temas_map = voz_raw.get("ntfy_temas_por_depto")
        if isinstance(temas_map, dict):
            new_tmap = {}
            for dk, dv in temas_map.items():
                if str(dk).strip().lower() == old_dept.lower():
                    new_tmap[new_dept] = dv
                else:
                    new_tmap[dk] = dv
            voz_raw["ntfy_temas_por_depto"] = new_tmap
        cfg["alertas_voz_cfg"] = voz_raw
    save_config(cfg)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    c.execute(f"UPDATE users SET departamento = {ph} WHERE departamento = {ph}", (new_dept, old_dept))
    n_users = max(0, c.rowcount or 0)
    c.execute(f"UPDATE login_history SET departamento = {ph} WHERE departamento = {ph}", (new_dept, old_dept))
    c.execute(f"UPDATE tickets SET origen = {ph} WHERE origen = {ph}", (new_dept, old_dept))
    n_tkts = max(0, c.rowcount or 0)

    conn.commit()
    conn.close()

    det = []
    if n_users:
        det.append(f"{n_users} usuario(s)")
    if n_tkts:
        det.append(f"{n_tkts} ticket(s)")
    suf = f" (sincronizado en {', '.join(det)})" if det else ""
    return True, f"Departamento renombrado de '{old_dept}' a '{new_dept}'{suf}."


# ==============================================================================
# AUTOPROGRAMACIÓN INTELIGENTE DE MANTENIMIENTO (CRUCE PRODUCCIÓN × MANTENIMIENTO)
# Soporta Formato 1 (Lista de Corridas con Fechas) y Formato 2 (Tabla Matriz Días 1–31)
# Capacidad por defecto: 5 técnicos simultáneos | L–V 08:00–17:00 + Sáb/Dom 08:00–17:00
# ==============================================================================

DEFAULT_TECNICOS_SIMULTANEOS = 5

DEFAULT_DURACION_PM = {
    "W": 1.0,  # Semanal
    "M": 2.0,  # Mensual
    "B": 3.0,  # Bimensual
    "T": 4.0,  # Trimestral
    "S": 6.0,  # Semestral
    "A": 8.0,  # Anual
    "P": 2.0,  # Preventivo genérico
}

DIAS_SEMANA_ES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
DIAS_SEMANA_LARGO_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def mes_a_numero(mes_str):
    if mes_str in NOMBRES_MESES:
        return NOMBRES_MESES.index(mes_str) + 1
    det = _detectar_mes_header(mes_str)
    if det in NOMBRES_MESES:
        return NOMBRES_MESES.index(det) + 1
    return 1


def formatear_fecha_corta_es(fecha_iso):
    """Convierte '2026-11-11' en 'Mié 11 Nov'."""
    if not fecha_iso:
        return ""
    try:
        dt = datetime.strptime(str(fecha_iso).strip()[:10], "%Y-%m-%d")
        return f"{DIAS_SEMANA_ES[dt.weekday()]} {dt.day:02d} {NOMBRES_MESES[dt.month - 1]}"
    except Exception:
        return str(fecha_iso)


def _hora_str_a_float(h_val, default_val=None):
    """Convierte '08:00', '8:30 AM', '1:30 PM', '17:00', datetime.time o número Excel a horas decimales (0.0–24.0)."""
    if h_val is None or h_val == "":
        return default_val
    if isinstance(h_val, datetime):
        return round(h_val.hour + h_val.minute / 60.0, 2)
    if isinstance(h_val, time):
        return round(h_val.hour + h_val.minute / 60.0, 2)
    if isinstance(h_val, (int, float)):
        v = float(h_val)
        if 0.0 <= v < 1.0:
            return round(v * 24.0, 2)
        if 0.0 <= v <= 24.0:
            return round(v, 2)
        return default_val

    s = str(h_val).strip().upper()
    if not s or s in ("NAN", "NONE", "-"):
        return default_val

    m_ampm = re.match(r"^(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*(AM|PM)$", s)
    if m_ampm:
        hh = int(m_ampm.group(1))
        mm = int(m_ampm.group(2) or 0)
        per = m_ampm.group(3)
        if per == "PM" and hh != 12:
            hh += 12
        elif per == "AM" and hh == 12:
            hh = 0
        return round(hh + mm / 60.0, 2)

    m_24 = re.match(r"^(\d{1,2})(?::(\d{2}))?(?::\d{2})?$", s)
    if m_24:
        hh = int(m_24.group(1))
        mm = int(m_24.group(2) or 0)
        if 0 <= hh <= 24 and 0 <= mm < 60:
            return round(hh + mm / 60.0, 2)
    return default_val


def _float_a_hora_str(h_float):
    """Convierte 8.5 -> '08:30', 17.0 -> '17:00'."""
    h_clamped = max(0.0, min(24.0, float(h_float)))
    hh = int(h_clamped)
    mm = int(round((h_clamped - hh) * 60))
    if mm == 60:
        hh += 1
        mm = 0
    return f"{hh:02d}:{mm:02d}"


def _parse_fecha_celda(val, anio_ref=None, mes_ref_num=None):
    """Interpreta fechas de Excel o texto ('02/11/2026', '2026-11-02', '02-11-26', '11 Nov', etc.) -> date o None."""
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val

    s = str(val).strip()
    if not s or s.lower() in ("nan", "none", "-"):
        return None
    # Quitar parte de hora si viene pegada '2026-11-02 08:00:00'
    s_date = s.split(" ")[0].strip()

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s_date, fmt).date()
        except Exception:
            continue

    # Formato corto tipo '02/11' usando anio_ref
    m_dm = re.match(r"^(\d{1,2})[/-](\d{1,2})$", s_date)
    if m_dm and anio_ref:
        try:
            return date(int(anio_ref), int(m_dm.group(2)), int(m_dm.group(1)))
        except Exception:
            pass
    return None


def _parse_celda_bloqueo_matriz(raw_val):
    """
    Interpreta el valor de una celda en el Formato 2 (Tabla Matriz Días 1–31).
    Retorna lista de tuplas (hora_ini_str, hora_fin_str, etiqueta_actividad) o [] si el día está libre.
    """
    if raw_val is None:
        return []
    txt_raw = " ".join(str(raw_val).strip().split())
    norm = _norm_txt_plan(txt_raw)
    if not norm or norm in ("nan", "none", "-", "--", "0", "libre", "disponible", "no", "sin actividad", "vacío", "vacio"):
        return []

    # Rango horario explícito ej. '08:00-12:00', '8-14', '09:00 a 15:00'
    m_rng = re.search(r"(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\s*(?:-|–|a|al|hasta)\s*(\d{1,2}(?::\d{2})?\s*(?:am|pm)?)", txt_raw, re.I)
    if m_rng:
        h1 = _hora_str_a_float(m_rng.group(1))
        h2 = _hora_str_a_float(m_rng.group(2))
        if h1 is not None and h2 is not None and h2 > h1:
            return [(_float_a_hora_str(h1), _float_a_hora_str(h2), txt_raw)]

    # Medio turno mañana (AM)
    if norm in ("am", "manana", "turno am", "t1 am", "medio dia am"):
        return [("08:00", "12:00", f"Producción ({txt_raw})")]

    # Medio turno tarde (PM)
    if norm in ("pm", "tarde", "turno pm", "t2 pm", "medio dia pm"):
        return [("13:00", "17:00", f"Producción ({txt_raw})")]

    # Cualquier otra marca (X, L-104, Lote, T1, Limpieza, Ocupado, etc.) bloquea jornada completa 08:00–17:00
    etiqueta = "Producción programada" if norm in ("x", "si", "1", "ocupado") else txt_raw
    return [("08:00", "17:00", etiqueta)]


def _detectar_dia_header_matriz(cell_val, anio_ref, mes_num):
    """Detecta si un encabezado de columna corresponde a un día del mes (1..31)."""
    if cell_val is None or cell_val == "":
        return None
    if isinstance(cell_val, datetime):
        if cell_val.month == mes_num and cell_val.year == int(anio_ref):
            return cell_val.day
        return cell_val.day if 1 <= cell_val.day <= 31 else None
    if isinstance(cell_val, date):
        if cell_val.month == mes_num and cell_val.year == int(anio_ref):
            return cell_val.day
        return cell_val.day if 1 <= cell_val.day <= 31 else None
    if isinstance(cell_val, (int, float)):
        iv = int(cell_val)
        if float(cell_val) == float(iv) and 1 <= iv <= 31:
            return iv
        return None

    s = str(cell_val).strip()
    # Ej: '1', '01', '7 (Sáb)', 'Dia 12', '15-Nov', 'Lun 02'
    m1 = re.match(r"^(?:d[ií]a\s*)?0?([1-9]|[12]\d|3[01])(?:\s*[\(\-/\s].*)?$", s, re.I)
    if m1:
        return int(m1.group(1))
    m2 = re.match(r"^(?:lun|mar|mi[eé]|jue|vie|s[aá]b|dom)[a-z\.]*\s+0?([1-9]|[12]\d|3[01])$", s, re.I)
    if m2:
        return int(m2.group(1))
    return None


def parse_programa_produccion_archivo(file_bytes, filename, anio_ref, mes_ref):
    """
    Lee el archivo de actividades de Producción (.xlsx/.xlsm/.csv) detectando automáticamente:
      - Formato 1: Lista de Corridas con Fechas (Fecha Inicio, Fecha Fin, Hora Inicio, Hora Fin, Área, Sala, Código, Equipo, Actividad/Lote)
      - Formato 2: Tabla Matriz Días 1–31 (Código, Equipo/Sala, Área, columnas 1..31 con X, Lote, AM, PM o rango horario)
    """
    ext = os.path.splitext(filename or "")[1].lower()
    rows_matrix = []

    if ext in (".xlsx", ".xlsm"):
        import io
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
        ws = wb.active
        merged_value_map = {}
        for rng in ws.merged_cells.ranges:
            top_val = ws.cell(rng.min_row, rng.min_col).value
            for rr in range(rng.min_row, rng.max_row + 1):
                for cc in range(rng.min_col, rng.max_col + 1):
                    if rr != rng.min_row or cc != rng.min_col:
                        merged_value_map[(rr - 1, cc - 1)] = (rng.min_row - 1, rng.min_col - 1, top_val)

        max_r = ws.max_row or 0
        max_c = ws.max_column or 0
        for r_i in range(max_r):
            row_vals = []
            for c_i in range(max_c):
                val = ws.cell(r_i + 1, c_i + 1).value
                if val is None and (r_i, c_i) in merged_value_map:
                    src_r, src_c, src_val = merged_value_map[(r_i, c_i)]
                    if src_c == c_i and src_r != r_i:
                        val = src_val
                row_vals.append(val)
            rows_matrix.append(row_vals)
    elif ext == ".csv":
        import csv
        import io
        text_decoded = None
        for enc in ("utf-8-sig", "utf-8", "latin-1", "cp1252"):
            try:
                text_decoded = file_bytes.decode(enc)
                break
            except Exception:
                continue
        if text_decoded is None:
            return {"ok": False, "error": "No se pudo decodificar el archivo CSV."}
        sample = text_decoded[:2048]
        delim = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.reader(io.StringIO(text_decoded), delimiter=delim)
        rows_matrix = [list(r) for r in reader]
    else:
        return {"ok": False, "error": "Formato no soportado. Adjunta un archivo Excel (.xlsx) o CSV (.csv)."}

    if not rows_matrix:
        return {"ok": False, "error": "El archivo de Producción está vacío."}

    anio_int = int(str(anio_ref).strip())
    mes_num = mes_a_numero(mes_ref)
    ultimo_dia_mes = calendar.monthrange(anio_int, mes_num)[1]
    fecha_mes_ini = date(anio_int, mes_num, 1)
    fecha_mes_fin = date(anio_int, mes_num, ultimo_dia_mes)

    # --- DETECCIÓN AUTOMÁTICA DE FORMATO ---
    # 1) Buscar encabezado de Matriz Días 1–31 (>= 5 columnas de días numéricos distintos)
    matriz_hdr_idx = None
    best_days_map = {}
    for r_i, row in enumerate(rows_matrix[:25]):
        d_map = {}
        for c_i, val in enumerate(row):
            d_num = _detectar_dia_header_matriz(val, anio_int, mes_num)
            if d_num is not None and d_num not in d_map.values():
                d_map[c_i] = d_num
        if len(d_map) >= 5 and len(d_map) > len(best_days_map):
            best_days_map = d_map
            matriz_hdr_idx = r_i

    # 2) Buscar encabezado de Lista de Corridas con Fechas
    lista_hdr_idx = None
    lista_col_map = {}
    aliases_lista = {
        "fecha_ini": ("fecha inicio", "fecha_inicio", "f. inicio", "fecha", "inicio", "fecha corrida", "date", "start date"),
        "fecha_fin": ("fecha fin", "fecha_fin", "f. fin", "fin", "fecha termino", "end date"),
        "hora_ini": ("hora inicio", "hora_inicio", "h. inicio", "desde", "start time"),
        "hora_fin": ("hora fin", "hora_fin", "h. fin", "hasta", "end time"),
        "area": ("area", "sector", "zona", "departamento", "linea"),
        "sala": ("sala", "ubicacion", "sala / ubicacion", "cuarto", "localizacion"),
        "codigo": ("codigo", "cod", "cod.", "codigo equipo", "cod. equipo", "tag", "id equipo"),
        "equipo": ("equipo", "equipo / sala", "descripcion", "maquina", "activo", "equipo / maquina"),
        "actividad": ("actividad / lote", "actividad", "lote", "lote / actividad", "orden", "producto", "observaciones", "detalle"),
    }
    for r_i, row in enumerate(rows_matrix[:25]):
        cmap = {k: None for k in aliases_lista}
        for c_i, val in enumerate(row):
            nv = _norm_txt_plan(val)
            if not nv:
                continue
            for field, keys in aliases_lista.items():
                if cmap[field] is not None:
                    continue
                if nv in keys or any(nv.startswith(k + " ") for k in keys):
                    cmap[field] = c_i
        if cmap["fecha_ini"] is not None and (cmap["equipo"] is not None or cmap["codigo"] is not None or cmap["sala"] is not None or cmap["area"] is not None):
            lista_hdr_idx = r_i
            lista_col_map = cmap
            break

    bloqueos = []
    filas_fuera_mes = 0

    # --- PROCESAR FORMATO 1: LISTA DE CORRIDAS CON FECHAS ---
    if lista_hdr_idx is not None and (matriz_hdr_idx is None or len(best_days_map) < 7):
        formato = "Lista de Corridas con Fechas"
        for r_i in range(lista_hdr_idx + 1, len(rows_matrix)):
            row = rows_matrix[r_i]
            if not row or all(v is None or str(v).strip() == "" for v in row):
                continue

            def _get_l(field):
                idx = lista_col_map.get(field)
                if idx is None or idx >= len(row) or row[idx] is None:
                    return ""
                return " ".join(str(row[idx]).strip().split())

            def _get_raw(field):
                idx = lista_col_map.get(field)
                if idx is None or idx >= len(row):
                    return None
                return row[idx]

            f_ini = _parse_fecha_celda(_get_raw("fecha_ini"), anio_int, mes_num)
            if f_ini is None:
                continue
            f_fin = _parse_fecha_celda(_get_raw("fecha_fin"), anio_int, mes_num) or f_ini
            if f_fin < f_ini:
                f_fin = f_ini

            # Comprobar solapamiento con el mes objetivo
            if f_fin < fecha_mes_ini or f_ini > fecha_mes_fin:
                filas_fuera_mes += 1
                continue

            h_ini_raw = _get_raw("hora_ini")
            h_fin_raw = _get_raw("hora_fin")
            h_ini_txt = _norm_txt_plan(h_ini_raw)
            if h_ini_txt in ("am", "manana"):
                h1_f, h2_f = 8.0, 12.0
            elif h_ini_txt in ("pm", "tarde"):
                h1_f, h2_f = 13.0, 17.0
            else:
                h1_f = _hora_str_a_float(h_ini_raw, 8.0)
                h2_f = _hora_str_a_float(h_fin_raw, 17.0)
                if h2_f <= h1_f:
                    h1_f, h2_f = 8.0, 17.0

            h1_s = _float_a_hora_str(h1_f)
            h2_s = _float_a_hora_str(h2_f)

            area_v = _get_l("area")
            sala_v = _get_l("sala")
            cod_v = _get_l("codigo")
            eq_v = _get_l("equipo")
            act_v = _get_l("actividad") or "Producción programada"

            if not (eq_v or cod_v or sala_v or area_v):
                continue

            cur_d = max(f_ini, fecha_mes_ini)
            end_d = min(f_fin, fecha_mes_fin)
            while cur_d <= end_d:
                bloqueos.append({
                    "fecha": cur_d.strftime("%Y-%m-%d"),
                    "hora_inicio": h1_s,
                    "hora_fin": h2_s,
                    "area": area_v,
                    "sala": sala_v,
                    "codigo_equipo": cod_v,
                    "equipo": eq_v,
                    "actividad": act_v,
                    "origen_formato": formato,
                })
                cur_d += timedelta(days=1)

    # --- PROCESAR FORMATO 2: TABLA MATRIZ DÍAS 1–31 ---
    elif matriz_hdr_idx is not None:
        formato = "Tabla Matriz Días 1–31"
        header_row = rows_matrix[matriz_hdr_idx]
        day_col_set = set(best_days_map.keys())
        cmap_m = {"codigo": None, "equipo": None, "sala": None, "area": None}
        aliases_m = {
            "codigo": ("codigo", "cod", "cod.", "codigo equipo", "tag"),
            "equipo": ("equipo / sala", "equipo", "descripcion", "activo", "maquina", "equipo / maquina"),
            "sala": ("sala", "ubicacion", "sala / ubicacion", "cuarto"),
            "area": ("area", "sector", "zona", "departamento", "linea"),
        }
        for c_i, val in enumerate(header_row):
            if c_i in day_col_set:
                continue
            nv = _norm_txt_plan(val)
            if not nv:
                continue
            for field, keys in aliases_m.items():
                if cmap_m[field] is not None:
                    continue
                if nv in keys or any(nv.startswith(k + " ") for k in keys):
                    cmap_m[field] = c_i

        if cmap_m["equipo"] is None and cmap_m["codigo"] is None and cmap_m["sala"] is None:
            return {
                "ok": False,
                "error": "Se detectaron columnas de días (1–31), pero falta la columna de 'Equipo', 'Código' o 'Sala'."
            }

        for r_i in range(matriz_hdr_idx + 1, len(rows_matrix)):
            row = rows_matrix[r_i]
            if not row or all(v is None or str(v).strip() == "" for v in row):
                continue

            def _get_m(field):
                idx = cmap_m.get(field)
                if idx is None or idx >= len(row) or row[idx] is None:
                    return ""
                return " ".join(str(row[idx]).strip().split())

            cod_v = _get_m("codigo")
            eq_v = _get_m("equipo")
            sala_v = _get_m("sala")
            area_v = _get_m("area")

            n_cod = _norm_txt_plan(cod_v)
            n_eq = _norm_txt_plan(eq_v)
            if n_cod in ("leyenda", "codigo", "notas") or n_eq in ("leyenda", "equipo", "descripcion"):
                continue
            if not (cod_v or eq_v or sala_v or area_v):
                continue

            for c_i, d_num in best_days_map.items():
                if d_num > ultimo_dia_mes or c_i >= len(row):
                    continue
                bloques_dia = _parse_celda_bloqueo_matriz(row[c_i])
                if not bloques_dia:
                    continue
                f_iso = date(anio_int, mes_num, d_num).strftime("%Y-%m-%d")
                for h1_s, h2_s, act_lbl in bloques_dia:
                    bloqueos.append({
                        "fecha": f_iso,
                        "hora_inicio": h1_s,
                        "hora_fin": h2_s,
                        "area": area_v,
                        "sala": sala_v,
                        "codigo_equipo": cod_v,
                        "equipo": eq_v,
                        "actividad": act_lbl,
                        "origen_formato": formato,
                    })
    else:
        return {
            "ok": False,
            "error": (
                "No se reconoció el formato del archivo de Producción. Asegúrate de usar el "
                "Formato 1 (Lista de Corridas con 'Fecha Inicio' y 'Equipo') o el "
                "Formato 2 (Tabla Matriz con columnas de días 1 al 31). Pulsa '📖 Ver Ejemplos de Formatos' para consultar las plantillas."
            )
        }

    eqs_prod = {
        (b.get("codigo_equipo", "").lower(), b.get("equipo", "").lower(), b.get("sala", "").lower())
        for b in bloqueos
    }
    dias_act = {b["fecha"] for b in bloqueos}

    return {
        "ok": True,
        "formato_detectado": formato,
        "bloqueos": bloqueos,
        "equipos_en_prod": len(eqs_prod),
        "dias_con_actividad": len(dias_act),
        "filas_fuera_de_mes": filas_fuera_mes,
    }


def get_produccion_bloqueos(anio, mes):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT id, anio, mes, fecha, hora_inicio, hora_fin, area, sala, codigo_equipo, equipo, actividad, origen_formato
        FROM produccion_bloqueos
        WHERE anio = {ph} AND mes = {ph}
        ORDER BY fecha ASC, hora_inicio ASC, id ASC
    """, (str(anio), mes))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_produccion_bloqueos_anio(anio):
    """Retorna todos los bloqueos de Producción registrados en un año completo."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        SELECT id, anio, mes, fecha, hora_inicio, hora_fin, area, sala, codigo_equipo, equipo, actividad, origen_formato
        FROM produccion_bloqueos
        WHERE anio = {ph}
        ORDER BY fecha ASC, hora_inicio ASC, id ASC
    """, (str(anio),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def _bloqueo_aplica_a_equipo(bloq, item, bloquear_por_sala=False):
    """Determina si una ventana ocupada de Producción bloquea al equipo indicado del Plan."""
    b_cod = (bloq.get("codigo_equipo") or "").strip().lower()
    i_cod = (item.get("codigo_equipo") or "").strip().lower()
    if b_cod and i_cod and b_cod == i_cod:
        return True

    b_eq = _norm_txt_plan(bloq.get("equipo", ""))
    i_eq = _norm_txt_plan(item.get("equipo", ""))
    if b_eq and i_eq and b_eq == i_eq:
        return True

    b_sala = _norm_txt_plan(bloq.get("sala", ""))
    i_sala = _norm_txt_plan(item.get("sala", ""))
    b_area = _norm_txt_plan(bloq.get("area", ""))
    i_area = _norm_txt_plan(item.get("area", ""))

    # Si en Matriz 1–31 el usuario escribió el nombre de la sala en la columna 'Equipo / Sala'
    if b_eq and i_sala and b_eq == i_sala:
        if not b_area or not i_area or b_area == i_area:
            return True

    # Bloqueo por sala completa (si está activado o si Producción solo indicó sala sin equipo específico)
    if b_sala and i_sala and b_sala == i_sala:
        if bloquear_por_sala or (not b_eq and not b_cod):
            if not b_area or not i_area or b_area == i_area:
                return True

    # Bloqueo a nivel de área completa (solo si Producción no especificó equipo ni sala)
    if b_area and i_area and b_area == i_area and not b_eq and not b_cod and not b_sala:
        return True

    return False


def _intervalos_se_solapan(a1, a2, b1, b2):
    return (a1 < b2) and (b1 < a2)


def _estimar_duracion_item(item, duraciones_pm=None):
    dmap = dict(DEFAULT_DURACION_PM)
    if duraciones_pm:
        for k, v in duraciones_pm.items():
            try:
                dmap[k.upper()] = max(0.5, float(v))
            except Exception:
                pass
    cods = [p.strip().upper() for p in str(item.get("codigo_frec") or "").split("+") if p.strip()]
    if not cods:
        cod_p, _ = parse_frecuencia_pm(item.get("tipo_pm", "M"))
        cods = [p.strip().upper() for p in str(cod_p or "M").split("+") if p.strip()]
    vals = [dmap.get(c, 2.0) for c in cods]
    return round(max(vals) if vals else 2.0, 1)


def _candidatos_horarios_dia(duracion_hrs, respetar_almuerzo=True):
    """
    Retorna lista de posibles franjas de trabajo dentro de 08:00–17:00 para una duración dada.
    Cada candidato es (hora_ini_f, hora_fin_f, segmentos_trabajo) donde segmentos_trabajo
    excluye la hora de almuerzo (12:00–13:00) si respetar_almuerzo=True.
    """
    dur = max(0.5, min(9.0 if not respetar_almuerzo else 8.0, float(duracion_hrs)))
    cands = []
    if respetar_almuerzo:
        if dur <= 4.0:
            # Mañana: 08:00..12:00 (pasos de 1 hora)
            h = 8.0
            while h + dur <= 12.0 + 1e-6:
                cands.append((round(h, 2), round(h + dur, 2), [(round(h, 2), round(h + dur, 2))]))
                h += 1.0
            # Tarde: 13:00..17:00 (pasos de 1 hora)
            h = 13.0
            while h + dur <= 17.0 + 1e-6:
                cands.append((round(h, 2), round(h + dur, 2), [(round(h, 2), round(h + dur, 2))]))
                h += 1.0
        else:
            # Tareas largas (> 4h, ej. Semestral 6h o Anual 8h): cruzan almuerzo 12:00–13:00
            # Ejemplo: 6h -> 08:00–15:00 (4h AM + 2h PM) o 10:00–17:00 (2h AM + 4h PM)
            # Ejemplo: 8h -> 08:00–17:00 (4h AM + 4h PM)
            am_min = max(1.0, dur - 4.0)
            am_max = min(4.0, dur - 1.0)
            am_hrs = am_max
            while am_hrs >= am_min - 1e-6:
                h_start = round(12.0 - am_hrs, 2)
                pm_hrs = round(dur - am_hrs, 2)
                h_end = round(13.0 + pm_hrs, 2)
                if h_start >= 8.0 - 1e-6 and h_end <= 17.0 + 1e-6:
                    cands.append((h_start, h_end, [(h_start, 12.0), (13.0, h_end)]))
                am_hrs -= 1.0
    else:
        h = 8.0
        while h + dur <= 17.0 + 1e-6:
            cands.append((round(h, 2), round(h + dur, 2), [(round(h, 2), round(h + dur, 2))]))
            h += 1.0
    return cands


def verificar_conflicto_produccion(anio, mes, item, fecha_str, hora_ini_str, hora_fin_str, bloquear_por_sala=False, bloqueos_cache=None):
    """Retorna lista de conflictos con Producción para una fecha y franja horaria específicas."""
    bloqueos = bloqueos_cache if bloqueos_cache is not None else get_produccion_bloqueos(anio, mes)
    h1 = _hora_str_a_float(hora_ini_str, 8.0)
    h2 = _hora_str_a_float(hora_fin_str, 17.0)
    conflictos = []
    for b in bloqueos:
        if b.get("fecha") != fecha_str:
            continue
        if not _bloqueo_aplica_a_equipo(b, item, bloquear_por_sala=bloquear_por_sala):
            continue
        bh1 = _hora_str_a_float(b.get("hora_inicio"), 8.0)
        bh2 = _hora_str_a_float(b.get("hora_fin"), 17.0)
        if _intervalos_se_solapan(h1, h2, bh1, bh2):
            conflictos.append(
                f"{b.get('actividad') or 'Producción'} ({b.get('hora_inicio')}–{b.get('hora_fin')})"
            )
    return conflictos


def generar_propuesta_agenda_mes(
    anio,
    mes,
    bloqueos_prod=None,
    num_tecnicos=DEFAULT_TECNICOS_SIMULTANEOS,
    permitir_fines_semana=True,
    respetar_almuerzo=True,
    bloquear_por_sala=False,
    duraciones_pm=None,
    solo_sin_fecha=False,
    priorizar_fds_mayores=False,
):
    """
    Cruza los equipos programados del mes (plan_mantenimiento_items) contra las ventanas ocupadas
    de Producción (bloqueos_prod) y asigna automáticamente fecha, hora exacta y técnico (1..N)
    priorizando Lunes–Viernes 08:00–17:00 y usando Sábado/Domingo 08:00–17:00 cuando sea necesario.
    Balancea la carga en todo el mes sin exceder el número de técnicos simultáneos.
    """
    anio_int = int(str(anio).strip())
    mes_num = mes_a_numero(mes)
    ultimo_dia = calendar.monthrange(anio_int, mes_num)[1]
    n_tecs = max(1, int(num_tecnicos or DEFAULT_TECNICOS_SIMULTANEOS))

    items_mes = get_plan_items(str(anio_int), mes)
    if not items_mes:
        return {
            "ok": False,
            "error": f"No hay equipos programados en el Plan de Mantenimiento para {mes} {anio_int}."
        }

    bloqueos = list(bloqueos_prod) if bloqueos_prod is not None else get_produccion_bloqueos(str(anio_int), mes)

    # Construir calendario del mes
    dias_lv = []
    dias_fds = []
    for d in range(1, ultimo_dia + 1):
        dt = date(anio_int, mes_num, d)
        f_iso = dt.strftime("%Y-%m-%d")
        if dt.weekday() < 5:
            dias_lv.append(f_iso)
        else:
            dias_fds.append(f_iso)

    # Preindexar bloqueos por fecha para velocidad O(1)
    bloqueos_por_fecha = {}
    for b in bloqueos:
        f_b = b.get("fecha", "")
        if f_b:
            bloqueos_por_fecha.setdefault(f_b, []).append(b)

    # Control de ocupación por técnico y balanceo diario
    tech_busy = {}       # (fecha, tech_idx) -> list[(seg_ini, seg_fin)]
    day_task_count = {}  # fecha -> int
    day_hours_sum = {}   # fecha -> float
    tech_day_hours = {}  # (fecha, tech_idx) -> float
    eq_busy = {}         # (fecha, eq_sig) -> list[(seg_ini, seg_fin)]

    def _eq_sig(it):
        return (
            (it.get("codigo_equipo") or "").strip().lower(),
            _norm_txt_plan(it.get("equipo", "")),
            _norm_txt_plan(it.get("area", "")),
        )

    def _registrar_ocupacion(fecha, tech_idx, segs, dur_h, eq_s):
        tech_busy.setdefault((fecha, tech_idx), []).extend(segs)
        eq_busy.setdefault((fecha, eq_s), []).extend(segs)
        day_task_count[fecha] = day_task_count.get(fecha, 0) + 1
        day_hours_sum[fecha] = day_hours_sum.get(fecha, 0.0) + dur_h
        tech_day_hours[(fecha, tech_idx)] = tech_day_hours.get((fecha, tech_idx), 0.0) + dur_h

    asignaciones = {}  # item_id -> dict
    por_agendar = []

    # 1. Preservar los items ya ejecutados o (si solo_sin_fecha=True) ya agendados
    for it in items_mes:
        dur_h = _estimar_duracion_item(it, duraciones_pm)
        ya_tiene_fecha = bool((it.get("fecha_programada") or "").strip() and (it.get("hora_inicio") or "").strip())
        mantener = (it.get("estado") == "Ejecutado" and ya_tiene_fecha) or (solo_sin_fecha and ya_tiene_fecha)

        if mantener:
            f_prev = it["fecha_programada"]
            h1_f = _hora_str_a_float(it["hora_inicio"], 8.0)
            h2_f = _hora_str_a_float(it["hora_fin"], min(17.0, h1_f + dur_h))
            t_slot = it.get("tecnico_slot") or "Técnico 1"
            m_t = re.search(r"(\d+)", t_slot)
            t_idx = int(m_t.group(1)) if m_t else 1
            t_idx = max(1, min(n_tecs, t_idx))
            _registrar_ocupacion(f_prev, t_idx, [(h1_f, h2_f)], max(0.5, h2_f - h1_f), _eq_sig(it))
            asignaciones[it["id"]] = {
                "item": it,
                "id": it["id"],
                "fecha_programada": f_prev,
                "hora_inicio": it["hora_inicio"],
                "hora_fin": it["hora_fin"],
                "duracion_hrs": float(it.get("duracion_hrs") or dur_h),
                "es_fin_de_semana": int(it.get("es_fin_de_semana") or 0),
                "estado_agenda": it.get("estado_agenda") or ("Fin de semana" if int(it.get("es_fin_de_semana") or 0) else "Agendado"),
                "tecnico_slot": t_slot,
                "nota_agenda": it.get("nota_agenda") or "Conservado sin cambios",
            }
        else:
            por_agendar.append((it, dur_h))

    def _segmentos_libres_produccion(it, fecha, segs):
        for b in bloqueos_por_fecha.get(fecha, []):
            if not _bloqueo_aplica_a_equipo(b, it, bloquear_por_sala=bloquear_por_sala):
                continue
            bh1 = _hora_str_a_float(b.get("hora_inicio"), 8.0)
            bh2 = _hora_str_a_float(b.get("hora_fin"), 17.0)
            for s1, s2 in segs:
                if _intervalos_se_solapan(s1, s2, bh1, bh2):
                    return False
        return True

    def _contar_dias_libres_lv(it, dur_h):
        cands = _candidatos_horarios_dia(dur_h, respetar_almuerzo=respetar_almuerzo)
        libres = 0
        for f_iso in dias_lv:
            if any(_segmentos_libres_produccion(it, f_iso, segs) for _, _, segs in cands):
                libres += 1
        return libres

    # 2. Ordenar por restricción (MRV: equipos con menos días libres primero) y luego por mayor duración
    orden_trabajo = []
    for it, dur_h in por_agendar:
        n_libres_lv = _contar_dias_libres_lv(it, dur_h)
        orden_trabajo.append((n_libres_lv, -dur_h, it["area"], it["equipo"], it, dur_h))
    orden_trabajo.sort(key=lambda x: (x[0], x[1], x[2], x[3]))

    def _buscar_mejor_slot(it, dur_h, dias_candidatos):
        cands_h = _candidatos_horarios_dia(dur_h, respetar_almuerzo=respetar_almuerzo)
        eq_s = _eq_sig(it)
        mejor = None  # (score_tuple, fecha, h1, h2, segs, tech_idx)

        for f_iso in dias_candidatos:
            eq_intv = eq_busy.get((f_iso, eq_s), [])
            for h1, h2, segs in cands_h:
                if not _segmentos_libres_produccion(it, f_iso, segs):
                    continue
                # Evitar solapar mismo equipo en dos tareas a la vez
                if any(_intervalos_se_solapan(s1, s2, e1, e2) for s1, s2 in segs for e1, e2 in eq_intv):
                    continue
                # Buscar el técnico disponible con menos carga ese día
                for t_idx in range(1, n_tecs + 1):
                    t_intv = tech_busy.get((f_iso, t_idx), [])
                    if any(_intervalos_se_solapan(s1, s2, b1, b2) for s1, s2 in segs for b1, b2 in t_intv):
                        continue
                    score = (
                        day_task_count.get(f_iso, 0),
                        round(day_hours_sum.get(f_iso, 0.0), 1),
                        round(tech_day_hours.get((f_iso, t_idx), 0.0), 1),
                        f_iso,
                        h1,
                        t_idx,
                    )
                    if mejor is None or score < mejor[0]:
                        mejor = (score, f_iso, h1, h2, segs, t_idx)
                    break  # ya encontramos al menos un técnico libre para esta franja; evaluar otros días para balancear
        return mejor

    cnt_lv = 0
    cnt_fds = 0
    cnt_sin = 0

    for n_libres_lv, _, _, _, it, dur_h in orden_trabajo:
        cods_it = [p.strip().upper() for p in str(it.get("codigo_frec") or "").split("+") if p.strip()]
        es_mayor_o_serv = ("A" in cods_it or "S" in cods_it or "servicio" in _norm_txt_plan(it.get("area", "")))

        if priorizar_fds_mayores and permitir_fines_semana and es_mayor_o_serv:
            orden_grupos = [(dias_fds, True), (dias_lv, False)]
        elif permitir_fines_semana:
            orden_grupos = [(dias_lv, False), (dias_fds, True)]
        else:
            orden_grupos = [(dias_lv, False)]

        slot_elegido = None
        es_fds_elegido = False
        for grupo_dias, es_fds_flag in orden_grupos:
            res_slot = _buscar_mejor_slot(it, dur_h, grupo_dias)
            if res_slot is not None:
                slot_elegido = res_slot
                es_fds_elegido = es_fds_flag
                break

        if slot_elegido is not None:
            _, f_sel, h1_sel, h2_sel, segs_sel, t_idx_sel = slot_elegido
            _registrar_ocupacion(f_sel, t_idx_sel, segs_sel, dur_h, _eq_sig(it))
            if es_fds_elegido:
                cnt_fds += 1
                est_ag = "Fin de semana"
                nota = (
                    "Priorizado en fin de semana (PM mayor / Servicios)"
                    if (priorizar_fds_mayores and es_mayor_o_serv and n_libres_lv > 0)
                    else "Sin hueco L–V por Producción o capacidad — asignado en fin de semana"
                )
            else:
                cnt_lv += 1
                est_ag = "Agendado"
                nota = "Asignado automáticamente en horario laboral L–V"

            asignaciones[it["id"]] = {
                "item": it,
                "id": it["id"],
                "fecha_programada": f_sel,
                "hora_inicio": _float_a_hora_str(h1_sel),
                "hora_fin": _float_a_hora_str(h2_sel),
                "duracion_hrs": dur_h,
                "es_fin_de_semana": 1 if es_fds_elegido else 0,
                "estado_agenda": est_ag,
                "tecnico_slot": f"Técnico {t_idx_sel}",
                "nota_agenda": nota,
            }
        else:
            cnt_sin += 1
            motivo = (
                "Ocupado todo el mes por Producción o capacidad de técnicos agotada"
                if permitir_fines_semana
                else "Sin disponibilidad L–V (activa fines de semana o negocia ventana con Producción)"
            )
            asignaciones[it["id"]] = {
                "item": it,
                "id": it["id"],
                "fecha_programada": "",
                "hora_inicio": "",
                "hora_fin": "",
                "duracion_hrs": dur_h,
                "es_fin_de_semana": 0,
                "estado_agenda": "Sin disponibilidad",
                "tecnico_slot": "",
                "nota_agenda": motivo,
            }

    lista_final = sorted(
        list(asignaciones.values()),
        key=lambda x: (
            0 if x["fecha_programada"] else 1,
            x["fecha_programada"] or "9999-99-99",
            x["hora_inicio"] or "99:99",
            x["tecnico_slot"] or "ZZ",
        )
    )
    max_dia = max(day_task_count.values()) if day_task_count else 0

    return {
        "ok": True,
        "anio": str(anio_int),
        "mes": mes,
        "num_tecnicos": n_tecs,
        "bloqueos_prod": bloqueos,
        "asignaciones": lista_final,
        "stats": {
            "total": len(lista_final),
            "agendados_lv": cnt_lv,
            "agendados_fds": cnt_fds,
            "sin_disponibilidad": cnt_sin,
            "conservados": len(lista_final) - (cnt_lv + cnt_fds + cnt_sin),
            "max_pms_en_un_dia": max_dia,
            "dias_usados": len(day_task_count),
        }
    }


def guardar_agenda_y_produccion(anio, mes, bloqueos_prod, asignaciones):
    """Guarda en BD el cronograma de Producción del mes y las fechas/horas asignadas a plan_mantenimiento_items."""
    anio_str = str(anio).strip()
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    if bloqueos_prod is not None:
        c.execute(f"DELETE FROM produccion_bloqueos WHERE anio = {ph} AND mes = {ph}", (anio_str, mes))
        for b in bloqueos_prod:
            c.execute(f"""
                INSERT INTO produccion_bloqueos (
                    anio, mes, fecha, hora_inicio, hora_fin, area, sala,
                    codigo_equipo, equipo, actividad, origen_formato
                ) VALUES ({', '.join([ph]*11)})
            """, (
                anio_str, mes, b["fecha"], b["hora_inicio"], b["hora_fin"],
                b.get("area", ""), b.get("sala", ""), b.get("codigo_equipo", ""),
                b.get("equipo", ""), b.get("actividad", ""), b.get("origen_formato", "")
            ))

    actualizados = 0
    for a in asignaciones:
        c.execute(f"""
            UPDATE plan_mantenimiento_items
            SET fecha_programada = {ph},
                hora_inicio = {ph},
                hora_fin = {ph},
                duracion_hrs = {ph},
                es_fin_de_semana = {ph},
                estado_agenda = {ph},
                tecnico_slot = {ph},
                nota_agenda = {ph}
            WHERE id = {ph}
        """, (
            a.get("fecha_programada", ""),
            a.get("hora_inicio", ""),
            a.get("hora_fin", ""),
            float(a.get("duracion_hrs") or 2.0),
            int(a.get("es_fin_de_semana") or 0),
            a.get("estado_agenda", "Sin agendar"),
            a.get("tecnico_slot", ""),
            a.get("nota_agenda", ""),
            int(a["id"]),
        ))
        actualizados += 1

    conn.commit()
    conn.close()
    return actualizados


def update_plan_item_agenda_manual(item_id, fecha_str, hora_ini_str, hora_fin_str, tecnico_slot="", nota="", limpiar=False):
    """Actualiza manualmente la fecha, horario y técnico de una actividad del Plan de Mantenimiento."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    if limpiar or not (fecha_str or "").strip():
        c.execute(f"""
            UPDATE plan_mantenimiento_items
            SET fecha_programada = '', hora_inicio = '', hora_fin = '',
                es_fin_de_semana = 0, estado_agenda = 'Sin agendar',
                tecnico_slot = '', nota_agenda = ''
            WHERE id = {ph}
        """, (int(item_id),))
        conn.commit()
        conn.close()
        return True, "Fecha eliminada del registro."

    h1 = _hora_str_a_float(hora_ini_str, 8.0)
    h2 = _hora_str_a_float(hora_fin_str, 10.0)
    if h2 <= h1:
        conn.close()
        return False, "La hora de finalización debe ser mayor que la hora de inicio."

    try:
        dt = datetime.strptime(str(fecha_str).strip()[:10], "%Y-%m-%d")
        es_fds = 1 if dt.weekday() >= 5 else 0
    except Exception:
        conn.close()
        return False, "Fecha inválida."

    dur = round(h2 - h1, 1)
    est_ag = "Fin de semana" if es_fds else "Manual"
    nota_final = (nota or "").strip() or ("Ajustado manualmente (Fin de semana)" if es_fds else "Ajustado manualmente")

    c.execute(f"""
        UPDATE plan_mantenimiento_items
        SET fecha_programada = {ph},
            hora_inicio = {ph},
            hora_fin = {ph},
            duracion_hrs = {ph},
            es_fin_de_semana = {ph},
            estado_agenda = {ph},
            tecnico_slot = {ph},
            nota_agenda = {ph}
        WHERE id = {ph}
    """, (
        dt.strftime("%Y-%m-%d"),
        _float_a_hora_str(h1),
        _float_a_hora_str(h2),
        dur,
        es_fds,
        est_ag,
        (tecnico_slot or "").strip(),
        nota_final,
        int(item_id),
    ))
    conn.commit()
    conn.close()
    return True, f"Agenda actualizada: {formatear_fecha_corta_es(dt.strftime('%Y-%m-%d'))} • {_float_a_hora_str(h1)}–{_float_a_hora_str(h2)}."


def limpiar_agenda_mes(anio, mes, limpiar_produccion=True):
    """Borra las fechas/horarios asignados del mes (y opcionalmente los bloqueos de Producción) sin borrar el Plan Anual."""
    anio_str = str(anio).strip()
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        UPDATE plan_mantenimiento_items
        SET fecha_programada = '', hora_inicio = '', hora_fin = '',
            es_fin_de_semana = 0, estado_agenda = 'Sin agendar',
            tecnico_slot = '', nota_agenda = ''
        WHERE anio = {ph} AND mes = {ph}
    """, (anio_str, mes))
    if limpiar_produccion:
        c.execute(f"DELETE FROM produccion_bloqueos WHERE anio = {ph} AND mes = {ph}", (anio_str, mes))
    conn.commit()
    conn.close()


def get_slots_disponibles_plan_item(
    item_id,
    num_tecnicos=DEFAULT_TECNICOS_SIMULTANEOS,
    permitir_fines_semana=True,
    respetar_almuerzo=True,
    bloquear_por_sala=False,
    excluir_fecha_actual=True,
    max_slots=80,
):
    """
    Calcula todas las ventanas de fecha y horario (08:00–17:00) realmente disponibles dentro del mes
    para reubicar un equipo específico del Plan de Mantenimiento (por ejemplo, si Producción requiere
    el equipo en la fecha original por una solicitud urgente de cliente).

    Respeta simultáneamente:
      1. Bloqueos de Producción (produccion_bloqueos) del mes (por equipo, código y opcionalmente sala).
      2. Disponibilidad real de los N técnicos simultáneos (por defecto 5) considerando los demás PMs ya agendados.
      3. No solapar otro mantenimiento del mismo equipo el mismo día.
      4. Prioriza Lunes–Viernes (balanceando por menor carga diaria) y luego ofrece Sábado/Domingo.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return {"ok": False, "error": "No se encontró el equipo en el Plan de Mantenimiento.", "slots": []}
    cols = [desc[0] for desc in c.description]
    item = dict(zip(cols, row))
    conn.close()

    anio_str = str(item["anio"]).strip()
    mes_str = item["mes"]
    anio_int = int(anio_str)
    mes_num = mes_a_numero(mes_str)
    ultimo_dia = calendar.monthrange(anio_int, mes_num)[1]
    n_tecs = max(1, int(num_tecnicos or DEFAULT_TECNICOS_SIMULTANEOS))

    dur_h = float(item.get("duracion_hrs") or 0.0)
    if dur_h <= 0:
        dur_h = _estimar_duracion_item(item)
    dur_h = max(0.5, min(8.0 if respetar_almuerzo else 9.0, round(dur_h, 1)))

    fecha_actual = (item.get("fecha_programada") or "").strip()[:10]
    h_ini_actual = (item.get("hora_inicio") or "").strip()[:5]
    h_fin_actual = (item.get("hora_fin") or "").strip()[:5]

    # Cargar bloqueos de Producción del mes
    bloqueos = get_produccion_bloqueos(anio_str, mes_str)
    bloqueos_por_fecha = {}
    for b in bloqueos:
        fb = b.get("fecha", "")
        if fb:
            bloqueos_por_fecha.setdefault(fb, []).append(b)

    # Cargar TODOS los demás PMs ya agendados del mes para medir ocupación real de los 5 técnicos
    items_mes = get_plan_items(anio_str, mes_str)
    tech_busy = {}       # (fecha, tech_idx) -> list[(s1, s2)]
    tech_day_hours = {}  # (fecha, tech_idx) -> float
    day_task_count = {}  # fecha -> int
    day_hours_sum = {}   # fecha -> float
    eq_busy = {}         # fecha -> list[(s1, s2)] del mismo equipo (si tuviera otra tarea)

    i_cod = (item.get("codigo_equipo") or "").strip().lower()
    i_eq = _norm_txt_plan(item.get("equipo", ""))
    i_area = _norm_txt_plan(item.get("area", ""))

    for other in items_mes:
        if int(other["id"]) == int(item_id):
            continue
        f_o = (other.get("fecha_programada") or "").strip()[:10]
        if not f_o:
            continue
        h1_o = _hora_str_a_float(other.get("hora_inicio"), 8.0)
        h2_o = _hora_str_a_float(other.get("hora_fin"), min(17.0, h1_o + float(other.get("duracion_hrs") or 2.0)))
        if h2_o <= h1_o:
            h2_o = min(17.0, h1_o + 2.0)

        t_slot = (other.get("tecnico_slot") or "Técnico 1").strip()
        m_t = re.search(r"(\d+)", t_slot)
        t_idx = int(m_t.group(1)) if m_t else 1
        t_idx = max(1, min(n_tecs, t_idx))

        dur_o = float(other.get("duracion_hrs") or max(0.5, h2_o - h1_o))
        tech_busy.setdefault((f_o, t_idx), []).append((h1_o, h2_o))
        tech_day_hours[(f_o, t_idx)] = tech_day_hours.get((f_o, t_idx), 0.0) + dur_o
        day_task_count[f_o] = day_task_count.get(f_o, 0) + 1
        day_hours_sum[f_o] = day_hours_sum.get(f_o, 0.0) + dur_o

        o_cod = (other.get("codigo_equipo") or "").strip().lower()
        o_eq = _norm_txt_plan(other.get("equipo", ""))
        o_area = _norm_txt_plan(other.get("area", ""))
        mismo_eq = (i_cod and o_cod and i_cod == o_cod) or (i_eq and o_eq and i_eq == o_eq and i_area == o_area)
        if mismo_eq:
            eq_busy.setdefault(f_o, []).append((h1_o, h2_o))

    def _libre_prod(fecha, segs):
        for b in bloqueos_por_fecha.get(fecha, []):
            if not _bloqueo_aplica_a_equipo(b, item, bloquear_por_sala=bloquear_por_sala):
                continue
            bh1 = _hora_str_a_float(b.get("hora_inicio"), 8.0)
            bh2 = _hora_str_a_float(b.get("hora_fin"), 17.0)
            for s1, s2 in segs:
                if _intervalos_se_solapan(s1, s2, bh1, bh2):
                    return False
        return True

    cands_h = _candidatos_horarios_dia(dur_h, respetar_almuerzo=respetar_almuerzo)
    slots_lv = []
    slots_fds = []

    for d in range(1, ultimo_dia + 1):
        dt = date(anio_int, mes_num, d)
        f_iso = dt.strftime("%Y-%m-%d")
        es_fds = dt.weekday() >= 5
        if es_fds and not permitir_fines_semana:
            continue
        if excluir_fecha_actual and fecha_actual and f_iso == fecha_actual:
            continue

        eq_intv = eq_busy.get(f_iso, [])
        pms_dia = day_task_count.get(f_iso, 0)
        hrs_dia = round(day_hours_sum.get(f_iso, 0.0), 1)

        for h1, h2, segs in cands_h:
            h1_s = _float_a_hora_str(h1)
            h2_s = _float_a_hora_str(h2)
            # Evitar ofrecer exactamente el mismo hueco actual
            if fecha_actual and f_iso == fecha_actual and h1_s == h_ini_actual and h2_s == h_fin_actual:
                continue
            if not _libre_prod(f_iso, segs):
                continue
            if any(_intervalos_se_solapan(s1, s2, e1, e2) for s1, s2 in segs for e1, e2 in eq_intv):
                continue

            tecs_libres = []
            for t_idx in range(1, n_tecs + 1):
                t_intv = tech_busy.get((f_iso, t_idx), [])
                if not any(_intervalos_se_solapan(s1, s2, b1, b2) for s1, s2 in segs for b1, b2 in t_intv):
                    tecs_libres.append((tech_day_hours.get((f_iso, t_idx), 0.0), t_idx))

            if not tecs_libres:
                continue

            tecs_libres.sort()
            best_t_idx = tecs_libres[0][1]
            tecs_nombres = [f"Técnico {ti}" for _, ti in tecs_libres]
            f_corta = formatear_fecha_corta_es(f_iso)
            icon_j = "🟠" if es_fds else "🔵"
            tag_j = "Fin de semana" if es_fds else "L–V"
            pm_lbl = "1 PM ese día" if pms_dia == 1 else f"{pms_dia} PMs ese día"
            tec_lib_lbl = "1 téc. libre" if len(tecs_libres) == 1 else f"{len(tecs_libres)} técs. libres"

            slot_obj = {
                "fecha": f_iso,
                "fecha_corta": f_corta,
                "hora_inicio": h1_s,
                "hora_fin": h2_s,
                "duracion_hrs": dur_h,
                "es_fin_de_semana": 1 if es_fds else 0,
                "tecnico_sugerido": f"Técnico {best_t_idx}",
                "tecnicos_libres": tecs_nombres,
                "pms_ese_dia": pms_dia,
                "horas_ese_dia": hrs_dia,
                "label": f"{icon_j} {f_corta} • {h1_s}–{h2_s} • {tag_j} • {pm_lbl} ({tec_lib_lbl}) → Técnico {best_t_idx}",
            }
            if es_fds:
                slots_fds.append(slot_obj)
            else:
                slots_lv.append(slot_obj)

    # Ordenar: primero días con menor carga (para mantener el mes balanceado) y cronológicamente
    slots_lv.sort(key=lambda s: (s["pms_ese_dia"], s["horas_ese_dia"], s["fecha"], s["hora_inicio"]))
    slots_fds.sort(key=lambda s: (s["pms_ese_dia"], s["horas_ese_dia"], s["fecha"], s["hora_inicio"]))

    todos_slots = (slots_lv + slots_fds)[:max_slots]
    return {
        "ok": True,
        "item": item,
        "duracion_hrs": dur_h,
        "slots": todos_slots,
        "total_lv": len(slots_lv),
        "total_fds": len(slots_fds),
    }


def mover_plan_item_a_slot_disponible(
    item_id,
    nueva_fecha,
    nueva_hora_ini,
    nueva_hora_fin,
    nuevo_tecnico_slot,
    motivo="",
    bloquear_fecha_anterior_prod=True,
    bloqueo_dia_completo=True,
):
    """
    Mueve una actividad del Plan de Mantenimiento a otra fecha/horario disponible dentro del mismo mes.
    Si Producción ahora requiere el equipo en la fecha original (ej. solicitud urgente de cliente),
    puede registrar automáticamente esa fecha anterior como bloqueada en produccion_bloqueos
    para evitar futuras reasignaciones conflictivas, dejando trazabilidad completa en nota_agenda.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "No se encontró el equipo en el Plan de Mantenimiento."
    cols = [desc[0] for desc in c.description]
    item = dict(zip(cols, row))

    h1 = _hora_str_a_float(nueva_hora_ini, 8.0)
    h2 = _hora_str_a_float(nueva_hora_fin, 10.0)
    if h2 <= h1:
        conn.close()
        return False, "La hora de finalización debe ser mayor que la hora de inicio."

    try:
        dt_new = datetime.strptime(str(nueva_fecha).strip()[:10], "%Y-%m-%d")
    except Exception:
        conn.close()
        return False, "La nueva fecha seleccionada no es válida."

    es_fds = 1 if dt_new.weekday() >= 5 else 0
    f_new_iso = dt_new.strftime("%Y-%m-%d")
    h1_s = _float_a_hora_str(h1)
    h2_s = _float_a_hora_str(h2)
    dur_new = float(item.get("duracion_hrs") or round(h2 - h1, 1))
    est_ag = "Fin de semana" if es_fds else "Reubicado"

    f_old = (item.get("fecha_programada") or "").strip()[:10]
    h1_old = (item.get("hora_inicio") or "").strip()[:5]
    h2_old = (item.get("hora_fin") or "").strip()[:5]
    motivo_limpio = (motivo or "").strip() or "Solicitud urgente de cliente (Producción)"

    bloqueo_creado = False
    if bloquear_fecha_anterior_prod and f_old and f_old != f_new_iso:
        bh_ini = "08:00" if (bloqueo_dia_completo or not h1_old) else h1_old
        bh_fin = "17:00" if (bloqueo_dia_completo or not h2_old) else h2_old
        c.execute(f"""
            INSERT INTO produccion_bloqueos (
                anio, mes, fecha, hora_inicio, hora_fin, area, sala,
                codigo_equipo, equipo, actividad, origen_formato
            ) VALUES ({', '.join([ph]*11)})
        """, (
            str(item["anio"]),
            item["mes"],
            f_old,
            bh_ini,
            bh_fin,
            item.get("area", ""),
            item.get("sala", ""),
            item.get("codigo_equipo", ""),
            item.get("equipo", ""),
            f"Urgencia Producción: {motivo_limpio}",
            "Cambio Urgente Producción",
        ))
        bloqueo_creado = True

    if f_old:
        nota_txt = f"Reubicado desde {formatear_fecha_corta_es(f_old)} ({h1_old}–{h2_old}) • {motivo_limpio}"
    else:
        nota_txt = f"Asignado en fecha disponible • {motivo_limpio}"

    c.execute(f"""
        UPDATE plan_mantenimiento_items
        SET fecha_programada = {ph},
            hora_inicio = {ph},
            hora_fin = {ph},
            duracion_hrs = {ph},
            es_fin_de_semana = {ph},
            estado_agenda = {ph},
            tecnico_slot = {ph},
            nota_agenda = {ph}
        WHERE id = {ph}
    """, (
        f_new_iso,
        h1_s,
        h2_s,
        dur_new,
        es_fds,
        est_ag,
        (nuevo_tecnico_slot or "").strip(),
        nota_txt,
        int(item_id),
    ))

    conn.commit()
    conn.close()

    f_new_corta = formatear_fecha_corta_es(f_new_iso)
    extra_blq = f" y se bloqueó {formatear_fecha_corta_es(f_old)} para Producción" if bloqueo_creado else ""
    return True, f"'{item['equipo']}' movido a {f_new_corta} ({h1_s}–{h2_s} • {nuevo_tecnico_slot}){extra_blq}."


# ==============================================================================
# AUTONOMÍA COMPLETA: TÉCNICOS REALES + ESPECIALIDAD + AUSENCIAS
# ==============================================================================

def get_tecnicos_planta(solo_activos=False):
    conn, db_type = get_connection()
    c = conn.cursor()
    cols_q = "id, nombre, especialidad, turno, activo, ausencias_json, codigo_empleado, telefono, email, fecha_ingreso, certificaciones_json, tarifa_hora, usuario_vinculado, pin_firma, codigo_rfid"
    sql_q = f"SELECT {cols_q} FROM tecnicos_planta {'WHERE activo = 1 ' if solo_activos else ''}ORDER BY {'id ASC' if solo_activos else 'activo DESC, id ASC'}"
    try:
        c.execute(sql_q)
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _migrar_columnas_tecnicos(c, db_type)
        conn.commit()
        c.execute(sql_q)
    rows = []
    for r in c.fetchall():
        try:
            aus = json.loads(r[5] or "[]")
        except Exception:
            aus = []
        try:
            certs = json.loads(r[10] or "[]")
        except Exception:
            certs = []
        rows.append({
            "id": r[0],
            "nombre": r[1],
            "especialidad": r[2] or "Multidisciplinario",
            "turno": r[3] or "Diurno 08:00-17:00",
            "activo": int(r[4] if r[4] is not None else 1),
            "ausencias": aus if isinstance(aus, list) else [],
            "codigo_empleado": (r[6] or "").strip(),
            "telefono": (r[7] or "").strip(),
            "email": (r[8] or "").strip(),
            "fecha_ingreso": (r[9] or "").strip(),
            "certificaciones": certs if isinstance(certs, list) else [],
            "tarifa_hora": float(r[11] or 0.0),
            "usuario_vinculado": (r[12] or "").strip(),
            "pin_firma": (r[13] or "").strip(),
            "codigo_rfid": (r[14] or "").strip().upper(),
        })
    conn.close()
    return rows


def save_tecnico_planta(
    nombre,
    especialidad="Multidisciplinario",
    turno="Diurno 08:00-17:00",
    activo=1,
    ausencias=None,
    tecnico_id=None,
    codigo_empleado=None,
    telefono=None,
    email=None,
    fecha_ingreso=None,
    certificaciones=None,
    tarifa_hora=None,
    usuario_vinculado=None,
    pin_firma=None,
    codigo_rfid=None,
):
    nom = (nombre or "").strip()
    if not nom:
        return False, "Ingresa el nombre del técnico."
    esp = (str(especialidad or "").strip()) or "Multidisciplinario"
    aus_json = json.dumps(ausencias or [], ensure_ascii=False)
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    try:
        _migrar_columnas_tecnicos(c, db_type)
    except Exception:
        if db_type == "postgres":
            conn.rollback()

    cod_chk = (str(codigo_empleado).strip() if codigo_empleado is not None else "")
    rfid_chk = (str(codigo_rfid).strip().upper() if codigo_rfid is not None else "")
    if tecnico_id is None:
        if cod_chk:
            c.execute(
                f"SELECT nombre FROM tecnicos_planta WHERE LOWER(TRIM(COALESCE(codigo_empleado, ''))) = LOWER({ph})",
                (cod_chk,),
            )
            dup_c = c.fetchone()
            if dup_c:
                conn.close()
                return False, f"Ese técnico ya existe: el código de empleado '{cod_chk}' ya está asignado a '{dup_c[0]}'."
        if rfid_chk:
            c.execute(
                f"SELECT nombre FROM tecnicos_planta WHERE UPPER(TRIM(COALESCE(codigo_rfid, ''))) = UPPER({ph})",
                (rfid_chk,),
            )
            dup_r = c.fetchone()
            if dup_r:
                conn.close()
                return False, f"El llavero/tarjeta RFID '{rfid_chk}' ya está asignado a '{dup_r[0]}'."
    else:
        if cod_chk:
            c.execute(
                f"SELECT nombre FROM tecnicos_planta WHERE LOWER(TRIM(COALESCE(codigo_empleado, ''))) = LOWER({ph}) AND id != {ph}",
                (cod_chk, int(tecnico_id)),
            )
            dup_c = c.fetchone()
            if dup_c:
                conn.close()
                return False, f"Ese técnico ya existe: el código de empleado '{cod_chk}' ya está asignado a '{dup_c[0]}'."
        if rfid_chk:
            c.execute(
                f"SELECT nombre FROM tecnicos_planta WHERE UPPER(TRIM(COALESCE(codigo_rfid, ''))) = UPPER({ph}) AND id != {ph}",
                (rfid_chk, int(tecnico_id)),
            )
            dup_r = c.fetchone()
            if dup_r:
                conn.close()
                return False, f"El llavero/tarjeta RFID '{rfid_chk}' ya está asignado a '{dup_r[0]}'."

    if tecnico_id is not None:
        # Preservar ficha ampliada existente si no se pasan explícitamente
        c.execute(
            f"SELECT codigo_empleado, telefono, email, fecha_ingreso, certificaciones_json, tarifa_hora, usuario_vinculado, pin_firma, codigo_rfid FROM tecnicos_planta WHERE id = {ph}",
            (int(tecnico_id),)
        )
        prev = c.fetchone() or ("", "", "", "", "[]", 0.0, "", "", "")
        cod_v = prev[0] if codigo_empleado is None else str(codigo_empleado).strip()
        tel_v = prev[1] if telefono is None else str(telefono).strip()
        mail_v = prev[2] if email is None else str(email).strip()
        fing_v = prev[3] if fecha_ingreso is None else str(fecha_ingreso).strip()
        cert_json = prev[4] if certificaciones is None else json.dumps(certificaciones or [], ensure_ascii=False)
        tar_v = float(prev[5] or 0.0) if tarifa_hora is None else max(0.0, float(tarifa_hora or 0.0))
        usr_v = (prev[6] or "").strip() if usuario_vinculado is None else str(usuario_vinculado).strip()
        pin_v = (prev[7] or "").strip() if pin_firma is None else str(pin_firma).strip()
        rfid_v = (prev[8] or "").strip().upper() if codigo_rfid is None else rfid_chk
        c.execute(f"""
            UPDATE tecnicos_planta
            SET nombre = {ph}, especialidad = {ph}, turno = {ph}, activo = {ph}, ausencias_json = {ph},
                codigo_empleado = {ph}, telefono = {ph}, email = {ph}, fecha_ingreso = {ph}, certificaciones_json = {ph},
                tarifa_hora = {ph}, usuario_vinculado = {ph}, pin_firma = {ph}, codigo_rfid = {ph}
            WHERE id = {ph}
        """, (nom, esp, turno, int(activo), aus_json, cod_v, tel_v, mail_v, fing_v, cert_json, tar_v, usr_v, pin_v, rfid_v, int(tecnico_id)))
        msg = f"Técnico '{nom}' actualizado correctamente."
    else:
        cert_json = json.dumps(certificaciones or [], ensure_ascii=False)
        tar_v = max(0.0, float(tarifa_hora or 0.0))
        usr_v = str(usuario_vinculado or "").strip()
        pin_v = str(pin_firma or "").strip()
        c.execute(f"""
            INSERT INTO tecnicos_planta (
                nombre, especialidad, turno, activo, ausencias_json,
                codigo_empleado, telefono, email, fecha_ingreso, certificaciones_json, tarifa_hora,
                usuario_vinculado, pin_firma, codigo_rfid
            ) VALUES ({', '.join([ph]*14)})
        """, (
            nom, esp, turno, int(activo), aus_json,
            str(codigo_empleado or "").strip(),
            str(telefono or "").strip(),
            str(email or "").strip(),
            str(fecha_ingreso or "").strip(),
            cert_json,
            tar_v,
            usr_v,
            pin_v,
            rfid_chk,
        ))
        msg = f"Técnico '{nom}' ({esp}) agregado al equipo."
    conn.commit()
    conn.close()
    return True, msg


def update_credenciales_firma_tecnico(tecnico_id, codigo_empleado, usuario_vinculado="", pin_firma=""):
    """Actualiza el código de empleado, usuario del portal vinculado y/o PIN de 4 dígitos para firma digital."""
    pin_c = (pin_firma or "").strip()
    if pin_c and (len(pin_c) != 4 or not pin_c.isdigit()):
        return False, "El PIN de firma debe tener exactamente 4 dígitos numéricos (o déjalo vacío para usar el PIN del usuario vinculado)."
    cod_c = (codigo_empleado or "").strip()
    usr_c = (usuario_vinculado or "").strip()
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(
        f"UPDATE tecnicos_planta SET codigo_empleado = {ph}, usuario_vinculado = {ph}, pin_firma = {ph} WHERE id = {ph}",
        (cod_c, usr_c, pin_c, int(tecnico_id))
    )
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, "Técnico no encontrado."
    return True, "Credenciales de firma digital actualizadas correctamente."


def construir_firma_digital_tecnico(tecnico_nombre, tecnico_obj=None, session_user=None):
    """Construye la cadena oficial de firma digital (solo lectura) con Nombre + Código de Empleado (+ @usuario)."""
    nom = (tecnico_obj.get("nombre") if tecnico_obj else tecnico_nombre) or ""
    nom = nom.strip()
    cod = (tecnico_obj.get("codigo_empleado") or "").strip() if tecnico_obj else ""
    usr = (tecnico_obj.get("usuario_vinculado") or "").strip() if tecnico_obj else ""
    if not usr and session_user and (session_user.get("name") or "").strip().lower() == nom.lower():
        usr = (session_user.get("username") or "").strip()
    partes = [nom] if nom else ["Técnico"]
    if cod:
        partes.append(f"Cód: {cod}")
    else:
        partes.append("Sin Cód. Emp.")
    if usr:
        partes.append(f"@{usr}")
    return " • ".join(partes)


def validar_pin_firma_tecnico(tecnico_nombre, pin_ingresado, session_user=None):
    """
    Valida la identidad del técnico que firma una inspección digital mediante su PIN personal de 4 dígitos
    (evitando que un usuario firme a nombre de otro compañero en una tablet compartida).
    Orden de verificación:
      1. PIN de firma dedicado en tecnicos_planta (pin_firma).
      2. Contraseña/PIN del usuario del portal vinculado (usuario_vinculado en users).
      3. Coincidencia exacta por nombre completo en users.
      4. Si el técnico seleccionado es el usuario en sesión, valida contra su propia credencial en users.
    Retorna (ok: bool, mensaje: str, firma_oficial: str).
    """
    pin_in = (pin_ingresado or "").strip()
    if not pin_in:
        return False, "🔑 Ingresa tu PIN personal de 4 dígitos para validar la firma digital.", ""

    tecs = get_tecnicos_planta(solo_activos=False)
    t_nom_l = (tecnico_nombre or "").strip().lower()
    t_obj = next((t for t in tecs if (t.get("nombre") or "").strip().lower() == t_nom_l), None)

    firma_oficial = construir_firma_digital_tecnico(tecnico_nombre, tecnico_obj=t_obj, session_user=session_user)

    # 1. PIN dedicado en la ficha del técnico
    if t_obj and (t_obj.get("pin_firma") or "").strip():
        if pin_in == t_obj["pin_firma"].strip():
            return True, "PIN de firma verificado.", firma_oficial
        return False, "❌ PIN incorrecto para el técnico seleccionado. Verifica tu clave personal de 4 dígitos.", ""

    # 2. Usuario del portal explícitamente vinculado
    if t_obj and (t_obj.get("usuario_vinculado") or "").strip():
        u_vinc = t_obj["usuario_vinculado"].strip()
        if authenticate_user(u_vinc, pin_in):
            return True, f"PIN verificado con usuario @{u_vinc}.", firma_oficial
        return False, f"❌ PIN incorrecto para **{t_obj['nombre']}** (`@{u_vinc}`). No se permite firmar por otro técnico.", ""

    # 3. Coincidencia automática por nombre exacto en tabla users
    users_all = get_all_users()
    u_match = next((u for u in users_all if (u.get("name") or "").strip().lower() == t_nom_l), None)
    if u_match:
        if authenticate_user(u_match["username"], pin_in):
            f_aut = construir_firma_digital_tecnico(
                tecnico_nombre,
                tecnico_obj={**(t_obj or {"nombre": tecnico_nombre}), "usuario_vinculado": u_match["username"]},
                session_user=session_user,
            )
            return True, f"PIN verificado con usuario @{u_match['username']}.", f_aut
        return False, f"❌ PIN incorrecto para **{tecnico_nombre}** (`@{u_match['username']}`).", ""

    # 4. Si el técnico seleccionado es el usuario en sesión (ej. Admin Principal)
    if session_user and (session_user.get("name") or "").strip().lower() == t_nom_l:
        if authenticate_user(session_user["username"], pin_in):
            return True, "Credencial de sesión verificada.", firma_oficial
        return False, "❌ PIN / contraseña incorrecta para tu usuario actual.", ""

    # 5. Sin PIN ni usuario vinculado: bloquear y guiar al Admin
    return (
        False,
        f"⚠️ **{tecnico_nombre}** aún no tiene un **PIN de 4 dígitos** ni un **Usuario vinculado** configurado. "
        "Un Administrador puede asignarlo en segundos desde la sub-pestaña **🛠️ Plantillas y Documentos → 🔐 Credenciales de Firma**.",
        "",
    )


def add_certificacion_tecnico(tecnico_id, nombre_cert, fecha_vencimiento, entidad=""):
    nom_c = (nombre_cert or "").strip()
    if not nom_c:
        return False, "Ingresa el nombre de la certificación o curso PRL."
    tecs = get_tecnicos_planta(solo_activos=False)
    t_obj = next((t for t in tecs if int(t["id"]) == int(tecnico_id)), None)
    if not t_obj:
        return False, "No se encontró el técnico."
    certs = list(t_obj.get("certificaciones") or [])
    certs.append({
        "nombre": nom_c,
        "vencimiento": str(fecha_vencimiento)[:10],
        "entidad": (entidad or "").strip(),
    })
    return save_tecnico_planta(
        t_obj["nombre"], t_obj["especialidad"], t_obj["turno"], t_obj["activo"],
        t_obj.get("ausencias") or [], tecnico_id=t_obj["id"], certificaciones=certs
    )


def delete_certificacion_tecnico(tecnico_id, idx_cert):
    tecs = get_tecnicos_planta(solo_activos=False)
    t_obj = next((t for t in tecs if int(t["id"]) == int(tecnico_id)), None)
    if not t_obj:
        return False, "No se encontró el técnico."
    certs = list(t_obj.get("certificaciones") or [])
    if 0 <= int(idx_cert) < len(certs):
        certs.pop(int(idx_cert))
    return save_tecnico_planta(
        t_obj["nombre"], t_obj["especialidad"], t_obj["turno"], t_obj["activo"],
        t_obj.get("ausencias") or [], tecnico_id=t_obj["id"], certificaciones=certs
    )


def add_ausencia_tecnico(tecnico_id, fecha_desde, fecha_hasta, motivo="Vacaciones / Permiso"):
    tecs = get_tecnicos_planta(solo_activos=False)
    t_obj = next((t for t in tecs if int(t["id"]) == int(tecnico_id)), None)
    if not t_obj:
        return False, "No se encontró el técnico."
    f1 = str(fecha_desde)[:10]
    f2 = str(fecha_hasta)[:10]
    if f2 < f1:
        f1, f2 = f2, f1
    aus = list(t_obj.get("ausencias") or [])
    aus.append({"desde": f1, "hasta": f2, "motivo": (motivo or "Ausencia").strip()})
    return save_tecnico_planta(
        t_obj["nombre"], t_obj["especialidad"], t_obj["turno"], t_obj["activo"], aus, tecnico_id=t_obj["id"]
    )


def delete_ausencia_tecnico(tecnico_id, idx_ausencia):
    tecs = get_tecnicos_planta(solo_activos=False)
    t_obj = next((t for t in tecs if int(t["id"]) == int(tecnico_id)), None)
    if not t_obj:
        return False, "No se encontró el técnico."
    aus = list(t_obj.get("ausencias") or [])
    if 0 <= int(idx_ausencia) < len(aus):
        aus.pop(int(idx_ausencia))
    return save_tecnico_planta(
        t_obj["nombre"], t_obj["especialidad"], t_obj["turno"], t_obj["activo"], aus, tecnico_id=t_obj["id"]
    )


def delete_tecnico_planta(tecnico_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM tecnicos_planta WHERE id = {ph}", (int(tecnico_id),))
    conn.commit()
    conn.close()
    return True


def _tecnico_esta_ausente(tec_obj, fecha_iso):
    for a in (tec_obj.get("ausencias") or []):
        if isinstance(a, str):
            if a[:10] == fecha_iso:
                return True
        elif isinstance(a, dict):
            d1 = str(a.get("desde") or "")[:10]
            d2 = str(a.get("hasta") or d1)[:10]
            if d1 and d1 <= fecha_iso <= d2:
                return True
    return False


def inferir_especialidad_equipo(item):
    """Infiere la especialidad técnica ideal a partir de disciplina, área, equipo y sala."""
    blob = _norm_txt_plan(
        f"{item.get('disciplina', '')} {item.get('equipo', '')} {item.get('area', '')} {item.get('sala', '')}"
    )
    if any(w in blob for w in ("electric", "tablero", "transformador", "generador", "ups", "subestacion", "breaker", "variador", "motor")):
        return "Eléctrica"
    if any(w in blob for w in ("instrument", "balanza", "hplc", "espectro", "calibrac", "sensor", "phmetro", "microscop", "disolutor", "cabina", "flujo laminar")):
        return "Instrumentación"
    if any(w in blob for w in ("hvac", "chiller", "caldera", "aire acond", "uma", "refriger", "vapor", "servicios industriales", "autoclave", "horno", "camara")):
        return "HVAC / Servicios"
    if any(w in blob for w in ("bomba", "compresor", "tableteadora", "blister", "estuchadora", "llenadora", "mezclador", "granulador", "marmita", "montacargas", "banda", "etiquetadora", "recubridora", "mecan")):
        return "Mecánica"
    return "Multidisciplinario"


def generar_propuesta_agenda_mes_inteligente(
    anio,
    mes,
    bloqueos_prod=None,
    num_tecnicos=DEFAULT_TECNICOS_SIMULTANEOS,
    permitir_fines_semana=True,
    respetar_almuerzo=True,
    bloquear_por_sala=False,
    duraciones_pm=None,
    solo_sin_fecha=False,
    priorizar_fds_mayores=False,
    usar_tecnicos_reales=True,
):
    """
    Motor mejorado de autoprogramación que asigna técnicos reales según su especialidad
    y salta automáticamente días de vacaciones/ausencias, respetando el cruce con Producción.
    """
    tecs_reales = get_tecnicos_planta(solo_activos=True) if usar_tecnicos_reales else []
    if not tecs_reales:
        return generar_propuesta_agenda_mes(
            anio=anio,
            mes=mes,
            bloqueos_prod=bloqueos_prod,
            num_tecnicos=num_tecnicos,
            permitir_fines_semana=permitir_fines_semana,
            respetar_almuerzo=respetar_almuerzo,
            bloquear_por_sala=bloquear_por_sala,
            duraciones_pm=duraciones_pm,
            solo_sin_fecha=solo_sin_fecha,
            priorizar_fds_mayores=priorizar_fds_mayores,
        )

    anio_int = int(str(anio).strip())
    mes_num = mes_a_numero(mes)
    ultimo_dia = calendar.monthrange(anio_int, mes_num)[1]
    n_tecs = len(tecs_reales)

    items_mes = get_plan_items(str(anio_int), mes)
    if not items_mes:
        return {"ok": False, "error": f"No hay equipos programados en el Plan de Mantenimiento para {mes} {anio_int}."}

    bloqueos = list(bloqueos_prod) if bloqueos_prod is not None else get_produccion_bloqueos(str(anio_int), mes)
    dias_lv, dias_fds = [], []
    for d in range(1, ultimo_dia + 1):
        dt = date(anio_int, mes_num, d)
        (dias_lv if dt.weekday() < 5 else dias_fds).append(dt.strftime("%Y-%m-%d"))

    bloqueos_por_fecha = {}
    for b in bloqueos:
        if b.get("fecha"):
            bloqueos_por_fecha.setdefault(b["fecha"], []).append(b)

    tech_busy = {}       # (fecha, tech_idx_0) -> list[(s1, s2)]
    tech_day_hours = {}
    day_task_count = {}
    day_hours_sum = {}
    eq_busy = {}

    def _eq_sig(it):
        return (
            (it.get("codigo_equipo") or "").strip().lower(),
            _norm_txt_plan(it.get("equipo", "")),
            _norm_txt_plan(it.get("area", "")),
        )

    def _reg_occ(fecha, t_i, segs, dur_h, eq_s):
        tech_busy.setdefault((fecha, t_i), []).extend(segs)
        eq_busy.setdefault((fecha, eq_s), []).extend(segs)
        day_task_count[fecha] = day_task_count.get(fecha, 0) + 1
        day_hours_sum[fecha] = day_hours_sum.get(fecha, 0.0) + dur_h
        tech_day_hours[(fecha, t_i)] = tech_day_hours.get((fecha, t_i), 0.0) + dur_h

    asignaciones = {}
    por_agendar = []
    for it in items_mes:
        dur_h = _estimar_duracion_item(it, duraciones_pm)
        ya_tiene_fecha = bool((it.get("fecha_programada") or "").strip() and (it.get("hora_inicio") or "").strip())
        mantener = (it.get("estado") == "Ejecutado" and ya_tiene_fecha) or (solo_sin_fecha and ya_tiene_fecha)
        if mantener:
            f_prev = it["fecha_programada"]
            h1_f = _hora_str_a_float(it["hora_inicio"], 8.0)
            h2_f = _hora_str_a_float(it["hora_fin"], min(17.0, h1_f + dur_h))
            t_slot = (it.get("tecnico_slot") or tecs_reales[0]["nombre"]).strip()
            t_i = next((idx for idx, t in enumerate(tecs_reales) if t["nombre"].lower() in t_slot.lower()), 0)
            _reg_occ(f_prev, t_i, [(h1_f, h2_f)], max(0.5, h2_f - h1_f), _eq_sig(it))
            asignaciones[it["id"]] = {
                "item": it, "id": it["id"], "fecha_programada": f_prev,
                "hora_inicio": it["hora_inicio"], "hora_fin": it["hora_fin"],
                "duracion_hrs": float(it.get("duracion_hrs") or dur_h),
                "es_fin_de_semana": int(it.get("es_fin_de_semana") or 0),
                "estado_agenda": it.get("estado_agenda") or "Agendado",
                "tecnico_slot": t_slot,
                "nota_agenda": it.get("nota_agenda") or "Conservado sin cambios",
            }
        else:
            por_agendar.append((it, dur_h))

    def _libre_prod(it, fecha, segs):
        for b in bloqueos_por_fecha.get(fecha, []):
            if not _bloqueo_aplica_a_equipo(b, it, bloquear_por_sala=bloquear_por_sala):
                continue
            bh1 = _hora_str_a_float(b.get("hora_inicio"), 8.0)
            bh2 = _hora_str_a_float(b.get("hora_fin"), 17.0)
            for s1, s2 in segs:
                if _intervalos_se_solapan(s1, s2, bh1, bh2):
                    return False
        return True

    def _dias_libres_lv(it, dur_h):
        cands = _candidatos_horarios_dia(dur_h, respetar_almuerzo=respetar_almuerzo)
        return sum(1 for f in dias_lv if any(_libre_prod(it, f, segs) for _, _, segs in cands))

    orden_trabajo = sorted(
        [(_dias_libres_lv(it, dur_h), -dur_h, it["area"], it["equipo"], it, dur_h) for it, dur_h in por_agendar],
        key=lambda x: (x[0], x[1], x[2], x[3])
    )

    def _buscar_mejor_slot_real(it, dur_h, dias_cands):
        cands_h = _candidatos_horarios_dia(dur_h, respetar_almuerzo=respetar_almuerzo)
        eq_s = _eq_sig(it)
        esp_req = inferir_especialidad_equipo(it)
        mejor = None
        for f_iso in dias_cands:
            eq_intv = eq_busy.get((f_iso, eq_s), [])
            for h1, h2, segs in cands_h:
                if not _libre_prod(it, f_iso, segs):
                    continue
                if any(_intervalos_se_solapan(s1, s2, e1, e2) for s1, s2 in segs for e1, e2 in eq_intv):
                    continue
                for t_i, t_obj in enumerate(tecs_reales):
                    if _tecnico_esta_ausente(t_obj, f_iso):
                        continue
                    t_intv = tech_busy.get((f_iso, t_i), [])
                    if any(_intervalos_se_solapan(s1, s2, b1, b2) for s1, s2 in segs for b1, b2 in t_intv):
                        continue
                    # 0 = especialidad exacta, 1 = multidisciplinario, 2 = apoyo de otra especialidad
                    esp_t = t_obj["especialidad"]
                    if esp_t == esp_req:
                        pen_esp = 0
                    elif esp_t == "Multidisciplinario" or esp_req == "Multidisciplinario":
                        pen_esp = 1
                    else:
                        pen_esp = 2
                    score = (
                        pen_esp,
                        day_task_count.get(f_iso, 0),
                        round(day_hours_sum.get(f_iso, 0.0), 1),
                        round(tech_day_hours.get((f_iso, t_i), 0.0), 1),
                        f_iso,
                        h1,
                        t_i,
                    )
                    if mejor is None or score < mejor[0]:
                        mejor = (score, f_iso, h1, h2, segs, t_i, esp_req, pen_esp)
        return mejor

    cnt_lv = cnt_fds = cnt_sin = 0
    for n_lv, _, _, _, it, dur_h in orden_trabajo:
        cods_it = [p.strip().upper() for p in str(it.get("codigo_frec") or "").split("+") if p.strip()]
        es_mayor_o_serv = ("A" in cods_it or "S" in cods_it or "servicio" in _norm_txt_plan(it.get("area", "")))
        if priorizar_fds_mayores and permitir_fines_semana and es_mayor_o_serv:
            grupos = [(dias_fds, True), (dias_lv, False)]
        elif permitir_fines_semana:
            grupos = [(dias_lv, False), (dias_fds, True)]
        else:
            grupos = [(dias_lv, False)]

        sel = None
        es_fds_sel = False
        for gd, flag_fds in grupos:
            r_sl = _buscar_mejor_slot_real(it, dur_h, gd)
            if r_sl is not None:
                sel = r_sl
                es_fds_sel = flag_fds
                break

        if sel is not None:
            _, f_sel, h1_sel, h2_sel, segs_sel, t_i_sel, esp_req, pen_esp = sel
            t_obj_sel = tecs_reales[t_i_sel]
            _reg_occ(f_sel, t_i_sel, segs_sel, dur_h, _eq_sig(it))
            if es_fds_sel:
                cnt_fds += 1
                est_ag = "Fin de semana"
            else:
                cnt_lv += 1
                est_ag = "Agendado"
            tag_esp = f"Especialidad {t_obj_sel['especialidad']}" if pen_esp == 0 else f"Apoyo {t_obj_sel['especialidad']} (req. {esp_req})"
            nota = f"Asignado por especialidad ({tag_esp})" + (" • Fin de semana" if es_fds_sel else " • L–V")
            asignaciones[it["id"]] = {
                "item": it, "id": it["id"],
                "fecha_programada": f_sel,
                "hora_inicio": _float_a_hora_str(h1_sel),
                "hora_fin": _float_a_hora_str(h2_sel),
                "duracion_hrs": dur_h,
                "es_fin_de_semana": 1 if es_fds_sel else 0,
                "estado_agenda": est_ag,
                "tecnico_slot": t_obj_sel["nombre"],
                "nota_agenda": nota,
            }
        else:
            cnt_sin += 1
            asignaciones[it["id"]] = {
                "item": it, "id": it["id"],
                "fecha_programada": "", "hora_inicio": "", "hora_fin": "",
                "duracion_hrs": dur_h, "es_fin_de_semana": 0,
                "estado_agenda": "Sin disponibilidad", "tecnico_slot": "",
                "nota_agenda": "Sin disponibilidad por Producción, ausencias o capacidad técnica agotada",
            }

    lista_final = sorted(
        list(asignaciones.values()),
        key=lambda x: (0 if x["fecha_programada"] else 1, x["fecha_programada"] or "9999-99-99", x["hora_inicio"] or "99:99")
    )
    return {
        "ok": True,
        "anio": str(anio_int),
        "mes": mes,
        "num_tecnicos": n_tecs,
        "bloqueos_prod": bloqueos,
        "asignaciones": lista_final,
        "stats": {
            "total": len(lista_final),
            "agendados_lv": cnt_lv,
            "agendados_fds": cnt_fds,
            "sin_disponibilidad": cnt_sin,
            "conservados": len(lista_final) - (cnt_lv + cnt_fds + cnt_sin),
            "max_pms_en_un_dia": max(day_task_count.values()) if day_task_count else 0,
            "dias_usados": len(day_task_count),
        }
    }


# ==============================================================================
# AUTONOMÍA COMPLETA: HANDOVER DIGITAL + SOLICITUDES DE CAMBIO DE PRODUCCIÓN
# ==============================================================================

def _diff_horas_iso(ts1, ts2):
    if not ts1 or not ts2:
        return 0.0
    try:
        d1 = datetime.strptime(ts1[:19], "%Y-%m-%d %H:%M:%S")
        d2 = datetime.strptime(ts2[:19], "%Y-%m-%d %H:%M:%S")
        return max(0.0, round((d2 - d1).total_seconds() / 3600.0, 2))
    except Exception:
        return 0.0


def actualizar_handover_plan_item(item_id, nuevo_estado_handover, usuario_nombre=""):
    """
    Actualiza el estado de Handover Digital Producción <-> Mantenimiento:
      Programado -> Entregado por Producción -> LOTO / En intervención -> Liberado a Producción -> Verificado
    Calcula automáticamente horas de espera por Producción y tiempo real de ejecución.
    """
    if nuevo_estado_handover not in ESTADOS_HANDOVER:
        return False, "Estado de handover inválido."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "No se encontró el equipo en el Plan."
    cols = [desc[0] for desc in c.description]
    it = dict(zip(cols, row))

    now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ts_ent = it.get("ts_entregado") or ""
    ts_loto = it.get("ts_inicio_loto") or ""
    ts_lib = it.get("ts_liberado") or ""
    ts_ver = it.get("ts_verificado") or ""
    esp_hrs = float(it.get("espera_prod_hrs") or 0.0)
    ej_hrs = float(it.get("ejecucion_real_hrs") or 0.0)

    if nuevo_estado_handover == "Entregado por Producción":
        ts_ent = now_ts
        # Medir retraso respecto a la hora programada si ya había fecha/hora
        f_p = (it.get("fecha_programada") or "").strip()[:10]
        h_p = (it.get("hora_inicio") or "").strip()[:5]
        if f_p and h_p:
            try:
                dt_prog = datetime.strptime(f"{f_p} {h_p}:00", "%Y-%m-%d %H:%M:%S")
                diff_p = (datetime.now() - dt_prog).total_seconds() / 3600.0
                if 0.0 < diff_p <= 72.0:
                    esp_hrs = round(diff_p, 2)
            except Exception:
                pass
    elif nuevo_estado_handover == "LOTO / En intervención":
        ts_loto = now_ts
        if ts_ent and esp_hrs == 0.0:
            esp_hrs = _diff_horas_iso(ts_ent, ts_loto)
    elif nuevo_estado_handover == "Liberado a Producción":
        ts_lib = now_ts
        if ts_loto:
            ej_hrs = _diff_horas_iso(ts_loto, ts_lib)
        elif ts_ent:
            ej_hrs = _diff_horas_iso(ts_ent, ts_lib)
    elif nuevo_estado_handover == "Verificado":
        ts_ver = now_ts
        if not ts_lib:
            ts_lib = now_ts

    nota_prev = (it.get("nota_agenda") or "").strip()
    tag_u = f" [{nuevo_estado_handover} por {usuario_nombre} @ {now_ts[11:16]}]" if usuario_nombre else ""
    nota_upd = (nota_prev + tag_u)[-240:] if tag_u else nota_prev

    c.execute(f"""
        UPDATE plan_mantenimiento_items
        SET estado_handover = {ph},
            ts_entregado = {ph},
            ts_inicio_loto = {ph},
            ts_liberado = {ph},
            ts_verificado = {ph},
            espera_prod_hrs = {ph},
            ejecucion_real_hrs = {ph},
            nota_agenda = {ph}
        WHERE id = {ph}
    """, (
        nuevo_estado_handover, ts_ent, ts_loto, ts_lib, ts_ver,
        esp_hrs, ej_hrs, nota_upd, int(item_id)
    ))
    conn.commit()
    conn.close()
    return True, f"'{it['equipo']}' actualizado a: {nuevo_estado_handover}."


def crear_solicitud_cambio_pm(plan_item_id, solicitante, departamento, motivo):
    mot = (motivo or "").strip()
    if not mot:
        return False, "Indica el motivo o pedido urgente del cliente para solicitar el cambio."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(plan_item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "No se encontró el equipo en el Plan."
    cols = [desc[0] for desc in c.description]
    it = dict(zip(cols, row))

    c.execute(
        f"SELECT COUNT(*) FROM solicitudes_cambio_pm WHERE plan_item_id = {ph} AND estado = 'Pendiente'",
        (int(plan_item_id),)
    )
    if c.fetchone()[0] > 0:
        conn.close()
        return False, "Ya existe una solicitud de cambio pendiente para este equipo."

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    h_act = f"{it.get('hora_inicio','')}–{it.get('hora_fin','')}" if it.get("hora_inicio") else ""
    c.execute(f"""
        INSERT INTO solicitudes_cambio_pm (
            plan_item_id, anio, mes, equipo, codigo_equipo, area,
            fecha_actual, hora_actual, solicitante, departamento, motivo,
            estado, fecha_creacion
        ) VALUES ({', '.join([ph]*13)})
    """, (
        int(plan_item_id), str(it["anio"]), it["mes"], it["equipo"], it.get("codigo_equipo", ""),
        it["area"], it.get("fecha_programada", ""), h_act,
        solicitante, departamento, mot, "Pendiente", now_s
    ))
    conn.commit()
    conn.close()
    registrar_alerta_automatica(
        tipo="Cambio Producción",
        severidad="Alta",
        titulo=f"Producción solicita mover {it['equipo']}",
        detalle=f"{solicitante} ({departamento}): {mot}",
        referencia=f"PM-{plan_item_id}"
    )
    return True, f"Solicitud enviada a Mantenimiento para reubicar '{it['equipo']}'."


def get_solicitudes_cambio_pm(anio=None, mes=None, estado=None):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds, params = [], []
    if anio:
        conds.append(f"anio = {ph}"); params.append(str(anio))
    if mes:
        conds.append(f"mes = {ph}"); params.append(mes)
    if estado:
        conds.append(f"estado = {ph}"); params.append(estado)
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    c.execute(f"SELECT * FROM solicitudes_cambio_pm {where} ORDER BY id DESC", tuple(params))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def resolver_solicitud_cambio_pm(solicitud_id, accion, resuelto_por, slot_nuevo=None, bloquear_fecha_anterior=True):
    """Aprueba (moviendo el equipo al slot disponible y bloqueando fecha anterior) o rechaza una solicitud de Producción."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM solicitudes_cambio_pm WHERE id = {ph}", (int(solicitud_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Solicitud no encontrada."
    cols = [desc[0] for desc in c.description]
    sol = dict(zip(cols, row))
    conn.close()

    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    if accion == "Aprobar":
        if not slot_nuevo:
            return False, "Selecciona una nueva fecha disponible para aprobar el cambio."
        ok_m, msg_m = mover_plan_item_a_slot_disponible(
            item_id=sol["plan_item_id"],
            nueva_fecha=slot_nuevo["fecha"],
            nueva_hora_ini=slot_nuevo["hora_inicio"],
            nueva_hora_fin=slot_nuevo["hora_fin"],
            nuevo_tecnico_slot=slot_nuevo.get("tecnico_sugerido") or "Técnico 1",
            motivo=f"Solicitud Producción ({sol['solicitante']}): {sol['motivo']}",
            bloquear_fecha_anterior_prod=bloquear_fecha_anterior,
            bloqueo_dia_completo=True,
        )
        if not ok_m:
            return False, msg_m
        nueva_tag = f"{formatear_fecha_corta_es(slot_nuevo['fecha'])} {slot_nuevo['hora_inicio']}–{slot_nuevo['hora_fin']}"
        est_final = "Aprobada"
        msg_final = f"Solicitud aprobada: {msg_m}"
    else:
        nueva_tag = "Mantiene fecha original"
        est_final = "Rechazada"
        msg_final = f"Solicitud rechazada; '{sol['equipo']}' mantiene su fecha original."

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        UPDATE solicitudes_cambio_pm
        SET estado = {ph}, fecha_resolucion = {ph}, resuelto_por = {ph}, nueva_fecha_asignada = {ph}
        WHERE id = {ph}
    """, (est_final, now_s, resuelto_por, nueva_tag, int(solicitud_id)))
    conn.commit()
    conn.close()
    return True, msg_final


# ==============================================================================
# AUTONOMÍA COMPLETA: GENERACIÓN AUTOMÁTICA DE OTs + CHECKLISTS DIGITALES PM
# ==============================================================================

def _ensure_plantillas_cols_once(conn, c, db_type):
    """Asegura que checklist_plantillas tenga las columnas de alcance por área/equipo incluso si el servidor no reinició cache_resource."""
    try:
        _migrar_columnas_checklists(c, db_type)
        conn.commit()
    except Exception:
        pass


def _normalizar_reglas_iot_lista(reglas_raw, n_items=None):
    """Normaliza la lista de reglas IoT por punto de una plantilla de checklist."""
    if isinstance(reglas_raw, str):
        try:
            reglas_raw = json.loads(reglas_raw or "[]")
        except Exception:
            reglas_raw = []
    if not isinstance(reglas_raw, list):
        return []
    out = []
    seen = set()
    for r in reglas_raw:
        if not isinstance(r, dict):
            continue
        try:
            idx = int(r.get("idx"))
        except Exception:
            continue
        if idx < 0 or (n_items is not None and idx >= n_items) or idx in seen:
            continue
        seen.add(idx)
        modo = str(r.get("modo") or "manual").strip().lower()
        if modo not in MODOS_PUNTO_CHECKLIST:
            modo = "manual"
        met = str(r.get("metrica") or "").strip()
        if met not in METRICAS_IOT_CHECKLIST:
            met = ""
        if not met:
            modo = "manual"
        u_cust = r.get("umbrales_custom") if isinstance(r.get("umbrales_custom"), dict) else {}
        u_clean = {}
        for uk in ("min_ok", "max_ok", "min_obs", "max_obs"):
            if u_cust.get(uk) is not None and str(u_cust.get(uk)).strip() != "":
                try:
                    u_clean[uk] = float(u_cust[uk])
                except Exception:
                    pass
        out.append({
            "idx": idx,
            "modo": modo,
            "metrica": met,
            "usar_umbrales_perfil": bool(r.get("usar_umbrales_perfil", True)),
            "umbrales_custom": u_clean,
        })
    out.sort(key=lambda x: x["idx"])
    return out


def get_checklist_plantillas(tipo_inspeccion=None):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    sql_cols = "id, clave_perfil, frecuencia, titulo, items_json, tipo_inspeccion, documento_ref, area_asignada, equipo_asignado, codigo_equipo_asignado, reglas_iot_json"
    try:
        if tipo_inspeccion and tipo_inspeccion != "Todos":
            c.execute(
                f"SELECT {sql_cols} FROM checklist_plantillas WHERE tipo_inspeccion = {ph} ORDER BY equipo_asignado DESC, clave_perfil ASC, id ASC",
                (tipo_inspeccion,)
            )
        else:
            c.execute(f"SELECT {sql_cols} FROM checklist_plantillas ORDER BY tipo_inspeccion ASC, equipo_asignado DESC, clave_perfil ASC, id ASC")
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_plantillas_cols_once(conn, c, db_type)
        if tipo_inspeccion and tipo_inspeccion != "Todos":
            c.execute(
                f"SELECT {sql_cols} FROM checklist_plantillas WHERE tipo_inspeccion = {ph} ORDER BY equipo_asignado DESC, clave_perfil ASC, id ASC",
                (tipo_inspeccion,)
            )
        else:
            c.execute(f"SELECT {sql_cols} FROM checklist_plantillas ORDER BY tipo_inspeccion ASC, equipo_asignado DESC, clave_perfil ASC, id ASC")

    rows = []
    for r in c.fetchall():
        try:
            its = json.loads(r[4] or "[]")
        except Exception:
            its = []
        reglas_iot = _normalizar_reglas_iot_lista(r[10] if len(r) > 10 else "[]", n_items=len(its))
        rows.append({
            "id": r[0],
            "clave_perfil": r[1],
            "frecuencia": r[2],
            "titulo": r[3],
            "items": its,
            "tipo_inspeccion": (r[5] or "Preventivo").strip() or "Preventivo",
            "documento_ref": (r[6] or "").strip(),
            "area_asignada": (r[7] or "").strip(),
            "equipo_asignado": (r[8] or "").strip(),
            "codigo_equipo_asignado": (r[9] or "").strip(),
            "reglas_iot": reglas_iot,
        })
    conn.close()
    return rows


def save_checklist_plantilla(
    clave_perfil,
    titulo,
    items_lista,
    frecuencia="ALL",
    plantilla_id=None,
    tipo_inspeccion="Preventivo",
    documento_ref="",
    area_asignada="",
    equipo_asignado="",
    codigo_equipo_asignado="",
    reglas_iot=None,
):
    its_clean = [str(x).strip() for x in (items_lista or []) if str(x).strip()]
    if not (titulo or "").strip() or not its_clean:
        return False, "Ingresa un título y al menos una tarea para el checklist."
    t_insp = tipo_inspeccion if tipo_inspeccion in TIPOS_INSPECCION_CHECKLIST else "Preventivo"
    doc_r = (documento_ref or "").strip()
    area_a = (area_asignada or "").strip()
    eq_a = (equipo_asignado or "").strip()
    cod_a = (codigo_equipo_asignado or "").strip()
    reglas_clean = _normalizar_reglas_iot_lista(reglas_iot, n_items=len(its_clean)) if reglas_iot is not None else None
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    def _exec_save():
        if plantilla_id is not None:
            if reglas_clean is not None:
                c.execute(f"""
                    UPDATE checklist_plantillas
                    SET clave_perfil = {ph}, frecuencia = {ph}, titulo = {ph}, items_json = {ph},
                        tipo_inspeccion = {ph}, documento_ref = {ph},
                        area_asignada = {ph}, equipo_asignado = {ph}, codigo_equipo_asignado = {ph},
                        reglas_iot_json = {ph}
                    WHERE id = {ph}
                """, (
                    clave_perfil, frecuencia, titulo.strip(), json.dumps(its_clean, ensure_ascii=False),
                    t_insp, doc_r, area_a, eq_a, cod_a,
                    json.dumps(reglas_clean, ensure_ascii=False), int(plantilla_id)
                ))
            else:
                c.execute(f"""
                    UPDATE checklist_plantillas
                    SET clave_perfil = {ph}, frecuencia = {ph}, titulo = {ph}, items_json = {ph},
                        tipo_inspeccion = {ph}, documento_ref = {ph},
                        area_asignada = {ph}, equipo_asignado = {ph}, codigo_equipo_asignado = {ph}
                    WHERE id = {ph}
                """, (
                    clave_perfil, frecuencia, titulo.strip(), json.dumps(its_clean, ensure_ascii=False),
                    t_insp, doc_r, area_a, eq_a, cod_a, int(plantilla_id)
                ))
        else:
            reglas_ins = reglas_clean if reglas_clean is not None else []
            c.execute(f"""
                INSERT INTO checklist_plantillas (
                    clave_perfil, frecuencia, titulo, items_json, tipo_inspeccion, documento_ref,
                    area_asignada, equipo_asignado, codigo_equipo_asignado, reglas_iot_json
                )
                VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
            """, (
                clave_perfil, frecuencia, titulo.strip(), json.dumps(its_clean, ensure_ascii=False),
                t_insp, doc_r, area_a, eq_a, cod_a, json.dumps(reglas_ins, ensure_ascii=False)
            ))

    try:
        _exec_save()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_plantillas_cols_once(conn, c, db_type)
        _exec_save()

    conn.commit()
    conn.close()
    alcance_txt = f" — Equipo: {eq_a}" if eq_a else f" — Perfil: {clave_perfil}"
    return True, f"Plantilla '{titulo.strip()}' ({t_insp}{alcance_txt}) guardada correctamente."


def delete_checklist_plantilla(plantilla_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM checklist_plantillas WHERE id = {ph}", (int(plantilla_id),))
    conn.commit()
    conn.close()
    return True


def _es_plantilla_especifica_equipo(tpl, area, equipo, codigo_equipo):
    """Retorna True si la plantilla está asignada específicamente a ese equipo concreto."""
    t_eq = (tpl.get("equipo_asignado") or "").strip().lower()
    t_cod = (tpl.get("codigo_equipo_asignado") or "").strip().lower()
    t_area = (tpl.get("area_asignada") or "").strip().lower()
    if not t_eq and not t_cod:
        return False
    i_eq = (equipo or "").strip().lower()
    i_cod = (codigo_equipo or "").strip().lower()
    i_area = (area or "").strip().lower()
    if t_cod and i_cod and t_cod == i_cod:
        return True
    if t_eq and i_eq and t_eq == i_eq and (not t_area or not i_area or t_area == i_area):
        return True
    return False


def obtener_checklist_para_item(plan_item):
    """
    Selecciona la mejor plantilla preventiva para un equipo usando herencia en 2 niveles:
      1) Plantilla específica asignada a este equipo (+ frecuencia coincidente, luego ALL/cualquiera)
      2) Plantilla reutilizable por familia/perfil del equipo (+ frecuencia coincidente, luego ALL/cualquiera)
      3) Respaldo general ('motor')
    """
    plantillas = get_checklist_plantillas(tipo_inspeccion="Preventivo")
    if not plantillas:
        plantillas = get_checklist_plantillas()

    cfg = get_config()
    perfil_eq = ""
    i_area = (plan_item.get("area") or "").strip()
    i_eq = (plan_item.get("equipo") or "").strip()
    i_cod = (plan_item.get("codigo_equipo") or "").strip()

    for eq in cfg.get("equiposPorArea", {}).get(i_area, []):
        if (i_cod and (eq.get("codigo") or "").strip().lower() == i_cod.lower()) or (eq.get("nombre") or "").strip().lower() == i_eq.lower():
            perfil_eq = (eq.get("perfil") or "").strip().lower()
            break

    if not perfil_eq:
        blob = _norm_txt_plan(f"{i_eq} {i_area}")
        if "caldera" in blob:
            perfil_eq = "caldera"
        elif "compresor" in blob:
            perfil_eq = "compresor"
        elif "generador" in blob or "planta elect" in blob:
            perfil_eq = "generador"
        elif "chiller" in blob or "hvac" in blob or "aire" in blob:
            perfil_eq = "chiller"
        elif "vfd" in blob or "variador" in blob or "inversor" in blob:
            perfil_eq = "motor_vfd"
        elif "bomba" in blob:
            perfil_eq = "bomba"
        elif any(w in blob for w in ("tableteadora", "autoclave", "balanza", "cabina", "hplc", "blister", "estuchadora", "esteril", "sala limpia")):
            perfil_eq = "farmaceutica"
        else:
            perfil_eq = "motor"

    cods_it = [p.strip().upper() for p in str(plan_item.get("codigo_frec") or "").split("+") if p.strip()]

    # Nivel 1: Plantilla específica para este equipo exacto
    esp_list = [t for t in plantillas if _es_plantilla_especifica_equipo(t, i_area, i_eq, i_cod)]
    for tpl in esp_list:
        if (tpl.get("frecuencia") or "").strip().upper() in cods_it:
            return tpl
    for tpl in esp_list:
        if (tpl.get("frecuencia") or "ALL").strip().upper() == "ALL":
            return tpl
    if esp_list:
        return esp_list[0]

    # Nivel 2: Plantillas reutilizables por familia/perfil (excluyendo las atadas a otro equipo específico)
    fam_list = [t for t in plantillas if not (t.get("equipo_asignado") or "").strip() and not (t.get("codigo_equipo_asignado") or "").strip()]
    for tpl in fam_list:
        if (tpl.get("clave_perfil") or "").strip().lower() == perfil_eq and (tpl.get("frecuencia") or "").strip().upper() in cods_it:
            return tpl
    for tpl in fam_list:
        if (tpl.get("clave_perfil") or "").strip().lower() == perfil_eq:
            return tpl

    # Nivel 3: Respaldo general motor / primera disponible
    for tpl in fam_list:
        if (tpl.get("clave_perfil") or "").strip().lower() == "motor":
            return tpl
    return plantillas[0] if plantillas else {"titulo": "Checklist Preventivo General", "items": ["Inspección general", "Limpieza y lubricación", "Prueba de funcionamiento"]}


def generar_ots_preventivas_desde_agenda(anio, mes, solo_proximos_7_dias=False, creado_por="Sistema Automático"):
    """
    Convierte automáticamente las tareas preventivas agendadas y pendientes del mes en
    Órdenes de Trabajo (tickets Preventivos abiertos) sin duplicar tickets existentes.
    """
    items = get_plan_items(str(anio), mes)
    abiertos = get_tickets("Abierto")
    cerrados = get_tickets("Cerrado")
    todos_tkts = abiertos + cerrados

    hoy = date.today()
    limite_7 = hoy + timedelta(days=7)

    creados = []
    omitidos = 0
    for it in items:
        if it.get("estado") == "Ejecutado":
            continue
        f_prog = (it.get("fecha_programada") or "").strip()[:10]
        if solo_proximos_7_dias:
            if not f_prog:
                continue
            try:
                dt_f = datetime.strptime(f_prog, "%Y-%m-%d").date()
                if dt_f < hoy or dt_f > limite_7:
                    continue
            except Exception:
                continue

        # Evitar duplicados en el mismo año/mes/equipo
        ya_existe = any(
            str(t.get("anio")) == str(anio)
            and t.get("mes") == mes
            and t.get("tipo_tarea") == "Preventivo"
            and (
                (it.get("codigo_equipo") and (t.get("codigo_equipo") or "").lower() == it["codigo_equipo"].lower())
                or (t.get("equipo") or "").lower() == (it["equipo"] or "").lower()
            )
            for t in todos_tkts
        )
        if ya_existe:
            omitidos += 1
            continue

        code = get_next_ticket_code()
        now_t = datetime.now()
        f_txt = f"{formatear_fecha_corta_es(f_prog)} ({it.get('hora_inicio','')}–{it.get('hora_fin','')})" if f_prog else f"{mes} {anio}"
        tec_txt = f" • Asignado: {it['tecnico_slot']}" if it.get("tecnico_slot") else ""
        desc = f"[OT PREVENTIVA AUTO — {it.get('tipo_pm','Mensual')}] Programado: {f_txt}{tec_txt} (Plan #{it['id']})"
        ok, _ = create_ticket({
            "codigo": code,
            "anio": str(anio),
            "mes": mes,
            "fechaVisual": now_t.strftime("%d/%m/%Y"),
            "horaVisual": now_t.strftime("%I:%M %p").lstrip("0"),
            "area": it["area"],
            "sala": it.get("sala") or "Planta",
            "equipo": it["equipo"],
            "codigoEquipo": it.get("codigo_equipo", ""),
            "solicitante": f"{creado_por} (Plan PM)",
            "codigoEmpleado": "AUTO-PM",
            "origen": "Mantenimiento",
            "tipoTarea": "Preventivo",
            "descripcion": desc,
        })
        if ok:
            creados.append({"codigo": code, "equipo": it["equipo"], "fecha": f_txt})
            todos_tkts.append({
                "anio": str(anio), "mes": mes, "tipo_tarea": "Preventivo",
                "codigo_equipo": it.get("codigo_equipo", ""), "equipo": it["equipo"],
            })

    return {"creados": creados, "omitidos": omitidos}


def completar_checklist_pm(
    plan_item_id,
    tecnico,
    firma_digital,
    titulo_checklist,
    respuestas_lista,
    observaciones="",
    repuestos_usados=None,
    hora_inicio_str="08:00 AM",
    hora_fin_str="10:00 AM",
    tiempo_total_str="2h 0m",
    tiempo_dec=2.0,
):
    """
    Registra un Checklist Digital PM completado y firmado:
      1. Guarda la ejecución en checklist_ejecuciones (para auditoría y PDF).
      2. Descuenta del inventario los repuestos usados (si aplica).
      3. Cierra automáticamente el ticket preventivo abierto vinculado (si existe) o actualiza el plan a Ejecutado.
      4. Actualiza el handover a 'Liberado a Producción' y sincroniza PMP al instante.
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM plan_mantenimiento_items WHERE id = {ph}", (int(plan_item_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "No se encontró el equipo en el Plan.", None
    cols = [desc[0] for desc in c.description]
    it = dict(zip(cols, row))
    conn.close()

    repuestos_usados = repuestos_usados or []
    tiene_obs = any(r.get("estado") == "Observación" for r in (respuestas_lista or []))
    resultado = "Con observaciones" if tiene_obs else "Conforme"
    fecha_ej = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Buscar si ya existe un ticket preventivo abierto para cerrarlo automáticamente
    tkt_codigo = ""
    abiertos = get_tickets("Abierto")
    tkt_match = next((
        t for t in abiertos
        if str(t.get("anio")) == str(it["anio"])
        and t.get("mes") == it["mes"]
        and t.get("tipo_tarea") == "Preventivo"
        and (
            (it.get("codigo_equipo") and (t.get("codigo_equipo") or "").lower() == it["codigo_equipo"].lower())
            or (t.get("equipo") or "").lower() == (it["equipo"] or "").lower()
        )
    ), None)

    if tkt_match:
        tkt_codigo = tkt_match["codigo"]
        close_ticket({
            "codigo": tkt_codigo,
            "anio": tkt_match["anio"],
            "mes": tkt_match["mes"],
            "area": tkt_match["area"],
            "sala": tkt_match["sala"],
            "equipo": tkt_match["equipo"],
            "codigoEquipo": tkt_match["codigo_equipo"],
            "tipo": "Preventivo",
            "tipoFalla": "N/A",
            "tecnico": tecnico.strip(),
            "accionTomada": f"Checklist digital '{titulo_checklist}' ({resultado}). {observaciones}".strip(),
            "horaInicio": hora_inicio_str,
            "horaFin": hora_fin_str,
            "tiempoTotal": tiempo_total_str,
        }, float(tiempo_dec or 0.0))
    else:
        update_plan_item_estado(plan_item_id, "Ejecutado")

    # Descontar repuestos usados
    alertas_stock = []
    for rep in repuestos_usados:
        if float(rep.get("cantidad") or 0) > 0:
            ok_r, msg_r, bajo = registrar_consumo_repuesto(
                repuesto_id=rep["id"],
                cantidad=float(rep["cantidad"]),
                referencia_ot=tkt_codigo or f"PM-{plan_item_id}",
                equipo=it["equipo"],
                usuario=tecnico.strip(),
                nota=f"Consumo en PM {it.get('tipo_pm', '')}"
            )
            if ok_r and bajo:
                alertas_stock.append(msg_r)

    # Actualizar handover a Liberado a Producción si todavía no estaba Verificado
    if it.get("estado_handover") not in ("Liberado a Producción", "Verificado"):
        actualizar_handover_plan_item(plan_item_id, "Liberado a Producción", usuario_nombre=tecnico.strip())

    # Insertar registro auditable en checklist_ejecuciones
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO checklist_ejecuciones (
            plan_item_id, ticket_codigo, anio, mes, area, sala, codigo_equipo, equipo,
            tipo_pm, titulo_checklist, tecnico, firma_digital, fecha_ejecucion,
            resultado, observaciones, respuestas_json, repuestos_json
        ) VALUES ({', '.join([ph]*17)})
    """, (
        int(plan_item_id), tkt_codigo, str(it["anio"]), it["mes"], it["area"], it.get("sala", ""),
        it.get("codigo_equipo", ""), it["equipo"], it.get("tipo_pm", ""), titulo_checklist,
        tecnico.strip(), (firma_digital or tecnico).strip(), fecha_ej,
        resultado, (observaciones or "").strip(),
        json.dumps(respuestas_lista or [], ensure_ascii=False),
        json.dumps(repuestos_usados, ensure_ascii=False),
    ))
    conn.commit()
    if db_type == "postgres":
        c.execute("SELECT MAX(id) FROM checklist_ejecuciones")
        exec_id = c.fetchone()[0]
    else:
        exec_id = c.lastrowid
    conn.close()

    extra_tkt = f" y se cerró automáticamente el ticket {tkt_codigo}" if tkt_codigo else ""
    extra_stk = f" ⚠️ Stock bajo detectado: {'; '.join(alertas_stock)}" if alertas_stock else ""
    return True, f"Checklist de '{it['equipo']}' completado ({resultado}){extra_tkt}.{extra_stk}", exec_id


def _hidratar_checklist_exec(d):
    try:
        d["respuestas"] = json.loads(d.get("respuestas_json") or "[]")
    except Exception:
        d["respuestas"] = []
    try:
        d["repuestos"] = json.loads(d.get("repuestos_json") or "[]")
    except Exception:
        d["repuestos"] = []
    try:
        d["fotos"] = json.loads(d.get("fotos_json") or "[]")
    except Exception:
        d["fotos"] = []
    try:
        d["historial_ediciones"] = json.loads(d.get("historial_ediciones_json") or "[]")
    except Exception:
        d["historial_ediciones"] = []
    d["tipo_inspeccion"] = (d.get("tipo_inspeccion") or "Preventivo").strip() or "Preventivo"
    d["bloqueado"] = int(d.get("bloqueado") if d.get("bloqueado") is not None else 1)
    d["version_num"] = int(d.get("version_num") or 1)
    d["edicion_habilitada_por"] = (d.get("edicion_habilitada_por") or "").strip()
    d["motivo_edicion"] = (d.get("motivo_edicion") or "").strip()
    d["fecha_habilitacion_edicion"] = (d.get("fecha_habilitacion_edicion") or "").strip()
    d["ticket_generado_codigo"] = (d.get("ticket_generado_codigo") or "").strip()
    d["origen_ejecucion"] = (d.get("origen_ejecucion") or "Manual").strip() or "Manual"
    try:
        d["trazabilidad_iot"] = json.loads(d.get("trazabilidad_iot_json") or "[]")
    except Exception:
        d["trazabilidad_iot"] = []
    return d


def get_checklist_ejecuciones(plan_item_id=None, equipo=None, codigo_equipo=None, limite=50, tipo_inspeccion=None):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds, params = [], []
    if plan_item_id is not None:
        conds.append(f"plan_item_id = {ph}"); params.append(int(plan_item_id))
    if codigo_equipo:
        conds.append(f"LOWER(codigo_equipo) = LOWER({ph})"); params.append(codigo_equipo.strip())
    elif equipo:
        conds.append(f"LOWER(equipo) = LOWER({ph})"); params.append(equipo.strip())
    if tipo_inspeccion and tipo_inspeccion != "Todos":
        conds.append(f"tipo_inspeccion = {ph}"); params.append(tipo_inspeccion)
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    c.execute(f"SELECT * FROM checklist_ejecuciones {where} ORDER BY id DESC LIMIT {ph}", tuple(params + [int(limite)]))
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_checklist_exec(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return rows


def get_checklist_ejecucion_by_id(exec_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM checklist_ejecuciones WHERE id = {ph}", (int(exec_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cols = [desc[0] for desc in c.description]
    conn.close()
    return _hidratar_checklist_exec(dict(zip(cols, row)))


def registrar_inspeccion_digital(
    area,
    sala,
    equipo,
    codigo_equipo,
    tipo_inspeccion,
    titulo_checklist,
    tecnico,
    firma_digital,
    respuestas_lista,
    observaciones="",
    fotos_lista=None,
    ticket_codigo_vinc="",
    crear_ticket_si_falla=True,
    prioridad_ticket="Alta",
    solicitante_usuario="",
    origen_ejecucion="Manual",
    trazabilidad_iot=None,
):
    """
    Registra una Inspección Digital o Checklist (Ronda Diaria, Preventivo o Correctivo) desde tablet/PC:
      - Bloquea el documento inmediatamente al subirlo (bloqueado=1, version_num=1).
      - Guarda hasta 2 fotos comprimidas en base64 para el PDF de auditoría.
      - Si algún punto se marcó como 'Falla' y crear_ticket_si_falla=True, genera automáticamente un Ticket Correctivo
        y lo vincula al registro de inspección.
    """
    if not (equipo or "").strip() or not (tecnico or "").strip():
        return False, "Selecciona un equipo e indica el técnico responsable.", None, ""
    if not (firma_digital or "").strip():
        return False, "Ingresa tu firma digital para subir la inspección.", None, ""

    now = datetime.now()
    anio_s = str(now.year)
    mes_s = NOMBRES_MESES[now.month - 1]
    fecha_ej = now.strftime("%Y-%m-%d %H:%M")
    t_insp = tipo_inspeccion if tipo_inspeccion in TIPOS_INSPECCION_CHECKLIST else "Inspección Diaria"

    fallas_pts = [r for r in (respuestas_lista or []) if r.get("estado") == "Falla"]
    obs_pts = [r for r in (respuestas_lista or []) if r.get("estado") == "Observación"]
    if fallas_pts:
        resultado = "Con fallas"
    elif obs_pts:
        resultado = "Con observaciones"
    else:
        resultado = "Conforme"

    ticket_gen_cod = ""
    if fallas_pts and crear_ticket_si_falla:
        next_c = get_next_ticket_code()
        resumen_fallas = "; ".join(
            f"{fp.get('tarea', '')}" + (f" ({fp['nota']})" if fp.get("nota") else "")
            for fp in fallas_pts[:4]
        )
        desc_tkt = f"[AUTO-OT {t_insp.upper()}] Falla detectada en '{titulo_checklist}': {resumen_fallas}"
        if (observaciones or "").strip():
            desc_tkt += f" | Obs: {observaciones.strip()[:160]}"
        ok_t, _ = create_ticket({
            "codigo": next_c,
            "anio": anio_s,
            "mes": mes_s,
            "fechaVisual": now.strftime("%d/%m/%Y"),
            "horaVisual": now.strftime("%I:%M %p").lstrip("0"),
            "area": area,
            "sala": sala or "Planta",
            "equipo": equipo.strip(),
            "codigoEquipo": (codigo_equipo or "").strip(),
            "solicitante": solicitante_usuario or tecnico.strip(),
            "codigoEmpleado": "INSP-DIG",
            "origen": "Mantenimiento",
            "tipoTarea": "Correctivo",
            "prioridad": prioridad_ticket if prioridad_ticket in PRIORIDADES_TICKET else "Alta",
            "tecnicoAsignado": "AUTO",
            "descripcion": desc_tkt,
        })
        if ok_t:
            ticket_gen_cod = next_c
            registrar_alerta_automatica(
                tipo="Inspección con Falla",
                severidad="Alta",
                titulo=f"Ticket {next_c} creado desde {t_insp} — {equipo.strip()}",
                detalle=resumen_fallas,
                referencia=next_c,
            )

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    orig_exec_clean = (origen_ejecucion or "Manual").strip() or "Manual"
    traz_iot_json = json.dumps(trazabilidad_iot or [], ensure_ascii=False)

    def _exec_ins_insp():
        c.execute(f"""
            INSERT INTO checklist_ejecuciones (
                plan_item_id, ticket_codigo, anio, mes, area, sala, codigo_equipo, equipo,
                tipo_pm, titulo_checklist, tecnico, firma_digital, fecha_ejecucion,
                resultado, observaciones, respuestas_json, repuestos_json,
                tipo_inspeccion, bloqueado, version_num, edicion_habilitada_por,
                motivo_edicion, fecha_habilitacion_edicion, historial_ediciones_json,
                fotos_json, ticket_generado_codigo, origen_ejecucion, trazabilidad_iot_json
            ) VALUES ({', '.join([ph]*28)})
        """, (
            None,
            (ticket_codigo_vinc or ticket_gen_cod or "").strip(),
            anio_s, mes_s, area, (sala or "").strip(), (codigo_equipo or "").strip(), equipo.strip(),
            t_insp, titulo_checklist.strip(), tecnico.strip(), firma_digital.strip(), fecha_ej,
            resultado, (observaciones or "").strip(),
            json.dumps(respuestas_lista or [], ensure_ascii=False),
            "[]",
            t_insp, 1, 1, "", "", "", "[]",
            json.dumps((fotos_lista or [])[:2], ensure_ascii=False),
            ticket_gen_cod,
            orig_exec_clean,
            traz_iot_json,
        ))

    try:
        _exec_ins_insp()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_plantillas_cols_once(conn, c, db_type)
        _exec_ins_insp()
    conn.commit()
    if db_type == "postgres":
        c.execute("SELECT MAX(id) FROM checklist_ejecuciones")
        exec_id = c.fetchone()[0]
    else:
        exec_id = c.lastrowid
    conn.close()

    extra_t = f" • 🎫 Ticket correctivo **{ticket_gen_cod}** creado automáticamente." if ticket_gen_cod else ""
    return True, f"Inspección #{exec_id} ({t_insp}) subida y bloqueada ({resultado}).{extra_t}", exec_id, ticket_gen_cod


def habilitar_edicion_inspeccion(exec_id, admin_nombre, motivo):
    """Solo Administradores: desbloquea temporalmente una inspección para que el técnico corrija un error."""
    mot = (motivo or "").strip()
    if not mot:
        return False, "Indica el motivo obligatorio para habilitar la edición."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute(f"""
        UPDATE checklist_ejecuciones
        SET bloqueado = 0,
            edicion_habilitada_por = {ph},
            motivo_edicion = {ph},
            fecha_habilitacion_edicion = {ph}
        WHERE id = {ph}
    """, ((admin_nombre or "Administrador").strip(), mot, now_s, int(exec_id)))
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, "Registro de inspección no encontrado."
    return True, f"Edición habilitada para inspección #{exec_id}. Al subir la corrección se volverá a bloquear automáticamente."


def actualizar_inspeccion_corregida(exec_id, respuestas_lista, observaciones, firma_digital, tecnico, fotos_lista=None):
    """Guarda la corrección de una inspección desbloqueada, incrementa versión, registra auditoría y re-bloquea."""
    rec = get_checklist_ejecucion_by_id(exec_id)
    if not rec:
        return False, "Inspección no encontrada."
    if int(rec.get("bloqueado", 1)) == 1:
        return False, "🔒 Este documento está bloqueado. Solicita al Administrador que habilite la edición."

    fallas_pts = [r for r in (respuestas_lista or []) if r.get("estado") == "Falla"]
    obs_pts = [r for r in (respuestas_lista or []) if r.get("estado") == "Observación"]
    resultado = "Con fallas" if fallas_pts else ("Con observaciones" if obs_pts else "Conforme")

    nueva_ver = int(rec.get("version_num") or 1) + 1
    hist = list(rec.get("historial_ediciones") or [])
    hist.append({
        "version": nueva_ver,
        "fecha_correccion": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "editado_por": (tecnico or rec.get("tecnico", "")).strip(),
        "autorizado_por": rec.get("edicion_habilitada_por") or "Administrador",
        "motivo": rec.get("motivo_edicion") or "Corrección autorizada",
        "fecha_autorizacion": rec.get("fecha_habilitacion_edicion") or "",
    })
    fotos_fin = rec.get("fotos") if fotos_lista is None else list(fotos_lista)[:2]

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        UPDATE checklist_ejecuciones
        SET respuestas_json = {ph},
            observaciones = {ph},
            firma_digital = {ph},
            tecnico = {ph},
            resultado = {ph},
            fotos_json = {ph},
            version_num = {ph},
            historial_ediciones_json = {ph},
            bloqueado = 1
        WHERE id = {ph}
    """, (
        json.dumps(respuestas_lista or [], ensure_ascii=False),
        (observaciones or "").strip(),
        (firma_digital or rec.get("firma_digital", "")).strip(),
        (tecnico or rec.get("tecnico", "")).strip(),
        resultado,
        json.dumps(fotos_fin or [], ensure_ascii=False),
        nueva_ver,
        json.dumps(hist, ensure_ascii=False),
        int(exec_id),
    ))
    conn.commit()
    conn.close()
    return True, f"✅ Inspección #{exec_id} actualizada a versión v{nueva_ver} y bloqueada nuevamente para auditoría."


# ==============================================================================
# INSPECCIÓN HÍBRIDA AUTÓNOMA (TELEMETRÍA ENERGY & CONTROL + RESPALDO OFFLINE)
# ==============================================================================

def get_inspeccion_hibrida_config(cfg=None):
    """Retorna la configuración a nivel de planta para Inspección Híbrida IoT vs. Manual Tradicional."""
    if cfg is None:
        cfg = get_config()
    raw = cfg.get("inspeccion_hibrida_cfg") if isinstance(cfg.get("inspeccion_hibrida_cfg"), dict) else {}
    return {
        "habilitada": bool(raw.get("habilitada", True)),
        "permitir_contraste_tecnico": bool(raw.get("permitir_contraste_tecnico", True)),
        "modo_default_tablet": raw.get("modo_default_tablet") if raw.get("modo_default_tablet") in ("hibrida", "manual") else "hibrida",
    }


def save_inspeccion_hibrida_config(habilitada=True, permitir_contraste_tecnico=True, modo_default_tablet="hibrida"):
    """Guarda el modo de operación de inspecciones para la empresa (Híbrida Autónoma IoT o 100% Manual)."""
    cfg = get_config()
    cfg["inspeccion_hibrida_cfg"] = {
        "habilitada": bool(habilitada),
        "permitir_contraste_tecnico": bool(permitir_contraste_tecnico),
        "modo_default_tablet": "manual" if (not habilitada or modo_default_tablet == "manual") else "hibrida",
    }
    save_config(cfg)
    return True, (
        "Modo Híbrido Autónomo con sensores Energy & Control habilitado."
        if habilitada else
        "Modo 100% Manual activado para toda la planta (sin prellenado IoT)."
    )


def get_sensores_vinculados_equipo(area, equipo, codigo_equipo=""):
    """
    Resuelve todos los dispositivos activos (Baliza padre + nodos hijos EC-Air, EC-Hydro, EC-Dose, EC-Diff)
    vinculados a un equipo de planta.
    """
    balizas = get_balizas_config(solo_activas=True)
    area_l = (area or "").strip().lower()
    eq_l = (equipo or "").strip().lower()
    cod_l = (codigo_equipo or "").strip().lower()

    directos = []
    directos_ids = set()
    for b in balizas:
        b_cod = (b.get("codigo_equipo") or "").strip().lower()
        b_eq = (b.get("equipo") or "").strip().lower()
        b_area = (b.get("area") or "").strip().lower()
        match_cod = bool(cod_l and b_cod and cod_l == b_cod)
        match_nom = bool(eq_l and b_eq and eq_l == b_eq and (not area_l or not b_area or area_l == b_area))
        if match_cod or match_nom:
            directos.append(b)
            directos_ids.add(b["baliza_id"].strip().upper())

    # Incluir nodos hijos (EC-Air / EC-Hydro / EC-Dose / EC-Diff) cuya baliza_padre_id coincida con alguna baliza directa
    todos = list(directos)
    vistos = set(directos_ids)
    for b in balizas:
        bid_u = b["baliza_id"].strip().upper()
        pid_u = (b.get("baliza_padre_id") or "").strip().upper()
        if bid_u not in vistos and pid_u and pid_u in directos_ids:
            todos.append(b)
            vistos.add(bid_u)
    return todos


def _evaluar_valor_custom(val, u_cust):
    """Evalúa un número contra umbrales personalizados min_ok/max_ok/min_obs/max_obs. Retorna ('OK'|'Observación'|'Falla')."""
    min_obs = u_cust.get("min_obs")
    max_obs = u_cust.get("max_obs")
    min_ok = u_cust.get("min_ok")
    max_ok = u_cust.get("max_ok")

    if min_obs is not None and val < float(min_obs):
        return "Falla"
    if max_obs is not None and val > float(max_obs):
        return "Falla"
    if min_ok is not None and val < float(min_ok):
        return "Observación" if min_obs is not None else "Falla"
    if max_ok is not None and val > float(max_ok):
        return "Observación" if max_obs is not None else "Falla"
    return "OK"


def _seleccionar_sensor_para_metrica(metrica, sensores_estado):
    """Elige el dispositivo más adecuado dentro de los sensores del equipo para una métrica dada."""
    if not sensores_estado:
        return None
    m = (metrica or "").strip()

    def _by_hw(hw_list):
        cands = [s for s in sensores_estado if s["modo_hardware"] in hw_list]
        if not cands:
            return None
        # Preferir sensores en línea si hubiera más de uno del mismo tipo
        online_c = [s for s in cands if s["en_linea"]]
        return online_c[0] if online_c else cands[0]

    if m.startswith("hydro_"):
        return _by_hw(("ec_hydro",))
    if m.startswith("dose_"):
        return _by_hw(("ec_dose",))
    if m.startswith("diff_"):
        return _by_hw(("ec_diff",))
    if m in ("ec_air_temp", "ec_air_kurtosis"):
        return _by_hw(("ec_air", "hibrido"))
    if m == "vibracion_rms":
        return _by_hw(("ec_air", "hibrido", "baliza_cableada"))
    # Métricas de Baliza (3Φ, 4-20 mA, PT100, DI, SHT40, RS-485)
    return _by_hw(("baliza_cableada", "hibrido", "ec_air"))


def _evaluar_metrica_en_trama(metrica, trama, baliza_cfg, regla):
    """
    Evalúa una métrica específica sobre una trama en línea.
    Retorna dict: {ok_eval, estado, valor_str, detalle}.
    """
    perfil_k = baliza_cfg.get("perfil_equipo") or trama.get("perfil_equipo") or "motor"
    perfil_cfg = get_perfil_config(perfil_k)
    usar_perf = bool(regla.get("usar_umbrales_perfil", True))
    u_cust = regla.get("umbrales_custom") or {}
    m = (metrica or "").strip()

    def _num_eval_est(val, cfg_lim):
        if not usar_perf and u_cust:
            return _evaluar_valor_custom(val, u_cust)
        if cfg_lim.get("alarm_low") is not None and val <= float(cfg_lim["alarm_low"]):
            return "Falla"
        if cfg_lim.get("alarm_high") is not None and val >= float(cfg_lim["alarm_high"]):
            return "Falla"
        if cfg_lim.get("warn_low") is not None and val <= float(cfg_lim["warn_low"]):
            return "Observación"
        if cfg_lim.get("warn_high") is not None and val >= float(cfg_lim["warn_high"]):
            return "Observación"
        return "OK"

    if m == "elec_salud_nema":
        vp = float(trama.get("voltaje_prom") or 0.0)
        ip = float(trama.get("corriente_prom") or 0.0)
        dv = float(trama.get("desequilibrio_v_pct") or 0.0)
        di = float(trama.get("desbalance_i_pct") or 0.0)
        kw = float(trama.get("potencia_kw") or 0.0)
        _, _, desv_v = evaluar_nivel_tension(vp)
        if dv > 2.0 or di > 10.0 or abs(desv_v) > 10.0:
            est = "Falla"
        elif dv >= 1.0 or di >= 5.0 or abs(desv_v) >= 5.0:
            est = "Observación"
        else:
            est = "OK"
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{vp:.1f}V • {ip:.1f}A • {kw:.1f}kW (ΔV {dv:.1f}% / ΔI {di:.1f}%)",
            "detalle": "NEMA MG-1",
        }

    if m == "arranques_hr":
        arr = int(trama.get("arranques_hr") or 0)
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(float(arr), u_cust)
        else:
            est = "Falla" if arr >= 7 else ("Observación" if arr >= 5 else "OK")
        return {"ok_eval": True, "estado": est, "valor_str": f"{arr} arranques/h", "detalle": "Ciclado motor"}

    if m == "tablero_ambiente":
        t_tab = float(trama.get("temp_tablero") or 0.0)
        rh_tab = float(trama.get("humedad_tablero") or 0.0)
        dp_tab = float(trama.get("punto_rocio") or 0.0)
        margen = round(t_tab - dp_tab, 1)
        if margen <= 2.5 or t_tab >= 55.0:
            est = "Falla"
        elif margen <= 5.0 or t_tab >= 45.0:
            est = "Observación"
        else:
            est = "OK"
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{t_tab:.1f} °C • {rh_tab:.0f}% HR (ΔRocío {margen:.1f} °C)",
            "detalle": "SHT40 Tablero",
        }

    if m in ("ai1", "ai2", "ai3", "ai4"):
        c_ai = (perfil_cfg.get("ai") or {}).get(m, {"label": m.upper(), "unit": "", "min": 0.0, "max": 100.0})
        ma_v = float(trama.get(f"{m}_ma") or 0.0)
        val_esc = escalar_4_20ma(ma_v, float(c_ai.get("min", 0.0)), float(c_ai.get("max", 100.0)))
        if val_esc is None:
            return {
                "ok_eval": True,
                "estado": "Falla",
                "valor_str": f"LAZO ABIERTO ({ma_v:.2f} mA)",
                "detalle": c_ai.get("label", m.upper()),
            }
        est = _num_eval_est(val_esc, c_ai)
        unit = c_ai.get("unit", "")
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{val_esc:g} {unit}".strip(),
            "detalle": f"{c_ai.get('label', m.upper())} ({ma_v:.2f} mA)",
        }

    if m in ("pt100_1", "pt100_2"):
        c_pt = (perfil_cfg.get("pt100") or {}).get(m, {"label": m.upper(), "unit": "°C"})
        t_val = float(trama.get(m) or 0.0)
        est = _num_eval_est(t_val, c_pt)
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{t_val:.1f} °C",
            "detalle": c_pt.get("label", m.upper()),
        }

    if m == "delta_t_pt100":
        c_p1 = (perfil_cfg.get("pt100") or {}).get("pt100_1", {"label": "PT100-1"})
        c_p2 = (perfil_cfg.get("pt100") or {}).get("pt100_2", {"label": "PT100-2"})
        t1 = float(trama.get("pt100_1") or 0.0)
        t2 = float(trama.get("pt100_2") or 0.0)
        dt = round(abs(t2 - t1), 1)
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(dt, u_cust)
        else:
            e1 = _num_eval_est(t1, c_p1)
            e2 = _num_eval_est(t2, c_p2)
            orden = {"OK": 0, "Observación": 1, "Falla": 2}
            est = e1 if orden[e1] >= orden[e2] else e2
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"T1 {t1:.1f} °C / T2 {t2:.1f} °C (ΔT {dt:.1f} °C)",
            "detalle": "Sondas PT100",
        }

    if m in ("di1", "di2", "di3", "di4"):
        c_di = (perfil_cfg.get("di") or {}).get(m, {"label": m.upper(), "type": "info"})
        v_di = int(trama.get(m) or 0)
        dt_t = c_di.get("type", "info")
        if dt_t == "alarm_on":
            est = "Falla" if v_di == 1 else "OK"
            txt = "ALARMA (1)" if v_di == 1 else "Normal (0)"
        elif dt_t == "alarm_off":
            est = "Falla" if v_di == 0 else "OK"
            txt = "FALLA / SIN SEÑAL (0)" if v_di == 0 else "OK / Activo (1)"
        elif dt_t == "warn_on":
            est = "Observación" if v_di == 1 else "OK"
            txt = "AVISO (1)" if v_di == 1 else "Normal (0)"
        else:
            est = "OK"
            txt = "ACTIVO (1)" if v_di == 1 else "Inactivo (0)"
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{c_di.get('label', m.upper())}: {txt}",
            "detalle": m.upper(),
        }

    if m == "vibracion_rms":
        vib = float(trama.get("vibracion_rms") or 0.0)
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(vib, u_cust)
        else:
            est = "Falla" if vib >= 7.1 else ("Observación" if vib >= 4.5 else "OK")
        zona = "Zona D" if vib >= 7.1 else ("Zona C" if vib >= 4.5 else ("Zona B" if vib >= 1.8 else "Zona A"))
        return {
            "ok_eval": True,
            "estado": est,
            "valor_str": f"{vib:.2f} mm/s RMS ({zona})",
            "detalle": "ISO 20816",
        }

    if m == "ec_air_temp":
        t_c = float(trama.get("pt100_1") or trama.get("temperatura") or 0.0)
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(t_c, u_cust)
        else:
            est = "Falla" if t_c >= 85.0 else ("Observación" if t_c >= 75.0 else "OK")
        return {"ok_eval": True, "estado": est, "valor_str": f"{t_c:.1f} °C (TMP117)", "detalle": "Temp. superficial motor"}

    if m == "ec_air_kurtosis":
        sal = parsear_salud_ec_air(trama)
        kv = sal.get("kurtosis")
        if kv is None:
            return {"ok_eval": False, "motivo": "Sin lectura de curtosis FFT en la última trama"}
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(float(kv), u_cust)
        else:
            est = "Falla" if kv >= 7.5 else ("Observación" if kv >= 5.0 else "OK")
        f_txt = f" • {sal['peak_freq_hz']:.1f} Hz" if sal.get("peak_freq_hz") is not None else ""
        return {"ok_eval": True, "estado": est, "valor_str": f"K = {kv:.1f}{f_txt}", "detalle": "Espectro FFT EC-Air"}

    if m in ("hydro_ph", "hydro_ec", "hydro_orp", "hydro_lsi"):
        hd = parsear_datos_ec_hydro(trama, baliza_cfg=baliza_cfg)
        if m == "hydro_ph":
            v = hd.get("ph")
            if v is None:
                return {"ok_eval": False, "motivo": "Sin dato de pH en EC-Hydro"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(v, u_cust)
            else:
                est = "Falla" if (v < 6.5 or v > 9.0) else ("Observación" if (v < 6.8 or v > 8.5) else "OK")
            return {"ok_eval": True, "estado": est, "valor_str": f"pH {v:.2f} ({hd['temp_agua_c']:.1f} °C)", "detalle": "EC-Hydro"}
        if m == "hydro_ec":
            v = hd.get("ec_us_cm")
            if v is None:
                return {"ok_eval": False, "motivo": "Sin dato de conductividad en EC-Hydro"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(v, u_cust)
            else:
                est = "Falla" if v >= 4200.0 else ("Observación" if v >= 3500.0 else "OK")
            tds_s = f" • TDS {hd['tds_ppm']:.0f} ppm" if hd.get("tds_ppm") is not None else ""
            return {"ok_eval": True, "estado": est, "valor_str": f"{v:.0f} µS/cm{tds_s}", "detalle": "EC-Hydro"}
        if m == "hydro_orp":
            v = hd.get("orp_mv")
            if v is None:
                return {"ok_eval": False, "motivo": "Sin dato de ORP en EC-Hydro"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(float(v), u_cust)
            else:
                est = "Falla" if (v < 200 or v > 800) else ("Observación" if (v < 250 or v > 750) else "OK")
            return {"ok_eval": True, "estado": est, "valor_str": f"{v} mV", "detalle": "EC-Hydro ORP"}
        if m == "hydro_lsi":
            lsi_i = hd.get("lsi_info")
            if not lsi_i:
                return {"ok_eval": False, "motivo": "Faltan pH/Conductividad para calcular LSI"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(float(lsi_i["lsi"]), u_cust)
            else:
                est = "Falla" if lsi_i["severidad"] == 2 else ("Observación" if lsi_i["severidad"] == 1 else "OK")
            return {
                "ok_eval": True,
                "estado": est,
                "valor_str": f"LSI {lsi_i['lsi']:+.2f} • RSI {lsi_i['rsi']:.2f} ({lsi_i['clasificacion']})",
                "detalle": "Equilibrio Langelier",
            }

    if m in ("dose_lpr_mpy", "dose_enclavamientos"):
        mb = trama.get("modbus_data") or {}
        if m == "dose_lpr_mpy":
            raw_lpr = mb.get("Corrosion LPR (mpy)")
            m_n = re.search(r"-?\d+(?:\.\d+)?", str(raw_lpr or ""))
            val = float(m_n.group(0)) if m_n else escalar_4_20ma(trama.get("ai1_ma", 4.0), 0.0, 10.0)
            if val is None:
                return {"ok_eval": False, "motivo": "Sin lectura de corrosión LPR en EC-Dose"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(val, u_cust)
            else:
                est = "Falla" if val >= 2.0 else ("Observación" if val >= 1.5 else "OK")
            return {"ok_eval": True, "estado": est, "valor_str": f"{val:.2f} mpy", "detalle": "Corrosión LPR EC-Dose"}
        else:
            flw_ok = int(trama.get("di1") or 1)
            niv_bajo = int(trama.get("di2") or 0)
            fail_s = int(trama.get("di3") or 0)
            if fail_s == 1 or flw_ok == 0:
                est = "Falla"
            elif niv_bajo == 1:
                est = "Observación"
            else:
                est = "OK"
            return {
                "ok_eval": True,
                "estado": est,
                "valor_str": f"Flujo={'OK' if flw_ok else 'SIN FLUJO'} • Tanques={'BAJO' if niv_bajo else 'OK'} • FailSafe={'ACTIVO' if fail_s else 'Normal'}",
                "detalle": "Enclavamientos EC-Dose",
            }

    if m in ("diff_dp_bar", "diff_fouling"):
        mb = trama.get("modbus_data") or {}
        if m == "diff_dp_bar":
            raw_dp = mb.get("Delta P (bar)")
            m_n = re.search(r"-?\d+(?:\.\d+)?", str(raw_dp or ""))
            val = float(m_n.group(0)) if m_n else escalar_4_20ma(trama.get("ai1_ma", 4.0), 0.0, 5.0)
            if val is None:
                return {"ok_eval": False, "motivo": "Sin lectura ΔP en EC-Diff"}
            cip_lim = float((baliza_cfg.get("dose_config") or {}).get("diff_cip_bar", 1.2))
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(val, u_cust)
            else:
                est = "Falla" if val >= cip_lim else ("Observación" if val >= round(cip_lim * 0.75, 2) else "OK")
            return {"ok_eval": True, "estado": est, "valor_str": f"ΔP {val:.2f} bar (CIP {cip_lim:.2f} bar)", "detalle": "EC-Diff"}
        else:
            raw_f = mb.get("Tasa Ensuciamiento (mbar/dia)")
            m_n = re.search(r"-?\d+(?:\.\d+)?", str(raw_f or ""))
            val = float(m_n.group(0)) if m_n else escalar_4_20ma(trama.get("ai4_ma", 4.0), 0.0, 100.0)
            if val is None:
                return {"ok_eval": False, "motivo": "Sin dato Fouling Rate en EC-Diff"}
            if not usar_perf and u_cust:
                est = _evaluar_valor_custom(val, u_cust)
            else:
                est = "Falla" if val >= 40.0 else ("Observación" if val >= 25.0 else "OK")
            dias_c = mb.get("Dias a CIP / Cambio")
            d_txt = f" • {dias_c} d a CIP" if dias_c not in (None, "") else ""
            return {"ok_eval": True, "estado": est, "valor_str": f"{val:.1f} mbar/día{d_txt}", "detalle": "Fouling EC-Diff"}

    if m == "modbus_emcp_bateria":
        mb = trama.get("modbus_data") or {}
        bat = None
        for k_b in ("Batería Arranque", "bateria_vdc"):
            if k_b in mb:
                m_n = re.search(r"-?\d+(?:\.\d+)?", str(mb[k_b] or ""))
                if m_n:
                    bat = float(m_n.group(0))
                    break
        if bat is None:
            return {"ok_eval": False, "motivo": "Sin lectura de batería EMCP en Modbus RS-485"}
        if not usar_perf and u_cust:
            est = _evaluar_valor_custom(bat, u_cust)
        else:
            est = "Falla" if bat < 22.5 else ("Observación" if bat < 24.0 else "OK")
        return {"ok_eval": True, "estado": est, "valor_str": f"{bat:.1f} V DC", "detalle": "EMCP 4.2 Batería"}

    if m == "modbus_vfd_control":
        mb = trama.get("modbus_data") or {}
        if not mb:
            return {"ok_eval": False, "motivo": "Sin registros RS-485 Modbus en la última trama"}
        # Evaluar alertas específicas de Modbus usando el motor existente
        est_mb, als_mb = evaluar_telemetria_rev21(
            trama,
            modulos={"electrico": False, "analogico": False, "tanque": False, "rtd": False, "vibracion": False, "digital": False, "modbus": True},
            modo_hardware="baliza_cableada",
            baliza_cfg=baliza_cfg,
        )
        # Filtrar solo alertas provenientes de Modbus (excluir SHT40 tablero)
        als_solo_mb = [a for a in als_mb if "tablero" not in a.lower() and "condensación" not in a.lower()]
        if any(a.startswith("🔴") for a in als_solo_mb):
            est = "Falla"
        elif any(a.startswith("🟡") for a in als_solo_mb):
            est = "Observación"
        else:
            est = "OK"
        resumen_kv = " • ".join(f"{k}: {v}" for k, v in list(mb.items())[:3])
        return {"ok_eval": True, "estado": est, "valor_str": resumen_kv, "detalle": "RS-485 Modbus"}

    return {"ok_eval": False, "motivo": f"Métrica '{m}' no soportada"}


def evaluar_checklist_hibrido_equipo(area, equipo, codigo_equipo, plantilla):
    """
    Evalúa en tiempo real todos los puntos de una plantilla de inspección contra los sensores
    Energy & Control vinculados al equipo, aplicando respaldo seguro OFFLINE:
      - Si un sensor está OFFLINE o sin tramas, jamás marca OK; cambia el punto a RESPALDO_OFFLINE
        para exigir verificación manual en sitio.
      - Si el sensor está EN LÍNEA, prellena el estado y la medición exacta con trazabilidad de trama.
    """
    items = list((plantilla or {}).get("items") or [])
    reglas_list = _normalizar_reglas_iot_lista((plantilla or {}).get("reglas_iot") or [], n_items=len(items))
    reglas_by_idx = {r["idx"]: r for r in reglas_list}

    sensores_cfg = get_sensores_vinculados_equipo(area, equipo, codigo_equipo)
    ultimas_map = get_ultima_telemetria_por_balizas() if sensores_cfg else {}

    sensores_estado = []
    for b in sensores_cfg:
        bid_u = b["baliza_id"].strip().upper()
        trama = ultimas_map.get(bid_u)
        m_hw = b.get("modo_hardware") or normalizar_modo_hardware(None, bid_u, b.get("perfil_equipo", ""))
        umbral_s = MODOS_HARDWARE_BALIZA.get(m_hw, MODOS_HARDWARE_BALIZA["baliza_cableada"]).get("offline_default_seg", 90)
        if trama:
            conn_i = evaluar_conectividad_baliza(trama, umbral_offline_seg=umbral_s)
        else:
            conn_i = {
                "en_linea": False,
                "edad_seg": None,
                "texto_edad": "Sin tramas recibidas",
                "umbral_seg": umbral_s,
                "hora_trama": "",
                "trama_id": None,
            }
        sensores_estado.append({
            "baliza_id": bid_u,
            "modo_hardware": m_hw,
            "modo_corto": MODOS_HARDWARE_BALIZA.get(m_hw, {}).get("corto", m_hw),
            "icono": MODOS_HARDWARE_BALIZA.get(m_hw, {}).get("icono", "📡"),
            "en_linea": bool(conn_i["en_linea"]),
            "texto_edad": conn_i["texto_edad"],
            "hora_trama": conn_i.get("hora_trama") or "",
            "trama_id": conn_i.get("trama_id"),
            "baliza_cfg": b,
            "trama": trama,
        })

    puntos_eval = []
    cnt_auto_ok = cnt_auto_obs = cnt_auto_falla = 0
    cnt_audit = cnt_manual = cnt_offline = cnt_sin_sensor = 0

    for idx_i, tarea in enumerate(items):
        regla = reglas_by_idx.get(idx_i)
        if not regla or regla.get("modo") == "manual" or not regla.get("metrica"):
            cnt_manual += 1
            puntos_eval.append({
                "idx": idx_i,
                "tarea": tarea,
                "modo_regla": "manual",
                "metrica": "",
                "origen_punto": "MANUAL",
                "estado_iot": None,
                "valor_display": "",
                "resumen_sensor": "",
                "aviso": "",
                "baliza_id": "",
                "trama_id": None,
                "ts_lectura": "",
            })
            continue

        modo_r = regla["modo"]
        met_k = regla["metrica"]
        sensor = _seleccionar_sensor_para_metrica(met_k, sensores_estado)

        if sensor is None:
            cnt_sin_sensor += 1
            puntos_eval.append({
                "idx": idx_i,
                "tarea": tarea,
                "modo_regla": modo_r,
                "metrica": met_k,
                "origen_punto": "SIN_SENSOR",
                "estado_iot": None,
                "valor_display": "",
                "resumen_sensor": "",
                "aviso": f"ℹ️ Sin sensor vinculado para '{METRICAS_IOT_CHECKLIST.get(met_k, met_k)}' — verificar manualmente.",
                "baliza_id": "",
                "trama_id": None,
                "ts_lectura": "",
            })
            continue

        if not sensor["en_linea"] or sensor["trama"] is None:
            cnt_offline += 1
            puntos_eval.append({
                "idx": idx_i,
                "tarea": tarea,
                "modo_regla": modo_r,
                "metrica": met_k,
                "origen_punto": "RESPALDO_OFFLINE",
                "estado_iot": None,
                "valor_display": "",
                "resumen_sensor": f"Sensor {sensor['baliza_id']} OFFLINE ({sensor['texto_edad']})",
                "aviso": f"⚠️ Sensor {sensor['baliza_id']} OFFLINE ({sensor['texto_edad']}) — Verificar manualmente en sitio.",
                "baliza_id": sensor["baliza_id"],
                "trama_id": sensor["trama_id"],
                "ts_lectura": sensor["hora_trama"],
            })
            continue

        ev = _evaluar_metrica_en_trama(met_k, sensor["trama"], sensor["baliza_cfg"], regla)
        if not ev.get("ok_eval"):
            cnt_offline += 1
            puntos_eval.append({
                "idx": idx_i,
                "tarea": tarea,
                "modo_regla": modo_r,
                "metrica": met_k,
                "origen_punto": "RESPALDO_OFFLINE",
                "estado_iot": None,
                "valor_display": "",
                "resumen_sensor": ev.get("motivo", "Dato no disponible"),
                "aviso": f"⚠️ {sensor['baliza_id']}: {ev.get('motivo', 'Sin dato válido')} — Verificar manualmente.",
                "baliza_id": sensor["baliza_id"],
                "trama_id": sensor["trama_id"],
                "ts_lectura": sensor["hora_trama"],
            })
            continue

        est_iot = ev["estado"]
        val_disp = ev["valor_str"]
        res_s = f"{val_disp} • {sensor['baliza_id']} ({sensor['texto_edad']})"
        if modo_r == "auto_iot":
            orig_p = "AUTO_IOT"
            if est_iot == "OK":
                cnt_auto_ok += 1
            elif est_iot == "Observación":
                cnt_auto_obs += 1
            else:
                cnt_auto_falla += 1
        else:
            orig_p = "AUDITADO_IOT"
            cnt_audit += 1

        puntos_eval.append({
            "idx": idx_i,
            "tarea": tarea,
            "modo_regla": modo_r,
            "metrica": met_k,
            "origen_punto": orig_p,
            "estado_iot": est_iot,
            "valor_display": val_disp,
            "resumen_sensor": res_s,
            "aviso": "",
            "baliza_id": sensor["baliza_id"],
            "trama_id": sensor["trama_id"],
            "ts_lectura": sensor["hora_trama"],
        })

    n_online = sum(1 for s in sensores_estado if s["en_linea"])
    n_auto_tot = cnt_auto_ok + cnt_auto_obs + cnt_auto_falla
    trazabilidad_iot = [
        {
            "baliza_id": s["baliza_id"],
            "hardware": s["modo_corto"],
            "estado": "EN LÍNEA" if s["en_linea"] else "OFFLINE",
            "trama_id": s["trama_id"],
            "hora_trama": s["hora_trama"],
            "antiguedad": s["texto_edad"],
        }
        for s in sensores_estado
    ]

    return {
        "tiene_sensores": len(sensores_estado) > 0,
        "sensores_total": len(sensores_estado),
        "sensores_online": n_online,
        "sensores": sensores_estado,
        "trazabilidad_iot": trazabilidad_iot,
        "puntos": puntos_eval,
        "resumen": {
            "total": len(items),
            "auto_total": n_auto_tot,
            "auto_ok": cnt_auto_ok,
            "auto_obs": cnt_auto_obs,
            "auto_falla": cnt_auto_falla,
            "auditados": cnt_audit,
            "manuales": cnt_manual,
            "offline_fallback": cnt_offline,
            "sin_sensor": cnt_sin_sensor,
            "elegible_autonoma": (len(items) > 0 and n_auto_tot == len(items) and cnt_offline == 0 and cnt_manual == 0 and cnt_audit == 0),
        },
    }


def _inferir_perfil_equipo_hibrido(area, equipo, codigo_equipo="", cfg=None):
    """Resuelve el perfil de equipo desde el catálogo maestro o por inferencia de nombre/área."""
    if cfg is None:
        cfg = get_config()
    a_s = (area or "").strip()
    eq_l = (equipo or "").strip().lower()
    cod_l = (codigo_equipo or "").strip().lower()
    for eq in (cfg.get("equiposPorArea") or {}).get(a_s, []):
        if (cod_l and (eq.get("codigo") or "").strip().lower() == cod_l) or (eq.get("nombre") or "").strip().lower() == eq_l:
            pf = (eq.get("perfil") or "").strip().lower()
            if pf:
                return pf
    blob = _norm_txt_plan(f"{equipo} {codigo_equipo} {area}")
    if "caldera" in blob:
        return "caldera"
    if "compresor" in blob:
        return "compresor"
    if "generador" in blob or "planta elect" in blob:
        return "generador"
    if "chiller" in blob or "hvac" in blob or "ahu" in blob or "uta" in blob:
        return "chiller"
    if "vfd" in blob or "variador" in blob:
        return "motor_vfd"
    if "bomba" in blob:
        return "bomba"
    if any(w in blob for w in ("tableteadora", "autoclave", "balanza", "cabina", "hplc", "blister", "estuchadora", "esteril", "sala limpia")):
        return "farmaceutica"
    return "motor"


def obtener_plantilla_inspeccion_diaria_equipo(area, equipo, codigo_equipo="", perfil_hint="", plantillas_cache=None, cfg=None):
    """
    Resuelve la mejor plantilla de 'Inspección Diaria' para un equipo usando la misma herencia en 2 niveles
    que la vista Tablet:
      1) Plantilla específica asignada a este equipo concreto.
      2) Plantilla reutilizable por familia/perfil.
      3) Plantilla general ('motor') o primera disponible.
    """
    tpls = list(plantillas_cache) if plantillas_cache is not None else get_checklist_plantillas(tipo_inspeccion="Inspección Diaria")
    if not tpls:
        return None
    perf_eq = (perfil_hint or "").strip().lower() or _inferir_perfil_equipo_hibrido(area, equipo, codigo_equipo, cfg=cfg)

    esp = [t for t in tpls if _es_plantilla_especifica_equipo(t, area, equipo, codigo_equipo)]
    if esp:
        return esp[0]

    fam = [
        t for t in tpls
        if not (t.get("equipo_asignado") or "").strip() and not (t.get("codigo_equipo_asignado") or "").strip()
    ]
    for t in fam:
        if (t.get("clave_perfil") or "").strip().lower() == perf_eq:
            return t
    for t in fam:
        if (t.get("clave_perfil") or "").strip().lower() == "motor":
            return t
    return tpls[0]


def get_inspecciones_diarias_por_fecha(fecha_iso=None):
    """
    Retorna un mapa con las Inspecciones Diarias ya registradas en la fecha indicada (por defecto hoy)
    para evitar duplicados en la generación autónoma por lote.
    """
    f_target = (fecha_iso or date.today().strftime("%Y-%m-%d")).strip()[:10]
    execs = get_checklist_ejecuciones(limite=500, tipo_inspeccion="Inspección Diaria")
    by_cod = {}
    by_area_eq = {}
    for e in execs:
        fe = str(e.get("fecha_ejecucion") or "").strip()[:10]
        if fe != f_target:
            continue
        cod_l = (e.get("codigo_equipo") or "").strip().lower()
        ar_l = (e.get("area") or "").strip().lower()
        eq_l = (e.get("equipo") or "").strip().lower()
        if cod_l and cod_l not in by_cod:
            by_cod[cod_l] = e
        if ar_l and eq_l and (ar_l, eq_l) not in by_area_eq:
            by_area_eq[(ar_l, eq_l)] = e
    return {"fecha": f_target, "by_cod": by_cod, "by_area_eq": by_area_eq}


def evaluar_lote_rondas_diarias_autonomas(areas_filtro=None, fecha_iso=None):
    """
    Evalúa en bloque todos los equipos de planta que cuentan con sensores Energy & Control vinculados
    y determina cuáles cumplen el 100 % de requisitos para emitir su Ronda Diaria Autónoma hoy:
      - 100 % de los puntos de su plantilla diaria configurados como AUTO_IOT.
      - 0 puntos manuales, 0 puntos auditados y 0 puntos en respaldo OFFLINE.
      - Todos los sensores requeridos EN LÍNEA con telemetría fresca.
    """
    f_target = (fecha_iso or date.today().strftime("%Y-%m-%d")).strip()[:10]
    cfg = get_config()
    balizas_act = get_balizas_config(solo_activas=True)
    tpls_diarias = get_checklist_plantillas(tipo_inspeccion="Inspección Diaria")
    hoy_map = get_inspecciones_diarias_por_fecha(f_target)

    areas_permitidas = {a.strip() for a in areas_filtro} if areas_filtro is not None else None

    # Recolectar equipos únicos que tengan al menos 1 sensor vinculado
    equipos_cand = []
    seen_keys = set()

    # 1) Equipos del catálogo maestro con sensores vinculados
    for area_nom, eqs_list in (cfg.get("equiposPorArea") or {}).items():
        if areas_permitidas is not None and area_nom not in areas_permitidas:
            continue
        for eq_obj in (eqs_list or []):
            eq_nom = (eq_obj.get("nombre") or "").strip()
            eq_cod = (eq_obj.get("codigo") or "").strip()
            if not eq_nom:
                continue
            eq_key = f"{area_nom.strip().lower()}|{(eq_cod or eq_nom).strip().lower()}"
            if eq_key in seen_keys:
                continue
            # Comprobar si tiene sensores activos
            sens_eq = get_sensores_vinculados_equipo(area_nom, eq_nom, eq_cod)
            if not sens_eq:
                continue
            seen_keys.add(eq_key)
            equipos_cand.append({
                "equipo_key": eq_key,
                "area": area_nom,
                "sala": (eq_obj.get("sala") or "").strip(),
                "equipo": eq_nom,
                "codigo_equipo": eq_cod,
                "perfil": (eq_obj.get("perfil") or "").strip().lower(),
            })

    # 2) Incluir equipos registrados en balizas_config que pudieran no estar aún en equiposPorArea
    for b in balizas_act:
        area_b = (b.get("area") or "").strip()
        eq_b = (b.get("equipo") or "").strip()
        cod_b = (b.get("codigo_equipo") or "").strip()
        if not area_b or not eq_b:
            continue
        if areas_permitidas is not None and area_b not in areas_permitidas:
            continue
        eq_key = f"{area_b.lower()}|{(cod_b or eq_b).lower()}"
        if eq_key in seen_keys:
            continue
        seen_keys.add(eq_key)
        equipos_cand.append({
            "equipo_key": eq_key,
            "area": area_b,
            "sala": (b.get("sala") or "").strip(),
            "equipo": eq_b,
            "codigo_equipo": cod_b,
            "perfil": (b.get("perfil_equipo") or "").strip().lower(),
        })

    resultados = []
    cnt_eleg = cnt_eleg_falla = cnt_ya_hoy = cnt_off = cnt_req_tec = cnt_sin_reg = 0

    for cand in equipos_cand:
        area = cand["area"]
        equipo = cand["equipo"]
        cod_eq = cand["codigo_equipo"]

        tpl = obtener_plantilla_inspeccion_diaria_equipo(
            area, equipo, cod_eq, perfil_hint=cand["perfil"], plantillas_cache=tpls_diarias, cfg=cfg
        )
        if not tpl:
            cnt_sin_reg += 1
            resultados.append({
                **cand,
                "plantilla": None,
                "evaluacion": None,
                "exec_hoy": None,
                "ya_ejecutada_hoy": False,
                "elegible_100": False,
                "estado_lote": "SIN_PLANTILLA",
                "motivo": "Sin plantilla de Inspección Diaria configurada.",
                "resultado_previsto": "-",
            })
            continue

        ev = evaluar_checklist_hibrido_equipo(area, equipo, cod_eq, tpl)
        res_h = ev["resumen"]

        cod_l = cod_eq.lower()
        exec_hoy = (hoy_map["by_cod"].get(cod_l) if cod_l else None) or hoy_map["by_area_eq"].get((area.lower(), equipo.lower()))
        ya_hoy = exec_hoy is not None

        if res_h["auto_falla"] > 0:
            res_prev = "Con fallas"
        elif res_h["auto_obs"] > 0:
            res_prev = "Con observaciones"
        else:
            res_prev = "Conforme"

        reglas_n = len(tpl.get("reglas_iot") or [])
        eleg_100 = bool(res_h["elegible_autonoma"])

        if reglas_n == 0:
            est_lote = "SIN_REGLAS_IOT"
            motivo = "La plantilla diaria no tiene reglas IoT configuradas (100 % manual)."
            cnt_sin_reg += 1
        elif eleg_100 and ya_hoy:
            est_lote = "YA_EJECUTADA_HOY"
            motivo = f"Ya sellada hoy (#{exec_hoy['id']} • {exec_hoy.get('origen_ejecucion', 'Manual')} • {exec_hoy.get('fecha_ejecucion', '')[11:16]})."
            cnt_ya_hoy += 1
        elif eleg_100:
            est_lote = "ELEGIBLE"
            motivo = f"100 % sensores en línea ({res_h['auto_total']}/{res_h['total']} pts Auto IoT) — lista para sellar."
            cnt_eleg += 1
            if res_prev == "Con fallas":
                cnt_eleg_falla += 1
        elif res_h["offline_fallback"] > 0:
            est_lote = "SENSOR_OFFLINE"
            motivo = f"{res_h['offline_fallback']} punto(s) con sensor OFFLINE o sin dato válido (requiere verificación manual)."
            cnt_off += 1
        else:
            est_lote = "REQUIERE_TECNICO"
            partes_m = []
            if res_h["manuales"] > 0:
                partes_m.append(f"{res_h['manuales']} manual(es)")
            if res_h["auditados"] > 0:
                partes_m.append(f"{res_h['auditados']} auditado(s)")
            if res_h["sin_sensor"] > 0:
                partes_m.append(f"{res_h['sin_sensor']} sin sensor vinculado")
            motivo = f"Requiere ronda híbrida en sitio ({', '.join(partes_m)})."
            cnt_req_tec += 1

        resultados.append({
            **cand,
            "plantilla": tpl,
            "evaluacion": ev,
            "exec_hoy": exec_hoy,
            "ya_ejecutada_hoy": ya_hoy,
            "elegible_100": eleg_100,
            "estado_lote": est_lote,
            "motivo": motivo,
            "resultado_previsto": res_prev if eleg_100 else "-",
        })

    orden_est = {
        "ELEGIBLE": 0,
        "SENSOR_OFFLINE": 1,
        "REQUIERE_TECNICO": 2,
        "YA_EJECUTADA_HOY": 3,
        "SIN_REGLAS_IOT": 4,
        "SIN_PLANTILLA": 5,
    }
    resultados.sort(key=lambda r: (orden_est.get(r["estado_lote"], 9), r["area"], r["equipo"]))

    return {
        "fecha": f_target,
        "equipos": resultados,
        "resumen": {
            "total_sensorizados": len(resultados),
            "elegibles_hoy": cnt_eleg,
            "elegibles_con_falla": cnt_eleg_falla,
            "ya_ejecutadas_hoy": cnt_ya_hoy,
            "con_sensor_offline": cnt_off,
            "requieren_tecnico": cnt_req_tec,
            "sin_reglas": cnt_sin_reg,
        },
    }


def sellar_ronda_autonoma_equipo(
    area,
    sala,
    equipo,
    codigo_equipo,
    plantilla,
    autorizado_por="Sistema Automático",
    autorizado_usuario="",
    crear_ticket_si_falla=True,
    prioridad_ticket="Alta",
    observaciones="",
):
    """
    Re-evalúa en vivo la telemetría de un equipo y, solo si el 100 % de sus puntos son AUTO_IOT
    con sensores EN LÍNEA, sella y archiva la Ronda Diaria Autónoma (bloqueado=1, origen='Autónoma IoT').
    """
    ev = evaluar_checklist_hibrido_equipo(area, equipo, codigo_equipo, plantilla)
    if not ev["resumen"]["elegible_autonoma"]:
        return False, (
            f"'{equipo}' no es elegible para sello 100 % autónomo en este instante "
            f"(offline={ev['resumen']['offline_fallback']}, manuales={ev['resumen']['manuales']}, auditados={ev['resumen']['auditados']})."
        ), None, ""

    respuestas = []
    balizas_usadas = []
    for p in ev["puntos"]:
        bid = p.get("baliza_id") or ""
        if bid and bid not in balizas_usadas:
            balizas_usadas.append(bid)
        respuestas.append({
            "tarea": p["tarea"],
            "estado": p["estado_iot"],
            "nota": f"Auto IoT: {p['resumen_sensor']}",
            "origen_punto": "AUTO_IOT",
            "estado_sensor": p["estado_iot"],
            "lectura_sensor": p["resumen_sensor"],
            "baliza_id": bid,
            "trama_id": p.get("trama_id"),
            "ts_lectura": p.get("ts_lectura") or "",
        })

    blz_txt = ", ".join(balizas_usadas[:3]) if balizas_usadas else "IoT"
    auth_tag = f"{(autorizado_por or 'Admin').strip()}" + (f" (@{autorizado_usuario.strip()})" if (autorizado_usuario or "").strip() else "")
    firma_auto = f"Sistema IoT Energy & Control • Auto-Sello [{blz_txt}] • Auth: {auth_tag}"
    obs_base = f"Ronda Diaria generada y sellada automáticamente al 100 % por telemetría en vivo ({blz_txt}). Autorizada por {auth_tag}."
    obs_final = f"{obs_base} | {observaciones.strip()}" if (observaciones or "").strip() else obs_base

    return registrar_inspeccion_digital(
        area=area,
        sala=sala,
        equipo=equipo,
        codigo_equipo=codigo_equipo,
        tipo_inspeccion="Inspección Diaria",
        titulo_checklist=plantilla["titulo"],
        tecnico="Sistema IoT Energy & Control",
        firma_digital=firma_auto,
        respuestas_lista=respuestas,
        observaciones=obs_final,
        fotos_lista=[],
        crear_ticket_si_falla=crear_ticket_si_falla,
        prioridad_ticket=prioridad_ticket,
        solicitante_usuario=f"Sistema IoT ({(autorizado_por or 'Auto').strip()})",
        origen_ejecucion="Autónoma IoT",
        trazabilidad_iot=ev.get("trazabilidad_iot") or [],
    )


def generar_rondas_diarias_autonomas_lote(
    equipos_keys_seleccionados=None,
    areas_filtro=None,
    autorizado_por="Sistema Automático",
    autorizado_usuario="",
    crear_ticket_si_falla=True,
    prioridad_ticket="Alta",
    permitir_repetir_hoy=False,
):
    """
    Ejecuta en lote la generación y sellado de Rondas Diarias Autónomas para todos los equipos
    100 % sensorizados elegibles (o un subconjunto seleccionado), re-validando conectividad en vivo
    antes de sellar cada equipo y abriendo tickets correctivos automáticos únicamente si hay fallas reales.
    """
    eval_lote = evaluar_lote_rondas_diarias_autonomas(areas_filtro=areas_filtro)
    keys_set = {k.strip().lower() for k in equipos_keys_seleccionados} if equipos_keys_seleccionados is not None else None

    generadas = []
    omitidas = []
    errores = []

    for item in eval_lote["equipos"]:
        ek = item["equipo_key"].lower()
        if keys_set is not None and ek not in keys_set:
            continue
        if not item["elegible_100"]:
            omitidas.append({"equipo": item["equipo"], "motivo": item["motivo"]})
            continue
        if item["ya_ejecutada_hoy"] and not permitir_repetir_hoy:
            omitidas.append({"equipo": item["equipo"], "motivo": item["motivo"]})
            continue

        ok_s, msg_s, new_id, tkt_cod = sellar_ronda_autonoma_equipo(
            area=item["area"],
            sala=item["sala"],
            equipo=item["equipo"],
            codigo_equipo=item["codigo_equipo"],
            plantilla=item["plantilla"],
            autorizado_por=autorizado_por,
            autorizado_usuario=autorizado_usuario,
            crear_ticket_si_falla=crear_ticket_si_falla,
            prioridad_ticket=prioridad_ticket,
        )
        if ok_s:
            generadas.append({
                "id": new_id,
                "area": item["area"],
                "equipo": item["equipo"],
                "codigo_equipo": item["codigo_equipo"],
                "resultado": item["resultado_previsto"],
                "ticket_codigo": tkt_cod or "",
                "mensaje": msg_s,
            })
        else:
            errores.append({"equipo": item["equipo"], "motivo": msg_s})

    return {
        "ok": True,
        "fecha": eval_lote["fecha"],
        "generadas": generadas,
        "omitidas": omitidas,
        "errores": errores,
        "total_generadas": len(generadas),
        "tickets_creados": sum(1 for g in generadas if g.get("ticket_codigo")),
    }


# ==============================================================================
# AUTONOMÍA COMPLETA: INVENTARIO DE REPUESTOS CRÍTICOS, KITS PM Y REQUISICIÓN
# ==============================================================================

def get_repuestos_inventario():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM repuestos_inventario ORDER BY codigo ASC, nombre ASC")
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        d["stock_actual"] = float(d.get("stock_actual") or 0.0)
        d["stock_minimo"] = float(d.get("stock_minimo") or 0.0)
        d["costo_unitario"] = float(d.get("costo_unitario") or 0.0)
        if d["stock_actual"] <= 0:
            d["estado_stock"] = "🔴 Sin Stock"
        elif d["stock_actual"] <= d["stock_minimo"]:
            d["estado_stock"] = "🟡 Stock Bajo"
        else:
            d["estado_stock"] = "🟢 Óptimo"
        rows.append(d)
    conn.close()
    return rows


def save_repuesto_inventario(data, repuesto_id=None):
    cod = (data.get("codigo") or "").strip().upper()
    nom = (data.get("nombre") or "").strip()
    if not cod or not nom:
        return False, "Ingresa código y nombre del repuesto."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    vals = (
        cod, nom, (data.get("categoria") or "General").strip(),
        (data.get("unidad") or "Und").strip(),
        max(0.0, float(data.get("stock_actual") or 0.0)),
        max(0.0, float(data.get("stock_minimo") or 1.0)),
        max(0.0, float(data.get("costo_unitario") or 0.0)),
        (data.get("ubicacion") or "Almacén Mant.").strip(),
        (data.get("equipos_asociados") or "").strip(),
        (data.get("frecuencias_pm") or "M,T,S,A").strip().upper(),
    )
    if repuesto_id is not None:
        c.execute(f"""
            UPDATE repuestos_inventario
            SET codigo={ph}, nombre={ph}, categoria={ph}, unidad={ph}, stock_actual={ph},
                stock_minimo={ph}, costo_unitario={ph}, ubicacion={ph}, equipos_asociados={ph}, frecuencias_pm={ph}
            WHERE id={ph}
        """, vals + (int(repuesto_id),))
        msg = f"Repuesto '{nom}' actualizado."
    else:
        c.execute(f"""
            INSERT INTO repuestos_inventario (
                codigo, nombre, categoria, unidad, stock_actual, stock_minimo,
                costo_unitario, ubicacion, equipos_asociados, frecuencias_pm
            ) VALUES ({', '.join([ph]*10)})
        """, vals)
        msg = f"Repuesto '{nom}' ({cod}) agregado al inventario."
    conn.commit()
    conn.close()
    return True, msg


def delete_repuesto_inventario(repuesto_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM repuestos_inventario WHERE id = {ph}", (int(repuesto_id),))
    conn.commit()
    conn.close()


def registrar_consumo_repuesto(repuesto_id, cantidad, referencia_ot="", equipo="", usuario="", nota=""):
    qty = float(cantidad or 0.0)
    if qty <= 0:
        return False, "La cantidad debe ser mayor que cero.", False
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT codigo, nombre, stock_actual, stock_minimo, unidad, costo_unitario FROM repuestos_inventario WHERE id = {ph}", (int(repuesto_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Repuesto no encontrado.", False
    cod, nom, stk_act, stk_min, und, c_unit = row
    nuevo_stk = max(0.0, round(float(stk_act) - qty, 2))
    c.execute(f"UPDATE repuestos_inventario SET stock_actual = {ph} WHERE id = {ph}", (nuevo_stk, int(repuesto_id)))
    c.execute(f"""
        INSERT INTO repuestos_movimientos (
            repuesto_id, codigo_repuesto, nombre_repuesto, tipo, cantidad,
            referencia_ot, equipo, usuario, fecha, nota, costo_unitario
        ) VALUES ({', '.join([ph]*11)})
    """, (
        int(repuesto_id), cod, nom, "Consumo", qty, referencia_ot, equipo,
        usuario, datetime.now().strftime("%Y-%m-%d %H:%M"), nota, float(c_unit or 0.0)
    ))
    conn.commit()
    conn.close()
    bajo_min = nuevo_stk <= float(stk_min)
    if bajo_min:
        registrar_alerta_automatica(
            tipo="Stock Bajo",
            severidad="Alta" if nuevo_stk <= 0 else "Media",
            titulo=f"Requisición requerida: {nom} ({cod})",
            detalle=f"Stock actual {nuevo_stk:g} {und} ≤ mínimo ({stk_min:g} {und}) tras consumo en {referencia_ot or equipo}.",
            referencia=cod
        )
    return True, f"{nom}: -{qty:g} {und} (queda {nuevo_stk:g})", bajo_min


def registrar_entrada_repuesto(repuesto_id, cantidad, usuario="", nota="Reposición de compra"):
    qty = float(cantidad or 0.0)
    if qty <= 0:
        return False, "La cantidad de ingreso debe ser mayor que cero."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT codigo, nombre, stock_actual, unidad FROM repuestos_inventario WHERE id = {ph}", (int(repuesto_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Repuesto no encontrado."
    cod, nom, stk_act, und = row
    nuevo_stk = round(float(stk_act) + qty, 2)
    c.execute(f"UPDATE repuestos_inventario SET stock_actual = {ph} WHERE id = {ph}", (nuevo_stk, int(repuesto_id)))
    c.execute(f"""
        INSERT INTO repuestos_movimientos (
            repuesto_id, codigo_repuesto, nombre_repuesto, tipo, cantidad,
            referencia_ot, equipo, usuario, fecha, nota
        ) VALUES ({', '.join([ph]*10)})
    """, (
        int(repuesto_id), cod, nom, "Entrada", qty, "COMPRA", "",
        usuario, datetime.now().strftime("%Y-%m-%d %H:%M"), nota
    ))
    conn.commit()
    conn.close()
    return True, f"Ingreso registrado: +{qty:g} {und} de {nom} (Stock actual: {nuevo_stk:g})."


def get_repuestos_movimientos(limite=60):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM repuestos_movimientos ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def verificar_kits_pm_proximos(anio, mes):
    """Cruza los PMs pendientes del mes contra el inventario y alerta si falta algún kit/repuesto asociado."""
    items_pend = [it for it in get_plan_items(str(anio), mes) if it.get("estado") != "Ejecutado"]
    repuestos = get_repuestos_inventario()
    faltantes = []
    for it in items_pend:
        i_cod = (it.get("codigo_equipo") or "").strip().lower()
        i_eq = _norm_txt_plan(it.get("equipo", ""))
        cods_f = {p.strip().upper() for p in str(it.get("codigo_frec") or "M").split("+") if p.strip()}
        for rep in repuestos:
            asocs = [x.strip().lower() for x in (rep.get("equipos_asociados") or "").split(",") if x.strip()]
            frecs = {x.strip().upper() for x in (rep.get("frecuencias_pm") or "").split(",") if x.strip()}
            aplica_eq = any((i_cod and a == i_cod) or (a and a in i_eq) for a in asocs)
            aplica_frec = (not frecs) or bool(cods_f.intersection(frecs))
            if aplica_eq and aplica_frec and rep["stock_actual"] <= rep["stock_minimo"]:
                faltantes.append({
                    "equipo": it["equipo"],
                    "codigo_equipo": it.get("codigo_equipo", ""),
                    "fecha_programada": formatear_fecha_corta_es(it.get("fecha_programada", "")) or f"{mes} {anio}",
                    "tipo_pm": it.get("tipo_pm", ""),
                    "repuesto": f"{rep['nombre']} ({rep['codigo']})",
                    "stock_actual": rep["stock_actual"],
                    "stock_minimo": rep["stock_minimo"],
                    "unidad": rep["unidad"],
                    "estado": rep["estado_stock"],
                })
    return faltantes


# ==============================================================================
# AUTONOMÍA COMPLETA: DETECTOR DE MALOS ACTORES (REINCIDENCIA) + 5 PORQUÉS (RCA)
# ==============================================================================

def detectar_malos_actores(anio, mes="Todos", umbral_fallas=3):
    """Detecta equipos reincidentes ('Malos Actores') con >= umbral_fallas o fallas repetitivas."""
    fallas = [
        f for f in get_historial_fallas()
        if str(f.get("anio")) == str(anio) and (mes == "Todos" or f.get("mes") == mes)
    ]
    agrup = {}
    for f in fallas:
        key = (f.get("area", ""), f.get("equipo", "Sin especificar"), f.get("codigo_equipo", ""))
        rec = agrup.setdefault(key, {
            "area": f.get("area", ""),
            "equipo": f.get("equipo", "Sin especificar"),
            "codigo_equipo": f.get("codigo_equipo", ""),
            "averias": 0,
            "tiempo_hrs": 0.0,
            "modos": {},
        })
        rec["averias"] += int(f.get("averias") or 1)
        rec["tiempo_hrs"] = round(rec["tiempo_hrs"] + float(f.get("tiempo") or 0.0), 2)
        modo = f.get("detalle") or "General"
        rec["modos"][modo] = rec["modos"].get(modo, 0) + int(f.get("averias") or 1)

    malos = []
    for rec in agrup.values():
        modo_top = max(rec["modos"].items(), key=lambda x: x[1]) if rec["modos"] else ("General", 0)
        if rec["averias"] >= int(umbral_fallas) or rec["tiempo_hrs"] >= 8.0:
            if modo_top[0] == "Eléctrica":
                sug = "Añadir termografía, Megger y ajuste de bornes en PM Mensual."
            elif modo_top[0] == "Mecánica":
                sug = "Acortar intervalo de lubricación, alineación y monitoreo de vibración."
            elif modo_top[0] == "Neumática":
                sug = "Inspeccionar unidad FRL, electroválvulas y fugas en PM Semanal/Mensual."
            else:
                sug = "Realizar análisis 5 Porqués (RCA) y reforzar checklist preventivo del activo."
            malos.append({
                "area": rec["area"],
                "equipo": rec["equipo"],
                "codigo_equipo": rec["codigo_equipo"],
                "averias": rec["averias"],
                "tiempo_hrs": rec["tiempo_hrs"],
                "modo_predominante": f"{modo_top[0]} ({modo_top[1]}x)",
                "recomendacion_pm": sug,
            })
    malos.sort(key=lambda x: (-x["averias"], -x["tiempo_hrs"]))
    return malos


def save_analisis_rca(data):
    if not (data.get("equipo") or "").strip() or not (data.get("problema") or "").strip() or not (data.get("causa_raiz") or "").strip():
        return False, "Completa al menos el Equipo, Problema y Causa Raíz."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO analisis_rca (
            fecha, area, equipo, codigo_equipo, problema,
            porque_1, porque_2, porque_3, porque_4, porque_5,
            causa_raiz, accion_correctiva, ajuste_pm_sugerido, responsable, estado
        ) VALUES ({', '.join([ph]*15)})
    """, (
        datetime.now().strftime("%Y-%m-%d"),
        data.get("area", ""), data["equipo"].strip(), data.get("codigo_equipo", ""),
        data["problema"].strip(),
        data.get("porque_1", "").strip(), data.get("porque_2", "").strip(),
        data.get("porque_3", "").strip(), data.get("porque_4", "").strip(),
        data.get("porque_5", "").strip(),
        data["causa_raiz"].strip(), (data.get("accion_correctiva") or "").strip(),
        (data.get("ajuste_pm_sugerido") or "").strip(), (data.get("responsable") or "").strip(),
        data.get("estado", "Abierto"),
    ))
    conn.commit()
    conn.close()
    return True, f"Análisis 5 Porqués (RCA) guardado para '{data['equipo']}'."


def get_analisis_rca(limite=50):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM analisis_rca ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def update_rca_estado(rca_id, nuevo_estado):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE analisis_rca SET estado = {ph} WHERE id = {ph}", (nuevo_estado, int(rca_id)))
    conn.commit()
    conn.close()


# ==============================================================================
# AUTONOMÍA COMPLETA: ALERTAS AUTOMÁTICAS, DESPACHO 48H, ESCALAMIENTO Y AUTO-OT IOT
# ==============================================================================

def registrar_alerta_automatica(tipo, severidad, titulo, detalle="", referencia="", canal_enviado="Portal"):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    # Evitar duplicar la misma alerta activa en el mismo día
    hoy_pref = datetime.now().strftime("%Y-%m-%d")
    c.execute(f"""
        SELECT COUNT(*) FROM alertas_automaticas
        WHERE estado = 'Activa' AND tipo = {ph} AND referencia = {ph} AND timestamp LIKE {ph}
    """, (tipo, referencia, f"{hoy_pref}%"))
    if c.fetchone()[0] > 0:
        conn.close()
        return False
    c.execute(f"""
        INSERT INTO alertas_automaticas (timestamp, tipo, severidad, titulo, detalle, referencia, estado, canal_enviado)
        VALUES ({', '.join([ph]*8)})
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M"), tipo, severidad, titulo, detalle, referencia, "Activa", canal_enviado
    ))
    conn.commit()
    conn.close()
    return True


def get_alertas_automaticas(solo_activas=False, limite=60):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    where = "WHERE estado = 'Activa'" if solo_activas else ""
    c.execute(f"SELECT * FROM alertas_automaticas {where} ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def marcar_alerta_atendida(alerta_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"UPDATE alertas_automaticas SET estado = 'Atendida' WHERE id = {ph}", (int(alerta_id),))
    conn.commit()
    conn.close()


def marcar_todas_alertas_atendidas(tipo=None, severidad=None):
    """Marca como Atendidas todas las alertas activas (con filtros opcionales por tipo y severidad)."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds = ["estado = 'Activa'"]
    params = []
    if tipo and tipo != "Todos":
        conds.append(f"tipo = {ph}")
        params.append(tipo)
    if severidad and severidad != "Todas":
        conds.append(f"severidad = {ph}")
        params.append(severidad)
    c.execute(f"UPDATE alertas_automaticas SET estado = 'Atendida' WHERE {' AND '.join(conds)}", tuple(params))
    n_upd = max(0, c.rowcount or 0)
    conn.commit()
    conn.close()
    return n_upd


def get_alertas_automaticas_live(solo_activas=False, limite=100):
    """Consulta directa (sin caché) de alertas automáticas para el Centro de Alarmas."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    where = "WHERE estado = 'Activa'" if solo_activas else ""
    c.execute(f"SELECT * FROM alertas_automaticas {where} ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_conteo_alertas_activas_live():
    """Consulta ultrarrápida (sin caché) del número de alertas activas para el badge del menú lateral."""
    conn, _ = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT COUNT(*) FROM alertas_automaticas WHERE estado = 'Activa'")
        row = c.fetchone()
        return int(row[0] or 0) if row else 0
    except Exception:
        return 0
    finally:
        conn.close()


def generar_resumen_despacho_48h(anio, mes, dias_adelante=2):
    """Genera el resumen de equipos con PM programado en las próximas 48h (o N días) para notificar a Producción."""
    items = get_plan_items(str(anio), mes)
    hoy = date.today()
    hasta = hoy + timedelta(days=int(dias_adelante))
    proximos = []
    for it in items:
        if it.get("estado") == "Ejecutado":
            continue
        f_p = (it.get("fecha_programada") or "").strip()[:10]
        if not f_p:
            continue
        try:
            dt_f = datetime.strptime(f_p, "%Y-%m-%d").date()
            if hoy <= dt_f <= hasta:
                proximos.append(it)
        except Exception:
            continue
    proximos.sort(key=lambda x: (x.get("fecha_programada", ""), x.get("hora_inicio", "")))
    if not proximos:
        txt = f"No hay mantenimientos preventivos agendados entre {hoy.strftime('%d/%m/%Y')} y {hasta.strftime('%d/%m/%Y')}."
    else:
        lineas = [
            f"📅 AVISO DE MANTENIMIENTO PREVENTIVO ({hoy.strftime('%d/%m/%Y')} al {hasta.strftime('%d/%m/%Y')})",
            f"Se solicita liberar los siguientes {len(proximos)} equipo(s) según agenda acordada:",
            "",
        ]
        for it in proximos:
            fc = formatear_fecha_corta_es(it["fecha_programada"])
            hr = f"{it.get('hora_inicio','08:00')}–{it.get('hora_fin','10:00')}"
            cod = f"[{it['codigo_equipo']}] " if it.get("codigo_equipo") else ""
            tec = f" | {it['tecnico_slot']}" if it.get("tecnico_slot") else ""
            lineas.append(f"• {fc} ({hr}) — {it['area']}: {cod}{it['equipo']} ({it.get('tipo_pm','PM')}){tec}")
        lineas.append("")
        lineas.append("Si Producción requiere mover algún equipo por pedido urgente de cliente, favor solicitar el cambio en el Portal.")
        txt = "\n".join(lineas)
    return {"items": proximos, "texto": txt}


def detectar_escalamientos_mttr(horas_limite=None):
    """Detecta tickets abiertos que superan el límite MTTR configurado (o horas_limite)."""
    lim = float(horas_limite if horas_limite is not None else get_meta_mttr("GLOBAL"))
    abiertos = get_tickets("Abierto")
    ahora = datetime.now()
    escalados = []
    for t in abiertos:
        f_v = (t.get("fecha_visual") or "").strip()
        h_v = (t.get("hora_visual") or "").strip()
        horas_abierto = None
        if f_v and h_v:
            for fmt in ("%d/%m/%Y %I:%M %p", "%d/%m/%Y %H:%M"):
                try:
                    dt_c = datetime.strptime(f"{f_v} {h_v}", fmt)
                    horas_abierto = round(max(0.0, (ahora - dt_c).total_seconds() / 3600.0), 1)
                    break
                except Exception:
                    continue
        if horas_abierto is not None and horas_abierto >= lim:
            escalados.append({
                "codigo": t["codigo"],
                "area": t["area"],
                "equipo": t.get("equipo") or t.get("sala") or "",
                "tipo": t.get("tipo_tarea") or "Sin clasificar",
                "horas_abierto": horas_abierto,
                "limite_hrs": lim,
                "solicitante": t.get("solicitante", ""),
            })
    escalados.sort(key=lambda x: -x["horas_abierto"])
    return escalados


def verificar_y_crear_ot_automatica_iot(item_tel, cfg_notif=None):
    """
    Crea automáticamente una OT (sin duplicar si ya hay una abierta para ese equipo) cuando:
      - La baliza está en estado 'ALARMA' (si auto_ot_iot_alarma está activo), o
      - El horómetro supera el % configurado del intervalo PM (por defecto 90%).
    """
    cfg_n = cfg_notif or (get_config().get("notificaciones_cfg") or {})
    auto_al = bool(cfg_n.get("auto_ot_iot_alarma", False))
    auto_pm = bool(cfg_n.get("auto_ot_iot_horometro", False))
    umbral_pm = float(cfg_n.get("auto_ot_iot_horometro_pct", 90.0))

    if not auto_al and not auto_pm:
        return None

    cod_eq = item_tel.get("codigo_equipo", "")
    eq_nom = item_tel.get("equipo", "")
    abiertos = get_tickets_abiertos_live()
    ya_abierto = any(
        (cod_eq and (t.get("codigo_equipo") or "").lower() == cod_eq.lower())
        or (eq_nom and (t.get("equipo") or "").lower() == eq_nom.lower())
        for t in abiertos
    )
    if ya_abierto:
        return None

    disparo_tipo = None
    motivo = ""
    if auto_al and item_tel.get("estado") == "ALARMA":
        disparo_tipo = "Correctivo"
        motivo = f"[AUTO-OT BALIZA {item_tel['baliza_id']}] ALARMA CRÍTICA: " + " | ".join(item_tel.get("alertas") or ["Anomalía detectada"])
    elif auto_pm:
        horo = float(item_tel.get("horometro_hrs") or 0.0)
        pm_int = float(item_tel.get("pm_intervalo_hrs") or 2000.0)
        pct = (horo / pm_int * 100.0) if pm_int > 0 else 0.0
        if pct >= umbral_pm:
            disparo_tipo = "Preventivo"
            motivo = f"[AUTO-OT HORÓMETRO {item_tel['baliza_id']}] Equipo al {pct:.1f}% del intervalo PM ({horo:.1f} / {pm_int:.0f} hrs)."

    if not disparo_tipo:
        return None

    now_t = datetime.now()
    code = get_next_ticket_code()
    ok, _ = create_ticket({
        "codigo": code,
        "anio": str(now_t.year),
        "mes": NOMBRES_MESES[now_t.month - 1],
        "fechaVisual": now_t.strftime("%d/%m/%Y"),
        "horaVisual": now_t.strftime("%I:%M %p").lstrip("0"),
        "area": item_tel.get("area", "Servicios Industriales"),
        "sala": item_tel.get("sala") or "Planta",
        "equipo": eq_nom,
        "codigoEquipo": cod_eq,
        "solicitante": f"Baliza IoT ({item_tel['baliza_id']})",
        "codigoEmpleado": "AUTO-IOT",
        "origen": "Mantenimiento",
        "tipoTarea": disparo_tipo,
        "descripcion": motivo,
        "prioridad": "Crítica" if disparo_tipo == "Correctivo" else "Media",
        "tecnicoAsignado": "AUTO",
    })
    if ok:
        registrar_alerta_automatica(
            tipo="Auto-OT IoT",
            severidad="Alta" if disparo_tipo == "Correctivo" else "Media",
            titulo=f"OT {code} generada automáticamente para {eq_nom}",
            detalle=motivo,
            referencia=code
        )
        return code
    return None


def escanear_todas_balizas_auto_ot(cfg_notif=None, umbral_offline_seg=90):
    """
    Escanea en bloque TODAS las balizas, nodos EC-Air y EC-Hydro activos en una sola consulta,
    sin importar qué pantalla o dispositivo tenga abierto el usuario.
    Si algún dispositivo está EN LÍNEA y reporta ALARMA (o supera el % de horómetro PM),
    genera automáticamente su Orden de Trabajo (sin duplicar tickets abiertos).
    Retorna lista de dicts con las OTs creadas en este barrido.
    """
    cfg_n = cfg_notif or (get_config().get("notificaciones_cfg") or {})
    if not bool(cfg_n.get("auto_ot_iot_alarma", False)) and not bool(cfg_n.get("auto_ot_iot_horometro", False)):
        return []

    balizas = get_balizas_config(solo_activas=True)
    if not balizas:
        return []

    ultimas_map = get_ultima_telemetria_por_balizas()
    if not ultimas_map:
        return []

    creadas = []
    for b in balizas:
        bid_up = str(b.get("baliza_id") or "").strip().upper()
        raw_row = ultimas_map.get(bid_up)
        if not raw_row:
            continue

        modo_hw = normalizar_modo_hardware(
            b.get("modo_hardware"), baliza_id=b["baliza_id"], perfil_equipo=b.get("perfil_equipo", "")
        )
        es_demo = (int(b.get("es_demo") or 0) == 1)
        default_to = MODOS_HARDWARE_BALIZA.get(modo_hw, {}).get("offline_default_seg", 90)
        to_seg = max(int(umbral_offline_seg or 90), int(default_to))

        if not es_demo:
            conn_info = evaluar_conectividad_baliza(raw_row, umbral_offline_seg=to_seg)
            if not conn_info.get("en_linea", False):
                continue

        item = dict(raw_row)
        item["baliza_id"] = b["baliza_id"]
        item["codigo_equipo"] = b["codigo_equipo"]
        item["equipo"] = b["equipo"]
        item["area"] = b["area"]
        item["sala"] = b.get("sala", "")
        item["perfil_equipo"] = b["perfil_equipo"]
        item["ct_ratio"] = b["ct_ratio"]
        item["pm_intervalo_hrs"] = b["pm_intervalo_hrs"]

        estado_eval, alertas_eval = evaluar_telemetria_rev21(
            item, modulos=b["modulos"], modo_hardware=modo_hw, baliza_cfg=b
        )
        item["estado"] = estado_eval
        item["alertas"] = alertas_eval

        ot_cod = verificar_y_crear_ot_automatica_iot(item, cfg_notif=cfg_n)
        if ot_cod:
            creadas.append({
                "codigo": ot_cod,
                "baliza_id": b["baliza_id"],
                "equipo": b["equipo"],
                "area": b["area"],
                "sala": b.get("sala", ""),
                "tipo": "Correctivo" if estado_eval == "ALARMA" else "Preventivo",
                "motivo": " | ".join(alertas_eval[:3]) if alertas_eval else "Alarma automática IoT",
            })

    return creadas


def enviar_correo_smtp(smtp_cfg, destinatarios_str, asunto, cuerpo):
    """Envía un correo usando smtplib de la librería estándar de Python."""
    import smtplib
    from email.mime.text import MIMEText

    host = (smtp_cfg.get("smtp_host") or "").strip()
    port = int(smtp_cfg.get("smtp_port") or 587)
    user = (smtp_cfg.get("smtp_user") or "").strip()
    pwd = (smtp_cfg.get("smtp_pass") or "").strip()
    dests = [d.strip() for d in str(destinatarios_str or "").replace(";", ",").split(",") if d.strip()]
    if not host or not user or not pwd or not dests:
        return False, "Completa servidor SMTP, usuario, contraseña y al menos un correo destinatario."
    try:
        msg = MIMEText(cuerpo, "plain", "utf-8")
        msg["Subject"] = asunto
        msg["From"] = user
        msg["To"] = ", ".join(dests)
        with smtplib.SMTP(host, port, timeout=12) as server:
            server.starttls()
            server.login(user, pwd)
            server.sendmail(user, dests, msg.as_string())
        return True, f"Correo enviado exitosamente a {len(dests)} destinatario(s)."
    except Exception as e:
        return False, f"Error al enviar correo SMTP: {e}"


def enviar_mensaje_telegram(bot_token, chat_id, texto):
    """Envía un mensaje a Telegram usando urllib estándar (sin dependencias externas)."""
    import urllib.request
    import urllib.parse

    tok = (bot_token or "").strip()
    cid = (chat_id or "").strip()
    if not tok or not cid:
        return False, "Configura el Bot Token y el Chat ID de Telegram."
    try:
        url = f"https://api.telegram.org/bot{tok}/sendMessage"
        payload = urllib.parse.urlencode({"chat_id": cid, "text": texto}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            if resp.status == 200:
                return True, "Notificación enviada por Telegram correctamente."
            return False, f"Telegram respondió código HTTP {resp.status}."
    except Exception as e:
        return False, f"Error al enviar por Telegram: {e}"


# ==============================================================================
# AUTONOMÍA COMPLETA: HOJA DE VIDA DIGITAL Y DOCUMENTOS DEL EQUIPO (QR)
# ==============================================================================

def add_documento_equipo(area, equipo, codigo_equipo, titulo, tipo_doc="Manual", url_referencia="", notas=""):
    if not (titulo or "").strip():
        return False, "Ingresa el título del documento o plano."
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO equipos_documentos (area, codigo_equipo, equipo, titulo, tipo_doc, url_referencia, notas, fecha_carga)
        VALUES ({', '.join([ph]*8)})
    """, (
        area, codigo_equipo, equipo, titulo.strip(), tipo_doc,
        (url_referencia or "").strip(), (notas or "").strip(),
        datetime.now().strftime("%Y-%m-%d")
    ))
    conn.commit()
    conn.close()
    return True, f"Documento '{titulo.strip()}' adjuntado a la Hoja de Vida."


def get_documentos_equipo(equipo, codigo_equipo=""):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    if codigo_equipo:
        c.execute(
            f"SELECT * FROM equipos_documentos WHERE LOWER(codigo_equipo) = LOWER({ph}) OR LOWER(equipo) = LOWER({ph}) ORDER BY id DESC",
            (codigo_equipo.strip(), equipo.strip())
        )
    else:
        c.execute(
            f"SELECT * FROM equipos_documentos WHERE LOWER(equipo) = LOWER({ph}) ORDER BY id DESC",
            (equipo.strip(),)
        )
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_all_documentos_equipos(limite=500):
    """Retorna todos los documentos adjuntos en Hojas de Vida de equipos."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM equipos_documentos ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def delete_documento_equipo(doc_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM equipos_documentos WHERE id = {ph}", (int(doc_id),))
    conn.commit()
    conn.close()


def get_hoja_vida_equipo(area, equipo, codigo_equipo=""):
    """Consolida toda la historia clínica de un activo: fallas, tickets, PMs futuros, checklists, repuestos, RCA y documentos."""
    cod_l = (codigo_equipo or "").strip().lower()
    eq_l = (equipo or "").strip().lower()

    def _match(rec):
        rc = (rec.get("codigo_equipo") or "").strip().lower()
        re_n = (rec.get("equipo") or "").strip().lower()
        return (cod_l and rc == cod_l) or (eq_l and re_n == eq_l)

    fallas = [f for f in get_historial_fallas() if _match(f)]
    tickets = [t for t in (get_tickets("Abierto") + get_tickets("Cerrado")) if _match(t)]
    checklists = get_checklist_ejecuciones(equipo=equipo, codigo_equipo=codigo_equipo, limite=30)
    docs = get_documentos_equipo(equipo, codigo_equipo)
    rcas = [r for r in get_analisis_rca(limite=100) if _match(r)]

    # Buscar próximas fechas programadas en el año actual y siguiente
    cur_y = str(datetime.now().year)
    plan_items = [it for it in (get_plan_items(cur_y) + get_plan_items(str(int(cur_y) + 1))) if _match(it)]

    # Repuestos vinculados
    reps = []
    for r in get_repuestos_inventario():
        asocs = [x.strip().lower() for x in (r.get("equipos_asociados") or "").split(",") if x.strip()]
        if any((cod_l and a == cod_l) or (a and a in eq_l) for a in asocs):
            reps.append(r)

    return {
        "area": area,
        "equipo": equipo,
        "codigo_equipo": codigo_equipo,
        "fallas": fallas,
        "tickets": tickets,
        "plan_items": plan_items,
        "checklists": checklists,
        "repuestos": reps,
        "rcas": rcas,
        "documentos": docs,
        "total_averias": sum(int(f.get("averias") or 1) for f in fallas),
        "horas_parada": round(sum(float(f.get("tiempo") or 0.0) for f in fallas), 2),
    }
# ==============================================================================
# MOTOR INTELIGENTE DE AUTO-ASIGNACIÓN DE OTs (4 FILTROS EN CASCADA)
# + REASIGNACIÓN RÁPIDA + URGENCIAS + CARGA ABIERTA + SALUD PLAN + PRÓXIMOS 7 DÍAS
# ==============================================================================

def _turno_compatible_ahora(turno_str, ahora_dt=None):
    """Retorna 0 si el turno coincide con el día/hora actual, 1 si es otro turno."""
    dt = ahora_dt or datetime.now()
    t = _norm_txt_plan(turno_str)
    es_fds = dt.weekday() >= 5
    hora = dt.hour

    if es_fds:
        return 0 if ("fin de semana" in t or "mixto" in t) else 1
    if hora >= 21 or hora < 6:
        return 0 if ("nocturno" in t or "mixto" in t) else 1
    if 6 <= hora < 18:
        return 0 if ("diurno" in t or "mixto" in t or not t) else 1
    return 0 if ("mixto" in t or "nocturno" in t) else 1


def sugerir_tecnico_ot(area="", equipo="", sala="", tipo_falla="", descripcion="", fecha_iso=None):
    """
    Motor inteligente de asignación de OTs (4 filtros en cascada):
      1. Disponibilidad hoy (activos y sin ausencia/vacaciones en la fecha).
      2. Especialidad compatible (inferida por equipo/área/sala/falla/descripción > Multidisciplinario > Apoyo).
      3. Turno vigente (Diurno / Mixto / Fin de Semana / Nocturno según día y hora).
      4. Menor carga actual (OTs abiertas asignadas + PMs pendientes agendados para hoy).
    """
    hoy_dt = datetime.now()
    hoy_s = (fecha_iso or hoy_dt.strftime("%Y-%m-%d"))[:10]

    tecs_activos = get_tecnicos_planta(solo_activos=True)
    if not tecs_activos:
        return {"tecnico": "", "especialidad": "", "carga": 0, "motivo": "Sin técnicos activos en plantilla"}

    # Filtro 1: Disponibilidad hoy (descartar ausentes/vacaciones)
    disponibles = [t for t in tecs_activos if not _tecnico_esta_ausente(t, hoy_s)]
    if not disponibles:
        disponibles = list(tecs_activos)
        nota_disp = "Todos con ausencia hoy (respaldo)"
    else:
        nota_disp = "Disponible hoy"

    # Filtro 2: Especialidad requerida
    esp_req = inferir_especialidad_equipo({
        "area": area,
        "equipo": equipo,
        "sala": sala,
        "disciplina": f"{tipo_falla} {descripcion}",
    })

    # Carga actual: OTs abiertas + PMs pendientes hoy
    abiertos = get_tickets_abiertos_live()
    pms_anio = get_plan_items(str(hoy_dt.year))
    pms_hoy = [
        it for it in pms_anio
        if it.get("estado") != "Ejecutado" and (it.get("fecha_programada") or "").strip()[:10] == hoy_s
    ]

    candidatos = []
    for t in disponibles:
        tnom = t["nombre"]
        tnom_l = _norm_txt_plan(tnom)
        esp_t = t.get("especialidad") or "Multidisciplinario"

        if esp_t == esp_req:
            pen_esp = 0
        elif esp_t == "Multidisciplinario" or esp_req == "Multidisciplinario":
            pen_esp = 1
        else:
            pen_esp = 2

        pen_turno = _turno_compatible_ahora(t.get("turno", ""), hoy_dt)

        cnt_tkts = sum(
            1 for tk in abiertos
            if _norm_txt_plan(tk.get("tecnico_asignado") or "") == tnom_l
        )
        cnt_pms = sum(
            1 for pm in pms_hoy
            if tnom_l and (tnom_l in _norm_txt_plan(pm.get("tecnico_slot") or ""))
        )
        carga = cnt_tkts + cnt_pms
        candidatos.append((pen_esp, pen_turno, carga, t["id"], t, cnt_tkts, cnt_pms))

    candidatos.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    pen_esp, pen_turno, carga, _, best_t, c_tk, c_pm = candidatos[0]

    esp_lbl = f"Especialidad {best_t['especialidad']}" if pen_esp == 0 else f"Apoyo {best_t['especialidad']} (req. {esp_req})"
    turno_lbl = "Turno vigente" if pen_turno == 0 else f"Turno {best_t.get('turno', '')}"
    motivo = f"{nota_disp} • {esp_lbl} • {turno_lbl} • Carga: {c_tk} OT(s) + {c_pm} PM hoy"
    return {
        "tecnico": best_t["nombre"],
        "especialidad": best_t["especialidad"],
        "carga": carga,
        "motivo": motivo,
    }


def update_ticket_asignacion(codigo, tecnico_asignado=None, prioridad=None):
    """Permite al supervisor de Mantenimiento reasignar técnico o prioridad en 1 clic sin cerrar ni recrear el ticket."""
    cod = (codigo or "").strip()
    if not cod:
        return False, "Código de ticket inválido."
    sets, params = [], []
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    if tecnico_asignado is not None:
        sets.append(f"tecnico_asignado = {ph}")
        params.append(str(tecnico_asignado).strip())
    if prioridad is not None and str(prioridad).strip() in PRIORIDADES_TICKET:
        sets.append(f"prioridad = {ph}")
        params.append(str(prioridad).strip())
    if not sets:
        conn.close()
        return False, "No se indicaron cambios."

    params.append(cod)
    c.execute(f"UPDATE tickets SET {', '.join(sets)} WHERE LOWER(codigo) = LOWER({ph}) AND estado = 'Abierto'", tuple(params))
    upd = c.rowcount or 0
    conn.commit()
    conn.close()
    if upd == 0:
        return False, f"No se encontró el ticket abierto '{cod}'."
    return True, f"Ticket {cod} actualizado correctamente."


def _horas_abierto_ticket(t, ahora_dt=None):
    ahora = ahora_dt or datetime.now()
    f_v = (t.get("fecha_visual") or "").strip()
    h_v = (t.get("hora_visual") or "").strip()
    if f_v and h_v:
        for fmt in ("%d/%m/%Y %I:%M %p", "%d/%m/%Y %H:%M"):
            try:
                dt_c = datetime.strptime(f"{f_v} {h_v}", fmt)
                return round(max(0.0, (ahora - dt_c).total_seconds() / 3600.0), 1)
            except Exception:
                continue
    return 0.0


def get_solicitudes_urgentes(limite=12, anio=None, mes=None):
    """Retorna solicitudes abiertas ordenadas por Prioridad (Crítica > Alta > Media > Baja) y mayor tiempo abierto."""
    abiertos = get_tickets("Abierto")
    ahora = datetime.now()
    res = []
    for t in abiertos:
        if anio and str(t.get("anio")) != str(anio):
            continue
        if mes and mes != "Todos" and t.get("mes") != mes:
            continue
        prio = (t.get("prioridad") or "Media").strip()
        if prio not in PRIORIDAD_ORDEN:
            prio = "Media"
        hrs = _horas_abierto_ticket(t, ahora)
        meta_mttr = get_meta_mttr("GLOBAL")
        est_urg = "🔴 Vencida (>MTTR)" if hrs >= meta_mttr else ("🟡 En atención" if (t.get("tecnico_asignado") or "").strip() else "⚪ Sin asignar")
        res.append({
            "codigo": t.get("codigo", ""),
            "activo": t.get("equipo") or t.get("sala") or "Sin especificar",
            "area": t.get("area", ""),
            "tecnico": (t.get("tecnico_asignado") or "").strip() or "Sin asignar",
            "prioridad": prio,
            "prio_rank": PRIORIDAD_ORDEN[prio],
            "estado": est_urg,
            "horas_abierto": hrs,
            "fecha_visual": t.get("fecha_visual", ""),
            "hora_visual": t.get("hora_visual", ""),
            "descripcion": t.get("descripcion", ""),
        })
    res.sort(key=lambda x: (x["prio_rank"], -x["horas_abierto"], x["codigo"]))
    return res[:int(limite)]


def get_ots_abiertas_por_tecnico(anio=None, mes=None):
    """Agrupa OTs sin cerrar (tickets abiertos + PMs pendientes) por técnico responsable."""
    abiertos = get_tickets("Abierto")
    cur_y = str(anio or datetime.now().year)
    pms_all = get_plan_items(cur_y)
    tecs = get_tecnicos_planta(solo_activos=True)

    mapa = {}
    for t in tecs:
        mapa[t["nombre"]] = {"Técnico": t["nombre"], "Tickets Abiertos": 0, "PMs Pendientes": 0}

    def _find_key(raw_name):
        rn = _norm_txt_plan(raw_name)
        if not rn:
            return "Sin asignar"
        for k in mapa.keys():
            kl = _norm_txt_plan(k)
            if rn == kl or (kl and kl in rn) or (rn in kl):
                return k
        return raw_name.strip()

    for tk in abiertos:
        if anio and str(tk.get("anio")) != str(anio):
            continue
        if mes and mes != "Todos" and tk.get("mes") != mes:
            continue
        k = _find_key(tk.get("tecnico_asignado") or "")
        mapa.setdefault(k, {"Técnico": k, "Tickets Abiertos": 0, "PMs Pendientes": 0})
        mapa[k]["Tickets Abiertos"] += 1

    for pm in pms_all:
        if pm.get("estado") == "Ejecutado":
            continue
        if mes and mes != "Todos" and pm.get("mes") != mes:
            continue
        k = _find_key(pm.get("tecnico_slot") or "")
        mapa.setdefault(k, {"Técnico": k, "Tickets Abiertos": 0, "PMs Pendientes": 0})
        mapa[k]["PMs Pendientes"] += 1

    out = []
    for rec in mapa.values():
        rec["Total Sin Cerrar"] = rec["Tickets Abiertos"] + rec["PMs Pendientes"]
        out.append(rec)
    out.sort(key=lambda x: (-x["Total Sin Cerrar"], -x["Tickets Abiertos"], x["Técnico"]))
    return out


def calcular_salud_plan_vencimiento(items, hoy=None):
    """
    Separa las tareas del plan preventivo en:
      - Ejecutadas
      - Pendientes Sin Vencer (fecha_programada >= hoy, o mes actual/futuro si no tiene fecha exacta)
      - Pendientes Vencidas (fecha_programada < hoy, o mes/año pasado sin ejecutar)
    Retorna conteos y porcentajes sobre pendientes y sobre total.
    """
    hoy_d = hoy or date.today()
    hoy_iso = hoy_d.strftime("%Y-%m-%d")
    total = len(items or [])
    ejecutados = 0
    sin_vencer = 0
    vencidos = 0

    for it in (items or []):
        if (it.get("estado") or "").strip() == "Ejecutado":
            ejecutados += 1
            continue
        f_prog = (it.get("fecha_programada") or "").strip()[:10]
        if f_prog and len(f_prog) == 10:
            if f_prog < hoy_iso:
                vencidos += 1
            else:
                sin_vencer += 1
        else:
            try:
                y_it = int(str(it.get("anio") or hoy_d.year))
                m_it = mes_a_numero(it.get("mes") or "Ene")
                if (y_it < hoy_d.year) or (y_it == hoy_d.year and m_it < hoy_d.month):
                    vencidos += 1
                else:
                    sin_vencer += 1
            except Exception:
                sin_vencer += 1

    pendientes = sin_vencer + vencidos
    pct_sin_vencer_pend = round((sin_vencer / pendientes) * 100.0, 1) if pendientes > 0 else 100.0
    pct_vencido_pend = round((vencidos / pendientes) * 100.0, 1) if pendientes > 0 else 0.0
    pct_sin_vencer_tot = round((sin_vencer / total) * 100.0, 1) if total > 0 else 0.0
    pct_vencido_tot = round((vencidos / total) * 100.0, 1) if total > 0 else 0.0
    pct_ejecutado_tot = round((ejecutados / total) * 100.0, 1) if total > 0 else 0.0

    return {
        "total": total,
        "ejecutados": ejecutados,
        "pendientes": pendientes,
        "sin_vencer": sin_vencer,
        "vencidos": vencidos,
        "pct_sin_vencer": pct_sin_vencer_pend,
        "pct_vencido": pct_vencido_pend,
        "pct_sin_vencer_tot": pct_sin_vencer_tot,
        "pct_vencido_tot": pct_vencido_tot,
        "pct_ejecutado_tot": pct_ejecutado_tot,
    }


def get_proximos_mantenimientos_semana(dias=7, hoy=None):
    """
    Retorna los mantenimientos preventivos agendados en los próximos N días (por defecto 7 días),
    con fecha, horario, equipo, actividad (tipo PM), técnico y estado visual.
    """
    hoy_d = hoy or date.today()
    fin_d = hoy_d + timedelta(days=int(dias))
    anios_buscar = sorted({str(hoy_d.year), str(fin_d.year)})
    items = []
    for a_b in anios_buscar:
        items.extend(get_plan_items(a_b))

    proximos = []
    for it in items:
        f_p = (it.get("fecha_programada") or "").strip()[:10]
        if not f_p or len(f_p) != 10:
            continue
        try:
            dt_f = datetime.strptime(f_p, "%Y-%m-%d").date()
        except Exception:
            continue
        if hoy_d <= dt_f <= fin_d:
            est_raw = (it.get("estado") or "Pendiente").strip()
            hand = (it.get("estado_handover") or "Programado").strip()
            if est_raw == "Ejecutado":
                est_vis = "✅ Ejecutado"
            elif hand in ("Entregado por Producción", "LOTO / En intervención"):
                est_vis = "🔧 En curso"
            elif dt_f == hoy_d:
                est_vis = "🟡 Hoy (Pendiente)"
            else:
                est_vis = "⏳ Pendiente"

            h_ini = (it.get("hora_inicio") or "08:00")[:5]
            h_fin = (it.get("hora_fin") or "10:00")[:5]
            proximos.append({
                "id": it["id"],
                "fecha_iso": f_p,
                "Fecha": formatear_fecha_corta_es(f_p),
                "Horario": f"{h_ini}–{h_fin}",
                "Área": it.get("area", ""),
                "Equipo": f"{it.get('equipo', '')} ({it['codigo_equipo']})" if it.get("codigo_equipo") else it.get("equipo", ""),
                "Actividad": f"PM {it.get('tipo_pm', 'Mensual')}",
                "Técnico": (it.get("tecnico_slot") or "").strip() or "Por asignar",
                "Estado": est_vis,
            })

    proximos.sort(key=lambda x: (x["fecha_iso"], x["Horario"], x["Equipo"]))
    return proximos


# ==============================================================================
# CONTROL DE COSTOS Y PRESUPUESTO DE MANTENIMIENTO
# ==============================================================================

def _parse_horas_decimal_costos(tiempo_str):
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


def get_presupuesto_anio(anio):
    anio_s = str(anio or datetime.now().year).strip()
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT anio, moneda, simbolo, tarifa_default, monto_anual, mensual_json, categorias_json FROM presupuesto_mantenimiento WHERE anio = {ph}", (anio_s,))
    row = c.fetchone()
    conn.close()
    if row:
        try:
            mensual = json.loads(row[5] or "{}")
        except Exception:
            mensual = {}
        try:
            cats = json.loads(row[6] or "{}")
        except Exception:
            cats = {}
        monto_a = float(row[4] or 0.0)
        if not mensual and monto_a > 0:
            mensual = {m: round(monto_a / 12.0, 2) for m in NOMBRES_MESES}
        rec_raw = cats.get("_recargos") if isinstance(cats, dict) else None
        recargos = {
            "sabado_am_pct": float((rec_raw or {}).get("sabado_am_pct", 30.0)),
            "hora_corte_sabado": int((rec_raw or {}).get("hora_corte_sabado", 12)),
            "sabado_pm_pct": float((rec_raw or {}).get("sabado_pm_pct", 100.0)),
            "domingo_pct": float((rec_raw or {}).get("domingo_pct", 100.0)),
            "extra_lv_pct": float((rec_raw or {}).get("extra_lv_pct", 35.0)),
            "feriado_pct": float((rec_raw or {}).get("feriado_pct", 100.0)),
        }
        return {
            "anio": row[0],
            "moneda": row[1] or "USD",
            "simbolo": row[2] or "$",
            "tarifa_default": float(row[3] or 25.0),
            "monto_anual": monto_a,
            "mensual": {m: float(mensual.get(m, round(monto_a / 12.0, 2) if monto_a > 0 else 0.0)) for m in NOMBRES_MESES},
            "categorias": cats if isinstance(cats, dict) else {},
            "recargos": recargos,
        }
    return {
        "anio": anio_s,
        "moneda": "USD",
        "simbolo": "$",
        "tarifa_default": 25.0,
        "monto_anual": 0.0,
        "mensual": {m: 0.0 for m in NOMBRES_MESES},
        "categorias": {},
        "recargos": {
            "sabado_am_pct": 30.0,
            "hora_corte_sabado": 12,
            "sabado_pm_pct": 100.0,
            "domingo_pct": 100.0,
            "extra_lv_pct": 35.0,
            "feriado_pct": 100.0,
        },
    }


def save_presupuesto_anio(anio, moneda="USD", simbolo="$", tarifa_default=25.0, monto_anual=0.0, mensual_dict=None, categorias_dict=None, recargos_dict=None):
    anio_s = str(anio).strip()
    mon_c = (moneda or "USD").strip().upper()
    sim_c = (simbolo or MONEDAS_PORTAL.get(mon_c, "$")).strip() or "$"
    tar_d = max(0.0, float(tarifa_default or 0.0))
    if mensual_dict and isinstance(mensual_dict, dict):
        m_clean = {m: max(0.0, round(float(mensual_dict.get(m, 0.0) or 0.0), 2)) for m in NOMBRES_MESES}
        tot_anual = round(sum(m_clean.values()), 2)
        if tot_anual <= 0 and float(monto_anual or 0.0) > 0:
            tot_anual = round(float(monto_anual), 2)
            m_clean = {m: round(tot_anual / 12.0, 2) for m in NOMBRES_MESES}
    else:
        tot_anual = max(0.0, round(float(monto_anual or 0.0), 2))
        m_clean = {m: round(tot_anual / 12.0, 2) for m in NOMBRES_MESES}

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO presupuesto_mantenimiento (anio, moneda, simbolo, tarifa_default, monto_anual, mensual_json, categorias_json)
        VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})
        ON CONFLICT(anio) DO UPDATE SET
            moneda = excluded.moneda,
            simbolo = excluded.simbolo,
            tarifa_default = excluded.tarifa_default,
            monto_anual = excluded.monto_anual,
            mensual_json = excluded.mensual_json,
            categorias_json = excluded.categorias_json
    """, (
        anio_s, mon_c, sim_c, tar_d, tot_anual,
        json.dumps(m_clean, ensure_ascii=False),
        json.dumps(
            {**(categorias_dict or {}), **({"_recargos": recargos_dict} if isinstance(recargos_dict, dict) else {})},
            ensure_ascii=False,
        ),
    ))
    conn.commit()
    conn.close()
    return True, f"Presupuesto {anio_s} guardado ({sim_c}{tot_anual:,.2f} {mon_c})."


def add_gasto_mantenimiento(data):
    desc = (data.get("descripcion") or "").strip()
    monto = float(data.get("monto") or 0.0)
    if not desc:
        return False, "Ingresa una descripción para el gasto."
    if monto <= 0:
        return False, "El monto debe ser mayor que cero."

    f_str = str(data.get("fecha") or date.today().strftime("%Y-%m-%d"))[:10]
    try:
        dt_f = datetime.strptime(f_str, "%Y-%m-%d")
        anio_s = str(dt_f.year)
        mes_s = NOMBRES_MESES[dt_f.month - 1]
    except Exception:
        anio_s = str(data.get("anio") or datetime.now().year)
        mes_s = data.get("mes") or NOMBRES_MESES[datetime.now().month - 1]

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO gastos_mantenimiento (
            fecha, anio, mes, area, equipo, codigo_equipo, categoria,
            tipo_tarea, proveedor, factura, descripcion, monto, ot_codigo, usuario
        ) VALUES ({', '.join([ph]*14)})
    """, (
        f_str, anio_s, mes_s,
        (data.get("area") or "General").strip(),
        (data.get("equipo") or "").strip(),
        (data.get("codigo_equipo") or "").strip(),
        (data.get("categoria") or "Servicios Externos / Contratistas").strip(),
        (data.get("tipo_tarea") or "Correctivo").strip(),
        (data.get("proveedor") or "").strip(),
        (data.get("factura") or "").strip(),
        desc,
        round(monto, 2),
        (data.get("ot_codigo") or "").strip(),
        (data.get("usuario") or "").strip(),
    ))
    conn.commit()
    conn.close()
    return True, f"Gasto registrado correctamente ({desc})."


def get_gastos_mantenimiento(anio=None, mes=None, area=None, limite=500):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds, params = [], []
    if anio:
        conds.append(f"anio = {ph}"); params.append(str(anio))
    if mes and mes != "Todos":
        conds.append(f"mes = {ph}"); params.append(mes)
    if area and area != "Todas":
        conds.append(f"area = {ph}"); params.append(area)
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    c.execute(f"SELECT * FROM gastos_mantenimiento {where} ORDER BY fecha DESC, id DESC LIMIT {ph}", tuple(params + [int(limite)]))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def delete_gasto_mantenimiento(gasto_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM gastos_mantenimiento WHERE id = {ph}", (int(gasto_id),))
    conn.commit()
    conn.close()
    return True


def _calcular_costo_mano_obra_con_recargos(hrs_totales, tarifa_base, fecha_str, hora_ini_str, hora_fin_str, recargos):
    """
    Calcula el costo real de mano de obra aplicando recargos configurables por día y franja horaria:
      - Sábado antes de hora_corte_sabado: +sabado_am_pct %
      - Sábado desde hora_corte_sabado en adelante: +sabado_pm_pct %
      - Domingo: +domingo_pct %
      - Lunes–Viernes fuera de 08:00–17:00: +extra_lv_pct %
    """
    hrs = max(0.0, float(hrs_totales or 0.0))
    tar = max(0.0, float(tarifa_base or 0.0))
    if hrs <= 0 or tar <= 0:
        return 0.0, ""

    rec = recargos or {}
    sab_am = float(rec.get("sabado_am_pct", 30.0))
    corte_sab = float(rec.get("hora_corte_sabado", 12))
    sab_pm = float(rec.get("sabado_pm_pct", 100.0))
    dom_pct = float(rec.get("domingo_pct", 100.0))
    lv_ext = float(rec.get("extra_lv_pct", 35.0))

    # Determinar día de la semana desde fecha_visual (dd/mm/YYYY) o ISO (YYYY-MM-DD)
    dt_obj = None
    f_s = str(fecha_str or "").strip()[:10]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            dt_obj = datetime.strptime(f_s, fmt).date()
            break
        except Exception:
            continue

    if dt_obj is None:
        return round(hrs * tar, 2), ""

    wd = dt_obj.weekday()  # 0=Lun .. 4=Vie, 5=Sáb, 6=Dom
    h1 = _hora_str_a_float(hora_ini_str, None)
    h2 = _hora_str_a_float(hora_fin_str, None)
    if h1 is not None and h2 is not None and h2 <= h1:
        h2 = min(24.0, h1 + hrs)

    if wd == 6:  # Domingo
        mult = 1.0 + (dom_pct / 100.0)
        return round(hrs * tar * mult, 2), f"Dom +{dom_pct:g}%"

    if wd == 5:  # Sábado
        if h1 is not None and h2 is not None and h2 > h1:
            span = h2 - h1
            h_am = max(0.0, min(h2, corte_sab) - h1)
            h_pm = max(0.0, h2 - max(h1, corte_sab))
            # Escalar proporcionalmente a hrs_totales
            frac_am = h_am / span if span > 0 else 1.0
            frac_pm = h_pm / span if span > 0 else 0.0
            hrs_am = hrs * frac_am
            hrs_pm = hrs * frac_pm
            costo = (hrs_am * tar * (1.0 + sab_am / 100.0)) + (hrs_pm * tar * (1.0 + sab_pm / 100.0))
            if hrs_am > 0 and hrs_pm > 0:
                etq = f"Sáb {hrs_am:.1f}h +{sab_am:g}% / {hrs_pm:.1f}h +{sab_pm:g}%"
            elif hrs_pm > 0:
                etq = f"Sáb PM +{sab_pm:g}%"
            else:
                etq = f"Sáb AM +{sab_am:g}%"
            return round(costo, 2), etq
        mult = 1.0 + (sab_am / 100.0)
        return round(hrs * tar * mult, 2), f"Sáb +{sab_am:g}%"

    # Lunes–Viernes: detectar horas fuera de 08:00–17:00
    if lv_ext > 0 and h1 is not None and h2 is not None and h2 > h1:
        span = h2 - h1
        h_reg = max(0.0, min(h2, 17.0) - max(h1, 8.0))
        h_ext = max(0.0, span - h_reg)
        if h_ext > 0.01:
            hrs_reg = hrs * (h_reg / span)
            hrs_ext = hrs * (h_ext / span)
            costo = (hrs_reg * tar) + (hrs_ext * tar * (1.0 + lv_ext / 100.0))
            return round(costo, 2), f"Extra L–V {hrs_ext:.1f}h +{lv_ext:g}%"

    return round(hrs * tar, 2), ""


def calcular_resumen_costos(anio, mes="Todos", area="Todas"):
    """
    Consolida los costos reales del departamento de mantenimiento:
      1. Mano de Obra Interna (OTs cerradas + Checklists PM sin OT) × tarifa_hora individual del técnico (o tarifa_default).
      2. Repuestos / Piezas consumidos (repuestos_movimientos tipo='Consumo') × costo_unitario histórico/actual.
      3. Gastos Externos y Materiales directos (gastos_mantenimiento).
    """
    anio_s = str(anio or datetime.now().year).strip()
    pres = get_presupuesto_anio(anio_s)
    tarifa_def = float(pres.get("tarifa_default") or 25.0)
    tecs = get_tecnicos_planta(solo_activos=False)
    rep_inv = {r["id"]: r for r in get_repuestos_inventario()}
    rep_inv_cod = {(r.get("codigo") or "").strip().lower(): r for r in rep_inv.values()}

    # Mapa de área por equipo para enriquecer consumos de almacén
    cfg_m = get_config()
    eq_to_area = {}
    for a_k, eqs_l in (cfg_m.get("equiposPorArea") or {}).items():
        for e in eqs_l:
            if e.get("nombre"):
                eq_to_area[_norm_txt_plan(e["nombre"])] = a_k

    def _tarifa_tecnico(nom_tec):
        nt = _norm_txt_plan(nom_tec)
        if nt:
            for t in tecs:
                tn = _norm_txt_plan(t["nombre"])
                if nt == tn or (tn and tn in nt) or (nt in tn):
                    if float(t.get("tarifa_hora") or 0.0) > 0:
                        return float(t["tarifa_hora"])
        return tarifa_def

    libro = []

    recargos_cfg = pres.get("recargos") or {}

    # 1. Mano de Obra Interna desde OTs cerradas (con recargos de fin de semana / horas extras)
    tkts_cerr = [t for t in get_tickets("Cerrado") if str(t.get("anio")) == anio_s]
    for tk in tkts_cerr:
        hrs = _parse_horas_decimal_costos(tk.get("tiempo_total", ""))
        if hrs <= 0:
            continue
        tar = _tarifa_tecnico(tk.get("tecnico", ""))
        monto, etq_rec = _calcular_costo_mano_obra_con_recargos(
            hrs, tar, tk.get("fecha_visual", ""), tk.get("hora_inicio", ""), tk.get("hora_fin", ""), recargos_cfg
        )
        tag_rec = f" • {etq_rec}" if etq_rec else ""
        libro.append({
            "Fecha": tk.get("fecha_visual") or f"{tk.get('mes', '')} {anio_s}",
            "Mes": tk.get("mes") or "Ene",
            "Área": tk.get("area") or "General",
            "Equipo": tk.get("equipo") or tk.get("sala") or "General",
            "Categoría": "Mano de Obra Interna",
            "Tipo": tk.get("tipo_tarea") or "Correctivo",
            "Referencia": tk.get("codigo", ""),
            "Detalle": f"{tk.get('tecnico') or 'Técnico'} ({hrs:.2f} h × {pres['simbolo']}{tar:.2f}/h{tag_rec})",
            "Monto": monto,
        })

    # 1b. Mano de Obra desde Checklists PM sin ticket vinculado
    chks = [x for x in get_checklist_ejecuciones(limite=1000) if str(x.get("anio")) == anio_s and not (x.get("ticket_codigo") or "").strip()]
    for ck in chks:
        hrs = 2.0
        tar = _tarifa_tecnico(ck.get("tecnico", ""))
        f_ck = (ck.get("fecha_ejecucion") or "")[:10]
        h_ck = (ck.get("fecha_ejecucion") or "")[11:16]
        monto, etq_rec = _calcular_costo_mano_obra_con_recargos(hrs, tar, f_ck, h_ck, "", recargos_cfg)
        tag_rec = f" • {etq_rec}" if etq_rec else ""
        libro.append({
            "Fecha": f_ck,
            "Mes": ck.get("mes") or "Ene",
            "Área": ck.get("area") or "General",
            "Equipo": ck.get("equipo") or "General",
            "Categoría": "Mano de Obra Interna",
            "Tipo": "Preventivo",
            "Referencia": f"PM-{ck.get('plan_item_id', '')}",
            "Detalle": f"{ck.get('tecnico') or 'Técnico'} ({hrs:.1f} h × {pres['simbolo']}{tar:.2f}/h{tag_rec})",
            "Monto": monto,
        })

    # 1c. Mano de Obra Interna — Horas Extras Registradas por Administración (Post-turno, Fin de semana, Feriado)
    try:
        extras_reg_y = get_horas_extras(anio=anio_s, limite=2000)
    except Exception:
        extras_reg_y = []
    for hx in extras_reg_y:
        hrs_x = float(hx.get("horas_extra") or 0.0)
        tecs_x = hx.get("tecnicos") or []
        if hrs_x <= 0 or not tecs_x:
            continue
        tipo_x = (hx.get("tipo_extra") or "Post-turno L–V").strip()
        eqs_x = hx.get("equipos") or []
        eq_lbl_x = ", ".join(eqs_x[:2]) + (f" (+{len(eqs_x)-2})" if len(eqs_x) > 2 else "") if eqs_x else (hx.get("sala") or "General")
        for nom_tx in tecs_x:
            tar_x = _tarifa_tecnico(nom_tx)
            if "feriado" in tipo_x.lower():
                pct_r = float(recargos_cfg.get("feriado_pct", 100.0))
                monto_x = round(hrs_x * tar_x * (1.0 + pct_r / 100.0), 2)
                etq_x = f"Feriado +{pct_r:g}%"
            elif "post-turno" in tipo_x.lower() or "l–v" in tipo_x.lower() or "l-v" in tipo_x.lower():
                pct_r = float(recargos_cfg.get("extra_lv_pct", 35.0))
                monto_x = round(hrs_x * tar_x * (1.0 + pct_r / 100.0), 2)
                etq_x = f"Extra L–V +{pct_r:g}%"
            else:
                monto_x, etq_x = _calcular_costo_mano_obra_con_recargos(
                    hrs_x, tar_x, hx.get("fecha", ""), hx.get("hora_inicio", ""), hx.get("hora_fin", ""), recargos_cfg
                )
                if not etq_x:
                    pct_r = float(recargos_cfg.get("domingo_pct", 100.0))
                    monto_x = round(hrs_x * tar_x * (1.0 + pct_r / 100.0), 2)
                    etq_x = f"Fin de semana +{pct_r:g}%"
            if monto_x <= 0:
                continue
            areas_x = hx.get("areas") or [hx.get("area") or "General"]
            n_ax = max(1, len(areas_x))
            monto_base_a = round(monto_x / n_ax, 2)
            for idx_ax, area_it in enumerate(areas_x):
                monto_it = round(monto_x - monto_base_a * (n_ax - 1), 2) if idx_ax == n_ax - 1 else monto_base_a
                pror_tag = f" • 1/{n_ax} áreas" if n_ax > 1 else ""
                libro.append({
                    "Fecha": hx.get("fecha", ""),
                    "Mes": hx.get("mes") or "Ene",
                    "Área": area_it or "General",
                    "Equipo": eq_lbl_x,
                    "Categoría": "Mano de Obra Interna",
                    "Tipo": "Preventivo" if "prevent" in (hx.get("motivo") or "").lower() else "Correctivo",
                    "Referencia": f"HE-{hx.get('id', '')}",
                    "Detalle": f"{nom_tx} — {tipo_x} ({hrs_x:.1f} h × {pres['simbolo']}{tar_x:.2f}/h • {etq_x}{pror_tag})",
                    "Monto": monto_it,
                })

    # 2. Repuestos / Piezas consumidos
    movs = get_repuestos_movimientos(limite=2000)
    for mv in movs:
        if (mv.get("tipo") or "") != "Consumo":
            continue
        f_m = str(mv.get("fecha") or "").strip()
        if not f_m.startswith(anio_s):
            continue
        try:
            m_idx = int(f_m[5:7]) - 1
            mes_mv = NOMBRES_MESES[m_idx] if 0 <= m_idx < 12 else "Ene"
        except Exception:
            mes_mv = "Ene"
        c_u = float(mv.get("costo_unitario") or 0.0)
        if c_u <= 0:
            r_obj = rep_inv.get(mv.get("repuesto_id")) or rep_inv_cod.get((mv.get("codigo_repuesto") or "").strip().lower())
            c_u = float((r_obj or {}).get("costo_unitario") or 0.0)
        qty = float(mv.get("cantidad") or 0.0)
        monto = round(qty * c_u, 2)
        if monto <= 0:
            continue
        eq_mv = mv.get("equipo") or "General"
        area_mv = eq_to_area.get(_norm_txt_plan(eq_mv), "General")
        nota_l = (mv.get("nota") or "").lower()
        tipo_mv = "Preventivo" if ("pm" in nota_l or "prevent" in nota_l) else ("Mejora" if "mejora" in nota_l else "Correctivo")
        libro.append({
            "Fecha": f_m[:10],
            "Mes": mes_mv,
            "Área": area_mv,
            "Equipo": eq_mv,
            "Categoría": "Repuestos / Piezas",
            "Tipo": tipo_mv,
            "Referencia": mv.get("referencia_ot") or mv.get("codigo_repuesto", ""),
            "Detalle": f"{mv.get('nombre_repuesto', '')} ({qty:g} × {pres['simbolo']}{c_u:,.2f})",
            "Monto": monto,
        })

    # 3. Gastos Externos y Materiales Directos
    gastos_ext = get_gastos_mantenimiento(anio=anio_s, limite=2000)
    for g in gastos_ext:
        libro.append({
            "Fecha": g.get("fecha", ""),
            "Mes": g.get("mes") or "Ene",
            "Área": g.get("area") or "General",
            "Equipo": g.get("equipo") or "General",
            "Categoría": g.get("categoria") or "Servicios Externos / Contratistas",
            "Tipo": g.get("tipo_tarea") or "Correctivo",
            "Referencia": g.get("factura") or g.get("ot_codigo") or f"G-{g.get('id', '')}",
            "Detalle": f"{g.get('descripcion', '')}" + (f" [{g['proveedor']}]" if g.get("proveedor") else ""),
            "Monto": round(float(g.get("monto") or 0.0), 2),
        })

    # Serie mensual (filtrada solo por Área si aplica)
    libro_area = [x for x in libro if (area == "Todas" or x["Área"] == area)]
    mensual_rows = []
    acum_p = 0.0
    acum_g = 0.0
    for m in NOMBRES_MESES:
        p_m = float(pres["mensual"].get(m, 0.0))
        g_m = round(sum(x["Monto"] for x in libro_area if x["Mes"] == m), 2)
        acum_p = round(acum_p + p_m, 2)
        acum_g = round(acum_g + g_m, 2)
        mensual_rows.append({
            "Mes": m,
            "Presupuesto": p_m,
            "Gasto Real": g_m,
            "Presupuesto Acum.": acum_p,
            "Gasto Acum.": acum_g,
        })

    # Filtrado por Mes y Área para KPIs de periodo y desgloses
    libro_filt = [x for x in libro_area if (mes == "Todos" or x["Mes"] == mes)]
    gasto_total_anual = round(sum(x["Monto"] for x in libro_area), 2)
    gasto_periodo = round(sum(x["Monto"] for x in libro_filt), 2)
    pres_anual = float(pres.get("monto_anual") or 0.0)
    pres_periodo = pres_anual if mes == "Todos" else float(pres["mensual"].get(mes, 0.0))

    pct_ej_anual = round((gasto_total_anual / pres_anual) * 100.0, 1) if pres_anual > 0 else 0.0
    pct_ej_periodo = round((gasto_periodo / pres_periodo) * 100.0, 1) if pres_periodo > 0 else 0.0
    saldo_anual = round(pres_anual - gasto_total_anual, 2)

    hoy = date.today()
    meses_trans = hoy.month if str(hoy.year) == anio_s else (12 if int(anio_s) < hoy.year else 1)
    pct_anio_trans = round((meses_trans / 12.0) * 100.0, 1)
    proyeccion_anual = round((gasto_total_anual / max(1, meses_trans)) * 12.0, 2) if gasto_total_anual > 0 else 0.0

    por_cat = {}
    por_tipo = {"Preventivo": 0.0, "Correctivo": 0.0, "Mejora": 0.0}
    por_equipo = {}
    por_area = {}
    for x in libro_filt:
        por_cat[x["Categoría"]] = round(por_cat.get(x["Categoría"], 0.0) + x["Monto"], 2)
        t_k = x["Tipo"] if x["Tipo"] in por_tipo else "Correctivo"
        por_tipo[t_k] = round(por_tipo[t_k] + x["Monto"], 2)
        por_equipo[x["Equipo"]] = round(por_equipo.get(x["Equipo"], 0.0) + x["Monto"], 2)
        por_area[x["Área"]] = round(por_area.get(x["Área"], 0.0) + x["Monto"], 2)

    return {
        "presupuesto": pres,
        "pres_anual": pres_anual,
        "pres_periodo": pres_periodo,
        "gasto_anual": gasto_total_anual,
        "gasto_periodo": gasto_periodo,
        "pct_ej_anual": pct_ej_anual,
        "pct_ej_periodo": pct_ej_periodo,
        "pct_anio_trans": pct_anio_trans,
        "saldo_anual": saldo_anual,
        "proyeccion_anual": proyeccion_anual,
        "mensual_rows": mensual_rows,
        "por_categoria": por_cat,
        "por_tipo": por_tipo,
        "por_equipo": sorted(por_equipo.items(), key=lambda kv: -kv[1])[:10],
        "por_area": sorted(por_area.items(), key=lambda kv: -kv[1])[:10],
        "libro": sorted(libro_filt, key=lambda x: str(x.get("Fecha", "")), reverse=True),
    }


# ==============================================================================
# CONTROL DE MÁQUINAS (FICHA TÉCNICA, ESTADO DE FLOTA, CRITICIDAD ABC,
# CALIBRACIONES/INSPECCIONES Y SALUD ECONÓMICA REPARAR VS. REEMPLAZAR)
# ==============================================================================

def make_equipo_ficha_key(area, equipo, codigo_equipo=""):
    cod = _norm_txt_plan(codigo_equipo)
    if cod:
        return f"cod::{cod}"
    return f"eq::{_norm_txt_plan(area)}|{_norm_txt_plan(equipo)}"


def get_all_equipos_fichas():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM equipos_fichas")
    cols = [desc[0] for desc in c.description]
    out = {}
    for r in c.fetchall():
        d = dict(zip(cols, r))
        try:
            cals = json.loads(d.get("calibraciones_json") or "[]")
        except Exception:
            cals = []
        d["calibraciones"] = cals if isinstance(cals, list) else []
        try:
            subs = json.loads(d.get("subcomponentes_json") or "[]")
        except Exception:
            subs = []
        d["subcomponentes"] = subs if isinstance(subs, list) else []
        d["unidad_uso"] = d.get("unidad_uso") if d.get("unidad_uso") in UNIDADES_USO_MAQUINA else "hrs"
        d["lectura_uso_actual"] = float(d.get("lectura_uso_actual") or 0.0)
        d["intervalo_pm_uso"] = float(d.get("intervalo_pm_uso") or 250.0)
        d["ultima_lectura_pm_uso"] = float(d.get("ultima_lectura_pm_uso") or 0.0)
        d["valor_reposicion"] = float(d.get("valor_reposicion") or 0.0)
        d["vida_util_anios"] = int(d.get("vida_util_anios") or 10)
        d["estado_operativo"] = d.get("estado_operativo") if d.get("estado_operativo") in ESTADOS_MAQUINA else "Operando"
        d["criticidad"] = d.get("criticidad") if d.get("criticidad") in CRITICIDADES_MAQUINA else "B"
        out[d["equipo_key"]] = d
    conn.close()
    return out


def save_equipo_ficha(data):
    area = (data.get("area") or "").strip()
    equipo = (data.get("equipo") or "").strip()
    cod = (data.get("codigo_equipo") or "").strip()
    if not area or not equipo:
        return False, "Área y Equipo son obligatorios."
    ekey = make_equipo_ficha_key(area, equipo, cod)
    est = data.get("estado_operativo") if data.get("estado_operativo") in ESTADOS_MAQUINA else "Operando"
    crit = data.get("criticidad") if data.get("criticidad") in CRITICIDADES_MAQUINA else "B"
    cals = data.get("calibraciones")
    cals_json = json.dumps(cals if isinstance(cals, list) else [], ensure_ascii=False)
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    # Preservar subcomponentes y horómetro si no vienen explícitamente en data
    c.execute(
        f"SELECT subcomponentes_json, unidad_uso, lectura_uso_actual, intervalo_pm_uso, ultima_lectura_pm_uso FROM equipos_fichas WHERE equipo_key = {ph}",
        (ekey,)
    )
    prev_ext = c.fetchone() or ("[]", "hrs", 0.0, 250.0, 0.0)
    subs_json = prev_ext[0] if "subcomponentes" not in data else json.dumps(data.get("subcomponentes") or [], ensure_ascii=False)
    u_uso = prev_ext[1] if "unidad_uso" not in data else (data.get("unidad_uso") if data.get("unidad_uso") in UNIDADES_USO_MAQUINA else "hrs")
    lec_act = float(prev_ext[2] or 0.0) if "lectura_uso_actual" not in data else max(0.0, float(data.get("lectura_uso_actual") or 0.0))
    int_pm = float(prev_ext[3] or 250.0) if "intervalo_pm_uso" not in data else max(1.0, float(data.get("intervalo_pm_uso") or 250.0))
    ult_pm = float(prev_ext[4] or 0.0) if "ultima_lectura_pm_uso" not in data else max(0.0, float(data.get("ultima_lectura_pm_uso") or 0.0))

    c.execute(f"""
        INSERT INTO equipos_fichas (
            equipo_key, area, sala, equipo, codigo_equipo,
            estado_operativo, criticidad, marca, modelo, num_serie,
            anio_fabricacion, potencia, proveedor, fecha_compra, fecha_garantia,
            valor_reposicion, vida_util_anios, calibraciones_json, notas, ultima_actualizacion,
            subcomponentes_json, unidad_uso, lectura_uso_actual, intervalo_pm_uso, ultima_lectura_pm_uso
        ) VALUES ({', '.join([ph]*25)})
        ON CONFLICT(equipo_key) DO UPDATE SET
            area = excluded.area,
            sala = excluded.sala,
            equipo = excluded.equipo,
            codigo_equipo = excluded.codigo_equipo,
            estado_operativo = excluded.estado_operativo,
            criticidad = excluded.criticidad,
            marca = excluded.marca,
            modelo = excluded.modelo,
            num_serie = excluded.num_serie,
            anio_fabricacion = excluded.anio_fabricacion,
            potencia = excluded.potencia,
            proveedor = excluded.proveedor,
            fecha_compra = excluded.fecha_compra,
            fecha_garantia = excluded.fecha_garantia,
            valor_reposicion = excluded.valor_reposicion,
            vida_util_anios = excluded.vida_util_anios,
            calibraciones_json = excluded.calibraciones_json,
            notas = excluded.notas,
            ultima_actualizacion = excluded.ultima_actualizacion,
            subcomponentes_json = excluded.subcomponentes_json,
            unidad_uso = excluded.unidad_uso,
            lectura_uso_actual = excluded.lectura_uso_actual,
            intervalo_pm_uso = excluded.intervalo_pm_uso,
            ultima_lectura_pm_uso = excluded.ultima_lectura_pm_uso
    """, (
        ekey, area, (data.get("sala") or "").strip(), equipo, cod,
        est, crit,
        (data.get("marca") or "").strip(),
        (data.get("modelo") or "").strip(),
        (data.get("num_serie") or "").strip(),
        (data.get("anio_fabricacion") or "").strip(),
        (data.get("potencia") or "").strip(),
        (data.get("proveedor") or "").strip(),
        (data.get("fecha_compra") or "").strip(),
        (data.get("fecha_garantia") or "").strip(),
        max(0.0, float(data.get("valor_reposicion") or 0.0)),
        max(1, int(data.get("vida_util_anios") or 10)),
        cals_json,
        (data.get("notas") or "").strip(),
        now_s,
        subs_json, u_uso, lec_act, int_pm, ult_pm,
    ))
    conn.commit()
    conn.close()
    if est == "Detenida por falla":
        try:
            notificar_ntfy_equipos_criticos(async_send=True)
        except Exception:
            pass
    return True, f"Ficha técnica de '{equipo}' guardada correctamente."


def update_estado_maquina_rapido(area, equipo, codigo_equipo, nuevo_estado, sala=""):
    if nuevo_estado not in ESTADOS_MAQUINA:
        return False, "Estado operativo inválido."
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = dict(fichas.get(ekey) or {
        "area": area, "sala": sala, "equipo": equipo, "codigo_equipo": codigo_equipo,
        "criticidad": "B", "calibraciones": [],
    })
    cur["area"] = area
    cur["sala"] = sala or cur.get("sala", "")
    cur["equipo"] = equipo
    cur["codigo_equipo"] = codigo_equipo
    cur["estado_operativo"] = nuevo_estado
    ok, _ = save_equipo_ficha(cur)
    return ok, f"Estado de '{equipo}' actualizado a '{nuevo_estado}'."


def add_calibracion_maquina(area, equipo, codigo_equipo, nombre, fecha_vencimiento, entidad="", periodicidad="Anual", sala=""):
    nom_c = (nombre or "").strip()
    if not nom_c:
        return False, "Ingresa el nombre de la calibración o inspección."
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = dict(fichas.get(ekey) or {
        "area": area, "sala": sala, "equipo": equipo, "codigo_equipo": codigo_equipo,
        "estado_operativo": "Operando", "criticidad": "B", "calibraciones": [],
    })
    cals = list(cur.get("calibraciones") or [])
    cals.append({
        "nombre": nom_c,
        "vencimiento": str(fecha_vencimiento)[:10],
        "entidad": (entidad or "").strip(),
        "periodicidad": (periodicidad or "Anual").strip(),
    })
    cur["calibraciones"] = cals
    return save_equipo_ficha(cur)


def delete_calibracion_maquina(area, equipo, codigo_equipo, idx_cal):
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = fichas.get(ekey)
    if not cur:
        return False, "Ficha no encontrada."
    cur = dict(cur)
    cals = list(cur.get("calibraciones") or [])
    if 0 <= int(idx_cal) < len(cals):
        cals.pop(int(idx_cal))
    cur["calibraciones"] = cals
    return save_equipo_ficha(cur)



def add_subcomponente_maquina(area, equipo, codigo_equipo, nombre, tipo="", codigo_sub="", estado="Operando", notas="", sala=""):
    nom_s = (nombre or "").strip()
    if not nom_s:
        return False, "Ingresa el nombre del subcomponente."
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = dict(fichas.get(ekey) or {
        "area": area, "sala": sala, "equipo": equipo, "codigo_equipo": codigo_equipo,
        "estado_operativo": "Operando", "criticidad": "B", "calibraciones": [], "subcomponentes": [],
    })
    subs = list(cur.get("subcomponentes") or [])
    subs.append({
        "nombre": nom_s,
        "tipo": (tipo or "Mecánico").strip(),
        "codigo": (codigo_sub or "").strip().upper(),
        "estado": estado if estado in ("Operando", "Desgaste", "Requiere cambio") else "Operando",
        "notas": (notas or "").strip(),
    })
    cur["subcomponentes"] = subs
    return save_equipo_ficha(cur)


def delete_subcomponente_maquina(area, equipo, codigo_equipo, idx_sub):
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = fichas.get(ekey)
    if not cur:
        return False, "Ficha no encontrada."
    cur = dict(cur)
    subs = list(cur.get("subcomponentes") or [])
    if 0 <= int(idx_sub) < len(subs):
        subs.pop(int(idx_sub))
    cur["subcomponentes"] = subs
    return save_equipo_ficha(cur)


def registrar_lectura_uso_maquina(
    area, equipo, codigo_equipo, nueva_lectura, unidad="hrs",
    intervalo_pm_uso=None, tecnico="", observaciones="", reset_pm=False, sala=""
):
    val_new = max(0.0, float(nueva_lectura or 0.0))
    u_clean = unidad if unidad in UNIDADES_USO_MAQUINA else "hrs"
    fichas = get_all_equipos_fichas()
    ekey = make_equipo_ficha_key(area, equipo, codigo_equipo)
    cur = dict(fichas.get(ekey) or {
        "area": area, "sala": sala, "equipo": equipo, "codigo_equipo": codigo_equipo,
        "estado_operativo": "Operando", "criticidad": "B", "calibraciones": [], "subcomponentes": [],
        "unidad_uso": u_clean, "lectura_uso_actual": 0.0, "intervalo_pm_uso": 250.0, "ultima_lectura_pm_uso": 0.0,
    })
    prev_val = float(cur.get("lectura_uso_actual") or 0.0)
    delta = round(max(0.0, val_new - prev_val), 2)
    int_pm = max(1.0, float(intervalo_pm_uso if intervalo_pm_uso is not None else (cur.get("intervalo_pm_uso") or 250.0)))
    ult_pm = val_new if reset_pm else float(cur.get("ultima_lectura_pm_uso") or 0.0)

    cur["unidad_uso"] = u_clean
    cur["lectura_uso_actual"] = val_new
    cur["intervalo_pm_uso"] = int_pm
    cur["ultima_lectura_pm_uso"] = ult_pm
    save_equipo_ficha(cur)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"""
        INSERT INTO equipos_horometros_log (
            equipo_key, area, equipo, codigo_equipo, fecha,
            lectura_anterior, lectura_nueva, delta_uso, unidad, tecnico, observaciones
        ) VALUES ({', '.join([ph]*11)})
    """, (
        ekey, area, equipo, codigo_equipo, datetime.now().strftime("%Y-%m-%d %H:%M"),
        prev_val, val_new, delta, u_clean, (tecnico or "").strip(), (observaciones or "").strip()
    ))
    conn.commit()
    conn.close()

    # Alerta automática si el contador alcanza >= 90% del intervalo PM por uso
    uso_desde_pm = max(0.0, val_new - ult_pm)
    pct_pm = (uso_desde_pm / int_pm) * 100.0 if int_pm > 0 else 0.0
    alerta_msg = ""
    if pct_pm >= 90.0:
        sev = "Alta" if pct_pm >= 100.0 else "Media"
        registrar_alerta_automatica(
            tipo="Horómetro / km PM",
            severidad=sev,
            titulo=f"PM por uso {'VENCIDO' if pct_pm >= 100.0 else 'PRÓXIMO'}: {equipo}",
            detalle=f"Acumulado {uso_desde_pm:,.1f} / {int_pm:,.0f} {u_clean} ({pct_pm:.0f}%) desde último PM.",
            referencia=codigo_equipo or ekey,
        )
        alerta_msg = f" ⚠️ Alerta PM por uso ({pct_pm:.0f}% del intervalo)."
    return True, f"Lectura registrada: {val_new:,.1f} {u_clean} (+{delta:,.1f} {u_clean}).{alerta_msg}"


def get_lecturas_uso_maquina(equipo_key=None, limite=50):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    if equipo_key:
        c.execute(f"SELECT * FROM equipos_horometros_log WHERE equipo_key = {ph} ORDER BY id DESC LIMIT {ph}", (equipo_key, int(limite)))
    else:
        c.execute(f"SELECT * FROM equipos_horometros_log ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


# ==============================================================================
# CONTROL DE HERRAMIENTAS E INSTRUMENTOS DE TALLER (PRÉSTAMOS Y CALIBRACIÓN)
# ==============================================================================

def get_herramientas_inventario():
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM herramientas_inventario ORDER BY codigo ASC, nombre ASC")
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        d["requiere_calibracion"] = int(d.get("requiere_calibracion") or 0)
        d["estado"] = d.get("estado") if d.get("estado") in ESTADOS_HERRAMIENTA else "Disponible"
        rows.append(d)
    conn.close()
    return rows


def save_herramienta(data, herramienta_id=None):
    cod = (data.get("codigo") or "").strip().upper()
    nom = (data.get("nombre") or "").strip()
    if not cod or not nom:
        return False, "Ingresa código y nombre de la herramienta o instrumento."
    est = data.get("estado") if data.get("estado") in ESTADOS_HERRAMIENTA else "Disponible"
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    vals = (
        cod, nom,
        (data.get("categoria") or "General Taller").strip(),
        (data.get("marca_modelo") or "").strip(),
        (data.get("num_serie") or "").strip(),
        (data.get("ubicacion") or "Pañol Central").strip(),
        est,
        (data.get("tecnico_asignado") or "").strip(),
        (data.get("fecha_asignacion") or "").strip(),
        1 if data.get("requiere_calibracion") else 0,
        (data.get("fecha_calibracion") or "").strip(),
        (data.get("vencimiento_calibracion") or "").strip(),
        (data.get("notas") or "").strip(),
    )
    if herramienta_id is not None:
        c.execute(f"""
            UPDATE herramientas_inventario
            SET codigo={ph}, nombre={ph}, categoria={ph}, marca_modelo={ph}, num_serie={ph},
                ubicacion={ph}, estado={ph}, tecnico_asignado={ph}, fecha_asignacion={ph},
                requiere_calibracion={ph}, fecha_calibracion={ph}, vencimiento_calibracion={ph}, notas={ph}
            WHERE id={ph}
        """, vals + (int(herramienta_id),))
        msg = f"Herramienta '{nom}' ({cod}) actualizada."
    else:
        c.execute(f"""
            INSERT INTO herramientas_inventario (
                codigo, nombre, categoria, marca_modelo, num_serie, ubicacion,
                estado, tecnico_asignado, fecha_asignacion, requiere_calibracion,
                fecha_calibracion, vencimiento_calibracion, notas
            ) VALUES ({', '.join([ph]*13)})
        """, vals)
        msg = f"Herramienta '{nom}' ({cod}) agregada al pañol."
    conn.commit()
    conn.close()
    return True, msg


def delete_herramienta(herramienta_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"DELETE FROM herramientas_inventario WHERE id = {ph}", (int(herramienta_id),))
    conn.commit()
    conn.close()
    return True


def asignar_devolver_herramienta(herramienta_id, accion, tecnico="", ot_referencia="", usuario="", nota=""):
    """
    Registra un movimiento de herramienta en 1 clic:
      - 'Prestar' -> Estado 'En uso' + técnico asignado
      - 'Devolver' -> Estado 'Disponible' + limpia técnico
      - 'Enviar a Calibración' -> Estado 'En calibración'
      - 'Reportar Dañada' -> Estado 'Dañada / En reparación'
    """
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT codigo, nombre, tecnico_asignado FROM herramientas_inventario WHERE id = {ph}", (int(herramienta_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Herramienta no encontrada."
    cod, nom, tec_prev = row
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    if accion == "Prestar":
        if not (tecnico or "").strip():
            conn.close()
            return False, "Selecciona el técnico que retira la herramienta."
        nuevo_est, tec_fin, f_asig = "En uso", tecnico.strip(), now_s
    elif accion == "Devolver":
        nuevo_est, tec_fin, f_asig = "Disponible", "", ""
    elif accion == "Enviar a Calibración":
        nuevo_est, tec_fin, f_asig = "En calibración", "", ""
    else:
        nuevo_est, tec_fin, f_asig = "Dañada / En reparación", "", ""

    c.execute(f"""
        UPDATE herramientas_inventario
        SET estado = {ph}, tecnico_asignado = {ph}, fecha_asignacion = {ph}
        WHERE id = {ph}
    """, (nuevo_est, tec_fin, f_asig, int(herramienta_id)))
    c.execute(f"""
        INSERT INTO herramientas_movimientos (
            herramienta_id, codigo_herramienta, nombre_herramienta, accion,
            tecnico, ot_referencia, fecha, usuario, nota
        ) VALUES ({', '.join([ph]*9)})
    """, (
        int(herramienta_id), cod, nom, accion,
        tec_fin or tec_prev or "", (ot_referencia or "").strip(), now_s,
        (usuario or "").strip(), (nota or "").strip()
    ))
    conn.commit()
    conn.close()
    return True, f"{nom} ({cod}): {accion} → {nuevo_est}."


def get_herramientas_movimientos(limite=80):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    c.execute(f"SELECT * FROM herramientas_movimientos ORDER BY id DESC LIMIT {ph}", (int(limite),))
    cols = [desc[0] for desc in c.description]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows

# ==============================================================================
# SUBMÓDULO DE CAJAS FIJAS POR TÉCNICO, ACTAS DE RESGUARDO Y ARQUEOS PERIÓDICOS
# ==============================================================================

def _ensure_cajas_herramientas_tables(c, db_type):
    """Crea de forma segura e idempotente las tablas de Cajas Fijas, Actas y Arqueos."""
    pk_auto = "SERIAL PRIMARY KEY" if db_type == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS herramientas_caja_tecnico (
            id {pk_auto},
            tecnico_id INTEGER NOT NULL,
            tecnico_nombre TEXT DEFAULT '',
            codigo TEXT DEFAULT '',
            nombre TEXT NOT NULL,
            categoria TEXT DEFAULT 'General Taller',
            marca_modelo TEXT DEFAULT '',
            num_serie TEXT DEFAULT '',
            cantidad REAL DEFAULT 1.0,
            estado TEXT DEFAULT 'Conforme',
            valor_unitario REAL DEFAULT 0.0,
            fecha_entrega TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            activa INTEGER DEFAULT 1,
            actualizado_en TEXT DEFAULT ''
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS herramientas_actas_caja (
            id {pk_auto},
            tecnico_id INTEGER NOT NULL,
            tecnico_nombre TEXT DEFAULT '',
            version_num INTEGER NOT NULL DEFAULT 1,
            nombre_archivo TEXT NOT NULL,
            mime_type TEXT DEFAULT 'application/pdf',
            contenido_b64 TEXT NOT NULL,
            fecha_subida TEXT NOT NULL,
            subido_por TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            total_items INTEGER DEFAULT 0,
            valor_total REAL DEFAULT 0.0,
            hash_caja TEXT DEFAULT ''
        )
    """)

    c.execute(f"""
        CREATE TABLE IF NOT EXISTS herramientas_arqueos_caja (
            id {pk_auto},
            tecnico_id INTEGER NOT NULL,
            tecnico_nombre TEXT DEFAULT '',
            supervisor TEXT DEFAULT '',
            fecha_arqueo TEXT NOT NULL,
            total_revisadas INTEGER DEFAULT 0,
            conformes INTEGER DEFAULT 0,
            desgaste INTEGER DEFAULT 0,
            danadas INTEGER DEFAULT 0,
            extraviadas INTEGER DEFAULT 0,
            cumplimiento_pct REAL DEFAULT 100.0,
            valor_extraviado REAL DEFAULT 0.0,
            observaciones TEXT DEFAULT '',
            detalle_json TEXT DEFAULT '[]'
        )
    """)


def _hash_items_caja(items_lista):
    """Huella determinística de las herramientas activas de una caja para detectar cambios post-firma."""
    import hashlib as _hl
    firmas = []
    for it in (items_lista or []):
        firmas.append((
            int(it.get("id") or 0),
            str(it.get("codigo") or "").strip().upper(),
            str(it.get("nombre") or "").strip().lower(),
            str(it.get("categoria") or "").strip().lower(),
            str(it.get("marca_modelo") or "").strip().lower(),
            str(it.get("num_serie") or "").strip().lower(),
            round(float(it.get("cantidad") or 1.0), 2),
            round(float(it.get("valor_unitario") or 0.0), 2),
        ))
    firmas.sort()
    raw = json.dumps(firmas, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _hl.sha256(raw).hexdigest()[:24]


def _hidratar_item_caja(row_dict):
    cant = max(0.0, float(row_dict.get("cantidad") or 1.0))
    val_u = max(0.0, float(row_dict.get("valor_unitario") or 0.0))
    est = row_dict.get("estado") if row_dict.get("estado") in ESTADOS_CAJA_HERRAMIENTA else "Conforme"
    row_dict["id"] = int(row_dict["id"])
    row_dict["tecnico_id"] = int(row_dict.get("tecnico_id") or 0)
    row_dict["tecnico_nombre"] = (row_dict.get("tecnico_nombre") or "").strip()
    row_dict["codigo"] = (row_dict.get("codigo") or "").strip()
    row_dict["nombre"] = (row_dict.get("nombre") or "").strip()
    row_dict["categoria"] = (row_dict.get("categoria") or "General Taller").strip()
    row_dict["marca_modelo"] = (row_dict.get("marca_modelo") or "").strip()
    row_dict["num_serie"] = (row_dict.get("num_serie") or "").strip()
    row_dict["cantidad"] = round(cant, 2)
    row_dict["estado"] = est
    row_dict["valor_unitario"] = round(val_u, 2)
    row_dict["valor_subtotal"] = round(cant * val_u, 2)
    row_dict["fecha_entrega"] = (row_dict.get("fecha_entrega") or "").strip()
    row_dict["notas"] = (row_dict.get("notas") or "").strip()
    row_dict["activa"] = int(row_dict.get("activa") if row_dict.get("activa") is not None else 1)
    return row_dict


def get_caja_herramientas_tecnico(tecnico_id=None, solo_activas=True):
    """Retorna los ítems de herramienta asignados en caja fija a un técnico (o a todos si tecnico_id es None)."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    conds = []
    params = []
    if tecnico_id is not None:
        conds.append(f"tecnico_id = {ph}")
        params.append(int(tecnico_id))
    if solo_activas:
        conds.append("activa = 1")
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    sql = f"SELECT * FROM herramientas_caja_tecnico {where} ORDER BY codigo ASC, nombre ASC, id ASC"
    try:
        c.execute(sql, tuple(params))
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        c.execute(sql, tuple(params))
    cols = [desc[0] for desc in c.description]
    rows = [_hidratar_item_caja(dict(zip(cols, r))) for r in c.fetchall()]
    conn.close()
    return rows


def save_item_caja_herramienta(data, item_id=None):
    """Inserta o actualiza una herramienta dentro de la caja fija de un técnico."""
    nom = (data.get("nombre") or "").strip()
    if not nom:
        return False, "Ingresa el nombre o descripción de la herramienta."
    try:
        tid = int(data.get("tecnico_id"))
    except Exception:
        return False, "Técnico inválido."

    cod = (data.get("codigo") or "").strip().upper()
    cat = (data.get("categoria") or "General Taller").strip()
    mm = (data.get("marca_modelo") or "").strip()
    ser = (data.get("num_serie") or "").strip()
    cant = max(0.5, float(data.get("cantidad") or 1.0))
    est = data.get("estado") if data.get("estado") in ESTADOS_CAJA_HERRAMIENTA else "Conforme"
    val_u = max(0.0, float(data.get("valor_unitario") or 0.0))
    f_ent = (data.get("fecha_entrega") or date.today().strftime("%Y-%m-%d")).strip()[:10]
    notas = (data.get("notas") or "").strip()
    tnom = (data.get("tecnico_nombre") or "").strip()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    def _exec():
        if item_id is not None:
            c.execute(f"""
                UPDATE herramientas_caja_tecnico
                SET tecnico_id={ph}, tecnico_nombre={ph}, codigo={ph}, nombre={ph}, categoria={ph},
                    marca_modelo={ph}, num_serie={ph}, cantidad={ph}, estado={ph}, valor_unitario={ph},
                    fecha_entrega={ph}, notas={ph}, activa=1, actualizado_en={ph}
                WHERE id={ph}
            """, (tid, tnom, cod, nom, cat, mm, ser, cant, est, val_u, f_ent, notas, now_s, int(item_id)))
            return f"Herramienta '{nom}' actualizada en la caja fija de {tnom or f'Técnico #{tid}'}."
        c.execute(f"""
            INSERT INTO herramientas_caja_tecnico (
                tecnico_id, tecnico_nombre, codigo, nombre, categoria, marca_modelo, num_serie,
                cantidad, estado, valor_unitario, fecha_entrega, notas, activa, actualizado_en
            ) VALUES ({', '.join([ph]*14)})
        """, (tid, tnom, cod, nom, cat, mm, ser, cant, est, val_u, f_ent, notas, 1, now_s))
        return f"Herramienta '{nom}' agregada a la caja fija de {tnom or f'Técnico #{tid}'}."

    try:
        msg = _exec()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        msg = _exec()

    conn.commit()
    conn.close()
    return True, msg


def delete_item_caja_herramienta(item_id):
    """Elimina una herramienta de la caja fija de un técnico."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    try:
        c.execute(f"DELETE FROM herramientas_caja_tecnico WHERE id = {ph}", (int(item_id),))
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
    conn.commit()
    conn.close()
    return True


def cargar_kit_basico_caja_tecnico(tecnico_id, tecnico_nombre=""):
    """Carga el kit básico estándar de 8 herramientas en la caja fija de un técnico."""
    tid = int(tecnico_id)
    tnom = (tecnico_nombre or "").strip()
    hoy_s = date.today().strftime("%Y-%m-%d")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    def _exec():
        for idx, (nom, cat, mm, cant, val_u) in enumerate(_DEFAULT_KIT_BASICO_CAJA, 1):
            cod = f"T{tid:02d}-{idx:02d}"
            c.execute(f"""
                INSERT INTO herramientas_caja_tecnico (
                    tecnico_id, tecnico_nombre, codigo, nombre, categoria, marca_modelo, num_serie,
                    cantidad, estado, valor_unitario, fecha_entrega, notas, activa, actualizado_en
                ) VALUES ({', '.join([ph]*14)})
            """, (tid, tnom, cod, nom, cat, mm, "", float(cant), "Conforme", float(val_u), hoy_s, "Kit básico estándar", 1, now_s))

    try:
        _exec()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        _exec()

    conn.commit()
    conn.close()
    return True, f"Kit básico de {len(_DEFAULT_KIT_BASICO_CAJA)} herramientas cargado en la caja de {tnom or f'Técnico #{tid}'}."


def guardar_acta_firmada_caja(
    tecnico_id,
    tecnico_nombre,
    nombre_archivo,
    mime_type,
    file_bytes,
    subido_por="",
    notas="",
):
    """Guarda en BD una nueva versión del Acta de Resguardo firmada (PDF o imagen en Base64)."""
    import base64 as _b64

    if not file_bytes:
        return False, "El archivo adjunto está vacío."
    if len(file_bytes) > 5 * 1024 * 1024:
        return False, "El archivo excede el tamaño máximo permitido de 5 MB."

    tid = int(tecnico_id)
    tnom = (tecnico_nombre or "").strip()
    items_act = get_caja_herramientas_tecnico(tecnico_id=tid, solo_activas=True)
    tot_items = len(items_act)
    val_tot = round(sum(float(i.get("valor_subtotal") or 0.0) for i in items_act), 2)
    h_caja = _hash_items_caja(items_act)
    b64_str = _b64.b64encode(file_bytes).decode("ascii")
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    def _exec():
        c.execute(f"SELECT COALESCE(MAX(version_num), 0) FROM herramientas_actas_caja WHERE tecnico_id = {ph}", (tid,))
        ver = int((c.fetchone() or [0])[0] or 0) + 1
        c.execute(f"""
            INSERT INTO herramientas_actas_caja (
                tecnico_id, tecnico_nombre, version_num, nombre_archivo, mime_type,
                contenido_b64, fecha_subida, subido_por, notas, total_items, valor_total, hash_caja
            ) VALUES ({', '.join([ph]*12)})
        """, (
            tid, tnom, ver, (nombre_archivo or f"acta_v{ver}.pdf").strip(),
            (mime_type or "application/pdf").strip(), b64_str, now_s,
            (subido_por or "").strip(), (notas or "").strip(), tot_items, val_tot, h_caja
        ))
        return ver

    try:
        ver_num = _exec()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        ver_num = _exec()

    conn.commit()
    conn.close()
    return True, f"Acta de Resguardo v{ver_num} guardada correctamente para {tnom}."


def get_actas_caja_tecnico(tecnico_id, incluir_contenido=False):
    """Lista todas las versiones del Acta de Resguardo firmadas para un técnico (la más reciente primero)."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    cols_sel = (
        "id, tecnico_id, tecnico_nombre, version_num, nombre_archivo, mime_type, "
        "fecha_subida, subido_por, notas, total_items, valor_total, hash_caja"
        + (", contenido_b64" if incluir_contenido else "")
    )
    sql = f"SELECT {cols_sel} FROM herramientas_actas_caja WHERE tecnico_id = {ph} ORDER BY version_num DESC, id DESC"
    try:
        c.execute(sql, (int(tecnico_id),))
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        c.execute(sql, (int(tecnico_id),))
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        d["id"] = int(d["id"])
        d["tecnico_id"] = int(d["tecnico_id"])
        d["version_num"] = int(d.get("version_num") or 1)
        d["total_items"] = int(d.get("total_items") or 0)
        d["valor_total"] = round(float(d.get("valor_total") or 0.0), 2)
        rows.append(d)
    conn.close()
    return rows


def get_acta_caja_por_id(acta_id):
    """Retorna el registro completo (incluyendo contenido_b64) de un Acta firmada específica."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    sql = f"SELECT * FROM herramientas_actas_caja WHERE id = {ph}"
    try:
        c.execute(sql, (int(acta_id),))
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        c.execute(sql, (int(acta_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cols = [desc[0] for desc in c.description]
    d = dict(zip(cols, row))
    d["id"] = int(d["id"])
    d["tecnico_id"] = int(d["tecnico_id"])
    d["version_num"] = int(d.get("version_num") or 1)
    d["total_items"] = int(d.get("total_items") or 0)
    d["valor_total"] = round(float(d.get("valor_total") or 0.0), 2)
    conn.close()
    return d


def delete_acta_caja(acta_id):
    """Elimina una versión histórica de Acta de Resguardo."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    try:
        c.execute(f"DELETE FROM herramientas_actas_caja WHERE id = {ph}", (int(acta_id),))
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
    conn.commit()
    conn.close()
    return True


def registrar_arqueo_caja(
    tecnico_id,
    tecnico_nombre,
    supervisor,
    detalle_lista,
    observaciones="",
    actualizar_estados_caja=True,
):
    """Registra una auditoría/arqueo periódico de la caja fija de un técnico y actualiza estados si aplica."""
    det = list(detalle_lista or [])
    if not det:
        return False, "No hay herramientas para registrar en el arqueo.", None

    tid = int(tecnico_id)
    tnom = (tecnico_nombre or "").strip()
    sup = (supervisor or "Supervisor").strip()
    now_s = datetime.now().strftime("%Y-%m-%d %H:%M")

    tot = len(det)
    n_conf = sum(1 for d in det if d.get("estado_hallado") == "Conforme")
    n_desg = sum(1 for d in det if d.get("estado_hallado") == "Desgaste normal")
    n_dan = sum(1 for d in det if d.get("estado_hallado") == "Dañada")
    n_ext = sum(1 for d in det if d.get("estado_hallado") == "Extraviada")
    cump = round(((n_conf + n_desg) / tot) * 100.0, 1) if tot > 0 else 100.0
    val_ext = round(
        sum(
            float(d.get("cantidad") or 1.0) * float(d.get("valor_unitario") or 0.0)
            for d in det
            if d.get("estado_hallado") == "Extraviada"
        ),
        2,
    )

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)

    vals = (
        tid, tnom, sup, now_s, tot, n_conf, n_desg, n_dan, n_ext,
        cump, val_ext, (observaciones or "").strip(), json.dumps(det, ensure_ascii=False)
    )

    def _exec():
        if db_type == "postgres":
            c.execute(f"""
                INSERT INTO herramientas_arqueos_caja (
                    tecnico_id, tecnico_nombre, supervisor, fecha_arqueo,
                    total_revisadas, conformes, desgaste, danadas, extraviadas,
                    cumplimiento_pct, valor_extraviado, observaciones, detalle_json
                ) VALUES ({', '.join([ph]*13)}) RETURNING id
            """, vals)
            new_id = int(c.fetchone()[0])
        else:
            c.execute(f"""
                INSERT INTO herramientas_arqueos_caja (
                    tecnico_id, tecnico_nombre, supervisor, fecha_arqueo,
                    total_revisadas, conformes, desgaste, danadas, extraviadas,
                    cumplimiento_pct, valor_extraviado, observaciones, detalle_json
                ) VALUES ({', '.join([ph]*13)})
            """, vals)
            new_id = int(c.lastrowid)

        if actualizar_estados_caja:
            for d in det:
                iid = d.get("item_id")
                est_h = d.get("estado_hallado")
                if iid is not None and est_h in ESTADOS_CAJA_HERRAMIENTA:
                    c.execute(
                        f"UPDATE herramientas_caja_tecnico SET estado = {ph}, actualizado_en = {ph} WHERE id = {ph}",
                        (est_h, now_s, int(iid)),
                    )
        return new_id

    try:
        arq_id = _exec()
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        arq_id = _exec()

    conn.commit()
    conn.close()
    return True, f"Arqueo ARQ-{arq_id} guardado para {tnom} (Cumplimiento: {cump:.1f}%).", arq_id


def get_arqueos_caja(tecnico_id=None, limite=100):
    """Retorna el historial de arqueos periódicos de cajas de herramientas."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    if tecnico_id is not None:
        sql = f"SELECT * FROM herramientas_arqueos_caja WHERE tecnico_id = {ph} ORDER BY id DESC LIMIT {ph}"
        params = (int(tecnico_id), int(limite))
    else:
        sql = f"SELECT * FROM herramientas_arqueos_caja ORDER BY id DESC LIMIT {ph}"
        params = (int(limite),)
    try:
        c.execute(sql, params)
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        c.execute(sql, params)
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        d["id"] = int(d["id"])
        d["tecnico_id"] = int(d.get("tecnico_id") or 0)
        d["total_revisadas"] = int(d.get("total_revisadas") or 0)
        d["conformes"] = int(d.get("conformes") or 0)
        d["desgaste"] = int(d.get("desgaste") or 0)
        d["danadas"] = int(d.get("danadas") or 0)
        d["extraviadas"] = int(d.get("extraviadas") or 0)
        d["cumplimiento_pct"] = round(float(d.get("cumplimiento_pct") or 0.0), 1)
        d["valor_extraviado"] = round(float(d.get("valor_extraviado") or 0.0), 2)
        try:
            d["detalle"] = json.loads(d.get("detalle_json") or "[]")
        except Exception:
            d["detalle"] = []
        rows.append(d)
    conn.close()
    return rows


def get_resumen_cajas_tecnicos():
    """Consolida por técnico su caja fija, valor bajo custodia, vigencia de Acta firmada y último arqueo."""
    tecs = get_tecnicos_planta(solo_activos=False)
    items_all = get_caja_herramientas_tecnico(tecnico_id=None, solo_activas=True)
    arqueos_all = get_arqueos_caja(limite=500)

    items_by_tid = {}
    for it in items_all:
        items_by_tid.setdefault(int(it["tecnico_id"]), []).append(it)

    ult_arq_by_tid = {}
    for aq in arqueos_all:
        tid_a = int(aq["tecnico_id"])
        if tid_a not in ult_arq_by_tid:
            ult_arq_by_tid[tid_a] = aq

    # Cargar última acta por técnico en una sola consulta sin contenido Base64
    conn, db_type = get_connection()
    c = conn.cursor()
    sql_actas = """
        SELECT id, tecnico_id, tecnico_nombre, version_num, nombre_archivo, mime_type,
               fecha_subida, subido_por, notas, total_items, valor_total, hash_caja
        FROM herramientas_actas_caja
        ORDER BY version_num DESC, id DESC
    """
    try:
        c.execute(sql_actas)
    except Exception:
        if db_type == "postgres":
            conn.rollback()
        _ensure_cajas_herramientas_tables(c, db_type)
        conn.commit()
        c.execute(sql_actas)
    cols_a = [desc[0] for desc in c.description]
    ult_acta_by_tid = {}
    for r in c.fetchall():
        d = dict(zip(cols_a, r))
        tid_ac = int(d["tecnico_id"])
        if tid_ac not in ult_acta_by_tid:
            d["id"] = int(d["id"])
            d["version_num"] = int(d.get("version_num") or 1)
            d["total_items"] = int(d.get("total_items") or 0)
            d["valor_total"] = round(float(d.get("valor_total") or 0.0), 2)
            ult_acta_by_tid[tid_ac] = d
    conn.close()

    resumen = []
    for t in tecs:
        tid = int(t["id"])
        its = items_by_tid.get(tid, [])
        n_herr = len(its)
        val_cust = round(sum(float(i.get("valor_subtotal") or 0.0) for i in its), 2)
        n_ext = sum(1 for i in its if i.get("estado") == "Extraviada")
        n_dan = sum(1 for i in its if i.get("estado") == "Dañada")
        acta_v = ult_acta_by_tid.get(tid)

        if n_herr == 0:
            cod_f = "sin_caja"
            est_f = "⚪ Sin caja asignada"
        elif not acta_v:
            cod_f = "pendiente"
            est_f = "🔴 Pendiente de firma"
        else:
            cur_hash = _hash_items_caja(its)
            if (acta_v.get("hash_caja") or "") == cur_hash:
                cod_f = "vigente"
                est_f = f"🟢 Vigente (v{acta_v['version_num']})"
            else:
                cod_f = "desactualizada"
                est_f = f"🟡 Re-firmar (v{acta_v['version_num']} → v{acta_v['version_num'] + 1})"

        ult_aq = ult_arq_by_tid.get(tid)
        if ult_aq:
            ult_aq_lbl = f"{str(ult_aq['fecha_arqueo'])[:10]} ({ult_aq['cumplimiento_pct']:.0f}%)"
        else:
            ult_aq_lbl = "Sin arqueo"

        resumen.append({
            "tecnico_id": tid,
            "tecnico": t["nombre"],
            "especialidad": t.get("especialidad") or "Multidisciplinario",
            "total_herramientas": n_herr,
            "valor_custodia": val_cust,
            "codigo_firma": cod_f,
            "estado_firma": est_f,
            "acta_vigente": acta_v,
            "ultimo_arqueo_lbl": ult_aq_lbl,
            "n_extraviadas": n_ext,
            "n_danadas": n_dan,
        })
    return resumen


# ==============================================================================
# CONFIGURACIÓN DE BETA E HISTORIAL PERSISTENTE CON AUTO-PURGA ESTRICTA
# ==============================================================================

DEFAULT_BETA_CONFIG = {
    "modelo_preferido": "auto",
    "voz_velocidad": 1.02,
    "voz_tono": 0.98,
    "voz_chime": True,
    "voz_max_chars": 560,
    "voz_preferida": "auto",
    "voz_modo": "resumen",
    "saludo_login_activo": True,
    "siempre_activo_global": True,
    "memoria_planta": "",
    "modo_taller_siempre_activo": False,
    "deptos_habilitados": ["TODOS"],
    "deptos_acciones": ["Mantenimiento"],
    "deptos_costos": ["Mantenimiento"],
    "historial_activo": True,
    "historial_max_registros": 100,
    "wake_word": "Beta",
    "wake_aliases": "veta, asistente",
    "cerrar_sesion_voz_activo": True,
    "cerrar_sesion_modo": "palabra",
    "cerrar_sesion_palabra": "Código Azul",
    "login_beta_activo": True,
    "login_beta_modo": "hibrido",
    "login_beta_usuarios": ["admin"],
    "login_beta_palabra": "Acceso Planta",
}


def get_beta_config(cfg=None):
    """Retorna la configuración normalizada de BETA guardada en config['beta_cfg']."""
    if cfg is None:
        cfg = get_config()
    raw = cfg.get("beta_cfg") if isinstance(cfg, dict) else {}
    if not isinstance(raw, dict):
        raw = {}
    out = dict(DEFAULT_BETA_CONFIG)
    for k, v_def in DEFAULT_BETA_CONFIG.items():
        if k in raw and raw[k] is not None:
            out[k] = raw[k]
    # Migrar automáticamente modelos retirados/obsoletos de Gemini a selección automática ("auto")
    if str(out.get("modelo_preferido") or "").strip() in ("gemini-2.0-flash", "gemini-1.5-flash", "gemini-1.5-pro", ""):
        out["modelo_preferido"] = "auto"
    out["voz_velocidad"] = max(0.75, min(1.35, float(out.get("voz_velocidad", 1.02))))
    out["voz_tono"] = max(0.75, min(1.25, float(out.get("voz_tono", 0.98))))
    out["voz_chime"] = bool(out.get("voz_chime", True))
    out["voz_max_chars"] = max(200, min(1200, int(out.get("voz_max_chars", 560))))
    out["voz_preferida"] = str(out.get("voz_preferida") or "auto").strip() or "auto"
    out["voz_modo"] = str(out.get("voz_modo") or "resumen").strip()
    if out["voz_modo"] not in ("resumen", "titular"):
        out["voz_modo"] = "resumen"
    out["saludo_login_activo"] = bool(out.get("saludo_login_activo", True))
    out["siempre_activo_global"] = bool(out.get("siempre_activo_global", True))
    out["memoria_planta"] = str(out.get("memoria_planta") or "").strip()[:2500]
    out["modo_taller_siempre_activo"] = bool(out.get("modo_taller_siempre_activo", False))
    out["historial_activo"] = bool(out.get("historial_activo", True))
    out["historial_max_registros"] = max(10, min(500, int(out.get("historial_max_registros", 100))))
    for lk in ("deptos_habilitados", "deptos_acciones", "deptos_costos"):
        val_l = out.get(lk)
        if not isinstance(val_l, list):
            out[lk] = list(DEFAULT_BETA_CONFIG[lk])
    out["wake_word"] = str(out.get("wake_word") or "Beta").strip() or "Beta"
    out["wake_aliases"] = str(out.get("wake_aliases") or "veta, asistente").strip()
    out["cerrar_sesion_voz_activo"] = bool(out.get("cerrar_sesion_voz_activo", True))
    modo_cs = str(out.get("cerrar_sesion_modo") or "palabra").strip().lower()
    if modo_cs not in ("palabra", "pin", "ambos"):
        modo_cs = "palabra"
    out["cerrar_sesion_modo"] = modo_cs
    pal_cs = str(out.get("cerrar_sesion_palabra") or "").strip()[:60]
    out["cerrar_sesion_palabra"] = pal_cs if len(pal_cs) >= 2 else "Código Azul"
    out["login_beta_activo"] = bool(out.get("login_beta_activo", True))
    modo_lb = str(out.get("login_beta_modo") or "hibrido").strip().lower()
    if modo_lb not in ("hibrido", "rfid_pin", "pin", "rfid"):
        modo_lb = "hibrido"
    out["login_beta_modo"] = modo_lb
    raw_lbu = out.get("login_beta_usuarios")
    if not isinstance(raw_lbu, list):
        raw_lbu = list(DEFAULT_BETA_CONFIG["login_beta_usuarios"])
    lbu_clean = []
    seen_lbu = set()
    for u_lb in raw_lbu:
        us_lb = str(u_lb or "").strip().lstrip("@")
        if us_lb and us_lb.lower() not in seen_lbu:
            seen_lbu.add(us_lb.lower())
            lbu_clean.append(us_lb)
    out["login_beta_usuarios"] = lbu_clean
    pal_lb = str(out.get("login_beta_palabra") or "").strip()[:60]
    out["login_beta_palabra"] = pal_lb if len(pal_lb) >= 2 else "Acceso Planta"
    return out


def get_user_by_username(username):
    """Retorna el diccionario normalizado de un usuario por username (sin contraseña) o None."""
    u_q = str(username or "").strip().lstrip("@")
    if not u_q:
        return None
    conn, db_type = get_connection()
    c = conn.cursor()
    _ensure_users_cols(conn, c, db_type)
    ph = _ph(db_type)
    c.execute(
        f"SELECT username, name, departamento, role, COALESCE(codigo_empleado, '') FROM users WHERE LOWER(username) = LOWER({ph}) LIMIT 1",
        (u_q,),
    )
    row = c.fetchone()
    if not row:
        conn.close()
        return None
    cod_emp = _resolver_codigo_empleado_usuario(c, db_type, row[0], row[4])
    conn.close()
    return {
        "username": row[0],
        "name": row[1],
        "departamento": row[2],
        "role": _normalizar_role(row[0], row[3]),
        "codigo_empleado": cod_emp,
    }


def usuario_autorizado_login_beta(user_or_username, cfg=None, jcfg=None):
    """
    Verifica si una cuenta tiene permiso efectivo para iniciar sesión mediante BETA:
      1. El acceso asistido por BETA debe estar habilitado (`login_beta_activo`).
      2. La cuenta debe estar en la lista blanca `login_beta_usuarios`.
      3. La cuenta debe tener permiso de uso de BETA según su rol/departamento y Control de Módulos.
    """
    if cfg is None:
        cfg = get_config()
    jc = jcfg if isinstance(jcfg, dict) else get_beta_config(cfg)
    if not jc.get("login_beta_activo", True):
        return False

    if isinstance(user_or_username, dict):
        u_obj = user_or_username
    else:
        u_obj = get_user_by_username(str(user_or_username or ""))
    if not isinstance(u_obj, dict) or not u_obj.get("username"):
        return False

    uname_l = str(u_obj.get("username") or "").strip().lower()
    permitidos = {str(x or "").strip().lstrip("@").lower() for x in (jc.get("login_beta_usuarios") or [])}
    if uname_l not in permitidos:
        return False

    role_u = _normalizar_role(u_obj.get("username"), u_obj.get("role"))
    if role_u == "superadmin":
        return True

    # Validar permiso efectivo de BETA en Control de Módulos (override individual > gerencial/admin_interno > depto.)
    perm_raw = cfg.get("permisos_portal") if isinstance(cfg, dict) else {}
    tabs_raw = (perm_raw or {}).get("tabs") if isinstance(perm_raw, dict) else {}
    overrides = (perm_raw or {}).get("usuarios_override") if isinstance(perm_raw, dict) else {}
    ov_u = overrides.get(uname_l) if isinstance(overrides, dict) else None

    if isinstance(ov_u, dict) and ov_u.get("modo") == "custom":
        ov_tabs = ov_u.get("tabs") if isinstance(ov_u.get("tabs"), dict) else {}
        return bool(ov_tabs.get("💠 BETA", True))

    if isinstance(ov_u, dict) and ov_u.get("modo") == "gerencial":
        perfil_u = "gerencial"
    elif role_u == "admin_interno":
        perfil_u = "admin_interno"
    else:
        perfil_u = "mantenimiento" if str(u_obj.get("departamento") or "").strip().lower() == "mantenimiento" else "otros"

    if isinstance(tabs_raw, dict) and "💠 BETA" in tabs_raw:
        tab_beta = tabs_raw.get("💠 BETA")
        if isinstance(tab_beta, dict):
            if perfil_u in tab_beta:
                return bool(tab_beta.get(perfil_u, True))
            if perfil_u in ("admin_interno", "gerencial"):
                return True
            return bool(tab_beta.get(perfil_u, True))
        return bool(tab_beta)

    # Respaldo retrocompatible si aún no existe configuración de tabs
    if perfil_u in ("admin_interno", "gerencial"):
        return True
    deptos_hab = jc.get("deptos_habilitados") or ["TODOS"]
    if "TODOS" in deptos_hab:
        return True
    d_u = str(u_obj.get("departamento") or "").strip().lower()
    return any(str(x or "").strip().lower() == d_u for x in deptos_hab)


def buscar_usuario_login_beta_por_rfid(codigo_rfid, cfg=None):
    """
    A partir de un UID RFID leído en la pantalla de acceso, resuelve el técnico activo
    y su cuenta de portal vinculada (priorizando `usuario_vinculado`, luego `codigo_empleado`
    y finalmente coincidencia exacta de nombre).
    Retorna `(user_dict_o_None, tecnico_dict_o_None)`.
    """
    tec = buscar_tecnico_por_rfid(codigo_rfid)
    if not tec:
        return None, None

    u_vinc = str(tec.get("usuario_vinculado") or "").strip()
    if u_vinc:
        u_obj = get_user_by_username(u_vinc)
        if u_obj:
            return u_obj, tec

    users_all = get_all_users()
    cod_t = str(tec.get("codigo_empleado") or "").strip().lower()
    if cod_t:
        for u in users_all:
            if str(u.get("codigo_empleado") or "").strip().lower() == cod_t:
                return u, tec

    nom_t_n, nom_t_c = _norm_identidad_fichaje(tec.get("nombre"))
    if nom_t_n:
        for u in users_all:
            un_n, un_c = _norm_identidad_fichaje(u.get("name"))
            if (un_n and un_n == nom_t_n) or (un_c and un_c == nom_t_c):
                return u, tec

    return None, tec


def save_beta_config(j_cfg):
    """Guarda la configuración de BETA en config y aplica el nuevo límite de historial."""
    cfg = get_config()
    clean = get_beta_config({"beta_cfg": j_cfg})
    cfg["beta_cfg"] = clean
    save_config(cfg)
    if clean["historial_activo"]:
        purgar_beta_historial(conservar_ultimos=clean["historial_max_registros"])
    return True, "Configuración de BETA guardada correctamente."


def add_beta_mensaje(
    username,
    nombre_usuario,
    departamento,
    role,
    content,
    modelo="",
    tools=None,
    origen="chat",
    max_registros=None,
):
    """
    Guarda un mensaje de BETA en `beta_historial` y ejecuta auto-purga inmediata
    para garantizar que nunca se supere `max_registros` en la base de datos.
    """
    jcfg = get_beta_config()
    if not jcfg.get("historial_activo", True):
        return False
    cap = max(10, min(500, int(max_registros if max_registros is not None else jcfg.get("historial_max_registros", 100))))
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    ts_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tools_str = json.dumps(list(tools or []), ensure_ascii=False)
    c.execute(
        f"""
        INSERT INTO beta_historial (
            timestamp, username, nombre_usuario, departamento, role, content, modelo, tools_json, origen
        ) VALUES ({', '.join([ph] * 9)})
        """,
        (
            ts_now,
            str(username or "").strip(),
            str(nombre_usuario or "").strip(),
            str(departamento or "").strip(),
            str(role or "user").strip(),
            str(content or "")[:6000],
            str(modelo or "").strip(),
            tools_str,
            str(origen or "chat").strip(),
        ),
    )
    # Auto-purga estricta: conservar solo los últimos `cap` registros globales
    c.execute(
        f"DELETE FROM beta_historial WHERE id NOT IN (SELECT id FROM (SELECT id FROM beta_historial ORDER BY id DESC LIMIT {ph}) AS keep_j)",
        (cap,),
    )
    conn.commit()
    conn.close()
    return True


def get_beta_historial(username=None, limite=50):
    """Recupera el historial reciente de BETA (filtrado por usuario o global para auditoría)."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    lim = max(1, min(500, int(limite or 50)))
    if username:
        c.execute(
            f"SELECT * FROM beta_historial WHERE LOWER(username) = LOWER({ph}) ORDER BY id DESC LIMIT {ph}",
            (str(username).strip(), lim),
        )
    else:
        c.execute(f"SELECT * FROM beta_historial ORDER BY id DESC LIMIT {ph}", (lim,))
    cols = [desc[0] for desc in c.description]
    rows = []
    for r in c.fetchall():
        d = dict(zip(cols, r))
        try:
            d["tools"] = json.loads(d.get("tools_json") or "[]")
        except Exception:
            d["tools"] = []
        rows.append(d)
    conn.close()
    rows.reverse()
    return rows


def get_beta_historial_count():
    """Retorna la cantidad actual de registros almacenados en `beta_historial`."""
    conn, _ = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM beta_historial")
    cnt = int((c.fetchone() or [0])[0] or 0)
    conn.close()
    return cnt


def purgar_beta_historial(conservar_ultimos=0, username=None):
    """Elimina registros antiguos o todos los registros de `beta_historial`."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    keep = max(0, int(conservar_ultimos or 0))
    if username:
        if keep == 0:
            c.execute(f"DELETE FROM beta_historial WHERE LOWER(username) = LOWER({ph})", (str(username).strip(),))
        else:
            c.execute(
                f"DELETE FROM beta_historial WHERE LOWER(username) = LOWER({ph}) AND id NOT IN "
                f"(SELECT id FROM (SELECT id FROM beta_historial WHERE LOWER(username) = LOWER({ph}) ORDER BY id DESC LIMIT {ph}) AS keep_u)",
                (str(username).strip(), str(username).strip(), keep),
            )
    else:
        if keep == 0:
            c.execute("DELETE FROM beta_historial")
        else:
            c.execute(
                f"DELETE FROM beta_historial WHERE id NOT IN "
                f"(SELECT id FROM (SELECT id FROM beta_historial ORDER BY id DESC LIMIT {ph}) AS keep_all)",
                (keep,),
            )
    eliminados = c.rowcount or 0
    conn.commit()
    conn.close()
    return eliminados


# ==============================================================================
# CACHÉ AUTOMÁTICA DE LECTURAS E INVALIDACIÓN EN ESCRITURAS (RENDIMIENTO CLOUD)
# ==============================================================================
import functools as _functools


# ==============================================================================
# CONFIGURACIÓN DE ALERTAS POR VOZ (POR DEPARTAMENTO + EQUIPOS CRÍTICOS)
# ==============================================================================

def get_alertas_voz_config(cfg=None):
    """
    Retorna la configuración normalizada de alertas por voz de la planta.
    Por defecto:
      - Tickets / OTs: solo Mantenimiento habilitado (todas las prioridades).
      - Equipos Críticos / Importantes: criticidades A y B + selección manual,
        estados IoT ALARMA y ADVERTENCIA, máquina detenida por falla y alertas del centro,
        con cooldown anti-fatiga de 15 minutos.
    """
    if cfg is None:
        cfg = get_config()
    deptos_cat = [str(d).strip() for d in (cfg.get("departamentos") or DEFAULT_DEPARTAMENTOS) if str(d).strip()]
    deptos_map_low = {d.lower(): d for d in deptos_cat}
    raw = cfg.get("alertas_voz_cfg") if isinstance(cfg.get("alertas_voz_cfg"), dict) else {}

    def _norm_dept_list(val, default_list):
        if val is None:
            base = list(default_list)
        elif isinstance(val, list):
            base = list(val)
        else:
            base = list(default_list)
        out = []
        seen = set()
        for item in base:
            s = str(item or "").strip()
            if not s:
                continue
            canon = deptos_map_low.get(s.lower(), s)
            if canon.lower() not in seen:
                seen.add(canon.lower())
                out.append(canon)
        return out

    def _norm_in_allowed(val, allowed, default_list):
        if val is None:
            return list(default_list)
        if not isinstance(val, list):
            return list(default_list)
        out = [x for x in allowed if x in val]
        return out

    raw_keys = raw.get("equipos_vigilados_keys")
    eq_keys = sorted({str(k).strip() for k in raw_keys if str(k).strip()}) if isinstance(raw_keys, list) else []

    try:
        cooldown_m = max(1, min(240, int(raw.get("cooldown_min", DEFAULT_ALERTAS_VOZ_CFG["cooldown_min"]))))
    except Exception:
        cooldown_m = DEFAULT_ALERTAS_VOZ_CFG["cooldown_min"]

    return {
        "habilitada_tickets": bool(raw.get("habilitada_tickets", DEFAULT_ALERTAS_VOZ_CFG["habilitada_tickets"])),
        "departamentos_tickets": _norm_dept_list(raw.get("departamentos_tickets"), DEFAULT_ALERTAS_VOZ_CFG["departamentos_tickets"]),
        "prioridades_tickets": _norm_in_allowed(raw.get("prioridades_tickets"), PRIORIDADES_TICKET, DEFAULT_ALERTAS_VOZ_CFG["prioridades_tickets"]),
        "habilitada_criticos": bool(raw.get("habilitada_criticos", DEFAULT_ALERTAS_VOZ_CFG["habilitada_criticos"])),
        "departamentos_criticos": _norm_dept_list(raw.get("departamentos_criticos"), DEFAULT_ALERTAS_VOZ_CFG["departamentos_criticos"]),
        "criticidades_vigiladas": _norm_in_allowed(raw.get("criticidades_vigiladas"), CRITICIDADES_MAQUINA, DEFAULT_ALERTAS_VOZ_CFG["criticidades_vigiladas"]),
        "estados_iot_voz": _norm_in_allowed(raw.get("estados_iot_voz"), ["ALARMA", "ADVERTENCIA"], DEFAULT_ALERTAS_VOZ_CFG["estados_iot_voz"]),
        "incluir_maquina_detenida": bool(raw.get("incluir_maquina_detenida", DEFAULT_ALERTAS_VOZ_CFG["incluir_maquina_detenida"])),
        "incluir_alertas_centro": bool(raw.get("incluir_alertas_centro", DEFAULT_ALERTAS_VOZ_CFG["incluir_alertas_centro"])),
        "equipos_vigilados_keys": eq_keys,
        "cooldown_min": cooldown_m,
        "tono_urgente_criticos": bool(raw.get("tono_urgente_criticos", DEFAULT_ALERTAS_VOZ_CFG["tono_urgente_criticos"])),
        "incluir_superadmin_siempre": bool(raw.get("incluir_superadmin_siempre", DEFAULT_ALERTAS_VOZ_CFG["incluir_superadmin_siempre"])),
        "ntfy_habilitado": bool(raw.get("ntfy_habilitado", False)),
        "ntfy_servidor": (str(raw.get("ntfy_servidor") or "https://ntfy.sh").strip().rstrip("/") or "https://ntfy.sh"),
        "ntfy_prefijo_tema": slugify_ntfy_topic(raw.get("ntfy_prefijo_tema") or ""),
        "ntfy_token": str(raw.get("ntfy_token") or "").strip(),
        "ntfy_enviar_tickets": bool(raw.get("ntfy_enviar_tickets", True)),
        "ntfy_enviar_criticos": bool(raw.get("ntfy_enviar_criticos", True)),
        "ntfy_url_portal": str(raw.get("ntfy_url_portal") or "").strip(),
        "ntfy_temas_por_depto": {
            deptos_map_low.get(str(dk).strip().lower(), str(dk).strip()): slugify_ntfy_topic(dv)
            for dk, dv in (raw.get("ntfy_temas_por_depto") or {}).items()
            if str(dk).strip() and slugify_ntfy_topic(dv)
        } if isinstance(raw.get("ntfy_temas_por_depto"), dict) else {},
    }


def save_alertas_voz_config(voz_cfg):
    """Guarda en config['maestros']['alertas_voz_cfg'] la configuración de alertas por voz."""
    cfg = get_config()
    merged = dict(DEFAULT_ALERTAS_VOZ_CFG)
    if isinstance(voz_cfg, dict):
        merged.update(voz_cfg)
    cfg["alertas_voz_cfg"] = merged
    norm = get_alertas_voz_config(cfg)
    cfg["alertas_voz_cfg"] = norm
    save_config(cfg)
    return True, "Configuración de Alertas por Voz guardada correctamente."


def usuario_habilitado_alerta_voz(user, tipo="cualquiera", cfg=None, voz_cfg=None, es_superadmin=False):
    """
    Evalúa si el usuario actual puede escuchar alertas por voz según su departamento y rol.
    tipo: 'tickets' | 'criticos' | 'cualquiera'
    """
    if not user:
        return False
    vcfg = voz_cfg if isinstance(voz_cfg, dict) else get_alertas_voz_config(cfg)
    dept_u = (user.get("departamento") or "").strip().lower()
    sa_always = bool(es_superadmin and vcfg.get("incluir_superadmin_siempre", True))

    def _ok_tickets():
        if not vcfg.get("habilitada_tickets", True):
            return False
        if sa_always:
            return True
        allowed = {str(d).strip().lower() for d in (vcfg.get("departamentos_tickets") or [])}
        return bool(dept_u and dept_u in allowed)

    def _ok_criticos():
        if not vcfg.get("habilitada_criticos", True):
            return False
        if sa_always:
            return True
        allowed = {str(d).strip().lower() for d in (vcfg.get("departamentos_criticos") or [])}
        return bool(dept_u and dept_u in allowed)

    if tipo == "tickets":
        return _ok_tickets()
    if tipo == "criticos":
        return _ok_criticos()
    return _ok_tickets() or _ok_criticos()


def get_catalogo_equipos_criticidad(cfg=None, areas_filtro=None):
    """
    Retorna el inventario consolidado de equipos de planta con su equipo_key, criticidad (A/B/C),
    estado operativo y cantidad de sensores IoT vinculados.
    """
    if cfg is None:
        cfg = get_config()
    fichas = get_all_equipos_fichas()
    balizas = get_balizas_config(solo_activas=True)
    areas_ok = {a.strip() for a in areas_filtro} if areas_filtro is not None else None

    sens_por_key = {}
    for b in balizas:
        ek_b = make_equipo_ficha_key(b.get("area", ""), b.get("equipo", ""), b.get("codigo_equipo", ""))
        sens_por_key.setdefault(ek_b, []).append(b["baliza_id"])

    catalogo = []
    seen = set()
    for area_nom, eqs in (cfg.get("equiposPorArea") or {}).items():
        if areas_ok is not None and area_nom not in areas_ok:
            continue
        for eq in (eqs or []):
            nom = (eq.get("nombre") or "").strip()
            cod = (eq.get("codigo") or "").strip()
            sala = (eq.get("sala") or "").strip()
            if not nom:
                continue
            ek = make_equipo_ficha_key(area_nom, nom, cod)
            if ek in seen:
                continue
            seen.add(ek)
            ficha = fichas.get(ek) or {}
            crit = ficha.get("criticidad") if ficha.get("criticidad") in CRITICIDADES_MAQUINA else "B"
            est_op = ficha.get("estado_operativo") if ficha.get("estado_operativo") in ESTADOS_MAQUINA else "Operando"
            catalogo.append({
                "equipo_key": ek,
                "area": area_nom,
                "sala": sala or ficha.get("sala", ""),
                "equipo": nom,
                "codigo_equipo": cod,
                "criticidad": crit,
                "estado_operativo": est_op,
                "sensores_ids": sens_por_key.get(ek, []),
                "label": f"[{crit}] {nom}" + (f" ({cod})" if cod else "") + f" — {area_nom}",
            })

    # Incluir equipos presentes solo en balizas_config (si los hubiera)
    for b in balizas:
        area_b = (b.get("area") or "").strip()
        nom_b = (b.get("equipo") or "").strip()
        cod_b = (b.get("codigo_equipo") or "").strip()
        if not area_b or not nom_b:
            continue
        if areas_ok is not None and area_b not in areas_ok:
            continue
        ek = make_equipo_ficha_key(area_b, nom_b, cod_b)
        if ek in seen:
            continue
        seen.add(ek)
        ficha = fichas.get(ek) or {}
        crit = ficha.get("criticidad") if ficha.get("criticidad") in CRITICIDADES_MAQUINA else "B"
        est_op = ficha.get("estado_operativo") if ficha.get("estado_operativo") in ESTADOS_MAQUINA else "Operando"
        catalogo.append({
            "equipo_key": ek,
            "area": area_b,
            "sala": (b.get("sala") or "").strip() or ficha.get("sala", ""),
            "equipo": nom_b,
            "codigo_equipo": cod_b,
            "criticidad": crit,
            "estado_operativo": est_op,
            "sensores_ids": sens_por_key.get(ek, []),
            "label": f"[{crit}] {nom_b}" + (f" ({cod_b})" if cod_b else "") + f" — {area_b}",
        })

    ord_c = {"A": 0, "B": 1, "C": 2}
    catalogo.sort(key=lambda x: (ord_c.get(x["criticidad"], 1), x["area"], x["equipo"]))
    return catalogo


def escanear_equipos_criticos_en_alerta(cfg=None, voz_cfg=None, areas_filtro=None, umbral_offline_seg=90):
    """
    Escanea en tiempo real los equipos importantes o críticos (según criticidades vigiladas A/B/C
    y lista manual de equipos prioritarios) combinando 3 fuentes:
      1) Telemetría IoT en vivo (balizas/nodos EN LÍNEA en ALARMA o ADVERTENCIA).
      2) Estado operativo en Control de Máquinas ('Detenida por falla').
      3) Alertas activas Críticas/Altas en el Centro de Alarmas.
    Retorna lista ordenada de incidencias activas consolidada por equipo.
    """
    if cfg is None:
        cfg = get_config()
    vcfg = voz_cfg if isinstance(voz_cfg, dict) else get_alertas_voz_config(cfg)
    if not vcfg.get("habilitada_criticos", True):
        return []

    crits_ok = set(vcfg.get("criticidades_vigiladas") or [])
    manual_keys = set(vcfg.get("equipos_vigilados_keys") or [])
    estados_iot_ok = set(vcfg.get("estados_iot_voz") or [])
    catalogo = get_catalogo_equipos_criticidad(cfg=cfg, areas_filtro=areas_filtro)

    vigilados = {
        c["equipo_key"]: c
        for c in catalogo
        if (c["criticidad"] in crits_ok) or (c["equipo_key"] in manual_keys)
    }
    if not vigilados:
        return []

    hallazgos = {}  # equipo_key -> dict

    def _reg(eq_obj, nivel, fuente, motivo, hora="", baliza_id=""):
        ek = eq_obj["equipo_key"]
        sev_num = 2 if nivel == "ALARMA" else 1
        cur = hallazgos.get(ek)
        if cur is None:
            hallazgos[ek] = {
                "equipo_key": ek,
                "area": eq_obj["area"],
                "sala": eq_obj.get("sala", ""),
                "equipo": eq_obj["equipo"],
                "codigo_equipo": eq_obj.get("codigo_equipo", ""),
                "criticidad": eq_obj["criticidad"],
                "es_manual_prioritario": ek in manual_keys,
                "nivel": nivel,
                "sev_num": sev_num,
                "fuentes": [fuente],
                "detalles": [motivo],
                "motivo_principal": motivo,
                "hora": hora or datetime.now().strftime("%H:%M:%S"),
                "baliza_id": baliza_id,
            }
        else:
            if fuente not in cur["fuentes"]:
                cur["fuentes"].append(fuente)
            if motivo and motivo not in cur["detalles"]:
                cur["detalles"].append(motivo)
            if sev_num > cur["sev_num"]:
                cur["sev_num"] = sev_num
                cur["nivel"] = nivel
                cur["motivo_principal"] = motivo
            if baliza_id and not cur["baliza_id"]:
                cur["baliza_id"] = baliza_id

    # Fuente 1: Telemetría IoT en vivo (Balizas Rev. 2.1, EC-Air, EC-Hydro, EC-Dose, EC-Diff)
    if estados_iot_ok:
        balizas = get_balizas_config(solo_activas=True)
        ultimas_map = get_ultima_telemetria_por_balizas() if balizas else {}
        for b in balizas:
            ek_b = make_equipo_ficha_key(b.get("area", ""), b.get("equipo", ""), b.get("codigo_equipo", ""))
            eq_obj = vigilados.get(ek_b)
            if not eq_obj:
                continue
            bid_up = str(b.get("baliza_id") or "").strip().upper()
            raw_row = ultimas_map.get(bid_up)
            if not raw_row:
                continue

            modo_hw = normalizar_modo_hardware(
                b.get("modo_hardware"), baliza_id=b["baliza_id"], perfil_equipo=b.get("perfil_equipo", "")
            )
            es_demo = (int(b.get("es_demo") or 0) == 1)
            default_to = MODOS_HARDWARE_BALIZA.get(modo_hw, {}).get("offline_default_seg", 90)
            to_seg = max(int(umbral_offline_seg or 90), int(default_to))
            if not es_demo:
                conn_info = evaluar_conectividad_baliza(raw_row, umbral_offline_seg=to_seg)
                if not conn_info.get("en_linea", False):
                    continue

            item_ev = dict(raw_row)
            item_ev["baliza_id"] = b["baliza_id"]
            item_ev["perfil_equipo"] = b.get("perfil_equipo") or item_ev.get("perfil_equipo", "motor")
            est_ev, alertas_ev = evaluar_telemetria_rev21(
                item_ev, modulos=b.get("modulos"), modo_hardware=modo_hw, baliza_cfg=b
            )
            if est_ev in estados_iot_ok:
                al_limpias = [re.sub(r"^[🔴🟡🟢⚠️\s]+", "", str(a)).strip() for a in (alertas_ev or []) if str(a).strip()]
                motivo_iot = "; ".join(al_limpias[:2]) if al_limpias else f"Estado {est_ev} reportado por {b['baliza_id']}"
                _reg(
                    eq_obj,
                    nivel=est_ev,
                    fuente=f"IoT ({b['baliza_id']})",
                    motivo=motivo_iot,
                    hora=str(raw_row.get("timestamp") or ""),
                    baliza_id=b["baliza_id"],
                )

    # Fuente 2: Estado de máquina en Control de Máquinas ('Detenida por falla')
    if vcfg.get("incluir_maquina_detenida", True):
        for ek, eq_obj in vigilados.items():
            if eq_obj.get("estado_operativo") == "Detenida por falla":
                _reg(
                    eq_obj,
                    nivel="ALARMA",
                    fuente="Control de Máquinas",
                    motivo="Equipo marcado como Detenida por falla",
                )

    # Fuente 3: Alertas activas del Centro de Alarmas (Crítica / Alta)
    if vcfg.get("incluir_alertas_centro", True):
        try:
            conn_a, _ = get_connection()
            ca = conn_a.cursor()
            ca.execute("SELECT id, timestamp, tipo, severidad, titulo, detalle, referencia FROM alertas_automaticas WHERE estado = 'Activa' ORDER BY id DESC LIMIT 60")
            al_rows = ca.fetchall()
            conn_a.close()
        except Exception:
            al_rows = []
        for al_r in al_rows:
            sev_al = str(al_r[3] or "").strip()
            if sev_al not in ("Crítica", "Alta"):
                continue
            nivel_al = "ALARMA" if sev_al == "Crítica" else "ADVERTENCIA"
            if nivel_al not in estados_iot_ok and not (sev_al == "Crítica"):
                continue
            blob_al = f"{al_r[4] or ''} {al_r[5] or ''} {al_r[6] or ''}".lower()
            for ek, eq_obj in vigilados.items():
                cod_l = (eq_obj.get("codigo_equipo") or "").strip().lower()
                nom_l = (eq_obj.get("equipo") or "").strip().lower()
                if (cod_l and len(cod_l) >= 3 and cod_l in blob_al) or (nom_l and len(nom_l) >= 4 and nom_l in blob_al):
                    _reg(
                        eq_obj,
                        nivel=nivel_al,
                        fuente=f"Centro de Alarmas ({al_r[2]})",
                        motivo=str(al_r[4] or al_r[5] or "Alerta crítica activa").strip(),
                        hora=str(al_r[1] or "")[-8:],
                    )

    ord_c = {"A": 0, "B": 1, "C": 2}
    out = list(hallazgos.values())
    for x in out:
        x["firma_estado"] = f"{x['equipo_key']}|{x['nivel']}|{x['motivo_principal'][:60]}"
    out.sort(key=lambda x: (-x["sev_num"], ord_c.get(x["criticidad"], 1), x["area"], x["equipo"]))
    return out


# ==============================================================================
# NOTIFICACIONES PUSH MÓVILES POR DEPARTAMENTO (ntfy — SIN SESIÓN INICIADA)
# ==============================================================================

def slugify_ntfy_topic(texto):
    """Normaliza un nombre de canal/tema ntfy a caracteres seguros [a-z0-9_-] (máx. 64 chars)."""
    s = str(texto or "").strip().lower()
    if not s:
        return ""
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9_-]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-_")
    return s[:64]


def generar_prefijo_ntfy_seguro():
    """Genera un prefijo privado aleatorio difícil de adivinar para canales ntfy (ej. ec-planta-7a4f2c)."""
    import secrets
    return f"ec-planta-{secrets.token_hex(3)}"


def resolver_tema_ntfy_departamento(departamento, voz_cfg=None, cfg=None):
    """
    Resuelve el tema/canal ntfy exacto para un departamento:
      1) Si existe un tema personalizado en ntfy_temas_por_depto, usa ese.
      2) Si existe ntfy_prefijo_tema, construye '{prefijo}-{slug(departamento)}'.
      3) Si no hay ninguno configurado, retorna ''.
    """
    vcfg = voz_cfg if isinstance(voz_cfg, dict) else get_alertas_voz_config(cfg)
    dep_s = str(departamento or "").strip()
    if not dep_s:
        return ""
    temas_map = vcfg.get("ntfy_temas_por_depto") or {}
    for k, v in temas_map.items():
        if str(k).strip().lower() == dep_s.lower():
            t_custom = slugify_ntfy_topic(v)
            if t_custom:
                return t_custom
    pref = slugify_ntfy_topic(vcfg.get("ntfy_prefijo_tema") or "")
    dep_slug = slugify_ntfy_topic(dep_s)
    if pref and dep_slug:
        return f"{pref}-{dep_slug}"[:64]
    return ""


def _ntfy_prioridad_int(prioridad):
    """Convierte prioridad de ticket o nivel de alarma al entero 1..5 oficial de ntfy."""
    if isinstance(prioridad, int):
        return max(1, min(5, prioridad))
    p = str(prioridad or "").strip().lower()
    mapa = {
        "max": 5, "urgent": 5, "critica": 5, "crítica": 5, "alarma": 5,
        "high": 4, "alta": 4, "advertencia": 4,
        "default": 3, "media": 3, "normal": 3,
        "low": 2, "baja": 2,
        "min": 1,
    }
    return mapa.get(p, 3)


def enviar_notificacion_ntfy(
    tema,
    titulo,
    mensaje,
    prioridad="default",
    tags=None,
    click_url="",
    servidor="https://ntfy.sh",
    token="",
    timeout=6,
):
    """
    Envía una notificación Push instantánea a un tema/canal ntfy usando su API JSON UTF-8
    (soporta tildes, eñes y emojis sin problemas de codificación HTTP).
    Funciona en segundo plano incluso si el técnico no tiene sesión iniciada en el portal.
    """
    import urllib.request
    import urllib.error

    topic_clean = slugify_ntfy_topic(tema)
    if not topic_clean:
        return False, "El nombre del tema/canal ntfy está vacío o no es válido."

    srv = (str(servidor or "https://ntfy.sh").strip().rstrip("/") or "https://ntfy.sh")
    if not srv.startswith(("http://", "https://")):
        srv = "https://" + srv

    payload = {
        "topic": topic_clean,
        "title": str(titulo or "Alerta Portal de Mantenimiento")[:180],
        "message": str(mensaje or "")[:1800],
        "priority": _ntfy_prioridad_int(prioridad),
    }
    if tags:
        payload["tags"] = [str(t).strip() for t in tags if str(t).strip()][:8]
    if click_url and str(click_url).strip().startswith(("http://", "https://")):
        payload["click"] = str(click_url).strip()

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": "EnergyControl-PortalMantenimiento/2.1",
    }
    tok = str(token or "").strip()
    if tok:
        headers["Authorization"] = f"Bearer {tok}"

    try:
        req = urllib.request.Request(srv, data=body, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            code = getattr(resp, "status", 200)
            if 200 <= int(code) < 300:
                return True, f"Push enviado al canal '{topic_clean}'."
            return False, f"ntfy respondió código HTTP {code}."
    except urllib.error.HTTPError as e:
        return False, f"Error HTTP {e.code} de ntfy ({e.reason})."
    except Exception as e:
        return False, f"Error de conexión con ntfy: {e}"


def _despachar_lote_ntfy(envios, servidor, token, async_send=True):
    """Ejecuta una lista de envíos ntfy de forma asíncrona (no bloquea la UI) o síncrona."""
    if not envios:
        return {"enviados": 0, "errores": []}

    def _run():
        ok_cnt = 0
        errs = []
        for ev in envios:
            ok, msg = enviar_notificacion_ntfy(
                tema=ev["tema"],
                titulo=ev["titulo"],
                mensaje=ev["mensaje"],
                prioridad=ev.get("prioridad", 3),
                tags=ev.get("tags"),
                click_url=ev.get("click_url", ""),
                servidor=servidor,
                token=token,
            )
            if ok:
                ok_cnt += 1
            else:
                errs.append(f"{ev['tema']}: {msg}")
        return {"enviados": ok_cnt, "errores": errs}

    if async_send:
        import threading
        th = threading.Thread(target=_run, daemon=True)
        th.start()
        return {"enviados": len(envios), "errores": [], "asincrono": True}
    return _run()


def notificar_ntfy_nuevo_ticket(ticket_data, cfg=None, voz_cfg=None, async_send=True):
    """
    Envía notificación Push vía ntfy a todos los departamentos habilitados para Tickets
    inmediatamente al registrarse una solicitud (sin necesidad de que tengan sesión iniciada).
    """
    if cfg is None:
        cfg = get_config()
    vcfg = voz_cfg if isinstance(voz_cfg, dict) else get_alertas_voz_config(cfg)
    if not vcfg.get("ntfy_habilitado", False) or not vcfg.get("ntfy_enviar_tickets", True):
        return {"enviados": 0, "errores": []}
    if not vcfg.get("habilitada_tickets", True):
        return {"enviados": 0, "errores": []}

    prio = (ticket_data.get("prioridad") or "Media").strip()
    prios_ok = set(vcfg.get("prioridades_tickets") or PRIORIDADES_TICKET)
    if prio not in prios_ok:
        return {"enviados": 0, "errores": []}

    codigo = str(ticket_data.get("codigo") or "TKT")
    equipo = str(ticket_data.get("equipo") or ticket_data.get("sala") or "Equipo de Planta")
    area = str(ticket_data.get("area") or "Planta")
    sala = str(ticket_data.get("sala") or "")
    tec = str(ticket_data.get("tecnico_asignado") or ticket_data.get("tecnicoAsignado") or "").strip()
    desc = str(ticket_data.get("descripcion") or "").strip()[:180]
    es_iot = str(ticket_data.get("codigoEmpleado") or ticket_data.get("codigo_empleado") or "").upper() in ("AUTO-IOT", "IOT-REV21")

    tags = ["rotating_light", "wrench"] if (prio == "Crítica" or es_iot) else ["wrench", "clipboard"]
    tec_txt = f" Asignado a {tec}." if tec else ""
    sala_txt = f" ({sala})" if sala else ""
    titulo = f"{'AUTO-OT IoT' if es_iot else 'Nuevo Ticket'} {codigo} ({prio})"

    envios = []
    temas_vistos = set()
    for dep in (vcfg.get("departamentos_tickets") or []):
        tema = resolver_tema_ntfy_departamento(dep, voz_cfg=vcfg)
        if not tema or tema in temas_vistos:
            continue
        temas_vistos.add(tema)
        mensaje = (
            f"Atención {dep}. Se generó ticket {codigo}, prioridad {prio}, "
            f"para {equipo} en {area}{sala_txt}.{tec_txt}"
            + (f" Detalle: {desc}" if desc else "")
        )
        envios.append({
            "tema": tema,
            "titulo": titulo,
            "mensaje": mensaje,
            "prioridad": prio,
            "tags": tags,
            "click_url": vcfg.get("ntfy_url_portal", ""),
        })

    return _despachar_lote_ntfy(
        envios,
        servidor=vcfg.get("ntfy_servidor", "https://ntfy.sh"),
        token=vcfg.get("ntfy_token", ""),
        async_send=async_send,
    )


def _get_ntfy_criticos_state():
    """Lee el mapa persistente {equipo_key: {'nivel': str, 'ts': float}} desde la tabla config."""
    conn, _ = get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT value FROM config WHERE key = 'ntfy_criticos_state'")
        row = c.fetchone()
        if row and row[0]:
            data = json.loads(row[0])
            return data if isinstance(data, dict) else {}
    except Exception:
        pass
    finally:
        conn.close()
    return {}


def _save_ntfy_criticos_state(state_dict):
    """Guarda el mapa de cooldown anti-fatiga de Push ntfy para equipos críticos sin limpiar caché global."""
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    val_j = json.dumps(state_dict or {}, ensure_ascii=False)
    try:
        c.execute(f"""
            INSERT INTO config (key, value) VALUES ('ntfy_criticos_state', {ph})
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (val_j,))
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
    finally:
        conn.close()


def notificar_ntfy_equipos_criticos(alertas_crit=None, cfg=None, voz_cfg=None, async_send=True):
    """
    Evalúa equipos importantes/críticos en ALARMA o ADVERTENCIA y despacha notificaciones Push vía ntfy
    a los departamentos habilitados respetando el cooldown persistente en BD (ISA-18.2) para evitar
    duplicados incluso cuando varios usuarios o procesos escanean en paralelo.
    """
    if cfg is None:
        cfg = get_config()
    vcfg = voz_cfg if isinstance(voz_cfg, dict) else get_alertas_voz_config(cfg)
    if not vcfg.get("ntfy_habilitado", False) or not vcfg.get("ntfy_enviar_criticos", True):
        return {"enviados": 0, "omitidos": 0, "errores": []}
    if not vcfg.get("habilitada_criticos", True):
        return {"enviados": 0, "omitidos": 0, "errores": []}

    lista = alertas_crit if alertas_crit is not None else escanear_equipos_criticos_en_alerta(cfg=cfg, voz_cfg=vcfg)
    state = _get_ntfy_criticos_state()
    ahora = datetime.now().timestamp()
    cooldown_sec = max(60, int(vcfg.get("cooldown_min", 15)) * 60)

    # Limpiar equipos que ya volvieron a operación normal
    activas_keys = {a["equipo_key"] for a in lista}
    hubo_cambio_estado = False
    for k_old in list(state.keys()):
        if k_old not in activas_keys:
            state.pop(k_old, None)
            hubo_cambio_estado = True

    para_enviar = []
    for al in lista:
        ek = al["equipo_key"]
        prev = state.get(ek)
        es_nueva = prev is None
        es_escalada = (prev is not None and prev.get("nivel") != "ALARMA" and al["nivel"] == "ALARMA")
        paso_cd = (prev is None) or ((ahora - float(prev.get("ts") or 0.0)) >= cooldown_sec)
        if es_nueva or es_escalada or paso_cd:
            para_enviar.append(al)

    if not para_enviar:
        if hubo_cambio_estado:
            _save_ntfy_criticos_state(state)
        return {"enviados": 0, "omitidos": len(lista), "errores": []}

    # Persistir timestamp ANTES de enviar para impedir envíos duplicados concurrentes
    for al in para_enviar:
        state[al["equipo_key"]] = {"nivel": al["nivel"], "ts": ahora}
    _save_ntfy_criticos_state(state)

    hay_alarma = any(a.get("nivel") == "ALARMA" for a in para_enviar)
    top = para_enviar[0]
    crit_txt = {"A": "Criticidad A (Crítico)", "B": "Criticidad B (Importante)", "C": "Criticidad C (Prioritario)"}.get(
        top.get("criticidad", "B"), "Equipo vigilado"
    )
    prio_ntfy = 5 if hay_alarma else 4
    tags = ["rotating_light", "warning"] if hay_alarma else ["warning"]

    if len(para_enviar) == 1:
        enc = "ALARMA EQUIPO CRÍTICO" if top["nivel"] == "ALARMA" else "ADVERTENCIA EQUIPO VIGILADO"
        titulo = f"{enc}: {top['equipo']}"
        cuerpo_base = (
            f"{enc}, {crit_txt}. {top['equipo']} en {top['area']} reporta: "
            f"{str(top.get('motivo_principal') or 'condición fuera de rango')[:160]}."
        )
    else:
        n_al = sum(1 for a in para_enviar if a.get("nivel") == "ALARMA")
        n_ad = len(para_enviar) - n_al
        titulo = f"{'ALARMAS' if hay_alarma else 'ADVERTENCIAS'} EN {len(para_enviar)} EQUIPOS VIGILADOS"
        cuerpo_base = (
            f"{len(para_enviar)} equipos en alerta ({n_al} alarma, {n_ad} advertencia). "
            f"Principal: {top['equipo']} ({crit_txt}) en {top['area']} — "
            f"{str(top.get('motivo_principal') or '')[:120]}."
        )

    envios = []
    temas_vistos = set()
    for dep in (vcfg.get("departamentos_criticos") or []):
        tema = resolver_tema_ntfy_departamento(dep, voz_cfg=vcfg)
        if not tema or tema in temas_vistos:
            continue
        temas_vistos.add(tema)
        envios.append({
            "tema": tema,
            "titulo": titulo,
            "mensaje": f"Atención {dep}. {cuerpo_base}",
            "prioridad": prio_ntfy,
            "tags": tags,
            "click_url": vcfg.get("ntfy_url_portal", ""),
        })

    res = _despachar_lote_ntfy(
        envios,
        servidor=vcfg.get("ntfy_servidor", "https://ntfy.sh"),
        token=vcfg.get("ntfy_token", ""),
        async_send=async_send,
    )
    res["omitidos"] = max(0, len(lista) - len(para_enviar))
    return res

# ==============================================================================
# CONTROL DE ASISTENCIA DE TÉCNICOS (RFID USB + PIN), ESTACIÓN DE TALLER,
# RÉGIMEN OPERATIVO DE TURNOS Y REGISTRO ÚNICO DE HORAS EXTRAS
# ==============================================================================

TIPOS_HORAS_EXTRAS = [
    "Post-turno L–V",
    "Fin de semana",
    "Feriado",
]

DEFAULT_FICHAJE_CFG = {
    "habilitado": True,
    "usuarios_autorizados": ["admin", "Mantenimiento"],
    "requerir_modo_taller": False,
    "max_horas_sin_salida": 12.0,
    "antirebote_seg": 30,
    "confirmacion_explicita": True,
}

DEFAULT_REGIMEN_OPERATIVO = {
    "global": {"horas_dia": 8.0, "dias_semana": 5},
    "por_area": {
        "Servicios Industriales": {"horas_dia": 24.0, "dias_semana": 7},
    },
    "feriados": [],
}


def _ensure_asistencia_extras_tables(c, db_type):
    pk_auto = "SERIAL PRIMARY KEY" if db_type == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS asistencia_tecnicos (
            id {pk_auto},
            tecnico_id INTEGER NOT NULL,
            tecnico_nombre TEXT NOT NULL,
            fecha TEXT NOT NULL,
            hora_entrada TEXT NOT NULL,
            hora_salida TEXT DEFAULT '',
            horas_trabajadas REAL DEFAULT 0.0,
            estado TEXT DEFAULT 'En turno',
            metodo_entrada TEXT DEFAULT 'RFID',
            metodo_salida TEXT DEFAULT '',
            estacion TEXT DEFAULT '',
            nota TEXT DEFAULT '',
            creado_en TEXT NOT NULL,
            actualizado_en TEXT NOT NULL
        )
    """)
    c.execute(f"""
        CREATE TABLE IF NOT EXISTS horas_extras_registro (
            id {pk_auto},
            fecha TEXT NOT NULL,
            anio TEXT NOT NULL,
            mes TEXT NOT NULL,
            tipo_extra TEXT NOT NULL DEFAULT 'Post-turno L–V',
            departamento_solicitante TEXT DEFAULT 'Producción',
            area TEXT NOT NULL,
            sala TEXT DEFAULT '',
            equipos_json TEXT DEFAULT '[]',
            hora_inicio TEXT DEFAULT '',
            hora_fin TEXT DEFAULT '',
            horas_extra REAL NOT NULL DEFAULT 0.0,
            tecnicos_json TEXT DEFAULT '[]',
            motivo TEXT DEFAULT '',
            registrado_por TEXT DEFAULT '',
            fecha_registro TEXT NOT NULL,
            departamentos_json TEXT DEFAULT '[]',
            areas_json TEXT DEFAULT '[]',
            salas_json TEXT DEFAULT '[]'
        )
    """)
    try:
        if db_type == "postgres":
            c.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'horas_extras_registro'")
            ex_hx = {r[0].lower() for r in c.fetchall()}
        else:
            c.execute("PRAGMA table_info(horas_extras_registro)")
            ex_hx = {r[1].lower() for r in c.fetchall()}
        for col_n, col_t, col_d in [
            ("departamentos_json", "TEXT", "'[]'"),
            ("areas_json", "TEXT", "'[]'"),
            ("salas_json", "TEXT", "'[]'"),
        ]:
            if col_n not in ex_hx:
                c.execute(f"ALTER TABLE horas_extras_registro ADD COLUMN {col_n} {col_t} DEFAULT {col_d}")
    except Exception:
        pass


def get_fichaje_config(cfg=None):
    """Retorna configuración normalizada de la estación de fichaje RFID/PIN."""
    if cfg is None:
        cfg = get_config()
    raw = cfg.get("fichaje_cfg") if isinstance(cfg.get("fichaje_cfg"), dict) else {}
    u_auth = raw.get("usuarios_autorizados")
    if not isinstance(u_auth, list):
        u_auth = list(DEFAULT_FICHAJE_CFG["usuarios_autorizados"])
    u_clean = []
    seen = set()
    for u in u_auth:
        us = str(u or "").strip()
        if us and us.lower() not in seen:
            seen.add(us.lower())
            u_clean.append(us)
    try:
        max_h = max(4.0, min(24.0, float(raw.get("max_horas_sin_salida", 12.0))))
    except Exception:
        max_h = 12.0
    try:
        deb_s = max(5, min(300, int(raw.get("antirebote_seg", 30))))
    except Exception:
        deb_s = 30
    return {
        "habilitado": bool(raw.get("habilitado", True)),
        "usuarios_autorizados": u_clean,
        "requerir_modo_taller": bool(raw.get("requerir_modo_taller", False)),
        "max_horas_sin_salida": round(max_h, 1),
        "antirebote_seg": deb_s,
        "confirmacion_explicita": bool(raw.get("confirmacion_explicita", True)),
    }


def save_fichaje_config(fichaje_dict):
    cfg = get_config()
    norm = get_fichaje_config({"fichaje_cfg": fichaje_dict})
    cfg["fichaje_cfg"] = norm
    save_config(cfg)
    return True, "Configuración de Estación de Fichaje (RFID + PIN) guardada correctamente."


def _norm_identidad_fichaje(txt):
    """Normaliza un nombre de usuario o sesión para comparaciones sin tildes, mayúsculas ni separadores."""
    import unicodedata as _ud_fch
    raw = str(txt or "").strip().lstrip("@")
    if not raw:
        return "", ""
    sin_tildes = "".join(
        ch for ch in _ud_fch.normalize("NFD", raw.lower())
        if _ud_fch.category(ch) != "Mn"
    )
    esp_norm = " ".join(sin_tildes.split())
    compact = re.sub(r"[^a-z0-9]", "", esp_norm)
    return esp_norm, compact


def _norm_uid_rfid(codigo_rfid):
    """Normaliza UID RFID manteniendo una variante exacta y otra sin separadores ni ceros iniciales."""
    exact = re.sub(r"[^A-Za-z0-9:_-]", "", str(codigo_rfid or "").strip()).upper()
    compact = re.sub(r"[^A-Z0-9]", "", exact)
    sin_ceros = compact.lstrip("0") or compact
    return exact, compact, sin_ceros


def evaluar_autorizacion_fichaje(user, cfg=None, modo_taller_on=False):
    """
    Evalúa en detalle si la sesión actual está autorizada como estación de fichaje RFID/PIN.
    - Si el Administrador Principal (@admin / superadmin) fue añadido explícitamente a
      `usuarios_autorizados`, queda autorizado aunque el menú lateral esté visible
      (sin bloquearse por `requerir_modo_taller`).
    - Retorna: {'autorizado': bool, 'motivo': str, 'cuenta_en_lista': bool, 'falta_modo_taller': bool}
    """
    if cfg is None:
        cfg = get_config()
    fcfg = get_fichaje_config(cfg)
    if not fcfg["habilitado"]:
        return {
            "autorizado": False,
            "motivo": "deshabilitado",
            "cuenta_en_lista": False,
            "falta_modo_taller": False,
        }
    if not isinstance(user, dict):
        return {
            "autorizado": False,
            "motivo": "sin_usuario",
            "cuenta_en_lista": False,
            "falta_modo_taller": False,
        }

    cands_norm = set()
    cands_compact = set()
    for campo in ("username", "usuario", "name", "nombre"):
        n_v, c_v = _norm_identidad_fichaje(user.get(campo))
        if n_v:
            cands_norm.add(n_v)
        if c_v:
            cands_compact.add(c_v)
    if not cands_norm:
        return {
            "autorizado": False,
            "motivo": "sin_usuario",
            "cuenta_en_lista": False,
            "falta_modo_taller": False,
        }

    permitidos_norm = set()
    permitidos_compact = set()
    for u in (fcfg.get("usuarios_autorizados") or []):
        n_p, c_p = _norm_identidad_fichaje(u)
        if n_p:
            permitidos_norm.add(n_p)
        if c_p:
            permitidos_compact.add(c_p)

    # También autorizar cuentas marcadas con regla de Modo Pantalla Taller (Preset Taller 1-Clic)
    try:
        ses_cfg = get_sesion_config(cfg)
        for k_ex, v_ex in (ses_cfg.get("excepciones_usuario") or {}).items():
            if isinstance(v_ex, dict) and v_ex.get("modo_taller_auto"):
                for ref_ex in (k_ex, v_ex.get("username")):
                    n_e, c_e = _norm_identidad_fichaje(ref_ex)
                    if n_e:
                        permitidos_norm.add(n_e)
                    if c_e:
                        permitidos_compact.add(c_e)
    except Exception:
        pass

    cuenta_en_lista = bool((cands_norm & permitidos_norm) or (cands_compact & permitidos_compact))
    if not cuenta_en_lista:
        return {
            "autorizado": False,
            "motivo": "no_en_lista",
            "cuenta_en_lista": False,
            "falta_modo_taller": False,
        }

    es_superadmin_u = (
        str(user.get("username") or "").strip().lower() == "admin"
        or str(user.get("role") or "").strip().lower() == "superadmin"
    )
    if fcfg["requerir_modo_taller"] and not modo_taller_on and not es_superadmin_u:
        return {
            "autorizado": False,
            "motivo": "requiere_modo_taller",
            "cuenta_en_lista": True,
            "falta_modo_taller": True,
        }

    return {
        "autorizado": True,
        "motivo": "ok",
        "cuenta_en_lista": True,
        "falta_modo_taller": False,
    }


def sesion_autorizada_fichaje(user, cfg=None, modo_taller_on=False):
    """
    Determina si la sesión actualmente abierta está autorizada como estación de fichaje
    (evitando fichajes remotos desde casa o dispositivos no autorizados).
    Soporta coincidencia flexible por username o nombre visible (sin tildes/espacios/mayúsculas),
    autoriza automáticamente cuentas con Modo Pantalla Taller en Sesiones/Taller, y permite
    fichaje al Administrador Principal cuando figura en la lista de cuentas autorizadas
    sin exigir que oculte el menú lateral.
    """
    return bool(evaluar_autorizacion_fichaje(user, cfg=cfg, modo_taller_on=modo_taller_on)["autorizado"])


def buscar_tecnico_por_rfid(codigo_rfid):
    """Busca un técnico activo por el UID de su tarjeta/llavero RFID (tolerando separadores y ceros iniciales)."""
    exact, compact, sin_ceros = _norm_uid_rfid(codigo_rfid)
    if not exact:
        return None
    tecnicos = get_tecnicos_planta(solo_activos=True)
    # 1. Coincidencia exacta
    for t in tecnicos:
        t_ex, _, _ = _norm_uid_rfid(t.get("codigo_rfid"))
        if t_ex and t_ex == exact:
            return t
    # 2. Coincidencia sin separadores (: - _) o sin ceros a la izquierda
    for t in tecnicos:
        _, t_cp, t_sz = _norm_uid_rfid(t.get("codigo_rfid"))
        if t_cp and (t_cp == compact or (t_sz and t_sz == sin_ceros)):
            return t
    return None


def _calcular_horas_entre_hhmm(h_ini, h_fin):
    h1 = _hora_str_a_float(h_ini, None)
    h2 = _hora_str_a_float(h_fin, None)
    if h1 is None or h2 is None:
        return 0.0
    diff = h2 - h1
    if diff < 0:
        diff += 24.0
    return round(max(0.0, diff), 2)


def revisar_olvidos_salida_asistencia(max_horas=None):
    """
    Regla anti-errores por olvido de salida:
    Si un marcaje 'En turno' pertenece a un día anterior o supera `max_horas_sin_salida`,
    lo cambia automáticamente a 'Salida sin registrar' (horas=0.0 hasta corrección manual)
    y registra una alerta para el Administrador Interno.
    """
    fcfg = get_fichaje_config()
    lim_h = float(max_horas if max_horas is not None else fcfg["max_horas_sin_salida"])
    now = datetime.now()
    hoy_iso = now.strftime("%Y-%m-%d")

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    try:
        _ensure_asistencia_extras_tables(c, db_type)
        c.execute(
            "SELECT id, tecnico_id, tecnico_nombre, fecha, hora_entrada, creado_en FROM asistencia_tecnicos WHERE estado = 'En turno'"
        )
        abiertos = c.fetchall()
    except Exception:
        conn.close()
        return 0

    marcados = []
    for aid, tid, tnom, f_reg, h_ent, creado_en in abiertos:
        excedido = False
        motivo_txt = ""
        if str(f_reg)[:10] < hoy_iso:
            excedido = True
            motivo_txt = f"Turno del {f_reg} sin salida registrada al cambiar de día."
        else:
            try:
                dt_ini = datetime.strptime(f"{str(f_reg)[:10]} {str(h_ent)[:5]}", "%Y-%m-%d %H:%M")
                trans_h = (now - dt_ini).total_seconds() / 3600.0
                if trans_h >= lim_h:
                    excedido = True
                    motivo_txt = f"Superó {lim_h:g} h sin registrar salida (entrada {h_ent})."
            except Exception:
                pass
        if excedido:
            now_s = now.strftime("%Y-%m-%d %H:%M:%S")
            c.execute(
                f"UPDATE asistencia_tecnicos SET estado = 'Salida sin registrar', horas_trabajadas = 0.0, nota = {ph}, actualizado_en = {ph} WHERE id = {ph}",
                (motivo_txt, now_s, int(aid))
            )
            marcados.append((aid, tnom, f_reg, h_ent, motivo_txt))

    if marcados:
        conn.commit()
    conn.close()

    for aid, tnom, f_reg, h_ent, motivo_txt in marcados:
        try:
            registrar_alerta_automatica(
                tipo="Asistencia",
                severidad="Media",
                titulo=f"⚠️ Salida sin registrar: {tnom} ({f_reg})",
                detalle=f"{motivo_txt} Cierra la hora real en Control de Personal → Asistencia.",
                referencia=f"ASIST-{aid}",
            )
        except Exception:
            pass
    return len(marcados)


def get_estado_fichaje_actual_tecnico(tecnico_id, fecha_iso=None):
    """Retorna el turno abierto del técnico (si existe) y su último marcaje del día."""
    f_hoy = str(fecha_iso or date.today().strftime("%Y-%m-%d"))[:10]
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    try:
        _ensure_asistencia_extras_tables(c, db_type)
        c.execute(
            f"SELECT id, tecnico_id, tecnico_nombre, fecha, hora_entrada, hora_salida, horas_trabajadas, estado, metodo_entrada, metodo_salida, estacion, nota, creado_en, actualizado_en "
            f"FROM asistencia_tecnicos WHERE tecnico_id = {ph} AND estado = 'En turno' ORDER BY id DESC LIMIT 1",
            (int(tecnico_id),)
        )
        r_ab = c.fetchone()
        c.execute(
            f"SELECT id, tecnico_id, tecnico_nombre, fecha, hora_entrada, hora_salida, horas_trabajadas, estado, metodo_entrada, metodo_salida, estacion, nota, creado_en, actualizado_en "
            f"FROM asistencia_tecnicos WHERE tecnico_id = {ph} AND fecha = {ph} ORDER BY id DESC LIMIT 1",
            (int(tecnico_id), f_hoy)
        )
        r_ult = c.fetchone()
    finally:
        conn.close()

    cols = ["id", "tecnico_id", "tecnico_nombre", "fecha", "hora_entrada", "hora_salida", "horas_trabajadas", "estado", "metodo_entrada", "metodo_salida", "estacion", "nota", "creado_en", "actualizado_en"]
    return {
        "turno_abierto": dict(zip(cols, r_ab)) if r_ab else None,
        "ultimo_hoy": dict(zip(cols, r_ult)) if r_ult else None,
    }


def registrar_fichaje_tecnico(tecnico_id, accion, metodo="RFID", estacion="", nota="", forzar=False):
    """
    Registra Entrada o Salida de un técnico en asistencia_tecnicos.
    Incluye:
      - Revisión previa de olvidos de salida.
      - Protección anti-rebote (antirebote_seg) para evitar dobles pasadas accidentales de RFID.
      - Cálculo automático de horas trabajadas al cerrar salida.
    """
    revisar_olvidos_salida_asistencia()
    fcfg = get_fichaje_config()
    deb_seg = int(fcfg.get("antirebote_seg", 30))

    tecs = get_tecnicos_planta(solo_activos=False)
    t_obj = next((t for t in tecs if int(t["id"]) == int(tecnico_id)), None)
    if not t_obj:
        return False, "Técnico no encontrado.", None

    acc = str(accion or "").strip().lower()
    if acc not in ("entrada", "salida"):
        return False, "Acción inválida (usa 'entrada' o 'salida').", None

    now = datetime.now()
    f_hoy = now.strftime("%Y-%m-%d")
    hhmm = now.strftime("%H:%M")
    now_iso = now.strftime("%Y-%m-%d %H:%M:%S")

    est_act = get_estado_fichaje_actual_tecnico(tecnico_id, fecha_iso=f_hoy)
    abierto = est_act["turno_abierto"]
    ult = est_act["ultimo_hoy"]

    # Protección anti-rebote ante doble lectura en menos de deb_seg segundos
    if not forzar and ult and ult.get("actualizado_en"):
        try:
            dt_ult = datetime.strptime(str(ult["actualizado_en"])[:19], "%Y-%m-%d %H:%M:%S")
            diff_s = (now - dt_ult).total_seconds()
            if 0 <= diff_s < deb_seg:
                return (
                    False,
                    f"Marcaje repetido ignorado ({t_obj['nombre']} ya fichó hace {int(diff_s)} s). Espera {max(1, int(deb_seg - diff_s))} s si deseas realizar otra acción.",
                    {"duplicado": True, "segundos": int(diff_s)},
                )
        except Exception:
            pass

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)

    if acc == "entrada":
        if abierto:
            conn.close()
            return (
                False,
                f"{t_obj['nombre']} ya tiene una entrada abierta hoy desde las {abierto['hora_entrada']}. Si vas a salir, selecciona Salida.",
                {"ya_en_turno": True, "registro": abierto},
            )
        c.execute(f"""
            INSERT INTO asistencia_tecnicos (
                tecnico_id, tecnico_nombre, fecha, hora_entrada, hora_salida,
                horas_trabajadas, estado, metodo_entrada, metodo_salida, estacion, nota, creado_en, actualizado_en
            ) VALUES ({', '.join([ph]*13)})
        """, (
            int(t_obj["id"]), t_obj["nombre"], f_hoy, hhmm, "",
            0.0, "En turno", str(metodo or "RFID"), "", str(estacion or "").strip(),
            str(nota or "").strip(), now_iso, now_iso
        ))
        conn.commit()
        conn.close()
        return True, f"Entrada registrada para {t_obj['nombre']} a las {hhmm} ({metodo}).", {"accion": "entrada", "hora": hhmm, "tecnico": t_obj["nombre"]}

    # acc == "salida"
    if not abierto:
        conn.close()
        return (
            False,
            f"{t_obj['nombre']} no tiene una entrada abierta para cerrar. Si estás iniciando turno, selecciona Entrada.",
            {"sin_entrada": True},
        )
    hrs_calc = _calcular_horas_entre_hhmm(abierto["hora_entrada"], hhmm)
    nota_f = str(nota or "").strip() or abierto.get("nota", "")
    c.execute(f"""
        UPDATE asistencia_tecnicos
        SET hora_salida = {ph}, horas_trabajadas = {ph}, estado = 'Completado',
            metodo_salida = {ph}, nota = {ph}, actualizado_en = {ph}
        WHERE id = {ph}
    """, (hhmm, hrs_calc, str(metodo or "RFID"), nota_f, now_iso, int(abierto["id"])))
    conn.commit()
    conn.close()
    return (
        True,
        f"Salida registrada para {t_obj['nombre']} a las {hhmm} — Jornada acumulada: {hrs_calc:.2f} h ({metodo}).",
        {"accion": "salida", "hora": hhmm, "horas": hrs_calc, "tecnico": t_obj["nombre"]},
    )


def corregir_salida_asistencia(asistencia_id, hora_salida_str, corregido_por="", nota=""):
    """Permite al Administrador Interno cerrar un turno olvidado ('Salida sin registrar') con la hora real."""
    h_out = _hora_str_a_float(hora_salida_str, None)
    if h_out is None:
        return False, "Hora de salida inválida (usa formato HH:MM, ej. 17:00)."
    hhmm_out = _float_a_hora_str(h_out)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)
    c.execute(f"SELECT id, tecnico_nombre, fecha, hora_entrada FROM asistencia_tecnicos WHERE id = {ph}", (int(asistencia_id),))
    row = c.fetchone()
    if not row:
        conn.close()
        return False, "Registro de asistencia no encontrado."

    hrs_real = _calcular_horas_entre_hhmm(row[3], hhmm_out)
    nota_c = (str(nota or "").strip() or "Salida regularizada") + (f" [por {corregido_por}]" if corregido_por else "")
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute(f"""
        UPDATE asistencia_tecnicos
        SET hora_salida = {ph}, horas_trabajadas = {ph}, estado = 'Corregido',
            metodo_salida = 'Admin', nota = {ph}, actualizado_en = {ph}
        WHERE id = {ph}
    """, (hhmm_out, hrs_real, nota_c, now_iso, int(asistencia_id)))
    # Cerrar alerta asociada si existe
    c.execute(
        f"UPDATE alertas_automaticas SET estado = 'Atendida' WHERE referencia = {ph} AND estado = 'Activa'",
        (f"ASIST-{int(asistencia_id)}",)
    )
    conn.commit()
    conn.close()
    return True, f"Jornada de {row[1]} ({row[2]}) cerrada a las {hhmm_out} ({hrs_real:.2f} h)."


def get_asistencia_tecnicos(fecha_desde=None, fecha_hasta=None, tecnico_id=None, estado=None, limite=500):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)
    conds, params = [], []
    if fecha_desde:
        conds.append(f"fecha >= {ph}"); params.append(str(fecha_desde)[:10])
    if fecha_hasta:
        conds.append(f"fecha <= {ph}"); params.append(str(fecha_hasta)[:10])
    if tecnico_id is not None:
        conds.append(f"tecnico_id = {ph}"); params.append(int(tecnico_id))
    if estado and estado != "Todos":
        conds.append(f"estado = {ph}"); params.append(estado)
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    c.execute(
        f"SELECT id, tecnico_id, tecnico_nombre, fecha, hora_entrada, hora_salida, horas_trabajadas, estado, metodo_entrada, metodo_salida, estacion, nota, creado_en, actualizado_en "
        f"FROM asistencia_tecnicos {where} ORDER BY fecha DESC, id DESC LIMIT {ph}",
        tuple(params + [int(limite)])
    )
    cols = ["id", "tecnico_id", "tecnico_nombre", "fecha", "hora_entrada", "hora_salida", "horas_trabajadas", "estado", "metodo_entrada", "metodo_salida", "estacion", "nota", "creado_en", "actualizado_en"]
    rows = [dict(zip(cols, r)) for r in c.fetchall()]
    conn.close()
    return rows


def get_resumen_asistencia_dia(fecha_iso=None):
    """
    Cruza los técnicos activos con sus fichajes del día y sus ausencias programadas
    para detectar en tiempo real quién está En Planta, Completado, Salida sin registrar,
    Ausencia Justificada o Sin Marcaje / Ausente.
    """
    revisar_olvidos_salida_asistencia()
    f_iso = str(fecha_iso or date.today().strftime("%Y-%m-%d"))[:10]
    tecs = get_tecnicos_planta(solo_activos=True)
    regs_dia = get_asistencia_tecnicos(fecha_desde=f_iso, fecha_hasta=f_iso, limite=500)
    por_tid = {}
    for r in regs_dia:
        por_tid.setdefault(int(r["tecnico_id"]), []).append(r)

    try:
        es_fds = datetime.strptime(f_iso, "%Y-%m-%d").weekday() >= 5
    except Exception:
        es_fds = False

    resumen = []
    for t in tecs:
        tid = int(t["id"])
        regs_t = por_tid.get(tid, [])
        aus_prog = _tecnico_esta_ausente(t, f_iso)
        en_turno = next((r for r in regs_t if r["estado"] == "En turno"), None)
        olvido = next((r for r in regs_t if r["estado"] == "Salida sin registrar"), None)
        hrs_dia = round(sum(float(r.get("horas_trabajadas") or 0.0) for r in regs_t), 2)

        if en_turno:
            est_c = "En planta"
            badge = f"🟢 En planta (desde {en_turno['hora_entrada']})"
            h_ent, h_sal = en_turno["hora_entrada"], "En curso"
            met = en_turno.get("metodo_entrada", "RFID")
        elif olvido:
            est_c = "Salida sin registrar"
            badge = f"⚠️ Salida sin registrar (ent. {olvido['hora_entrada']})"
            h_ent, h_sal = olvido["hora_entrada"], "Pendiente"
            met = olvido.get("metodo_entrada", "RFID")
        elif regs_t:
            ult = regs_t[0]
            est_c = "Completado"
            badge = f"✅ Turno completado ({hrs_dia:.2f} h)"
            h_ent, h_sal = ult["hora_entrada"], ult["hora_salida"] or "-"
            met = f"{ult.get('metodo_entrada', '')}/{ult.get('metodo_salida', '')}".strip("/")
        elif aus_prog:
            est_c = "Ausencia justificada"
            badge = "🏖️ Ausencia / Vacaciones"
            h_ent, h_sal, met = "-", "-", "-"
        elif es_fds:
            est_c = "Fin de semana"
            badge = "⚪ Fin de semana"
            h_ent, h_sal, met = "-", "-", "-"
        else:
            est_c = "Sin marcaje"
            badge = "🔴 Sin marcaje / Ausente"
            h_ent, h_sal, met = "-", "-", "-"

        resumen.append({
            "tecnico_id": tid,
            "tecnico": t["nombre"],
            "especialidad": t.get("especialidad", ""),
            "turno": t.get("turno", ""),
            "codigo_rfid": t.get("codigo_rfid", ""),
            "estado_codigo": est_c,
            "estado_badge": badge,
            "hora_entrada": h_ent,
            "hora_salida": h_sal,
            "horas_dia": hrs_dia,
            "metodo": met,
        })
    return resumen


# ==============================================================================
# RÉGIMEN OPERATIVO DE TURNOS, FERIADOS Y REGISTRO ÚNICO DE HORAS EXTRAS
# ==============================================================================

def get_regimen_operativo_config(cfg=None):
    """Retorna configuración de horas/día y días/semana (Global y por Área) + feriados."""
    if cfg is None:
        cfg = get_config()
    raw = cfg.get("regimen_operativo") if isinstance(cfg.get("regimen_operativo"), dict) else {}
    g_raw = raw.get("global") if isinstance(raw.get("global"), dict) else {}
    g_hrs = max(1.0, min(24.0, float(g_raw.get("horas_dia", 8.0) or 8.0)))
    g_dias = max(1, min(7, int(g_raw.get("dias_semana", 5) or 5)))

    por_area_raw = raw.get("por_area") if isinstance(raw.get("por_area"), dict) else None
    if por_area_raw is None:
        por_area_raw = dict(DEFAULT_REGIMEN_OPERATIVO["por_area"])

    por_area = {}
    for a_k, v_a in por_area_raw.items():
        if isinstance(v_a, dict):
            por_area[str(a_k)] = {
                "horas_dia": round(max(1.0, min(24.0, float(v_a.get("horas_dia", g_hrs) or g_hrs))), 1),
                "dias_semana": max(1, min(7, int(v_a.get("dias_semana", g_dias) or g_dias))),
            }

    feriados_raw = raw.get("feriados") if isinstance(raw.get("feriados"), list) else []
    feriados = []
    seen_f = set()
    for fr in feriados_raw:
        if isinstance(fr, dict) and (fr.get("fecha") or "").strip():
            f_s = str(fr["fecha"]).strip()[:10]
            if f_s not in seen_f:
                seen_f.add(f_s)
                feriados.append({"fecha": f_s, "nombre": str(fr.get("nombre") or "Feriado").strip()})
        elif isinstance(fr, str) and fr.strip():
            f_s = fr.strip()[:10]
            if f_s not in seen_f:
                seen_f.add(f_s)
                feriados.append({"fecha": f_s, "nombre": "Feriado"})
    feriados.sort(key=lambda x: x["fecha"])

    return {
        "global": {"horas_dia": round(g_hrs, 1), "dias_semana": g_dias},
        "por_area": por_area,
        "feriados": feriados,
    }


def save_regimen_operativo_config(regimen_dict):
    cfg = get_config()
    norm = get_regimen_operativo_config({"regimen_operativo": regimen_dict})
    cfg["regimen_operativo"] = norm
    save_config(cfg)
    return True, "Régimen operativo de turnos y feriados guardado correctamente."


def _dedup_lista_txt(items_raw):
    out = []
    seen = set()
    for it in (items_raw or []):
        s = str(it or "").strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def add_horas_extras(data):
    """
    Registra un bloque de Horas Extras (soporta múltiples departamentos solicitantes,
    múltiples áreas, múltiples salas, múltiples equipos y múltiples técnicos).
    """
    f_str = str(data.get("fecha") or date.today().strftime("%Y-%m-%d"))[:10]
    try:
        dt_f = datetime.strptime(f_str, "%Y-%m-%d")
        anio_s = str(dt_f.year)
        mes_s = NOMBRES_MESES[dt_f.month - 1]
    except Exception:
        return False, "Fecha inválida."

    areas_in = data.get("areas")
    if isinstance(areas_in, list):
        areas = _dedup_lista_txt(areas_in)
    else:
        areas = _dedup_lista_txt([data.get("area")])
    if not areas:
        return False, "Selecciona al menos un Área."

    deptos_in = data.get("departamentos")
    if isinstance(deptos_in, list):
        departamentos = _dedup_lista_txt(deptos_in)
    else:
        departamentos = _dedup_lista_txt([data.get("departamento_solicitante")])
    if not departamentos:
        departamentos = ["Producción"]

    salas_in = data.get("salas")
    if isinstance(salas_in, list):
        salas = _dedup_lista_txt(salas_in)
    else:
        salas = _dedup_lista_txt([data.get("sala")])

    hrs = float(data.get("horas_extra") or 0.0)
    if hrs <= 0:
        hrs = _calcular_horas_entre_hhmm(data.get("hora_inicio", ""), data.get("hora_fin", ""))
    if hrs <= 0:
        return False, "Indica una duración de horas extras mayor que cero."

    tipo_e = str(data.get("tipo_extra") or "Post-turno L–V").strip()
    if tipo_e not in TIPOS_HORAS_EXTRAS:
        tipo_e = "Post-turno L–V"

    equipos = _dedup_lista_txt(data.get("equipos") or [])
    tecnicos = _dedup_lista_txt(data.get("tecnicos") or [])

    depto_lbl = ", ".join(departamentos)
    area_lbl = ", ".join(areas)
    sala_lbl = ", ".join(salas)

    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)
    c.execute(f"""
        INSERT INTO horas_extras_registro (
            fecha, anio, mes, tipo_extra, departamento_solicitante, area, sala,
            equipos_json, hora_inicio, hora_fin, horas_extra, tecnicos_json,
            motivo, registrado_por, fecha_registro,
            departamentos_json, areas_json, salas_json
        ) VALUES ({', '.join([ph]*18)})
    """, (
        f_str, anio_s, mes_s, tipo_e,
        depto_lbl,
        area_lbl,
        sala_lbl,
        json.dumps(equipos, ensure_ascii=False),
        str(data.get("hora_inicio") or "").strip(),
        str(data.get("hora_fin") or "").strip(),
        round(hrs, 2),
        json.dumps(tecnicos, ensure_ascii=False),
        str(data.get("motivo") or "").strip(),
        str(data.get("registrado_por") or "").strip(),
        datetime.now().strftime("%Y-%m-%d %H:%M"),
        json.dumps(departamentos, ensure_ascii=False),
        json.dumps(areas, ensure_ascii=False),
        json.dumps(salas, ensure_ascii=False),
    ))
    conn.commit()
    conn.close()
    return True, f"Horas extras registradas: +{hrs:.1f} h en {area_lbl} ({f_str} • {tipo_e})."


def get_horas_extras(anio=None, mes=None, area=None, limite=500):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)
    conds, params = [], []
    if anio:
        conds.append(f"anio = {ph}"); params.append(str(anio))
    if mes and mes != "Todos":
        conds.append(f"mes = {ph}"); params.append(mes)
    where = f"WHERE {' AND '.join(conds)}" if conds else ""
    lim_sql = max(int(limite), 2000) if (area and area != "Todas") else int(limite)
    c.execute(
        f"SELECT id, fecha, anio, mes, tipo_extra, departamento_solicitante, area, sala, equipos_json, "
        f"hora_inicio, hora_fin, horas_extra, tecnicos_json, motivo, registrado_por, fecha_registro, "
        f"departamentos_json, areas_json, salas_json "
        f"FROM horas_extras_registro {where} ORDER BY fecha DESC, id DESC LIMIT {ph}",
        tuple(params + [lim_sql])
    )
    rows = []
    area_target_l = str(area or "").strip().lower()
    filtrar_area = bool(area and area not in ("Todas", "GLOBAL", "Global"))

    for r in c.fetchall():
        def _parse_jl(raw_j, fallback_str=""):
            try:
                lst = json.loads(raw_j or "[]")
            except Exception:
                lst = []
            if isinstance(lst, list) and lst:
                return _dedup_lista_txt(lst)
            if fallback_str and str(fallback_str).strip():
                return _dedup_lista_txt([p.strip() for p in str(fallback_str).split(",") if p.strip()])
            return []

        eqs = _parse_jl(r[8], "")
        tecs = _parse_jl(r[12], "")
        deptos = _parse_jl(r[16], r[5]) or ["Producción"]
        areas_l = _parse_jl(r[17], r[6])
        salas_l = _parse_jl(r[18], r[7])

        if filtrar_area:
            if not any(a_it.lower() == area_target_l for a_it in areas_l):
                continue

        rows.append({
            "id": r[0],
            "fecha": r[1],
            "anio": r[2],
            "mes": r[3],
            "tipo_extra": r[4],
            "departamento_solicitante": ", ".join(deptos),
            "departamentos": deptos,
            "area": ", ".join(areas_l) if areas_l else (r[6] or ""),
            "areas": areas_l if areas_l else ([r[6]] if r[6] else []),
            "sala": ", ".join(salas_l),
            "salas": salas_l,
            "equipos": eqs,
            "hora_inicio": r[9],
            "hora_fin": r[10],
            "horas_extra": float(r[11] or 0.0),
            "tecnicos": tecs,
            "motivo": r[13],
            "registrado_por": r[14],
            "fecha_registro": r[15],
        })
        if len(rows) >= int(limite):
            break
    conn.close()
    return rows


def delete_horas_extras(extra_id):
    conn, db_type = get_connection()
    c = conn.cursor()
    ph = _ph(db_type)
    _ensure_asistencia_extras_tables(c, db_type)
    c.execute(f"DELETE FROM horas_extras_registro WHERE id = {ph}", (int(extra_id),))
    conn.commit()
    conn.close()
    return True


def _sumar_horas_extras_sin_solape(extras_list):
    """
    Calcula el tiempo operativo extra neto por fecha uniendo intervalos solapados
    (ej. si dos áreas/bloques corren 17:00-20:00 y 17:00-21:00 el mismo día, el total
    global del día es 4.0h; si corren 08:00-12:00 y 13:00-17:00, el total es 8.0h).
    """
    por_fecha = {}
    for x in (extras_list or []):
        f_x = str(x.get("fecha") or "")[:10]
        por_fecha.setdefault(f_x, []).append(x)

    total_hrs = 0.0
    for f_x, lista in por_fecha.items():
        intervalos = []
        sin_hora_max = 0.0
        for it in lista:
            h1 = _hora_str_a_float(it.get("hora_inicio"), None)
            h2 = _hora_str_a_float(it.get("hora_fin"), None)
            hrs_decl = float(it.get("horas_extra") or 0.0)
            if h1 is not None and h2 is not None and hrs_decl > 0:
                if h2 <= h1:
                    h2 = h1 + hrs_decl
                intervalos.append((h1, min(h1 + hrs_decl, h2) if abs((h2 - h1) - hrs_decl) > 0.25 else h2))
            else:
                sin_hora_max = max(sin_hora_max, hrs_decl)

        hrs_dia = 0.0
        if intervalos:
            intervalos.sort()
            merged = [intervalos[0]]
            for s, e in intervalos[1:]:
                ps, pe = merged[-1]
                if s <= pe:
                    merged[-1] = (ps, max(pe, e))
                else:
                    merged.append((s, e))
            hrs_dia = sum(max(0.0, e - s) for s, e in merged)
        total_hrs += max(hrs_dia, sin_hora_max)
    return round(total_hrs, 1)


def calcular_horas_operativas_programadas(mes_str, anio_str, area=None, cfg=None):
    """
    Calcula las Horas Totales Programadas exactas para un periodo (mes o 'Todos') y opcionalmente un Área:
      Horas Totales = Horas Base (días operativos del régimen - feriados) + Horas Extras registradas.
    Para áreas 24/7 (dias_semana=7, horas_dia=24), no descuenta feriados ni suma doble en días ya cubiertos 24h.
    """
    anio_i = int(str(anio_str).strip())
    reg = get_regimen_operativo_config(cfg)

    if area and area not in ("Todas", "GLOBAL", "Global"):
        r_cfg = reg["por_area"].get(area) or reg["global"]
    else:
        r_cfg = reg["global"]

    horas_dia = float(r_cfg.get("horas_dia", 8.0))
    dias_sem = int(r_cfg.get("dias_semana", 5))
    es_24_7 = (dias_sem == 7 and horas_dia >= 24.0)

    feriados_set = {f["fecha"] for f in reg.get("feriados") or [] if f.get("fecha", "").startswith(f"{anio_i:04d}-")}

    if mes_str == "Todos" or not mes_str:
        meses_nums = list(range(1, 13))
    else:
        meses_nums = [mes_a_numero(mes_str)]

    dias_op = 0
    feriados_desc = 0
    for m_n in meses_nums:
        n_dias = calendar.monthrange(anio_i, m_n)[1]
        for d in range(1, n_dias + 1):
            dt = date(anio_i, m_n, d)
            if dt.weekday() < dias_sem:
                if (not es_24_7) and (dt.strftime("%Y-%m-%d") in feriados_set):
                    feriados_desc += 1
                    continue
                dias_op += 1

    horas_base = round(dias_op * horas_dia, 1)

    # Sumar Horas Extras registradas por el Administrador en el periodo
    try:
        extras_list = get_horas_extras(
            anio=str(anio_i),
            mes=None if (mes_str == "Todos" or not mes_str) else mes_str,
            area=None if (not area or area in ("Todas", "GLOBAL", "Global")) else area,
            limite=2000,
        )
    except Exception:
        extras_list = []

    horas_extras = _sumar_horas_extras_sin_solape(extras_list)

    if es_24_7:
        horas_extras_ef = 0.0
    else:
        horas_extras_ef = horas_extras

    horas_totales = round(horas_base + horas_extras_ef, 1)
    dias_lbl = "L–V" if dias_sem == 5 else ("L–S" if dias_sem == 6 else ("24/7" if es_24_7 else f"{dias_sem}d/sem"))
    regimen_lbl = "24/7 Continuo" if es_24_7 else f"{horas_dia:g}h/día × {dias_lbl}"

    return {
        "horas_base": horas_base,
        "horas_extras": horas_extras_ef,
        "horas_extras_brutas": horas_extras,
        "horas_totales": horas_totales,
        "dias_operativos": dias_op,
        "feriados_desc": feriados_desc,
        "horas_dia": horas_dia,
        "dias_semana": dias_sem,
        "es_24_7": es_24_7,
        "regimen_lbl": regimen_lbl,
    }


def clear_db_cache():
    """Limpia la caché de datos tras cualquier escritura en BD."""
    try:
        st.cache_data.clear()
    except Exception:
        pass


_READ_CACHE_TTL = {
    "get_config": 60,
    "get_all_perfiles": 60,
    "get_balizas_config": 60,
    "get_baliza_by_id": 60,
    "get_meta_mttr": 60,
    "get_tecnicos_planta": 60,
    "get_checklist_plantillas": 60,
    "get_documentos_equipo": 60,
    "get_all_users": 60,
    "get_matriz_solicitudes": 30,
    "get_historial_fallas": 30,
    "get_plan_items": 30,
    "get_produccion_bloqueos": 30,
    "get_checklist_ejecuciones": 20,
    "get_checklist_ejecucion_by_id": 20,
    "get_repuestos_inventario": 30,
    "get_repuestos_movimientos": 30,
    "get_analisis_rca": 30,
    "get_login_history": 30,
    "detectar_malos_actores": 30,
    "verificar_kits_pm_proximos": 30,
    "get_tickets": 20,
    "get_next_ticket_code": 20,
    "get_solicitudes_cambio_pm": 20,
    "get_alertas_automaticas": 20,
    "get_resumen_datos_operativos": 20,
    "get_presupuesto_anio": 30,
    "get_gastos_mantenimiento": 20,
    "get_all_equipos_fichas": 20,
    "get_lecturas_uso_maquina": 20,
    "get_herramientas_inventario": 20,
    "get_herramientas_movimientos": 20,
    "get_caja_herramientas_tecnico": 20,
    "get_actas_caja_tecnico": 20,
    "get_arqueos_caja": 20,
    "get_resumen_cajas_tecnicos": 20,
    "get_horas_extras": 20,
}

_WRITE_FUNCS_INVALIDATE = (
    "save_config", "register_user", "create_admin_interno", "update_user_role", "update_user_codigo_empleado",
    "reset_user_password", "update_superadmin_password", "delete_user", "log_login",
    "create_ticket", "close_ticket", "update_ticket_asignacion", "update_prev_programados", "add_area_to_matriz", "set_meta_mttr",
    "save_perfil_config", "delete_perfil_config", "restaurar_perfiles_base",
    "save_baliza_config", "delete_baliza_config", "cargar_balizas_demo", "vaciar_balizas_demo", "limpiar_telemetria",
    "ensure_anio_en_matriz", "importar_plan_anual_items", "add_plan_item", "delete_plan_item",
    "update_plan_item_estado", "reprogramar_plan_item_mes_siguiente", "vaciar_plan_anio", "save_equipos_plan",
    "limpiar_datos_operativos", "purgar_datos_antiguos_inteligente", "update_equipo_maestro_cascada", "rename_sala_cascada",
    "rename_area_cascada", "rename_departamento_cascada",
    "guardar_agenda_y_produccion", "update_plan_item_agenda_manual", "limpiar_agenda_mes",
    "mover_plan_item_a_slot_disponible",
    "save_tecnico_planta", "add_ausencia_tecnico", "delete_ausencia_tecnico", "delete_tecnico_planta", "add_certificacion_tecnico", "delete_certificacion_tecnico",
    "actualizar_handover_plan_item", "crear_solicitud_cambio_pm", "resolver_solicitud_cambio_pm",
    "save_checklist_plantilla", "generar_ots_preventivas_desde_agenda", "completar_checklist_pm",
    "save_repuesto_inventario", "delete_repuesto_inventario", "registrar_consumo_repuesto", "registrar_entrada_repuesto",
    "save_analisis_rca", "update_rca_estado", "registrar_alerta_automatica", "marcar_alerta_atendida", "marcar_todas_alertas_atendidas",
    "add_documento_equipo", "delete_documento_equipo",
    "save_presupuesto_anio", "add_gasto_mantenimiento", "delete_gasto_mantenimiento",
    "save_equipo_ficha", "update_estado_maquina_rapido", "add_calibracion_maquina", "delete_calibracion_maquina",
    "save_sede_maestra", "delete_sede_maestra", "asignar_sede_a_area",
    "add_subcomponente_maquina", "delete_subcomponente_maquina", "registrar_lectura_uso_maquina",
    "save_herramienta", "delete_herramienta", "asignar_devolver_herramienta",
    "save_item_caja_herramienta", "delete_item_caja_herramienta", "cargar_kit_basico_caja_tecnico",
    "guardar_acta_firmada_caja", "delete_acta_caja", "registrar_arqueo_caja",
    "delete_checklist_plantilla", "registrar_inspeccion_digital", "update_credenciales_firma_tecnico",
    "habilitar_edicion_inspeccion", "actualizar_inspeccion_corregida",
    "save_inspeccion_hibrida_config", "sellar_ronda_autonoma_equipo", "generar_rondas_diarias_autonomas_lote",
    "save_alertas_voz_config",
    "save_sesion_config",
    "save_beta_config",
    "save_fichaje_config", "registrar_fichaje_tecnico", "corregir_salida_asistencia",
    "save_regimen_operativo_config", "add_horas_extras", "delete_horas_extras",
)


def _wrap_write_invalidate(fn):
    @_functools.wraps(fn)
    def _wrapped(*args, **kwargs):
        res = fn(*args, **kwargs)
        clear_db_cache()
        return res
    return _wrapped


for _fn_name, _ttl in _READ_CACHE_TTL.items():
    if _fn_name in globals() and callable(globals()[_fn_name]):
        globals()[_fn_name] = st.cache_data(ttl=_ttl, show_spinner=False)(globals()[_fn_name])

for _fn_name in _WRITE_FUNCS_INVALIDATE:
    if _fn_name in globals() and callable(globals()[_fn_name]):
        globals()[_fn_name] = _wrap_write_invalidate(globals()[_fn_name])
