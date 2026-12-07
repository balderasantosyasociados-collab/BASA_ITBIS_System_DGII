import re
import pandas as pd

BANCOS_RD = [
    "Banreservas", "Banco Popular Dominicano", "Banco BHD",
    "Scotiabank RD", "Banco Santa Cruz", "Banesco RD",
    "Banco López de Haro", "Banco Promerica", "Banco Vimenca",
    "Banco Caribe", "Asociación Popular (APAP)", "Asociación Cibao (ACAP)",
    "Otro Banco / Cooperativa RD"
]

def conciliar_banco_rd(banco_nombre: str, archivo, df_ops: pd.DataFrame) -> pd.DataFrame:
    ext = archivo.name.split(".")[-1].lower()
    if ext == "csv":
        df_b = pd.read_csv(archivo)
    elif ext in ("xlsx", "xls"):
        df_b = pd.read_excel(archivo)
    else:
        try:
            import pymupdf as fitz
            doc = fitz.open(stream=archivo.read(), filetype="pdf")
            filas = list()
            for p in doc:
                for l in p.get_text("text").splitlines():
                    mf = re.search(r"\b(\d{2}[/\-]\d{2}[/\-](?:20)?\d{2})\b", l)
                    mm = re.findall(r"\b(\d{1,3}(?:,\d{3})*\.\d{2})\b", l)
                    if mf and mm:
                        val = float(mm[0].replace(",", ""))
                        filas.append({"Fecha": mf.group(1), "Descripcion": l.upper()[:80], "Debito": val, "Credito": 0.0})
            df_b = pd.DataFrame(filas)
        except Exception:
            df_b = pd.DataFrame()

    if df_b.empty:
        return pd.DataFrame([{"Banco": banco_nombre, "Estatus": "Archivo leído - sin movimientos tabulares"}])

    res = list()
    for _, r in df_b.iterrows():
        m = float(str(r.get("Debito", r.get("Monto", 0))).replace(",", "") or 0)
        desc = str(r.get("Descripcion", r.get("Concepto", "MOVIMIENTO"))).upper()
        match = None
        if not df_ops.empty and m > 0:
            cands = df_ops[abs((df_ops["total_facturado"] + df_ops["itbis_facturado"]) - m) <= 1.5]
            if not cands.empty:
                match = cands.iloc[0]
        res.append({
            "Banco": banco_nombre,
            "Fecha": str(r.get("Fecha", "")),
            "Descripcion": desc,
            "Monto_RD": m,
            "Estatus": "✅ CONCILIADO DGII" if match is not None else "⚠️ PARTIDA EN TRÁNSITO",
            "NCF_Soporte": f"{match['ncf']} ({match['nombre_contraparte']})" if match is not None else "Pendiente soporte"
        })
    return pd.DataFrame(res)
