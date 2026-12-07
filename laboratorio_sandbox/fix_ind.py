with open("app_final.py", "r", encoding="utf-8") as f:
    code = f.read()

bad_block = """def init_db():
asegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)
auditar_escudo_y_sintaxis(BASE_DIR)
escanear_y_validar_nuevos_py(BASE_DIR)
    conn = get_conn()"""

good_block = """def init_db():
    conn = get_conn()"""

if bad_block in code:
    code = code.replace(bad_block, good_block)

code = code.replace(
    "\ninit_db()",
    "\ninit_db()\nasegurar_esquema_trazabilidad(DB_PATH, BASE_DIR)\nauditar_escudo_y_sintaxis(BASE_DIR)\nescanear_y_validar_nuevos_py(BASE_DIR)"
)

with open("app_final.py", "w", encoding="utf-8") as f:
    f.write(code)

import py_compile
py_compile.compile("app_final.py", doraise=True)
py_compile.compile("modulo_autovigilancia_ia.py", doraise=True)
print("INDENTAJE REPARADO Y SISTEMA COMPILADO AL 100%!")
