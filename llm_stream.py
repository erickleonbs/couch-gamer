import traceback
import queue
import threading
import time
import re
import shlex
import subprocess
import os
import sys

# Trataremos de cargar la configuración
from config_prompts import GEMINI_CLI_CMD

class LLMStreamer:
    def __init__(self):
        self.current_process = None
        self.ultima_intensidad = 5 # Default

    def generar_stream(self, imagen, prompt_instruccion, historial=[], contexto_agradecimiento=""):
        """
        Punto de entrada DUAL: Elige dinámicamente si usar la API oficial o el CLI
        según la disponibilidad de GEMINI_API_KEY en el environment.
        """
        prompt_final = prompt_instruccion
        hora_actual = time.strftime('%H:%M:%S')
        prompt_final += f"\n\n[INFO DEL SISTEMA: Son las {hora_actual}."

        if historial:
            contexto = " | ".join(historial)
            prompt_final += f" HISTORIAL DE ÚLTIMAS RESPUESTAS: '{contexto}'. REGLA ESTRICTA: NO te repitas.]"
        else:
            prompt_final += "]"

        if contexto_agradecimiento:
            prompt_final += f"\n\n🚨 ¡¡¡URGENTE - ALERTA DE DONACIONES!!! 🚨\n{contexto_agradecimiento}\nREGLA: PRIORIDAD MÁXIMA. DEBES AGRADECER ESTO AHORA MISMO."

        # MAGIA AUTÓNOMA DE EMOCIONES: Forzamos a Gemini a usar tags
        prompt_final += "\n\nCRÍTICO: Inicia OBLIGATORIAMENTE tu texto con el tag [INT: X] donde 'X' es del 1 al 10 qué tan intenso, gritón o loco debe sonar el audio (1=Aburrido/Calmado, 10=Súper Expresivo/Grito). SOLO DI EL TAG UNA VEZ AL INICIO. Ejemplo: '[INT: 9] ¡Correee mi rey!'"

        prompt_final = prompt_final.replace('\n', ' ').replace('\r', ' ')
        prompt_final = prompt_final.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
        prompt_final = re.sub(r'\s+', ' ', prompt_final).strip()

        # Reseteamos intensidad en cada llamada nueva
        self.ultima_intensidad = 5 

        # Variables de control
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        engine = os.getenv("LLM_ENGINE", "api").strip().lower()

        if api_key and engine == "api":
            # Si tiene la Key oficial en el .env, le damos prioridad al Turbo
            yield from self._generar_stream_api(imagen, prompt_final, api_key)
        else:
            # Si no la tiene, caemos de vuelta al CLI de Node.js viejo confiable
            yield from self._generar_stream_cli(imagen, prompt_final)

    def _generar_stream_api(self, imagen_path, prompt_str, api_key):
        import google.generativeai as genai
        import PIL.Image

        print(f"\n🚀 [GEMINI OFICIAL] Solicitando inferencia visual nativa en STREAM PURO...")
        genai.configure(api_key=api_key)

        model = genai.GenerativeModel('gemini-2.5-flash') # También soporta flash-lite
        
        try:
            img = PIL.Image.open(imagen_path)
            
            # Esta línea hace VERDADERO STREAMING chunk a chunk. En milisegundos.
            response = model.generate_content([prompt_str, img], stream=True)
            
            buffer_oracion = ""
            oraciones_entregadas = 0
            for chunk in response:
                texto_chunk = chunk.text
                if not texto_chunk: continue
                
                buffer_oracion += texto_chunk
                
                 # Procesamiento de tags en el buffer consolidado para evitar cortes de chunk
                if "[CLICK:" in buffer_oracion:
                    match = re.search(r'\[CLICK:\s*(.+?)\]', buffer_oracion, re.IGNORECASE)
                    if match:
                        comando_ia = match.group(1).strip()
                        print(f"🚀 [AUTOPILOT TRIGGER API]: Acción: '{comando_ia}'")
                        buffer_oracion = re.sub(r'\[CLICK:\s*(.+?)\]', '', buffer_oracion, flags=re.IGNORECASE)
                        
                if "[INT:" in buffer_oracion:
                    match_int = re.search(r'\[INT:\s*(\d+).*?\]', buffer_oracion, re.IGNORECASE)
                    if match_int:
                        try:
                            self.ultima_intensidad = int(match_int.group(1))
                            print(f"🌡️ [Gemini Emotion AI]: Emoción ajustada a {self.ultima_intensidad}/10")
                        except: pass
                        buffer_oracion = re.sub(r'\[INT:\s*.*?\]', '', buffer_oracion, flags=re.IGNORECASE)

                # Procesar oraciones completas dividiendo en signos de puntuación seguidos de espacio
                match_corte = re.search(r'([.?!]+\s|\n+)', buffer_oracion)
                while match_corte:
                    corte_idx = match_corte.end()
                    oracion_completa = buffer_oracion[:corte_idx].strip()
                    if len(oracion_completa) > 2:
                        yield oracion_completa
                        oraciones_entregadas += 1
                        if oraciones_entregadas >= 2: break
                    buffer_oracion = buffer_oracion[corte_idx:]
                    match_corte = re.search(r'([.?!]+\s|\n+)', buffer_oracion)
                
                if oraciones_entregadas >= 2: break
            
            if buffer_oracion.strip() and oraciones_entregadas < 2:
                yield buffer_oracion.strip()

        except Exception as e:
            print(f"❌ [GEMINI API Error] {e}")

    def _generar_stream_cli(self, imagen, prompt_final):
        prompt_param = f"{prompt_final} [Local file: {imagen}]"
        prompt_escaped = shlex.quote(prompt_param)
        
        comando_interno = f"{GEMINI_CLI_CMD} -m gemini-2.5-flash-lite -p {prompt_escaped}"
        
        if sys.platform == "win32":
            ruta_git_bash = r"C:\Program Files\Git\bin\bash.exe"
            if os.path.exists(ruta_git_bash):
                comando = [ruta_git_bash, "-c", comando_interno]
            else:
                comando = ["bash", "-c", comando_interno]
        else:
            comando = ["bash", "-c", comando_interno]

        print(f"\n🚀 [GEMINI CLI] Solicitando inferencia por Consola...")
        try:
            self.current_process = subprocess.Popen(
                comando,
                stdout=subprocess.PIPE,
                stderr=None,
                text=True,
                encoding='utf-8', 
                bufsize=1, 
                universal_newlines=True
            )

            buffer_oracion = ""
            oraciones_entregadas = 0
            for line in self.current_process.stdout:
                line = line.strip()
                if not line: continue
                
                buffer_oracion += line + " "
                
                if "[CLICK:" in buffer_oracion:
                    match = re.search(r'\[CLICK:\s*(.+?)\]', buffer_oracion, re.IGNORECASE)
                    if match:
                        comando_ia = match.group(1).strip()
                        print(f"🚀 [AUTOPILOT TRIGGER CLI]: Acción: '{comando_ia}'")
                        buffer_oracion = re.sub(r'\[CLICK:\s*(.+?)\]', '', buffer_oracion, flags=re.IGNORECASE)
                        
                if "[INT:" in buffer_oracion:
                    match_int = re.search(r'\[INT:\s*(\d+).*?\]', buffer_oracion, re.IGNORECASE)
                    if match_int:
                        try:
                            self.ultima_intensidad = int(match_int.group(1))
                            print(f"🌡️ [Gemini Emotion AI]: Emoción ajustada a {self.ultima_intensidad}/10")
                        except: pass
                        buffer_oracion = re.sub(r'\[INT:\s*.*?\]', '', buffer_oracion, flags=re.IGNORECASE)
                
                # Procesar oraciones completas dividiendo en signos de puntuación seguidos de espacio
                match_corte = re.search(r'([.?!]+\s|\n+)', buffer_oracion)
                while match_corte:
                    corte_idx = match_corte.end()
                    oracion_completa = buffer_oracion[:corte_idx].strip()
                    if len(oracion_completa) > 2:
                        yield oracion_completa
                        oraciones_entregadas += 1
                        if oraciones_entregadas >= 2: 
                            self.current_process.terminate()
                            break
                    buffer_oracion = buffer_oracion[corte_idx:]
                    match_corte = re.search(r'([.?!]+\s|\n+)', buffer_oracion)
                
                if oraciones_entregadas >= 2: break
                    
            if buffer_oracion.strip() and oraciones_entregadas < 2:
                yield buffer_oracion.strip()

            self.current_process.terminate()
            self.current_process.wait()
            
        except Exception as e:
            print(f"[GEMINI Stream Error CLI] {e}")
        finally:
            self.current_process = None

    def kill_stream(self):
        """Mata el proceso de Gemini CLI si el usuario interrumpe a Lilfy"""
        if self.current_process:
            print(">> [SISTEMA] Interrumpiendo generación de Gemini CLI...")
            try:
                self.current_process.kill()
            except:
                pass
            self.current_process = None
