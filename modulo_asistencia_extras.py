"""
Energy & Control — Módulo de Fichaje de Taller (RFID USB Global + Voz BETA + PIN), Régimen Operativo y Horas Extras
Archivo: modulo_asistencia_extras.py

Incluye:
  0. Motor Global RFID USB Manos Libres (captura el token desde cualquier página sin hacer clic ni enfocar campos)
     + Integración bidireccional con BETA ("Beta, entrada/salida de <Técnico>" -> BETA pide token -> registro automático).
  1. render_widget_fichaje_taller          -> Tarjeta compacta de Fichaje Entrada/Salida en Pantalla de Inicio (solo sesiones autorizadas).
  2. render_bloque_regimen_y_horas_extras  -> Régimen de turnos/feriados y Registro Único de Horas Extras (Análisis de Fallas).
  3. render_bloque_asistencia_y_extras_personal -> Tablero diario en vivo, cierre de olvidos de salida y consolidado mensual (Control de Personal).
"""

from __future__ import annotations

import difflib
import html
import json
import re
import time
import unicodedata
from datetime import date, datetime
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components


# ==============================================================================
# 0. MOTOR GLOBAL RFID USB MANOS LIBRES + FLUJO DE VOZ CON BETA
# ==============================================================================

_RFID_GLOBAL_ENGINE_JS = r"""(function() {
    var W = window;
    var D = W.document;
    if (W.__ecRfidGlobalEngine && W.__ecRfidGlobalEngine.version === "1.4") return;

    // Limpiar versión anterior si existía en window.parent
    if (W.__ecRfidGlobalEngine && W.__ecRfidGlobalEngine.version !== "1.4") {
        try {
            W.__ecRfidGlobalEngine.enabled = false;
            if (W.__ecRfidGlobalEngine.idleTimer) W.clearTimeout(W.__ecRfidGlobalEngine.idleTimer);
            if (W.__ecRfidGlobalEngine._layoutTimer) W.clearInterval(W.__ecRfidGlobalEngine._layoutTimer);
            if (W.__ecRfidGlobalEngine._keyHandler) {
                D.removeEventListener("keydown", W.__ecRfidGlobalEngine._keyHandler, true);
            }
            if (W.__ecRfidGlobalEngine._resizeHandler) {
                W.removeEventListener("resize", W.__ecRfidGlobalEngine._resizeHandler);
            }
            var oldPill = D.getElementById("ec-rfid-global-pill");
            if (oldPill) oldPill.remove();
            var oldPad = D.getElementById("ec-rfid-bottom-pad-css");
            if (oldPad) oldPad.remove();
        } catch (eOldR) {}
    }

    var R = {
        version: "1.4",
        enabled: false,
        awaitingToken: false,
        awaitingLabel: "",
        buf: "",
        firstKeyAt: 0,
        lastKeyAt: 0,
        maxGapMs: 0,
        snapEl: null,
        snapVal: "",
        idleTimer: null,
        lastSentUid: "",
        lastSentAt: 0,
        listenersAttached: false,
        _keyHandler: null,
        _resizeHandler: null,
        _layoutTimer: null
    };

    function isEditableEl(el) {
        if (!el || el === D.body || el === D.documentElement) return false;
        var tag = (el.tagName || "").toUpperCase();
        if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
        if (el.isContentEditable) return true;
        return false;
    }

    function isWhitelistedInput(el) {
        if (!el) return false;
        var type = (el.getAttribute && (el.getAttribute("type") || "") || "").toLowerCase();
        if (type === "password") return true;
        var aria = ((el.getAttribute && el.getAttribute("aria-label")) || "").toLowerCase();
        var ph = ((el.getAttribute && el.getAttribute("placeholder")) || "").toLowerCase();
        if (aria.indexOf("rfid") !== -1 || aria.indexOf("llavero") !== -1 || aria.indexOf("pin") !== -1 || aria.indexOf("bridge") !== -1) {
            return true;
        }
        if (ph.indexOf("rfid") !== -1 || ph.indexOf("llavero") !== -1) {
            return true;
        }
        var cur = el;
        for (var i = 0; i < 7 && cur; i++) {
            var cls = (cur.className && typeof cur.className === "string") ? cur.className : "";
            if (
                cls.indexOf("st-key-rfid_global_bridge") !== -1 ||
                cls.indexOf("st-key-beta_global_wake_bridge") !== -1 ||
                cls.indexOf("st-key-inp_rfid_taller") !== -1 ||
                cls.indexOf("st-key-cp_rfid_") !== -1 ||
                cls.indexOf("st-key-add_tec_rfid") !== -1 ||
                cls.indexOf("st-key-ed_t_rfid_") !== -1 ||
                cls.indexOf("st-key-fch_pin_code") !== -1
            ) {
                return true;
            }
            cur = cur.parentElement;
        }
        return false;
    }

    function extractRfidChar(e) {
        var key = e.key || "";
        if (key.length === 1 && /^[A-Za-z0-9:_-]$/.test(key)) {
            return key;
        }
        // Respaldo para teclado numérico o lectores HID con distribución ES/US
        var code = e.code || "";
        var mDig = code.match(/^(?:Digit|Numpad)([0-9])$/);
        if (mDig) return mDig[1];
        var mKey = code.match(/^Key([A-Fa-f])$/);
        if (mKey) return mKey[1];
        return "";
    }

    function clearIdle() {
        if (R.idleTimer) {
            W.clearTimeout(R.idleTimer);
            R.idleTimer = null;
        }
    }

    function resetBuf() {
        clearIdle();
        R.buf = "";
        R.firstKeyAt = 0;
        R.lastKeyAt = 0;
        R.maxGapMs = 0;
        R.snapEl = null;
        R.snapVal = "";
    }

    function isSidebarVisibleDom() {
        try {
            var sb = D.querySelector('section[data-testid="stSidebar"]');
            if (!sb) return false;
            var cs = W.getComputedStyle ? W.getComputedStyle(sb) : null;
            if (cs && (cs.display === "none" || cs.visibility === "hidden")) return false;
            if (sb.getAttribute("aria-expanded") === "false") return false;
            var r = sb.getBoundingClientRect();
            return r.width > 40 && r.right > 20;
        } catch (eSb) {
            return false;
        }
    }

    R.clearBottomPad = function() {
        try {
            var stEl = D.getElementById("ec-rfid-bottom-pad-css");
            if (stEl) stEl.remove();
        } catch (eCp) {}
    };

    R.layoutPill = function() {
        try {
            var el = D.getElementById("ec-rfid-global-pill");
            if (!R.enabled || !el) {
                R.clearBottomPad();
                return;
            }
            var winW = W.innerWidth || 1280;
            var betaPill = D.getElementById("ec-beta-wake-pill");
            var pw = Math.min(300, Math.max(145, Math.ceil(el.getBoundingClientRect().width || 168)));
            var leftPos = 16;
            var bottomPos = 16;

            if (betaPill) {
                var bRect = betaPill.getBoundingClientRect();
                if (bRect.width > 10 && bRect.height > 10) {
                    var nextLeft = Math.ceil(bRect.right) + 10;
                    if (nextLeft + pw <= winW - 16) {
                        leftPos = nextLeft;
                        bottomPos = 16;
                    } else {
                        // En pantallas muy angostas, apilar justo encima de Beta Atento a la izquierda
                        leftPos = 16;
                        bottomPos = 60;
                    }
                }
            }

            el.style.right = "auto";
            el.style.left = leftPos + "px";
            el.style.bottom = bottomPos + "px";

            // Calcular desplazamiento exacto sobre el área principal para que la barra de chat nunca se solape
            var mainEl = D.querySelector('[data-testid="stMain"]') || D.querySelector('[data-testid="stBottom"]');
            var mainLeft = mainEl ? Math.max(0, Math.floor(mainEl.getBoundingClientRect().left)) : 0;
            var pillRight = leftPos + pw;
            var padLeft;
            if (bottomPos <= 32) {
                var overlapLeft = Math.max(0, pillRight - mainLeft);
                padLeft = overlapLeft > 0 ? (overlapLeft + 14) : 16;
            } else {
                padLeft = 14;
            }
            var padRight = (winW >= 920) ? 155 : 14;

            var stEl = D.getElementById("ec-rfid-bottom-pad-css");
            if (!stEl) {
                stEl = D.createElement("style");
                stEl.id = "ec-rfid-bottom-pad-css";
                (D.head || D.documentElement || D.body).appendChild(stEl);
            }
            var cssRule =
                'body [data-testid="stBottom"] [data-testid="stBottomBlockContainer"] {' +
                '  padding-left: ' + padLeft + 'px !important;' +
                '  padding-right: ' + padRight + 'px !important;' +
                '}';
            if (stEl.textContent !== cssRule) {
                stEl.textContent = cssRule;
            }
        } catch (eLp) {}
    };

    R.setBadge = function(mode, text) {
        try {
            var el = D.getElementById("ec-rfid-global-pill");
            if (!R.enabled || mode === "hide") {
                if (el) el.remove();
                R.clearBottomPad();
                return;
            }
            if (!el) {
                el = D.createElement("div");
                el.id = "ec-rfid-global-pill";
                el.style.cssText = [
                    "position:fixed", "bottom:16px", "left:156px", "z-index:999998",
                    "display:flex", "align-items:center", "gap:8px",
                    "padding:8px 14px", "border-radius:999px",
                    "font-family:Inter,system-ui,sans-serif", "font-size:12px", "font-weight:800",
                    "color:#f8fafc", "background:linear-gradient(135deg,#0f294a,#0369a1)",
                    "border:1.5px solid #38bdf8", "box-shadow:0 6px 20px rgba(2,132,199,0.34)",
                    "backdrop-filter:blur(6px)",
                    "pointer-events:none", "user-select:none", "max-width:300px",
                    "white-space:nowrap", "overflow:hidden", "text-overflow:ellipsis",
                    "transition:left 0.18s ease, bottom 0.18s ease"
                ].join(";");
                if (D.body) D.body.appendChild(el);
            }
            var dotCol = mode === "awaiting" ? "#22c55e" : (mode === "sending" ? "#f59e0b" : "#38bdf8");
            var bdrCol = mode === "awaiting" ? "#22c55e" : (mode === "sending" ? "#f59e0b" : "#38bdf8");
            el.style.borderColor = bdrCol;
            el.style.opacity = (mode === "ready") ? "0.94" : "1.0";
            el.innerHTML = '<span style="width:9px;height:9px;border-radius:50%;flex-shrink:0;background:' + dotCol + ';box-shadow:0 0 8px ' + dotCol + ';display:inline-block;"></span><span>' + text + '</span>';
            R.layoutPill();
            W.setTimeout(R.layoutPill, 80);
            W.setTimeout(R.layoutPill, 350);
        } catch (eB) {}
    };

    R.dispatchUid = function(rawUid) {
        var uid = String(rawUid || "").replace(/[^A-Za-z0-9:_-]/g, "").trim().toUpperCase();
        if (uid.length < 4) return;
        var now = Date.now();
        if (uid === R.lastSentUid && (now - R.lastSentAt) < 1200) return;

        R.lastSentUid = uid;
        R.lastSentAt = now;
        R.setBadge("sending", "💳 Token RFID detectado — procesando...");

        var payload = String(now) + "||" + uid;

        function trySend(attempt) {
            var inp = D.querySelector(".st-key-rfid_global_bridge input") || D.querySelector('input[aria-label="rfid_global_bridge"]');
            if (!inp) {
                if (attempt < 5) {
                    W.setTimeout(function() { trySend(attempt + 1); }, 250);
                } else if (R.enabled) {
                    R.setBadge(R.awaitingToken ? "awaiting" : "ready",
                        R.awaitingToken ? (R.awaitingLabel || "💳 Esperando token RFID...") : "💳 RFID Taller Listo");
                }
                return;
            }
            try {
                var prevActive = D.activeElement;
                try { inp.focus({ preventScroll: true }); } catch (eF1) { try { inp.focus(); } catch (eF2) {} }
                var nativeSetter = Object.getOwnPropertyDescriptor(W.HTMLInputElement.prototype, "value").set;
                if (inp._valueTracker) {
                    inp._valueTracker.setValue("__rfid_prev_" + String(now) + "_" + String(attempt));
                }
                nativeSetter.call(inp, payload);
                inp.dispatchEvent(new W.Event("input", { bubbles: true }));
                W.setTimeout(function() {
                    try {
                        inp.dispatchEvent(new W.KeyboardEvent("keydown", {
                            key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true
                        }));
                        inp.dispatchEvent(new W.KeyboardEvent("keypress", {
                            key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true
                        }));
                        inp.dispatchEvent(new W.KeyboardEvent("keyup", {
                            key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true, cancelable: true
                        }));
                        inp.dispatchEvent(new W.Event("change", { bubbles: true }));
                        inp.dispatchEvent(new W.FocusEvent("blur", { bubbles: true }));
                        if (prevActive && prevActive !== inp && typeof prevActive.focus === "function") {
                            prevActive.focus({ preventScroll: true });
                        }
                    } catch (eK) {}
                }, 60);
            } catch (eD) {}
        }

        trySend(0);

        W.setTimeout(function() {
            if (!R.enabled) return;
            if (R.awaitingToken) {
                R.setBadge("awaiting", R.awaitingLabel || "💳 Esperando token RFID...");
            } else {
                R.setBadge("ready", "💳 RFID Taller Listo");
            }
        }, 3200);
    };

    function restoreSnapInput() {
        try {
            if (!R.snapEl) return;
            var el = R.snapEl;
            var proto = (el.tagName || "").toUpperCase() === "TEXTAREA"
                ? W.HTMLTextAreaElement.prototype
                : W.HTMLInputElement.prototype;
            var setter = Object.getOwnPropertyDescriptor(proto, "value").set;
            if (el._valueTracker) {
                el._valueTracker.setValue("__restore_" + String(Date.now()));
            }
            setter.call(el, R.snapVal);
            el.dispatchEvent(new W.Event("input", { bubbles: true }));
        } catch (eR) {}
    }

    function onKeyDown(e) {
        if (!R.enabled) return;
        if (!e || e.ctrlKey || e.altKey || e.metaKey) return;

        var key = e.key || "";
        if (key === "Shift" || key === "CapsLock" || key === "NumLock") return;

        var active = D.activeElement;
        if (isWhitelistedInput(active)) {
            resetBuf();
            return;
        }

        var inEditable = isEditableEl(active);
        var now = Date.now();
        // Umbrales generosos para lectores RFID USB económicos/lentos (125 kHz y 13.56 MHz)
        var maxAllowedGap = inEditable ? 95 : 240;

        // Terminador Enter o Tab
        if (key === "Enter" || key === "Tab" || e.keyCode === 13 || e.keyCode === 9) {
            var totalDur = R.firstKeyAt ? (now - R.firstKeyAt) : 9999;
            var minLen = inEditable ? 6 : 4;
            var maxTotal = inEditable ? 950 : 2800;
            if (R.buf.length >= minLen && R.maxGapMs <= maxAllowedGap && totalDur <= maxTotal) {
                var captured = R.buf;
                try {
                    e.preventDefault();
                    if (e.stopImmediatePropagation) e.stopImmediatePropagation();
                } catch (eP) {}
                if (inEditable && R.snapEl === active) {
                    restoreSnapInput();
                }
                resetBuf();
                R.dispatchUid(captured);
                return;
            }
            resetBuf();
            return;
        }

        // Caracteres válidos de UID RFID (dígitos, letras, :, -, _)
        var ch = extractRfidChar(e);
        if (ch) {
            if (R.buf.length > 0) {
                var gap = now - R.lastKeyAt;
                if (gap > maxAllowedGap) {
                    resetBuf();
                } else if (gap > R.maxGapMs) {
                    R.maxGapMs = gap;
                }
            }
            if (R.buf.length === 0) {
                R.firstKeyAt = now;
                R.maxGapMs = 0;
                if (inEditable && active && typeof active.value === "string") {
                    R.snapEl = active;
                    R.snapVal = active.value;
                } else {
                    R.snapEl = null;
                    R.snapVal = "";
                }
            }
            R.buf += ch;
            R.lastKeyAt = now;

            // Respaldo para lectores RFID configurados SIN Enter final (fuera de campos editables)
            clearIdle();
            if (!inEditable && R.buf.length >= 6) {
                R.idleTimer = W.setTimeout(function() {
                    var cand = R.buf;
                    var durI = R.firstKeyAt ? (Date.now() - R.firstKeyAt) : 9999;
                    if (cand.length >= 6 && R.maxGapMs <= 180 && durI <= 2200 && !isEditableEl(D.activeElement)) {
                        resetBuf();
                        R.dispatchUid(cand);
                    } else {
                        resetBuf();
                    }
                }, 230);
            }
            return;
        }

        // Cualquier otra tecla reinicia el buffer
        resetBuf();
    }

    R._keyHandler = onKeyDown;

    R.configure = function(cfg) {
        cfg = cfg || {};
        R.enabled = !!cfg.enabled;
        R.awaitingToken = !!cfg.awaitingToken;
        R.awaitingLabel = cfg.awaitingLabel || "";

        if (!R.listenersAttached) {
            R.listenersAttached = true;
            D.addEventListener("keydown", onKeyDown, true);
            R._resizeHandler = function() { R.layoutPill(); };
            W.addEventListener("resize", R._resizeHandler);
            R._layoutTimer = W.setInterval(function() { if (R.enabled) R.layoutPill(); }, 900);
        }

        if (!R.enabled) {
            resetBuf();
            R.setBadge("hide", "");
            R.clearBottomPad();
            return;
        }

        if (R.awaitingToken) {
            R.setBadge("awaiting", R.awaitingLabel || "💳 Esperando token RFID...");
        } else {
            R.setBadge("ready", "💳 RFID Taller Listo");
        }
    };

    W.__ecRfidGlobalEngine = R;
})();"""


