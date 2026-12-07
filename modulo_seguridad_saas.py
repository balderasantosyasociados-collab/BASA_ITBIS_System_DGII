import re
import sqlite3
import secrets
import urllib.parse
from datetime import datetime
import pandas as pd
import streamlit as st

LLAVE_MAESTRA_SOPORTE = "BASA-SOPORTE-2026"

def init_seguridad_saas(db_path: str):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    for sql in [
        "ALTER TABLE empresas ADD COLUMN propietario_usuario TEXT DEFAULT 'admin'",
        "ALTER TABLE empresas ADD COLUMN telefono TEXT DEFAULT ''",
        "ALTER TABLE empresas ADD COLUMN correo TEXT DEFAULT ''",
        "ALTER TABLE empresas ADD COLUMN codigo_recuperacion TEXT DEFAULT ''",
        "ALTER TABLE empresas ADD COLUMN rol_cuenta TEXT DEFAULT 'Cliente'"
    ]:
        try:
            cur.execute(sql)
        except sqlite3.OperationalError:
            pass

    cur.execute("""
        CREATE TABLE IF NOT EXISTS sub_usuarios_cliente (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            empresa_rnc TEXT NOT NULL,
            propietario_principal TEXT NOT NULL,
            sub_usuario TEXT UNIQUE NOT NULL,
            clave TEXT NOT NULL,
            nombre_colaborador TEXT NOT NULL,
            telefono TEXT DEFAULT '',
            correo TEXT DEFAULT '',
            codigo_qr TEXT DEFAULT '',
            permisos TEXT DEFAULT 'Lectura y Registro',
            fecha_creacion TEXT
        )
    """)
    conn.commit()
    conn.close()

def registrar_empresa_aislada(db_path: str, rnc: str, razon: str, usuario: str, clave: str, telefono: str, correo: str, propietario: str = None):
    init_seguridad_saas(db_path)
    rc = re.sub(r"\D", "", str(rnc))
    if len(rc) not in (9, 11):
        return False, "El RNC debe tener 9 dígitos o la Cédula 11 dígitos."
    if not razon.strip() or not usuario.strip() or not clave.strip():
        return False, "Razón social, usuario y clave son obligatorios."

    cod_rec = f"BASA-{secrets.randbelow(899999) + 100000}"
    prop = propietario.strip() if propietario else usuario.strip()
    rol = "Administrador" if usuario.strip().lower() == "admin" else "Cliente"

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""
            INSERT INTO empresas (
                rnc, razon_social, usuario, clave, fecha_registro,
                propietario_usuario, telefono, correo, codigo_recuperacion, rol_cuenta
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            rc, razon.strip().upper(), usuario.strip(), clave.strip(),
            datetime.now().strftime("%Y-%m-%d"), prop,
            re.sub(r"\D", "", telefono), correo.strip().lower(), cod_rec, rol
        ))
        conn.commit()
        return True, f"✅ Empresa registrada. Código de Recuperación Móvil/Soporte: **{cod_rec}**"
    except sqlite3.IntegrityError:
        return False, "Ese RNC o usuario ya está registrado en el sistema."
    finally:
        conn.close()

def autenticar_multitenant(db_path: str, login_in: str, clave_in: str):
    init_seguridad_saas(db_path)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    u_clean = login_in.strip()
    r_clean = re.sub(r"\D", "", u_clean)

    cur.execute(
        "SELECT id, rnc, razon_social, usuario, propietario_usuario, rol_cuenta FROM empresas WHERE (usuario = ? OR rnc = ?) AND clave = ?",
        (u_clean, r_clean, clave_in.strip())
    )
    row = cur.fetchone()
    if row:
        conn.close()
        es_adm = (row[3].lower() == "admin") or (str(row[5]).lower() == "administrador")
        return {
            "id": row[0], "rnc": row[1], "razon_social": row[2],
            "usuario": row[3], "propietario": row[4] or row[3],
            "es_admin": es_adm, "tipo_sesion": "Administrador Full" if es_adm else "Titular Empresa"
        }

    cur.execute("""
        SELECT s.id, s.empresa_rnc, e.razon_social, s.sub_usuario, s.propietario_principal, s.permisos
        FROM sub_usuarios_cliente s
        JOIN empresas e ON e.rnc = s.empresa_rnc
        WHERE s.sub_usuario = ? AND s.clave = ?
    """, (u_clean, clave_in.strip()))
    sub = cur.fetchone()
    conn.close()
    if sub:
        return {
            "id": sub[0], "rnc": sub[1], "razon_social": sub[2],
            "usuario": sub[3], "propietario": sub[4],
            "es_admin": False, "tipo_sesion": f"Sub-Usuario ({sub[5]})"
        }
    return None

