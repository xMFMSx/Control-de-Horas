import streamlit as st
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import pandas as pd
import base64
import hmac
import hashlib
import re
from datetime import datetime, date, time, timedelta
import time as time_lib
import urllib.parse
import json
from io import BytesIO
import os

try:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    REPORTLAB_DISPONIBLE = True
except ImportError:
    REPORTLAB_DISPONIBLE = False

try:
    import openpyxl
    OPENPYXL_DISPONIBLE = True
except ImportError:
    OPENPYXL_DISPONIBLE = False

st.set_page_config(
    page_title="Control de Horas",
    page_icon="⏱️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================================
# PALETA DE COLORES VIVOS Y PINTADO QUIRÚRGICO EN HOJA MENSUAL
# ==========================================================
COLORES_OBRAS_APP = {
    "L1": {"red": 0.60, "green": 0.85, "blue": 0.60},
    "L2": {"red": 0.40, "green": 0.80, "blue": 0.50},
    "L3": {"red": 0.20, "green": 0.70, "blue": 0.60},
    "L4": {"red": 0.30, "green": 0.60, "blue": 0.95},
    "L5": {"red": 0.60, "green": 0.50, "blue": 0.95},
    "L6": {"red": 0.40, "green": 0.50, "blue": 0.90},
    "L7": {"red": 0.98, "green": 0.60, "blue": 0.30},
    "L8": {"red": 0.95, "green": 0.40, "blue": 0.40},
    "L9": {"red": 0.95, "green": 0.40, "blue": 0.70},
    "L10": {"red": 0.80, "green": 0.30, "blue": 0.80},
    "L11": {"red": 1.00, "green": 0.75, "blue": 0.20},
    "M": {"red": 0.80, "green": 0.40, "blue": 0.80},
    "MONTESSORI": {"red": 0.80, "green": 0.40, "blue": 0.80},
    "MN": {"red": 0.20, "green": 0.80, "blue": 0.70},
    "MAULE NORTE": {"red": 0.20, "green": 0.80, "blue": 0.70},
    "SC": {"red": 0.30, "green": 0.85, "blue": 0.85},
    "SAN CARLOS": {"red": 0.30, "green": 0.85, "blue": 0.85},
    "C": {"red": 0.95, "green": 0.30, "blue": 0.30},
    "CURANIPE": {"red": 0.95, "green": 0.30, "blue": 0.30},
    "VI": {"red": 0.90, "green": 0.80, "blue": 0.20},
    "VICHUQUEN": {"red": 0.90, "green": 0.80, "blue": 0.20},
    "O": {"red": 0.65, "green": 0.65, "blue": 0.65},
    "OSORNO": {"red": 0.65, "green": 0.65, "blue": 0.65},
    "OC": {"red": 0.20, "green": 0.85, "blue": 0.95},
    "OFICINA CENTRAL": {"red": 0.20, "green": 0.85, "blue": 0.95},
    "EL1": {"red": 0.95, "green": 0.90, "blue": 0.30},
    "EDIFICIO LOS LEONES 1": {"red": 0.95, "green": 0.90, "blue": 0.30},
    "EL2": {"red": 0.75, "green": 0.55, "blue": 0.40},
    "EDIFICIO LOS LEONES 2": {"red": 0.75, "green": 0.55, "blue": 0.40},
    "Y": {"red": 0.55, "green": 0.40, "blue": 0.85},
    "YUNGAY": {"red": 0.55, "green": 0.40, "blue": 0.85},
    "11 OT": {"red": 0.60, "green": 0.60, "blue": 0.60},
    "11 ORIENTE": {"red": 0.60, "green": 0.60, "blue": 0.60},
    "PERMISO": {"red": 0.80, "green": 0.80, "blue": 0.80},
    "P": {"red": 0.80, "green": 0.80, "blue": 0.80},
    "VACACIONES": {"red": 1.00, "green": 0.95, "blue": 0.40},
    "V": {"red": 1.00, "green": 0.95, "blue": 0.40},
    "LICENCIA": {"red": 0.95, "green": 0.50, "blue": 0.50},
}

DICCIONARIO_SIGLAS = {
    "MONTESSORI": "M",
    "SAN CARLOS": "SC",
    "CURANIPE": "C",
    "VICHUQUEN": "VI",
    "OSORNO": "O",
    "OFICINA CENTRAL": "OC",
    "EDIFICIO LOS LEONES 1": "EL1",
    "EDIFICIO LOS LEONES 2": "EL2",
    "YUNGAY": "Y",
    "MAULE NORTE": "MN",
    "11 ORIENTE": "11 Ot",
    "LOTE 1": "L1", "LOTE 2": "L2", "LOTE 3": "L3", "LOTE 4": "L4",
    "LOTE 5": "L5", "LOTE 6": "L6", "LOTE 7": "L7", "L8": "L8", "LOTE 8": "L8",
    "LOTE 9": "L9", "LOTE 10": "L10", "LOTE 11": "L11",
    "PERMISO": "P",
    "VACACIONES": "V",
    "LICENCIA": "LICENCIA",
    "NO TRABAJA": "NO TRABAJA"
}

MESES_ES = {
    1: "ENERO", 2: "FEBRERO", 3: "MARZO", 4: "ABRIL",
    5: "MAYO", 6: "JUNIO", 7: "JULIO", 8: "AGOSTO",
    9: "SEPTIEMBRE", 10: "OCTUBRE", 11: "NOVIEMBRE", 12: "DICIEMBRE"
}

FERIADOS = [
    "2026-12-08",
    "2026-12-25",
    "2027-01-01"
]

OBRAS_ESPECIALES = ["PERMISO", "NO TRABAJA", "VACACIONES", "LICENCIA"]

def normalizar_hora_salida_24(valor_texto: str):
    if not valor_texto:
        return None
    s = str(valor_texto).strip()
    if not s:
        return None
    if s in ("24", "24:0", "24:00", "24:00:00", "2400"):
        return "24:00"
    if re.match(r"^\d{3,4}$", s):
        s_pad = s.zfill(4)
        hh = int(s_pad[:2])
        mm = int(s_pad[2:])
    else:
        m = re.match(r"^(\d{1,2}):(\d{2})(?::\d{2})?$", s)
        if not m:
            return None
        hh = int(m.group(1))
        mm = int(m.group(2))
    if hh == 24 and mm == 0:
        return "24:00"
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return f"{hh:02d}:{mm:02d}"
    return None

def aplicar_filtro_numerico_hora_salida():
    """Bloquea letras y caracteres no numéricos en el input de Salida y permite formato 24h (00:00 a 24:00)."""
    st.components.v1.html("""
        <script>
        (function() {
            const doc = window.parent.document;
            if (!doc || !doc.defaultView) return;
            if (doc.defaultView.__filtroHora24Version === 3) return;
            doc.defaultView.__filtroHora24Version = 3;

            const nativeInputValueSetter = Object.getOwnPropertyDescriptor(
                window.HTMLInputElement.prototype, "value"
            ).set;

            function esInputSalida(target) {
                if (!target || target.tagName !== "INPUT") return false;
                const ph = (target.getAttribute("placeholder") || "").toLowerCase();
                const ariaLabel = (target.getAttribute("aria-label") || "").toLowerCase();
                if (ph === "hh:mm" || ariaLabel === "salida") return true;
                const wrap = target.closest('[data-testid="stTextInput"]');
                if (wrap) {
                    const lbl = wrap.querySelector("label");
                    if (lbl && lbl.textContent.trim().toLowerCase() === "salida") return true;
                }
                return false;
            }

            function limpiarValorHora(val, esBorrado) {
                let soloNumsYDosPuntos = val.replace(/[^0-9:]/g, "");
                if (soloNumsYDosPuntos.includes(":")) {
                    const partes = soloNumsYDosPuntos.split(":");
                    const hh = partes[0].slice(0, 2);
                    const mm = partes.slice(1).join("").slice(0, 2);
                    if (esBorrado && mm === "" && !val.endsWith(":")) {
                        return hh;
                    }
                    return hh + ":" + mm;
                }
                const digitos = soloNumsYDosPuntos.slice(0, 4);
                if (digitos.length > 2) {
                    return digitos.slice(0, 2) + ":" + digitos.slice(2);
                }
                if (digitos.length === 2 && !esBorrado) {
                    return digitos + ":";
                }
                return digitos;
            }

            function aplicarValor(target, nuevoVal) {
                if (target.value !== nuevoVal) {
                    nativeInputValueSetter.call(target, nuevoVal);
                    target.dispatchEvent(new Event("input", { bubbles: true }));
                }
            }

            doc.addEventListener("focusin", function(e) {
                if (esInputSalida(e.target)) {
                    e.target.setAttribute("inputmode", "numeric");
                    e.target.setAttribute("pattern", "[0-9:]*");
                }
            }, true);

            doc.addEventListener("input", function(e) {
                if (doc.defaultView.__filtroHora24Version !== 3) return;
                const target = e.target;
                if (!esInputSalida(target)) return;
                const esBorrado = (e.inputType || "").startsWith("delete");
                aplicarValor(target, limpiarValorHora(target.value, esBorrado));
            }, true);

            doc.addEventListener("blur", function(e) {
                if (doc.defaultView.__filtroHora24Version !== 3) return;
                const target = e.target;
                if (!esInputSalida(target)) return;
                const limpio = limpiarValorHora(target.value, false);
                if (limpio && !limpio.includes(":") && limpio.length >= 3) {
                    aplicarValor(target, limpio.slice(0, 2) + ":" + limpio.slice(2, 4));
                }
            }, true);

            doc.addEventListener("keydown", function(e) {
                if (doc.defaultView.__filtroHora24Version !== 3) return;
                const target = e.target;
                if (!esInputSalida(target)) return;
                const teclasPermitidas = [
                    "Backspace", "Delete", "Tab", "Escape", "Enter",
                    "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown",
                    "Home", "End", ":"
                ];
                if (e.ctrlKey || e.metaKey || e.altKey) return;
                if (teclasPermitidas.includes(e.key)) return;
                if (!/^[0-9]$/.test(e.key)) {
                    e.preventDefault();
                }
            }, true);
        })();
        </script>
    """, height=0)

def obtener_sigla_obra(nombre_obra):
    if not nombre_obra:
        return ""
    limpio = str(nombre_obra).strip().upper()
    return DICCIONARIO_SIGLAS.get(limpio, str(nombre_obra).strip())

def obtener_hoja_resumen_mensual(libro, mes_num=12):
    nombre_mes = MESES_ES.get(mes_num, "DICIEMBRE")
    for candidato in [nombre_mes, "DICIEMBRE", "NOVIEMBRE", "OCTUBRE"]:
        try:
            return libro.worksheet(candidato)
        except Exception:
            continue
    return None

def actualizar_celda_mes_resumen(nombre_trabajador, num_dia, obra_asignada, mes_num=12):
    try:
        libro = conectar_libro()
        hoja_mes = obtener_hoja_resumen_mensual(libro, mes_num)
        if not hoja_mes:
            return
        valores_mes = hoja_mes.get_all_values()
        if not valores_mes:
            return
            
        row_target = -1
        for idx, fila in enumerate(valores_mes):
            if len(fila) > 0 and str(fila[0]).strip().upper() == str(nombre_trabajador).strip().upper():
                row_target = idx + 1
                break
        if row_target == -1:
            return

        cabecera_dias = valores_mes[0]
        col_target_1idx = -1
        for col_idx, val_cab in enumerate(cabecera_dias):
            if str(val_cab).strip() == str(num_dia).strip():
                col_target_1idx = col_idx + 1
                break
        if col_target_1idx == -1:
            return

        sigla_corta = obtener_sigla_obra(obra_asignada) if obra_asignada else ""
        color_rgb = COLORES_OBRAS_APP.get(sigla_corta.upper())
        if not color_rgb and obra_asignada:
            color_rgb = COLORES_OBRAS_APP.get(str(obra_asignada).strip().upper())
        if not color_rgb or not obra_asignada:
            color_rgb = {"red": 1.0, "green": 1.0, "blue": 1.0}

        numeric_sheet_id = int(hoja_mes._properties.get("sheetId", 0))
        letra_col = gspread.utils.rowcol_to_a1(row_target, col_target_1idx)
        hoja_mes.update(letra_col, [[sigla_corta]], value_input_option="USER_ENTERED")

        libro.batch_update({
            "requests": [{
                "repeatCell": {
                    "range": {
                        "sheetId": numeric_sheet_id,
                        "startRowIndex": row_target - 1,
                        "endRowIndex": row_target,
                        "startColumnIndex": col_target_1idx - 1,
                        "endColumnIndex": col_target_1idx
                    },
                    "cell": {
                        "userEnteredFormat": {
                            "backgroundColor": color_rgb
                        }
                    },
                    "fields": "userEnteredFormat.backgroundColor"
                }
            }]
        })
    except Exception as e:
        print(f"Error actualizando celda en hoja mensual: {e}")

# ==========================================================
# FONDO DE PANTALLA PERSONALIZADO (BASE64)
# ==========================================================
@st.cache_data(show_spinner=False)
def _cargar_fondo_b64(nombre_archivo):
    if os.path.exists(nombre_archivo):
        with open(nombre_archivo, "rb") as f:
            return base64.b64encode(f.read()).decode()
    return None

def aplicar_fondo(nombre_archivo):
    datos_b64 = _cargar_fondo_b64(nombre_archivo)
    if datos_b64:
        st.markdown(f"""
            <style>
            .stApp {{
                background-image: url("data:image/png;base64,{datos_b64}") !important;
                background-attachment: fixed !important;
                background-size: cover !important;
                background-position: center !important;
                background-repeat: no-repeat !important;
            }}
            div[data-testid="stForm"] {{
                background-color: rgba(22, 25, 34, 0.88) !important;
                backdrop-filter: blur(8px) !important;
                -webkit-backdrop-filter: blur(8px) !important;
            }}
            </style>
        """, unsafe_allow_html=True)

aplicar_fondo("fondo_app.png")

# ==========================================================
# GESTIÓN DE TEMA (MODO OSCURO FIJO PERMANENTE)
# ==========================================================
st.session_state["tema_actual"] = "oscuro"

st.markdown("""<style>
:root {
    --bg-principal: transparent;
    --bg-contenedor: #1a1e29;
    --bg-tarjeta: #161922;
    --bg-encabezado: #222634;
    --borde: #2e3547;
    --borde-tenue: #353b4d;
    --texto-principal: #ffffff;
    --texto-secundario: #a3adc2;
    --color-acento: #ff4b4b;
    --fila-alt: #1f2430;
}

html {
    zoom: 80% !important;
}

header[data-testid="stHeader"] { display: none !important; }
#MainMenu { visibility: hidden !important; }
div[data-testid="stToolbar"] { visibility: hidden !important; }
footer { visibility: hidden !important; }
div[data-testid="stDecoration"] { display: none !important; }

footer,
[data-testid="stStatusWidget"],
[data-testid="manage-app-button"],
.viewerBadge_container__r5tak,
.viewerBadge_link__qRIco,
div[class*="viewerBadge_"],
div[class*="ProfileBadge_"],
iframe[title="streamlit_share_badge"],
div[data-testid="stToast"] {
    display: none !important;
    visibility: hidden !important;
}

#root > div:nth-child(1) > div > div > div > div > section ~ div {
    display: none !important;
    visibility: hidden !important;
}

html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main, div, section {
    scrollbar-width: none !important;
    -ms-overflow-style: none !important;
}

::-webkit-scrollbar {
    width: 0px !important;
    height: 0px !important;
    background: transparent !important;
}
::-webkit-scrollbar-thumb {
    background: transparent !important;
    border: none !important;
}
::-webkit-scrollbar-track {
    background: transparent !important;
}

html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main {
    overflow-y: auto !important;
    overflow-x: hidden !important;
    height: auto !important;
    min-height: 100% !important;
    background-color: var(--bg-principal) !important;
    color: var(--texto-principal) !important;
}

.block-container { 
    max-width: 96% !important; 
    padding: 1.2rem !important; 
    padding-right: 28px !important; 
    padding-bottom: 25rem !important; 
    overflow-x: hidden !important;
    box-sizing: border-box !important;
}

div[data-testid="InputInstructions"] {
    font-size: 0 !important;
}
div[data-testid="InputInstructions"]::after {
    content: "Presiona Enter para enviar" !important;
    font-size: 0.72rem !important;
    color: var(--texto-secundario) !important;
    opacity: 0.8 !important;
}

.stApp:has(.login-wrapper) .block-container {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
}
.login-wrapper {
    display: flex;
    flex-direction: column;
    width: 100%;
    margin-top: 307px !important;
}
.login-wrapper div[data-testid="stForm"] {
    width: 100% !important;
    max-width: 440px !important;
    margin: 0 auto !important;
}
.login-wrapper div[data-testid="stFormSubmitButton"] > button {
    width: 100% !important;
}

div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    margin-bottom: 1rem !important;
    padding-right: 14px !important;
}

@media (max-width: 9999px) {
    div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) {
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        align-items: center !important;
    }
    div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) > div[data-testid="column"] {
        min-width: 0 !important;
        box-sizing: border-box !important;
    }
    div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) > div[data-testid="column"]:first-child {
        flex: 1 1 auto !important;
        width: calc(100% - 48px) !important;
        max-width: calc(100% - 48px) !important;
        min-width: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) > div[data-testid="column"]:last-child {
        flex: 0 0 40px !important;
        width: 40px !important;
        max-width: 40px !important;
        min-width: 40px !important;
        display: flex !important;
        justify-content: flex-end !important;
        position: relative !important;
    }
}

div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) [data-testid="stPopover"] {
    width: 100% !important;
    display: flex !important;
    justify-content: flex-end !important;
    position: relative !important;
}

div[data-testid="stHorizontalBlock"]:has([data-testid="stPopover"]) [data-testid="stPopover"] > button {
    width: 100% !important;
    min-height: 36px !important;
    height: 36px !important;
    background-color: var(--bg-contenedor) !important;
    border: 1px solid var(--borde) !important;
    color: var(--texto-principal) !important;
    border-radius: 8px !important;
    padding: 0 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}

div[data-testid="stPopoverBody"] {
    right: 0px !important;
    left: auto !important;
    transform: translateY(50px) !important;
    box-shadow: 0px 8px 24px rgba(0, 0, 0, 0.4) !important;
    background-color: var(--bg-tarjeta) !important;
    border: 1px solid var(--borde) !important;
    color: var(--texto-principal) !important;
}

div[data-testid="stSegmentedControl"],
div[data-testid="stPills"] {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    width: 100% !important;
    gap: 8px !important;
}

div[data-testid="stSegmentedControl"] > div,
div[data-testid="stPills"] > div {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    width: 100% !important;
    gap: 8px !important;
}

div[data-testid="stSegmentedControl"] button,
div[data-testid="stPills"] button {
    flex: 1 1 50% !important;
    width: 50% !important;
    min-width: 0 !important;
    background-color: var(--bg-contenedor) !important;
    border: 1px solid var(--borde) !important;
    color: var(--texto-principal) !important;
    font-weight: 700 !important;
    font-size: clamp(0.70rem, 2vw, 0.82rem) !important;
    padding: 0.55rem 0.2rem !important;
    border-radius: 9999px !important;
    text-align: center !important;
    box-sizing: border-box !important;
    white-space: nowrap !important;
}

div[data-testid="stSegmentedControl"] button[aria-selected="true"],
div[data-testid="stPills"] button[aria-selected="true"] {
    background-color: var(--bg-contenedor) !important;
    border: 1.5px solid var(--color-acento) !important;
    color: var(--color-acento) !important;
}

.contenedor-tabla-6 {
    display: grid !important;
    grid-template-columns: 7% 12% 10% 13.5% 14.5% 43% !important;
    width: 100% !important;
    align-items: center !important;
    box-sizing: border-box !important;
    margin: 0 !important;
    background-color: var(--bg-contenedor);
    border: 1px solid var(--borde-tenue);
    border-top: none !important;
}

.es-encabezado-6 { 
    font-weight: 700 !important; 
    color: var(--texto-secundario) !important; 
    font-size: 0.65rem !important; 
    background-color: var(--bg-encabezado) !important;
    border: 1px solid var(--borde-tenue) !important;
    border-radius: 4px 4px 0 0;
    padding: 10px 8px !important;
    margin-bottom: -1px !important;
}

.es-datos-6 { 
    color: var(--texto-principal); 
    font-size: 0.78rem !important; 
    padding: 6px 8px !important; 
    margin-bottom: -1px !important;
}

.contenedor-tabla-6 > div {
    border-right: 1px solid var(--borde-tenue) !important;
    padding: 0 6px !important;
    display: flex !important;
    align-items: center !important;
    box-sizing: border-box !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    height: 100% !important;
}
.contenedor-tabla-6 > div:last-child { border-right: none !important; }

.fila-sabado {
    background-color: rgba(30, 58, 138, 0.45) !important;
    border-color: rgba(96, 165, 250, 0.4) !important;
}
.fila-sabado, .fila-sabado div, .fila-sabado p {
    color: #93c5fd !important;
    font-weight: 600 !important;
}

.fila-festivo {
    background-color: rgba(88, 28, 135, 0.45) !important;
    border-color: rgba(167, 139, 250, 0.4) !important;
}
.fila-festivo, .fila-festivo div, .fila-festivo p {
    color: #c4b5fd !important;
    font-weight: 600 !important;
}

div[data-testid="stMarkdownContainer"] p { 
    margin: 0 !important; 
    padding: 0 !important; 
    line-height: 1.1 !important; 
}

div[data-testid="stHorizontalBlock"]:has(.contenedor-tabla-6) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
    margin-top: -8px !important;
    margin-bottom: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(.contenedor-tabla-6) > div:first-child {
    min-width: 0 !important;
    flex: 1 1 93% !important;
    width: 93% !important;
}
div[data-testid="stHorizontalBlock"]:has(.contenedor-tabla-6) > div:last-child {
    min-width: 34px !important;
    flex: 0 0 7% !important;
    width: 7% !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
}
div[data-testid="stHorizontalBlock"]:has(.contenedor-tabla-6) > div:last-child button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 auto !important;
    min-height: 0 !important;
    height: auto !important;
    width: auto !important;
    cursor: pointer !important;
    transform: translateY(6px) !important;
}

.fila-obra-item {
    display: flex !important;
    align-items: center !important;
    justify-content: space-between !important;
    background-color: var(--bg-contenedor);
    border: 1px solid var(--borde);
    border-radius: 6px;
    padding: 6px 10px;
    margin-bottom: 6px;
}

div[data-testid="stDownloadButton"] > button {
    width: 100% !important;
    background-color: var(--bg-contenedor) !important;
    border: 1px solid var(--borde) !important;
    color: var(--texto-principal) !important;
    font-weight: 700 !important;
    font-size: 0.82rem !important;
    padding: 0.65rem !important;
    border-radius: 0.5rem !important;
}
div[data-testid="stDownloadButton"] > button:hover {
    background-color: var(--borde-tenue) !important;
    border-color: var(--color-acento) !important;
    color: var(--texto-principal) !important;
}

div[data-testid="stForm"] {
    border: 1px solid var(--borde) !important;
    border-radius: 6px !important;
    padding: 14px 18px !important;
    margin: 6px 0 !important;
}
div[data-testid="stForm"] div[data-testid="stHorizontalBlock"] {
    display: flex !important;
    flex-direction: row !important;
    margin-top: 0 !important;
    margin-bottom: 0 !important;
    gap: 14px !important;
}
div[data-testid="stForm"] div[data-testid="stHorizontalBlock"] > div {
    flex: 1 1 50% !important;
    width: 50% !important;
    min-width: 0 !important;
}
div[data-testid="stForm"] label p {
    font-size: 0.78rem !important;
    color: var(--texto-secundario) !important;
    font-weight: 600 !important;
}

div[data-testid="stHorizontalBlock"]:has(.titulo-resumen-mensual) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 8px !important;
    margin-bottom: 0.6rem !important;
    padding-right: 0 !important;
    margin-right: 0 !important;
    overflow: visible !important;
}
div[data-testid="stHorizontalBlock"]:has(.titulo-resumen-mensual) > div:first-child {
    flex: 1 1 auto !important;
    min-width: 0 !important;
}
div[data-testid="stHorizontalBlock"]:has(.titulo-resumen-mensual) > div:last-child {
    flex: 0 0 128px !important;
    width: 128px !important;
    max-width: 128px !important;
    min-width: 128px !important;
    padding: 0 !important;
    position: relative !important;
    overflow: visible !important;
}
.titulo-resumen-mensual {
    font-size: 1.35rem !important;
    font-weight: 700 !important;
    color: var(--texto-principal) !important;
    letter-spacing: 0.02em !important;
    white-space: nowrap !important;
}
div[data-testid="stHorizontalBlock"]:has(.titulo-resumen-mensual) > div:last-child > div[data-testid="stVerticalBlock"] {
    position: relative !important;
    gap: 0 !important;
    overflow: visible !important;
}
div[data-testid="stHorizontalBlock"]:has(.titulo-resumen-mensual) > div:last-child > div[data-testid="stVerticalBlock"] > div[data-testid="stElementContainer"]:first-child button {
    background-color: var(--bg-contenedor) !important;
    border: 1px solid var(--borde) !important;
    color: var(--texto-principal) !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    font-size: 0.82rem !important;
    padding: 0.30rem 0.55rem !important;
    min-height: 34px !important;
    height: 34px !important;
    width: 128px !important;
    min-width: 128px !important;
    max-width: 128px !important;
    box-sizing: border-box !important;
}
.st-key-lista_meses_anclada {
    position: absolute !important;
    top: 36px !important;
    right: 0 !important;
    left: 0 !important;
    width: 128px !important;
    min-width: 128px !important;
    max-width: 128px !important;
    box-sizing: border-box !important;
    overflow: hidden !important;
    z-index: 9999 !important;
    background-color: var(--bg-tarjeta) !important;
    border: 1px solid var(--borde) !important;
    border-radius: 8px !important;
    padding: 4px 0 !important;
    gap: 0 !important;
    box-shadow: 0px 8px 24px rgba(0, 0, 0, 0.55) !important;
}
.st-key-lista_meses_anclada [data-testid="stElementContainer"],
.st-key-lista_meses_anclada [data-testid="stButton"] {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
}
.st-key-lista_meses_anclada button,
.st-key-lista_meses_anclada [data-testid="stBaseButton-secondary"] {
    padding: 2px 8px !important;
    min-height: 30px !important;
    height: 30px !important;
    font-size: 0.80rem !important;
    width: 100% !important;
    min-width: 0 !important;
    max-width: 100% !important;
    background-color: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    color: var(--texto-principal) !important;
    box-shadow: none !important;
}
.st-key-lista_meses_anclada button:hover,
.st-key-lista_meses_anclada [data-testid="stBaseButton-secondary"]:hover {
    background-color: rgba(255, 255, 255, 0.08) !important;
    color: var(--color-acento) !important;
}
</style>""", unsafe_allow_html=True)

SECRET_KEY = "control_de_horas_firmado_token_2026"

def firmar_correo(correo: str) -> str:
    msg = correo.encode("utf-8")
    sig = hmac.new(SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{correo}|{sig}".encode("utf-8")).decode("utf-8")

def verificar_token(token: str):
    try:
        decoded = base64.urlsafe_b64decode(token.encode("utf-8")).decode("utf-8")
        correo, sig = decoded.split("|")
        esperada = hmac.new(SECRET_KEY.encode("utf-8"), correo.encode("utf-8"), hashlib.sha256).hexdigest()
        if hmac.compare_digest(sig, esperada):
            return correo
    except Exception:
        return None
    return None

@st.cache_resource(ttl=600)
def conectar_cliente():
    scope = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
    if "gcp_service_account" in st.secrets:
        cred_dict = dict(st.secrets["gcp_service_account"])
        creds = ServiceAccountCredentials.from_json_keyfile_dict(cred_dict, scope)
    else:
        creds = ServiceAccountCredentials.from_json_keyfile_name("credenciales.json", scope)
    return gspread.authorize(creds)

@st.cache_resource(ttl=600)
def conectar_libro():
    for intento in range(4):
        try:
            client = conectar_cliente()
            return client.open("APP DE HORAS")
        except Exception as e:
            if intento == 3:
                raise e
            conectar_cliente.clear()
            time_lib.sleep(1.5)

def obtener_hoja_cacheada(titulo_hoja: str):
    clave = f"ws_obj_{titulo_hoja.strip().upper()}"
    if clave in st.session_state:
        return st.session_state[clave]
    libro = conectar_libro()
    try:
        ws = libro.worksheet(titulo_hoja.strip())
    except Exception:
        ws = None
        for candidato in libro.worksheets():
            if candidato.title.strip().upper() == titulo_hoja.strip().upper():
                ws = candidato
                break
        if ws is None:
            raise gspread.exceptions.WorksheetNotFound(titulo_hoja)
    st.session_state[clave] = ws
    return ws

@st.cache_data(ttl=600, show_spinner=False)
def listar_meses_respaldados_drive(mes_actual_nombre: str, year_actual: int, mes_actual_num: int):
    try:
        client = conectar_cliente()

        resp_carpeta = client.http_client.request(
            "get",
            "https://www.googleapis.com/drive/v3/files",
            params={
                "q": "mimeType='application/vnd.google-apps.folder' and name='HORAS EXTRAS' and trashed=false",
                "pageSize": 10,
                "supportsAllDrives": True,
                "includeItemsFromAllDrives": True,
                "fields": "files(id,name)",
            },
        )
        carpetas = resp_carpeta.json().get("files", [])
        archivos = []
        for carp in carpetas:
            archivos.extend(client.list_spreadsheet_files(folder_id=carp["id"]))

        if not archivos:
            archivos = [
                f for f in client.list_spreadsheet_files()
                if any(m_nom in str(f.get("name", "")).upper() for m_nom in MESES_ES.values())
            ]

        respaldos = []
        etiquetas_vistas = set()
        mes_actual_up = mes_actual_nombre.strip().upper()

        for arch in archivos:
            nombre_arch = str(arch.get("name", "")).strip()
            nombre_up = nombre_arch.upper()
            if not nombre_arch or nombre_up == "APP DE HORAS":
                continue
            if nombre_up == mes_actual_up or nombre_up == f"{mes_actual_up} {year_actual}":
                continue

            mes_detectado = None
            for m_num, m_nom in MESES_ES.items():
                if m_nom in nombre_up:
                    mes_detectado = m_num
                    break

            m_year = re.search(r"(20\d{2})", nombre_up)
            if m_year:
                year_detectado = int(m_year.group(1))
            elif mes_detectado is not None:
                year_detectado = year_actual - 1 if mes_detectado > mes_actual_num else year_actual
            else:
                year_detectado = year_actual

            if mes_detectado is not None:
                etiqueta = MESES_ES[mes_detectado].capitalize()
                sort_key = (year_detectado, mes_detectado, arch.get("modifiedTime", ""))
            else:
                etiqueta = nombre_arch.title()
                sort_key = (0, 0, arch.get("modifiedTime", ""))

            if etiqueta.upper() in etiquetas_vistas:
                continue
            etiquetas_vistas.add(etiqueta.upper())

            respaldos.append({
                "label": etiqueta,
                "id": arch["id"],
                "name": nombre_arch,
                "year": year_detectado,
                "month": mes_detectado or mes_actual_num,
                "_sort": sort_key,
            })

        respaldos.sort(key=lambda x: x["_sort"], reverse=True)
        return respaldos[:3], None
    except Exception as e:
        return [], str(e)

@st.cache_data(ttl=600, show_spinner=False)
def cargar_datos_mes_respaldado(file_id: str, nombre_trabajador: str):
    try:
        libro_resp = conectar_cliente().open_by_key(file_id)
        try:
            resp = libro_resp.values_get(f"'{nombre_trabajador.strip()}'!A2:G45")
            return resp.get("values", [])
        except Exception:
            ws = obtener_hoja_trabajador_directa(libro_resp, nombre_trabajador)
            return ws.get("A2:G45")
    except Exception:
        return []

# ==========================================================
# PERSISTENCIA GLOBAL DEL CICLO EN GOOGLE SHEETS
# ==========================================================
@st.cache_data(ttl=1800, show_spinner=False)
def _leer_configuracion_sheets():
    default_ini = date(2026, 12, 1)
    default_fin = date(2026, 12, 31)
    try:
        libro = conectar_libro()
        try:
            resp = libro.values_get("CONFIGURACION!A1:B20")
            return resp.get("values", [])
        except Exception:
            try:
                hoja_cfg = libro.worksheet("CONFIGURACION")
                return hoja_cfg.get_all_values()
            except gspread.exceptions.WorksheetNotFound:
                hoja_cfg = libro.add_worksheet(title="CONFIGURACION", rows=10, cols=4)
                filas_init = [
                    ["CLAVE", "VALOR"],
                    ["CICLO_INICIO", default_ini.strftime("%Y-%m-%d")],
                    ["CICLO_FIN", default_fin.strftime("%Y-%m-%d")]
                ]
                hoja_cfg.update("A1:B3", filas_init, value_input_option="RAW")
                return filas_init
    except Exception:
        return []

def cargar_ciclo_global():
    default_ini = date(2026, 12, 1)
    default_fin = date(2026, 12, 31)
    registros = _leer_configuracion_sheets()
    ini_val, fin_val = None, None
    for fila in registros:
        if len(fila) >= 2:
            clave = str(fila[0]).strip().upper()
            valor = str(fila[1]).strip()
            if clave == "CICLO_INICIO":
                try:
                    ini_val = datetime.strptime(valor, "%Y-%m-%d").date()
                except Exception:
                    pass
            elif clave == "CICLO_FIN":
                try:
                    fin_val = datetime.strptime(valor, "%Y-%m-%d").date()
                except Exception:
                    pass
    if ini_val and fin_val:
        return ini_val, fin_val
    return default_ini, default_fin

def guardar_ciclo_global(f_inicio: date, f_fin: date):
    libro = conectar_libro()
    try:
        hoja_cfg = libro.worksheet("CONFIGURACION")
    except gspread.exceptions.WorksheetNotFound:
        hoja_cfg = libro.add_worksheet(title="CONFIGURACION", rows=10, cols=4)

    hoja_cfg.update("A1:B3", [
        ["CLAVE", "VALOR"],
        ["CICLO_INICIO", f_inicio.strftime("%Y-%m-%d")],
        ["CICLO_FIN", f_fin.strftime("%Y-%m-%d")]
    ], value_input_option="RAW")
    _leer_configuracion_sheets.clear()

def cargar_intercambios_dias():
    try:
        registros = _leer_configuracion_sheets()
        for fila in registros:
            if len(fila) >= 2 and str(fila[0]).strip().upper() == "INTERCAMBIOS_DIAS":
                raw = str(fila[1]).strip()
                if raw:
                    data = json.loads(raw)
                    if isinstance(data, dict):
                        return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}

def guardar_intercambios_dias(mapa_intercambios: dict):
    libro = conectar_libro()
    try:
        hoja_cfg = libro.worksheet("CONFIGURACION")
    except gspread.exceptions.WorksheetNotFound:
        hoja_cfg = libro.add_worksheet(title="CONFIGURACION", rows=10, cols=4)
        hoja_cfg.update("A1:B1", [["CLAVE", "VALOR"]], value_input_option="RAW")

    registros = hoja_cfg.get_all_values()
    fila_objetivo = None
    for idx, fila in enumerate(registros, start=1):
        if len(fila) >= 1 and str(fila[0]).strip().upper() == "INTERCAMBIOS_DIAS":
            fila_objetivo = idx
            break

    valor_json = json.dumps(mapa_intercambios, ensure_ascii=False)
    if fila_objetivo is not None:
        hoja_cfg.update(f"A{fila_objetivo}:B{fila_objetivo}", [["INTERCAMBIOS_DIAS", valor_json]], value_input_option="RAW")
    else:
        hoja_cfg.append_row(["INTERCAMBIOS_DIAS", valor_json], value_input_option="RAW")
    _leer_configuracion_sheets.clear()

def obtener_hoja_trabajador_directa(libro, nombre_trabajador):
    nom = nombre_trabajador.strip()
    try:
        return libro.worksheet(nom)
    except Exception:
        for ws in libro.worksheets():
            if ws.title.strip().upper() == nom.upper():
                return ws
        raise gspread.exceptions.WorksheetNotFound(nom)

def obtener_hoja_trabajador(nombre_trabajador: str):
    clave = f"hoja_{nombre_trabajador}"
    if clave in st.session_state:
        return st.session_state[clave]
    try:
        libro = conectar_libro()
        hoja = obtener_hoja_trabajador_directa(libro, nombre_trabajador)
    except Exception:
        conectar_libro.clear()
        libro = conectar_libro()
        hoja = obtener_hoja_trabajador_directa(libro, nombre_trabajador)
    st.session_state[clave] = hoja
    return hoja

def _normalizar_rol(rol_txt: str, nombre: str) -> str:
    r = (rol_txt or "").strip().lower()
    if r == "admin" or "manuel" in (nombre or "").lower():
        return "admin"
    if r == "practicante":
        return "practicante"
    return "trabajador"

def calcular_minutos_practicante(entrada_str: str, salida_str: str, obra_str: str = "") -> int:
    """Calcula minutos trabajados de un practicante descontando 1 hora (60 min) de colación en jornada normal."""
    if not entrada_str or not salida_str or entrada_str.strip() in ["-", "None"] or salida_str.strip() in ["-", "None"]:
        return 0
    if obra_str and obra_str.strip().upper() in OBRAS_ESPECIALES:
        return 0

    def _a_mins(txt: str):
        t = str(txt).strip()
        if ":" in t:
            p = t.split(":")
            try:
                return int(p[0]) * 60 + int(p[1])
            except Exception:
                return None
        try:
            return int(float(t.replace(",", ".")) * 60)
        except Exception:
            return None

    m_ent = _a_mins(entrada_str)
    m_sal = _a_mins(salida_str)
    if m_ent is None or m_sal is None or m_sal <= m_ent:
        return 0
    duracion = m_sal - m_ent
    return (duracion - 60) if duracion > 300 else duracion

@st.cache_data(ttl=1800, show_spinner=False)
def cargar_trabajadores():
    try:
        libro = conectar_libro()
        try:
            filas = libro.values_get("TRABAJADORES!A2:E100").get("values", [])
        except Exception:
            hoja_t = libro.worksheet("TRABAJADORES")
            filas = hoja_t.get_all_values()[1:]
        usuarios = {}
        for r in filas:
            if len(r) >= 2 and r[0].strip() and r[1].strip():
                nombre = r[0].strip()
                correo = r[1].strip().lower()
                rol_txt = r[3].strip().lower() if len(r) > 3 and r[3].strip() else ""
                rol = _normalizar_rol(rol_txt, nombre)
                horas_prev_min = extrae_minutos_texto(r[4]) if len(r) > 4 and str(r[4]).strip() else 0
                usuarios[correo] = {
                    "nombre": nombre,
                    "rol": rol,
                    "horas_previas_min": horas_prev_min,
                }
        return usuarios
    except Exception:
        return {}

# ==========================================================
# GESTIÓN DE OBRAS: LISTA COMPLETA + GUARDADO BATCH SIN [429]
# ==========================================================
@st.cache_data(ttl=1800, show_spinner=False)
def _leer_obras_desde_sheets():
    default_obras = [
        {"fila_idx": 2, "codigo": "1", "nombre": "Lote 1", "activa": True},
        {"fila_idx": 3, "codigo": "2", "nombre": "Lote 4", "activa": True},
        {"fila_idx": 4, "codigo": "3", "nombre": "Lote 11", "activa": True},
        {"fila_idx": 5, "codigo": "4", "nombre": "Montessori", "activa": True},
    ]
    try:
        libro = conectar_libro()
        try:
            todas = libro.values_get("OBRAS!A1:C100").get("values", [])
        except Exception:
            hoja_o = obtener_hoja_cacheada("OBRAS")
            todas = hoja_o.get_all_values()
        if len(todas) <= 1:
            return default_obras

        encabezado = [str(c).strip().upper() for c in todas[0]]
        col_activa_idx = encabezado.index("ACTIVA") if "ACTIVA" in encabezado else 2

        resultado = []
        vistas = set()
        for idx, r in enumerate(todas[1:], start=2):
            codigo_txt = str(r[0]).strip() if len(r) > 0 else str(idx - 1)
            nombre_obra = ""
            if len(r) > 1 and str(r[1]).strip():
                nombre_obra = str(r[1]).strip()
            elif codigo_txt and codigo_txt.upper() not in vistas:
                nombre_obra = codigo_txt

            if not nombre_obra or nombre_obra.upper() in vistas:
                continue

            vistas.add(nombre_obra.upper())
            estado_raw = str(r[col_activa_idx]).strip().upper() if len(r) > col_activa_idx else ""
            activa = estado_raw not in ["NO", "FALSE", "0", "INACTIVA", "OFF"]

            resultado.append({
                "fila_idx": idx,
                "codigo": codigo_txt,
                "nombre": nombre_obra,
                "activa": activa,
            })

        return resultado if resultado else default_obras
    except Exception:
        return default_obras

def obtener_detalle_obras(forzar_recarga=False):
    if forzar_recarga:
        _leer_obras_desde_sheets.clear()
    if forzar_recarga or "detalle_obras_cache" not in st.session_state:
        st.session_state["detalle_obras_cache"] = _leer_obras_desde_sheets()
    return st.session_state["detalle_obras_cache"]

def cargar_obras(solo_activas=True):
    detalles = obtener_detalle_obras()
    obras_base = [
        d["nombre"] for d in detalles
        if (not solo_activas) or d["activa"]
    ]
    if not obras_base and not solo_activas:
        obras_base = ["Lote 1", "Lote 4", "Lote 11", "Montessori"]

    lista_final = list(obras_base)
    for opc in OBRAS_ESPECIALES:
        if not any(o.upper() == opc for o in lista_final):
            lista_final.append(opc)
    return lista_final

def sincronizar_todas_las_obras_a_sheets(lista_obras_detalle):
    hoja_o = obtener_hoja_cacheada("OBRAS")
    encabezado = [str(c).strip().upper() for c in hoja_o.row_values(1)]
    col_activa_1idx = (encabezado.index("ACTIVA") + 1) if "ACTIVA" in encabezado else 3

    if not encabezado:
        hoja_o.update("A1:C1", [["ID", "OBRA", "ACTIVA"]], value_input_option="RAW")
        col_activa_1idx = 3
    elif "ACTIVA" not in encabezado:
        hoja_o.update_cell(1, col_activa_1idx, "ACTIVA")

    letra_col_act = gspread.utils.rowcol_to_a1(1, col_activa_1idx)[0]
    actualizaciones = []
    for item in lista_obras_detalle:
        f_idx = item["fila_idx"]
        actualizaciones.append({
            "range": f"B{f_idx}:B{f_idx}",
            "values": [[item["nombre"].strip()]]
        })
        actualizaciones.append({
            "range": f"{letra_col_act}{f_idx}:{letra_col_act}{f_idx}",
            "values": [["SI" if item["activa"] else "NO"]]
        })

    if actualizaciones:
        hoja_o.batch_update(actualizaciones, value_input_option="RAW")

@st.cache_data(ttl=300, show_spinner=False)
def obtener_resumen_individual_optimizado(nombres_tupla):
    libro = conectar_libro()
    mapa_datos = {}
    
    for nom in nombres_tupla:
        try:
            ws = obtener_hoja_trabajador_directa(libro, nom)
            filas = ws.get("A2:G35")
            mapa_datos[nom] = filas
        except gspread.exceptions.APIError:
            time_lib.sleep(1.2)
            try:
                ws = obtener_hoja_trabajador_directa(libro, nom)
                mapa_datos[nom] = ws.get("A2:G35")
            except Exception:
                mapa_datos[nom] = []
        except Exception:
            mapa_datos[nom] = []
        time_lib.sleep(0.08)
        
    return mapa_datos

DIAS_MAP = {
    0: "LUNES", 1: "MARTES", 2: "MIÉRCOLES", 3: "JUEVES",
    4: "VIERNES", 5: "SÁBADO", 6: "DOMINGO"
}

def minutos_a_hora_str(total_minutos: int) -> str:
    h = int(total_minutos // 60)
    m = int(total_minutos % 60)
    return f"{h:02d}:{m:02d} hrs"

def minutos_a_hora_corta(total_minutos: int) -> str:
    h = int(total_minutos // 60)
    m = int(total_minutos % 60)
    return f"{h:02d}:{m:02d}"

def extrae_minutos_texto(t):
    if not t: return 0
    t = str(t).strip()
    if not t or t in ["-", "None"]: return 0
    if ":" in t:
        p = t.split(":")
        try:
            mins_str = p[1].split()[0]
            return int(float(p[0])) * 60 + int(float(mins_str))
        except Exception:
            return 0
    try:
        return int(round(float(t.replace(",", ".")) * 60))
    except Exception:
        return 0

def fila_segun_dia(dia: int) -> int:
    return 1 + dia

def str_a_time(texto: str):
    if not texto or texto in ["-", "None", ""]:
        return None
    try:
        t = str(texto).strip()
        if t.startswith("24:00"):
            return time(0, 0)
        if ":" in t:
            p = t.split(":")
            h = int(p[0])
            m = int(p[1])
            if h == 24 and m == 0:
                return time(0, 0)
            return time(h, m)
        val = int(float(t.replace(",", ".")))
        if val == 24:
            return time(0, 0)
        return time(val, 0)
    except Exception:
        return None

def formatear_hora_salida(t_sal: time) -> str:
    """Convierte 00:00 en salida a '24:00' para que Google Sheets lo tome como fin del día."""
    if t_sal.hour == 0 and t_sal.minute == 0:
        return "24:00"
    return t_sal.strftime("%H:%M")

@st.cache_data(ttl=60, show_spinner=False)
def _cargar_registros_auth():
    libro = conectar_libro()
    hoja_t = libro.worksheet("TRABAJADORES")
    return hoja_t.get_all_values()[1:]

def validar_usuario(correo_ingresado, password_ingresada):
    try:
        registros = _cargar_registros_auth()
        correo_limpio = (correo_ingresado or "").strip().lower()
        for fila in registros:
            if len(fila) < 3: continue
            nombre = fila[0].strip()
            correo_db = fila[1].strip()
            password_db = fila[2].strip()
            rol_txt = fila[3].strip().lower() if len(fila) > 3 and fila[3].strip() else ""
            rol = _normalizar_rol(rol_txt, nombre)
            if correo_limpio == correo_db.lower() and password_ingresada == password_db:
                return True, nombre, rol
        return False, None, None
    except Exception:
        return False, None, None

def generar_excel_mes(libro_actual, usuarios_dict, fechas_ciclo):
    if not OPENPYXL_DISPONIBLE:
        return None
    output = BytesIO()
    dias_validos_ciclo = {f.day for f in fechas_ciclo}
    resumen_data = []
    hojas_trabajadores = []

    for correo_u, datos_u in usuarios_dict.items():
        nom = datos_u["nombre"]
        try:
            h_trab = obtener_hoja_trabajador_directa(libro_actual, nom)
            vals = h_trab.get_all_values()[1:]
            thn, thr = 0, 0
            registros = []
            for idx, r in enumerate(vals):
                if any("TOTAL" in str(x).upper() for x in r):
                    continue
                txt_d = str(r[1]).strip() if len(r) > 1 else ""
                n_dia = int(txt_d) if txt_d.isdigit() else None
                if n_dia not in dias_validos_ciclo:
                    continue
                try: thn += extrae_minutos_texto(r[4] if len(r) > 4 else "")
                except Exception: pass
                try: thr += extrae_minutos_texto(r[5] if len(r) > 5 else "")
                except Exception: pass
                registros.append({
                    "DÍA": r[1] if len(r) > 1 else "",
                    "ENTRADA": r[2] if len(r) > 2 else "",
                    "SALIDA": r[3] if len(r) > 3 else "",
                    "H.NORMAL": r[4] if len(r) > 4 else "",
                    "H.RECARGO": r[5] if len(r) > 5 else "",
                    "OBRA": r[6] if len(r) > 6 else ""
                })

            resumen_data.append({
                "Trabajador": nom,
                "Total Horas Extras": minutos_a_hora_str(thn),
                "Total Horas Recargo": minutos_a_hora_str(thr)
            })
            hojas_trabajadores.append((nom, registros))
        except Exception:
            pass
        time_lib.sleep(0.08)

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_resumen = pd.DataFrame(resumen_data)
        df_resumen.to_excel(writer, sheet_name="RESUMEN GENERAL", index=False)

        pestanas_usadas = {"RESUMEN GENERAL"}
        for nom, registros in hojas_trabajadores:
            nom_limpio = "".join(c for c in nom if c not in r'[]:*?/\\')[:28].strip() or "Trabajador"
            nom_pestaña = nom_limpio
            sufijo = 1
            while nom_pestaña in pestanas_usadas:
                suf_str = f"_{sufijo}"
                nom_pestaña = f"{nom_limpio[:28 - len(suf_str)]}{suf_str}"
                sufijo += 1
            pestanas_usadas.add(nom_pestaña)
            df_t = pd.DataFrame(registros)
            df_t.to_excel(writer, sheet_name=nom_pestaña, index=False)

    output.seek(0)
    return output.getvalue()

def reiniciar_hojas_nuevo_ciclo(f_inicio, f_fin, usuarios_dict):
    libro = conectar_libro()
    delta = (f_fin - f_inicio).days + 1
    if delta <= 0:
        raise ValueError("La fecha de término debe ser igual o posterior a la fecha de inicio.")
    nuevas_filas = []

    for i in range(delta):
        f = f_inicio + timedelta(days=i)
        nom_d = DIAS_MAP[f.weekday()]
        num_d = str(f.day)
        nuevas_filas.append([nom_d, num_d, "", "", "", "", ""])

    errores = []
    try:
        hoja_trab_cfg = libro.worksheet("TRABAJADORES")
        filas_trab_cfg = hoja_trab_cfg.get_all_values()
    except Exception:
        hoja_trab_cfg = None
        filas_trab_cfg = []

    for correo_u, datos_u in usuarios_dict.items():
        nom = datos_u["nombre"]
        es_pract = datos_u.get("rol") == "practicante"
        for intento in range(2):
            try:
                h = obtener_hoja_trabajador_directa(libro, nom)
                if es_pract and hoja_trab_cfg is not None:
                    vals_pract = h.get_all_values()[1:]
                    mins_mes_pract = 0
                    for r_p in vals_pract:
                        if any("TOTAL" in str(x).upper() for x in r_p):
                            continue
                        e_p = str(r_p[2]).strip() if len(r_p) > 2 else ""
                        s_p = str(r_p[3]).strip() if len(r_p) > 3 else ""
                        o_p = str(r_p[6]).strip() if len(r_p) > 6 else ""
                        mins_mes_pract += calcular_minutos_practicante(e_p, s_p, o_p)
                    if mins_mes_pract > 0:
                        for idx_t, ft in enumerate(filas_trab_cfg[1:], start=2):
                            if len(ft) >= 2 and ft[1].strip().lower() == correo_u.lower():
                                prev_m = extrae_minutos_texto(ft[4]) if len(ft) > 4 else 0
                                total_nuevo_m = prev_m + mins_mes_pract
                                hoja_trab_cfg.update_cell(idx_t, 5, minutos_a_hora_corta(total_nuevo_m))
                                cargar_trabajadores.clear()
                                break
                numeric_sheet_id = int(h._properties.get("sheetId", 0))
                h.batch_clear(["A2:G40"])
                h.update(f"A2:G{1 + len(nuevas_filas)}", nuevas_filas, value_input_option="USER_ENTERED")

                reqs_hoja = [{
                    "repeatCell": {
                        "range": {
                            "sheetId": numeric_sheet_id,
                            "startRowIndex": 1,
                            "endRowIndex": 40,
                            "startColumnIndex": 0,
                            "endColumnIndex": 7
                        },
                        "cell": {
                            "userEnteredFormat": {
                                "backgroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0}
                            }
                        },
                        "fields": "userEnteredFormat.backgroundColor"
                    }
                }]

                for i in range(delta):
                    f = f_inicio + timedelta(days=i)
                    f_iso = f.strftime("%Y-%m-%d")
                    color_rgb = None
                    if f.weekday() == 6 or f_iso in FERIADOS:
                        color_rgb = {"red": 0.88, "green": 0.80, "blue": 0.98}
                    elif f.weekday() == 5:
                        color_rgb = {"red": 0.82, "green": 0.90, "blue": 0.98}

                    if color_rgb:
                        reqs_hoja.append({
                            "repeatCell": {
                                "range": {
                                    "sheetId": numeric_sheet_id,
                                    "startRowIndex": 1 + i,
                                    "endRowIndex": 2 + i,
                                    "startColumnIndex": 0,
                                    "endColumnIndex": 7
                                },
                                "cell": {
                                    "userEnteredFormat": {
                                        "backgroundColor": color_rgb
                                    }
                                },
                                "fields": "userEnteredFormat.backgroundColor"
                            }
                        })

                libro.batch_update({"requests": reqs_hoja})
                time_lib.sleep(0.6)
                break
            except gspread.exceptions.APIError as e:
                if intento == 0:
                    time_lib.sleep(1.5)
                else:
                    errores.append(f"{nom}: {e}")
            except Exception as e:
                errores.append(f"{nom}: {e}")
                break
    return errores

def generar_pdf_horas(nombre_t, reg_tabla, tot_hn_str, tot_hr_str, periodo_str):
    if not REPORTLAB_DISPONIBLE: return None
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    elementos = []
    estilos = getSampleStyleSheet()

    estilo_titulo = ParagraphStyle('TituloPDF', parent=estilos['Normal'], fontName='Helvetica-Bold', fontSize=16, leading=20, textColor=colors.HexColor("#1a1e29"))
    estilo_sub = ParagraphStyle('SubtituloPDF', parent=estilos['Normal'], fontName='Helvetica', fontSize=10, leading=14, textColor=colors.HexColor("#4a5568"))
    estilo_totales = ParagraphStyle('TotalesPDF', parent=estilos['Normal'], fontName='Helvetica-Bold', fontSize=10, leading=14, textColor=colors.HexColor("#ff4b4b"))

    elementos.append(Paragraph("REPORTE MENSUAL DE HORAS TRABAJADAS", estilo_titulo))
    elementos.append(Spacer(1, 4))
    elementos.append(Paragraph(f"<b>Trabajador:</b> {nombre_t} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Período:</b> {periodo_str}", estilo_sub))
    elementos.append(Spacer(1, 4))
    elementos.append(Paragraph(f"<b>Total Horas Extras:</b> {tot_hn_str} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Total Horas Recargo:</b> {tot_hr_str}", estilo_totales))
    elementos.append(Spacer(1, 14))

    data_tabla = [["DÍA", "ENTRADA", "SALIDA", "H.NORMAL", "H.RECARGO", "OBRA"]]
    for r in reg_tabla:
        data_tabla.append([str(r["DÍA"]), str(r["ENTRADA"]), str(r["SALIDA"]), str(r["HORA EXTRA"]), str(r["HORA RECARGO"]), str(r["OBRA"])])

    t = Table(data_tabla, colWidths=[40, 65, 65, 80, 80, 210])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#1a1e29")),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (5, 1), (5, -1), 'LEFT'),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e0")),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7fafc")]),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 4),
        ('TOPPADDING', (0, 0), (-1, 0), 4),
    ]))
    elementos.append(t)
    doc.build(elementos)
    buffer.seek(0)
    return buffer.getvalue()

