import http.server
import socketserver
import json
import os
import threading
import event_server

ZOMBIES_QUEUE = []

def iniciar_servidor_eventos(puerto=8008, archivo_agradecimientos="agradecer.txt", on_urgent_interrupt=None):
    class EventHandler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length > 0:
                post_data = self.rfile.read(content_length)
                event = json.loads(post_data.decode('utf-8'))
                
                prompt_inyeccion = ""
                es_urgente = event.get("urgent", False)
                username = event.get("username", "alguien")
                
                if event.get("type") == "subscribe":
                    prompt_inyeccion = f"El usuario '{username}' acaba de SUSCRIBIRSE al canal. Agradécele fuertemente tu estilo sarcástico sano, llámalo '{username}' y dile que es un rey."
                    es_urgente = True # Suscripciones ameritan interrupción
                    
                elif event.get("type") == "gift":
                    gift_name = event.get("giftName", "un regalo")
                    amount = event.get("amount", 1)
                    prompt_inyeccion = f"El usuario '{username}' acaba de enviarte {amount} '{gift_name}'. Agradécele con mucha emoción usando modismos sanos, llámalo '{username}', dile que es un gran rey. NUNCA inventes que viste algo en la pantalla, SOLO AGRADECE."

                elif event.get("type") == "follow":
                    prompt_inyeccion = f"¡ALERTA DE SEGUIDOR! El usuario '{username}' acaba de SEGUIR el canal. Dale la bienvenida al equipo y agradécele modo buena onda humilde mexicano, llámalo '{username}'."

                elif event.get("type") == "share":
                    prompt_inyeccion = f"¡ALERTA DE SHARE! El usuario '{username}' acaba de COMPARTIR el live. Agradécele modo buena onda humilde mexicano por ayudar a la causa, llámalo '{username}'."

                elif event.get("type") == "join":
                    prompt_inyeccion = f"¡ALERTA DE NUEVO ESPECTADOR! El usuario '{username}' se acaba de UNIR al live. Dale la bienvenida súper buena onda y humilde mexicano, llámalo '{username}' y dile que se acomode."

                if prompt_inyeccion:
                    try:
                        with open(archivo_agradecimientos, "a", encoding="utf-8") as f:
                            f.write(prompt_inyeccion + "\n")
                        print(f"📝 [API INTERNA] Evento guardado: {event.get('type')} de {username}.")
                        
                        if es_urgente and on_urgent_interrupt:
                            print("⚡ [API INTERNA] Lanzando interrupción de ALTA PRIORIDAD...")
                            on_urgent_interrupt()
                            
                    except Exception as e:
                        print(f"❌ Error guardando agradecimiento. {e}")
                
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"status": "ok"}')
            
        def do_GET(self):
            if self.path == '/zombies':
                # Devolver cola de zombies y limpiar
                import event_server
                data = json.dumps(event_server.ZOMBIES_QUEUE)
                
                if len(event_server.ZOMBIES_QUEUE) > 0:
                    print(f"🧟 [ENLACE GMOD] Garry's Mod acaba de chupar a {len(event_server.ZOMBIES_QUEUE)} monstruos del puente HTTP.")
                    
                event_server.ZOMBIES_QUEUE.clear()
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(data.encode('utf-8'))
                return

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"api": "lilfy gamer"}')
            
        def log_message(self, format, *args):
            pass # Silenciar logs de red

    def inyector_disco_gmod():
        import time
        import os
        import json
        import event_server
        
        # Ruta directa oculta dentro de las entrañas de Steam para saltar el Firewall
        ruta_gmod = r"C:\Program Files (x86)\Steam\steamapps\common\GarrysMod\garrysmod\data\lilfy_zombies.txt"
        
        while True:
            time.sleep(1)
            if len(event_server.ZOMBIES_QUEUE) > 0:
                # Si el archivo NO existe, significa que Gmod ya se comió a los zombies anteriores
                if not os.path.exists(ruta_gmod):
                    try:
                        with open(ruta_gmod, "w", encoding="utf-8") as f:
                            f.write(json.dumps(event_server.ZOMBIES_QUEUE))
                        print(f"📁 [ENLACE DISCO] Inyectados {len(event_server.ZOMBIES_QUEUE)} zombies directamente a los archivos de GMod.")
                        event_server.ZOMBIES_QUEUE.clear()
                    except Exception as e:
                        print(f"⚠️ Error escribiendo al disco: {e}")
                
    hilo_disco = threading.Thread(target=inyector_disco_gmod, daemon=True)
    hilo_disco.start()

    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.TCPServer(("", puerto), EventHandler)
    
    hilo = threading.Thread(target=httpd.serve_forever, daemon=True)
    hilo.start()
    print(f"\n📡 [Servidor Eventos] Escuchando conexiones de Sentinel en puerto {puerto}")
    return httpd
