with open("app_final.py", "r", encoding="utf-8") as f:
    code = f.read()

if "modulo_autovigilancia_ia" not in code:
    code = "from modulo_autovigilancia_ia import demonio_autovigilancia_3seg, auditar_escudo_y_sintaxis\n" + code
    code = code.replace(
        "escanear_y_validar_nuevos_py(BASE_DIR)",
        "auditar_escudo_y_sintaxis(BASE_DIR)\nescanear_y_validar_nuevos_py(BASE_DIR)"
    )
    code += "\n    st.divider()\n    demonio_autovigilancia_3seg(BASE_DIR)\n"
    with open("app_final.py", "w", encoding="utf-8") as f:
        f.write(code)

import py_compile
py_compile.compile("app_final.py", doraise=True)
py_compile.compile("modulo_autovigilancia_ia.py", doraise=True)
print("AUTOVIGILANCIA DE 3 SEGUNDOS Y ESCUDO ANTIVIRUS ACTIVADOS AL 100%!")
