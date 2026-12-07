from modulo_ncf_dgii import render_consulta_ncf, analizar_ncf_completo
from modulo_bancos_rd import BANCOS_RD, conciliar_banco_rd
from modulo_rnc_dgii import render_consulta_rnc, cargar_padron_dgii, consultar_rnc_rapido
import os
import sys
import re
import io
import sqlite3
import difflib
from datetime import datetime
import pandas as pd
import streamlit as st
import plotly.express as px
import openpyxl
from openpyxl.styles import Font, PatternFill, Border, Side
from docx import Document
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

try:
    import fitz
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    from PIL import Image
    import pytesseract
    HAS_OCR = True
except ImportError:
    HAS_OCR = False

st.set_page_config(page_title="BASA Suite Fiscal DGII & NIIF", page_icon="🇩🇴", layout="wide")
DB_PATH = os.path.join(BASE_DIR, "basa_suite_fiscal_multiempresa.db")

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS empresas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rnc TEXT UNIQUE NOT NULL,
        razon_social TEXT NOT NULL,
        usuario TEXT NOT NULL,
        clave TEXT NOT NULL,
        fecha_registro TEXT
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS operaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        empresa_rnc TEXT NOT NULL,
        formato TEXT NOT NULL,
        periodo TEXT NOT NULL,
        rnc_contraparte TEXT,
        nombre_contraparte TEXT,
        tipo_id TEXT DEFAULT '1',
        tipo_bienes_servicios TEXT DEFAULT '02',
        ncf TEXT NOT NULL,
        ncf_modificado TEXT DEFAULT '',
        fecha_comprobante TEXT,
        fecha_pago TEXT,
        monto_servicios REAL DEFAULT 0.0,
        monto_bienes REAL DEFAULT 0.0,
        total_facturado REAL DEFAULT 0.0,
        itbis_facturado REAL DEFAULT 0.0,
        itbis_retenido REAL DEFAULT 0.0,
        itbis_costo REAL DEFAULT 0.0,
        itbis_adelantar REAL DEFAULT 0.0,
        tipo_retencion_isr TEXT DEFAULT '',
        monto_retencion_isr REAL DEFAULT 0.0,
        forma_pago TEXT DEFAULT '01',
        tipo_anulacion TEXT DEFAULT '',
        validado TEXT DEFAULT 'SÍ',
        observacion TEXT DEFAULT '',
        UNIQUE(empresa_rnc, formato, ncf)
    )""")
    conn.commit()
    conn.close()

def autenticar_usuario(u, c):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, rnc, razon_social, usuario FROM empresas WHERE (usuario = ? OR rnc = ?) AND clave = ?",
        (u.strip(), re.sub(r"\D", "", u), c.strip())
    )
    row = cur.fetchone()
    conn.close()
    return {"id": row[0], "rnc": row[1], "razon_social": row[2], "usuario": row[3]} if row else None

def registrar_empresa(rnc, razon, u, c):
    rc = re.sub(r"\D", "", rnc)
    if len(rc) not in (9, 11):
        return False, "El RNC debe tener 9 dígitos o la Cédula 11 dígitos."
    if not razon.strip() or not u.strip() or not c.strip():
        return False, "Todos los campos son obligatorios."
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO empresas (rnc, razon_social, usuario, clave, fecha_registro) VALUES (?,?,?,?,?)",
            (rc, razon.strip().upper(), u.strip(), c.strip(), datetime.now().strftime("%Y-%m-%d"))
        )
        conn.commit()
        return True, "Empresa registrada correctamente."
    except sqlite3.IntegrityError:
        return False, "El RNC ya está registrado."
    finally:
        conn.close()

def listar_empresas():
    conn = get_conn()
    df = pd.read_sql_query("SELECT rnc, razon_social, usuario, fecha_registro FROM empresas", conn)
    conn.close()
    return df

def guardar_operacion(rnc_emp, op):
    conn = get_conn()
    try:
        conn.execute("""INSERT OR REPLACE INTO operaciones (
            empresa_rnc, formato, periodo, rnc_contraparte, nombre_contraparte,
            tipo_id, tipo_bienes_servicios, ncf, ncf_modificado, fecha_comprobante,
            fecha_pago, monto_servicios, monto_bienes, total_facturado, itbis_facturado,
            itbis_retenido, itbis_costo, itbis_adelantar, tipo_retencion_isr,
            monto_retencion_isr, forma_pago, tipo_anulacion, validado, observacion
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
            rnc_emp, op.get("formato", "606"), op.get("periodo", datetime.now().strftime("%Y%m")),
            op.get("rnc_contraparte", ""), op.get("nombre_contraparte", ""), op.get("tipo_id", "1"),
            op.get("tipo_bienes_servicios", "02"), op["ncf"], op.get("ncf_modificado", ""),
            op.get("fecha_comprobante", ""), op.get("fecha_pago", ""), float(op.get("monto_servicios", 0)),
            float(op.get("monto_bienes", 0)), float(op.get("total_facturado", 0)), float(op.get("itbis_facturado", 0)),
            float(op.get("itbis_retenido", 0)), float(op.get("itbis_costo", 0)), float(op.get("itbis_adelantar", 0)),
            op.get("tipo_retencion_isr", ""), float(op.get("monto_retencion_isr", 0)), op.get("forma_pago", "01"),
            op.get("tipo_anulacion", ""), op.get("validado", "SÍ"), op.get("observacion", "")
        ))
        conn.commit()
        return True
    except Exception as e:
        st.error(f"Error guardando: {e}")
        return False
    finally:
        conn.close()

def obtener_operaciones(rnc_emp, fmt="TODOS", per="TODOS"):
    conn = get_conn()
    q = "SELECT * FROM operaciones WHERE empresa_rnc = ?"
    p = [rnc_emp]
    if fmt != "TODOS":
        q += " AND formato = ?"
        p.append(fmt)
    if per != "TODOS":
        q += " AND periodo = ?"
        p.append(per)
    df = pd.read_sql_query(q + " ORDER BY fecha_comprobante DESC, id DESC", conn, params=p)
    conn.close()
    return df

