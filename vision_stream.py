import base64
import urllib.request
import urllib.error
import json
import os
import time

class FlorenceVisionAnalyzer:
    def __init__(self, model_id='moondream'):
        """
        Inicializa el Ojo VLM.
        Por problemas de compilación en Python 3.13 con Windows (falta de C++ y Rust),
        ahora usamos OLLAMA independiente, que es 100 veces más fácil de instalar y
        ya viene con drivers para tu Tarjeta Gráfica.
        """
        self.model = model_id
        self.url = "http://localhost:11434/api/generate"
        print(f"\n👁️ [Visión Local] Conectando con Ollama (Modelo: '{self.model}')...")
        
        # Verificamos si Ollama está vivo
        try:
            with urllib.request.urlopen("http://localhost:11434/", timeout=2) as resp:
                if resp.status == 200:
                    print("👁️ [Visión Local] ¡Conectado exitosamente con el motor Ollama!")
        except Exception:
            print("❌ [Visión Local] Ollama no parece estar corriendo. Por favor asegúrate de instalarlo e iniciarlo.")
            self.model = None

    def describir_captura(self, ruta_imagen, tarea="Describe briefly what is happening exactly on this screen."):
        if not self.model or not os.path.exists(ruta_imagen):
            return "El Ojo está ciego (Ollama apagado o imagen no encontrada)."
            
        try:
            inicio = time.time()
            
            # Convertimos imagen a Base64
            with open(ruta_imagen, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
            
            # Preparamos el JSON para Ollama
            data = json.dumps({
                "model": self.model,
                "prompt": tarea,
                "images": [encoded_string],
                "stream": False
            }).encode('utf-8')
            
            # Realizamos petición web
            req = urllib.request.Request(self.url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
            with urllib.request.urlopen(req, timeout=60) as resp:
                resultado = json.loads(resp.read().decode('utf-8'))
                
            resultado_texto = resultado.get("response", "").strip()
            tiempo_total = time.time() - inicio
            
            print(f"👁️ [Análisis Ollama: {tiempo_total:.1f}s] -> {resultado_texto}")
            return resultado_texto
            
        except urllib.error.URLError:
            print(f"❌ [Visión Local] Error de red. ¿Está abierto Ollama?")
            return "Veo estática, Ollama desconectado."
        except Exception as e:
            print(f"❌ [Visión Local] Error en visión: {e}")
            return "El ojo parpadeó con un error inesperado."