def _inject_rfid_global_listener_js(activo: bool, awaiting_token: bool = False, awaiting_label: str = "") -> None:
    """Inyecta y configura el capturador global de lector RFID USB v1.1 en window.parent (sin requerir foco en ningún campo)."""
    eng_lit = json.dumps(_RFID_GLOBAL_ENGINE_JS, ensure_ascii=False).replace("</", "<\\/")
    cfg_lit = json.dumps(
        {
            "enabled": bool(activo),
            "awaitingToken": bool(awaiting_token),
            "awaitingLabel": str(awaiting_label or ""),
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")
    html_payload = (
        "<script>"
        "(function(){"
        "try{"
        "var W=window.parent||window;var D=W.document;"
        "if(!W.__ecRfidGlobalEngine||W.__ecRfidGlobalEngine.version!=='1.4'){"
        "var src=" + eng_lit + ";"
        "try{"
        "var old=D.getElementById('ec-rfid-global-engine-v1');"
        "if(old)old.remove();"
        "var s=D.createElement('script');"
        "s.id='ec-rfid-global-engine-v1';"
        "s.textContent=src;"
        "(D.head||D.documentElement||D.body).appendChild(s);"
        "}catch(eI){}"
        "if(!W.__ecRfidGlobalEngine||W.__ecRfidGlobalEngine.version!=='1.4'){"
        "try{(new W.Function(src))();}catch(eF){}"
        "}"
        "}"
        "if(W.__ecRfidGlobalEngine){W.__ecRfidGlobalEngine.configure(" + cfg_lit + ");}"
        "}catch(e){}"
        "})();"
        "</script>"
    )
    components.html(html_payload, height=0, width=0)


def _norm_sin_tildes(txt: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFD", str(txt or "").lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"\s+", " ", s).strip()


def buscar_tecnico_por_nombre(db_module, nombre_q: str) -> tuple[dict | None, list[dict]]:
    """
    Busca un técnico activo por nombre completo, parcial o aproximación fonética (STT).
    Retorna `(tecnico_unico_o_None, lista_candidatos_ambiguos)`.
    """
    q_clean = re.sub(r"[^a-z0-9\s]", " ", _norm_sin_tildes(nombre_q))
    stop_w = {"el", "la", "los", "las", "de", "del", "para", "al", "tecnico", "ingeniero", "senor", "sr", "por", "favor"}
    q_toks = [t for t in q_clean.split() if t and t not in stop_w]
    q_joined = " ".join(q_toks).strip()
    if len(q_joined) < 2:
        return None, []

    tecs = db_module.get_tecnicos_planta(solo_activos=True)
    scored: list[tuple[float, dict]] = []
    for t in tecs:
        nom_n = re.sub(r"[^a-z0-9\s]", " ", _norm_sin_tildes(t.get("nombre", "")))
        nom_n = re.sub(r"\s+", " ", nom_n).strip()
        nom_toks = [w for w in nom_n.split() if w]
        cod_n = _norm_sin_tildes(t.get("codigo_empleado", ""))
        if not nom_n:
            continue

        score = 0.0
        if q_joined == nom_n or (cod_n and q_joined == cod_n):
            score = 100.0
        elif len(q_joined) >= 4 and (q_joined in nom_n or nom_n in q_joined):
            score = 90.0
        else:
            # Coincidencia por palabras (permite "luis montas" -> "luis felipe montas", "johan cruz", "joan cruz")
            if q_toks and nom_toks:
                tok_scores = []
                for qt in q_toks:
                    best_wt = max(
                        (1.0 if qt == nt else (0.92 if (len(qt) >= 3 and nt.startswith(qt)) else difflib.SequenceMatcher(None, qt, nt).ratio()))
                        for nt in nom_toks
                    )
                    tok_scores.append(best_wt)
                avg_tok = sum(tok_scores) / len(tok_scores)
                full_rat = difflib.SequenceMatcher(None, q_joined, nom_n).ratio()
                score = max(avg_tok * 88.0, full_rat * 85.0)
                if all(s >= 0.78 for s in tok_scores) and len(q_toks) >= 2:
                    score = max(score, 87.0)

        if score >= 62.0:
            scored.append((score, t))

    if not scored:
        return None, []
    scored.sort(key=lambda x: x[0], reverse=True)
    top_sc, top_t = scored[0]
    if len(scored) > 1 and (top_sc - scored[1][0]) < 4.5 and top_sc < 95.0:
        cands = [t for sc, t in scored[:3] if (top_sc - sc) < 4.5]
        return None, cands
    return top_t, []


_PALABRAS_NO_TECNICO_FICHAJE = {
    "repuesto", "repuestos", "filtro", "filtros", "rodamiento", "rodamientos",
    "herramienta", "herramientas", "almacen", "stock", "aceite", "grasa", "sello",
    "correa", "correas", "contactor", "ticket", "orden", "material", "pieza", "piezas",
    "caldera", "compresor", "chiller", "bomba", "generador", "motor", "maquina",
}


def detectar_comando_fichaje_voz(texto: str, db_module=None) -> dict | None:
    """
    Detecta órdenes habladas para BETA relacionadas con fichaje por token:
      - 'entrada de Johan Cruz', 'salida de Luis Felipe Montas', 'registrar entrada de ...',
        'marcar salida para ...', 'fichar entrada de ...', 'Johan Cruz va entrando/saliendo'
      - 'cancelar fichaje' / 'cancelar token' si hay una espera activa.
    Evita colisiones con comandos de almacén/repuestos (ej. 'entrada de 5 filtros').
    """
    raw = str(texto or "").strip()
    if not raw or len(raw) < 4:
        return None
    norm = _norm_sin_tildes(raw)
    norm_clean = re.sub(r"[¿?¡!.,;:\"'()]", " ", norm)
    norm_clean = re.sub(r"\s+", " ", norm_clean).strip()
    # Permitir comandos escritos o dictados con la palabra de activación al inicio ("beta entrada a Luis Felipe")
    norm_clean = re.sub(r"^(?:(?:oye|hola|hey)\s+)?(?:beta|veta)\s+", "", norm_clean).strip()

    # 1. Cancelación si hay espera de token activa
    if st.session_state.get("beta_fichaje_espera_token"):
        if any(p in norm_clean for p in ("cancelar", "anular", "detener espera", "ya no", "descartar")):
            return {"tipo": "cancelar_espera"}

    # 2. Patrones de inicio de fichaje con nombre de técnico
    accion = None
    nombre_cand = ""
    explicito_fichaje = any(w in norm_clean for w in ("fichaje", "fichar", "ponchar", "ponche", "tecnico", "turno", "puesto de trabajo", "asistencia"))

    patrones = [
        # "entrada de Johan Cruz" / "registrar la salida de Luis Felipe Montas" / "marcar entrada para Johan"
        r"^(?:por favor\s+)?(?:registrar|registra|marcar|marca|fichar|ficha|ponchar|poncha|anotar|anota|iniciar|inicia|hacer|haz)?\s*(?:la\s+|el\s+)?(?:fichaje\s+de\s+)?(entrada|salida)\s+(?:de|del|para|al|a)\s+(?:el\s+)?(?:tecnico\s+)?(.+)$",
        # "entrada tecnico Johan Cruz" / "salida Luis Felipe Montas"
        r"^(?:por favor\s+)?(?:registrar|registra|marcar|marca|fichar|ficha|ponchar|poncha)?\s*(entrada|salida)\s+(?:tecnico\s+)?([a-z]+(?:\s+[a-z]+){0,3})$",
        # "Johan Cruz va entrando" / "Luis Felipe Montas esta saliendo"
        r"^([a-z]+(?:\s+[a-z]+){0,3})\s+(?:va\s+|esta\s+)?(entrando|saliendo)(?:\s+(?:al|a|del|de)\s+(?:taller|trabajo|puesto|turno|planta))?$",
        # "fichaje de Johan Cruz entrada" / "Johan Cruz entrada"
        r"^(?:fichaje|fichar|ponchar|registrar)\s+(?:de\s+|a\s+)?(.+?)\s+(entrada|salida)$",
    ]

    for pat in patrones:
        m = re.match(pat, norm_clean)
        if not m:
            continue
        g1, g2 = m.group(1).strip(), m.group(2).strip()
        if g1 in ("entrada", "salida", "entrando", "saliendo"):
            accion = "entrada" if g1.startswith("entr") else "salida"
            nombre_cand = g2
        else:
            accion = "entrada" if g2.startswith("entr") else "salida"
            nombre_cand = g1
        break

    if not accion or not nombre_cand:
        return None

    # Limpiar colas frecuentes del dictado ("al taller", "de su puesto de trabajo", "por favor", "con token")
    nombre_cand = re.sub(
        r"\b(?:al|en|a|de|del)\s+(?:su\s+)?(?:puesto(?:\s+de\s+trabajo)?|taller|trabajo|turno|planta)\b.*$",
        "",
        nombre_cand,
    ).strip()
    nombre_cand = re.sub(r"\b(?:por\s+favor|con\s+token|con\s+rfid|ahora|hoy)\b", "", nombre_cand).strip()
    nombre_cand = re.sub(r"\s+", " ", nombre_cand).strip()

    if len(nombre_cand) < 2 or re.search(r"\d", nombre_cand):
        return None

    palabras_cand = set(nombre_cand.split())
    if palabras_cand & _PALABRAS_NO_TECNICO_FICHAJE:
        return None
    # Evitar palabras sueltas genéricas como "entrada de datos" o "salida de agua"
    if nombre_cand in ("datos", "agua", "aire", "vapor", "energia", "corriente", "voltaje", "presion", "turno", "planta", "taller"):
        return None

    # Si tenemos db_module, verificar si realmente coincide con un técnico (o si el comando mencionó explícitamente fichaje/técnico)
    if db_module is not None:
        t_ok, t_amb = buscar_tecnico_por_nombre(db_module, nombre_cand)
        if not t_ok and not t_amb and not explicito_fichaje:
            return None

    return {"tipo": "solicitar_token", "accion": accion, "tecnico": nombre_cand}


def iniciar_espera_token_beta(
    db_module,
    accion: str,
    tecnico_q: str,
    user: dict | None = None,
    cfg: dict | None = None,
    modo_taller_on: bool = False,
    timeout_seg: int = 60,
) -> tuple[bool, str, dict]:
    """
    Inicia una ventana de espera activa para que el técnico nombrado por voz con BETA
    acerque su token RFID al lector USB y complete su Entrada o Salida automáticamente.
    """
    eval_fn = getattr(db_module, "evaluar_autorizacion_fichaje", None)
    auth_info = (
        eval_fn(user, cfg=cfg, modo_taller_on=modo_taller_on)
        if callable(eval_fn) else
        {"autorizado": db_module.sesion_autorizada_fichaje(user, cfg=cfg, modo_taller_on=modo_taller_on), "motivo": "no_en_lista", "falta_modo_taller": False}
    )
    if not auth_info.get("autorizado"):
        if auth_info.get("motivo") == "deshabilitado":
            msg_den = "El fichaje RFID/PIN en taller está deshabilitado en el Panel Admin."
        elif auth_info.get("falta_modo_taller"):
            msg_den = (
                "Esta cuenta está en la lista autorizada, pero tiene activa la opción «Exigir Modo Pantalla Taller». "
                "Pulsa «✕ Ocultar Menú» para activar Modo Taller o desmarca esa casilla en Panel Admin → Control de Sesiones."
            )
        else:
            msg_den = (
                "Esta sesión no está autorizada como estación de fichaje de taller. "
                "Añade esta cuenta en Panel Admin → Estación de Fichaje Autorizada y pulsa Guardar."
            )
        return False, msg_den, {"error": "sesion_no_autorizada", "motivo": auth_info.get("motivo")}

    acc = str(accion or "").strip().lower()
    if acc not in ("entrada", "salida"):
        return False, "Indícame si deseas registrar una entrada o una salida.", {"error": "accion_invalida"}

    db_module.revisar_olvidos_salida_asistencia()
    t_match, amb = buscar_tecnico_por_nombre(db_module, tecnico_q)
    if amb:
        noms = ", ".join(t["nombre"] for t in amb)
        return (
            False,
            f"Encontré varios técnicos parecidos a '{tecnico_q}': {noms}. Por favor dime el nombre completo para pedir su token.",
            {"error": "ambiguo", "candidatos": [t["nombre"] for t in amb]},
        )
    if not t_match:
        return (
            False,
            f"No encontré a '{tecnico_q}' en la plantilla de técnicos activos. Verifica el nombre en Control de Personal.",
            {"error": "no_encontrado"},
        )

    rfid_asig = (t_match.get("codigo_rfid") or "").strip().upper()
    if not rfid_asig:
        return (
            False,
            f"{t_match['nombre']} aún no tiene un token RFID vinculado en su ficha. Pide al Administrador registrarlo en Control de Personal o ficha usando su PIN.",
            {"error": "sin_rfid", "tecnico": t_match["nombre"]},
        )

    est_t = db_module.get_estado_fichaje_actual_tecnico(t_match["id"])
    ab = est_t["turno_abierto"]
    if acc == "entrada" and ab:
        return (
            False,
            f"{t_match['nombre']} ya tiene una entrada abierta hoy desde las {ab['hora_entrada']}. Si ya va saliendo, dime «Beta, salida de {t_match['nombre']}».",
            {"error": "ya_en_turno", "tecnico": t_match["nombre"], "hora_entrada": ab["hora_entrada"]},
        )
    if acc == "salida" and not ab:
        return (
            False,
            f"{t_match['nombre']} no tiene ninguna entrada abierta en este momento para cerrar. Si está llegando, dime «Beta, entrada de {t_match['nombre']}».",
            {"error": "sin_entrada", "tecnico": t_match["nombre"]},
        )

    estacion_lbl = f"@{(user or {}).get('username', '')}" + (" (Modo Taller)" if modo_taller_on else "")
    now_ts = time.time()
    espera = {
        "tecnico_id": int(t_match["id"]),
        "tecnico_nombre": t_match["nombre"],
        "codigo_rfid_esperado": rfid_asig,
        "accion": acc,
        "estacion": estacion_lbl,
        "creado_ts": now_ts,
        "expira_ts": now_ts + max(20, int(timeout_seg)),
        "origen": "Voz BETA",
    }
    st.session_state["beta_fichaje_espera_token"] = espera
    # Limpiar cualquier confirmación manual anterior para evitar confusiones
    st.session_state.pop("fichaje_pendiente", None)

    if acc == "entrada":
        msg = (
            f"Listo, **{t_match['nombre']}**. Acerca tu token RFID al lector para completar tu **entrada** al puesto de trabajo."
        )
    else:
        msg = (
            f"Listo, **{t_match['nombre']}** (entrada registrada a las {ab['hora_entrada']}). "
            f"Acerca tu token RFID al lector para completar tu **salida** y registrar tus horas trabajadas."
        )
    return True, msg, espera


def procesar_lectura_rfid_taller(
    db_module,
    uid_raw: str,
    user: dict | None = None,
    cfg: dict | None = None,
    modo_taller_on: bool = False,
    origen: str = "RFID Global",
) -> tuple[bool, str]:
    """
    Procesa cualquier lectura RFID (venga del capturador global manos libres o del cuadro manual):
      1. Si BETA está esperando el token de un técnico para Entrada/Salida -> valida identidad y registra de inmediato.
      2. Si no hay espera activa -> identifica al técnico y registra (directo o pidiendo confirmación según config).
    """
    uid_c = re.sub(r"[^A-Za-z0-9:_-]", "", str(uid_raw or "").strip()).upper()
    nonce = f"rf_{datetime.now().strftime('%H%M%S%f')}"
    if not uid_c:
        st.session_state["fichaje_msg_warn"] = "⚠️ Acerca tu llavero RFID al lector USB."
        return False, "Token vacío."

    db_module.revisar_olvidos_salida_asistencia()
    fcfg = db_module.get_fichaje_config(cfg)
    estacion_lbl = f"@{(user or {}).get('username', '')}" + (" (Modo Taller)" if modo_taller_on else "")

    # Verificar si existe una espera activa iniciada por BETA (no vencida)
    espera = st.session_state.get("beta_fichaje_espera_token")
    if isinstance(espera, dict) and float(espera.get("expira_ts", 0)) < time.time():
        st.session_state.pop("beta_fichaje_espera_token", None)
        espera = None

    t_match = db_module.buscar_tecnico_por_rfid(uid_c)

    # --- FLUJO A: COMPLETANDO UNA ORDEN DE VOZ DE BETA ("Beta, entrada/salida de <Técnico>") ---
    if isinstance(espera, dict):
        esp_nom = espera.get("tecnico_nombre", "")
        esp_acc = espera.get("accion", "entrada")
        esp_tid = int(espera.get("tecnico_id", 0))

        if not t_match:
            msg_nr = f"El token `{uid_c}` no está registrado en el sistema. Sigo esperando el token de {esp_nom} para su {esp_acc}."
            st.session_state["fichaje_msg_warn"] = f"⚠️ {msg_nr}"
            st.session_state["fichaje_chime"] = ("warn", nonce)
            st.session_state["fichaje_beta_speak"] = {"texto": msg_nr.replace("`", ""), "nonce": f"sp_{nonce}"}
            return False, msg_nr

        if int(t_match["id"]) != esp_tid:
            msg_mm = (
                f"Atención: ese token pertenece a {t_match['nombre']}, pero estoy esperando el token de {esp_nom} "
                f"para registrar su {esp_acc}. Acerca el token correcto o cancela la espera."
            )
            st.session_state["fichaje_msg_warn"] = f"⚠️ {msg_mm}"
            st.session_state["fichaje_chime"] = ("warn", nonce)
            st.session_state["fichaje_beta_speak"] = {"texto": msg_mm, "nonce": f"sp_{nonce}"}
            return False, msg_mm

        # Coincidencia verificada: registrar Entrada o Salida inmediatamente
        ok_r, msg_r, info_r = db_module.registrar_fichaje_tecnico(
            tecnico_id=esp_tid,
            accion=esp_acc,
            metodo="RFID + Voz BETA",
            estacion=espera.get("estacion") or estacion_lbl,
        )
        st.session_state.pop("beta_fichaje_espera_token", None)
        st.session_state.pop("fichaje_pendiente", None)

        # Limpiar banner y vista HUD previos de BETA ("Acerca tu token...") para evitar mensajes obsoletos
        g_resp = st.session_state.get("beta_global_response")
        if isinstance(g_resp, dict) and "solicitar_fichaje_con_token" in (g_resp.get("tools") or []):
            st.session_state.pop("beta_global_response", None)
        hud_v = st.session_state.get("beta_hud_active_view")
        if isinstance(hud_v, dict) and "solicitar_fichaje_con_token" in (hud_v.get("tools") or []):
            st.session_state.pop("beta_hud_active_view", None)

        if ok_r:
            st.session_state["fichaje_msg_ok"] = f"✅ {msg_r}"
            st.session_state["fichaje_chime"] = (esp_acc, nonce)
            if esp_acc == "salida" and isinstance(info_r, dict) and info_r.get("horas") is not None:
                voz_ok = f"Salida registrada para {esp_nom} a las {info_r.get('hora', '')}. Horas trabajadas hoy: {float(info_r['horas']):.2f} horas. Buen descanso."
            else:
                voz_ok = f"Entrada registrada para {esp_nom} a las {(info_r or {}).get('hora', '')}. Buen turno."
            st.session_state["fichaje_beta_speak"] = {"texto": voz_ok, "nonce": f"sp_{nonce}"}
            return True, msg_r
        else:
            st.session_state["fichaje_msg_warn"] = f"⚠️ {msg_r}"
            st.session_state["fichaje_chime"] = ("warn", nonce)
            st.session_state["fichaje_beta_speak"] = {"texto": msg_r, "nonce": f"sp_{nonce}"}
            return False, msg_r

    # --- FLUJO B: LECTURA RFID DIRECTA MANOS LIBRES (DESDE CUALQUIER PÁGINA) ---
    if not t_match:
        msg_u = f"Llavero `{uid_c}` no registrado. Pide al Administrador vincularlo en Control de Personal → Ficha."
        st.session_state["fichaje_msg_warn"] = f"⚠️ {msg_u}"
        st.session_state["fichaje_chime"] = ("warn", nonce)
        st.session_state["fichaje_beta_speak"] = {
            "texto": "Token no registrado en el sistema. Solicita al administrador vincular tu llavero.",
            "nonce": f"sp_{nonce}",
        }
        return False, msg_u

    est_t = db_module.get_estado_fichaje_actual_tecnico(t_match["id"])
    ab = est_t["turno_abierto"]
    sug = "salida" if ab else "entrada"

    if fcfg.get("confirmacion_explicita", True):
        st.session_state["fichaje_pendiente"] = {
            "tecnico_id": t_match["id"],
            "tecnico_nombre": t_match["nombre"],
            "metodo": origen,
            "tiene_abierto": bool(ab),
            "hora_entrada_abierta": ab["hora_entrada"] if ab else "",
            "sugerencia": sug,
            "estacion": estacion_lbl,
        }
        st.session_state["fichaje_chime"] = (sug, nonce)
        st.session_state["fichaje_beta_speak"] = {
            "texto": f"Hola {t_match['nombre']}. ¿Confirmas tu {sug}? Pulsa el botón o di: Beta, confirmar {sug}.",
            "nonce": f"sp_{nonce}",
        }
        return True, f"Token detectado: {t_match['nombre']} (esperando confirmación de {sug})."

    ok_r, msg_r, info_r = db_module.registrar_fichaje_tecnico(
        t_match["id"], sug, metodo=origen, estacion=estacion_lbl
    )
    if ok_r:
        st.session_state["fichaje_msg_ok"] = f"✅ {msg_r}"
        st.session_state["fichaje_chime"] = (sug, nonce)
        if sug == "salida" and isinstance(info_r, dict) and info_r.get("horas") is not None:
            voz_ok = f"Salida registrada para {t_match['nombre']} a las {info_r.get('hora', '')}. Jornada de {float(info_r['horas']):.2f} horas."
        else:
            voz_ok = f"Entrada registrada para {t_match['nombre']} a las {(info_r or {}).get('hora', '')}."
        st.session_state["fichaje_beta_speak"] = {"texto": voz_ok, "nonce": f"sp_{nonce}"}
    else:
        st.session_state["fichaje_msg_warn"] = f"⚠️ {msg_r}"
        st.session_state["fichaje_chime"] = ("warn", nonce)
        st.session_state["fichaje_beta_speak"] = {"texto": msg_r, "nonce": f"sp_{nonce}"}
    return ok_r, msg_r


def _reproducir_voz_fichaje_si_pendiente(db_module, cfg: dict | None = None) -> None:
    """Reproduce con la voz de BETA cualquier aviso pendiente de fichaje (en cualquier pestaña)."""
    sp = st.session_state.pop("fichaje_beta_speak", None)
    if not isinstance(sp, dict) or not sp.get("texto"):
        return
    try:
        import modulo_beta as _mb
        jcfg = db_module.get_beta_config(cfg) if hasattr(db_module, "get_beta_config") else {}
        _mb.reproducir_voz_beta_js(
            sp["texto"],
            sp.get("nonce", f"fsp_{datetime.now().strftime('%H%M%S%f')}"),
            con_chime=False,
            jcfg=jcfg,
            forzar_completo=True,
        )
    except Exception:
        pass


def render_rfid_global_listener(
    db_module,
    user: dict,
    cfg: dict | None = None,
    modo_taller_on: bool = False,
    seccion_activa: str = "",
    home_key: str = "🧭 Empieza aquí",
) -> None:
    """
    Capturador global manos libres de lector RFID USB activo en TODAS las páginas del portal
    (para sesiones autorizadas como estación de fichaje):
      - No requiere hacer clic ni colocar el cursor en ningún campo de texto.
      - Procesa tanto lecturas directas como tokens esperados tras orden hablada a BETA.
      - Muestra el banner de espera de token (y confirmación/resultado cuando estás fuera de Inicio).
    """
    autorizado = db_module.sesion_autorizada_fichaje(user, cfg=cfg, modo_taller_on=modo_taller_on)
    if not autorizado:
        _inject_rfid_global_listener_js(False)
        return

    # Ocultar el input puente fuera de pantalla (0px)
    st.markdown(
        """
        <style>
            .st-key-rfid_global_bridge {
                position: fixed !important;
                left: -9999px !important;
                top: 0px !important;
                width: 40px !important;
                height: 24px !important;
                opacity: 0.001 !important;
                overflow: hidden !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    raw_rfid_bridge = st.text_input("rfid_global_bridge", key="rfid_global_bridge", label_visibility="collapsed")

    # Expirar espera de token vencida (> 60s)
    espera = st.session_state.get("beta_fichaje_espera_token")
    if isinstance(espera, dict) and float(espera.get("expira_ts", 0)) < time.time():
        nom_exp = espera.get("tecnico_nombre", "")
        st.session_state.pop("beta_fichaje_espera_token", None)
        st.session_state["fichaje_msg_info"] = f"⏱️ Tiempo de espera de token expirado para **{nom_exp}**."
        espera = None

    # Procesar lectura recién llegada desde cualquier página vía JS global
    if raw_rfid_bridge and "||" in raw_rfid_bridge:
        sig_rf, uid_rf = raw_rfid_bridge.split("||", 1)
        uid_rf = uid_rf.strip()
        if sig_rf and uid_rf and sig_rf != st.session_state.get("rfid_last_global_sig"):
            st.session_state["rfid_last_global_sig"] = sig_rf
            procesar_lectura_rfid_taller(
                db_module=db_module,
                uid_raw=uid_rf,
                user=user,
                cfg=cfg,
                modo_taller_on=modo_taller_on,
                origen="RFID Global",
            )
            st.rerun()

    # Inyectar/actualizar listener JS persistente en window.parent
    espera = st.session_state.get("beta_fichaje_espera_token")
    awaiting_on = isinstance(espera, dict)
    awaiting_lbl = (
        f"💳 Pasa el token de {espera['tecnico_nombre']} ({espera['accion'].upper()})"
        if awaiting_on else ""
    )
    _inject_rfid_global_listener_js(True, awaiting_token=awaiting_on, awaiting_label=awaiting_lbl)

    # Reproducir timbre y voz de confirmación de BETA en cualquier página
    chime_p = st.session_state.pop("fichaje_chime", None)
    if chime_p:
        _play_chime_fichaje(chime_p[0], chime_p[1])
    _reproducir_voz_fichaje_si_pendiente(db_module, cfg=cfg)

    # Banner prioritario global cuando BETA está esperando el token del técnico (visible en TODA página)
    if awaiting_on:
        seg_rest = max(1, int(round(float(espera.get("expira_ts", time.time())) - time.time())))
        acc_up = str(espera.get("accion", "entrada")).upper()
        acc_col = "#047857" if acc_up == "ENTRADA" else "#1d4ed8"
        acc_bg = "#ecfdf5" if acc_up == "ENTRADA" else "#eff6ff"
        acc_bdr = "#34d399" if acc_up == "ENTRADA" else "#60a5fa"
        with st.container(border=True):
            ew1, ew2 = st.columns([3.5, 0.9], vertical_alignment="center")
            ew1.markdown(
                f'<div style="background:{acc_bg}; border-left:5px solid {acc_col}; border:1px solid {acc_bdr}; '
                f'border-radius:10px; padding:10px 14px; color:#0f172a;">'
                f'<div style="font-size:1.0rem; font-weight:900; color:{acc_col};">💳 BETA esperando token RFID — {acc_up}</div>'
                f'<div style="font-size:0.9rem; margin-top:2px;"><b>{html.escape(espera["tecnico_nombre"])}</b>, acerca tu llavero o tarjeta al lector USB ahora '
                f'<span style="color:#475569;">(sin hacer clic en ningún campo • ventana activa ~{seg_rest}s)</span>.</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if ew2.button("✖️ Cancelar", use_container_width=True, key="btn_beta_wait_rfid_cancel"):
                st.session_state.pop("beta_fichaje_espera_token", None)
                st.session_state["fichaje_msg_info"] = "✖️ Espera de token RFID cancelada."
                st.rerun()

    # Mostrar banners de confirmación y resultado de fichaje en la página actual únicamente cuando exista una lectura RFID activa
    if True:
        if st.session_state.get("fichaje_msg_ok"):
            st.success(st.session_state.pop("fichaje_msg_ok"))
        if st.session_state.get("fichaje_msg_warn"):
            st.warning(st.session_state.pop("fichaje_msg_warn"))
        if st.session_state.get("fichaje_msg_info"):
            st.info(st.session_state.pop("fichaje_msg_info"))

        pend = st.session_state.get("fichaje_pendiente")
        if pend:
            tiene_ab = bool(pend.get("tiene_abierto"))
            sug = pend.get("sugerencia", "salida" if tiene_ab else "entrada")
            est_desc = (
                f"tienes turno abierto hoy desde las **{pend.get('hora_entrada_abierta', '')}**"
                if tiene_ab else
                "no tienes entrada abierta en este momento"
            )
            with st.container(border=True):
                st.info(
                    f"💳 **Fichaje RFID detectado — {pend['tecnico_nombre']}** ({pend['metodo']}) — {est_desc}.  \n"
                    f"¿Este marcaje corresponde a **Entrada** o **Salida**? Pulsa un botón o di **«Beta, confirmar {sug}»**."
                )
                gc1, gc2, gc3 = st.columns([1.2, 1.2, 0.8])
                if gc1.button(
                    "✅ Confirmar Entrada",
                    type="primary" if sug == "entrada" else "secondary",
                    use_container_width=True,
                    key="btn_fch_glb_ent",
                ):
                    ejecutar_confirmacion_fichaje(db_module, "entrada")
                    st.rerun()
                if gc2.button(
                    "🚪 Confirmar Salida",
                    type="primary" if sug == "salida" else "secondary",
                    use_container_width=True,
                    key="btn_fch_glb_sal",
                ):
                    ejecutar_confirmacion_fichaje(db_module, "salida")
                    st.rerun()
                if gc3.button("✖️ Cancelar", use_container_width=True, key="btn_fch_glb_can"):
                    ejecutar_confirmacion_fichaje(db_module, "cancelar")
                    st.rerun()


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
        if not origen_lbl:
            st.session_state["fichaje_beta_speak"] = {"texto": msg, "nonce": f"sp_{nonce}"}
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
            f'<span style="font-size:0.76rem; color:#64748b; font-weight:600;">• Estación autorizada: {html.escape(estacion_lbl)}</span> '
            f'<span style="background:#e0f2fe; color:#0369a1; border:1px solid #7dd3fc; padding:1px 8px; border-radius:999px; font-size:0.71rem; font-weight:700;">📡 Lector global sin clic activo</span></div>'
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
                    "💳 Lector RFID USB — pasa tu token en cualquier página sin hacer clic (o escribe/pasa aquí)",
                    placeholder="Pasa el token directamente o di «Beta, entrada/salida de [Nombre]»...",
                    key="inp_rfid_taller",
                )
                sub_rfid = rf2.form_submit_button("📡 Leer", type="primary", use_container_width=True)
                if sub_rfid:
                    procesar_lectura_rfid_taller(
                        db_module=db_module,
                        uid_raw=uid_in,
                        user=user,
                        cfg=cfg,
                        modo_taller_on=modo_taller_on,
                        origen="RFID",
                    )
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
