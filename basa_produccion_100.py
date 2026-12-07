from modulo_proyectos_cliente import init_proyectos_cliente, obtener_ultima_empresa_recordada, render_proyectos_independientes_cliente
from modulo_cloud_pwa_v15 import inyectar_soporte_pwa_movil, preparar_archivos_despliegue_nube, render_modulo_nube_y_portal_usa
from modulo_backup_rescate import verificar_y_rescatar_sistema, mostrar_alerta_rescate_y_gemini
from modulo_ia_background_silent import aplicar_actualizaciones_al_arranque, iniciar_demonio_silencioso_bg, mostrar_alerta_actualizacion_discreta, render_visor_interno_ia_bg
import google_motor
from modulo_seguridad_saas import init_seguridad_saas, obtener_empresas_permitidas, render_login_y_recuperacion_full, render_multiusuario_y_boveda_soporte
from modulo_evolucion_enterprise import banner_autodiagnostico_3s, motor_evolucion_5min
import os
import sys
import re
import io
import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st
import plotly.express as px
from docx import Document

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

st.set_page_config(page_title="BASA 10.0.1.0 — Suite Fiscal DGII & NIIF", page_icon="🇩🇴", layout="wide")
DB_PATH = os.path.join(BASE_DIR, "basa_suite_fiscal_multiempresa.db")

def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    conn = get_conn()
    conn.execute("""CREATE TABLE IF NOT EXISTS empresas (
        id INTEGER PRIMARY KEY AUTOINCREMENT, rnc TEXT UNIQUE NOT NULL,
        razon_social TEXT NOT NULL, usuario TEXT NOT NULL, clave TEXT NOT NULL, fecha_registro TEXT
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS operaciones (
        id INTEGER PRIMARY KEY AUTOINCREMENT, empresa_rnc TEXT NOT NULL, formato TEXT NOT NULL,
        periodo TEXT NOT NULL, rnc_contraparte TEXT, nombre_contraparte TEXT, tipo_id TEXT DEFAULT '1',
        tipo_bienes_servicios TEXT DEFAULT '02', ncf TEXT NOT NULL, ncf_modificado TEXT DEFAULT '',
        fecha_comprobante TEXT, fecha_pago TEXT, monto_servicios REAL DEFAULT 0.0,
        monto_bienes REAL DEFAULT 0.0, total_facturado REAL DEFAULT 0.0, itbis_facturado REAL DEFAULT 0.0,
        itbis_retenido REAL DEFAULT 0.0, itbis_costo REAL DEFAULT 0.0, itbis_adelantar REAL DEFAULT 0.0,
        tipo_retencion_isr TEXT DEFAULT '', monto_retencion_isr REAL DEFAULT 0.0,
        forma_pago TEXT DEFAULT '01', tipo_anulacion TEXT DEFAULT '', validado TEXT DEFAULT 'SÍ',
        observacion TEXT DEFAULT '', documento_origen TEXT DEFAULT 'Manual',
        pagina_origen TEXT DEFAULT 'Pág. 1', ruta_archivo_origen TEXT DEFAULT '',
        UNIQUE(empresa_rnc, formato, ncf)
    )""")
    for col_sql in [
        "ALTER TABLE operaciones ADD COLUMN documento_origen TEXT DEFAULT 'Manual'",
        "ALTER TABLE operaciones ADD COLUMN pagina_origen TEXT DEFAULT 'Pág. 1'",
        "ALTER TABLE operaciones ADD COLUMN ruta_archivo_origen TEXT DEFAULT ''"
    ]:
        try:
            conn.execute(col_sql)
        except Exception:
            pass
    conn.commit()
    conn.close()

def autenticar_usuario(u, c):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, rnc, razon_social, usuario FROM empresas WHERE (usuario=? OR rnc=?) AND clave=?", (u.strip(), re.sub(r"\D", "", u), c.strip()))
    r = cur.fetchone()
    conn.close()
    return {"id": r[0], "rnc": r[1], "razon_social": r[2], "usuario": r[3]} if r else None