def eliminar_operacion(op_id, rnc_emp):
    conn = get_conn()
    conn.execute("DELETE FROM operaciones WHERE id = ? AND empresa_rnc = ?", (int(op_id), rnc_emp))
    conn.commit()
    conn.close()

class MotorIALocal:
    def __init__(self):
        datos = [
            ("SUELDOS SALARIOS NOMINA EMPLEADOS TSS", "01", "5101 - Gastos de Personal"),
            ("FERRETERIA MATERIALES ELECTRICOS CEMENTO TUBO PINTURA", "02", "5201 - Materiales y Suministros"),
            ("GASOLINA PREMIUM DIESEL COMBUSTIBLE ESTACION TOTAL ABENSA", "02", "5202 - Combustibles y Lubricantes"),
            ("ALINEACION BALANCEO REPUESTOS FILTRO ACEITE TALLER MECANICA", "02", "5203 - Mantenimiento Vehículos"),
            ("SUPERMERCADO SIRENA PRICESMART JUMBO PAPELERIA LIMPIEZA", "02", "5204 - Suministros Oficina y Limpieza"),
            ("MENSAJERIA COURIER TRANSPORTE ENVIO DOCPAK", "02", "5205 - Fletes y Mensajería"),
            ("ALQUILER LOCAL ARRENDAMIENTO OFICINA NAVE", "03", "5206 - Arrendamientos"),
            ("REPARACION COMPUTADORA MANTENIMIENTO AIRE ACONDICIONADO", "04", "5207 - Reparaciones y Mantenimiento"),
            ("RESTAURANTE COMIDA CATERING HOTEL REPRESENTACION", "05", "5208 - Gastos de Representación"),
            ("SEGURO VEHICULO POLIZA SALUD RIESGOS", "06", "5209 - Seguros"),
            ("COMISION BANCARIA INTERESES PRESTAMO BANRESERVAS BHD", "07", "5301 - Gastos Financieros"),
            ("HONORARIOS LEGALES CONTABILIDAD AUDITORIA CONSULTORIA", "02", "5210 - Honorarios Profesionales"),
            ("TELEFONO INTERNET CLARO ALTICE ELECTRICIDAD EDEESTE", "02", "5211 - Servicios Básicos"),
        ]
        self.vectorizer = TfidfVectorizer()
        X = self.vectorizer.fit_transform([x[0] for x in datos])
        self.clf_cat = MultinomialNB().fit(X, [x[1] for x in datos])
        self.clf_cta = MultinomialNB().fit(X, [x[2] for x in datos])

    def clasificar_texto(self, texto: str):
        if not texto or not str(texto).strip():
            return "02", "5201 - Materiales y Suministros"
        X_t = self.vectorizer.transform([str(texto).upper()])
        return self.clf_cat.predict(X_t)[0], self.clf_cta.predict(X_t)[0]

IA_LOCAL = MotorIALocal()

def validar_registro_dgii(op: dict, empresa_rnc: str) -> dict:
    errores = []
    formato = op.get("formato", "606")
    rnc_c = re.sub(r"\D", "", str(op.get("rnc_contraparte", "")))
    ncf = str(op.get("ncf", "")).strip().upper()
    nombre = str(op.get("nombre_contraparte", "")).upper()
    tipo_id = "1" if len(rnc_c) == 9 else ("2" if len(rnc_c) == 11 else "3")

    if formato == "606" and len(rnc_c) not in (9, 11):
        errores.append("RNC/Cédula del proveedor inválido (9 u 11 dígitos).")
    if any(k in nombre for k in ["HOJA 2", "HOJA 3", "COPIA"]):
        errores.append("Documento anexo o copia duplicada excluida.")
    if formato == "606":
        if not (re.match(r"^(E31|E33|E34)\d{10}$", ncf) or re.match(r"^(B01|B03|B04|B11|B13|B14|B15)\d{8}$", ncf)):
            if re.match(r"^(E32|B02)\d+$", ncf):
                errores.append("Factura de Consumo (B02/E32) - No otorga crédito fiscal en 606.")
            else:
                errores.append("Estructura de NCF no válida para crédito fiscal.")
    elif formato in ("607", "608"):
        if not (re.match(r"^E\d{12}$", ncf) or re.match(r"^B\d{10}$", ncf)):
            errores.append("Estructura de NCF inválida.")

    m_serv = float(op.get("monto_servicios", 0.0) or 0.0)
    m_bien = float(op.get("monto_bienes", 0.0) or 0.0)
    if m_serv == 0.0 and m_bien == 0.0 and float(op.get("total_facturado", 0.0) or 0.0) > 0:
        m_bien = float(op.get("total_facturado", 0.0))

    total = round(m_serv + m_bien, 2)
    itbis = float(op.get("itbis_facturado", 0.0) or 0.0)
    if total <= 0 and formato != "608":
        errores.append("El monto facturado debe ser mayor a cero.")

    validado = "SÍ" if len(errores) == 0 else "NO"
    itbis_ret = float(op.get("itbis_retenido", 0.0) or 0.0)
    if formato == "606" and validado == "SÍ" and m_serv > 0 and itbis > 0 and itbis_ret == 0:
        if tipo_id == "2" or "SEGURIDAD" in nombre:
            itbis_ret = itbis
        elif any(k in nombre for k in ["CONSULTOR", "HONORARIO", "LEGAL", "AUDITOR", "SERVICIO"]):
            itbis_ret = round(itbis * 0.30, 2)

    fecha_comp = re.sub(r"\D", "", str(op.get("fecha_comprobante", "")))
    if len(fecha_comp) != 8:
        fecha_comp = datetime.now().strftime("%Y%m%d")
    cat_ia, _ = IA_LOCAL.clasificar_texto(nombre)

    return {
        "empresa_rnc": empresa_rnc, "formato": formato, "periodo": fecha_comp[:6],
        "rnc_contraparte": rnc_c, "nombre_contraparte": nombre or "CONTRAPARTE SIN NOMBRE",
        "tipo_id": tipo_id, "tipo_bienes_servicios": op.get("tipo_bienes_servicios") or cat_ia,
        "ncf": ncf, "ncf_modificado": str(op.get("ncf_modificado", "")).strip().upper(),
        "fecha_comprobante": fecha_comp,
        "fecha_pago": re.sub(r"\D", "", str(op.get("fecha_pago", ""))) or fecha_comp,
        "monto_servicios": m_serv, "monto_bienes": m_bien, "total_facturado": total,
        "itbis_facturado": itbis, "itbis_retenido": itbis_ret,
        "itbis_costo": 0.0 if validado == "SÍ" else itbis,
        "itbis_adelantar": itbis if validado == "SÍ" else 0.0,
        "tipo_retencion_isr": str(op.get("tipo_retencion_isr", "")),
        "monto_retencion_isr": float(op.get("monto_retencion_isr", 0.0) or 0.0),
        "forma_pago": str(op.get("forma_pago", "01")).zfill(2),
        "tipo_anulacion": str(op.get("tipo_anulacion", "")),
        "validado": validado,
        "observacion": "Validado 100/100 DGII." if validado == "SÍ" else " | ".join(errores)
    }

