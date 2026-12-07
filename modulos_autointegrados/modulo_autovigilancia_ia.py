import os
import re
import ast
import shutil
import hashlib
import py_compile
from datetime import datetime
import pandas as pd
import streamlit as st

PATRONES_PELIGROSOS = [
    (r"\b(eval|exec)\s*\(", "Ejecución dinámica de código arbitrario (eval/exec)"),
    (r"\bos\.system\s*\(", "Llamada directa a consola del sistema (os.system)"),
    (r"\bshutil\.rmtree\s*\(", "Borrado recursivo masivo de carpetas (rmtree)"),
    (r"base64\.b64decode\s*\(.*(exec|eval)", "Payload ofuscado en Base64"),
    (r"DROP\s+TABLE|TRUNCATE\s+TABLE", "Intento destructivo sobre tablas SQL")
]

ARCHIVOS_PROTEGIDOS = [
    "app_final.py", "modulo_rnc_dgii.py", "modulo_ncf_dgii.py",
    "modulo_bancos_rd.py", "modulo_ecf_emisor.py", "modulo_conectores_erp.py",
    "modulo_importador_erp.py", "modulo_basa10_core.py",
    "modulo_audit_global_100.py", "modulo_admin_cloud_full.py",
    "modulo_ia_autonoma_360.py", "modulo_autovigilancia_ia.py"
]

def crear_respaldo_seguro(base_dir: str, fname: str):
    bkp_dir = os.path.join(base_dir, ".basa_snapshots_seguros")
    os.makedirs(bkp_dir, exist_ok=True)
    ruta_orig = os.path.join(base_dir, fname)
    ruta_bkp = os.path.join(bkp_dir, f"{fname}.good.bak")
    if os.path.exists(ruta_orig):
        try:
            py_compile.compile(ruta_orig, doraise=True)
            shutil.copy2(ruta_orig, ruta_bkp)
        except Exception:
            pass

def intentar_autoreparacion_ast(base_dir: str, fname: str) -> tuple[bool, str]:
    ruta_orig = os.path.join(base_dir, fname)
    ruta_bkp = os.path.join(base_dir, ".basa_snapshots_seguros", f"{fname}.good.bak")

    try:
        with open(ruta_orig, "r", encoding="utf-8", errors="ignore") as f:
            src = f.read()

        src_limpio = src.replace("\t", "    ")
        src_limpio = re.sub(r"^(def\s+[a-zA-Z0-9_]+\([^)]*\))\s*$", r"\1:", src_limpio, flags=re.M)
        src_limpio = re.sub(r"^(class\s+[a-zA-Z0-9_]+(?:\([^)]*\))?)\s*$", r"\1:", src_limpio, flags=re.M)

        ast.parse(src_limpio, filename=fname)
        with open(ruta_orig, "w", encoding="utf-8") as f:
            f.write(src_limpio)
        py_compile.compile(ruta_orig, doraise=True)
        crear_respaldo_seguro(base_dir, fname)
        return True, "Auto-reparado por motor AST (sangría / dos puntos corregidos)."
    except Exception:
        if os.path.exists(ruta_bkp):
            shutil.copy2(ruta_bkp, ruta_orig)
            return True, "Restaurado automáticamente desde Snapshot Íntegro (.good.bak)."
        return False, "Requiere revisión manual (sin snapshot previo disponible)."

def auditar_escudo_y_sintaxis(base_dir: str) -> dict:
    alertas_virus = []
    reparaciones = []
    archivos_ok = 0

    todos_py = [f for f in os.listdir(base_dir) if f.endswith(".py")]
    for fname in todos_py:
        ruta = os.path.join(base_dir, fname)
        try:
            with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                contenido = f.read()

            if fname not in ("modulo_autovigilancia_ia.py", "modulo_admin_cloud_full.py"):
                for patron, desc in PATRONES_PELIGROSOS:
                    if re.search(patron, contenido, flags=re.I):
                        alertas_virus.append({
                            "Archivo": fname,
                            "Amenaza_Detectada": desc,
                            "Accion": "Cuarentena preventiva recomendada"
                        })

            py_compile.compile(ruta, doraise=True)
            crear_respaldo_seguro(base_dir, fname)
            archivos_ok += 1
        except Exception as err:
            ok_rep, msg_rep = intentar_autoreparacion_ast(base_dir, fname)
            reparaciones.append({
                "Hora": datetime.now().strftime("%H:%M:%S"),
                "Archivo": fname,
                "Error_Detectado": str(err)[:70],
                "Resultado_IA": f"{'✅ ' if ok_rep else '❌ '}{msg_rep}"
            })

    return {
        "total_py": len(todos_py),
        "archivos_ok": archivos_ok,
        "alertas_virus": alertas_virus,
        "reparaciones": reparaciones,
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    }

@st.fragment(run_every=3)
def demonio_autovigilancia_3seg(base_dir: str):
    estado = auditar_escudo_y_sintaxis(base_dir)

    if "historial_reparaciones_ia" not in st.session_state:
        st.session_state["historial_reparaciones_ia"] = []
    if estado["reparaciones"]:
        st.session_state["historial_reparaciones_ia"].extend(estado["reparaciones"])

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🛡️ Escudo Antivirus & AST", "ACTIVO (Ciclo 3s)", f"{estado['archivos_ok']}/{estado['total_py']} módulos sanos")
    c2.metric("🦠 Amenazas / Inyecciones", f"{len(estado['alertas_virus'])}", "Limpio" if not estado["alertas_virus"] else "Alerta", delta_color="inverse")
    c3.metric("🔧 Auto-Reparaciones IA", f"{len(st.session_state['historial_reparaciones_ia'])}", "Segundo plano")
    c4.metric("⏱️ Último Latido", estado["timestamp"].split(" ")[1], "Autovigilancia 100/100")

    if estado["alertas_virus"]:
        st.error("⚠️ **ALERTA DE SEGURIDAD ANTIVIRUS:** Se detectaron patrones sospechosos en archivos externos:")
        st.dataframe(pd.DataFrame(estado["alertas_virus"]), use_container_width=True, hide_index=True)

    if st.session_state["historial_reparaciones_ia"]:
        with st.expander("📋 Bitácora de Auto-Correcciones Ejecutadas en Segundo Plano", expanded=True):
            st.dataframe(pd.DataFrame(st.session_state["historial_reparaciones_ia"]), use_container_width=True, hide_index=True)
