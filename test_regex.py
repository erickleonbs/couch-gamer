import re
import sys
sys.stdout.reconfigure(encoding='utf-8')
texto = 'Hola 😅 mundo 🔥! ¿Qué tal? “Bien” 😊👍🏻'
texto_limpio = re.sub(r'[^\x00-\xFF\u201C\u201D\u2018\u2019]', '', texto)
print("Original:", texto)
print("Limpio:", texto_limpio)