# ==========================================================
# PERSISTENCIA ROBUSTA CON LOCALSTORAGE (EVITA DESCONEXIONES)
# ==========================================================
query_params = st.query_params

if "autenticado" not in st.session_state: 
    st.session_state.autenticado = False
if "nombre_usuario" not in st.session_state: 
    st.session_state.nombre_usuario = ""
if "user_email" not in st.session_state: 
    st.session_state.user_email = ""
if "rol_usuario" not in st.session_state: 
    st.session_state.rol_usuario = "trabajador"
if "cambiando_password" not in st.session_state: 
    st.session_state.cambiando_password = False
if "modo_admin_activo" not in st.session_state: 
    st.session_state.modo_admin_activo = False
if "fecha_admin_simulada" not in st.session_state: 
    st.session_state["fecha_admin_simulada"] = None
if "mostrar_horas_admin" not in st.session_state:
    st.session_state["mostrar_horas_admin"] = False
if "ver_pdf_embebido" not in st.session_state:
    st.session_state["ver_pdf_embebido"] = False
if "obra_editando_fila" not in st.session_state:
    st.session_state["obra_editando_fila"] = None
if "mostrar_form_agregar_obra" not in st.session_state:
    st.session_state["mostrar_form_agregar_obra"] = False
if "cambios_obras_pendientes" not in st.session_state:
    st.session_state["cambios_obras_pendientes"] = False

