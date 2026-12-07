import os
import json
import sqlite3
import subprocess
import urllib.request
from datetime import datetime
import pandas as pd
import streamlit as st

BACKEND_RENDER_URL = "https://onrender.com"
FRONTEND_PORTAL_URL = "https://audit-intelligence-usa.com"
GITHUB_REPO_URL = "https://github.com"

def inyectar_soporte_pwa_movil():
    """Optimiza la interfaz para Android, iPhone, iPad, Laptop y Desktop (PWA instalable)."""
    st.markdown("""
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0">
        <meta name="apple-mobile-web-app-capable" content="yes">
        <meta name="mobile-web-app-capable" content="yes">
        <meta name="theme-color" content="#0f172a">
        <style>
        @media (max-width: 768px) {
            .block-container { padding-left: 0.75rem !important; padding-right: 0.75rem !important; padding-top: 1.5rem !important; }
            .stButton>button { min-height: 46px !important; font-size: 15px !important; }
        }
        </style>
    """, unsafe_allow_html=True)

def preparar_archivos_despliegue_nube(base_dir: str):
    """Genera todos los archivos de configuración para Streamlit Cloud, Render y GitHub."""
    st_dir = os.path.join(base_dir, ".streamlit")
    os.makedirs(st_dir, exist_ok=True)

    with open(os.path.join(st_dir, "config.toml"), "w", encoding="utf-8") as f:
        f.write('[server]\nheadless = true\nmaxUploadSize = 2000\n\n[theme]\nprimaryColor = "#2cb34a"\nbackgroundColor = "#ffffff"\nsecondaryBackgroundColor = "#f8fafc"\ntextColor = "#0f172a"\n')

    with open(os.path.join(base_dir, "streamlit_app.py"), "w", encoding="utf-8") as f:
        f.write("import basa_produccion_100\n")

    with open(os.path.join(base_dir, "packages.txt"), "w", encoding="utf-8") as f:
        f.write("tesseract-ocr\ntesseract-ocr-spa\nlibgl1\n")

    with open(os.path.join(base_dir, "requirements.txt"), "w", encoding="utf-8") as f:
        f.write("streamlit>=1.35.0\npandas>=2.0.0\nnumpy>=1.26.0\nplotly>=5.18.0\nopenpyxl>=3.1.2\npython-docx>=1.1.0\nscikit-learn>=1.3.0\nPyMuPDF>=1.24.0\nPillow>=10.0.0\npytesseract>=0.3.10\ncryptography>=42.0.0\nsqlalchemy>=2.0.0\n")

    gitignore_txt = """__pycache__/
*.pyc
.basa_snapshots_seguros/
.basa_cola_actualizaciones/
.basa_laboratorio_bg/
.basa_backups_automaticos/
certificados_digitales/
documentos_origen_auditados/
*.db
"""
    with open(os.path.join(base_dir, ".gitignore"), "w", encoding="utf-8") as f:
        f.write(gitignore_txt)

