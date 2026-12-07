import os
import re
import ast
import shutil
import py_compile
from datetime import datetime
import pandas as pd
import streamlit as st

PATRONES_PELIGROSOS = [
    (r"\b(eval|exec)\s*\(", "Ejecución dinámica de código arbitrario"),
    (r"\bos\.system\s*\(", "Llamada directa a consola del sistema"),
    (r"\bshutil\.rmtree\s*\(", "Borrado recursivo masivo"),
    (r"DROP\s+TABLE|TRUNCATE\s+TABLE", "Intento destructivo sobre tablas SQL")
]

def crear_respaldo_seguro(base_dir: str, fname: str):
    bkp_dir = os.path.join(base_dir, ".basa_snapshots_seguros")
    os.makedirs(bkp_dir, exist_ok=True)
    ruta_orig = os.path.join(base_dir, fname)
    ruta_bkp = os.path.join(bkp_dir, f"{fname}.good.bak")
    if os.path.exists(ruta_orig):
        shutil.copy2(ruta_orig, ruta_bkp)

def auditar_escudo_y_sintaxis(base_dir: str) -> dict:
    if "cache_mtimes_py" not in st.session_state:
        st.session_state["cache_mtimes_py"] = {}
    if "ultimo_estado_escudo" not in st.session_state:
        st.session_state["ultimo_estado_escudo"] = None

    todos_py = sorted([f for f in os.listdir(base_dir) if f.endswith(".py")])
    mtimes_actual = {f: os.path.getmtime(os.path.join(base_dir, f)) for f in todos_py}

    if mtimes_actual == st.session_state["cache_mtimes_py"] and st.session_state["ultimo_estado_escudo"]:
        res = dict(st.session_state["ultimo_estado_escudo"])
        res["timestamp"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        return res

    alertas_virus = []
    reparaciones = []
    archivos_ok = 0

    for fname in todos_py:
        ruta = os.path.join(base_dir, fname)
        try:
            with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                contenido = f.read()
            if fname not in ("modulo_autovigilancia_ia.py", "modulo_admin_cloud_full.py"):
                for patron, desc in PATRONES_PELIGROSOS:
                    if re.search(patron, contenido, flags=re.I):
                        alertas_virus.append({"Archivo": fname, "Amenaza": desc})
            py_compile.compile(ruta, doraise=True)
            crear_respaldo_seguro(base_dir, fname)
            archivos_ok += 1
        except Exception as err:
            ruta_bkp = os.path.join(base_dir, ".basa_snapshots_seguros", f"{fname}.good.bak")
            if os.path.exists(ruta_bkp):
                shutil.copy2(ruta_bkp, ruta)
                msg = "Restaurado desde Snapshot Íntegro (.good.bak)"
            else:
                msg = f"Error detectado: {str(err)[:60]}"
            reparaciones.append({
                "Hora": datetime.now().strftime("%H:%M:%S"),
                "Archivo": fname,
                "Accion_IA": msg
            })

    estado = {
        "total_py": len(todos_py),
        "archivos_ok": archivos_ok,
        "alertas_virus": alertas_virus,
        "reparaciones": reparaciones,
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    }
    st.session_state["cache_mtimes_py"] = mtimes_actual
    st.session_state["ultimo_estado_escudo"] = estado
    return estado

@st.fragment(run_every=3)
def demonio_autovigilancia_3seg(base_dir: str):
    estado = auditar_escudo_y_sintaxis(base_dir)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🛡️ Escudo Antivirus & AST", "ACTIVO (3s)", f"{estado['archivos_ok']}/{estado['total_py']} módulos OK")
    c2.metric("🦠 Amenazas", f"{len(estado['alertas_virus'])}", "Protegido")
    c3.metric("🔧 Auto-Curaciones", f"{len(estado['reparaciones'])}", "Segundo plano")
    c4.metric("⏱️ Latido", estado["timestamp"].split(" ")[1], "Online")