token_url = query_params.get("session")

if st.session_state.pop("cerrando_sesion", False):
    st.components.v1.html("""
        <script>
            localStorage.removeItem("control_horas_session");
        </script>
    """, height=0)
elif not token_url and not st.session_state.autenticado:
    st.components.v1.html("""
        <script>
            const savedToken = localStorage.getItem("control_horas_session");
            if (savedToken && !window.location.search.includes("session=")) {
                window.location.search = "?session=" + savedToken;
            }
        </script>
    """, height=0)

if token_url and not st.session_state.autenticado:
    correo_token = verificar_token(token_url)
    if correo_token:
        usuarios_map = cargar_trabajadores()
        if correo_token.lower() in usuarios_map:
            st.session_state.autenticado = True
            st.session_state.user_email = correo_token.lower()
            st.session_state.nombre_usuario = usuarios_map[correo_token.lower()]["nombre"]
            st.session_state.rol_usuario = usuarios_map[correo_token.lower()]["rol"]

if st.session_state.autenticado and st.session_state.user_email:
    correo_sesion_real = st.session_state.get("admin_real_email") or st.session_state.user_email
    tok = firmar_correo(correo_sesion_real)
    if query_params.get("session") != tok:
        st.query_params["session"] = tok

    if not st.session_state.get("_localstorage_guardado"):
        st.session_state["_localstorage_guardado"] = True
        st.components.v1.html(f"""
            <script>
                localStorage.setItem("control_horas_session", "{tok}");
            </script>
        """, height=0)

