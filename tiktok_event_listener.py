import threading
import random
import os
import event_server
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, GiftEvent, FollowEvent, JoinEvent, LikeEvent

def start_tiktok_listener(tiktok_username, audio_mgr):
    if not tiktok_username:
        print("⚠️ [TikTokLive] Falta el TIKTOK_USERNAME en el .env, no se iniciará la lectura del chat.")
        return

    # Diccionario para rastrear los likes individuales de CADA usuario
    usuarios_likes_tracker = {}
    # Diccionario para rastrear los chatters y sus fotos de perfil
    top_chatters = {}
    
    # Set para recordar a los que acaban de seguir en este stream y darles pase VIP de inmediato
    seguidores_nuevos = set()
    
    # Obtenemos la meta de likes por zombie (por defecto 10 si no se configura)
    UMBRAL_LIKES = int(os.getenv("ZOMBIES_POR_LIKES", "10"))
    if UMBRAL_LIKES <= 0: UMBRAL_LIKES = 1

    client = TikTokLiveClient(unique_id=tiktok_username)

    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"✅ [TikTokLive] Conectado exitosamente al stream de @{event.unique_id}!")
        mensaje_conexion = f"Enlace establecido con el directo de {event.unique_id}. Sensores de enemigos y rastreo social activados, Jefe."
        audio_mgr.queue_textos_tts.put({"texto": mensaje_conexion, "voz": "es-MX-JorgeNeural"})

    @client.on(JoinEvent)
    async def on_join(event: JoinEvent):
        # Filtramos para que solo SALUDE por voz a los que TikTok formalmente anuncia en el chat principal
        display_style = getattr(event, 'display_style', 0)
        if (display_style if display_style is not None else 0) > 0 or getattr(event, 'show_wave', False):
            mensaje = f"Saludos a {event.user.nickname} por caerle al Templo de Lyonez."
            print(f"👋 [JOIN VIP] {mensaje}")
            audio_mgr.queue_textos_tts.put({"texto": mensaje, "voz": "es-MX-JorgeNeural"})
        else:
            print(f"👀 [JOIN SILENCIOSO] {event.user.nickname} entró sigilosamente.")
        
        # Guardar en la cola local para el Mod .lua en Garry's Mod de cualquier manera
        event_server.ZOMBIES_QUEUE.append({"name": event.user.nickname, "type": "basic"})

    def actualizar_leaderboard(user, extra_score):
        nonlocal top_chatters
        if user.nickname not in top_chatters:
            top_chatters[user.nickname] = {"score": 0, "avatar": ""}
            
        top_chatters[user.nickname]["score"] += extra_score
        
        # Intentar recuperar foto
        if top_chatters[user.nickname]["avatar"] == "":
            try:
                ud = user.to_dict() if hasattr(user, "to_dict") else vars(user)
                if 'avatarThumb' in ud:
                    if isinstance(ud['avatarThumb'], dict) and 'urlList' in ud['avatarThumb'] and len(ud['avatarThumb']['urlList']) > 0:
                        top_chatters[user.nickname]["avatar"] = ud['avatarThumb']['urlList'][0]
                    elif isinstance(ud['avatarThumb'], str):
                        top_chatters[user.nickname]["avatar"] = ud['avatarThumb']
            except: pass
            
        def enviar_top():
            import urllib.request
            import json
            sorted_vips = sorted(top_chatters.items(), key=lambda item: item[1]['score'], reverse=True)[:10]
            payload_data = [{"name": nick, "score": d["score"], "avatar": d["avatar"]} for nick, d in sorted_vips]
            try:
                req = urllib.request.Request(
                    "http://localhost:8000/update-leaderboard", 
                    data=json.dumps(payload_data).encode('utf-8'), 
                    headers={'Content-Type': 'application/json'}
                )
                urllib.request.urlopen(req, timeout=1.0)
            except: pass
            
        threading.Thread(target=enviar_top, daemon=True).start()

    @client.on(LikeEvent)
    async def on_like(event: LikeEvent):
        nonlocal usuarios_likes_tracker
        
        likes_anteriores = usuarios_likes_tracker.get(event.user.nickname, 0)
        likes_batch = getattr(event, 'likes', getattr(event, 'likeCount', 1))
        likes_actuales = likes_anteriores + likes_batch
        
        zombies_antes = likes_anteriores // UMBRAL_LIKES
        zombies_ahora = likes_actuales // UMBRAL_LIKES
        zombies_nuevos = zombies_ahora - zombies_antes
        
        print(f"❤️ [LIKE] {event.user.nickname} ha dado {likes_actuales} corazones en total.")
        
        # Sumamos al leaderboard general del HUD
        actualizar_leaderboard(event.user, likes_batch)
        
        if zombies_nuevos > 0:
            print(f"🧟 [SPAWN] ¡{event.user.nickname} cruzó la barrera de los {zombies_ahora * UMBRAL_LIKES} likes y desató {zombies_nuevos} zombies!")
            for _ in range(zombies_nuevos):
                event_server.ZOMBIES_QUEUE.append(event.user.nickname)
                
        usuarios_likes_tracker[event.user.nickname] = likes_actuales

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        # Filtramos comentarios muy cortos para no saturar 
        if len(event.comment.strip()) >= 3:
            mensaje = event.comment
            
            # Sumamos al leaderboard general del HUD
            actualizar_leaderboard(event.user, 1)
            
            # --- Validación de VIP / Fan / Subscriptores ---
            es_vip = False
            
            # 0. Verificamos si acaba de darle Follow durante este stream (Cache en vivo)
            if event.user.nickname in seguidores_nuevos:
                es_vip = True
            
            # 1. Variables directas (Moderadores y Suscriptores)
            if getattr(event.user, 'user_role', 0) > 0: 
                es_vip = True
            elif getattr(event.user, 'is_subscribe', False) or getattr(event.user, 'is_subscriber', False):
                es_vip = True
            
            # 2. Club de Fans Interno (El Corazón Fiel)
            if not es_vip:
                fans_club = getattr(event.user, 'fans_club', None)
                if fans_club:
                    # En TikTokLive v6, la data y el user_fans_club_status delatan al fan
                    data = getattr(fans_club, 'data', None)
                    if getattr(fans_club, 'user_fans_club_status', 0) > 0:
                        es_vip = True
                    elif data and getattr(data, 'user_fans_club_status', 0) > 0:
                        es_vip = True
                        
                # Además los fans donadores siempre suben su ticket count total
                if not es_vip and getattr(event.user, 'fan_ticket_count', 0) > 0:
                    es_vip = True
            
            # 3. Respaldo: Buscar en la cadena de las medallas y badgeList crudo
            if not es_vip:
                badges_str = str(getattr(event.user, 'badges', '')).lower()
                if 'moderator' in badges_str or 'subscriber' in badges_str or 'fan' in badges_str or 'vip' in badges_str:
                    es_vip = True
                    
            # 4. Rastreo profundo de diccionario (Atrapa a fans ocultos como Jessus)
            if not es_vip:
                try:
                    ud = event.user.to_dict() if hasattr(event.user, "to_dict") else vars(event.user)
                    ud_str = str(ud)
                    if 'BADGE_SCENE_TYPE_FANS' in ud_str or 'fans_badge_icon' in ud_str:
                        es_vip = True
                        
                    # 5. Validar si el usuario es un FOLLOWER activo
                    if getattr(event.user, 'follow_role', 0) > 0:
                        es_vip = True
                        
                    follow_info = getattr(event.user, 'follow_info', None)
                    if follow_info and getattr(follow_info, 'follow_status', 0) > 0:
                        es_vip = True
                        
                    # Backup por si tiene el atributo 'is_follower' directamente
                    if getattr(event.user, 'is_follower', False):
                        es_vip = True
                except: pass

            # --- Ejecución ---
            if es_vip:
                # Anti-Spam / Anti-Backlog
                if audio_mgr.queue_textos_tts.qsize() < 2:
                    print(f"💬 [CHAT VIP] {event.user.nickname}: {mensaje}")
                    # Usamos a Dalia omitiendo el nickname como solicitaste antes
                    audio_mgr.queue_textos_tts.put({"texto": f"{mensaje}", "voz": "es-MX-DaliaNeural"})
                else:
                    print(f"⏳ [CHAT IGNORADO X SATURACIÓN] {event.user.nickname}: {mensaje}")
            else:
                # Los mortales solo se imprimen en consola para no saturar la voz
                print(f"💭 [CHAT] {event.user.nickname}: {mensaje}")
                try:
                    import json
                    ud = event.user.to_dict() if hasattr(event.user, "to_dict") else vars(event.user).copy()
                    
                    # Remover cosas enormes inútiles
                    for k in ['avatarThumb', 'avatarMedium', 'avatarLarge', 'profileImage']:
                        if k in ud: del ud[k]
                    if 'info' in ud and isinstance(ud['info'], dict):
                        for k in ['avatarThumb', 'avatarMedium', 'avatarLarge', 'profileImage']:
                            if k in ud['info']: del ud['info'][k]
                            
                    print(f"   🔍 [DEBUG VIP] Atributos ocultos de {event.user.nickname}:\n {json.dumps(ud, ensure_ascii=False, indent=2)}")
                except Exception as e:
                    print(f"   🔍 [DEBUG VIP] {event.user.nickname} obj: {e}")

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        if event.gift.streakable and not event.gift.streaking:
            mensaje = f"¡A la madre! Muchísimas gracias {event.user.nickname} por mandar {event.gift.count} {event.gift.name}!"
            audio_mgr.queue_textos_tts.put({"texto": mensaje, "voz": "es-MX-JorgeNeural"})
        elif not event.gift.streakable:
            mensaje = f"¡No te pases de lanza! {event.user.nickname} nos regaló un {event.gift.name} gigantesco. Gracias patrón."
            audio_mgr.queue_textos_tts.put({"texto": mensaje, "voz": "es-MX-JorgeNeural"})

    @client.on(FollowEvent)
    async def on_follow(event: FollowEvent):
        seguidores_nuevos.add(event.user.nickname)
        mensaje = f"¡Nuevo soldado en la base! Muchísimas gracias por el follow, {event.user.nickname}."
        audio_mgr.queue_textos_tts.put({"texto": mensaje, "voz": "es-MX-JorgeNeural"})
        
        # === DISPARO VISUAL ==================
        def disparar_alertas():
            import urllib.request
            from urllib.parse import quote
            try:
                # 1. Animación Arigato
                urllib.request.urlopen("http://localhost:8000/trigger-play/arigato.webm", timeout=2)
                
                # 2. Text PopUp HUD
                texto_seguro = quote(f"¡Gracias por el follow, {event.user.nickname}!")
                urllib.request.urlopen(f"http://localhost:8000/trigger-alert/{texto_seguro}", timeout=2)
            except Exception as e:
                print(f"Error lanzando alerta de follow: {e}")
                
        threading.Thread(target=disparar_alertas, daemon=True).start()

    def run_client():
        try:
            print(f"⏳ [TikTokLive] Intentando conectar al canal: @{tiktok_username}...")
            client.run()
        except Exception as e:
            print(f"❌ [TikTokLive] Error de conexión: {e}")

    # Ejecutar en un hilo demonio
    t = threading.Thread(target=run_client, daemon=True)
    t.start()
