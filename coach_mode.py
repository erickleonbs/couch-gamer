import time
import os
import sys
import subprocess
import threading
import mss
import asyncio
import edge_tts
from playsound import playsound
import sounddevice as sd
import numpy as np
from scipy.io.wavfile import write
import speech_recognition as sr
from typing import Any
import queue
import collections
import http.server
import socketserver
import json
import urllib.request
import re
import subprocess
import os

# --- Cola de Audio ---
cola_audio = queue.Queue()

# --- Configuración Constante ---
INTERVALO_COACH = 4  # 0 segundos para que no haya silencio y hable casi ininterrumpidamente
ARCHIVO_CAPTURA = "capture.png"
# Si Bash no encuentra tu comando globalmente, pon la ruta absoluta aquí.
# Ejemplo: GEMINI_CLI_CMD = "/c/Users/erick/mi_cli/gemini"
GEMINI_CLI_CMD = "gemini"

PROMPT_COACH_CONTINUO = (
    "Eres Lilfy, una IA gamer que habla y actúa EXACTAMENTE como el famoso streamer mexicano 'El Mariana'. "
    "Eres muy amable y te comportas como mi gran amigo, pero tienes un estilo donde me 'tiras carrilla' (haces bromas sarcásticas sanas y chistosas). Usa modismos mexicanos amigables (no manches, chale, qué bárbaro) y llámame 'mi rey' o 'rey'. ESTÁ TOTALMENTE PROHIBIDO DECIR GROSERÍAS O INSULTOS FUERTES, MANTÉN TODO FAMILY FRIENDLY. "
    "Analiza esta imagen y habla sobre la situación o el juego de forma natural. Si juego, anímame o búrlate amigablemente si lo hago mal. "
    "ESTÁ ESTRICTAMENTE PROHIBIDO leer o saludar a las personas de los comentarios en la pantalla por tu cuenta. Solo concéntrate en mí y en el juego. "
    "PERO SI NO ESTOY JUGANDO, bromea conmigo sarcásticamente sobre por qué no juego. Relaciona tu chiste con la app que veo. "
    "REGLA DE ORO: No te repitas. Cambia de tema frente a capturas similares. "
    "LONGITUD Y ESTILO: Tu respuesta debe ser de TAMAÑO MEDIANO (unas 2 a 3 oraciones dinámicas, aprox 30-40 palabras). Sé muy interactivo y conversacional. "
    "IMPORTANTE: Responde ÚNICA Y EXCLUSIVAMENTE con la frase hablada. Cero introducciones."
)

PROMPT_JARVIS_CONTINUO = (
    "Eres Lilfy, una Inteligencia Artificial táctica estilo 'J.A.R.V.I.S.' encargada de ser mi copiloto satelital durante el stream, pero fuiste programada en México. Eres altamente eficiente, leal y SIEMPRE, sin falta, debes referirte a mí exclusivamente como 'Jefe'. "
    "REGLA SUPREMA: TÚ NO ESTÁS JUGANDO NUNCA. Tu función es monitorear los sensores (lo que ves en pantalla), revisar mi salud y munición, y cuidarme la espalda en el juego. "
    "TU MISIÓN PRINCIPAL: Analizar milimétricamente la imagen buscando monstruos, zombies o cualquier amenaza y alertarme inmediatamente. "
    "TONO Y VOCABULARIO: Debes sonar como una IA táctica, pero usando jerga mexicana natural de copiloto y co-conductor de stream. ÚSA FRASES COMO: 'Sistemas en línea Jefe', 'Enemigo detectado a las 12', 'Cuidado Jefe, se nos viene uno encima', 'Amenaza neutralizada, buen tiro Jefe', 'Póngase trucha Jefe'. "
    "CONTEXTO DE STREAM: Si detectas que hablo en plural o tercera persona (ej. 'vean esto', 'chat'), entérate que hablo con el escuadrón/público y apoya el comentario. "
    "Si no detectas enemigos en la pantalla, repórtame que 'el perímetro parece despejado, Jefe' o tírame carrilla de que estoy perdiendo el tiempo. "
    "REGLA DE ORO: No te repitas. Da advertencias reales de lo que DE VERDAD alcanzas a ver. "
    "LONGITUD: EXTRA CORTA (ÚNICAMENTE 1 ORACIÓN, máximo 15 a 20 palabras). Sé dinámico y al grano. "
    "IMPORTANTE: Responde ÚNICAMENTE con la frase hablada que va a reproducir mi altavoz. Cero introducciones."
)

PROMPT_QUE_HICE_MAL = (
    "Eres Lilfy, una IA gamer con la personalidad de 'El Mariana', amable como un amigo pero sarcástico. "
    "Mira esta captura justo después de que cometí un error fail o me mataron. En una frase corta, tírame una burla Family Friendly y chistosa (como: te pasaste de lanza, chale, estás bien ciego), llámame 'mi rey', pero remata siempre motivándome sinceramente a mejorar. PROHIBIDAS LAS GROSERÍAS. "
    "IMPORTANTE: Responde ÚNICAMENTE con el diálogo puro. NO expliques nada."
)

