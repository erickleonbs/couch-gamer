import queue
import threading
import os
import time
import os
import time

import multiprocessing
import asyncio

def _reproducir_aislado(filepath):
    """Función global obligatoria para multiprocessing en Windows."""
    try:
        from playsound import playsound
        playsound(filepath)
    except Exception as e:
        print(f"[Audio] Error en playsound aislado: {e}")

try:
    from elevenlabs.client import ElevenLabs
    from elevenlabs import save
    from config_prompts import ELEVENLABS_API_KEY
    if ELEVENLABS_API_KEY:
        client = ElevenLabs(api_key=ELEVENLABS_API_KEY)
    else:
        client = None
except ImportError:
    client = None
    print(">> [SISTEMA] 'elevenlabs' no instalado. Instala elevenlabs para TTS ('pip install elevenlabs').")

class AudioManager:
    def __init__(self):
        self.is_speaking = False
        self.interrupted = False
        self.permitir_interrupciones = True # Toggle para evitar cortes de voz de Lilfy
        self.is_chat_playing = False # Bandera para proteger a los espectadores
        self.estado = {}
        
        self.queue_mp3 = queue.Queue()
        self.queue_textos_tts = queue.Queue()
        self.hilo_playback = threading.Thread(target=self._hilo_playback_worker, daemon=True)
        self.hilo_playback.start()
        
        self.hilo_generar_tts = threading.Thread(target=self._hilo_generar_tts_worker, daemon=True)
        self.hilo_generar_tts.start()

    def _hilo_generar_tts_worker(self):
        while True:
            try:
                tarea = self.queue_textos_tts.get(timeout=0.5)
                texto = tarea.get("texto", "")
                voz = tarea.get("voz", "es-MX-DaliaNeural")
                
                # Respetamos interrupciones
                if self.interrupted and self.permitir_interrupciones:
                    self.queue_textos_tts.task_done()
                    continue
                    
                ruta = self.generar_audio_edge_tts(texto, voz)
                if ruta:
                    self.queue_mp3.put(ruta)
                self.queue_textos_tts.task_done()
            except queue.Empty:
                pass

    def _hilo_playback_worker(self):
        while True:
            try:
                filepath = self.queue_mp3.get(timeout=0.5)
                if self.interrupted:
                    self.queue_mp3.task_done()
                    continue
                self.reproducir_audio_interrumpible(filepath)
                self.queue_mp3.task_done()
            except queue.Empty:
                pass
                
    def vaciar_cola(self):
        while not self.queue_mp3.empty():
            try:
                file_pend = self.queue_mp3.get_nowait()
                if os.path.exists(file_pend): os.remove(file_pend)
                self.queue_mp3.task_done()
            except: pass
            
    async def _async_edge_tts(self, texto, archivo, voz):
        import edge_tts
        # Rate en +20% para que hable más rápido, fluido y dinámico
        communicate = edge_tts.Communicate(texto, voz, rate="+20%", pitch="+15Hz")
        await communicate.save(archivo)

    def generar_audio_edge_tts(self, texto, voice_id="es-MX-JorgeNeural", intensidad=5):
        import re
        texto_limpio = texto.replace('*', '').replace('_', '').replace('`', '')
        texto_limpio = re.sub(r'[^\x00-\xFF\u201C\u201D\u2018\u2019]', '', texto_limpio)
        print(f"🎙️ [LILFY EDGE LEYENDO]: \"{texto_limpio[:50]}...\"")
        
        try:
            temp_file = f"temp_voz_{voice_id}_{int(time.time()*100)}.mp3"
            asyncio.run(self._async_edge_tts(texto_limpio, temp_file, voice_id))
            return temp_file
        except Exception as e:
            print(f"[EDGE-TTS] Error generando audio: {e}")
            return None
            
    def generar_audio_elevenlabs(self, texto, voice_id, intensidad=5):
        if not client:
            print("[AudioManager] ElevenLabs no inicializado. Ignorando TTS.")
            return None
        
        import re
        texto_limpio = texto.replace('*', '').replace('_', '').replace('`', '')
        texto_limpio = re.sub(r'[^\x00-\xFF\u201C\u201D\u2018\u2019]', '', texto_limpio)
        print(f"🎙️ [LILFY LEYENDO INTENSIDAD {intensidad}]: \"{texto_limpio[:50]}...\"")
        
        try:
            from elevenlabs import VoiceSettings
            
            # MAGIA MATEMÁTICA DE EMOCIONES
            # Intensidad 1: Súper estable, cero exageración (stability 0.8, style 0.2)
            # Intensidad 10: Loco, expresivo, errático (stability 0.1, style 0.85)
            # Y se interpola todo lo de en medio.
            stab_calc = max(0.1, 0.8 - ((intensidad - 1) * 0.077))
            styl_calc = min(0.9, 0.2 + ((intensidad - 1) * 0.072))
            
            audio_generator = client.text_to_speech.convert(
                text=texto_limpio,
                voice_id=voice_id,
                model_id="eleven_multilingual_v2",
                output_format="mp3_44100_128",
                voice_settings=VoiceSettings(
                    stability=stab_calc, 
                    similarity_boost=0.85, 
                    style=styl_calc, 
                    use_speaker_boost=True
                )
            )
            
            # Guardamos a temporal
            temp_file = f"temp_voz_{int(time.time()*100)}.mp3"
            with open(temp_file, "wb") as f:
                for chunk in audio_generator:
                    if chunk:
                        f.write(chunk)
            return temp_file
        except Exception as e:
            print(f"❌ [AudioManager] Error ElevenLabs: {e}")
            return None

    def reproducir_audio_interrumpible(self, filepath):
        if not filepath or not os.path.exists(filepath): return
        
        self.interrupted = False
        self.is_speaking = True
        self.is_chat_playing = ("Dalia" in filepath) # Protegemos la voz de los espectadores
        
        # Usamos multiprocessing puro: levanta un proceso aislado que podemos asesinar sin problemas.
        proceso = multiprocessing.Process(target=_reproducir_aislado, args=(filepath,))
        proceso.start()
        
        # Bloqueo vigilante, revisando la bandera de interrupción
        while proceso.is_alive():
            if self.interrupted:
                proceso.terminate()
                proceso.join()
                print(f"🔇 [AUDIO] Reproducción INTERRUMPIDA brutalmente por el usuario.")
                break
            time.sleep(0.05)
            
        self.is_speaking = False
        
        if os.path.exists(filepath):
            if "temp_" in filepath or "elevenlabs" in filepath.lower():
                try:
                    os.remove(filepath)
                except: pass

    def hilo_escucha_mic_vad(self, callback_comando=None):
        """
        Escucha el micrófono.
        1. Evalúa el VAD (Nivel de volumen) comparado con el umbral.
        2. Si is_speaking=True y hay grito -> Manda interrumpir.
        3. Recoge comandos si es necesario.
        """
        import speech_recognition as sr
        import sounddevice as sd
        import numpy as np
        import scipy.io.wavfile as wav
        recognizer = sr.Recognizer()
        fs = 44100
        ruido_umbral = 800  # Umbral base de ruido (para int16)
        
        print("\n🎤 [Mic VAD Activo] Escuchando para interrupciones y comandos...")
        try:
            import sounddevice as sd
            mic_id = next((i for i, d in enumerate(sd.query_devices()) if 'HyperX' in d['name'] and d['max_input_channels'] > 0), None)
            if mic_id is not None: sd.default.device = mic_id, None
        except Exception: pass
        
        # Leemos en ráfagas pequeñas para analizar la energía 
        while not self.estado.get("salir", False):
            try:
                # Grabamos chunk de 1 segundo para VAD rápido
                chunk = sd.rec(int(1 * fs), samplerate=fs, channels=1, dtype='int16')
                sd.wait()
                
                volumen = np.max(np.abs(chunk))
                
                # === VAD UNIVERSAL (Lilfy Hablando o en Silencio) ===
                if volumen > ruido_umbral * 6:
                    if self.is_speaking and self.permitir_interrupciones and not self.is_chat_playing:
                        print(f"🛑 [VAD] Voz detectada. Callando a Lilfy de inmediato...")
                        self.interrupted = True 
                    
                    self.estado["grabando_usuario"] = True # Fila de espera firme
                    
                    chunk_eval = sd.rec(int(3.0 * fs), samplerate=fs, channels=1, dtype='int16')
                    sd.wait()
                    wav.write('temp_mic_eval.wav', fs, chunk_eval)
                    
                    try:
                        with sr.AudioFile('temp_mic_eval.wav') as s_eval:
                            audio_eval = recognizer.record(s_eval)
                            
                        texto_eval = recognizer.recognize_google(audio_eval, language="es-MX").lower()
                        
                        if len(texto_eval.strip()) > 2:
                            print(f"🗣️ [Tú]: {texto_eval}")
                            self.estado.setdefault("textos_recientes", []).append(texto_eval)
                            
                            if callback_comando:
                                callback_comando(texto_eval)
                            
                            # Forzamos una réplica de Gemini de emergencia SÓLO si se permiten interrupciones y no habla un espectador
                            if self.permitir_interrupciones and not self.is_chat_playing:
                                self.interrupted = True
                                self.estado["hubo_interrupcion"] = True
                    except Exception:
                        pass # Ruido ignorado
                        
                    self.estado["grabando_usuario"] = False # Liberamos para inferencia
            except Exception as e:
                time.sleep(0.5)

    def _grabar_y_digerir(self, fs, recognizer):
        """Graba unos segundos extra después de una interrupción para captar contexto."""
        import sounddevice as sd
        import scipy.io.wavfile as wav
        import speech_recognition as sr
        print("   ⏳ [Silencio detectado post-interrupción, guardando quequeja...]")
        chunk_extra = sd.rec(int(3 * fs), samplerate=fs, channels=1, dtype='int16')
        sd.wait()
        wav.write('temp_mic_interrupcion.wav', fs, chunk_extra)
        try:
            with sr.AudioFile('temp_mic_interrupcion.wav') as s:
                audio_rec = recognizer.record(s)
            texto = recognizer.recognize_google(audio_rec, language="es-MX").lower()
            print(f"👂 [VAD Interrupción Texto]: {texto}")
            
            if "textos_recientes" not in self.estado: self.estado["textos_recientes"] = []
            self.estado["textos_recientes"].append(texto)
            self.estado["hubo_interrupcion"] = True
            
        except:
            pass
