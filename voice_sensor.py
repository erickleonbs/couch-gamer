import time
import json
import os
import threading
import asyncio

try:
    import sounddevice as sd
    import numpy as np
    import scipy.io.wavfile as wav
    import speech_recognition as sr
    import websockets
except ImportError as e:
    print(f"Error de librerías. Instala las que falten: p. ej pip install websockets")
    print(e)
    exit(1)

def procesar_stt_async(archivo_voz, recognizer, ws, loop):
    try:
        with sr.AudioFile(archivo_voz) as s_eval:
            audio_eval = recognizer.record(s_eval)
        
        texto_eval = recognizer.recognize_google(audio_eval, language="es-MX").lower()
        
        if len(texto_eval.strip()) > 2:
            print(f"🗣️ [Transrito]: {texto_eval}")
            # Enviar mensaje al WS desde este thread seguro a asyncio
            asyncio.run_coroutine_threadsafe(ws.send(json.dumps({
                "type": "voice_text",
                "text": texto_eval
            })), loop)
            
    except Exception:
        pass # Ruido ignorado normal
    finally:
        try:
            if os.path.exists(archivo_voz):
                os.remove(archivo_voz)
        except: pass

async def listen_mic_and_send():
    uri = "ws://127.0.0.1:8009"
    recognizer = sr.Recognizer()
    fs = 44100
    ruido_umbral = 800  # Umbral base de ruido
    
    print("\n🎤 [VOICE SENSOR VAD] Iniciando módulo completamente independiente...")
    try:
        mic_id = next((i for i, d in enumerate(sd.query_devices()) if 'HyperX' in d['name'] and d['max_input_channels'] > 0), None)
        if mic_id is not None: sd.default.device = mic_id, None
    except Exception: pass
    
    loop = asyncio.get_running_loop()
    
    while True:
        try:
            async with websockets.connect(uri) as websocket:
                print("✅ ¡Acoplado al cerebro maestro! (Puerto 8009). Escuchando...")
                
                was_silent = True
                silence_counter = 0

                while True:
                    # Capturamos 1 seg delegado a executor para no bloquear el loop WS
                    chunk = await loop.run_in_executor(None, lambda: sd.rec(int(1 * fs), samplerate=fs, channels=1, dtype='int16'))
                    await loop.run_in_executor(None, sd.wait)
                    
                    volumen = np.max(np.abs(chunk))
                    
                    # === VAD ===
                    if volumen > ruido_umbral * 6:
                        # Mandar señal de "Estoy hablando" para frenar a la IA
                        if was_silent:
                            await websocket.send(json.dumps({"type": "speaking_state", "state": "talking"}))
                            was_silent = False
                        silence_counter = 0
                        
                        # 1. Mandar interrupción urgente y sorda para callar a Lilfy de inmediato si ya estaba hablando
                        try:
                            await websocket.send(json.dumps({"type": "voice_interrupt"}))
                            print("❗ Voz fuerte detectada. Evidencia mandada al cerebro.")
                        except websockets.exceptions.ConnectionClosed:
                            break
                            
                        # 2. Empezar rec de contexto post-interrupción (3 seg)
                        chunk_eval = await loop.run_in_executor(None, lambda: sd.rec(int(3.0 * fs), samplerate=fs, channels=1, dtype='int16'))
                        await loop.run_in_executor(None, sd.wait)
                        
                        # ¡CRÍTICO! Juntar el sonido que disparó la alarma (chunk) con los 3 segundos siguientes (chunk_eval)
                        # De lo contrario Google nunca escuchaba la primera palabra o el comando rápido
                        chunk_completo = np.concatenate((chunk, chunk_eval), axis=0)
                        
                        temp_file = f'temp_mic_vadsens_{int(time.time()*100)}.wav'
                        wav.write(temp_file, fs, chunk_completo)
                        
                        # 3. Empaquetar y procesar con Google STT en hilo paralelo para liberar mic
                        threading.Thread(target=procesar_stt_async, args=(temp_file, recognizer, websocket, loop), daemon=True).start()
                        
                    else:
                        if not was_silent:
                            silence_counter += 1
                            # 3 segundos "limpios" (sin voz) para declarar SILENCIO PROLONGADO
                            if silence_counter >= 3:
                                await websocket.send(json.dumps({"type": "speaking_state", "state": "silent"}))
                                print("🔇 Silencio prolongado detectado. Vía libre a la IA.")
                                was_silent = True
                                silence_counter = 0
        except Exception as e:
            print(f"⏳ CEREBRO CAÍDO: Esperando a que el puerto TCP local 8009 abra. ({e})")
            await asyncio.sleep(2)

if __name__ == "__main__":
    # Suprimir warnings de librerias C a veces en cmd
    os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
    asyncio.run(listen_mic_and_send())