def registrar_empresa(rnc, razon, u, c):
    rc = re.sub(r"\D", "", rnc)
    if len(rc) not in (9, 11): return False, "RNC debe tener 9 dígitos o Cédula 11."
    if not razon.strip() or not u.strip() or not c.strip(): return False, "Completa todos los campos."
    conn = get_conn()
    try:
        conn.execute("INSERT INTO empresas (rnc, razon_social, usuario, clave, fecha_registro) VALUES (?,?,?,?,?)", (rc, razon.strip().upper(), u.strip(), c.strip(), datetime.now().strftime("%Y-%m-%d")))
        conn.commit()
        return True, "Empresa registrada."
    except sqlite3.IntegrityError:
        return False, "RNC ya existe."
    finally:
        conn.close()

def listar_empresas():
    conn = get_conn()
    df = pd.read_sql_query("SELECT rnc, razon_social, usuario, fecha_registro FROM empresas", conn)
    conn.close()
    return df

def obtener_operaciones(rnc_emp, fmt="TODOS", per="TODOS"):
    conn = get_conn()
    q = "SELECT * FROM operaciones WHERE empresa_rnc = ?"
    p = [rnc_emp]
    if fmt != "TODOS": q += " AND formato = ?"; p.append(fmt)
    if per != "TODOS": q += " AND periodo = ?"; p.append(per)
    df = pd.read_sql_query(q + " ORDER BY fecha_comprobante DESC, id DESC", conn, params=p)
    conn.close()
    return df