class MotorIALocal:
    def __init__(self):
        datos = [
            ("SUELDOS SALARIOS NOMINA EMPLEADOS TSS", "01", "5101 - Gastos de Personal"),
            ("FERRETERIA MATERIALES ELECTRICOS CEMENTO TUBO PINTURA", "02", "5201 - Materiales y Suministros"),
            ("GASOLINA PREMIUM DIESEL COMBUSTIBLE ESTACION TOTAL ABENSA", "02", "5202 - Combustibles y Lubricantes"),
            ("ALINEACION BALANCEO REPUESTOS FILTRO ACEITE TALLER MECANICA", "02", "5203 - Mantenimiento Vehículos"),
            ("SUPERMERCADO SIRENA PRICESMART JUMBO PAPELERIA LIMPIEZA", "02", "5204 - Suministros Oficina y Limpieza"),
            ("MENSAJERIA COURIER TRANSPORTE ENVIO DOCPAK", "02", "5205 - Fletes y Mensajería"),
            ("ALQUILER LOCAL ARRENDAMIENTO OFICINA NAVE", "03", "5206 - Arrendamientos"),
            ("REPARACION COMPUTADORA MANTENIMIENTO AIRE ACONDICIONADO", "04", "5207 - Reparaciones y Mantenimiento"),
            ("RESTAURANTE COMIDA CATERING HOTEL REPRESENTACION", "05", "5208 - Gastos de Representación"),
            ("SEGURO VEHICULO POLIZA SALUD RIESGOS", "06", "5209 - Seguros"),
            ("COMISION BANCARIA INTERESES PRESTAMO BANRESERVAS BHD", "07", "5301 - Gastos Financieros"),
            ("HONORARIOS LEGALES CONTABILIDAD AUDITORIA CONSULTORIA", "02", "5210 - Honorarios Profesionales"),
            ("TELEFONO INTERNET CLARO ALTICE ELECTRICIDAD EDEESTE", "02", "5211 - Servicios Básicos"),
        ]
        self.vectorizer = TfidfVectorizer()
        X = self.vectorizer.fit_transform([x[0] for x in datos])
        self.clf_cat = MultinomialNB().fit(X, [x[1] for x in datos])
        self.clf_cta = MultinomialNB().fit(X, [x[2] for x in datos])

    def clasificar_texto(self, texto: str):
        if not texto or not str(texto).strip():
            return "02", "5201 - Materiales y Suministros"
        X_t = self.vectorizer.transform([str(texto).upper()])
        return self.clf_cat.predict(X_t)[0], self.clf_cta.predict(X_t)[0]

IA_LOCAL = MotorIALocal()

def validar_registro_dgii(op: dict, empresa_rnc: str) -> dict:
    errores = []
    formato = op.get("formato", "606")
    rnc_c = re.sub(r"\D", "", str(op.get("rnc_contraparte", "")))
    ncf = str(op.get("ncf", "")).strip().upper()
    nombre = str(op.get("nombre_contraparte", "")).upper()
    tipo_id = "1" if len(rnc_c) == 9 else ("2" if len(rnc_c) == 11 else "3")

    if formato == "606" and len(rnc_c) not in (9, 11):
        errores.append("RNC/Cédula del proveedor inválido (9 u 11 dígitos).")
    if any(k in nombre for k in ["HOJA 2", "HOJA 3", "COPIA"]):
        errores.append("Documento anexo o copia duplicada excluida.")
    if formato == "606":
        if not (re.match(r"^(E31|E33|E34)\d{10}$", ncf) or re.match(r"^(B01|B03|B04|B11|B13|B14|B15)\d{8}$", ncf)):
            if re.match(r"^(E32|B02)\d+$", ncf):
                errores.append("Factura de Consumo (B02/E32) - No otorga crédito fiscal en 606.")
            else:
                errores.append("Estructura de NCF no válida para crédito fiscal.")
    elif formato in ("607", "608"):
        if not (re.match(r"^E\d{12}$", ncf) or re.match(r"^B\d{10}$", ncf)):
            errores.append("Estructura de NCF inválida.")

    m_serv = float(op.get("monto_servicios", 0.0) or 0.0)
    m_bien = float(op.get("monto_bienes", 0.0) or 0.0)
    if m_serv == 0.0 and m_bien == 0.0 and float(op.get("total_facturado", 0.0) or 0.0) > 0:
        m_bien = float(op.get("total_facturado", 0.0))

    total = round(m_serv + m_bien, 2)
    itbis = float(op.get("itbis_facturado", 0.0) or 0.0)
    if total <= 0 and formato != "608":
        errores.append("El monto facturado debe ser mayor a cero.")

    validado = "SÍ" if len(errores) == 0 else "NO"
    itbis_ret = float(op.get("itbis_retenido", 0.0) or 0.0)
    if formato == "606" and validado == "SÍ" and m_serv > 0 and itbis > 0 and itbis_ret == 0:
        if tipo_id == "2" or "SEGURIDAD" in nombre:
            itbis_ret = itbis
        elif any(k in nombre for k in ["CONSULTOR", "HONORARIO", "LEGAL", "AUDITOR", "SERVICIO"]):
            itbis_ret = round(itbis * 0.30, 2)

    fecha_comp = re.sub(r"\D", "", str(op.get("fecha_comprobante", "")))
    if len(fecha_comp) != 8:
        fecha_comp = datetime.now().strftime("%Y%m%d")
    cat_ia, _ = IA_LOCAL.clasificar_texto(nombre)

    return {
        "empresa_rnc": empresa_rnc, "formato": formato, "periodo": fecha_comp[:6],
        "rnc_contraparte": rnc_c, "nombre_contraparte": nombre or "CONTRAPARTE SIN NOMBRE",
        "tipo_id": tipo_id, "tipo_bienes_servicios": op.get("tipo_bienes_servicios") or cat_ia,
        "ncf": ncf, "ncf_modificado": str(op.get("ncf_modificado", "")).strip().upper(),
        "fecha_comprobante": fecha_comp,
        "fecha_pago": re.sub(r"\D", "", str(op.get("fecha_pago", ""))) or fecha_comp,
        "monto_servicios": m_serv, "monto_bienes": m_bien, "total_facturado": total,
        "itbis_facturado": itbis, "itbis_retenido": itbis_ret,
        "itbis_costo": 0.0 if validado == "SÍ" else itbis,
        "itbis_adelantar": itbis if validado == "SÍ" else 0.0,
        "tipo_retencion_isr": str(op.get("tipo_retencion_isr", "")),
        "monto_retencion_isr": float(op.get("monto_retencion_isr", 0.0) or 0.0),
        "forma_pago": str(op.get("forma_pago", "01")).zfill(2),
        "tipo_anulacion": str(op.get("tipo_anulacion", "")),
        "validado": validado,
        "observacion": "Validado 100/100 DGII." if validado == "SÍ" else " | ".join(errores)
    }

