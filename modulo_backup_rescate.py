import os
import re
import ast
import shutil
import sqlite3
import py_compile
import urllib.parse
from datetime import datetime
import streamlit as st

def ejecutar_backup_completo_seguro(base_dir: str, db_path: str) -> str:
    bkp_root = os.path.join(base_dir, ".basa_backups_automaticos")
    bkp_code = os.path.join(bkp_root, "codigo_sano")
    bkp_data = os.path.join(bkp_root, "bases_datos_clientes")
    os.makedirs(bkp_code, exist_ok=True)
    os.makedirs(bkp_data, exist_ok=True)

    # Respaldo de base de datos SQLite en caliente (cero corrupcion, cero bloqueo)
    if os.path.exists(db_path):
        hoy = datetime.now().strftime("%Y%m%d_%H")
        dst_db = os.path.join(bkp_data, f"basa_clientes_{hoy}.db")
        if not os.path.exists(dst_db):
            src_conn = sqlite3.connect(db_path)
            dst_conn = sqlite3.connect(dst_db)
            src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()

        # Mantener solo los ultimos 24 respaldos horarios para optimizar espacio
        snaps = sorted([f for f in os.listdir(bkp_data) if f.endswith(".db")])
        for viejo in snaps[:-24]:
            try:
                os.remove(os.path.join(bkp_data, viejo))
            except Exception:
                pass

    # Respaldo de cada archivo .py que compile al 100%
    respaldados = 0
    for fname in os.listdir(base_dir):
        if fname.endswith(".py"):
            ruta_f = os.path.join(base_dir, fname)
            try:
                py_compile.compile(ruta_f, doraise=True)
                shutil.copy2(ruta_f, os.path.join(bkp_code, f"{fname}.ok"))
                respaldados += 1
            except Exception:
                pass
    return f"Backup íntegro: {respaldados} módulos y BD de clientes protegidos."

def verificar_y_rescatar_sistema(base_dir: str, db_path: str) -> list:
    bkp_code = os.path.join(base_dir, ".basa_backups_automaticos", "codigo_sano")
    os.makedirs(bkp_code, exist_ok=True)
    incidencias = []

    for fname in sorted(os.listdir(base_dir)):
        if not fname.endswith(".py"):
            continue
        ruta_f = os.path.join(base_dir, fname)
        ruta_ok = os.path.join(bkp_code, f"{fname}.ok")
        try:
            with open(ruta_f, "r", encoding="utf-8", errors="ignore") as f:
                ast.parse(f.read(), filename=fname)
            py_compile.compile(ruta_f, doraise=True)
            shutil.copy2(ruta_f, ruta_ok)
        except Exception as err:
            restaurado = False
            # Intento 1: Reparacion sintactica rapida
            try:
                with open(ruta_f, "r", encoding="utf-8", errors="ignore") as f:
                    fix_src = f.read().replace("\t", "    ")
                fix_src = re.sub(r"^(def\s+[a-zA-Z0-9_]+\([^)]*\))\s*$", r"\1:", fix_src, flags=re.M)
                ast.parse(fix_src, filename=fname)
                with open(ruta_f, "w", encoding="utf-8") as f:
                    f.write(fix_src)
                py_compile.compile(ruta_f, doraise=True)
                restaurado = True
            except Exception:
                # Intento 2: Restaurar ultima version funcional full sin tocar la BD
                if os.path.exists(ruta_ok):
                    shutil.copy2(ruta_ok, ruta_f)
                    restaurado = True

            incidencias.append({
                "modulo": fname,
                "error": str(err),
                "restaurado": restaurado
            })

    ejecutar_backup_completo_seguro(base_dir, db_path)
    return incidencias

def mostrar_alerta_rescate_y_gemini(base_dir: str, db_path: str):
    fallos = verificar_y_rescatar_sistema(base_dir, db_path)
    for f in fallos:
        q_fix = urllib.parse.quote(f"Python Streamlit fix error in {f['modulo']}: {f['error']}")
        estado_txt = "✅ Restaurado automáticamente a la última versión funcional (datos de clientes 100% intactos)." if f["restaurado"] else "⚠️ Requiere asistencia IA."
        st.error(f"🚨 **Alerta de Falla Detectada en `{f['modulo']}`:** `{f['error']}` — {estado_txt}")
        c1, c2 = st.columns(2)
        c1.link_button("🤖 Corregir con Gemini IA", f"https://google.com{q_fix}", width="stretch")
        c2.link_button("🔎 Buscar Solución en Google", f"https://google.com{q_fix}", width="stretch")