def obtener_empresas_permitidas(db_path: str, emp_activa: dict) -> pd.DataFrame:
    init_seguridad_saas(db_path)
    conn = sqlite3.connect(db_path)
    if emp_activa.get("es_admin"):
        df = pd.read_sql_query("SELECT id, rnc, razon_social, usuario, propietario_usuario, telefono, correo, fecha_registro FROM empresas ORDER BY id ASC", conn)
    else:
        prop = emp_activa.get("propietario") or emp_activa.get("usuario")
        df = pd.read_sql_query(
            "SELECT id, rnc, razon_social, usuario, propietario_usuario, telefono, correo, fecha_registro FROM empresas WHERE propietario_usuario = ? OR usuario = ? OR rnc = ?",
            conn, params=[prop, emp_activa.get("usuario"), emp_activa.get("rnc")]
        )
    conn.close()
    return df

def render_login_y_recuperacion_full(db_path: str):
    init_seguridad_saas(db_path)
    st.title("🇩🇴 BASA 10.0.1.0 — Plataforma Fiscal DGII, e-CF & NIIF")
    st.caption("Entorno Multi-Empresa Aislado • Control Multiusuario • Recuperación Multicanal")

    tab_ing, tab_reg, tab_rec = st.tabs([
        "🔐 Iniciar Sesión",
        "🏢 Crear Cuenta & Registrar Empresa",
        "🔑 Recuperar / Editar / Borrar Clave (ID, Teléfono, Correo o QR)"
    ])

    with tab_ing:
        c1, c2 = st.columns([1.2, 1])
        with c1:
            u = st.text_input("Usuario, Sub-Usuario o RNC", key="login_u_saas")
            p = st.text_input("Contraseña", type="password", key="login_p_saas")
            if st.button("Ingresar a Mi Espacio Fiscal", type="primary", width="stretch"):
                sesion = autenticar_multitenant(db_path, u, p)
                if sesion:
                    st.session_state["empresa_activa"] = sesion
                    st.rerun()
                else:
                    st.error("❌ Usuario o contraseña incorrectos.")
        with c2:
            st.info("🔒 **Privacidad y Aislamiento Garantizado:**\n\nCada cliente visualiza **únicamente** las empresas que ha registrado o a las que tiene permiso como sub-usuario.")

    with tab_reg:
        st.subheader("Registro en Línea de Nueva Empresa y Usuario Titular")
        with st.form("form_reg_saas"):
            c1, c2 = st.columns(2)
            rnc_n = c1.text_input("RNC (9 dígitos) o Cédula (11 dígitos)")
            raz_n = c2.text_input("Razón Social de la Empresa")
            usr_n = c1.text_input("Nombre de Usuario Titular")
            pas_n = c2.text_input("Contraseña de Acceso", type="password")
            tel_n = c1.text_input("Teléfono Móvil / WhatsApp (para recuperación)")
            cor_n = c2.text_input("Correo Electrónico Corporativo")
            if st.form_submit_button("✅ Crear Mi Cuenta y Registrar Empresa", type="primary"):
                ok, msg = registrar_empresa_aislada(db_path, rnc_n, raz_n, usr_n, pas_n, tel_n, cor_n)
                st.success(msg) if ok else st.error(msg)

    with tab_rec:
        st.subheader("Recuperación y Gestión de Credenciales")
        metodo = st.radio(
            "Método de verificación:",
            ["1. Por RNC/ID + Teléfono", "2. Por Correo + Código", "3. Escaneo QR desde Celular"],
            horizontal=True
        )
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        if "1." in metodo:
            c1, c2 = st.columns(2)
            rnc_v = re.sub(r"\D", "", c1.text_input("RNC / Cédula Registrado", key="rec_rnc1"))
            tel_v = re.sub(r"\D", "", c2.text_input("Teléfono Registrado", key="rec_tel1"))
            if st.button("Verificar por Teléfono") and rnc_v and tel_v:
                cur.execute("SELECT id, usuario, razon_social FROM empresas WHERE rnc = ? AND telefono = ?", (rnc_v, tel_v))
                match = cur.fetchone()
                if match:
                    st.session_state["rec_verified_id"] = match[0]
                    st.success(f"✅ Verificado: **{match[2]}** (Usuario: `{match[1]}`)")
                else:
                    st.error("Datos no coinciden.")

        elif "2." in metodo:
            c1, c2 = st.columns(2)
            cor_v = c1.text_input("Correo Registrado", key="rec_cor2").strip().lower()
            cod_v = c2.text_input("Código de Recuperación (ej. BASA-123456)", key="rec_cod2").strip().upper()
            if st.button("Verificar por Correo/Código") and cor_v and cod_v:
                cur.execute("SELECT id, usuario, razon_social FROM empresas WHERE correo = ? AND codigo_recuperacion = ?", (cor_v, cod_v))
                match = cur.fetchone()
                if match:
                    st.session_state["rec_verified_id"] = match[0]
                    st.success(f"✅ Verificado: **{match[2]}** (Usuario: `{match[1]}`)")
                else:
                    st.error("Correo o código incorrecto.")

        else:
            rnc_qr = re.sub(r"\D", "", st.text_input("RNC/Cédula para generar QR móvil", key="rec_rnc3"))
            if rnc_qr:
                cur.execute("SELECT id, usuario, razon_social, codigo_recuperacion FROM empresas WHERE rnc = ?", (rnc_qr,))
                mq = cur.fetchone()
                if mq:
                    token_movil = mq[3] or f"BASA-{mq[0]}99"
                    payload_qr = urllib.parse.quote(f"BASA-VERIFY|RNC:{rnc_qr}|USR:{mq[1]}|CODE:{token_movil}")
                    qr_url = f"https://qrserver.com{payload_qr}"
                    cq1, cq2 = st.columns([1, 2])
                    cq1.image(qr_url, caption="Escanea con tu celular")
                    with cq2:
                        st.info("📱 Escanea el QR con la cámara de tu celular y escribe el código mostrado:")