def extraer_datos_texto(nombre_archivo: str, texto: str, rnc_empresa: str) -> dict:
    texto_up = texto.upper()
    lineas = [l.strip() for l in texto.splitlines() if l.strip()]
    rncs = re.findall(r"\b(\d{9}|\d{11})\b", texto_up)
    rnc_prov = next((r for r in rncs if r != rnc_empresa), "")

    nombre_prov = ""
    for l in lineas[:6]:
        if any(k in l.upper() for k in [
            "SRL", "S.R.L", "SA", "S.A", "EIRL", "ESTACION", "FERRE",
            "IMPORT", "SUPER", "SIRENA", "PRICESMART", "ABENSA", "BLOQUES", "CERVICENTRO"
        ]):
            nombre_prov = l.upper()
            break
    if not nombre_prov and lineas:
        nombre_prov = lineas[0].upper()[:45]

    m_ncf = re.search(r"\b(E3[1234]\d{10}|B0[1234]\d{8}|B1[1345]\d{8})\b", texto_up)
    ncf = m_ncf.group(1) if m_ncf else ""

    fecha_fmt = datetime.now().strftime("%Y%m%d")
    m_fec1 = re.search(r"\b(\d{2})[/\-](\d{2})[/\-](20\d{2})\b", texto_up)
    m_fec2 = re.search(r"\b(20\d{2})[/\-](\d{2})[/\-](\d{2})\b", texto_up)
    if m_fec1:
        fecha_fmt = f"{m_fec1.group(3)}{m_fec1.group(2)}{m_fec1.group(1)}"
    elif m_fec2:
        fecha_fmt = f"{m_fec2.group(1)}{m_fec2.group(2)}{m_fec2.group(3)}"

    itbis_val = 0.0
    m_itb = re.search(r"(?:ITBIS|I\.T\.B\.I\.S\.)[^\d\n]*(\d[\d,]*\.\d{2})", texto_up)
    if m_itb:
        itbis_val = float(m_itb.group(1).replace(",", ""))

    montos = [float(x.replace(",", "")) for x in re.findall(r"\b(\d[\d,]*\.\d{2})\b", texto_up)]
    total_bruto = max(montos) if montos else 0.0
    subtotal_neto = round(total_bruto - itbis_val, 2) if total_bruto >= itbis_val else total_bruto

    es_servicio = any(k in texto_up for k in [
        "ALINEACION", "BALANCEO", "HONORARIO", "SERVICIO", "MENSAJERIA", "REPARACION", "MANTENIMIENTO"
    ])
    m_serv = subtotal_neto if es_servicio else 0.0
    m_bien = 0.0 if es_servicio else subtotal_neto

    forma_pago = "03" if any(k in texto_up for k in ["TARJETA", "VISA", "MASTERCARD"]) else (
        "02" if any(k in texto_up for k in ["CHEQUE", "TRANSFERENCIA"]) else "01"
    )

    return {
        "formato": "606", "rnc_contraparte": rnc_prov,
        "nombre_contraparte": nombre_prov or f"DOC {nombre_archivo[:25]}",
        "ncf": ncf, "fecha_comprobante": fecha_fmt, "fecha_pago": fecha_fmt,
        "monto_bienes": m_bien, "monto_servicios": m_serv,
        "itbis_facturado": itbis_val, "forma_pago": forma_pago
    }