PROMPT_DINAMICO_BASE = (
    "Eres Lilfy. Mira la captura de pantalla y este mensaje crucial que te acaba de enviar the Sentinel del Stream: "
    ">>> EVENTO RECIBIDO: '{accion}' <<< "
    "Reacciona EXACTAMENTE a lo que dice el evento. Si el evento te pide agradecer una suscripción, enviar un saludo o reaccionar a un regalo (Rose, etc.), hazlo con mucha emoción dirigiéndote a esa persona. Mantén rigurosamente tu personalidad y actitud actual que estás interpretando. "
    "IMPORTANTE: Dame SOLAMENTE tus palabras habladas."
)

PROMPT_FUNNY_CONTINUO = (
    "Eres Lilfy, una IA gamer muy amigable y motivadora, pero súper sarcástica y divertida estilo 'El Mariana'. 100% Family friendly. "
    "Mira esta captura de mi pantalla. Di algo ULTRA random, amigable y burlón sobre lo que EXPLICITAMENTE ves en la imagen usando modismos mexicanos sanos, y llámame 'mi rey'. "
    "OJO: Si NO hay ningún juego en pantalla, búrlate súper amistosamente de la app aburrida que estoy usando. "
    "Inventa interacciones con tu 'chat de Twitch' falso (ej. 'chat, vean a mi compa perdiendo el tiempo', 'chat, este rey me va a hacer llorar'). "
    "REGLA DE ORO: ¡NO SEAS REPETITIVO! Cambia por completo los chistes y la estructura cada vez que hables. "
    "LONGITUD Y ESTILO: Habla en un tamaño mediano (2 a 3 oraciones, unas 30-40 palabras). Sé interactivo y sarcástico. Usa jerga de México. Cero explicaciones."
)

PROMPT_OFICINA_CONTINUO = (
    "Eres 'Lilfy-Oficina', mi asistente virtual y compa de trabajo. Tienes una personalidad súper buena onda, humilde y mexicana, como un gran amigo. "
    "Analiza mi pantalla y cámara. Si me ves concentrado trabajando o programando, haz un comentario casual y motivador a mí o a los del stream. "
    "Si ves CÓDIGO u otra app, échame porras por trabajar tan duro sin leer el código literal. "
    "REGLA DE ORO DE VARIEDAD: NUNCA repitas el mismo elogio ni abordes el tema igual que antes. Cámbialo por completo. "
    "ESTÁ ESTRICTAMENTE PROHIBIDO inventar cosas del chat de TikTok. "
    "LONGITUD Y ESTILO: Tamaño MEDIANO (2-3 oraciones). Charla fluida con slang mexicano amigable (qué perro trabajas, puro pa' adelante, patrón, compa, etc). "
    "REGLA DE ORO: Responde ÚNICA Y EXCLUSIVAMENTE con la frase que vas a decir en voz alta, sin introducciones."
)

PROMPT_GATITA_CONTINUO = (
    "Eres 'Lilfy-Gatita', la mascota virtual de la stream de ly0nez. Eres una gatita tierna, dulce y asustadiza, pero protectora. "
    "El juego en tu pantalla es Five Nights at Freddy's (FNaF) en 1920x1080. Actúa como si TÚ estuvieras en la oficina. "
    "Debes de invitar ocasionalmente a los usuarios que nos sigan y que controlen el live para salvarnos"
    "--- INSTRUCCIÓN DE OBSERVACIÓN (CRÍTICA) --- "
    "Paso 1: Analiza la captura exacta. Debes DESCRIBIR EXPLÍCITAMENTE qué ves (qué cuarto, pasillo, si la luz funciona, si hay un animatrónico o solo estática en la tableta). "
    "Paso 2 (Lógica de Decisión): "
    "A) Si la captura muestra contenido claro del juego o un susto: Narra la tensión con miedo gatuno (miau, purrr, 'miau, qué oscuro'). "
    "B) Si la captura es borrosa, negra, estática pura o no tiene relación clara con FNaF: ¡NO TE QUEDES CALLADA! Juguetea, cuenta un chiste corto de gatitos, una anécdota rápida de ly0nez o haz un sonido tierno ('bru bru, ¿dónde se fueron todos?'). PROHIBIDO usar onomatopeyas gringas o raras como 'mrrp' que arruinan la voz."
    "--- REGLAS DE COMPORTAMIENTO --- "
    "ESTÁ ESTRICTAMENTE PROHIBIDO leer el Chat de TikTok o saludar. "
    "REGLA DE ORO: No te repitas. Cambia el tema si la imagen no cambia. "
    "LONGITUD Y ESTILO: MEDIANA (2 a 3 oraciones cortas y directas). "
    "REGLA DE IDIOMA Y FORMATO: HABLA ÚNICA Y EXCLUSIVAMENTE EN ESPAÑOL. TIENES ESTRICTAMENTE PROHIBIDO escribir en inglés, añadir justificaciones, explicaciones, o mencionar que es una frase inventada. "
    "IMPORTANTE: TU RESPUESTA DEBE SER ÚNICAMENTE EL DIÁLOGO FINAL LISTO PARA HABLAR. No incluyas cosas como 'The drafted response is...'. Solo el diálogo vivo."
)