# ==========================================================
# RUTAS CONDICIONALES ESTRICTAS
# ==========================================================
if not st.session_state.autenticado:
    st.markdown('<div class="login-wrapper">', unsafe_allow_html=True)
    
    with st.form("form_login"):
        correo_input = st.text_input("Correo Electrónico")
        password_input = st.text_input("Contraseña", type="password")
        submit_button = st.form_submit_button("Iniciar Sesión", use_container_width=True)
        
        if submit_button:
            correo_norm = correo_input.strip().lower()
            valido, nombre, rol = validar_usuario(correo_norm, password_input)
            if valido:
                st.session_state.autenticado = True
                st.session_state.nombre_usuario = nombre
                st.session_state.user_email = correo_norm
                st.session_state.rol_usuario = rol
                token_firmado = firmar_correo(correo_norm)
                st.query_params["session"] = token_firmado
                st.rerun()
            else:
                st.error("Correo o contraseña incorrectos. Verifica tus datos.")

    st.markdown('</div>', unsafe_allow_html=True)

else:
    if "ciclo_inicio" not in st.session_state or "ciclo_fin" not in st.session_state:
        ciclo_ini_db, ciclo_fin_db = cargar_ciclo_global()
        st.session_state["ciclo_inicio"] = ciclo_ini_db
        st.session_state["ciclo_fin"] = ciclo_fin_db

    inicio_mes = st.session_state["ciclo_inicio"]
    fin_mes = st.session_state["ciclo_fin"]
    delta_dias = (fin_mes - inicio_mes).days + 1
    fechas_periodo = [inicio_mes + timedelta(days=i) for i in range(delta_dias)]
    dias_validos_periodo = {f.day for f in fechas_periodo}
    nombre_mes_dinamico = f"{MESES_ES[fin_mes.month]} {fin_mes.year}"

    correo_google = st.session_state.user_email
    usuarios_autorizados = cargar_trabajadores()
    nombre_trabajador = st.session_state.nombre_usuario
    es_admin = st.session_state.get("rol_usuario", "trabajador") == "admin"
    lista_obras = cargar_obras(solo_activas=not es_admin)
    intercambios_dias = cargar_intercambios_dias()
    inverso_intercambios = {v: k for k, v in intercambios_dias.items()}

    if es_admin and st.session_state.get("fecha_admin_simulada") is not None:
        hoy = st.session_state["fecha_admin_simulada"]
    else:
        hoy = date.today()

    # RUTA 1: CAMBIO DE CONTRASEÑA
    if st.session_state.get("cambiando_password", False):
        c_pass1, c_pass2 = st.columns([75, 25])
        with c_pass1:
            st.subheader("🔑 Cambiar Contraseña")
        with c_pass2:
            if st.button("⬅️ Volver", use_container_width=True, key="btn_volver_pass"):
                st.session_state.cambiando_password = False
                st.rerun()
        with st.form("form_cambiar_pass"):
            pass_actual = st.text_input("Contraseña Actual", type="password")
            pass_nueva = st.text_input("Nueva Contraseña", type="password")
            pass_confirmar = st.text_input("Confirmar Nueva Contraseña", type="password")
            btn_guardar_pass = st.form_submit_button("Actualizar Contraseña")
            
            if btn_guardar_pass:
                if pass_nueva != pass_confirmar:
                    st.warning("⚠️ Las nuevas contraseñas no coinciden.")
                elif not pass_actual or not pass_nueva:
                    st.warning("⚠️ Todos los campos son obligatorios.")
                else:
                    try:
                        libro = conectar_libro()
                        hoja_t = libro.worksheet("TRABAJADORES")
                        celdas = hoja_t.findall(correo_google)
                        encontrado = False
                        for celda in celdas:
                            fila_idx = celda.row
                            correo_en_tabla = hoja_t.cell(fila_idx, 2).value
                            pass_en_tabla = hoja_t.cell(fila_idx, 3).value
                            if correo_en_tabla and correo_en_tabla.strip().lower() == correo_google.lower():
                                if (pass_en_tabla or "").strip() == pass_actual.strip():
                                    hoja_t.update_cell(fila_idx, 3, pass_nueva.strip())
                                    encontrado = True
                                    break
                        if encontrado:
                            _cargar_registros_auth.clear()
                            st.session_state.cambiando_password = False
                            st.rerun()
                        else:
                            st.error("❌ Contraseña actual incorrecta.")
                    except Exception as e:
                        st.error(f"Error: {e}")

    # RUTA 2: PANEL DE ADMINISTRADOR AISLADO
    elif st.session_state.get("modo_admin_activo", False) and es_admin:
        c_head1, c_head2 = st.columns([75, 25])
        with c_head1:
            st.markdown("### 🛠️ PANEL DE ADMINISTRADOR")
        with c_head2:
            if st.button("⬅️ Volver", use_container_width=True):
                st.session_state.modo_admin_activo = False
                st.rerun()

        st.caption("Ajustes del sistema y control global de personal.")

        with st.expander("🏗 Gestión de Personal y Obras"):
            pestana_trab, pestana_obr = st.tabs([
                "👤 Agregar Trabajador",
                "🏗️ Obras"
            ])

            with pestana_trab:
                with st.form("form_nuevo_trabajador"):
                    col_t1, col_t2 = st.columns(2)
                    with col_t1:
                        nuevo_nombre = st.text_input("Nombre Completo (Ej: JUAN PEREZ)")
                        nuevo_correo = st.text_input("Correo Electrónico (Gmail)")
                    with col_t2:
                        nuevo_pass = st.text_input("Contraseña Temporal", type="password")
                        nuevo_rol = st.selectbox("Rol", ["trabajador", "admin", "practicante"])

                    btn_crear_trabajador = st.form_submit_button("➕ Registrar Trabajador y Crear Planilla", use_container_width=True)

                    if btn_crear_trabajador:
                        nombre_limpio = nuevo_nombre.strip().upper()
                        correo_limpio = nuevo_correo.strip().lower()
                        pass_limpio = nuevo_pass.strip()

                        if not nombre_limpio or not correo_limpio or not pass_limpio:
                            st.warning("⚠️ Debes completar todos los campos del trabajador.")
                        elif correo_limpio in usuarios_autorizados:
                            st.error("❌ Este correo ya está registrado en el sistema.")
                        else:
                            try:
                                libro_admin = conectar_libro()
                                hoja_t = libro_admin.worksheet("TRABAJADORES")
                                hoja_t.append_row([nombre_limpio, correo_limpio, pass_limpio, nuevo_rol])
                                time_lib.sleep(1.2)

                                try:
                                    try:
                                        hoja_obras = libro_admin.worksheet("OBRAS")
                                        indice_obras = max(0, int(hoja_obras.index) - 1)
                                    except Exception:
                                        indice_obras = None

                                    try:
                                        hoja_nueva = obtener_hoja_trabajador_directa(libro_admin, nombre_limpio)
                                    except gspread.exceptions.WorksheetNotFound:
                                        if indice_obras is not None:
                                            hoja_nueva = libro_admin.add_worksheet(title=nombre_limpio, rows=45, cols=8, index=indice_obras)
                                        else:
                                            hoja_nueva = libro_admin.add_worksheet(title=nombre_limpio, rows=45, cols=8)
                                        time_lib.sleep(1.0)

                                        hoja_nueva.append_row(["DÍA_TEXTO", "DÍA", "ENTRADA", "SALIDA", "HORA EXTRA", "HORA RECARGO", "OBRA"])
                                        time_lib.sleep(1.0)

                                        nuevas_filas = []
                                        requests_pintar = []
                                        numeric_sheet_id = int(hoja_nueva._properties.get("sheetId", 0))

                                        for i in range(delta_dias):
                                            f = inicio_mes + timedelta(days=i)
                                            nom_d = DIAS_MAP[f.weekday()]
                                            num_d = str(f.day)
                                            nuevas_filas.append([nom_d, num_d, "", "", "", "", ""])

                                            f_iso = f.strftime("%Y-%m-%d")
                                            color_rgb = None
                                            if f.weekday() == 6 or f_iso in FERIADOS:
                                                color_rgb = {"red": 0.88, "green": 0.80, "blue": 0.98}
                                            elif f.weekday() == 5:
                                                color_rgb = {"red": 0.82, "green": 0.90, "blue": 0.98}

                                            if color_rgb:
                                                requests_pintar.append({
                                                    "repeatCell": {
                                                        "range": {
                                                            "sheetId": numeric_sheet_id,
                                                            "startRowIndex": 1 + i,
                                                            "endRowIndex": 2 + i,
                                                            "startColumnIndex": 0,
                                                            "endColumnIndex": 7
                                                        },
                                                        "cell": {
                                                            "userEnteredFormat": {
                                                                "backgroundColor": color_rgb
                                                            }
                                                        },
                                                        "fields": "userEnteredFormat.backgroundColor"
                                                    }
                                                })

                                        hoja_nueva.update(f"A2:G{1 + len(nuevas_filas)}", nuevas_filas, value_input_option="USER_ENTERED")
                                        time_lib.sleep(1.0)

                                        if requests_pintar:
                                            libro_admin.batch_update({"requests": requests_pintar})
                                            time_lib.sleep(1.0)

                                    # Agregar al resumen mensual (ej. DICIEMBRE) si aún no existe
                                    hoja_mes_act = obtener_hoja_resumen_mensual(libro_admin, fin_mes.month)
                                    if hoja_mes_act is not None:
                                        col_a_mes = hoja_mes_act.col_values(1)
                                        if not any(str(c).strip().upper() == nombre_limpio for c in col_a_mes):
                                            fila_inicio_mes = len(col_a_mes) + 1
                                            hoja_mes_act.update(
                                                f"A{fila_inicio_mes}:A{fila_inicio_mes + 2}",
                                                [[nombre_limpio], ["Hora Extra"], ["Hora Recargo"]],
                                                value_input_option="RAW"
                                            )
                                except Exception as err_hoja:
                                    st.error(f"Trabajador guardado en TRABAJADORES, pero falló crear su hoja: {err_hoja}")
                                    st.stop()

                                cargar_trabajadores.clear()
                                _cargar_registros_auth.clear()
                                obtener_resumen_individual_optimizado.clear()
                                st.rerun()
                            except Exception as err_trab:
                                st.error(f"Error al registrar trabajador: {err_trab}")

            with pestana_obr:
                c_tit_o, c_btn_add_o = st.columns([70, 30])
                with c_tit_o:
                    st.markdown("**Lista completa de obras**")
                with c_btn_add_o:
                    if st.button("➕ Agregar", key="btn_toggle_add_obra", use_container_width=True):
                        st.session_state["mostrar_form_agregar_obra"] = not st.session_state["mostrar_form_agregar_obra"]
                        st.rerun()

                if st.session_state["mostrar_form_agregar_obra"]:
                    with st.form("form_agregar_obra_inline"):
                        txt_nueva_obra = st.text_input("Nombre de la nueva obra (Ej: Lote 15)", placeholder="Ej: Lote 15")
                        chk_nueva_activa = st.checkbox("Activa para todos", value=True)
                        btn_ok_nueva = st.form_submit_button("➕ Añadir a la lista", use_container_width=True)

                        if btn_ok_nueva:
                            obra_limpia = txt_nueva_obra.strip()
                            todas_actuales = obtener_detalle_obras()
                            if not obra_limpia:
                                st.warning("⚠️ Escribe un nombre para la obra.")
                            elif any(obra_limpia.upper() == o["nombre"].upper() for o in todas_actuales):
                                st.error("❌ Esa obra ya existe.")
                            else:
                                siguiente_id = str(len(todas_actuales) + 1)
                                nueva_fila_idx = len(todas_actuales) + 2
                                todas_actuales.append({
                                    "fila_idx": nueva_fila_idx,
                                    "codigo": siguiente_id,
                                    "nombre": obra_limpia,
                                    "activa": chk_nueva_activa,
                                })
                                st.session_state["detalle_obras_cache"] = todas_actuales
                                st.session_state["cambios_obras_pendientes"] = True
                                st.session_state["mostrar_form_agregar_obra"] = False
                                st.rerun()

                detalles_obras = obtener_detalle_obras()
                for item_o in detalles_obras:
                    f_idx = item_o["fila_idx"]
                    nom_o = item_o["nombre"]
                    est_o = item_o["activa"]

                    c_chk, c_nom, c_ren = st.columns([15, 67, 18])
                    with c_chk:
                        nuevo_estado = st.checkbox(
                            "Activa",
                            value=est_o,
                            key=f"chk_obra_{f_idx}",
                            label_visibility="collapsed"
                        )
                        if nuevo_estado != est_o:
                            item_o["activa"] = nuevo_estado
                            st.session_state["cambios_obras_pendientes"] = True
                            st.rerun()

                    with c_nom:
                        icono_estado = "✔" if est_o else "✖"
                        color_txt = "#4ade80" if est_o else "#9ca3af"
                        st.markdown(
                            f'<div style="padding:6px 2px; font-size:0.84rem; color:{color_txt}; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">'
                            f'{icono_estado} {nom_o}'
                            f'</div>',
                            unsafe_allow_html=True
                        )

                    with c_ren:
                        if st.button("✏️", key=f"btn_ren_obra_{f_idx}", use_container_width=True):
                            st.session_state["obra_editando_fila"] = None if st.session_state["obra_editando_fila"] == f_idx else f_idx
                            st.rerun()

                    if st.session_state["obra_editando_fila"] == f_idx:
                        with st.form(key=f"form_ren_obra_{f_idx}"):
                            nombre_ren = st.text_input("Nuevo nombre", value=nom_o)
                            btn_save_r = st.form_submit_button("Aplicar nombre", use_container_width=True)
                            if btn_save_r:
                                nombre_ren_limpio = nombre_ren.strip()
                                if not nombre_ren_limpio:
                                    st.warning("⚠️ El nombre no puede estar vacío.")
                                else:
                                    item_o["nombre"] = nombre_ren_limpio
                                    st.session_state["cambios_obras_pendientes"] = True
                                    st.session_state["obra_editando_fila"] = None
                                    st.rerun()

                if st.session_state.get("cambios_obras_pendientes", False):
                    st.info("Hay cambios de obras listos para guardar en Google Sheets.")
                if st.button("💾 Guardar Obras en Google Sheets", key="btn_guardar_obras_batch", use_container_width=True):
                    with st.spinner("Guardando obras en Google Sheets..."):
                        try:
                            sincronizar_todas_las_obras_a_sheets(detalles_obras)
                            st.session_state["cambios_obras_pendientes"] = False
                            st.success("¡Lista de obras guardada correctamente!")
                            st.rerun()
                        except Exception as e_batch:
                            st.error(f"Error al guardar en Sheets (espera unos segundos si hubo límite de cuota): {e_batch}")

        with st.expander("🎨 Herramientas de Mantenimiento"):
            st.caption(f"Sincroniza, colorea masivamente y coloca ceros en las filas de Hora Extra y Hora Recargo vacías ({MESES_ES[fin_mes.month]}).")
            if st.button("🖌️ Ejecutar Sincronización y Rellenar Ceros", use_container_width=True):
                with st.spinner(f"Procesando hojas OBRAS y {MESES_ES[fin_mes.month]} de forma segura..."):
                    try:
                        libro_m = conectar_libro()
                        
                        hoja_o = libro_m.worksheet("OBRAS")
                        filas_o = hoja_o.get_all_values()[1:]
                        reqs_o = []
                        for idx, fila in enumerate(filas_o):
                            if len(fila) < 2: continue
                            sigla = fila[0].strip().upper()
                            nombre_o = fila[1].strip().upper()
                            col = COLORES_OBRAS_APP.get(sigla, COLORES_OBRAS_APP.get(nombre_o, {"red": 1.0, "green": 1.0, "blue": 1.0}))
                            reqs_o.append({
                                "repeatCell": {
                                    "range": {
                                        "sheetId": hoja_o.id,
                                        "startRowIndex": idx + 1,
                                        "endRowIndex": idx + 2,
                                        "startColumnIndex": 0,
                                        "endColumnIndex": 2
                                    },
                                    "cell": {"userEnteredFormat": {"backgroundColor": col}},
                                    "fields": "userEnteredFormat.backgroundColor"
                                }
                            })
                        if reqs_o:
                            libro_m.batch_update({"requests": reqs_o})
                            time_lib.sleep(1.5)

                        hoja_s = obtener_hoja_resumen_mensual(libro_m, fin_mes.month)
                        if hoja_s:
                            valores_s = hoja_s.get_all_values()
                            reqs_s = []
                            celdas_a_actualizar = []

                            for row_idx, fila in enumerate(valores_s):
                                if row_idx > 0 and len(fila) > 0 and fila[0].strip():
                                    nombre_txt = fila[0].strip().upper()
                                    
                                    if "HORA" in nombre_txt:
                                        for col_idx in range(1, min(32, len(fila))):
                                            txt_celda = fila[col_idx].strip().upper() if col_idx < len(fila) else ""
                                            if not txt_celda or txt_celda == "NONE":
                                                letra_col = gspread.utils.rowcol_to_a1(row_idx + 1, col_idx + 1)
                                                letra_col_limpia = "".join([c for c in letra_col if c.isalpha()])
                                                celdas_a_actualizar.append({
                                                    'range': f"{letra_col_limpia}{row_idx + 1}",
                                                    'values': [[0]]
                                                })
                                    else:
                                        for col_idx in range(1, min(32, len(fila))):
                                            txt_celda = fila[col_idx].strip().upper() if col_idx < len(fila) else ""
                                            if txt_celda and txt_celda != "0":
                                                sigla_c = obtener_sigla_obra(txt_celda)
                                                col_c = COLORES_OBRAS_APP.get(sigla_c.upper(), COLORES_OBRAS_APP.get(txt_celda, {"red": 1.0, "green": 1.0, "blue": 1.0}))
                                                reqs_s.append({
                                                    "repeatCell": {
                                                        "range": {
                                                            "sheetId": hoja_s.id,
                                                            "startRowIndex": row_idx,
                                                            "endRowIndex": row_idx + 1,
                                                            "startColumnIndex": col_idx,
                                                            "endColumnIndex": col_idx + 1
                                                        },
                                                        "cell": {"userEnteredFormat": {"backgroundColor": col_c}},
                                                        "fields": "userEnteredFormat.backgroundColor"
                                                    }
                                                })

                            if reqs_s:
                                chunk = 150
                                for i in range(0, len(reqs_s), chunk):
                                    libro_m.batch_update({"requests": reqs_s[i:i+chunk]})
                                    time_lib.sleep(1.2)

                            if celdas_a_actualizar:
                                chunk_c = 100
                                for i in range(0, len(celdas_a_actualizar), chunk_c):
                                    hoja_s.batch_update(celdas_a_actualizar[i:i+chunk_c], value_input_option='USER_ENTERED')
                                    time_lib.sleep(1.2)

                        st.success("¡Sincronización completada sin errores y con ceros aplicados!")
                    except Exception as err_c:
                        st.error(f"Error en la sincronización: {err_c}")

        with st.expander("🕒 Simulación de Fecha del Sistema"):
            c_s1, c_s2, c_s3 = st.columns([54, 23, 23])
            with c_s1:
                fecha_input_admin = st.date_input(
                    "Fecha simulación",
                    value=st.session_state["fecha_admin_simulada"] or date.today(),
                    label_visibility="collapsed"
                )
            with c_s2:
                if st.button("⚡ Activar", use_container_width=True):
                    st.session_state["fecha_admin_simulada"] = fecha_input_admin
                    obtener_resumen_individual_optimizado.clear()
                    st.rerun()
            with c_s3:
                if st.button("🔄 Reset", use_container_width=True):
                    st.session_state["fecha_admin_simulada"] = None
                    obtener_resumen_individual_optimizado.clear()
                    st.rerun()

            if st.session_state["fecha_admin_simulada"] is not None:
                st.info(f"Modo simulación: **{st.session_state['fecha_admin_simulada'].strftime('%d/%m/%Y')}**")

        with st.expander("📅 Ciclo de Cierre y Apertura Automática"):
            c_f1, c_f2 = st.columns(2)
            with c_f1:
                nuevo_inicio = st.date_input("Inicio de Ciclo", value=st.session_state["ciclo_inicio"])
            with c_f2:
                nuevo_fin = st.date_input("Término de Ciclo", value=st.session_state["ciclo_fin"])

            if st.button("💾 Guardar Nuevo Rango de Fechas", use_container_width=True):
                if nuevo_fin < nuevo_inicio:
                    st.warning("⚠️ La fecha de término debe ser igual o posterior a la fecha de inicio.")
                else:
                    with st.spinner("Guardando ciclo global en Google Sheets..."):
                        try:
                            guardar_ciclo_global(nuevo_inicio, nuevo_fin)
                            st.session_state["ciclo_inicio"] = nuevo_inicio
                            st.session_state["ciclo_fin"] = nuevo_fin
                            obtener_resumen_individual_optimizado.clear()
                            st.success("¡Rango de fechas guardado permanentemente para todos los usuarios!")
                            st.rerun()
                        except Exception as err_cfg:
                            st.error(f"Error al guardar ciclo: {err_cfg}")

            st.write("")
            col_b_ciclo1, col_b_ciclo2 = st.columns(2)
            with col_b_ciclo1:
                if OPENPYXL_DISPONIBLE:
                    st.download_button(
                        label="📊 Descargar Excel Consolidado",
                        data=lambda: generar_excel_mes(conectar_libro(), usuarios_autorizados, fechas_periodo),
                        file_name=f"Consolidado_Horas_{inicio_mes.strftime('%Y%m%d')}_{fin_mes.strftime('%Y%m%d')}.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                else:
                    st.button("📊 Descargar Excel (Requiere openpyxl)", disabled=True, use_container_width=True)

            with col_b_ciclo2:
                if st.button("🔄 Reiniciar Hojas para Nuevo Ciclo", use_container_width=True):
                    if nuevo_fin < nuevo_inicio:
                        st.warning("⚠️ La fecha de término debe ser igual o posterior a la fecha de inicio.")
                    else:
                        with st.spinner("Reorganizando hojas de todo el personal en Google Sheets..."):
                            guardar_ciclo_global(nuevo_inicio, nuevo_fin)
                            st.session_state["ciclo_inicio"] = nuevo_inicio
                            st.session_state["ciclo_fin"] = nuevo_fin
                            errores_reinicio = reiniciar_hojas_nuevo_ciclo(nuevo_inicio, nuevo_fin, usuarios_autorizados)
                            if "filas_planilla" in st.session_state: del st.session_state["filas_planilla"]
                            obtener_resumen_individual_optimizado.clear()
                            if errores_reinicio:
                                st.error("Errores en algunas hojas: " + " | ".join(errores_reinicio))
                            else:
                                st.rerun()

        with st.expander("🔁 Intercambio de Días de Trabajo"):
            st.caption("Ejemplo: si trabajan el sábado para reemplazar un lunes libre, las horas ingresadas ese sábado se anotarán en la fila del lunes en Google Sheets.")
            c_int1, c_int2 = st.columns(2)
            with c_int1:
                dia_trab_reemp = st.date_input("Día que se trabaja (reemplazo)", value=hoy, key="int_dia_trab")
            with c_int2:
                dia_libre_reemp = st.date_input("Día libre que reemplaza", value=hoy, key="int_dia_libre")

            if st.button("💾 Guardar Intercambio de Días", use_container_width=True, key="btn_guardar_intercambio"):
                if dia_trab_reemp == dia_libre_reemp:
                    st.warning("⚠️ El día trabajado y el día libre no pueden ser el mismo.")
                else:
                    try:
                        mapa_actual = dict(intercambios_dias)
                        mapa_actual[dia_trab_reemp.strftime("%Y-%m-%d")] = dia_libre_reemp.strftime("%Y-%m-%d")
                        guardar_intercambios_dias(mapa_actual)
                        st.success("¡Intercambio guardado para todo el personal!")
                        st.rerun()
                    except Exception as err_int:
                        st.error(f"Error al guardar intercambio: {err_int}")

            if intercambios_dias:
                st.markdown("---")
                st.markdown("**Intercambios activos:**")
                for f_trab_iso, f_lib_iso in sorted(intercambios_dias.items()):
                    c_i1, c_i2 = st.columns([82, 18])
                    with c_i1:
                        try:
                            dt_t = datetime.strptime(f_trab_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                            dt_l = datetime.strptime(f_lib_iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                            st.write(f"• **{dt_t}** reemplaza al **{dt_l}**")
                        except Exception:
                            st.write(f"• **{f_trab_iso}** reemplaza al **{f_lib_iso}**")
                    with c_i2:
                        if st.button("🗑️", key=f"del_int_{f_trab_iso}", use_container_width=True):
                            try:
                                mapa_actual = dict(intercambios_dias)
                                mapa_actual.pop(f_trab_iso, None)
                                guardar_intercambios_dias(mapa_actual)
                                st.rerun()
                            except Exception as err_del_int:
                                st.error(f"Error: {err_del_int}")

        with st.expander("🧪 Probar Vista como Otro Usuario"):
            st.caption("Cambia temporalmente a la vista de cualquier trabajador o practicante sin cerrar tu sesión de administrador.")
            opciones_suplantar = [
                (correo_s, info_s["nombre"], info_s.get("rol", "trabajador"))
                for correo_s, info_s in usuarios_autorizados.items()
                if correo_s != correo_google
            ]
            if opciones_suplantar:
                etiquetas_sup = [f"{n} ({r})" for _, n, r in opciones_suplantar]
                idx_sup = st.selectbox(
                    "Seleccionar usuario",
                    options=range(len(opciones_suplantar)),
                    format_func=lambda i: etiquetas_sup[i],
                    key="sel_usuario_suplantar"
                )
                if st.button("👁️ Entrar a su Vista", use_container_width=True, key="btn_entrar_suplantar"):
                    c_dest, n_dest, r_dest = opciones_suplantar[idx_sup]
                    if "admin_real_email" not in st.session_state:
                        st.session_state["admin_real_email"] = correo_google
                        st.session_state["admin_real_nombre"] = nombre_trabajador
                    st.session_state["usuario_suplantado"] = True
                    st.session_state["user_email"] = c_dest
                    st.session_state["nombre_usuario"] = n_dest
                    st.session_state["rol_usuario"] = r_dest
                    st.session_state.modo_admin_activo = False
                    st.session_state["dia_en_edicion"] = None
                    st.session_state["vista_actual"] = "REGISTRO"
                    st.session_state["mes_resumen_seleccionado"] = MESES_ES[fin_mes.month].capitalize()
                    st.session_state["menu_mes_abierto"] = False
                    if "filas_planilla" in st.session_state:
                        del st.session_state["filas_planilla"]
                    st.rerun()
            else:
                st.info("No hay otros usuarios registrados.")

        with st.expander("👥 Resumen General del Personal"):
            txt_toggle_opc = "🙈 Ocultar Horas" if st.session_state["mostrar_horas_admin"] else "👁️ Ver Horas"
            
            accion_control = st.pills(
                "",
                options=["🔄 Actualizar Lista", txt_toggle_opc],
                default=None,
                label_visibility="collapsed",
                key="pills_admin_controles"
            )

            if accion_control == "🔄 Actualizar Lista":
                obtener_resumen_individual_optimizado.clear()
                st.rerun()
            elif accion_control == txt_toggle_opc:
                st.session_state["mostrar_horas_admin"] = not st.session_state["mostrar_horas_admin"]
                st.rerun()

            nombres_todos = tuple(info["nombre"] for info in usuarios_autorizados.values())
            mapa_datos_personal = obtener_resumen_individual_optimizado(nombres_todos)

            def _extraer_dias_y_horas(filas_rango):
                dias_set = set()
                min_hn = 0
                min_hr = 0
                for idx_r, r in enumerate(filas_rango):
                    if any("TOTAL" in str(x).upper() for x in r):
                        continue
                    txt_d = str(r[1]).strip() if len(r) > 1 else ""
                    num_dia = int(txt_d) if txt_d.isdigit() else None
                    if num_dia is None and idx_r < len(fechas_periodo):
                        num_dia = fechas_periodo[idx_r].day
                    if num_dia is not None:
                        ent_adm = str(r[2]).strip() if len(r) > 2 and str(r[2]).strip() not in ["None"] else ""
                        sal_adm = str(r[3]).strip() if len(r) > 3 and str(r[3]).strip() not in ["None"] else ""
                        obr_adm = str(r[6]).strip() if len(r) > 6 and str(r[6]).strip() not in ["None"] else ""
                        if ent_adm or sal_adm or obr_adm:
                            dias_set.add(str(num_dia))
                        if len(r) > 4:
                            min_hn += extrae_minutos_texto(r[4])
                        if len(r) > 5:
                            min_hr += extrae_minutos_texto(r[5])
                return dias_set, min_hn, min_hr

            nombre_referencia = next(
                (info["nombre"] for info in usuarios_autorizados.values() if "manuel" in info["nombre"].lower()),
                nombre_trabajador
            )
            dias_referencia, _, _ = _extraer_dias_y_horas(mapa_datos_personal.get(nombre_referencia, []))
            st.caption(f"Referencia: {len(dias_referencia)} días anotados por {nombre_referencia}.")

            import unicodedata

            def _norm_nombre_orden(txt):
                s = unicodedata.normalize("NFKD", str(txt).strip().upper())
                return "".join(c for c in s if not unicodedata.combining(c))

            ORDEN_PERSONAL = [
                "MANUEL MORALES",
                "PABLO ALBORNOZ",
                "GONZALO YAÑEZ",
                "LUIS ROJAS",
                "CARLOS JORQUERA",
                "JOSE MERLO",
                "JOSE MUÑOZ",
                "GUILLERMO MUÑOZ",
                "ROBINSON JARA",
                "ANNGELBETH REYES",
                "ALBERTO SILVA",
                "EDERSON FLORES",
                "MARCOS MOGOLLON",
            ]
            indice_orden_personal = {_norm_nombre_orden(n): i for i, n in enumerate(ORDEN_PERSONAL)}

            usuarios_ordenados = sorted(
                usuarios_autorizados.items(),
                key=lambda item: (
                    indice_orden_personal.get(_norm_nombre_orden(item[1]["nombre"]), len(ORDEN_PERSONAL)),
                    _norm_nombre_orden(item[1]["nombre"]),
                ),
            )

            filas_html_personal = []
            for correo_w, info_w in usuarios_ordenados:
                nom = info_w["nombre"]
                dias_con_registro_set, minutos_hn_total, minutos_hr_total = _extraer_dias_y_horas(
                    mapa_datos_personal.get(nom, [])
                )

                faltan = len(dias_referencia - dias_con_registro_set)

                if faltan == 0:
                    badge = '<span style="color: #4ade80; font-weight: 700;">Al día ✔</span>'
                else:
                    palabra_dias = "Día" if faltan == 1 else "Días"
                    badge = f'<span style="color: #f87171; font-weight: 700;">{faltan} {palabra_dias}</span>'

                if st.session_state["mostrar_horas_admin"]:
                    if info_w.get("rol") == "practicante":
                        mins_mes_p = 0
                        for r_adm_p in mapa_datos_personal.get(nom, []):
                            if any("TOTAL" in str(x).upper() for x in r_adm_p):
                                continue
                            e_ap = str(r_adm_p[2]).strip() if len(r_adm_p) > 2 else ""
                            s_ap = str(r_adm_p[3]).strip() if len(r_adm_p) > 3 else ""
                            o_ap = str(r_adm_p[6]).strip() if len(r_adm_p) > 6 else ""
                            mins_mes_p += calcular_minutos_practicante(e_ap, s_ap, o_ap)
                        total_pract_adm = info_w.get("horas_previas_min", 0) + mins_mes_p
                        str_pract = minutos_a_hora_corta(total_pract_adm)
                        badge_horas = f'<span style="font-size: 0.68rem; color: var(--texto-secundario); font-family: monospace; background-color: rgba(255,255,255,0.04); padding: 3px 6px; border-radius: 4px; border: 1px solid var(--borde); margin-right: 8px;">Práct: <b>{str_pract} hrs</b></span>'
                    else:
                        minutos_t_total = minutos_hn_total + minutos_hr_total
                        str_hn = minutos_a_hora_corta(minutos_hn_total)
                        str_hr = minutos_a_hora_corta(minutos_hr_total)
                        str_tot = minutos_a_hora_corta(minutos_t_total)
                        badge_horas = f'<span style="font-size: 0.68rem; color: var(--texto-secundario); font-family: monospace; background-color: rgba(255,255,255,0.04); padding: 3px 6px; border-radius: 4px; border: 1px solid var(--borde); margin-right: 8px;">HN:{str_hn} | HR:{str_hr} | <b>T:{str_tot}</b></span>'
                else:
                    badge_horas = ""

                fila_item = f'<div style="display:flex; justify-content:space-between; align-items:center; padding:9px 12px; border-bottom:1px solid var(--borde); background-color:var(--bg-contenedor); font-size:0.80rem;"><div style="color:var(--texto-principal); font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:45%;">{nom}</div><div style="display:flex; align-items:center; justify-content:flex-end; gap:6px;">{badge_horas}{badge}</div></div>'
                filas_html_personal.append(fila_item)

            filas_unidas = "".join(filas_html_personal)
            encabezado_derecho = "ESTADO DE REGISTRO & HORAS" if st.session_state["mostrar_horas_admin"] else "ESTADO DE REGISTRO"
            tabla_html = f'<div style="width:100%; border:1px solid var(--borde); border-radius:8px; overflow:hidden; margin-top:6px; box-sizing:border-box;"><div style="display:flex; justify-content:space-between; align-items:center; padding:10px 14px; background-color:var(--bg-encabezado); border-bottom:1px solid var(--borde); font-size:0.72rem; font-weight:700; color:var(--texto-secundario);"><div>TRABAJADOR</div><div>{encabezado_derecho}</div></div>{filas_unidas}</div>'
            st.markdown(tabla_html, unsafe_allow_html=True)

    # RUTA 3: VISTA DEL TRABAJADOR / PLANILLA DE REGISTRO
    else:
        if st.session_state.get("usuario_suplantado", False):
            c_sup1, c_sup2 = st.columns([62, 38])
            with c_sup1:
                st.info(f"🧪 Viendo como: **{nombre_trabajador}** ({st.session_state.get('rol_usuario', 'trabajador')})")
            with c_sup2:
                if st.button("⬅️ Volver a Admin", use_container_width=True, key="btn_volver_admin_sup"):
                    st.session_state["user_email"] = st.session_state.pop("admin_real_email", correo_google)
                    st.session_state["nombre_usuario"] = st.session_state.pop("admin_real_nombre", nombre_trabajador)
                    st.session_state["rol_usuario"] = "admin"
                    st.session_state["usuario_suplantado"] = False
                    st.session_state.modo_admin_activo = True
                    st.session_state["dia_en_edicion"] = None
                    st.session_state["vista_actual"] = "REGISTRO"
                    if "filas_planilla" in st.session_state:
                        del st.session_state["filas_planilla"]
                    st.rerun()

        hoja_usuario = obtener_hoja_trabajador(nombre_trabajador)
        c_nav, c_gear = st.columns([88, 12])

        with c_nav:
            etiqueta_mes = f"📅 {nombre_mes_dinamico}"
            opciones_nav = [etiqueta_mes, "📊 RESUMEN DEL MES"]
            
            if "vista_actual" not in st.session_state:
                st.session_state["vista_actual"] = "REGISTRO"

            val_default = etiqueta_mes if st.session_state["vista_actual"] in ["OCTUBRE", "DICIEMBRE", "REGISTRO"] else "📊 RESUMEN DEL MES"

            seleccion = st.pills(
                "",
                options=opciones_nav,
                default=val_default,
                label_visibility="collapsed",
                key="pills_navegacion"
            )

            if seleccion is not None:
                nueva_vista = "REGISTRO" if seleccion == etiqueta_mes else "RESUMEN"
                if nueva_vista != st.session_state["vista_actual"]:
                    st.session_state["vista_actual"] = nueva_vista
                    if nueva_vista == "REGISTRO":
                        st.session_state["dia_en_edicion"] = None
                        st.session_state["mes_resumen_seleccionado"] = MESES_ES[fin_mes.month].capitalize()
                        st.session_state["menu_mes_abierto"] = False

        with c_gear:
            with st.popover("⚙"):
                st.markdown(f"**👤 {nombre_trabajador}**")
                if es_admin:
                    st.markdown("🔑 *Rol: Administrador*")
                st.markdown("---")

                if st.button("🔄 Actualizar Mis Horas", use_container_width=True):
                    if "filas_planilla" in st.session_state:
                        del st.session_state["filas_planilla"]
                    _leer_configuracion_sheets.clear()
                    obtener_detalle_obras(forzar_recarga=True)
                    obtener_resumen_individual_optimizado.clear()
                    listar_meses_respaldados_drive.clear()
                    cargar_datos_mes_respaldado.clear()
                    st.rerun()

                if es_admin:
                    if st.button("🛠️ Panel Administrador", use_container_width=True):
                        st.session_state.modo_admin_activo = True
                        st.session_state.cambiando_password = False
                        st.rerun()

                if st.button("🔑 Cambiar Contraseña", use_container_width=True):
                    st.session_state.cambiando_password = True
                    st.session_state.modo_admin_activo = False
                    st.rerun()

                if st.button("🚪 Cerrar Sesión", use_container_width=True):
                    st.query_params.clear()
                    st.session_state.clear()
                    st.session_state["cerrando_sesion"] = True
                    st.rerun()

        st.markdown("---")

        if "filas_planilla" not in st.session_state:
            try:
                st.session_state["filas_planilla"] = hoja_usuario.get_all_values()[1:]
            except Exception:
                st.session_state["filas_planilla"] = []

        es_practicante = st.session_state.get("rol_usuario", "trabajador") == "practicante"
        horas_previas_min = usuarios_autorizados.get(correo_google, {}).get("horas_previas_min", 0)

        filas_planilla = st.session_state["filas_planilla"]
        dict_por_dia = {}
        registros_tabla = []
        total_hn = 0
        total_hr = 0
        total_practica_mes = 0

        for idx, r in enumerate(filas_planilla):
            if any("TOTAL" in str(x).upper() for x in r):
                continue

            txt_d = str(r[1]).strip() if len(r) > 1 else ""
            num_dia = int(txt_d) if txt_d.isdigit() else None
            
            if num_dia is None and idx < len(fechas_periodo):
                num_dia = fechas_periodo[idx].day

            if num_dia is None or num_dia not in dias_validos_periodo:
                continue

            entrada = str(r[2]).strip() if len(r) > 2 and str(r[2]).strip() not in ["None"] else ""
            salida = str(r[3]).strip() if len(r) > 3 and str(r[3]).strip() not in ["None"] else ""
            hn_val = str(r[4]).strip() if len(r) > 4 and str(r[4]).strip() not in ["None", "0:00:00"] else ""
            hr_val = str(r[5]).strip() if len(r) > 5 and str(r[5]).strip() not in ["None", "0:00:00"] else ""
            obra_val = str(r[6]).strip() if len(r) > 6 and str(r[6]).strip() not in ["None"] else ""

            clave_dia = str(num_dia)

            if idx < len(fechas_periodo) and fechas_periodo[idx].day == num_dia:
                f_fila = fechas_periodo[idx]
            else:
                f_fila = next((f for f in fechas_periodo if f.day == num_dia), None)

            dict_por_dia[clave_dia] = {
                "num_dia": num_dia,
                "fila_sheet": 2 + idx,
                "fecha_fila": f_fila,
                "entrada": entrada, "salida": salida,
                "hn": hn_val, "hr": hr_val, "obra": obra_val
            }

            if es_practicante:
                mins_pract_dia = calcular_minutos_practicante(entrada, salida, obra_val)
                total_practica_mes += mins_pract_dia
                hn_mostrar = minutos_a_hora_corta(mins_pract_dia) if mins_pract_dia > 0 else ""
                hr_mostrar = ""
            else:
                total_hn += extrae_minutos_texto(hn_val)
                total_hr += extrae_minutos_texto(hr_val)
                hn_mostrar = hn_val
                hr_mostrar = hr_val
            es_domingo_o_feriado = False
            if f_fila:
                es_domingo_o_feriado = (f_fila.weekday() == 6) or (f_fila.strftime("%Y-%m-%d") in FERIADOS)

            es_sabado_pasado_sin_trabajar = False
            if f_fila and f_fila.weekday() == 5 and f_fila < hoy:
                lunes_despues = f_fila + timedelta(days=2)
                if hoy >= lunes_despues and not (entrada or salida or obra_val):
                    es_sabado_pasado_sin_trabajar = True

            if entrada or salida or obra_val:
                registros_tabla.append({
                    "CLAVE": clave_dia,
                    "FILA_SHEET": 2 + idx,
                    "FECHA": f_fila,
                    "DÍA": num_dia, "ENTRADA": entrada, "SALIDA": salida,
                    "HORA EXTRA": hn_mostrar, "HORA RECARGO": hr_mostrar, "OBRA": obra_val
                })
            elif (es_domingo_o_feriado and f_fila and f_fila < hoy) or es_sabado_pasado_sin_trabajar:
                registros_tabla.append({
                    "CLAVE": clave_dia,
                    "FILA_SHEET": 2 + idx,
                    "FECHA": f_fila,
                    "DÍA": num_dia, "ENTRADA": "", "SALIDA": "",
                    "HORA EXTRA": "", "HORA RECARGO": "", "OBRA": ""
                })

        registros_tabla = sorted(registros_tabla, key=lambda x: x["DÍA"])

        # VISTA A: REGISTRO DIARIO
        if st.session_state["vista_actual"] in ["OCTUBRE", "DICIEMBRE", "REGISTRO"]:
            st.subheader(f"{nombre_mes_dinamico}")
            
            if es_practicante:
                val_pract_str = minutos_a_hora_str(horas_previas_min + total_practica_mes)
                sub_pract = f"Mes actual: {minutos_a_hora_str(total_practica_mes)}" + (f" · Previas: {minutos_a_hora_str(horas_previas_min)}" if horas_previas_min > 0 else "")
                st.markdown(f'''
                <div style="display: flex; gap: 10px; width: 100%; margin-bottom: 1rem;">
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Horas Realizadas (Práctica)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_pract_str}</div>
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-top: 4px;">{sub_pract}</div>
                    </div>
                </div>
                ''', unsafe_allow_html=True)
            else:
                val_hn_str = minutos_a_hora_str(total_hn)
                val_hr_str = minutos_a_hora_str(total_hr)
                
                st.markdown(f'''
                <div style="display: flex; gap: 10px; width: 100%; margin-bottom: 1rem;">
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Total Horas Extras (Mes)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_hn_str}</div>
                    </div>
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Total Horas Recargo (Mes)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_hr_str}</div>
                    </div>
                </div>
                ''', unsafe_allow_html=True)
            st.markdown("---")

            dias_pendientes = []
            for idx_f, f in enumerate(fechas_periodo):
                num_dia = f.day
                clave_f = str(num_dia)
                fecha_iso = f.strftime("%Y-%m-%d")
                es_domingo_o_feriado = (f.weekday() == 6) or (fecha_iso in FERIADOS)

                if es_domingo_o_feriado and f < hoy:
                    continue

                if fecha_iso in inverso_intercambios:
                    continue

                if f.weekday() == 5 and f < hoy and fecha_iso not in intercambios_dias:
                    lunes_despues = f + timedelta(days=2)
                    if hoy >= lunes_despues:
                        guardado_sab = dict_por_dia.get(clave_f, {})
                        if not (guardado_sab.get("entrada") or guardado_sab.get("salida") or guardado_sab.get("obra")):
                            continue

                guardado = dict_por_dia.get(clave_f, {})
                if not (guardado.get("entrada") or guardado.get("salida") or guardado.get("obra")):
                    dias_pendientes.append((idx_f, f))

            if not dias_pendientes:
                st.write("Todos los días del mes han sido completados.")
            else:
                for idx_f, f in dias_pendientes:
                    nom_dia = DIAS_MAP[f.weekday()]
                    num_dia = f.day
                    fecha_iso = f.strftime("%Y-%m-%d")
                    es_festivo = fecha_iso in FERIADOS

                    espacio_relleno = " " * (9 - len(nom_dia))
                    dia_base = f"{nom_dia}{espacio_relleno} | {num_dia:02d}"

                    if es_festivo or f.weekday() == 6:
                        col_dia_num = f":violet[{dia_base}]"
                    elif f.weekday() == 5:
                        col_dia_num = f":blue[{dia_base}]"
                    else:
                        col_dia_num = dia_base

                    fecha_reemplazo_iso = intercambios_dias.get(fecha_iso)
                    fecha_reemplazo_obj = None
                    if fecha_reemplazo_iso:
                        try:
                            fecha_reemplazo_obj = datetime.strptime(fecha_reemplazo_iso, "%Y-%m-%d").date()
                        except Exception:
                            fecha_reemplazo_obj = None

                    aviso = " :violet[(FERIADO)]" if es_festivo else ""
                    if fecha_reemplazo_obj:
                        aviso += f" :green[(PAGA {fecha_reemplazo_obj.strftime('%d/%m')})]"
                    label = f"⚪ {col_dia_num}{aviso}"

                    with st.expander(label):
                        if fecha_reemplazo_obj:
                            st.info(
                                f"ℹ️ Este día reemplaza al **{DIAS_MAP[fecha_reemplazo_obj.weekday()].title()} "
                                f"{fecha_reemplazo_obj.strftime('%d/%m/%Y')}**. "
                                f"Tu horario se anotará en ese día en Google Sheets."
                            )
                        with st.form(key=f"form_dia_{idx_f}_{num_dia}"):
                            c_ent, c_sal = st.columns(2)
                            with c_ent:
                                inp_ent = st.time_input("Entrada", value=None, key=f"e_{idx_f}_{num_dia}")
                            with c_sal:
                                inp_sal = st.time_input(
                                    "Salida",
                                    value=None,
                                    key=f"s_{idx_f}_{num_dia}"
                                )
                                st.markdown('<div style="font-size:0.68rem; color:var(--texto-secundario); margin-top:-10px; margin-bottom:4px;">Para 24:00 elige 00:00</div>', unsafe_allow_html=True)

                            inp_ob = st.selectbox("Obra", options=lista_obras, index=None, placeholder="Seleccionar...", key=f"o_{idx_f}_{num_dia}")

                            st.write("")
                            col_btn, _ = st.columns([1, 3])
                            with col_btn:
                                guardar_btn = st.form_submit_button("💾 Guardar Registro", use_container_width=True)

                            if guardar_btn:
                                es_especial = inp_ob and inp_ob.strip().upper() in OBRAS_ESPECIALES
                                if not inp_ob:
                                    st.warning("⚠️ Debes seleccionar una Obra.")
                                elif not es_especial and (inp_ent is None or inp_sal is None):
                                    st.warning("⚠️ Debes ingresar Entrada y Salida para las obras normales.")
                                else:
                                    try:
                                        obra_nombre_completo = str(inp_ob).strip()
                                        if fecha_reemplazo_obj:
                                            fila_orig = 2 + idx_f
                                            hoja_usuario.update(f"C{fila_orig}:D{fila_orig}", [["-", "-"]], value_input_option="RAW")
                                            hoja_usuario.update(f"G{fila_orig}", [[f"PAGA {fecha_reemplazo_obj.strftime('%d/%m')}"]], value_input_option="RAW")

                                            idx_dest = next((i_p for i_p, f_p in enumerate(fechas_periodo) if f_p == fecha_reemplazo_obj), None)
                                            fila_dest = (2 + idx_dest) if idx_dest is not None else fila_segun_dia(fecha_reemplazo_obj.day)
                                            if es_especial:
                                                hoja_usuario.update(f"C{fila_dest}:D{fila_dest}", [["-", "-"]], value_input_option="RAW")
                                                hoja_usuario.update(f"G{fila_dest}", [[obra_nombre_completo]], value_input_option="RAW")
                                            else:
                                                ent_str = inp_ent.strftime("%H:%M")
                                                sal_str = formatear_hora_salida(inp_sal)
                                                hoja_usuario.update(f"C{fila_dest}:D{fila_dest}", [[ent_str, sal_str]], value_input_option="USER_ENTERED")
                                                hoja_usuario.update(f"G{fila_dest}", [[obra_nombre_completo]], value_input_option="USER_ENTERED")

                                            actualizar_celda_mes_resumen(nombre_trabajador, fecha_reemplazo_obj.day, obra_nombre_completo, fecha_reemplazo_obj.month)
                                        else:
                                            fila_n = fila_segun_dia(num_dia)
                                            if es_especial:
                                                hoja_usuario.update(f"C{fila_n}:D{fila_n}", [["-", "-"]], value_input_option="RAW")
                                                hoja_usuario.update(f"G{fila_n}", [[obra_nombre_completo]], value_input_option="RAW")
                                            else:
                                                ent_str = inp_ent.strftime("%H:%M")
                                                sal_str = formatear_hora_salida(inp_sal)
                                                hoja_usuario.update(f"C{fila_n}:D{fila_n}", [[ent_str, sal_str]], value_input_option="USER_ENTERED")
                                                hoja_usuario.update(f"G{fila_n}", [[obra_nombre_completo]], value_input_option="USER_ENTERED")

                                            actualizar_celda_mes_resumen(nombre_trabajador, num_dia, obra_nombre_completo, fin_mes.month)

                                        if "filas_planilla" in st.session_state:
                                            del st.session_state["filas_planilla"]

                                        obtener_resumen_individual_optimizado.clear()
                                        st.session_state["vista_actual"] = "RESUMEN"
                                        st.rerun()
                                    except Exception as err:
                                        st.error(f"Error al guardar: {err}")

        # VISTA B: RESUMEN MENSUAL
        elif st.session_state["vista_actual"] == "RESUMEN":
            mes_actual_label = MESES_ES[fin_mes.month].capitalize()
            respaldos_drive, error_drive = listar_meses_respaldados_drive(
                MESES_ES[fin_mes.month], fin_mes.year, fin_mes.month
            )
            mapa_respaldos = {r["label"]: r for r in respaldos_drive}
            opciones_meses = [mes_actual_label] + [r["label"] for r in respaldos_drive]

            if st.session_state.get("_ultimo_trabajador_resumen") != nombre_trabajador:
                st.session_state["_ultimo_trabajador_resumen"] = nombre_trabajador
                st.session_state["mes_resumen_seleccionado"] = mes_actual_label
                st.session_state["menu_mes_abierto"] = False

            if st.session_state.get("mes_resumen_seleccionado") not in opciones_meses:
                st.session_state["mes_resumen_seleccionado"] = mes_actual_label

            c_tit_res, c_sel_mes = st.columns([70, 30])
            with c_tit_res:
                st.markdown('<div class="titulo-resumen-mensual">RESUMEN MENSUAL</div>', unsafe_allow_html=True)
            with c_sel_mes:
                mes_seleccionado = st.session_state.get("mes_resumen_seleccionado", mes_actual_label)
                menu_abierto = st.session_state.get("menu_mes_abierto", False)
                flecha_mes = "▲" if menu_abierto else "▼"
                if st.button(f"{mes_seleccionado} {flecha_mes}", key="btn_toggle_mes_res", use_container_width=True):
                    st.session_state["menu_mes_abierto"] = not menu_abierto
                    st.rerun()
                if st.session_state.get("menu_mes_abierto", False):
                    opciones_desplegable = [m for m in opciones_meses if m != mes_seleccionado]
                    with st.container(key="lista_meses_anclada"):
                        for opc_mes in opciones_desplegable:
                            if st.button(opc_mes, key=f"btn_mes_res_{opc_mes}", use_container_width=True):
                                st.session_state["mes_resumen_seleccionado"] = opc_mes
                                st.session_state["menu_mes_abierto"] = False
                                st.rerun()

            if error_drive and es_admin:
                st.caption(f"⚠️ Drive: {error_drive}")

            es_solo_lectura = mes_seleccionado != mes_actual_label

            if not es_solo_lectura:
                registros_vista = registros_tabla
                total_hn_vista = total_hn
                total_hr_vista = total_hr
                total_pract_vista = total_practica_mes
                periodo_pdf = nombre_mes_dinamico
                mes_pdf_year = fin_mes.year
                mes_pdf_num = fin_mes.month
            else:
                info_resp = mapa_respaldos[mes_seleccionado]
                resp_year = info_resp["year"]
                resp_month = info_resp["month"]
                st.caption(f"🔒 Solo lectura — Mes respaldado: {info_resp['name']}")
                with st.spinner(f"Cargando respaldo de {mes_seleccionado}..."):
                    filas_resp = cargar_datos_mes_respaldado(info_resp["id"], nombre_trabajador)

                registros_vista = []
                total_hn_vista = 0
                total_hr_vista = 0
                total_pract_vista = 0
                for idx_resp, r_resp in enumerate(filas_resp):
                    if any("TOTAL" in str(x).upper() for x in r_resp):
                        continue
                    txt_d_r = str(r_resp[1]).strip() if len(r_resp) > 1 else ""
                    num_dia_r = int(txt_d_r) if txt_d_r.isdigit() else (idx_resp + 1)

                    ent_r = str(r_resp[2]).strip() if len(r_resp) > 2 and str(r_resp[2]).strip() not in ["None"] else ""
                    sal_r = str(r_resp[3]).strip() if len(r_resp) > 3 and str(r_resp[3]).strip() not in ["None"] else ""
                    hn_r = str(r_resp[4]).strip() if len(r_resp) > 4 and str(r_resp[4]).strip() not in ["None", "0:00:00"] else ""
                    hr_r = str(r_resp[5]).strip() if len(r_resp) > 5 and str(r_resp[5]).strip() not in ["None", "0:00:00"] else ""
                    ob_r = str(r_resp[6]).strip() if len(r_resp) > 6 and str(r_resp[6]).strip() not in ["None"] else ""

                    if es_practicante:
                        m_p_r = calcular_minutos_practicante(ent_r, sal_r, ob_r)
                        total_pract_vista += m_p_r
                        hn_r_mostrar = minutos_a_hora_corta(m_p_r) if m_p_r > 0 else ""
                        hr_r_mostrar = ""
                    else:
                        total_hn_vista += extrae_minutos_texto(hn_r)
                        total_hr_vista += extrae_minutos_texto(hr_r)
                        hn_r_mostrar = hn_r
                        hr_r_mostrar = hr_r

                    try:
                        f_fila_r = date(resp_year, resp_month, num_dia_r)
                    except Exception:
                        f_fila_r = None

                    es_fin_semana = f_fila_r is not None and f_fila_r.weekday() in (5, 6)
                    if ent_r or sal_r or ob_r or es_fin_semana:
                        registros_vista.append({
                            "CLAVE": f"resp_{idx_resp}_{num_dia_r}",
                            "FECHA": f_fila_r,
                            "DÍA": num_dia_r,
                            "ENTRADA": ent_r,
                            "SALIDA": sal_r,
                            "HORA EXTRA": hn_r_mostrar,
                            "HORA RECARGO": hr_r_mostrar,
                            "OBRA": ob_r,
                        })

                registros_vista = sorted(registros_vista, key=lambda x: x["DÍA"])
                periodo_pdf = f"{MESES_ES.get(resp_month, mes_seleccionado.upper())} {resp_year}"
                mes_pdf_year = resp_year
                mes_pdf_num = resp_month

            if es_practicante:
                total_pract_mostrar = (horas_previas_min + total_pract_vista) if not es_solo_lectura else total_pract_vista
                val_hn_str = minutos_a_hora_str(total_pract_mostrar)
                val_hr_str = "00:00 hrs"
                sub_pract_res = f"Mes: {minutos_a_hora_str(total_pract_vista)}" + (f" · Previas: {minutos_a_hora_str(horas_previas_min)}" if (not es_solo_lectura and horas_previas_min > 0) else "")
                html_cards_res = f"""
                <div style="display: flex; gap: 10px; width: 100%; margin-bottom: 1rem;">
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Horas Realizadas (Práctica)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_hn_str}</div>
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-top: 4px;">{sub_pract_res}</div>
                    </div>
                </div>
                """
            else:
                val_hn_str = minutos_a_hora_str(total_hn_vista)
                val_hr_str = minutos_a_hora_str(total_hr_vista)
                
                html_cards_res = f"""
                <div style="display: flex; gap: 10px; width: 100%; margin-bottom: 1rem;">
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Total Horas Extras (Mes)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_hn_str}</div>
                    </div>
                    <div style="flex: 1; min-width: 0; background-color: var(--bg-tarjeta); border: 1px solid var(--borde); border-radius: 8px; padding: 14px;">
                        <div style="font-size: 0.68rem; color: var(--texto-secundario); margin-bottom: 4px; font-weight: 500; white-space: nowrap;">Total Horas Recargo (Mes)</div>
                        <div style="font-size: 1.6rem; font-weight: 700; color: var(--texto-principal); white-space: nowrap;">{val_hr_str}</div>
                    </div>
                </div>
                """
            st.markdown(html_cards_res, unsafe_allow_html=True)
            st.markdown("---")

            if "dia_en_edicion" not in st.session_state:
                st.session_state["dia_en_edicion"] = None

            if registros_vista:
                if es_solo_lectura:
                    st.markdown('''
                    <div class="contenedor-tabla-6 es-encabezado-6">
                        <div>DÍA</div>
                        <div>ENTRADA</div>
                        <div>SALIDA</div>
                        <div>H.NORMAL</div>
                        <div>H.RECARGO</div>
                        <div>OBRA</div>
                    </div>
                    ''', unsafe_allow_html=True)
                else:
                    col_encabezado, _ = st.columns([93, 7])
                    with col_encabezado:
                        st.markdown('''
                        <div class="contenedor-tabla-6 es-encabezado-6">
                            <div>DÍA</div>
                            <div>ENTRADA</div>
                            <div>SALIDA</div>
                            <div>H.NORMAL</div>
                            <div>H.RECARGO</div>
                            <div>OBRA</div>
                        </div>
                        ''', unsafe_allow_html=True)

                for r in registros_vista:
                    d = r["DÍA"] 
                    clave_r = r["CLAVE"]
                    fecha_fila = r.get("FECHA")
                    if fecha_fila is not None:
                        w_day = fecha_fila.weekday()
                        iso_f = fecha_fila.strftime("%Y-%m-%d")
                    else:
                        w_day = 0
                        iso_f = ""
                    
                    es_festivo = iso_f in FERIADOS
                    
                    if es_festivo or w_day == 6:
                        clase_extra = "fila-festivo"
                        dia_txt = f"{d} (F)" if es_festivo else str(d)
                    elif w_day == 5:
                        clase_extra = "fila-sabado"
                        dia_txt = str(d)
                    else:
                        clase_extra = ""
                        dia_txt = str(d)

                    ent_val = r["ENTRADA"].strip() if r["ENTRADA"].strip() else "&nbsp;"
                    sal_val = r["SALIDA"].strip() if r["SALIDA"].strip() else "&nbsp;"
                    hn_val = r["HORA EXTRA"].strip() if r["HORA EXTRA"].strip() else "&nbsp;"
                    hr_val = r["HORA RECARGO"].strip() if r["HORA RECARGO"].strip() else "&nbsp;"
                    ob_val = r["OBRA"].strip() if r["OBRA"].strip() else "&nbsp;"

                    if es_solo_lectura:
                        st.markdown(f'''
                        <div class="es-datos-6 contenedor-tabla-6 {clase_extra}">
                            <div>{dia_txt}</div>
                            <div>{ent_val}</div>
                            <div>{sal_val}</div>
                            <div>{hn_val}</div>
                            <div>{hr_val}</div>
                            <div>{ob_val}</div>
                        </div>
                        ''', unsafe_allow_html=True)
                    else:
                        c_fila, c_lapiz = st.columns([93, 7])

                        with c_fila:
                            st.markdown(f'''
                            <div class="es-datos-6 contenedor-tabla-6 {clase_extra}">
                                <div>{dia_txt}</div>
                                <div>{ent_val}</div>
                                <div>{sal_val}</div>
                                <div>{hn_val}</div>
                                <div>{hr_val}</div>
                                <div>{ob_val}</div>
                            </div>
                            ''', unsafe_allow_html=True)

                        with c_lapiz:
                            if st.button("✏️", key=f"btn_lapiz_{clave_r}"):
                                if st.session_state.get("dia_en_edicion") == clave_r:
                                    st.session_state["dia_en_edicion"] = None
                                else:
                                    st.session_state["dia_en_edicion"] = clave_r
                                st.rerun()

                    if not es_solo_lectura and st.session_state.get("dia_en_edicion") == clave_r:
                        datos_d = dict_por_dia.get(clave_r, {})
                        val_e = str_a_time(datos_d.get("entrada", ""))
                        val_s = str_a_time(datos_d.get("salida", ""))
                        val_o = datos_d.get("obra", "")

                        opciones_edicion = list(lista_obras)
                        if val_o and not any(o.upper() == val_o.strip().upper() for o in opciones_edicion):
                            opciones_edicion.insert(0, val_o)
                        
                        idx_o = 0
                        for i_opc, opc_txt in enumerate(opciones_edicion):
                            if opc_txt.strip().upper() == val_o.strip().upper() or obtener_sigla_obra(opc_txt) == obtener_sigla_obra(val_o):
                                idx_o = i_opc
                                break

                        with st.form(key=f"form_inline_dia_{clave_r}"):
                            c1e, c2e = st.columns(2)
                            with c1e:
                                edit_ent = st.time_input("Entrada", value=val_e, key=f"re_{clave_r}")
                            with c2e:
                                edit_sal = st.time_input(
                                    "Salida",
                                    value=val_s,
                                    key=f"rs_{clave_r}"
                                )
                                st.markdown('<div style="font-size:0.68rem; color:var(--texto-secundario); margin-top:-10px; margin-bottom:4px;">Para 24:00 elige 00:00</div>', unsafe_allow_html=True)
                            
                            edit_ob = st.selectbox("Obra", options=opciones_edicion, index=idx_o, key=f"ro_{clave_r}")

                            st.write("")
                            b1, b2 = st.columns(2)
                            with b1:
                                btn_guardar_edit = st.form_submit_button("💾 Guardar Cambios", use_container_width=True)
                            with b2:
                                btn_borrar_edit = st.form_submit_button("🧹 Limpiar Registro", use_container_width=True)

                            if btn_guardar_edit:
                                es_especial_edit = edit_ob and edit_ob.strip().upper() in OBRAS_ESPECIALES
                                if not edit_ob:
                                    st.warning("⚠️ Debes seleccionar Obra.")
                                elif not es_especial_edit and (edit_ent is None or edit_sal is None):
                                    st.warning("⚠️ Debes completar Entrada y Salida.")
                                else:
                                    try:
                                        fila_n = datos_d.get("fila_sheet", fila_segun_dia(d))
                                        obra_edit_completa = str(edit_ob).strip()

                                        if es_especial_edit:
                                            hoja_usuario.update(f"C{fila_n}:D{fila_n}", [["-", "-"]], value_input_option="RAW")
                                            hoja_usuario.update(f"G{fila_n}", [[obra_edit_completa]], value_input_option="RAW")
                                        else:
                                            ent_str = edit_ent.strftime("%H:%M")
                                            sal_str = formatear_hora_salida(edit_sal)
                                            hoja_usuario.update(f"C{fila_n}:D{fila_n}", [[ent_str, sal_str]], value_input_option="USER_ENTERED")
                                            hoja_usuario.update(f"G{fila_n}", [[obra_edit_completa]], value_input_option="USER_ENTERED")

                                        actualizar_celda_mes_resumen(nombre_trabajador, d, obra_edit_completa, fin_mes.month)

                                        if "filas_planilla" in st.session_state:
                                            del st.session_state["filas_planilla"]
                                        obtener_resumen_individual_optimizado.clear()
                                        st.session_state["dia_en_edicion"] = None
                                        st.rerun()
                                    except Exception as err:
                                        st.error(f"Error al guardar cambios: {err}")

                            if btn_borrar_edit:
                                try:
                                    fila_n = datos_d.get("fila_sheet", fila_segun_dia(d))
                                    hoja_usuario.update(f"C{fila_n}:D{fila_n}", [["", ""]], value_input_option="USER_ENTERED")
                                    hoja_usuario.update(f"G{fila_n}", [[""]], value_input_option="USER_ENTERED")

                                    actualizar_celda_mes_resumen(nombre_trabajador, d, "", fin_mes.month)

                                    if "filas_planilla" in st.session_state:
                                        del st.session_state["filas_planilla"]
                                    obtener_resumen_individual_optimizado.clear()
                                    st.session_state["dia_en_edicion"] = None
                                    st.session_state["vista_actual"] = "REGISTRO"
                                    st.rerun()
                                except Exception as err:
                                    st.error(f"Error al limpiar registro: {err}")

            else:
                st.info("Aún no tienes jornadas registradas en este mes.")

            st.markdown("---")

            if REPORTLAB_DISPONIBLE:
                nombre_archivo_pdf = f"Horas_{nombre_trabajador.replace(' ', '_')}_{mes_pdf_year}{mes_pdf_num:02d}.pdf"

                st.download_button(
                    label="📄 DESCARGAR HORAS DEL MES EN PDF",
                    data=lambda: generar_pdf_horas(
                        nombre_trabajador,
                        registros_vista,
                        val_hn_str,
                        val_hr_str,
                        periodo_pdf
                    ) or b"",
                    file_name=nombre_archivo_pdf,
                    mime="application/pdf",
                    use_container_width=True
                )