def guardar_operacion(rnc_emp, op):
    conn = get_conn()
    conn.execute("""INSERT OR REPLACE INTO operaciones (
        empresa_rnc, formato, periodo, rnc_contraparte, nombre_contraparte, tipo_id,
        tipo_bienes_servicios, ncf, ncf_modificado, fecha_comprobante, fecha_pago,
        monto_servicios, monto_bienes, total_facturado, itbis_facturado, itbis_retenido,
        itbis_costo, itbis_adelantar, tipo_retencion_isr, monto_retencion_isr,
        forma_pago, tipo_anulacion, validado, observacion, documento_origen, pagina_origen, ruta_archivo_origen
    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
        rnc_emp, op.get("formato", "606"), op.get("periodo", datetime.now().strftime("%Y%m")),
        op.get("rnc_contraparte", ""), op.get("nombre_contraparte", ""), op.get("tipo_id", "1"),
        op.get("tipo_bienes_servicios", "02"), op["ncf"], op.get("ncf_modificado", ""),
        op.get("fecha_comprobante", ""), op.get("fecha_pago", ""), float(op.get("monto_servicios", 0)),
        float(op.get("monto_bienes", 0)), float(op.get("total_facturado", 0)), float(op.get("itbis_facturado", 0)),
        float(op.get("itbis_retenido", 0)), float(op.get("itbis_costo", 0)), float(op.get("itbis_adelantar", 0)),
        op.get("tipo_retencion_isr", ""), float(op.get("monto_retencion_isr", 0)), op.get("forma_pago", "01"),
        op.get("tipo_anulacion", ""), op.get("validado", "SÍ"), op.get("observacion", ""),
        op.get("documento_origen", "Manual"), op.get("pagina_origen", "Pág. 1"), op.get("ruta_archivo_origen", "")
    ))
    conn.commit()
    conn.close()
    return True

def eliminar_operacion(op_id, rnc_emp):
    conn = get_conn()
    conn.execute("DELETE FROM operaciones WHERE id=? AND empresa_rnc=?", (int(op_id), rnc_emp))
    conn.commit()
    conn.close()

def validar_registro_dgii(op: dict, empresa_rnc: str) -> dict:
    err = []
    fmt = op.get("formato", "606")
    rc = re.sub(r"\D", "", str(op.get("rnc_contraparte", "")))
    ncf = str(op.get("ncf", "")).strip().upper()
    nom = str(op.get("nombre_contraparte", "")).upper()
    tid = "1" if len(rc) == 9 else ("2" if len(rc) == 11 else "3")
    if fmt == "606" and len(rc) not in (9, 11):
        err.append("RNC/Cédula inválido (9 u 11 dígitos).")
    if not (re.match(r"^E[34]\d{11}$", ncf) or re.match(r"^B(0[1-4]|1[1-7])\d{8}$", ncf) or re.match(r"^A\d{8}(0[1-4]|1[1-7])\d{8}$", ncf)):
        err.append("NCF inválido (Serie A, B o E).")
    ms = float(op.get("monto_servicios", 0) or 0)
    mb = float(op.get("monto_bienes", 0) or 0)
    if ms == 0 and mb == 0 and float(op.get("total_facturado", 0) or 0) > 0:
        mb = float(op.get("total_facturado", 0))
    tot = round(ms + mb, 2)
    itb = float(op.get("itbis_facturado", 0) or 0)
    if tot <= 0 and fmt != "608":
        err.append("Monto debe ser > 0.")
    val = "SÍ" if not err else "NO"
    fc = re.sub(r"\D", "", str(op.get("fecha_comprobante", "")))
    if len(fc) != 8: fc = datetime.now().strftime("%Y%m%d")
    return {
        "empresa_rnc": empresa_rnc, "formato": fmt, "periodo": fc[:6], "rnc_contraparte": rc,
        "nombre_contraparte": nom or "SIN NOMBRE", "tipo_id": tid,
        "tipo_bienes_servicios": op.get("tipo_bienes_servicios") or "02", "ncf": ncf,
        "ncf_modificado": str(op.get("ncf_modificado", "")).upper(), "fecha_comprobante": fc,
        "fecha_pago": re.sub(r"\D", "", str(op.get("fecha_pago", ""))) or fc,
        "monto_servicios": ms, "monto_bienes": mb, "total_facturado": tot, "itbis_facturado": itb,
        "itbis_retenido": float(op.get("itbis_retenido", 0) or 0),
        "itbis_costo": 0.0 if val == "SÍ" else itb, "itbis_adelantar": itb if val == "SÍ" else 0.0,
        "tipo_retencion_isr": str(op.get("tipo_retencion_isr", "")),
        "monto_retencion_isr": float(op.get("monto_retencion_isr", 0) or 0),
        "forma_pago": str(op.get("forma_pago", "01")).zfill(2),
        "tipo_anulacion": str(op.get("tipo_anulacion", "")), "validado": val,
        "observacion": "Validado 100/100 DGII." if val == "SÍ" else " | ".join(err),
        "documento_origen": op.get("documento_origen", "Manual"),
        "pagina_origen": op.get("pagina_origen", "Pág. 1"),
        "ruta_archivo_origen": op.get("ruta_archivo_origen", "")
    }

def cargar_modulos_seguros():
    mods = {}
    for nombre_mod in [
        "modulo_rnc_dgii", "modulo_ncf_dgii", "modulo_ecf_emisor",
        "modulo_bancos_rd", "modulo_conectores_erp", "modulo_basa10_core",
        "modulo_audit_global_100", "modulo_admin_cloud_full",
        "modulo_ia_autonoma_360", "modulo_autovigilancia_ia", "modulo_historico_footer"
    ]:
        try:
            mods[nombre_mod] = __import__(nombre_mod)
        except Exception:
            mods[nombre_mod] = None
    return mods

inyectar_soporte_pwa_movil()
preparar_archivos_despliegue_nube(BASE_DIR)
verificar_y_rescatar_sistema(BASE_DIR, DB_PATH)
aplicar_actualizaciones_al_arranque(BASE_DIR)
init_db()
iniciar_demonio_silencioso_bg(BASE_DIR)
MODS = cargar_modulos_seguros()
if MODS["modulo_admin_cloud_full"] and hasattr(MODS["modulo_admin_cloud_full"], "asegurar_esquema_trazabilidad"):
    MODS["modulo_admin_cloud_full"].asegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)

if "empresa_activa" not in st.session_state:
    st.session_state["empresa_activa"] = obtener_ultima_empresa_recordada(DB_PATH)

if st.session_state["empresa_activa"] is None:
    render_login_y_recuperacion_full(DB_PATH)
    st.stop()

emp = st.session_state["empresa_activa"]
init_proyectos_cliente(DB_PATH, BASE_DIR)
mostrar_alerta_rescate_y_gemini(BASE_DIR, DB_PATH)
mostrar_alerta_actualizacion_discreta(BASE_DIR)
banner_autodiagnostico_3s(BASE_DIR)
motor_evolucion_5min(BASE_DIR, emp)
with st.sidebar:
    df_emps_sb = obtener_empresas_permitidas(DB_PATH, emp)
    if not df_emps_sb.empty:
        ops_e = {f"{r['razon_social']} ({r['rnc']})": r.to_dict() for _, r in df_emps_sb.iterrows()}
        act_k = f"{emp['razon_social']} ({emp['rnc']})"
        ks = list(ops_e.keys())
        sel_k = st.selectbox("🔄 Cambiar Empresa", ks, index=ks.index(act_k) if act_k in ks else 0)
        if sel_k != act_k:
            ne = ops_e[sel_k]
            st.session_state["empresa_activa"] = {"id": ne.get("id", 0), "rnc": ne["rnc"], "razon_social": ne["razon_social"], "usuario": ne["usuario"], "propietario": emp.get("propietario", emp["usuario"]), "es_admin": emp.get("es_admin", False)}
            st.rerun()
    st.success(f"🏢 **{emp['razon_social']}**\n\nRNC: `{emp['rnc']}`")
    df_all = obtener_operaciones(emp["rnc"])
    pers = ["TODOS"] + sorted(df_all["periodo"].unique().tolist(), reverse=True) if not df_all.empty else ["TODOS"]
    per_sel = st.selectbox("📅 Período (AAAAMM)", pers)
    with st.expander("☁️ GitHub, Render y Celular", expanded=True):
        if st.button("🚀 Subir Proyecto a GitHub", type="primary", width="stretch"):
            if MODS.get("modulo_cloud_pwa_v15"):
                ok_g, log_g = MODS["modulo_cloud_pwa_v15"].publicar_en_github_full(BASE_DIR, "BASA V15 Full Sync DGII")
                st.success("✅ Subido a GitHub") if ok_g else st.info(log_g[:250])
        if st.button("🔄 Sincronizar Servidor Render", width="stretch"):
            if MODS.get("modulo_cloud_pwa_v15"):
                ok_s, msg_s = MODS["modulo_cloud_pwa_v15"].sincronizar_datos_servidor_nube(DB_PATH, emp, "https://onrender.com")
                st.success(msg_s) if ok_s else st.info(msg_s)
        st.markdown("[⚡ Streamlit Cloud](https://streamlit.io) | [🚀 Render](https://render.com) | [🛡️ Portal USA](https://audit-intelligence-usa.com)")
    if st.button("🚪 Cerrar Sesión"):
        st.session_state["empresa_activa"] = obtener_ultima_empresa_recordada(DB_PATH)
        st.rerun()

df_f = obtener_operaciones(emp["rnc"], "TODOS", per_sel)
tabs = st.tabs([
    "📊 Dashboard", "📥 Carga & OCR", "📝 Formatos 606/607/608",
    "⚠️ Incidencias Word", "🏦 Bancos & IT-1", "⚖️ Estados NIIF",
    "⚡ Facturador e-CF, Consultas & ERP"
])

with tabs[0]:
    c6 = df_f[(df_f["formato"] == "606") & (df_f["validado"] == "SÍ")]
    c7 = df_f[(df_f["formato"] == "607") & (df_f["validado"] == "SÍ")]
    k1, k2, k3 = st.columns(3)
    k1.metric("Compras Válidas (606)", f"RD$ {c6['total_facturado'].sum():,.2f}")
    k2.metric("Ventas Válidas (607)", f"RD$ {c7['total_facturado'].sum():,.2f}")
    k3.metric("ITBIS Adelantar (606)", f"RD$ {c6['itbis_adelantar'].sum():,.2f}")

with tabs[1]:
    cu1, cu2 = st.columns(2)
    with cu1:
        arcs = st.file_uploader("Subir PDF, Imágenes OCR, TXT DGII o Excel", accept_multiple_files=True)
        if arcs and st.button("Procesar Archivos", type="primary"):
            cnt = 0
            for a in arcs:
                ruta_g = MODS["modulo_admin_cloud_full"].guardar_archivo_origen(BASE_DIR, emp["rnc"], a) if MODS["modulo_admin_cloud_full"] else ""
                ext = a.name.split(".")[-1].lower()
                if ext in ("xlsx", "xls", "csv"):
                    dfi = pd.read_csv(a) if ext == "csv" else pd.read_excel(a)
                    for idx_r, r in dfi.iterrows():
                        if r.get("NCF"):
                            guardar_operacion(emp["rnc"], validar_registro_dgii({
                                "formato": "606", "rnc_contraparte": r.get("RNC", ""),
                                "nombre_contraparte": r.get("Proveedor", ""), "ncf": r.get("NCF", ""),
                                "fecha_comprobante": str(r.get("Fecha", "")).replace("-", ""),
                                "monto_bienes": r.get("Bienes", 0), "itbis_facturado": r.get("ITBIS", 0),
                                "documento_origen": a.name, "pagina_origen": f"Fila {idx_r+2}", "ruta_archivo_origen": ruta_g
                            }, emp["rnc"]))
                            cnt += 1
            st.success(f"Procesados {cnt} registros.")
            st.rerun()
    with cu2:
        with st.form("f_man"):
            fmt = st.selectbox("Formato", ["606", "607", "608"])
            rnc = st.text_input("RNC Contraparte")
            nom = st.text_input("Razón Social")
            ncf = st.text_input("NCF (Serie A, B o E)")
            fec = st.text_input("Fecha (AAAAMMDD)", value=datetime.now().strftime("%Y%m%d"))
            mb = st.number_input("Monto Bienes", min_value=0.0)
            ms = st.number_input("Monto Servicios", min_value=0.0)
            itb = st.number_input("ITBIS", min_value=0.0)
            doc_ref = st.text_input("Referencia Factura / Documento", value="Factura Física")
            pag_ref = st.text_input("Página / Folio", value="Pág. 1")
            if st.form_submit_button("Guardar Registro"):
                guardar_operacion(emp["rnc"], validar_registro_dgii({
                    "formato": fmt, "rnc_contraparte": rnc, "nombre_contraparte": nom,
                    "ncf": ncf, "fecha_comprobante": fec, "monto_bienes": mb,
                    "monto_servicios": ms, "itbis_facturado": itb,
                    "documento_origen": doc_ref, "pagina_origen": pag_ref
                }, emp["rnc"]))
                st.rerun()

with tabs[2]:
    fs = st.radio("Formato:", ["606", "607", "608"], horizontal=True)
    dff = obtener_operaciones(emp["rnc"], fs, per_sel)
    if not dff.empty:
        st.data_editor(dff, width="stretch", key=f"ed_{fs}")

with tabs[3]:
    inc = df_f[df_f["validado"] == "NO"]
    st.dataframe(inc, width="stretch")

with tabs[4]:
    if MODS["modulo_bancos_rd"]:
        b_sel = st.selectbox("Banco Dominicano:", MODS["modulo_bancos_rd"].BANCOS_RD)
        ab = st.file_uploader("Estado de Cuenta (PDF/Excel/CSV)", type=["pdf", "xlsx", "xls", "csv"])
        if ab and st.button("🔄 Conciliar Banco"):
            st.dataframe(MODS["modulo_bancos_rd"].conciliar_banco_rd(b_sel, ab, df_f), width="stretch")

with tabs[5]:
    ing = float(df_f[(df_f["formato"] == "607") & (df_f["validado"] == "SÍ")]["total_facturado"].sum())
    gas = float(df_f[(df_f["formato"] == "606") & (df_f["validado"] == "SÍ")]["total_facturado"].sum())
    st.table(pd.DataFrame([
        {"Rubro NIIF (NIC 1)": "Ingresos Ordinarios (607)", "Monto (RD$)": f"{ing:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Costos y Gastos (606)", "Monto (RD$)": f"{-gas:,.2f}"},
        {"Rubro NIIF (NIC 1)": "Utilidad Operativa", "Monto (RD$)": f"{ing - gas:,.2f}"}
    ]))

with tabs[6]:
    if MODS["modulo_ecf_emisor"] and hasattr(MODS["modulo_ecf_emisor"], "render_modulo_ecf"):
        MODS["modulo_ecf_emisor"].render_modulo_ecf(emp, DB_PATH, BASE_DIR, validar_registro_dgii, guardar_operacion)
    if MODS["modulo_rnc_dgii"] and hasattr(MODS["modulo_rnc_dgii"], "render_consulta_rnc"):
        st.divider()
        MODS["modulo_rnc_dgii"].render_consulta_rnc(BASE_DIR)
    if MODS["modulo_ncf_dgii"] and hasattr(MODS["modulo_ncf_dgii"], "render_consulta_ncf"):
        st.divider()
        MODS["modulo_ncf_dgii"].render_consulta_ncf(BASE_DIR)
    if MODS["modulo_conectores_erp"] and hasattr(MODS["modulo_conectores_erp"], "render_conectores_y_historico"):
        st.divider()
        MODS["modulo_conectores_erp"].render_conectores_y_historico(emp, DB_PATH, df_all, validar_registro_dgii, guardar_operacion)
    if MODS["modulo_audit_global_100"] and hasattr(MODS["modulo_audit_global_100"], "render_modulo_audit_global"):
        st.divider()
        MODS["modulo_audit_global_100"].render_modulo_audit_global(emp, df_all)
    if MODS["modulo_admin_cloud_full"] and hasattr(MODS["modulo_admin_cloud_full"], "render_panel_trazabilidad_y_admin"):
        st.divider()
        MODS["modulo_admin_cloud_full"].render_panel_trazabilidad_y_admin(emp, DB_PATH, BASE_DIR, obtener_operaciones, validar_registro_dgii, guardar_operacion, eliminar_operacion)
    if MODS["modulo_basa10_core"] and hasattr(MODS["modulo_basa10_core"], "render_panel_basa10_github"):
        st.divider()
        MODS["modulo_basa10_core"].render_panel_basa10_github(BASE_DIR)
    if MODS["modulo_ia_autonoma_360"] and hasattr(MODS["modulo_ia_autonoma_360"], "monitor_continuo_30min"):
        st.divider()
        MODS["modulo_ia_autonoma_360"].monitor_continuo_30min(BASE_DIR, df_all)
    st.divider()
    google_motor.render_google_motor_ia(BASE_DIR)
    st.divider()
    render_modulo_nube_y_portal_usa(BASE_DIR, DB_PATH, emp)
    st.divider()
    render_visor_interno_ia_bg(BASE_DIR)
    if MODS["modulo_autovigilancia_ia"] and hasattr(MODS["modulo_autovigilancia_ia"], "demonio_autovigilancia_3seg"):
        st.divider()
        MODS["modulo_autovigilancia_ia"].demonio_autovigilancia_3seg(BASE_DIR)

if MODS["modulo_historico_footer"] and hasattr(MODS["modulo_historico_footer"], "render_historico_y_footer_basa"):
    render_proyectos_independientes_cliente(DB_PATH, BASE_DIR, emp)
    MODS["modulo_historico_footer"].render_historico_y_footer_basa(DB_PATH, emp)
