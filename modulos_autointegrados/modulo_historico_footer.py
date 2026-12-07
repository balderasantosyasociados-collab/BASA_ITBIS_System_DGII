import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

def init_historico_full(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS historico_empresas_full (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_id INTEGER,
            empresa_rnc TEXT NOT NULL,
            razon_social TEXT,
            accion TEXT NOT NULL,
            detalle TEXT,
            fecha_hora TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def registrar_evento_historico(db_path: str, emp: dict, accion: str, detalle: str):
    init_historico_full(db_path)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT INTO historico_empresas_full (empresa_id, empresa_rnc, razon_social, accion, detalle, fecha_hora) VALUES (?, ?, ?, ?, ?, ?)",
        (emp.get("id", 0), emp.get("rnc", ""), emp.get("razon_social", ""), accion, detalle, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

def render_historico_y_footer_basa(db_path: str, emp: dict):
    init_historico_full(db_path)
    st.divider()
    st.subheader(f"🗄️ Histórico Full Consolidado — {emp['razon_social']} (RNC: {emp['rnc']})")
    conn = sqlite3.connect(db_path)
    df_ops_emp = pd.read_sql_query(
        "SELECT id, formato, periodo, rnc_contraparte, nombre_contraparte, ncf, fecha_comprobante, total_facturado, itbis_facturado, validado FROM operaciones WHERE empresa_rnc = ? ORDER BY periodo DESC, id DESC",
        conn, params=[emp["rnc"]]
    )
    df_bitacora = pd.read_sql_query(
        "SELECT id, empresa_rnc, razon_social, accion, detalle, fecha_hora FROM historico_empresas_full WHERE empresa_rnc = ? ORDER BY id DESC LIMIT 200",
        conn, params=[emp["rnc"]]
    )
    conn.close()

    t_h1, t_h2 = st.tabs(["📚 Histórico Completo de Operaciones por RNC/ID", "🕒 Bitácora de Auditoría de la Empresa"])
    with t_h1:
        if df_ops_emp.empty:
            st.info("Aún no hay operaciones históricas acumuladas para esta empresa.")
        else:
            st.dataframe(df_ops_emp, use_container_width=True, hide_index=True)
            st.download_button(
                f"⬇️ Descargar Histórico Full CSV ({emp['rnc']})",
                data=df_ops_emp.to_csv(index=False).encode("utf-8"),
                file_name=f"Historico_Full_{emp['rnc']}.csv",
                mime="text/csv"
            )
    with t_h2:
        if df_bitacora.empty:
            st.caption("Sin eventos adicionales en la bitácora.")
        else:
            st.dataframe(df_bitacora, use_container_width=True, hide_index=True)

    st.markdown("""
        <hr style="margin-top:30px; margin-bottom:12px; border-top: 1px solid #cbd5e1;">
        <div style="background-color:#0f172a; color:#f8fafc; padding:16px 20px; border-radius:8px; text-align:center; font-size:14px; border:1px solid #334155;">
            <strong style="color:#38bdf8; font-size:15px;">Baldera Santos y Asociados, SRL — Soluciones Tecnológicas BASA</strong><br>
            <span>Desarrollador & Soporte Técnico: <b>Lic. Pedro Baldera</b> &nbsp;|&nbsp; 📞 Soporte: <b>829-771-7390</b> &nbsp;|&nbsp; ✉️ Correo: <a href="mailto:licpedrobaldera@gmail.com" style="color:#4ade80; text-decoration:none;">licpedrobaldera@gmail.com</a></span>
        </div>
    """, unsafe_allow_html=True)
