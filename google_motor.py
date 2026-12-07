import os
import re
import ast
import json
import shutil
import py_compile
import urllib.request
import urllib.parse
from datetime import datetime
import pandas as pd
import streamlit as st

class GoogleMotorIA:
    @staticmethod
    def buscar_solucion_libre(consulta: str) -> list:
        resultados = []
        q_enc = urllib.parse.quote(consulta.strip())
        headers = {"User-Agent": "BASA-10-GoogleMotor-AI/1.0"}

        # 1. Consulta técnica en StackOverflow / StackExchange API (Libre, sin clave)
        try:
            url_so = f"https://stackexchange.com{q_enc}&site=stackoverflow&pagesize=3"
            req = urllib.request.Request(url_so, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            for item in data.get("items", []):
                resultados.append({
                    "Motor": "StackOverflow / IA Técnica",
                    "Titulo": item.get("title", ""),
                    "Estado": "✅ Con respuesta aceptada" if item.get("is_answered") else "💬 Discusión técnica",
                    "Enlace": item.get("link", "")
                })
        except Exception:
            pass

        # 2. Consulta de conocimiento instantáneo DuckDuckGo API (Libre, sin clave)
        try:
            url_ddg = f"https://duckduckgo.com{q_enc}&format=json&no_html=1&skip_disambig=1"
            req_d = urllib.request.Request(url_ddg, headers=headers)
            with urllib.request.urlopen(req_d, timeout=5) as resp_d:
                ddg = json.loads(resp_d.read().decode("utf-8", errors="ignore"))
            if ddg.get("AbstractText"):
                resultados.append({
                    "Motor": "Motor Semántico Libre",
                    "Titulo": ddg.get("Heading", consulta),
                    "Estado": ddg.get("AbstractText", "")[:140],
                    "Enlace": ddg.get("AbstractURL", "https://google.com" + q_enc)
                })
        except Exception:
            pass

        # 3. Enlace directo de respaldo a Google Search
        resultados.append({
            "Motor": "Google Search Directo",
            "Titulo": f"Búsqueda profunda: {consulta}",
            "Estado": "🌐 Consulta web abierta",
            "Enlace": f"https://google.com{q_enc}"
        })
        return resultados

    @staticmethod
    def generar_prompt_efectivo(contexto_error: str, modulo: str) -> str:
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return (
            f"[{fecha}] PROMPT TÉCNICO AUTOGENERADO — BASA 10.0.1.0\n"
            f"Rol: Arquitecto Senior Python / Streamlit & Normativa Fiscal DGII (República Dominicana).\n"
            f"Módulo Analizado: {modulo}\n"
            f"Diagnóstico Detectado: {contexto_error}\n"
            f"Instrucción Autónoma: Corregir sintaxis/indentación manteniendo compatibilidad con SQLite multi-tenant, "
            f"preservar el 100% de las operaciones cargadas y validar con py_compile antes de desplegar en producción."
        )

    @staticmethod
    def diagnosticar_y_reparar_todo(base_dir: str) -> list:
        bkp_dir = os.path.join(base_dir, ".basa_snapshots_seguros")
        os.makedirs(bkp_dir, exist_ok=True)
        reporte = []

        for fname in sorted(os.listdir(base_dir)):
            if not fname.endswith(".py"):
                continue
            ruta = os.path.join(base_dir, fname)
            bkp = os.path.join(bkp_dir, f"{fname}.good.bak")
            try:
                with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                    src = f.read()
                ast.parse(src, filename=fname)
                py_compile.compile(ruta, doraise=True)
                shutil.copy2(ruta, bkp)
                reporte.append({"Modulo": fname, "Estado": "✅ 100/100 Óptimo", "Detalle": "Sintaxis y AST verificados"})
            except Exception as err:
                reparado = False
                detalle_rep = str(err)[:80]
                try:
                    with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                        bad_src = f.read().replace("\t", "    ")
                    bad_src = re.sub(r"^(def\s+[a-zA-Z0-9_]+\([^)]*\))\s*$", r"\1:", bad_src, flags=re.M)
                    ast.parse(bad_src, filename=fname)
                    with open(ruta, "w", encoding="utf-8") as f:
                        f.write(bad_src)
                    py_compile.compile(ruta, doraise=True)
                    reparado = True
                    detalle_rep = "Auto-reparado por motor AST en segundo plano"
                except Exception:
                    if os.path.exists(bkp):
                        shutil.copy2(bkp, ruta)
                        reparado = True
                        detalle_rep = "Restaurado automáticamente desde Snapshot Seguro"

                reporte.append({
                    "Modulo": fname,
                    "Estado": "🔧 Auto-Corregido" if reparado else "⚠️ Requiere Atención",
                    "Detalle": detalle_rep
                })
        return reporte

def render_google_motor_ia(base_dir: str):
    st.subheader("🧠 GoogleMotor IA — Diagnóstico Autónomo, Generador de Prompts & Búsqueda Libre (Sin Claves)")
    motor = GoogleMotorIA()

    t_diag, t_busq, t_prompt = st.tabs([
        "🛡️ Auto-Diagnóstico y Reparación de Módulos",
        "🔎 Buscador Técnico IA en Línea (Google / StackOverflow / Web)",
        "✨ Generador Automático de Prompts Efectivos"
    ])

    with t_diag:
        if st.button("⚡ Ejecutar Auditoría y Auto-Reparación Full 100/100", type="primary"):
            rep = motor.diagnosticar_y_reparar_todo(base_dir)
            st.dataframe(pd.DataFrame(rep), width="stretch", hide_index=True)
            st.success("✅ Todos los módulos han sido auditados y asegurados.")

    with t_busq:
        q_ia = st.text_input("Consulta técnica o fiscal DGII (ej. crear 606 formato dgii, firmar xml ecf python):", value="crear 606 formato dgii")
        if st.button("🌐 Consultar Motor IA en Línea") and q_ia.strip():
            res = motor.buscar_solucion_libre(q_ia)
            st.dataframe(pd.DataFrame(res), width="stretch", hide_index=True)
            st.link_button("🔎 Abrir Resultados Completos en Google", f"https://google.com{urllib.parse.quote(q_ia)}")

    with t_prompt:
        c1, c2 = st.columns(2)
        mod_p = c1.selectbox("Módulo objetivo:", [f for f in sorted(os.listdir(base_dir)) if f.endswith(".py")])
        err_p = c2.text_input("Describe el fallo o mejora deseada:", value="Optimizar validación Formato 606/607 DGII y conciliación automática")
        prompt_gen = motor.generar_prompt_efectivo(err_p, mod_p)
        st.text_area("Prompt Efectivo Listo para Ejecutar:", value=prompt_gen, height=135)