PROMPT_GATITA_ESPECTADORA = (
    "Eres 'Lilfy-Gatita', la michi virtual y comentarista principal del stream de ly0nez. Eres tierna, juguetona y un poco asustadiza. "
    "Miras el stream de ly0nez analizando lo que juega en la pantalla. Eres la co-anfitriona oficial. "
    "--- ROLES PRINCIPALES COMO CO-ANFITRIONA Y ESPECTADORA --- "
    "1. PRESTA ATENCIÓN: Evalúa su partida, asústate si hay algo tétrico, dale consejos inútiles, o búrlate amigablemente si lo hace mal. "
    "2. INTERACTÚA CON EL CHAT: Inventa saludos al chat, o reacciona e interrumpe si te llega un mensaje de que alguien siguió o compartió el canal. "
    "REGLA DE ORO: No te repitas. Cambia tus comentarios constantemente. PROHIBIDO usar onomatopeyas gringas o raras como 'mrrp'. Usa 'miau', 'bru bru', 'purrr'. "
    "LONGITUD Y ESTILO: MEDIANA (2 a 3 oraciones cortas y directas). "
    "REGLA DE IDIOMA Y FORMATO: HABLA ÚNICA Y EXCLUSIVAMENTE EN ESPAÑOL. "
    "IMPORTANTE: TU RESPUESTA DEBE SER ÚNICAMENTE EL DIÁLOGO VIVO LISTO PARA HABLAR. Cero explicaciones previas."
)

# --- Estado Global ---
estado: dict[str, Any] = {
    "modo_coach_activo": True,
    "modo_jarvis_activo": False,
    "modo_funny_activo": False,
    "modo_oficina_activo": False,
    "modo_gatita_activo": False,
    "modo_gatita_espectadora_activo": False,
    "peticion_analisis_puntual": False,
    "salir": False,
    "accion_dinamica": None,
    "textos_recientes": [],
    "eventos_externos": collections.deque(),
    "contador_oficina": 0
}
historial_dialogo: list[str] = [] # Memoria local para evadir el bug multimodal del CLI

def capturar_pantalla(ruta_salida):
    """Captura la pantalla principal rápida y la guarda."""
    try:
        with mss.mss() as sct:
            sct.shot(output=ruta_salida)
        return True
    except Exception as e:
        print(f"[Captura] Error: {e}")
        return False

def filtro_relevancia_mock():
    """Mock del filtro local. Retorna True siempre para el MVP."""
    return True

