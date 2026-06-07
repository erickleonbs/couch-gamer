import time
import os
import mss
import threading
import urllib.request
import json
import collections

# Importamos nuestros módulos segregados
from config_prompts import (
    INTERVALO_COACH, ARCHIVO_CAPTURA, VOICE_MACHO, VOICE_GATITA,
    PROMPT_COACH_CONTINUO, PROMPT_JARVIS_CONTINUO, PROMPT_QUE_HICE_MAL, PROMPT_DINAMICO_BASE,
    PROMPT_FUNNY_CONTINUO, PROMPT_OFICINA_CONTINUO, PROMPT_GATITA_CONTINUO, PROMPT_GATITA_ESPECTADORA,
    PROMPT_TROLL_CONTINUO
)
from llm_stream import LLMStreamer
from audio_stream import AudioManager
from event_server import iniciar_servidor_eventos
from vision_stream import FlorenceVisionAnalyzer
from tiktok_event_listener import start_tiktok_listener
import os

TIKTOK_USERNAME = os.getenv("TIKTOK_USERNAME", "")

# --- Estado Global ---
estado = {
    "modo_troll_activo": True,
    "modo_coach_activo": False,
    "modo_jarvis_activo": False,
    "modo_funny_activo": False,
    "modo_oficina_activo": False,
    "modo_gatita_activo": False,
    "modo_gatita_espectadora_activo": False,
    "cualquier_modo_activo": True,  
    "peticion_analisis_puntual": False,
    "salir": False,
    "accion_dinamica": None,
    "textos_recientes": [],
    "eventos_externos": collections.deque(),
    "contador_oficina": 0,
    "hubo_interrupcion": False,
    "mic_silence": True
}

historial_dialogo = []
llm = LLMStreamer()
audio_mgr = AudioManager()
audio_mgr.estado = estado

def capturar_pantalla(ruta):
    try:
        with mss.mss() as sct:
            sct.shot(output=ruta)
        return True
    except Exception as e:
        print(f"[Captura] Error: {e}")
        return False

def interrupcion_urgente_handler():
    """Ejecutado por la API local cuando entra un regalo o suscriptor."""
    audio_mgr.interrupted = True
    llm.kill_stream()
    estado["eventos_externos"].append("¡REACCIONA AHORA MISMO! Recibiste un evento prioritario.")