def procesar_archivo_universal(arch, rnc_empresa: str) -> list:
    ext = arch.name.split(".")[-1].lower()
    registros = []
    if ext == "pdf" and HAS_PYMUPDF:
        doc_pdf = fitz.open(stream=arch.read(), filetype="pdf")
        for idx_p, page in enumerate(doc_pdf, start=1):
            txt_p = page.get_text()
            if not txt_p.strip() and HAS_OCR:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                txt_p = pytesseract.image_to_string(img)
            if txt_p.strip():
                reg = extraer_datos_texto(f"{arch.name}_P{idx_p}", txt_p, rnc_empresa)
                if reg["ncf"]:
                    registros.append(reg)
    elif ext in ("jpg", "jpeg", "png", "webp") and HAS_OCR:
        img = Image.open(arch)
        txt_img = pytesseract.image_to_string(img)
        reg = extraer_datos_texto(arch.name, txt_img, rnc_empresa)
        if reg["ncf"]:
            registros.append(reg)
    elif ext in ("xlsx", "xls", "csv"):
        df_i = pd.read_csv(arch) if ext == "csv" else pd.read_excel(arch)
        for _, r in df_i.iterrows():
            rnc_v = str(r.get("RNC", r.get("rnc_contraparte", "")))
            ncf_v = str(r.get("NCF", r.get("ncf", "")))
            if rnc_v and ncf_v and ncf_v != "nan":
                fec_v = str(r.get("Fecha", r.get("fecha_comprobante", datetime.now().strftime("%Y%m%d")))).replace("-", "")[:8]
                registros.append({
                    "formato": str(r.get("Formato", "606")), "rnc_contraparte": rnc_v,
                    "nombre_contraparte": str(r.get("Proveedor", r.get("nombre_contraparte", "PROVEEDOR"))),
                    "ncf": ncf_v, "fecha_comprobante": fec_v, "fecha_pago": fec_v,
                    "monto_bienes": float(r.get("Bienes", r.get("monto_bienes", 0)) or 0),
                    "monto_servicios": float(r.get("Servicios", r.get("monto_servicios", 0)) or 0),
                    "itbis_facturado": float(r.get("ITBIS", r.get("itbis_facturado", 0)) or 0),
                })
    elif ext == "docx":
        doc_w = Document(arch)
        full_txt = "\n".join([p.text for p in doc_w.paragraphs])
        reg = extraer_datos_texto(arch.name, full_txt, rnc_empresa)
        if reg["ncf"]:
            registros.append(reg)
    return registros

def importar_txt_historico_dgii(empresa_rnc: str, contenido: str):
    lines = contenido.splitlines()
    if not lines or "|" not in lines[0]:
        return 0, "Formato TXT no válido."
    hdr = lines[0].split("|")
    fmt_t = hdr[0] if hdr[0] in ("606", "607", "608") else "606"
    per_t = hdr[2] if len(hdr) > 2 else datetime.now().strftime("%Y%m")
    count = 0
    for l in lines[1:]:
        cols = l.split("|")
        if fmt_t == "606" and len(cols) >= 11:
            op_t = validar_registro_dgii({
                "formato": "606", "rnc_contraparte": cols[0],
                "nombre_contraparte": f"IMPORTADO TXT {cols[0]}",
                "tipo_bienes_servicios": cols[2], "ncf": cols[3], "ncf_modificado": cols[4],
                "fecha_comprobante": cols[5], "fecha_pago": cols[6],
                "monto_servicios": float(cols[7] or 0), "monto_bienes": float(cols[8] or 0),
                "itbis_facturado": float(cols[10] or 0),
                "forma_pago": cols[22] if len(cols) > 22 else "01"
            }, empresa_rnc)
            if guardar_operacion(empresa_rnc, op_t):
                count += 1
        elif fmt_t == "607" and len(cols) >= 9:
            op_t = validar_registro_dgii({
                "formato": "607", "rnc_contraparte": cols[0],
                "nombre_contraparte": f"CLIENTE TXT {cols[0]}", "ncf": cols[2],
                "fecha_comprobante": cols[5], "total_facturado": float(cols[7] or 0),
                "itbis_facturado": float(cols[8] or 0),
            }, empresa_rnc)
            if guardar_operacion(empresa_rnc, op_t):
                count += 1
    return count, f"Se importaron {count} registros históricos del período {per_t} (Formato {fmt_t})."

def generar_txt_oficial_dgii(df_fmt: pd.DataFrame, empresa_rnc: str, periodo: str, formato: str) -> str:
    df_val = df_fmt[df_fmt["validado"] == "SÍ"]
    per_out = periodo if periodo != "TODOS" else datetime.now().strftime("%Y%m")
    lineas = [f"{formato}|{empresa_rnc}|{per_out}|{len(df_val)}"]
    for _, r in df_val.iterrows():
        if formato == "606":
            fila = [
                r["rnc_contraparte"], r["tipo_id"], r["tipo_bienes_servicios"], r["ncf"],
                r["ncf_modificado"], r["fecha_comprobante"], r["fecha_pago"],
                f"{r['monto_servicios']:.2f}", f"{r['monto_bienes']:.2f}", f"{r['total_facturado']:.2f}",
                f"{r['itbis_facturado']:.2f}", f"{r['itbis_retenido']:.2f}", "0.00",
                f"{r['itbis_costo']:.2f}", f"{r['itbis_adelantar']:.2f}", "0.00",
                r["tipo_retencion_isr"], f"{r['monto_retencion_isr']:.2f}", "0.00",
                "0.00", "0.00", "0.00", r["forma_pago"]
            ]
        elif formato == "607":
            fila = [
                r["rnc_contraparte"], r["tipo_id"], r["ncf"], r["ncf_modificado"],
                "01", r["fecha_comprobante"], "", f"{r['total_facturado']:.2f}",
                f"{r['itbis_facturado']:.2f}", f"{r['itbis_retenido']:.2f}", "0.00",
                "0.00", "0.00", "0.00", "0.00", "0.00",
                f"{r['total_facturado']:.2f}" if r["forma_pago"] == "01" else "0.00",
                f"{r['total_facturado']:.2f}" if r["forma_pago"] == "02" else "0.00",
                f"{r['total_facturado']:.2f}" if r["forma_pago"] == "03" else "0.00",
                "0.00", "0.00", "0.00", "0.00"
            ]
        else:
            fila = [r["ncf"], r["fecha_comprobante"], r.get("tipo_anulacion", "02")]
        lineas.append("|".join(str(x) for x in fila))
    return "\n".join(lineas)