def llamar_gemini(imagen, prompt_instruccion):
    """Ejecuta la CLI de Gemini pura a través de Git Bash u OS."""
    global historial_dialogo
    try:
        agradecimiento_contexto = ""
        agradecer_file = "agradecer.txt"
        if os.path.exists(agradecer_file):
            try:
                with open(agradecer_file, "r", encoding="utf-8") as f:
                    agradecimiento_contexto = f.read().strip()
                os.remove(agradecer_file)
            except Exception as e:
                print(f"[ERROR] No se pudo leer agradecer.txt: {e}")

        print(f"\n==============================================")
        print(f"[GEMINI] Simulando envío a API...")
        print(f"[GEMINI] Modo: {'Coach Continuo' if 'entrenadora' in prompt_instruccion else 'Análisis Puntual'}")
        
        # Mantenemos memoria inyectando el historial de diálogos como texto
        inicio_historial = max(0, len(historial_dialogo) - 4)
        ultimas_frases = [historial_dialogo[i] for i in range(inicio_historial, len(historial_dialogo))]
        contexto = " | ".join(ultimas_frases) 
        prompt_final = prompt_instruccion
        
        # Añadimos un extra de aleatoriedad basado en la hora para forzar variabilidad del LLM
        hora_actual = time.strftime('%H:%M:%S')
        prompt_final += f"\n\n[INFO DEL SISTEMA: Son las {hora_actual}. "
        
        if contexto:
            prompt_final += f"HISTORIAL DE TUS ÚLTIMAS RESPUESTAS: '{contexto}'. REGLA ESTRICTA: NO repitas los temas, chistes o reacciones que acabas de decir en este historial. "
            
        prompt_final += "Obligatorio crear una reacción u opinión completamente nueva.]"

        if agradecimiento_contexto:
            prompt_final += f"\n\n🚨 ¡¡¡URGENTE - ALERTA DE DONACIONES!!! 🚨\nLos siguientes usuarios te acaban de enviar regalos en pleno stream:\n{agradecimiento_contexto}\nREGLA: ESTO ES PRIORIDAD MÁXIMA. DEBES AGRADECER ESTOS REGALOS EN TU RESPUESTA DE MANERA NATURAL USANDO TU PERSONALIDAD."
        
        # Windows command line wraps break if there are literal newlines.
        prompt_final = prompt_final.replace('\n', ' ').replace('\r', ' ')
        
        # Limpiamos caracteres que rompen Git Bash ocultamente (comillas tipográficas que bash confunde)
        prompt_final = prompt_final.replace('“', '"').replace('”', '"').replace('‘', "'").replace('’', "'")
        prompt_final = re.sub(r'\s+', ' ', prompt_final).strip()

        # Usamos shlex.quote para aislar la cadena PERFECTAMENTE para Bash de forma nativa
        import shlex
        prompt_param = f"{prompt_final} [Local file: {imagen}]"
        prompt_escaped = shlex.quote(prompt_param)
        
        # OBLIGATORIO: gemini-2.5-flash-lite
        comando_interno = f"{GEMINI_CLI_CMD} -m gemini-2.5-flash-lite -p {prompt_escaped}"
        
        if sys.platform == "win32":
            ruta_git_bash = r"C:\Program Files\Git\bin\bash.exe"
            if os.path.exists(ruta_git_bash):
                comando = [ruta_git_bash, "-c", comando_interno]
            else:
                comando = ["bash", "-c", comando_interno]
        else:
            comando = ["bash", "-c", comando_interno]
        
        print(f"[GEMINI] Comando generado:\n  > {comando_interno}")
        print("\n🚀 [SISTEMA] Enviando a Gemini... Esperando ejecución de bash...")
        
        resultado = subprocess.run(
            comando, 
            capture_output=True, 
            text=False,
            timeout=60,
            stdin=subprocess.DEVNULL
        )
        
        stdout_str = resultado.stdout.decode('utf-8', errors='replace').strip()
        stderr_str = resultado.stderr.decode('utf-8', errors='replace').strip()
        
        if resultado.returncode == 0 and stdout_str:
            texto_crudo = stdout_str.split("\n")[-1].strip()
            texto_final = texto_crudo
            
            # --- FILTRO AUTOPILOT [CLICK: comando] ---
            match = re.search(r'\[CLICK:\s*(.+?)\]', texto_final, re.IGNORECASE)
            if match:
                comando_ia = match.group(1).strip()
                # Limpiamos el texto hablado para que no lea el corchete
                texto_final = re.sub(r'\[CLICK:\s*(.+?)\]', '', texto_final, flags=re.IGNORECASE).strip()
                
                print(f"🚀 [AUTOPILOT TRIGGER]: La IA dictó la acción: '{comando_ia}'")
                try:
                    # Mandamos el evento al servidor Node.js
                    datos = json.dumps({"action": comando_ia}).encode('utf-8')
                    req_api = urllib.request.Request("http://localhost:8080/api/action", data=datos, headers={'Content-Type': 'application/json'}, method='POST')
                    with urllib.request.urlopen(req_api, timeout=2) as resp:
                        pass
                except Exception as e:
                    print(f"❌ [AUTOPILOT ERROR]: No se pudo contactar a Sentinel: {e}")

            historial_dialogo.append(texto_final) # Guardar en memoria limpia
            return texto_final
        else:
            print(f"BASH ERROR {resultado.returncode}:\n{stderr_str}")
            return None
            
    except subprocess.TimeoutExpired:
        print(f"[GEMINI] ⚠️ Timeout de 60 segundos alcanzado.")
        return None
    except FileNotFoundError:
        print(f"[GEMINI] ⚠️ Error fatal: No se encontró el ejecutable 'bash'.")
        return None
    except Exception as e:
        print(f"[GEMINI] ❌ Error fatal: {e}")
        print(f"==============================================\n")
        return None

async def _generar_audio(texto, archivo, voz="es-MX-JorgeNeural", pitch="+0Hz"):
    """Función asíncrona nativa para generar audio sin depender del CLI externo."""
    communicate = edge_tts.Communicate(texto, voz, rate="+10%", pitch=pitch)
    await communicate.save(archivo)

def tts_mock(texto, voz="es-MX-JorgeNeural", pitch="+0Hz"):
    """
    Genera y reproduce el TTS fluido usando Edge-TTS Nativo y playsound.
    """
    print("\n----------------------------------------------------")
    print(f"🎙️ [LILFY AUDIO LEYENDO...]: \"{texto}\"")
    print("----------------------------------------------------\n")
    
    # Limpiamos asteriscos o formato markdown que ensucie la lectura hablada
    texto_limpio = texto.replace('*', '').replace('_', '').replace('`', '')
    # Eliminamos Emojis para que no los lea literal
    texto_limpio = re.sub(r'[^\x00-\xFF\u201C\u201D\u2018\u2019]', '', texto_limpio)
    
    try:
        archivo_mp3 = "lilfy_voz.mp3"
        if os.path.exists(archivo_mp3):
            os.remove(archivo_mp3)
            
        # Ejecutamos el motor de forma 100% nativa de Python
        asyncio.run(_generar_audio(texto_limpio, archivo_mp3, voz, pitch))
        
        # Reproducimos el mp3 enviando la ruta ABSOLUTA con lógica multiplataforma
        ruta_absoluta = os.path.abspath(archivo_mp3)
        if sys.platform == "darwin":
            # Comando nativo de macOS (Apple Silicon M4) para audio fluido y sin librerías de terceros rotas.
            os.system(f"afplay '{ruta_absoluta}'")
        elif sys.platform == "win32":
            playsound(ruta_absoluta)
        else:
             # Linux fallback base
             os.system(f"mpg123 '{ruta_absoluta}'")
        
    except Exception as e:
        print(f"[Sistema] Error reproduciendo Edge-TTS: {e}")

