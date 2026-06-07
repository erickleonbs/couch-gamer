import subprocess
import os

with open("prompt.txt", "w", encoding="utf-8") as f:
    f.write("Dime hola de una forma divertida.")

comando_interno = "gemini -m gemini-3-flash-preview -p \"[Local file: prompt.txt]\""
ruta_git_bash = r"C:\Program Files\Git\bin\bash.exe"

print("Ejecutando:", comando_interno)
resultado = subprocess.run(
    [ruta_git_bash, "-c", comando_interno], 
    capture_output=True, 
    stdin=subprocess.DEVNULL
)
print("Salida:", resultado.stdout.decode('utf-8'))
print("Error:", resultado.stderr.decode('utf-8'))
