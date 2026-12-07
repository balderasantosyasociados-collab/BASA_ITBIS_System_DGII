with open("app_final.py", "r", encoding="utf-8") as f:
    code = f.read()

if "modulo_ia_autonoma_360" not in code:
    code = "from modulo_ia_autonoma_360 import escanear_y_validar_nuevos_py, monitor_continuo_30min\n" + code
    code = code.replace(
        "asegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)",
        "asegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)\nescanear_y_validar_nuevos_py(BASE_DIR)"
    )
    code += "\n    st.divider()\n    monitor_continuo_30min(BASE_DIR, df_all)\n"
    with open("app_final.py", "w", encoding="utf-8") as f:
        f.write(code)

import py_compile
py_compile.compile("app_final.py", doraise=True)
py_compile.compile("modulo_ia_autonoma_360.py", doraise=True)
print("MOTOR AUTONOMO 360 Y MONITOR CONTINUO CADA 30 MINUTOS ACTIVADOS 100/100!")