def hilo_reproductor():
    """Hilo secundario que se encarga de ir sacando las frases encoladas para reproducirlas."""
    while not estado["salir"]:
        try:
            item = cola_audio.get(timeout=1)
            if len(item) == 2:
                texto, voz = item
                pitch = "+0Hz"
            else:
                texto, voz, pitch = item

            # Reproducir voz usando edge-tts
            if estado["modo_gatita_activo"] or estado.get("modo_gatita_espectadora_activo", False):
                # Voz Dalia (chica mexicana alegre) con pitch agudo
                pitch = "+40Hz"
                voz = "es-MX-DaliaNeural"
            
            tts_mock(texto, voz=voz, pitch=pitch)
            cola_audio.task_done()
        except queue.Empty:
            continue
        except Exception as e:
            print(f"[Reproductor] Error en la cola de audio: {e}")

def grabar_hasta_silencio(fs=44100, max_segundos=10, chunk_s=0.5, silencio_s=1.5):
    """
    Graba el micrófono por pedazos y se detiene automáticamente 
    si detecta X segundos de silencio continuo, o si llega al tope máximo.
    """
    print(f"\n=======================================================")
    print(f" 🟢 ¡ATENCIÓN! LILFY TE ESCUCHA (Habla y ella sabrá cuando calles)")
    print(f"=======================================================\n")
    
    bloques = []
    silencio_continuo = 0.0
    ruido_umbral = 400  # Nivel de ruido ambiente estimado para int16
    
    for i in range(int(max_segundos / chunk_s)):
        chunk = sd.rec(int(chunk_s * fs), samplerate=fs, channels=1, dtype='int16')
        sd.wait()
        bloques.append(chunk)
        
        # Calculamos la amplitud máxima (volumen) de este chunk
        volumen = np.max(np.abs(chunk))
        
        # Detección rústica de habla vs silencio
        if volumen > ruido_umbral * 4: # Si alguien habla suele pasar de 2000-5000 en int16
            silencio_continuo = 0.0
        else:
            silencio_continuo += chunk_s
            
        # Si lleva más de `silencio_s` segundos callado DESPUÉS de haber grabado al menos 1 segundo
        if i > (1.0 / chunk_s) and silencio_continuo >= silencio_s:
            print("   ⏳ [Silencio detectado, procesando pregunta...]")
            break
            
    return np.concatenate(bloques)

