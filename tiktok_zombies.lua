-- Configuración: Lista de IDs de tus Zombies de la Workshop
local NPC_CLASES = {
    "npc_vj_zss_burnzie",
    "npc_vj_zss_crabless_fast",
    "npc_vj_zss_crabless_poison",
    "npc_vj_zss_crabless_slow",
    "npc_vj_zss_crabless_torso",
    "npc_vj_zss_crabless_zombine",
    "npc_vj_zss_draggy",
    "npc_vj_zss_fast"
}

if SERVER then
    -- Función maestra para spawnear un zombie aleatorio
    local function SpawnRandomZombie(nombre_jugador, tipo_zombie)
        local ply = player.GetAll()[1]
        if not IsValid(ply) then return end
        
        local tr = ply:GetEyeTrace()
        local spawnPos = tr.HitPos
        
        local clase_elegida = ""
        if tipo_zombie == "basic" then
            clase_elegida = "npc_vj_zss_crabless_slow" -- Zombie lento básico pero asegurando VJ Base
        else
            clase_elegida = NPC_CLASES[math.random(1, #NPC_CLASES)]
        end
        
        local enemigo = ents.Create(clase_elegida)
        if IsValid(enemigo) then
            enemigo:SetPos(spawnPos + Vector(0,0,50)) -- Más altura para evitar que se queden atorados
            enemigo:Spawn()
            
            -- Si es invocado manualmente, le ponemos de nombre "El Creador"
            local name_tag = nombre_jugador or "El Creador"
            enemigo:SetNWString("TikTokName", name_tag)
        end
    end

    -- 1. Invocación automática por servidor local de Lilfy (Versión de Archivo Físico)
    -- Esto salta por completo CUALQUIER BLOQUEO DE RED que Steam y Windows tengan activo.
    timer.Create("PollTikTokZombies", 1.0, 0, function()
        local contenido = file.Read("lilfy_zombies.txt", "DATA")
        
        if contenido and contenido ~= "" then
            local nombres = util.JSONToTable(contenido)
            
            -- Si la conversión fue exitosa (el archivo no estaba a medio escribir por Python)
            if nombres then
                for _, item in ipairs(nombres) do
                    local username = ""
                    local ztype = "advanced"
                    
                    if type(item) == "table" then
                        username = item.name or "Anónimo"
                        ztype = item.type or "advanced"
                    else
                        username = tostring(item)
                    end
                    
                    SpawnRandomZombie(username, ztype)
                end
                
                -- Borramos el archivo del disco. Esto es la señal para Python de que
                -- ya nos comimos los zombies y puede escribir el siguiente paquete.
                file.Delete("lilfy_zombies.txt")
            end
        end
    end)
    
    -- 2. Invocación manual por consola / teclado
    concommand.Add("spawn_tiktok_zombie", function(ply, cmd, args)
        SpawnRandomZombie("Modo Manual")
        print("¡Zombie Random Spawneado Manualmente!")
    end)
end

if CLIENT then
    surface.CreateFont("TikTokZombieFont", {
        font = "Coolvetica",
        size = 80,
        weight = 1000,
    })

    hook.Add("PostDrawOpaqueRenderables", "DrawZombieNames", function()
        -- Buscamos a TODOS los entes del mapa y vemos si tienen el sello de TikTok
        for _, ent in ipairs(ents.GetAll()) do
            local name = ent:GetNWString("TikTokName", "")
            if name != "" then
                local pos = ent:GetPos() + Vector(0, 0, 90) -- Altura del nombre (90 unidades arriba)
                local ang = LocalPlayer():EyeAngles()
                ang:RotateAroundAxis(ang:Forward(), 90)
                ang:RotateAroundAxis(ang:Right(), 90)
                
                cam.Start3D2D(pos, ang, 0.1)
                    draw.SimpleTextOutlined(name, "TikTokZombieFont", 0, 0, Color(255, 30, 30), TEXT_ALIGN_CENTER, TEXT_ALIGN_CENTER, 3, Color(0,0,0))
                cam.End3D2D()
            end
        end
    end)
end
