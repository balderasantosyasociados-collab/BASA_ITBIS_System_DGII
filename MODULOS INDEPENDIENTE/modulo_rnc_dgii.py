import os
import re
import zipfile
import pandas as pd
import streamlit as st

@st.cache_data(show_spinner="Cargando Padrón Oficial RNC de la DGII...")
def cargar_padron_dgii(base_dir: str):
    txt_path = os.path.join(base_dir, "DGII_RNC.TXT")
    zip_files = [f for f in os.listdir(base_dir) if f.lower().endswith(".zip")]
    lineas = []

    if os.path.exists(txt_path):
        with open(txt_path, "r", encoding="latin-1", errors="ignore") as f:
            lineas = f.readlines()
    elif zip_files:
        for zname in zip_files:
            zpath = os.path.join(base_dir, zname)
            if zipfile.is_zipfile(zpath):
                with zipfile.ZipFile(zpath, "r") as z:
                    target = next((n for n in z.namelist() if n.upper().endswith("DGII_RNC.TXT")), None)
                    if target:
                        lineas = z.read(target).decode("latin-1", errors="ignore").splitlines()
                        break

    padron = {}
    for l in lineas:
        c = l.split("|")
        if len(c) >= 10:
            rnc = re.sub(r"\D", "", c[0])
            if rnc:
                padron[rnc] = {
                    "RNC_Cedula": rnc,
                    "Razon_Social": c[1].strip(),
                    "Nombre_Comercial": c[2].strip(),
                    "Actividad_Economica": c[3].strip(),
                    "Fecha_Inicio": c[8].strip(),
                    "Estado": c[9].strip().upper(),
                    "Regimen_Pago": c[10].strip().upper() if len(c) > 10 else ""
                }
    return padron

def consultar_rnc_rapido(base_dir: str, rnc: str):
    rnc_clean = re.sub(r"\D", "", str(rnc))
    if len(rnc_clean) not in (9, 11):
        return None
    padron = cargar_padron_dgii(base_dir)
    return padron.get(rnc_clean)

def render_consulta_rnc(base_dir: str):
    st.markdown("""
        <style>
        .dgii-card { background-color: #f8f9fa; border-left: 5px solid #2cb34a; padding: 15px; border-radius: 5px; margin-bottom: 10px; }
        .dgii-warn { background-color: #fff3cd; border-left: 5px solid #dc3545; padding: 15px; border-radius: 5px; margin-bottom: 10px; }
        </style>
    """, unsafe_allow_html=True)

    st.subheader("🔎 Consulta Oficial de Contribuyentes (Padrón RNC / Cédula DGII)")
    padron = cargar_padron_dgii(base_dir)

    if not padron:
        st.warning("Coloca el archivo `.zip` que contiene `TMP/DGII_RNC.TXT` (o el archivo `DGII_RNC.TXT`) dentro de la carpeta del sistema.")
        return

    st.caption(f"✅ Padrón Oficial DGII activo en memoria: **{len(padron):,}** contribuyentes.")

    tab_rnc, tab_nombre = st.tabs(["🆔 RNC / Cédula", "🏢 Nombre / Razón Social"])

    with tab_rnc:
        col1, col2 = st.columns([2, 1])
        with col1:
            q_rnc = re.sub(r"\D", "", st.text_input("Introduzca el RNC o Cédula", max_chars=11, placeholder="Escriba un RNC o Cédula (9 u 11 dígitos)", key="in_rnc"))
        with col2:
            st.write("")
            st.write("")
            buscar_rnc = st.button("Buscar por RNC / Cédula", type="primary", use_container_width=True)

        if buscar_rnc and q_rnc:
            info = padron.get(q_rnc)
            if info:
                if info["Estado"] == "ACTIVO":
                    st.markdown(f"<div class='dgii-card'><b>✅ CONTRIBUYENTE ACTIVO</b><br><b>Razón Social:</b> {info['Razon_Social']}<br><b>Nombre Comercial:</b> {info['Nombre_Comercial']}<br><b>Actividad:</b> {info['Actividad_Economica']} | <b>Régimen:</b> {info['Regimen_Pago']}</div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='dgii-warn'><b>⚠️ ATENCIÓN — ESTADO: {info['Estado']}</b><br><b>Razón Social:</b> {info['Razon_Social']}<br><i>No admite crédito fiscal en el Formato 606 si está dado de baja o suspendido.</i></div>", unsafe_allow_html=True)
                st.table(pd.DataFrame([info]))
            else:
                st.error("No se encontró ningún contribuyente con ese RNC o Cédula en el padrón.")

    with tab_nombre:
        col_n1, col_n2 = st.columns([2, 1])
        with col_n1:
            q_nom = st.text_input("Introduzca el Nombre o Razón Social (mínimo 4 caracteres)", placeholder="Ej. PRICESMART, SIRENA, FERRETERIA...", key="in_nom").upper().strip()
        with col_n2:
            st.write("")
            st.write("")
            buscar_nom = st.button("Buscar por Nombre", type="primary", use_container_width=True)

        if buscar_nom:
            if len(q_nom) < 4:
                st.warning("Por favor escriba al menos 4 caracteres para buscar por Nombre o Razón Social.")
            else:
                palabras = q_nom.split()
                resultados = [
                    v for v in padron.values()
                    if all(p in v["Razon_Social"].upper() or p in v["Nombre_Comercial"].upper() for p in palabras)
                ]
                if resultados:
                    st.success(f"Se encontraron **{len(resultados):,}** coincidencias (mostrando las primeras 100):")
                    st.dataframe(pd.DataFrame(resultados[:100]), use_container_width=True, hide_index=True)
                else:
                    st.info("No se encontraron contribuyentes con ese nombre o razón social.")
