import os
import json
import shutil
import sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st

def init_proyectos_cliente(db_path: str, base_dir: str):
    os.makedirs(os.path.join(base_dir, "proyectos_clientes"), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS proyectos_clientes_aislados (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_rnc TEXT NOT NULL,
            razon_social TEXT NOT NULL,
            nombre_proyecto TEXT NOT NULL,
            periodo_fiscal TEXT,
            carpeta_proyecto TEXT NOT NULL,
            estado TEXT DEFAULT 'Activo',
            notas TEXT DEFAULT '',
            fecha_actualizacion TEXT NOT NULL,
            UNIQUE(empresa_rnc, nombre_proyecto)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sesion_recordada (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            empresa_rnc TEXT,
            razon_social TEXT,
            usuario TEXT,
            fecha_acceso TEXT
        )
    """)
    conn.commit()
    conn.close()

def recordar_empresa_activa(db_path: str, emp: dict):
    conn = sqlite3.connect(db_path)
    conn.execute("""
        INSERT OR REPLACE INTO sesion_recordada (id, empresa_rnc, razon_social, usuario, fecha_acceso)
        VALUES (1, ?, ?, ?, ?)
    """, (emp["rnc"], emp["razon_social"], emp["usuario"], datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

def obtener_ultima_empresa_recordada(db_path: str):
    if not os.path.exists(db_path):
        return None
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    try:
        cur.execute("SELECT empresa_rnc, razon_social, usuario FROM sesion_recordada WHERE id = 1")
        row = cur.fetchone()
        if row and row[0]:
            cur.execute("SELECT id, rnc, razon_social, usuario, propietario_usuario, rol_cuenta FROM empresas WHERE rnc = ?", (row[0],))
            emp_row = cur.fetchone()
            if emp_row:
                es_adm = (emp_row[3].lower() == "admin") or (str(emp_row[5]).lower() == "administrador")
                return {
                    "id": emp_row[0], "rnc": emp_row[1], "razon_social": emp_row[2],
                    "usuario": emp_row[3], "propietario": emp_row[4] or emp_row[3],
                    "es_admin": es_adm
                }
    except Exception:
        pass
    finally:
        conn.close()
    return None

def guardar_snapshot_proyecto_cliente(db_path: str, base_dir: str, emp: dict, nombre_proy: str, periodo: str, notas: str) -> str:
    init_proyectos_cliente(db_path, base_dir)
    slug_p = "".join(c if c.isalnum() else "_" for c in nombre_proy.strip())
    carpeta_emp = os.path.join(base_dir, "proyectos_clientes", f"{emp['rnc']}_{slug_p}")
    os.makedirs(carpeta_emp, exist_ok=True)

    conn = sqlite3.connect(db_path)
    df_ops = pd.read_sql_query("SELECT * FROM operaciones WHERE empresa_rnc = ?", conn, params=[emp["rnc"]])
    conn.execute("""
        INSERT OR REPLACE INTO proyectos_clientes_aislados (
            empresa_rnc, razon_social, nombre_proyecto, periodo_fiscal,
            carpeta_proyecto, estado, notas, fecha_actualizacion
        ) VALUES (?, ?, ?, ?, ?, 'Activo', ?, ?)
    """, (
        emp["rnc"], emp["razon_social"], nombre_proy.strip().upper(),
        periodo, carpeta_emp, notas.strip(), datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    conn.commit()
    conn.close()

    # Guardar copia independiente de datos y metadatos del proyecto del cliente
    df_ops.to_csv(os.path.join(carpeta_emp, f"operaciones_{emp['rnc']}.csv"), index=False, encoding="utf-8-sig")
    meta = {
        "empresa_rnc": emp["rnc"],
        "razon_social": emp["razon_social"],
        "proyecto": nombre_proy.strip().upper(),
        "periodo": periodo,
        "total_operaciones": len(df_ops),
        "notas": notas.strip(),
        "guardado_en": datetime.now().isoformat()
    }
    with open(os.path.join(carpeta_emp, "proyecto_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    return carpeta_emp

def render_proyectos_independientes_cliente(db_path: str, base_dir: str, emp: dict):
    init_proyectos_cliente(db_path, base_dir)
    recordar_empresa_activa(db_path, emp)

    st.subheader(f"📁 Gestión de Proyectos Independientes — {emp['razon_social']} (RNC: {emp['rnc']})")
    st.caption("Cada cliente mantiene su propia carpeta aislada, histórico mensual y paquete de proyecto independiente.")

    with st.form("form_guardar_proyecto_cliente"):
        c1, c2 = st.columns([2, 1])
        nom_p = c1.text_input("Nombre del Proyecto / Cierre Fiscal", value=f"CIERRE_FISCAL_{datetime.now().strftime('%Y_%m')}")
        per_p = c2.text_input("Período (AAAAMM)", value=datetime.now().strftime("%Y%m"))
        notas_p = st.text_input("Notas de Auditoría / Observaciones del Proyecto", value="Respaldo íntegro de operaciones 606/607/608 y soportes.")
        if st.form_submit_button("💾 Guardar Proyecto Independiente del Cliente", type="primary"):
            if nom_p.strip():
                ruta_p = guardar_snapshot_proyecto_cliente(db_path, base_dir, emp, nom_p, per_p, notas_p)
                st.success(f"✅ Proyecto guardado de forma independiente en: `{ruta_p}`")

    conn = sqlite3.connect(db_path)
    df_proys = pd.read_sql_query(
        "SELECT id, nombre_proyecto, periodo_fiscal, estado, notas, fecha_actualizacion, carpeta_proyecto FROM proyectos_clientes_aislados WHERE empresa_rnc = ? ORDER BY id DESC",
        conn, params=[emp["rnc"]]
    )
    conn.close()

    if df_proys.empty:
        st.info("Este cliente aún no tiene proyectos guardados. Crea el primero arriba.")
    else:
        st.dataframe(df_proys[["id", "nombre_proyecto", "periodo_fiscal", "estado", "notas", "fecha_actualizacion"]], width="stretch", hide_index=True)
        sel_p = st.selectbox("Seleccionar proyecto para descargar respaldo completo (.zip):", df_proys["nombre_proyecto"].tolist())
        fila_p = df_proys[df_proys["nombre_proyecto"] == sel_p].iloc[0]
        carpeta_target = fila_p["carpeta_proyecto"]
        if os.path.exists(carpeta_target):
            zip_out = shutil.make_archive(carpeta_target, "zip", carpeta_target)
            with open(zip_out, "rb") as fz:
                st.download_button(
                    label=f"📦 Descargar Proyecto Completo ({sel_p}.zip)",
                    data=fz.read(),
                    file_name=f"{emp['rnc']}_{sel_p}.zip",
                    mime="application/zip"
                )

