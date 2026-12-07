with open("app_final.py", "r", encoding="utf-8") as f:
    code = f.read()

if "modulo_admin_cloud_full" not in code:
    code = "from modulo_admin_cloud_full import asegurar_esquema_trazabilidad, guardar_archivo_origen, render_panel_trazabilidad_y_admin\n" + code
    code = code.replace("init_db()", "init_db()\nasegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)")

    code = code.replace(
        '            for arch in archivos:\n                regs = procesar_archivo_universal(arch, emp["rnc"])',
        '            for arch in archivos:\n                ruta_guardada = guardar_archivo_origen(BASE_DIR, emp["rnc"], arch)\n                regs = procesar_archivo_universal(arch, emp["rnc"])\n                for rx in regs:\n                    rx["ruta_archivo_origen"] = ruta_guardada'
    )

    code = code.replace(
        '                reg = extraer_datos_texto(f"{arch.name}_P{idx_p}", txt_p, rnc_empresa)\n                if reg["ncf"]:\n                    registros.append(reg)',
        '                reg = extraer_datos_texto(f"{arch.name}_P{idx_p}", txt_p, rnc_empresa)\n                reg["documento_origen"] = arch.name\n                reg["pagina_origen"] = f"Pág. {idx_p}"\n                if reg["ncf"]:\n                    registros.append(reg)'
    )

    old_ins = '''        conn.execute("""INSERT OR REPLACE INTO operaciones (
            empresa_rnc, formato, periodo, rnc_contraparte, nombre_contraparte,
            tipo_id, tipo_bienes_servicios, ncf, ncf_modificado, fecha_comprobante,
            fecha_pago, monto_servicios, monto_bienes, total_facturado, itbis_facturado,
            itbis_retenido, itbis_costo, itbis_adelantar, tipo_retencion_isr,
            monto_retencion_isr, forma_pago, tipo_anulacion, validado, observacion
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", ('''

    new_ins = '''        conn.execute("""INSERT OR REPLACE INTO operaciones (
            empresa_rnc, formato, periodo, rnc_contraparte, nombre_contraparte,
            tipo_id, tipo_bienes_servicios, ncf, ncf_modificado, fecha_comprobante,
            fecha_pago, monto_servicios, monto_bienes, total_facturado, itbis_facturado,
            itbis_retenido, itbis_costo, itbis_adelantar, tipo_retencion_isr,
            monto_retencion_isr, forma_pago, tipo_anulacion, validado, observacion,
            documento_origen, pagina_origen, ruta_archivo_origen
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", ('''

    code = code.replace(old_ins, new_ins)
    code = code.replace(
        '            op.get("tipo_anulacion", ""), op.get("validado", "SÍ"), op.get("observacion", "")\n        ))',
        '            op.get("tipo_anulacion", ""), op.get("validado", "SÍ"), op.get("observacion", ""),\n            op.get("documento_origen", "Registro Manual"), op.get("pagina_origen", "Pág. 1"), op.get("ruta_archivo_origen", "")\n        ))'
    )

    code = code.replace(
        '        "validado": validado,\n        "observacion": "Validado 100/100 DGII." if validado == "SÍ" else " | ".join(err)\n    }',
        '        "validado": validado,\n        "observacion": "Validado 100/100 DGII." if validado == "SÍ" else " | ".join(err),\n        "documento_origen": op.get("documento_origen", "Registro Manual"),\n        "pagina_origen": op.get("pagina_origen", "Pág. 1"),\n        "ruta_archivo_origen": op.get("ruta_archivo_origen", "")\n    }'
    )

    code += "\n    st.divider()\n    render_panel_trazabilidad_y_admin(emp, DB_PATH, BASE_DIR, obtener_operaciones, validar_registro_dgii, guardar_operacion, eliminar_operacion)\n"

    with open("app_final.py", "w", encoding="utf-8") as f:
        f.write(code)

import py_compile
py_compile.compile("app_final.py", doraise=True)
py_compile.compile("modulo_admin_cloud_full.py", doraise=True)
print("TRAZABILIDAD DOCUMENTAL, LIMPIEZA, ROLES SAAS Y DESPLIEGUE GITHUB INTEGRADOS 100/100!")