def callback_comando(texto):
    """Ejecutado por el VAD si se detecta 'lilfy haz esto' rápido"""
    global historial_dialogo
    texto = texto.lower()
    if "coach" in texto:
        estado["modo_coach_activo"] = True
        estado["modo_troll_activo"] = False
        estado["modo_jarvis_activo"] = False
        estado["modo_funny_activo"] = False
        estado["modo_oficina_activo"] = False
        estado["modo_gatita_activo"] = False
        estado["modo_gatita_espectadora_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Coach Activado")
    elif "troll" in texto or "trol" in texto:
        estado["modo_troll_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_jarvis_activo"] = False
        estado["modo_funny_activo"] = False
        estado["modo_oficina_activo"] = False
        estado["modo_gatita_activo"] = False
        estado["modo_gatita_espectadora_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Troll Activado")
    elif any(j in texto for j in ["jarvis", "yarvis", "harvis", "jarbis", "charvis"]):
        estado["modo_jarvis_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_funny_activo"] = False
        estado["modo_oficina_activo"] = False
        estado["modo_gatita_activo"] = False
        estado["modo_gatita_espectadora_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Jarvis Activado")
        audio_mgr.queue_textos_tts.put({"texto": "A sus órdenes, Jefe. Modo Jarvis activado.", "voz": VOICE_MACHO})
    elif "funny" in texto or "graciosa" in texto:
        estado["modo_funny_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_jarvis_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Funny Activado")
    elif "oficina" in texto:
        estado["modo_oficina_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_jarvis_activo"] = False
        estado["contador_oficina"] = 0
        historial_dialogo.clear()
        print(">> [SISTEMA] Oficina Activado")
    elif "espectadora" in texto:
        estado["modo_gatita_espectadora_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_jarvis_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Gatita Espectadora Activado")
    elif "gatita" in texto or "gata" in texto:
        estado["modo_gatita_activo"] = True
        estado["modo_coach_activo"] = False
        estado["modo_jarvis_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Gatita Continuo Activado")
    elif "detener" in texto:
        estado["modo_coach_activo"] = False
        estado["modo_troll_activo"] = False
        estado["modo_jarvis_activo"] = False
        estado["modo_funny_activo"] = False
        estado["modo_oficina_activo"] = False
        estado["modo_gatita_activo"] = False
        estado["modo_gatita_espectadora_activo"] = False
        estado["cualquier_modo_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Todo Detenido")
    elif "solo chat" in texto or "apagar coach" in texto or "coach off" in texto or "modo chat" in texto:
        # Apagamos los modos de inferencia de pantalla para dejar únicamente el listener de TikTok vivo
        estado["modo_coach_activo"] = False
        estado["modo_troll_activo"] = False
        estado["modo_jarvis_activo"] = False
        estado["modo_funny_activo"] = False
        estado["modo_oficina_activo"] = False
        estado["modo_gatita_activo"] = False
        estado["modo_gatita_espectadora_activo"] = False
        estado["cualquier_modo_activo"] = False
        historial_dialogo.clear()
        print(">> [SISTEMA] Análisis de pantalla DESACTIVADO. Modo 'Solo Chat' activo (Solo followers).")
        audio_mgr.queue_textos_tts.put({"texto": "Análisis visual apagado. Me quedo atenta nomás a los followers del chat.", "voz": VOICE_MACHO})
    elif "error" in texto or "mal" in texto:
        estado["peticion_analisis_puntual"] = True
    elif "salir" in texto:
        estado["salir"] = True
    elif "lilfy" in texto:
        # Comando dinámico exclusivo (ej. "lilfy dime a dónde ir")
        indice = texto.find("lilfy")
        comando = texto[indice + len("lilfy"):].strip()
        if comando and len(comando.split()) >= 2:
            estado["accion_dinamica"] = comando
            print(f">> [SISTEMA] Acción dinámica detectada: {comando}")
            
    # Lógica Dinámica de Búsqueda de Memes
    # Escaneamos todos los .webm en la carpeta lilfy-edit/assets/memes
    import os
    import platform
    if platform.system() == "Windows":      
        memes_dir = r"c:\Users\erick\OneDrive\Documentos\Projects\lilfy\lilfy-edit\assets\memes"
    else:
        # Prevención genérica, no afectará tu entorno
        memes_dir = "assets/memes"
        
    if os.path.exists(memes_dir):
        import unicodedata
        import difflib
        
        # Quitamos acentos y volvemos todo minúscula
        def normalizar(t):
            return ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn').lower()
            
        texto_norm = normalizar(texto)
        clean_text = texto_norm.replace(" ", "")
        palabras_habladas = texto_norm.split()
        
        for file in os.listdir(memes_dir):
            if file.endswith(".webm"):
                base_name = os.path.splitext(file)[0].lower()
                
                coincidencia = False
                
                # 1. Búsqueda exacta limpia (por si dice varias palabras juntas)
                if base_name in clean_text:
                    coincidencia = True
                else:
                    # 2. Búsqueda perdonadora fuzzy (capaz de detectar "perrrito" = "perrito")
                    matches = difflib.get_close_matches(base_name, palabras_habladas, n=1, cutoff=0.75)
                    if matches:
                        coincidencia = True
                
                # Si las palabras del archivo existen juntas, separadas o semi-mal escritas:
                if coincidencia:
                    print(f">> [SISTEMA] Meme coincidente detectado de manera inteligente: '{file}'")
                    def trigger_anim_dyn(vid_file):
                        try:
                            # urllib convertirá caracteres raros si existieran temporalmente
                            from urllib.parse import quote
                            safe_name = quote(vid_file)
                            urllib.request.urlopen(f"http://localhost:8000/trigger-play/{safe_name}", timeout=1.5)
                        except Exception as e:
                            print(f"Error al contactar servidor de animación: {e}")
                    threading.Thread(target=trigger_anim_dyn, args=(file,), daemon=True).start()
                    # Detenemos la busqueda para no disparar dos
                    break

