import re
import io
import difflib
import pandas as pd

try:
    import fitz
    HAS_PDF = True
except ImportError:
    HAS_PDF = False

BANCOS_RD = [
    "Banreservas", "Banco Popular Dominicano", "Banco BHD",
    "Scotiabank RD", "Banco Santa Cruz", "Banesco RD",
    "Banco López de Haro", "Banco Promerica", "Banco Vimenca",
    "Banco Caribe", "Asociación Popular (APAP)", "Asociación Cibao (ACAP)",
    "Otro Banco / Cooperativa RD"
]

def extraer_movimientos_pdf_banco(archivo_pdf) -> pd.DataFrame:
    if not HAS_PDF:
        return pd.DataFrame()
    doc = fitz.open(stream=archivo_pdf.read(), filetype="pdf")
    filas = []
    for page in doc:
        texto = page.get_text("text")
        for linea in texto.splitlines():
            l = linea.strip()
            m_fecha = re.search(r"\b(\d{2}[/\-]\d{2}[/\-](?:20)?\d{2})\b", l)
            montos = re.findall(r"\b(\d{1,3}(?:,\d{3})*\.\d{2})\b", l)
            if m_fecha and montos:
                fecha = m_fecha.group(1)
                val = float(montos[0].replace(",", ""))
                desc = re.sub(r"\b\d{2}[/\-]\d{2}[/\-](?:20)?\d{2}\b", "", l)
                for m in montos:
                    desc = desc.replace(m, "")
                desc = re.sub(r"\s+", " ", desc).strip().upper()
                es_credito = any(k in desc for k in [
                    "DEPOSITO", "DEP.", "TRANSFERENCIA RECIBIDA", "CR ", "CREDITO",
                    "ABONO", "PAGO CLIENTE", "INTERESES GANADOS"
                ])
                filas.append({
                    "Fecha": fecha,
                    "Descripcion": desc or "MOVIMIENTO BANCARIO PDF",
                    "Debito": 0.0 if es_credito else val,
                    "Credito": val if es_credito else 0.0
                })
    return pd.DataFrame(filas)

def normalizar_columnas_banco(df: pd.DataFrame) -> pd.DataFrame:
    cols_map = {}
    for c in df.columns:
        cu = str(c).upper().strip()
        if "FEC" in cu or "DATE" in cu:
            cols_map[c] = "Fecha"
        elif "DESC" in cu or "CONCEP" in cu or "DETALLE" in cu or "REF" in cu:
            cols_map[c] = "Descripcion"
        elif "DEB" in cu or "CARGO" in cu or "RETIRO" in cu or "SALIDA" in cu:
            cols_map[c] = "Debito"
        elif "CRED" in cu or "ABONO" in cu or "DEPOS" in cu or "ENTRADA" in cu:
            cols_map[c] = "Credito"
        elif "MONTO" in cu or "IMPORTE" in cu or "VALOR" in cu:
            cols_map[c] = "Monto"
    df = df.rename(columns=cols_map)
    if "Monto" in df.columns and "Debito" not in df.columns:
        df["Debito"] = df["Monto"].apply(lambda x: abs(float(x)) if float(x or 0) < 0 else float(x or 0))
        df["Credito"] = 0.0
    for req in ["Fecha", "Descripcion", "Debito", "Credito"]:
        if req not in df.columns:
            df[req] = "" if req in ("Fecha", "Descripcion") else 0.0
    return df[["Fecha", "Descripcion", "Debito", "Credito"]]

def conciliar_banco_rd(banco_nombre: str, archivo, df_ops: pd.DataFrame) -> pd.DataFrame:
    ext = archivo.name.split(".")[-1].lower()
    if ext == "pdf":
        df_b = extraer_movimientos_pdf_banco(archivo)
    elif ext == "csv":
        df_b = normalizar_columnas_banco(pd.read_csv(archivo))
    else:
        df_b = normalizar_columnas_banco(pd.read_excel(archivo))

    if df_b.empty:
        return pd.DataFrame()

    resultados, ops_usadas = [], set()
    for _, row in df_b.iterrows():
        fecha_b = str(row["Fecha"]).strip()
        desc_b = str(row["Descripcion"]).upper().strip()
        debito = float(str(row["Debito"]).replace(",", "") or 0.0)
        credito = float(str(row["Credito"]).replace(",", "") or 0.0)
        if debito == 0.0 and credito == 0.0:
            continue

        tipo_mov = "DÉBITO (Pago/Compra)" if debito > 0 else "CRÉDITO (Ingreso/Depósito)"
        monto_b = debito if debito > 0 else credito
        fmt_esp = "606" if debito > 0 else "607"

        mejor_match, mejor_score = None, 0.0
        candidatos = df_ops[(df_ops["formato"] == fmt_esp) & (~df_ops["id"].isin(ops_usadas))]
        for _, op in candidatos.iterrows():
            total_op = round(float(op["total_facturado"]) + float(op["itbis_facturado"]), 2)
            if abs(monto_b - total_op) <= 1.50:
                sim = difflib.SequenceMatcher(None, desc_b, str(op["nombre_contraparte"]).upper()).ratio()
                if 0.70 + (0.30 * sim) > mejor_score:
                    mejor_score = 0.70 + (0.30 * sim)
                    mejor_match = op

        if mejor_match is not None:
            ops_usadas.add(mejor_match["id"])
            estatus = "✅ CONCILIADO DGII"
            detalle = f"NCF {mejor_match['ncf']} | {mejor_match['nombre_contraparte']} (RNC: {mejor_match['rnc_contraparte']})"
        else:
            estatus = "⚠️ EN TRÁNSITO / SIN NCF"
            detalle = f"Revisar soporte en {fmt_esp} ({banco_nombre})"

        resultados.append({
            "Banco": banco_nombre,
            "Fecha": fecha_b,
            "Tipo": tipo_mov,
            "Descripcion_Estado": desc_b,
            "Monto_RD": monto_b,
            "Estatus": estatus,
            "Cruce_Fiscal_DGII": detalle
        })
    return pd.DataFrame(resultados)