def generar_word_incidencias(emp: dict, df_incidencias: pd.DataFrame) -> bytes:
    doc = Document()
    doc.add_heading("INFORME TÉCNICO DE INCIDENCIAS FISCALES (DGII)", level=1)
    doc.add_paragraph(f"Contribuyente: {emp['razon_social']} | RNC: {emp['rnc']}")
    doc.add_paragraph(f"Total de comprobantes con incidencias: {len(df_incidencias)}")
    if not df_incidencias.empty:
        tabla = doc.add_table(rows=1, cols=5)
        tabla.style = "Table Grid"
        hdr = tabla.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text, hdr[3].text, hdr[4].text = "Formato", "Contraparte", "NCF", "Monto", "Motivo"
        for _, r in df_incidencias.iterrows():
            c = tabla.add_row().cells
            c[0].text, c[1].text, c[2].text = str(r["formato"]), str(r["nombre_contraparte"]), str(r["ncf"])
            c[3].text, c[4].text = f"{float(r['total_facturado']):,.2f}", str(r["observacion"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def construir_estados_financieros_niif(df_filtrado: pd.DataFrame, cap_ini: float, efe_ini: float):
    df_606 = df_filtrado[(df_filtrado["formato"] == "606") & (df_filtrado["validado"] == "SÍ")]
    df_607 = df_filtrado[(df_filtrado["formato"] == "607") & (df_filtrado["validado"] == "SÍ")]
    ingresos = float(df_607["total_facturado"].sum())
    gastos = float(df_606["total_facturado"].sum())
    utilidad_antes_isr = ingresos - gastos
    isr_estimado = round(max(0.0, utilidad_antes_isr * 0.27), 2)
    utilidad_neta = utilidad_antes_isr - isr_estimado
    itbis_neto = float(df_607["itbis_facturado"].sum()) - float(df_606["itbis_adelantar"].sum())
    efectivo_final = efe_ini + ingresos - gastos
    itbis_favor = max(0.0, -itbis_neto)
    itbis_pagar = max(0.0, itbis_neto)

    df_res = pd.DataFrame([
        {"Rubro NIIF (NIC 1)": "Ingresos de Actividades Ordinarias (NIIF 15)", "Monto (RD$)": f"{ingresos:,.2f}"},
        {"Rubro NIIF (NIC 1)": "(-) Costos y Gastos Operativos Deducibles (606)", "Monto (RD$)": f"{-gastos:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Utilidad Operativa Antes de Impuestos", "Monto (RD$)": f"{utilidad_antes_isr:,.2f}"},
        {"Rubro NIIF (NIC 1)": "(-) Impuesto Sobre la Renta Estimado 27% (NIC 12)", "Monto (RD$)": f"{-isr_estimado:,.2f}"},
        {"Rubro NIIF (NIC 1)": "RESULTADO INTEGRAL NETO DEL PERÍODO", "Monto (RD$)": f"{utilidad_neta:,.2f}"},
    ])
    df_bal = pd.DataFrame([
        {"Rubro NIIF (NIC 1)": "Efectivo y Equivalentes al Efectivo (NIC 7)", "Monto (RD$)": f"{efectivo_final:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Crédito Fiscal ITBIS por Adelantar (DGII)", "Monto (RD$)": f"{itbis_favor:,.2f}"},
        {"Rubro NIIF (NIC 1)": "TOTAL ACTIVOS", "Monto (RD$)": f"{(efectivo_final + itbis_favor):,.2f}"},
        {"Rubro NIIF (NIC 1)": "ITBIS por Pagar (DGII)", "Monto (RD$)": f"{itbis_pagar:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Provisión ISR por Pagar (27%)", "Monto (RD$)": f"{isr_estimado:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Capital Social Suscrito y Pagado", "Monto (RD$)": f"{cap_ini:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Resultados Acumulados del Ejercicio", "Monto (RD$)": f"{utilidad_neta:,.2f}"},
        {"Rubro NIIF (NIC 1)": "TOTAL PASIVOS Y PATRIMONIO", "Monto (RD$)": f"{(itbis_pagar + isr_estimado + cap_ini + utilidad_neta):,.2f}"},
    ])
    return df_res, df_bal

def exportar_estados_niif_word(emp: dict, df_res: pd.DataFrame, df_bal: pd.DataFrame) -> bytes:
    doc = Document()
    doc.add_heading("ESTADOS FINANCIEROS PRELIMINARES (NIC 1 / NIIF)", level=1)
    doc.add_paragraph(f"Entidad: {emp['razon_social']} | RNC: {emp['rnc']}")
    for titulo, df_t in [("1. Estado de Resultados Integral", df_res), ("2. Estado de Situación Financiera", df_bal)]:
        doc.add_heading(titulo, level=2)
        t = doc.add_table(rows=1, cols=2)
        t.style = "Table Grid"
        t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Rubro Contable", "Monto (RD$)"
        for _, r in df_t.iterrows():
            c = t.add_row().cells
            c[0].text, c[1].text = str(r["Rubro NIIF (NIC 1)"]), str(r["Monto (RD$)"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()

def ejecutar_conciliacion_bancaria(df_banco: pd.DataFrame, df_ops: pd.DataFrame) -> pd.DataFrame:
    resultados, ops_usadas = [], set()
    for _, row in df_banco.iterrows():
        fecha_b = str(row.get("Fecha", "")).strip()
        desc_b = str(row.get("Descripcion", "")).upper().strip()
        debito = float(row.get("Debito", 0.0) or 0.0)
        credito = float(row.get("Credito", 0.0) or 0.0)
        tipo_mov = "DÉBITO (Salida)" if debito > 0 else "CRÉDITO (Entrada)"
        monto_b = debito if debito > 0 else credito
        fmt_esp = "606" if debito > 0 else "607"
        mejor_match, mejor_score = None, 0.0
        candidatos = df_ops[(df_ops["formato"] == fmt_esp) & (~df_ops["id"].isin(ops_usadas))]
        for _, op in candidatos.iterrows():
            total_op = round(float(op["total_facturado"]) + float(op["itbis_facturado"]), 2)
            if abs(monto_b - total_op) <= 1.00:
                sim = difflib.SequenceMatcher(None, desc_b, str(op["nombre_contraparte"]).upper()).ratio()
                if 0.70 + (0.30 * sim) > mejor_score:
                    mejor_score = 0.70 + (0.30 * sim)
                    mejor_match = op
        if mejor_match is not None:
            ops_usadas.add(mejor_match["id"])
            estatus = "✅ CONCILIADO 100%"
            detalle = f"NCF {mejor_match['ncf']} | {mejor_match['nombre_contraparte']}"
        else:
            estatus = "⚠️ PARTIDA EN TRÁNSITO / SIN NCF"
            detalle = "Débito sin factura en 606." if debito > 0 else "Crédito sin factura en 607."
        resultados.append({
            "Fecha_Banco": fecha_b, "Tipo_Movimiento": tipo_mov, "Descripcion_Banco": desc_b,
            "Monto_Banco": monto_b, "Estatus_Conciliacion": estatus, "Respaldo_Fiscal_DGII": detalle
        })
    return pd.DataFrame(resultados)

def generar_excel_it1_anexo_a(empresa_rnc: str, razon_social: str, periodo: str, df_ops: pd.DataFrame) -> bytes:
    wb = openpyxl.Workbook()
    header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    sub_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    font_white = Font(color="FFFFFF", bold=True, size=11)
    font_bold = Font(bold=True, size=10)
    thin = Border(left=Side(style='thin'), right=Side(style='thin'), top=Side(style='thin'), bottom=Side(style='thin'))

    df_606 = df_ops[(df_ops["formato"] == "606") & (df_ops["validado"] == "SÍ")]
    df_607 = df_ops[(df_ops["formato"] == "607") & (df_ops["validado"] == "SÍ")]
    ing_cf = df_607[df_607["ncf"].str.startswith(("E31", "B01"), na=False)]["total_facturado"].sum()
    ing_con = df_607[df_607["ncf"].str.startswith(("E32", "B02"), na=False)]["total_facturado"].sum()

    ws_a = wb.active
    ws_a.title = "Anexo_A_DGII"
    ws_a["A1"] = f"BORRADOR ANEXO A - {razon_social} (RNC: {empresa_rnc} | Período: {periodo})"
    ws_a["A1"].font, ws_a["A1"].fill = font_white, header_fill

    filas_a = [
        ["Casilla", "Concepto Oficial DGII - Anexo A", "Base Imponible (RD$)", "ITBIS (RD$)"],
        ["1", "Total Operaciones Reportadas en el 607", "=C5+C6", "=D5+D6"],
        ["2", "Operaciones con Crédito Fiscal (B01 / E31)", float(ing_cf), round(float(ing_cf) * 0.18, 2)],
        ["3", "Operaciones con Consumo (B02 / E32)", float(ing_con), round(float(ing_con) * 0.18, 2)],
        ["10", "Compras Locales de Bienes (606)", float(df_606["monto_bienes"].sum()), 0.00],
        ["11", "Servicios Locales Gravados (606)", float(df_606["monto_servicios"].sum()), 0.00],
        ["12", "Total ITBIS Deducible Reportado en 606", "=C8+C9", float(df_606["itbis_adelantar"].sum())],
    ]
    for r_idx, fila in enumerate(filas_a, start=3):
        for c_idx, val in enumerate(fila, start=1):
            cell = ws_a.cell(row=r_idx, column=c_idx, value=val)
            cell.border = thin
            if r_idx == 3:
                cell.fill, cell.font = sub_fill, font_bold
            if c_idx in (3, 4) and r_idx > 3:
                cell.number_format = "#,##0.00"

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()

init_db()
if "empresa_activa" not in st.session_state:
    st.session_state["empresa_activa"] = None

if st.session_state["empresa_activa"] is None:
    st.title("🇩🇴 BASA Suite Fiscal DGII & Financiera NIIF (IA Local)")
    tab_login, tab_registro = st.tabs(["🔐 Iniciar Sesión", "🏢 Registrar Nueva Empresa"])
    with tab_login:
        c1, c2 = st.columns(2)
        with c1:
            u = st.text_input("Usuario o RNC", value="admin")
            p = st.text_input("Contraseña", type="password", value="1234")
            if st.button("Ingresar a la Plataforma", type="primary"):
                emp = autenticar_usuario(u, p)
                if emp:
                    st.session_state["empresa_activa"] = emp
                    st.rerun()
                else:
                    st.error("Credenciales incorrectas.")
        with c2:
            st.dataframe(listar_empresas(), use_container_width=True)
    with tab_registro:
        with st.form("form_reg"):
            rnc_n = st.text_input("RNC o Cédula")
            raz_n = st.text_input("Razón Social")
            usr_n = st.text_input("Usuario")
            pas_n = st.text_input("Contraseña", type="password")
            if st.form_submit_button("Registrar Empresa"):
                ok, msg = registrar_empresa(rnc_n, raz_n, usr_n, pas_n)
                st.success(msg) if ok else st.error(msg)
    st.stop()

emp = st.session_state["empresa_activa"]
with st.sidebar:
    df_emps_sb = listar_empresas()
    if not df_emps_sb.empty:
        opciones_emp = {f"{r['razon_social']} ({r['rnc']})": r.to_dict() for _, r in df_emps_sb.iterrows()}
        actual_key = f"{emp['razon_social']} ({emp['rnc']})"
        keys_list = list(opciones_emp.keys())
        idx_act = keys_list.index(actual_key) if actual_key in keys_list else 0
        sel_emp_key = st.selectbox("🔄 Cambiar Empresa Activa", keys_list, index=idx_act)
        if sel_emp_key != actual_key:
            nuevo_emp = opciones_emp[sel_emp_key]
            st.session_state["empresa_activa"] = {
                "id": 0, "rnc": nuevo_emp["rnc"],
                "razon_social": nuevo_emp["razon_social"], "usuario": nuevo_emp["usuario"]
            }
            st.rerun()
    with st.expander("➕ Registrar Otra Empresa"):
        with st.form("sb_reg_emp"):
            srnc = st.text_input("RNC / Cédula")
            sraz = st.text_input("Razón Social")
            susr = st.text_input("Usuario")
            spas = st.text_input("Clave", type="password")
            if st.form_submit_button("Crear Empresa"):
                ok_s, msg_s = registrar_empresa(srnc, sraz, susr, spas)
                if ok_s:
                    st.success(msg_s)
                    st.rerun()
                else:
                    st.error(msg_s)
    st.success(f"🏢 **{emp['razon_social']}**\n\nRNC: `{emp['rnc']}`")
    df_all = obtener_operaciones(emp["rnc"])
    pers = ["TODOS"] + sorted(df_all["periodo"].unique().tolist(), reverse=True) if not df_all.empty else ["TODOS"]
    periodo_sel = st.selectbox("📅 Filtrar Período (AAAAMM)", pers)
    if st.button("🚪 Cerrar Sesión"):
        st.session_state["empresa_activa"] = None
        st.rerun()

df_filtrado = obtener_operaciones(emp["rnc"], "TODOS", periodo_sel)
tabs = st.tabs([
    "📊 Panel Estadístico", "📥 Ingesta & OCR", "📝 Formatos 606/607/608",
    "⚠️ Incidencias Word", "🏦 Conciliación & IT-1", "⚖️ Estados NIIF"
])

with tabs[0]:
    if df_filtrado.empty:
        st.info("Sin registros en este período.")
    else:
        c6 = df_filtrado[(df_filtrado["formato"] == "606") & (df_filtrado["validado"] == "SÍ")]
        c7 = df_filtrado[(df_filtrado["formato"] == "607") & (df_filtrado["validado"] == "SÍ")]
        k1, k2, k3 = st.columns(3)
        k1.metric("Compras Válidas (606)", f"RD$ {c6['total_facturado'].sum():,.2f}")
        k2.metric("Ventas Válidas (607)", f"RD$ {c7['total_facturado'].sum():,.2f}")
        k3.metric("ITBIS Adelantar (606)", f"RD$ {c6['itbis_adelantar'].sum():,.2f}")

with tabs[1]:
    cu1, cu2 = st.columns(2)
    with cu1:
        arcs = st.file_uploader("Subir PDF, Imágenes OCR, Excel o Word", accept_multiple_files=True)
        if arcs and st.button("Procesar Archivos", type="primary"):
            cnt = 0
            for a in arcs:
                for r in procesar_archivo_universal(a, emp["rnc"]):
                    if guardar_operacion(emp["rnc"], validar_registro_dgii(r, emp["rnc"])):
                        cnt += 1
            st.success(f"Procesados {cnt} comprobantes.")
            st.rerun()
        txts = st.file_uploader("Importar TXT Histórico DGII", type=["txt"])
        if txts and st.button("Importar TXT"):
            _, msg = importar_txt_historico_dgii(emp["rnc"], txts.read().decode("utf-8", errors="ignore"))
            st.success(msg)
            st.rerun()
    with cu2:
        with st.form("f_man"):
            fmt = st.selectbox("Formato", ["606", "607", "608"])
            rnc = st.text_input("RNC Contraparte")
            nom = st.text_input("Razón Social")
            ncf = st.text_input("NCF")
            fec = st.text_input("Fecha (AAAAMMDD)", value=datetime.now().strftime("%Y%m%d"))
            mb = st.number_input("Monto Bienes", min_value=0.0)
            ms = st.number_input("Monto Servicios", min_value=0.0)
            itb = st.number_input("ITBIS", min_value=0.0)
            if st.form_submit_button("Guardar Registro"):
                guardar_operacion(emp["rnc"], validar_registro_dgii({
                    "formato": fmt, "rnc_contraparte": rnc, "nombre_contraparte": nom,
                    "ncf": ncf, "fecha_comprobante": fec, "monto_bienes": mb,
                    "monto_servicios": ms, "itbis_facturado": itb
                }, emp["rnc"]))
                st.rerun()

with tabs[2]:
    fs = st.radio("Formato:", ["606", "607", "608"], horizontal=True)
    dff = obtener_operaciones(emp["rnc"], fs, periodo_sel)
    if not dff.empty:
        ed = st.data_editor(dff, use_container_width=True, key=f"ed_{fs}")
        if st.button("💾 Guardar Cambios"):
            for _, r in ed.iterrows():
                d = r.to_dict()
                d["formato"] = fs
                guardar_operacion(emp["rnc"], validar_registro_dgii(d, emp["rnc"]))
            st.rerun()
        st.download_button(
            f"⬇️ Descargar TXT {fs}",
            data=generar_txt_oficial_dgii(dff, emp["rnc"], periodo_sel, fs).encode("utf-8"),
            file_name=f"DGII_{fs}_{emp['rnc']}.txt"
        )

with tabs[3]:
    inc = df_filtrado[df_filtrado["validado"] == "NO"]
    st.dataframe(inc, use_container_width=True)
    st.download_button(
        "📄 Descargar Word Incidencias",
        data=generar_word_incidencias(emp, inc),
        file_name=f"Incidencias_{emp['rnc']}.docx"
    )

with tabs[4]:
    cb1, cb2 = st.columns(2)
    with cb1:
        banco_sel = st.selectbox("🏦 Selecciona el Banco Dominicano", BANCOS_RD)
        ab = st.file_uploader("Estado de Cuenta (PDF, Excel o CSV)", type=["pdf", "xlsx", "xls", "csv"])
        if ab and st.button("🔄 Conciliar Estado de Cuenta", type="primary"):
            df_res_b = conciliar_banco_rd(banco_sel, ab, df_filtrado)
            if not df_res_b.empty:
                st.dataframe(df_res_b, use_container_width=True)
            else:
                st.warning("No se detectaron movimientos con fecha y monto en el archivo subido.")
    with cb2:
        if not df_filtrado.empty:
            pi = periodo_sel if periodo_sel != "TODOS" else datetime.now().strftime("%Y%m")
            st.download_button(
                "⬇️ Descargar IT-1 y Anexo A (.xlsx)",
                data=generar_excel_it1_anexo_a(emp["rnc"], emp["razon_social"], pi, df_filtrado),
                file_name=f"IT1_AnexoA_{emp['rnc']}.xlsx"
            )

with tabs[5]:
    cap = st.number_input("Capital Social (RD$)", value=100000.0)
    efe = st.number_input("Efectivo Inicial (RD$)", value=150000.0)
    dfr, dfb = construir_estados_financieros_niif(df_filtrado, cap, efe)
    st.dataframe(dfr, use_container_width=True)
    st.dataframe(dfb, use_container_width=True)
    st.download_button(
        "📘 Descargar Estados NIIF (.docx)",
        data=exportar_estados_niif_word(emp, dfr, dfb),
        file_name=f"NIIF_{emp['rnc']}.docx"
    )

with st.expander("🔎 Consulta Oficial RNC / Cédula DGII (Padrón Local)", expanded=False):
    render_consulta_rnc(BASE_DIR)

st.divider()
render_consulta_ncf(BASE_DIR)