def actualizar_modos_estado():
    estado["cualquier_modo_activo"] = (estado["modo_coach_activo"] or 
                                       estado["modo_troll_activo"] or
                                       estado["modo_jarvis_activo"] or 
                                       estado["modo_funny_activo"] or 
                                       estado["modo_oficina_activo"] or 
                                       estado["modo_gatita_activo"] or 
                                       estado["modo_gatita_espectadora_activo"])

def ws_server_thread():
    import websockets
    import asyncio
    
    async def websocket_handler(websocket):
        async for message in websocket:
            try:
                data = json.loads(message)
                tipo = data.get("type", "")
                if tipo == "voice_text":
                    texto = data.get("text", "")
                    if texto and len(texto.strip()) > 2:
                        print(f"📡 [WS Sensor_Voz]: {texto}")
                        estado.setdefault("textos_recientes", []).append(texto)
                        if callback_comando:
                            callback_comando(texto)
                            
                elif tipo == "voice_interrupt":
                    if audio_mgr.permitir_interrupciones and not getattr(audio_mgr, "is_chat_playing", False):
                        audio_mgr.interrupted = True
                        estado["hubo_interrupcion"] = True
                        print("🛑 [WS VAD] Voz fuerte detectada remótamente... Interrumpiendo a Lilfy.")
                        
                elif tipo == "speaking_state":
                    status = data.get("state")
                    if status == "talking":
                        estado["mic_silence"] = False
                    elif status == "silent":
                        estado["mic_silence"] = True
                        
            except Exception as e:
                print(f"Error WS Interno: {e}")

    async def init_ws():
        async with websockets.serve(websocket_handler, "127.0.0.1", 8009):
            await asyncio.Future()  # run forever
            
    try:
        asyncio.run(init_ws())
    except Exception as e:
        print(f"Error levantando WS en Cerebro: {e}")


