with open("app_final.py", "r", encoding="utf-8") as f:
    code = f.read()

code = code.replace("def init_db()\n", "def init_db():\n")

with open("app_final.py", "w", encoding="utf-8") as f:
    f.write(code)

import py_compile
py_compile.compile("app_final.py", doraise=True)
py_compile.compile("modulo_ia_autonoma_360.py", doraise=True)
print("Sintaxis reparada y verificada al 100%.")