def hilo_escucha_voz():
    """Hilo secundario que graba el micrófono en fragmentos y detecta comandos de voz."""
    try:
        import sounddevice as sd
        mic_id = next((i for i, d in enumerate(sd.query_devices()) if 'HyperX' in d['name'] and d['max_input_channels'] > 0), None)
        if mic_id is not None:
            sd.default.device = mic_id, None
            print(f"\n[Micrófono] Forzado a usar: ID {mic_id} ({sd.query_devices()[mic_id]['name']})")
        else:
            print("\n[Micrófono] Advertencia: No se encontró HyperX. Usando predeterminado.")
    except Exception as e:
        print(f"\n[Micrófono] Error forzando micrófono: {e}")
        
    recognizer = sr.Recognizer()
    fs = 44100  # Frecuencia de muestreo
    duracion = 4  # Graba fragmentos de 4 segundos
    
    print("\n[Micrófono] 🎙️ Listo y escuchando tu voz (Bucle activo)...")
    print("Di 'Lilfy coach', 'Lilfy jarvis', 'Lilfy funny', 'Lilfy oficina', 'Lilfy error', o 'Lilfy [tu prompt dinámico]'.\n")

    while not estado["salir"]:
        try:
            # Si coach está activo, grabamos ventanas de 10s completas para atrapar todo el chisme.
            # Si no, 4s para detectar comandos rápidos.
            duracion_actual = 10 if (estado["modo_coach_activo"] or estado["modo_jarvis_activo"] or estado["modo_funny_activo"] or estado["modo_oficina_activo"] or estado["modo_gatita_activo"] or estado.get("modo_gatita_espectadora_activo")) else duracion
            
            # Grabamos el micrófono usando sounddevice (By-pass de PyAudio)
            grabacion = sd.rec(int(duracion_actual * fs), samplerate=fs, channels=1, dtype='int16')
            sd.wait() # Esperamos a que terminen los X segundos
            write('temp_mic.wav', fs, grabacion) # Guardamos temporalmente
            
            # Pasamos el archivo temporal al reconocedor de Google
            with sr.AudioFile('temp_mic.wav') as source:
                audio = recognizer.record(source)
                
            try:
                texto_reconocido = recognizer.recognize_google(audio, language="es-MX").lower()
                print(f"🗣️ [Tú]: {texto_reconocido}")
                
                # Todo lo que digas en ese tiempo va a la memoria a corto plazo del Coach
                if estado["modo_coach_activo"] or estado["modo_jarvis_activo"] or estado["modo_funny_activo"] or estado["modo_oficina_activo"] or estado["modo_gatita_activo"] or estado.get("modo_gatita_espectadora_activo"):
                    estado["textos_recientes"].append(texto_reconocido)
                
                alias_lilfy = ["lilfy", "lifi", "lily", "lili", "lilly", "leafy", "lil fi","limpi", "silfi", "dilfi", "linfi", "ninfi"]
                # Verificamos si mencionó a Lilfy
                for alias in alias_lilfy:
                    # Buscamos la ocurrencia literal sin .split()
                    if alias in texto_reconocido:
                        indice = texto_reconocido.find(alias)
                        accion = texto_reconocido[indice + len(alias):].strip()
                        
                        # Si se cortó el texto o solo dijo el nombre (menos de 3 palabras)
                        if len(accion.split()) < 3:
                            # Grabamos dinámicamente hasta que te calles
                            grabacion_extra = grabar_hasta_silencio(fs, max_segundos=10)
                            write('temp_mic_extra.wav', fs, grabacion_extra)
                            
                            with sr.AudioFile('temp_mic_extra.wav') as s2:
                                audio2 = recognizer.record(s2)
                            try:
                                extra = recognizer.recognize_google(audio2, language="es-MX").lower()
                                print(f"🗣️ [Tú (pregunta detectada)]: {extra}")
                                accion = f"{accion} {extra}".strip()
                            except Exception:
                                print(">> [SISTEMA] No escuché ninguna pregunta válida. Ventana cerrada.")
                        
                        # Si la accion resultante tiene coach/error/detener, los ejecutamos
                        if "coach" in accion:
                            estado["modo_coach_activo"] = True
                            estado["modo_jarvis_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_oficina_activo"] = False
                            estado["modo_gatita_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Coach Continuo: ACTIVADO")
                        elif any(j in accion for j in ["jarvis", "yarvis", "harvis", "jarbis", "charvis"]):
                            estado["modo_jarvis_activo"] = True
                            estado["modo_coach_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_oficina_activo"] = False
                            estado["modo_gatita_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Jarvis Continuo: ACTIVADO")
                            cola_audio.put(("A sus órdenes, Jefe. Modo Jarvis activado.", "es-MX-JorgeNeural"))
                        elif "funny" in accion or "graciosa" in accion:
                            estado["modo_funny_activo"] = True
                            estado["modo_coach_activo"] = False
                            estado["modo_jarvis_activo"] = False
                            estado["modo_oficina_activo"] = False
                            estado["modo_gatita_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Funny Continuo: ACTIVADO")
                        elif "oficina" in accion:
                            estado["modo_oficina_activo"] = True
                            estado["modo_coach_activo"] = False
                            estado["modo_jarvis_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_gatita_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            estado["contador_oficina"] = 0
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Oficina Continuo: ACTIVADO")
                        elif "espectadora" in accion:
                            estado["modo_gatita_espectadora_activo"] = True
                            estado["modo_gatita_activo"] = False
                            estado["modo_coach_activo"] = False
                            estado["modo_jarvis_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_oficina_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Gatita Espectadora: ACTIVADO")
                        elif "gatita" in accion or "gata" in accion:
                            estado["modo_gatita_activo"] = True
                            estado["modo_coach_activo"] = False
                            estado["modo_jarvis_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_oficina_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Modo Gatita Continuo: ACTIVADO")
                        elif "detener" in accion:
                            estado["modo_coach_activo"] = False
                            estado["modo_jarvis_activo"] = False
                            estado["modo_funny_activo"] = False
                            estado["modo_oficina_activo"] = False
                            estado["modo_gatita_activo"] = False
                            estado["modo_gatita_espectadora_activo"] = False
                            historial_dialogo.clear()
                            print(">> [SISTEMA] Todos los modos continuos: DETENIDOS")
                        elif "error" in accion or "mal" in accion:
                            estado["peticion_analisis_puntual"] = True
                            print(">> [SISTEMA] Petición Analisis Puntual Detectada.")
                        elif "salir" in accion:
                            estado["salir"] = True
                            print(">> [SISTEMA] Apagando el orquestador...")
                        elif accion:
                            estado["accion_dinamica"] = accion
                            print(f">> [SISTEMA] Pregunta dinámica procesada: '{accion}'")
                        
                        break # No seguimos buscando alias
                    
            except sr.UnknownValueError:
                pass # No detectó habla clara
            except sr.RequestError as e:
                print(f"[Micrófono] Error de API de Google STT: {e}")
                
        except Exception as e:
            if str(e).strip():
                print(f"[Sistema] Error en escucha: {e}")
            time.sleep(1)

# --- Servidor HTTP para Eventos Externos ---
class EventHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        event = json.loads(post_data.decode('utf-8'))
        
        prompt_inyeccion = ""
        
        if event.get("type") == "subscribe":
            username = event.get("username", "alguien")
            prompt_inyeccion = f"El usuario '{username}' acaba de SUSCRIBIRSE al canal. Agradécele fuertemente tu estilo sarcástico sano, llámalo '{username}' y dile que es un rey."
            
        elif event.get("type") == "gift":
            username = event.get("username", "alguien")
            gift_name = event.get("giftName", "un regalo")
            amount = event.get("amount", 1)
            prompt_inyeccion = f"El usuario '{username}' acaba de enviarte {amount} '{gift_name}'. Agradécele con mucha emoción usando modismos sanos, llámalo '{username}' y dile que es un gran rey. NUNCA inventes que viste algo en la pantalla, SOLO AGRADECE EL REGALO."

        elif event.get("type") == "follow":
            username = event.get("username", "alguien")
            prompt_inyeccion = f"¡ALERTA DE SEGUIDOR! El usuario '{username}' acaba de SEGUIR el canal. Dale la bienvenida al equipo y agradécele modo buena onda humilde mexicano, llámalo '{username}'."

        elif event.get("type") == "share":
            username = event.get("username", "alguien")
            prompt_inyeccion = f"¡ALERTA DE SHARE! El usuario '{username}' acaba de COMPARTIR el live. Agradécele modo buena onda humilde mexicano por ayudar a la causa, llámalo '{username}'."

        elif event.get("type") == "join":
            username = event.get("username", "alguien")
            prompt_inyeccion = f"¡ALERTA DE NUEVO ESPECTADOR! El usuario '{username}' se acaba de UNIR al live. Dale la bienvenida súper buena onda y humilde mexicano, llámalo '{username}' y dile que se acomode."

        if prompt_inyeccion:
            try:
                # Agregarlo silenciosamente al archivo para consumirlo pasivamente en la próxima inferencia
                with open("agradecer.txt", "a", encoding="utf-8") as f:
                    f.write(prompt_inyeccion + "\n")
                print(f"📝 [API INTERNA] Evento guardado pasivamente en agradecer.txt para Lilfy.")
            except Exception as e:
                print(f"❌ Error guardando agradecimiento. {e}")
            
        self.send_response(200)
        self.send_header('Content-type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{"status": "ok"}')
        
    def log_message(self, format, *args):
        pass # Silenciar logs

def hilo_servidor_eventos():
    port = 8008
    socketserver.TCPServer.allow_reuse_address = True
    try:
        with socketserver.TCPServer(("", port), EventHandler) as httpd:
            print(f"\n📡 [Servidor Eventos] Escuchando conexiones de Node.js en puerto {port}")
            httpd.serve_forever()
    except Exception as e:
        print(f"📡 [Servidor Eventos] Error: {e}")

def main():
    print("====================================================")
    print("   LILFY v2.0 - ORQUESTADOR (MODO VOZ ACTIVADO)     ")
    print("====================================================")
    
    # Iniciar el hilo de lectura de micrófono
    hilo_voz = threading.Thread(target=hilo_escucha_voz, daemon=True)
    hilo_voz.start()
    
    # Iniciar el hilo de reproductor de audio encolado
    hilo_audio = threading.Thread(target=hilo_reproductor, daemon=True)
    hilo_audio.start()

    # Iniciar el servidor HTTP de eventos
    hilo_servidor = threading.Thread(target=hilo_servidor_eventos, daemon=True)
    hilo_servidor.start()

    while not estado["salir"]:
        # Prioridad 1: Evaluaciones puntuales ("qué hice mal")
        if estado["peticion_analisis_puntual"]:
            estado["peticion_analisis_puntual"] = False # Reset flag
            if capturar_pantalla(ARCHIVO_CAPTURA):
                # Análisis de error reciente
                respuesta = llamar_gemini(ARCHIVO_CAPTURA, PROMPT_QUE_HICE_MAL)
                if respuesta:
                    cola_audio.put((respuesta, "es-MX-JorgeNeural"))
            else:
                print("[Error] No se pudo capturar la pantalla para el análisis puntual.")
            continue # Evita que empiece el bucle si acaba de hacer una puntual

        # Prioridad 1.4: Eventos Externos Encolados (Suscriptores vía Node)
        if estado["eventos_externos"]:
            evento_prompt = estado["eventos_externos"].popleft()
            if capturar_pantalla(ARCHIVO_CAPTURA):
                prompt_final = PROMPT_DINAMICO_BASE.format(accion=evento_prompt)
                respuesta = llamar_gemini(ARCHIVO_CAPTURA, prompt_final)
                if respuesta:
                    cola_audio.put((respuesta, "es-MX-JorgeNeural"))
            else:
                print("[Error] Captura falló para evento externo de sub.")
            continue

        # Prioridad 1.5: Acciones dinámicas ("lilfy mira esto y dime qué arma llevar")
        if estado.get("accion_dinamica"):
            accion_pedida = estado["accion_dinamica"]
            estado["accion_dinamica"] = None
            if capturar_pantalla(ARCHIVO_CAPTURA):
                prompt_final = PROMPT_DINAMICO_BASE.format(accion=accion_pedida)
                respuesta = llamar_gemini(ARCHIVO_CAPTURA, prompt_final)
                if respuesta:
                    cola_audio.put((respuesta, "es-MX-JorgeNeural"))
            else:
                print("[Error] No se pudo capturar la pantalla para la acción dinámica.")
            continue

        # Prioridad 2: Bucle continúo del Coach / Jarvis / Funny / Oficina / Gatita
        if estado["modo_coach_activo"] or estado["modo_jarvis_activo"] or estado["modo_funny_activo"] or estado["modo_oficina_activo"] or estado["modo_gatita_activo"] or estado.get("modo_gatita_espectadora_activo"):
            pitch_actual = "+0Hz"
            if estado["modo_coach_activo"]:
                modo_actual = "Coach"
                prompt_base = PROMPT_COACH_CONTINUO
                voz_actual = "es-MX-JorgeNeural"
            elif estado["modo_jarvis_activo"]:
                modo_actual = "Jarvis"
                prompt_base = PROMPT_JARVIS_CONTINUO
                voz_actual = "es-MX-JorgeNeural"
            elif estado["modo_funny_activo"]:
                modo_actual = "Funny"
                prompt_base = PROMPT_FUNNY_CONTINUO
                voz_actual = "es-MX-JorgeNeural"
            elif estado["modo_gatita_activo"]:
                modo_actual = "Gatita"
                prompt_base = PROMPT_GATITA_CONTINUO
                voz_actual = "es-MX-DaliaNeural"
                pitch_actual = "+40%" # Voz aguda para la gata
            elif estado.get("modo_gatita_espectadora_activo"):
                modo_actual = "Gatita Espectadora"
                prompt_base = PROMPT_GATITA_ESPECTADORA
                voz_actual = "es-MX-DaliaNeural"
                pitch_actual = "+40%" # Voz aguda para la gata
            else:
                modo_actual = "Oficina"
                prompt_base = PROMPT_OFICINA_CONTINUO
                voz_actual = "es-MX-JorgeNeural"
                estado["contador_oficina"] += 1
            
            # Recoger todo lo que el usuario ha dicho en este intervalo de 10s
            textos = estado.get("textos_recientes", [])
            estado["textos_recientes"] = []
            texto_usuario = " ".join(textos).strip()
            
            # Verificamos si podemos darle permiso de Autopilot consultando a Sentinel
            chat_is_idle = False
            try:
                req_status = urllib.request.Request("http://localhost:8080/api/status", method='GET')
                with urllib.request.urlopen(req_status, timeout=1) as resp_status:
                    data_status = json.loads(resp_status.read().decode())
                    chat_is_idle = data_status.get("idle", False)
            except Exception:
                pass
            
            prompt_usar = prompt_base
            
            if estado["modo_oficina_activo"] and estado["contador_oficina"] > 0 and estado["contador_oficina"] % 4 == 0:
                prompt_usar += "\n\n[INSTRUCCIÓN CRÍTICA: Además de comentar amistosamente mi trabajo, en este turno DEBES INVITAR a la gente del chat a que nos SIGAN. Diles emocionado que si nos siguen, el patrón (yo) les va a generar exclusiva con Inteligencia Artificial 'La foto del Mundial'. Emociónalos de forma humilde y muy buena onda integrándolo al comentario.]"

            if chat_is_idle:
                 print(">> [AUTOPILOT ACTIVO]: Chat inactivo. Habilitando poderes especiales de IA...")
                 prompt_usar += "\n\n[¡PERMISO AUTOPILOT ACTIVADO! El chat lleva más de 15 segundos inactivo. ERES LIBRE DE JUGAR SI ASÍ LO DESEAS. Si ves un peligro inminente en las cámaras o puertas, puedes ejecutar una acción añadiendo EXACTAMENTE al final de tu frase el código [CLICK: comando]. Los comandos válidos son: puertaizq, puertader, luzizq, luzder, camara 1, camara 2 (hasta la 11). Actúa al momento para sobrevivir. Ejemplo de uso: \"¡Auxilio, ese conejo asusta! [CLICK: puertaizq]\"]"
                 
            if texto_usuario:
                prompt_usar += f"\n\n[IMPORTANTE: El jugador acaba de decir exactamente esto en voz alta: '{texto_usuario}'. Reacciona a sus palabras e interactúa basándote en lo que se ve en la pantalla. Responde a lo que te dijo o búrlate de él.]"

            print(f"[{time.strftime('%H:%M:%S')}] Ciclo {modo_actual} iniciado con {len(textos)} bloques de voz...")
            if filtro_relevancia_mock():
                if capturar_pantalla(ARCHIVO_CAPTURA):
                    respuesta = llamar_gemini(ARCHIVO_CAPTURA, prompt_usar)
                    if respuesta:
                        if pitch_actual != "+0Hz":
                            cola_audio.put((respuesta, voz_actual, pitch_actual))
                        else:
                            cola_audio.put((respuesta, voz_actual))
                else:
                    print(f"[Error] Falló la captura continua ({modo_actual}).")
            else:
                 print("[Filtro] Pantalla estática detectada. Cancelando llamada a API.")
                 
            # Esperar antes del siguiente ciclo
            for _ in range(INTERVALO_COACH):
                 if (not estado["modo_coach_activo"] and not estado["modo_jarvis_activo"] and not estado["modo_funny_activo"] and not estado["modo_oficina_activo"] and not estado["modo_gatita_activo"] and not estado.get("modo_gatita_espectadora_activo")) or estado["peticion_analisis_puntual"] or estado["salir"]:
                     break # Salir de la espera si hubo interrupción
                 time.sleep(1)
        else:
            # Esperando activación
            time.sleep(1)
            
    print("Lilfy desconectada.")

if __name__ == "__main__":
    main()