def main():
    print("================================================================")
    print("   LILFY v3.0 - MODULAR CON STREAMING E INTERRUPCIONES (VAD)    ")
    print("================================================================")
    
    def silenciar_manual():
        print("\n>> [TECLADO] 🛑 ¡ATAJO Ctrl+Alt+S PRESIONADO! Silenciando a Lilfy...")
        audio_mgr.interrupted = True
        llm.kill_stream()
        audio_mgr.vaciar_cola()
        estado["hubo_interrupcion"] = True
        estado.setdefault("textos_recientes", []).append("¡CÁLLATE DE INMEDIATO!")

    try:
        import keyboard
        keyboard.add_hotkey('ctrl+alt+s', silenciar_manual)
        print(">> [SISTEMA] Atajo de Teclado GLOBAL activado: Pulsa 'Ctrl+Alt+S' en cualquier momento para callarla.")
    except Exception as e:
        print(f">> [SISTEMA] No se pudo activar el atajo de teclado: {e}")
        
    # Iniciar servidor de eventos REST
    iniciar_servidor_eventos(8008, "agradecer.txt", on_urgent_interrupt=interrupcion_urgente_handler)
    
    # Iniciar hilo de WebSockets (Nuevo Receptor de Voz)
    hilo_ws_voz = threading.Thread(target=ws_server_thread, daemon=True)
    hilo_ws_voz.start()
    
    # Iniciar hilo de escucha nativa de TikTok (Chat/Regalos directo a TTS)
    if TIKTOK_USERNAME:
        start_tiktok_listener(TIKTOK_USERNAME, audio_mgr)
    
    while not estado["salir"]:
        actualizar_modos_estado()
        
        # Leemos agradecimientos pasivos si existen
        agradecimiento_contexto = ""
        agradecer_file = "agradecer.txt"
        if os.path.exists(agradecer_file):
            try:
                with open(agradecer_file, "r", encoding="utf-8") as f:
                    agradecimiento_contexto = f.read().strip()
                open(agradecer_file, "w").close() # Vaciamos rápido
            except: pass

        # === PRIORIDAD 1: Acontecimientos Puntuales / Interrupciones ===
        prompt_usar = None
        modo_actual = "Puntual"
        voz_actual = VOICE_MACHO
        
        if estado["hubo_interrupcion"]:
            texto_usuario = " ".join(estado["textos_recientes"]).strip()
            estado["hubo_interrupcion"] = False
            estado["textos_recientes"] = []
            prompt_usar = f"El usuario acaba de comentarte lo siguiente en voz alta: '{texto_usuario}'. Responde usando tu personalidad actual y observando la pantalla. IMPORTANTE: FLUYÉ NATURAL Y OMITÉ MENCIONAR QUE FUISTE INTERRUMPIDA, solo contesta la plática."
        
        elif estado["peticion_analisis_puntual"]:
            estado["peticion_analisis_puntual"] = False
            prompt_usar = PROMPT_QUE_HICE_MAL
            if estado["modo_gatita_activo"] or estado["modo_gatita_espectadora_activo"]:
                voz_actual = VOICE_GATITA
                
        elif estado["eventos_externos"]:
            evento = estado["eventos_externos"].popleft()
            prompt_usar = PROMPT_DINAMICO_BASE.format(accion=evento)
            if estado["modo_gatita_activo"] or estado["modo_gatita_espectadora_activo"]:
                voz_actual = VOICE_GATITA
                
        elif estado["accion_dinamica"]:
            accion = estado["accion_dinamica"]
            estado["accion_dinamica"] = None
            prompt_usar = PROMPT_DINAMICO_BASE.format(accion=accion)
            if estado["modo_gatita_activo"] or estado["modo_gatita_espectadora_activo"]:
                voz_actual = VOICE_GATITA
        
        # === PRIORIDAD 2: Bucle Base (Si no hay emergencias) ===
        elif estado["cualquier_modo_activo"]:
            if estado["modo_coach_activo"]: modo_actual = "Coach"; prompt_base = PROMPT_COACH_CONTINUO; voz_actual = VOICE_MACHO
            elif estado["modo_troll_activo"]: modo_actual = "Troll"; prompt_base = PROMPT_TROLL_CONTINUO; voz_actual = VOICE_MACHO
            elif estado["modo_jarvis_activo"]: modo_actual = "Jarvis"; prompt_base = PROMPT_JARVIS_CONTINUO; voz_actual = VOICE_MACHO
            elif estado["modo_funny_activo"]: modo_actual = "Funny"; prompt_base = PROMPT_FUNNY_CONTINUO; voz_actual = VOICE_MACHO
            elif estado["modo_gatita_activo"]: modo_actual = "Gatita"; prompt_base = PROMPT_GATITA_CONTINUO; voz_actual = VOICE_GATITA
            elif estado["modo_gatita_espectadora_activo"]: modo_actual = "Espectadora Gata"; prompt_base = PROMPT_GATITA_ESPECTADORA; voz_actual = VOICE_GATITA
            else:
                modo_actual = "Oficina"; prompt_base = PROMPT_OFICINA_CONTINUO; voz_actual = VOICE_MACHO
                estado["contador_oficina"] += 1
                
            prompt_usar = prompt_base
            textos = estado.get("textos_recientes", [])
            estado["textos_recientes"] = []
            texto_usuario = " ".join(textos).strip()
            
            if estado["modo_oficina_activo"] and estado["contador_oficina"] > 0 and estado["contador_oficina"] % 4 == 0:
                prompt_usar += "\n[INSTRUCCIÓN CRÍTICA: Invita a la gente a seguirnos para la foto del mundial.]"

            # Check Autopilot / Idle en Sentinel
            try:
                with urllib.request.urlopen("http://localhost:8080/api/status", timeout=1) as resp:
                    if json.loads(resp.read().decode()).get("idle", False):
                        prompt_usar += "\n[PERMISO AUTOPILOT ACTIVADO: Puedes usar comandos [CLICK: accion]]"
            except: pass
            
            if texto_usuario:
                prompt_usar += f"\n[El usuario acaba de decir: '{texto_usuario}']"

        # === INFERENCIA Y STREAMING ===
        if prompt_usar:
            if capturar_pantalla(ARCHIVO_CAPTURA):
                # Quitamos cualquier mordaza temporal de una interrupción previa
                audio_mgr.interrupted = False
                prompt_con_vision = prompt_usar
                
                # Usamos el historial solo en modos continuos 
                hist = historial_dialogo[-4:] if estado["cualquier_modo_activo"] else []
                stream_generator = llm.generar_stream(ARCHIVO_CAPTURA, prompt_con_vision, hist, agradecimiento_contexto)
                
                respuesta_completa = ""
                # Ya no lo leemos a pedacitos. Agrupamos todo para que Edge TTS lo hable fluido en un solo mp3.
                for oracion_texto in stream_generator:
                    if (audio_mgr.interrupted or estado["hubo_interrupcion"]) and audio_mgr.permitir_interrupciones:
                        print(">> [SISTEMA] Abortando ráfagas pendientes por interrupción del usuario.")
                        break
                    respuesta_completa += oracion_texto + " "
                
                # Pasamos la oración completa unida, de un solo golpe.
                if respuesta_completa.strip():
                    if not (audio_mgr.interrupted or estado["hubo_interrupcion"]) or not audio_mgr.permitir_interrupciones:
                        import re
                        
                        # Extraer sonidos incrustados por Lilfy-Troll en su texto
                        sfxs = re.findall(r'\[SOUND:\s*(.*?)\]', respuesta_completa, re.IGNORECASE)
                        for sfx in sfxs:
                            sfx_path = os.path.join("sounds", sfx.strip())
                            if os.path.exists(sfx_path):
                                audio_mgr.queue_mp3.put(sfx_path)
                                
                        # Limpiar etiqueta del TTS para que la IA no las lea textualmente
                        texto_hablado = re.sub(r'\[SOUND:\s*.*?\]', '', respuesta_completa, flags=re.IGNORECASE).strip()
                        
                        if texto_hablado:
                            ruta_mp3 = audio_mgr.generar_audio_edge_tts(texto_hablado, voz_actual, llm.ultima_intensidad)
                            if ruta_mp3:
                                audio_mgr.queue_mp3.put(ruta_mp3)
                
                # Esperar inteligentemente hasta que toda la cola se termine de hablar
                # (Mientras hablaba ya estábamos descargando los siguientes mp3)
                while not audio_mgr.queue_mp3.empty() or audio_mgr.is_speaking:
                    if (audio_mgr.interrupted or estado.get("hubo_interrupcion")) and audio_mgr.permitir_interrupciones:
                        audio_mgr.vaciar_cola()
                        break
                    time.sleep(0.1)
                
                if respuesta_completa.strip():
                    historial_dialogo.append(respuesta_completa.strip())
            else:
                print(f"[Error] Falló la captura continua ({modo_actual}).")
        
        # Espera pasiva
        for _ in range(INTERVALO_COACH):
             # Si no hay modos activos o hay emergencia, rompemos
             if not estado["cualquier_modo_activo"] or estado["peticion_analisis_puntual"] or estado["hubo_interrupcion"] or estado["salir"] or estado["eventos_externos"] or estado["accion_dinamica"]:
                 break
             time.sleep(1)

        # ====== ADUANA DE SILENCIO ======
        # Si Lilfy ya quiere hablar de manera natural (Coach, Troll, etc) 
        # aguantará la respiración hasta que el streamer complete su ráfaga de voz.
        if estado["cualquier_modo_activo"] and not estado["hubo_interrupcion"] and not estado["eventos_externos"] and not estado["accion_dinamica"]:
            if not estado.get("mic_silence", True):
                print("⏳ [ADUANA VAD] Esperando a que el streamer termine de hablar para intervenir...")
            
            # Ciclo retenedor infinito hasta lograr 3s de silencio continuo
            while not estado.get("mic_silence", True):
                if estado["salir"] or estado["hubo_interrupcion"] or estado["peticion_analisis_puntual"]:
                    break # Salida de emergencia si gritan interrumpir o teclado
                time.sleep(0.5)

    print(">> [SISTEMA] Lilfy apagada.")

if __name__ == "__main__":
    main()
