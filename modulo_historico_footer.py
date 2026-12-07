import sqlite3
import pandas as pd
import streamlit as st

def render_historico_y_footer_basa(db_path: str, emp: dict):
    st.divider()
    st.subheader(f"🗄️ Histórico Full Consolidado — {emp['razon_social']} (RNC: {emp['rnc']})")
    conn = sqlite3.connect(db_path)
    df_ops_emp = pd.read_sql_query(
        "SELECT id, formato, periodo, rnc_contraparte, nombre_contraparte, ncf, fecha_comprobante, total_facturado, itbis_facturado, validado FROM operaciones WHERE empresa_rnc = ? ORDER BY periodo DESC, id DESC",
        conn, params=[emp["rnc"]]
    )
    conn.close()
    if df_ops_emp.empty:
        st.info("Aún no hay operaciones históricas acumuladas para esta empresa.")
    else:
        st.dataframe(df_ops_emp, width="stretch", hide_index=True)
        st.download_button(
            f"⬇️ Descargar Histórico Full CSV ({emp['rnc']})",
            data=df_ops_emp.to_csv(index=False).encode("utf-8"),
            file_name=f"Historico_Full_{emp['rnc']}.csv",
            mime="text/csv"
        )

    html_pie = '<hr style="margin-top:30px; margin-bottom:12px;"><div style="background-color:#0f172a; color:#f8fafc; padding:16px; border-radius:8px; text-align:center;"><strong style="color:#38bdf8;">Baldera Santos y Asociados, SRL — Soluciones Tecnológicas BASA</strong><br><span>Desarrollador & Soporte: <b>Lic. Pedro Baldera</b> | Tel: <b>829-771-7390</b> | Correo: <b>licpedrobaldera@gmail.com</b></span></div>'
    st.markdown(html_pie, unsafe_allow_html=True)
