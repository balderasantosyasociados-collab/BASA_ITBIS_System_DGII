import re
import urllib.parse
import streamlit as st
from modulo_rnc_dgii import consultar_rnc_rapido

TIPOS_NCF_TRADICIONAL = {
    "B01": ("Factura de Crédito Fiscal", True),
    "B02": ("Factura de Consumo", False),
    "B03": ("Nota de Débito", True),
    "B04": ("Nota de Crédito", True),
    "B11": ("Comprobante de Compras (Informales)", True),
    "B12": ("Registro Único de Ingresos", False),
    "B13": ("Comprobante para Gastos Menores", True),
    "B14": ("Comprobante para Regímenes Especiales", True),
    "B15": ("Comprobante Gubernamental", True),
    "B16": ("Comprobante para Exportaciones", False),
    "B17": ("Comprobante para Pagos al Exterior", True),
}

TIPOS_ENCF_ELECTRONICO = {
    "E31": ("Factura de Crédito Fiscal Electrónica", True),
    "E32": ("Factura de Consumo Electrónica", False),
    "E33": ("Nota de Débito Electrónica", True),
    "E34": ("Nota de Crédito Electrónica", True),
    "E41": ("Comprobante Electrónico de Compras", True),
    "E43": ("Comprobante Electrónico para Gastos Menores", True),
    "E44": ("Comprobante Electrónico para Regímenes Especiales", True),
    "E45": ("Comprobante Electrónico Gubernamental", True),
    "E46": ("Comprobante Electrónico para Exportaciones", False),
    "E47": ("Comprobante Electrónico para Pagos al Exterior", True),
}

def analizar_ncf_completo(ncf: str) -> dict:
    ncf_c = re.sub(r"[^A-Z0-9]", "", str(ncf).upper())
    if len(ncf_c) == 11 and ncf_c.startswith("B"):
        pref = ncf_c[:3]
        seq = ncf_c[3:]
        if pref in TIPOS_NCF_TRADICIONAL and seq.isdigit() and int(seq) > 0:
            desc, cred = TIPOS_NCF_TRADICIONAL[pref]
            return {
                "valido": True, "modalidad": "NCF Tradicional (Serie B - 11 dígitos)",
                "prefijo": pref, "descripcion": desc, "secuencia": seq,
                "credito_fiscal_606": cred, "ncf_limpio": ncf_c
            }
    elif len(ncf_c) == 13 and ncf_c.startswith("E"):
        pref = ncf_c[:3]
        seq = ncf_c[3:]
        if pref in TIPOS_ENCF_ELECTRONICO and seq.isdigit() and int(seq) > 0:
            desc, cred = TIPOS_ENCF_ELECTRONICO[pref]
            return {
                "valido": True, "modalidad": "e-NCF Electrónico (Serie E - 13 dígitos)",
                "prefijo": pref, "descripcion": desc, "secuencia": seq,
                "credito_fiscal_606": cred, "ncf_limpio": ncf_c
            }
    return {
        "valido": False, "modalidad": "Desconocida / Inválida",
        "prefijo": ncf_c[:3], "descripcion": "Estructura no reconocida por la Norma 06-2018 / Decreto 254-06",
        "secuencia": "", "credito_fiscal_606": False, "ncf_limpio": ncf_c
    }

def render_consulta_ncf(base_dir: str):
    st.subheader("🧾 Consulta y Validación de NCF / NCF Electrónico (e-NCF)")
    tab_ncf_b, tab_encf_e = st.tabs(["📄 NCF Tradicional (Serie B)", "⚡ NCF Electrónico (e-NCF Serie E)"])

    with tab_ncf_b:
        c1, c2 = st.columns(2)
        rnc_b = re.sub(r"\D", "", c1.text_input("RNC / Cédula del Emisor", max_chars=11, key="ncf_rnc_b"))
        ncf_b = c2.text_input("Número de Comprobante Fiscal (11 caracteres, ej. B0100000001)", max_chars=11, key="ncf_val_b").upper().strip()

        if st.button("Validar NCF Serie B", type="primary"):
            res = analizar_ncf_completo(ncf_b)
            info_emisor = consultar_rnc_rapido(base_dir, rnc_b) if rnc_b else None

            if res["valido"] and res["ncf_limpio"].startswith("B"):
                st.success(f"✅ **ESTRUCTURA VÁLIDA:** {res['descripcion']} (`{res['ncf_limpio']}`)")
                if res["credito_fiscal_606"]:
                    st.info("💼 **Apto para Crédito Fiscal** en el Formato 606.")
                else:
                    st.warning("⚠️ **No otorga Crédito Fiscal** en 606 (Comprobante de Consumo / Registro Único).")
            else:
                st.error("❌ **NCF INVÁLIDO:** Debe iniciar con `B01`–`B17` seguido de 8 dígitos (11 caracteres en total).")

            if info_emisor:
                st.write(f"**Emisor en Padrón DGII:** {info_emisor['Razon_Social']} | **Estado:** `{info_emisor['Estado']}`")
            elif rnc_b:
                st.warning("RNC del emisor no encontrado en el padrón local.")

            st.link_button("🌐 Verificar Autorización en Portal Oficial DGII", "https://dgii.gov.do")

    with tab_encf_e:
        c1, c2, c3 = st.columns(3)
        rnc_e = re.sub(r"\D", "", c1.text_input("RNC Emisor (9 u 11 dígitos)", max_chars=11, key="encf_rnc"))
        ncf_e = c2.text_input("e-NCF (13 caracteres, ej. E310000000001)", max_chars=13, key="encf_num").upper().strip()
        cod_seg = c3.text_input("Código de Seguridad (6 caracteres)", max_chars=6, key="encf_cod").strip()

        if st.button("Validar e-NCF Electrónico", type="primary"):
            res = analizar_ncf_completo(ncf_e)
            info_emisor = consultar_rnc_rapido(base_dir, rnc_e) if rnc_e else None

            if res["valido"] and res["ncf_limpio"].startswith("E"):
                st.success(f"✅ **e-NCF VÁLIDO:** {res['descripcion']} (`{res['ncf_limpio']}`)")
                if cod_seg and len(cod_seg) != 6:
                    st.warning("⚠️ El Código de Seguridad del e-CF debe tener exactamente 6 caracteres.")
                elif cod_seg:
                    st.info(f"🔐 **Código de Seguridad registrado:** `{cod_seg}`")
            else:
                st.error("❌ **e-NCF INVÁLIDO:** Debe iniciar con `E31`–`E47` seguido de 10 dígitos (13 caracteres en total).")

            if info_emisor:
                st.write(f"**Emisor Electrónico DGII:** {info_emisor['Razon_Social']} | **Estado:** `{info_emisor['Estado']}`")

            url_dgii_ecf = f"https://dgii.gov.do{urllib.parse.quote(rnc_e)}&ENCF={urllib.parse.quote(ncf_e)}&CodigoSeguridad={urllib.parse.quote(cod_seg)}"
            st.link_button("⚡ Verificar Timbre Digital e-CF en DGII", url_dgii_ecf)