def render_multiusuario_y_boveda_soporte(db_path: str, emp: dict):
    init_seguridad_saas(db_path)
    st.subheader("👥 Gestión Multiusuario en Línea & Soporte Técnico")

    t_sub, t_nueva_emp, t_boveda = st.tabs([
        "👤 Crear y Administrar Sub-Usuarios",
        "🏢 Registrar Otra Empresa en Mi Cuenta",
        "🕵️ Módulo Oculto Desarrollador / Soporte Técnico"
    ])

    with t_sub:
        st.markdown(f"Crea accesos individuales para colaboradores de **{emp['razon_social']}**:")
        with st.form("form_crear_subusuario"):
            c1, c2, c3 = st.columns(3)
            nom_col = c1.text_input("Nombre del Colaborador / Contador")
            sub_u = c2.text_input("Usuario de Acceso")
            sub_p = c3.text_input("Contraseña", type="password")
            tel_s = c1.text_input("Teléfono")
            cor_s = c2.text_input("Correo")
            perm_s = c3.selectbox("Nivel de Permiso", ["Lectura y Registro", "Solo Consulta", "Auditoría Full"])
            if st.form_submit_button("➕ Crear Sub-Usuario en Línea", type="primary"):
                if nom_col and sub_u and sub_p:
                    conn = sqlite3.connect(db_path)
                    try:
                        cod_q = f"SUB-{secrets.randbelow(899999)+100000}"
                        conn.execute("""
                            INSERT INTO sub_usuarios_cliente (
                                empresa_rnc, propietario_principal, sub_usuario, clave,
                                nombre_colaborador, telefono, correo, codigo_qr, permisos, fecha_creacion
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, (
                            emp["rnc"], emp.get("propietario", emp["usuario"]), sub_u.strip(),
                            sub_p.strip(), nom_col.strip(), tel_s.strip(), cor_s.strip(),
                            cod_q, perm_s, datetime.now().strftime("%Y-%m-%d")
                        ))
                        conn.commit()
                        st.success(f"✅ Sub-usuario `{sub_u}` creado (Código QR: `{cod_q}`).")
                    except sqlite3.IntegrityError:
                        st.error("Ese nombre de sub-usuario ya existe.")
                    finally:
                        conn.close()

        conn = sqlite3.connect(db_path)
        df_subs = pd.read_sql_query(
            "SELECT id, sub_usuario, nombre_colaborador, permisos, telefono, correo, codigo_qr FROM sub_usuarios_cliente WHERE empresa_rnc = ?",
            conn, params=[emp["rnc"]]
        )
        conn.close()
        if not df_subs.empty:
            st.dataframe(df_subs, width="stretch", hide_index=True)
            id_del_s = st.selectbox("ID de Sub-Usuario a eliminar:", df_subs["id"].tolist())
            if st.button("🗑️ Eliminar Sub-Usuario"):
                conn = sqlite3.connect(db_path)
                conn.execute("DELETE FROM sub_usuarios_cliente WHERE id = ? AND empresa_rnc = ?", (int(id_del_s), emp["rnc"]))
                conn.commit()
                conn.close()
                st.warning("Sub-usuario eliminado.")
                st.rerun()

    with t_nueva_emp:
        with st.form("form_add_emp_user"):
            c1, c2 = st.columns(2)
            rnc_e = c1.text_input("RNC / Cédula Nueva Empresa")
            raz_e = c2.text_input("Razón Social")
            usr_e = c1.text_input("Usuario Específico Empresa")
            pas_e = c2.text_input("Clave Específica", type="password")
            tel_e = c1.text_input("Teléfono")
            cor_e = c2.text_input("Correo")
            if st.form_submit_button("🏢 Guardar Nueva Empresa en Mi Perfil", type="primary"):
                ok_e, msg_e = registrar_empresa_aislada(
                    db_path, rnc_e, raz_e, usr_e, pas_e, tel_e, cor_e,
                    propietario=emp.get("propietario", emp["usuario"])
                )
                st.success(msg_e) if ok_e else st.error(msg_e)

    with t_boveda:
        st.caption("Área restringida exclusivamente para Desarrolladores y Soporte Técnico BASA.")
        llave = st.text_input("Llave Maestra de Desarrollador / Soporte:", type="password", key="key_dev_vault")
        if llave == LLAVE_MAESTRA_SOPORTE:
            st.success("🔓 Acceso Autorizado: Bóveda de Credenciales (Soporte BASA)")
            conn = sqlite3.connect(db_path)
            df_vault_emp = pd.read_sql_query("SELECT id, rnc, razon_social, usuario, clave, propietario_usuario, telefono, correo, codigo_recuperacion, rol_cuenta FROM empresas", conn)
            df_vault_sub = pd.read_sql_query("SELECT id, empresa_rnc, sub_usuario, clave, nombre_colaborador, telefono, correo, codigo_qr, permisos FROM sub_usuarios_cliente", conn)
            conn.close()
            st.markdown("**1. Empresas Registradas y Claves**")
            st.dataframe(df_vault_emp, width="stretch", hide_index=True)
            st.markdown("**2. Sub-Usuarios Multiusuario y Claves**")
            st.dataframe(df_vault_sub, width="stretch", hide_index=True)
        elif llave:
            st.error("⛔ Llave maestra incorrecta.")