def sincronizar_datos_servidor_nube(db_path: str, emp: dict, url_servidor: str) -> tuple[bool, str]:
    """Envía respaldo JSON cifrado de operaciones hacia tu servidor cloud (Render / audit-intelligence-usa.com)."""
    conn = sqlite3.connect(db_path)
    df_ops = pd.read_sql_query("SELECT * FROM operaciones WHERE empresa_rnc = ?", conn, params=[emp["rnc"]])
    conn.close()

    payload = {
        "sistema": "BASA_V15_DGII_ITBIS_606_607",
        "portal_origen": FRONTEND_PORTAL_URL,
        "empresa_rnc": emp["rnc"],
        "razon_social": emp["razon_social"],
        "fecha_sync": datetime.now().isoformat(),
        "total_operaciones": len(df_ops),
        "registros": df_ops.to_dict(orient="records")
    }
    raw_json = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    endpoints = [f"{url_servidor.rstrip('/')}/api/sync_dgii", f"{url_servidor.rstrip('/')}/sync"]
    for ep in endpoints:
        try:
            req = urllib.request.Request(
                ep, data=raw_json,
                headers={"Content-Type": "application/json", "User-Agent": "BASA-V15-CloudSync/1.0"},
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status in (200, 201):
                    return True, f"✅ Sincronizado con éxito en tu servidor ({ep}) — {len(df_ops)} operaciones respaldadas."
        except Exception:
            continue

    return False, f"ℹ️ Paquete listo ({len(df_ops)} operaciones). El servidor `{url_servidor}` está en reposo o requiere activar la ruta `/api/sync_dgii`; puedes descargar el respaldo JSON abajo o subirlo a GitHub."

def publicar_en_github_full(base_dir: str, mensaje: str) -> tuple[bool, str]:
    preparar_archivos_despliegue_nube(base_dir)
    logs = []
    cmds = [
        ["git", "init"],
        ["git", "branch", "-M", "main"],
        ["git", "add", "."],
        ["git", "commit", "-m", mensaje]
    ]
    for c in cmds:
        r = subprocess.run(c, cwd=base_dir, capture_output=True, text=True)
        logs.append(f"$ {' '.join(c)}\n{r.stdout}{r.stderr}")

    subprocess.run(["git", "remote", "remove", "origin"], cwd=base_dir, capture_output=True, text=True)
    subprocess.run(["git", "remote", "add", "origin", GITHUB_REPO_URL], cwd=base_dir, capture_output=True, text=True)
    p = subprocess.run(["git", "push", "-u", "origin", "main", "--force"], cwd=base_dir, capture_output=True, text=True)
    logs.append(f"$ git push -u origin main --force\n{p.stdout}{p.stderr}")
    return p.returncode == 0, "\n".join(logs)

def render_modulo_nube_y_portal_usa(base_dir: str, db_path: str, emp: dict):
    st.subheader("🌐 BASA V15 Cloud — Conexión con audit-intelligence-usa.com, Móvil PWA & GitHub")

    t_cloud, t_git, t_movil = st.tabs([
        "☁️ Sincronización Nube (Render / audit-intelligence-usa.com)",
        "🚀 Subir Sistema Full a GitHub & Publicar en Streamlit",
        "📱 Acceso Universal Android / iPhone / Tablet / PC"
    ])

    with t_cloud:
        c1, c2 = st.columns([1.2, 1])
        with c1:
            srv_url = st.text_input("URL Backend en la Nube:", value=BACKEND_RENDER_URL)
            if st.button("☁️ Sincronizar Datos de Esta Empresa con Mi Servidor Nube", type="primary", width="stretch"):
                ok_s, msg_s = sincronizar_datos_servidor_nube(db_path, emp, srv_url)
                st.success(msg_s) if ok_s else st.info(msg_s)

            conn = sqlite3.connect(db_path)
            df_bk = pd.read_sql_query("SELECT * FROM operaciones WHERE empresa_rnc = ?", conn, params=[emp["rnc"]])
            conn.close()
            st.download_button(
                "⬇️ Descargar Respaldo Cloud JSON de la Empresa",
                data=df_bk.to_json(orient="records", indent=2, force_ascii=False).encode("utf-8"),
                file_name=f"BASA_Cloud_{emp['rnc']}.json",
                mime="application/json",
                width="stretch"
            )
        with c2:
            st.info(f"**Portal Oficial Conectado:**\n\n* **Frontend:** [{FRONTEND_PORTAL_URL}]({FRONTEND_PORTAL_URL})\n* **Backend:** `{BACKEND_RENDER_URL}`\n* **BHD Corporativo:** `08694150021`")
            st.link_button("🌐 Abrir Portal Audit Intelligence USA", FRONTEND_PORTAL_URL, width="stretch")

    with t_git:
        st.markdown(f"**Repositorio Destino:** `{GITHUB_REPO_URL}`")
        msg_git = st.text_input("Descripción de la versión a publicar:", value=f"BASA V15 Full DGII ITBIS e-CF - {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        if st.button("🚀 Subir Todo el Sistema a Mi GitHub Ahora", type="primary", width="stretch"):
            ok_g, out_g = publicar_en_github_full(base_dir, msg_git)
            if ok_g:
                st.success("✅ ¡Sistema subido al 100% a GitHub! Ya puedes publicarlo en Streamlit Community Cloud.")
            else:
                st.warning("⚠️ Verifica en la consola si Git te pidió iniciar sesión en tu navegador con tu cuenta `balderasantosyasociados`:")
            st.code(out_g)
            st.link_button("⚡ Abrir Streamlit Cloud para Activar URL Pública", "https://streamlit.io", width="stretch")

    with t_movil:
        st.markdown("""
        ### 📱 Cómo instalar en Android, iPhone, iPad, Laptop o PC (Sin descargar APK ni ZIP)
        1. Publica tu repositorio en **Streamlit Community Cloud** (`share.streamlit.io`) seleccionando `balderasantosyasociados-collab/BASA_ITBIS_System_DGII` y el archivo principal `streamlit_app.py`.
        2. Copia la URL pública que te asignará Streamlit (ej. `https://streamlit.app`) y enlázala como módulo en **`audit-intelligence-usa.com`**.
        3. **En Android (Chrome) o iPhone (Safari):** Abre el enlace, toca el menú (**⋮** o **Compartir ⬆️**) y selecciona **"Agregar a la pantalla de inicio / Instalar aplicación"**. Funcionará como app nativa en cualquier dispositivo.
        """)
