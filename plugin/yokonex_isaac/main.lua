local mod = RegisterMod("Yokonex Isaac Link", 1)
local C, D, V, U, A = ModCallbacks, DamageFlag, PickupVariant, UseFlag, ActiveSlot
local game = Game()
local pending, queued, dead, machine
local doorFrames = 0
local esau, white, ghost, previous = 0, 0, nil, nil
local candidates, actions, used = {}, {}, {}
local room, level, running = false, false, false

local function emit(event)
    Isaac.DebugString("[YokonexIsaac:v1] " .. event)
end

local function mine(entity)
    local p = Isaac.GetPlayer(0)
    return entity and p and GetPtrHash(entity) == GetPtrHash(p)
end

local function health(p)
    return p:GetHearts() + p:GetSoulHearts() + p:GetBoneHearts() + p:GetEternalHearts()
end

local function stopGhost()
    if ghost then emit("ENDGHOST") end
    esau, white, ghost, previous = 0, 0, nil, nil
end

local function contact(other)
    if not running or not other then return end
    if other.Type == EntityType.ENTITY_DARK_ESAU and other.Variant == 0 then
        esau = 6
    elseif other.Type == EntityType.ENTITY_FIREPLACE and other.Variant == 4 then
        white, esau = 12, 0
    end
end

local function updateGhost(p)
    if dead or level then stopGhost() end
    local kind = p:GetPlayerType()
    if not dead and not level and kind == PlayerType.PLAYER_JACOB2_B then
        if ghost then
            ghost = ghost + 1
            if ghost == 90 then emit("GHOST"); ghost = 0 end
        elseif previous == PlayerType.PLAYER_JACOB_B and esau > 0 and white == 0 then
            ghost = 0
        end
    elseif ghost then
        stopGhost()
    end
    previous = kind
    esau, white = math.max(0, esau-1), math.max(0, white-1)
end

local function reset()
    stopGhost()
    doorFrames = 0
    pending, queued, dead, machine = nil, nil, false, false
    candidates, actions, used = {}, {}, {}
    room, level = false, false
end

mod:AddCallback(C.MC_POST_GAME_STARTED, function(_, continued)
    reset()
    running, level = true, not continued
    emit("START")
end)

mod:AddCallback(C.MC_PRE_GAME_EXIT, function()
    running = false
    reset()
end)

-- 游戏先回调新房间再回调新层，等更新时合并为一次换层。
mod:AddCallback(C.MC_POST_NEW_ROOM, function()
    room, candidates = true, {}
end)
mod:AddCallback(C.MC_POST_NEW_LEVEL, function() level = true end)

-- 部分卖血伤害的来源是玩家自身，保留本次更新内的机器碰撞作为辅助证据。
local function bloodSlot(t, v)
    return t == EntityType.ENTITY_SLOT and (v == 2 or v == 5 or v == 15)
end
mod:AddCallback(C.MC_PRE_PLAYER_COLLISION, function(_, p, other)
    if mine(p) then contact(other) end
    if mine(p) and bloodSlot(other.Type, other.Variant) then machine = true end
end)

mod:AddCallback(C.MC_PRE_NPC_COLLISION, function(_, npc, other)
    if mine(other) then contact(npc) end
end, EntityType.ENTITY_DARK_ESAU)

local function damageKind(flags, source)
    if (flags & (D.DAMAGE_IV_BAG | D.DAMAGE_DEVIL | D.DAMAGE_CHEST | D.DAMAGE_CURSED_DOOR)) ~= 0
        or (source and bloodSlot(source.Type, source.Variant)) then return "COST" end
    if (flags & D.DAMAGE_SPIKES) ~= 0 and game:GetRoom():GetType() == RoomType.ROOM_SACRIFICE then
        return "COST"
    end
    if machine and (flags & D.DAMAGE_NO_PENALTIES) ~= 0
        and (not source or source.Type == 0 or source.Type == EntityType.ENTITY_PLAYER) then return "COST" end
    if (flags & D.DAMAGE_RED_HEARTS) ~= 0 and
        (machine or (flags & D.DAMAGE_NO_PENALTIES) ~= 0 or (source and source.Type == EntityType.ENTITY_PLAYER)) then
        return "COST"
    end
    return "DAMAGED"
end

mod:AddCallback(C.MC_ENTITY_TAKE_DMG, function(_, entity, amount, flags, source)
    if mine(entity) then contact(source) end
    if not running or amount <= 0 or (flags & D.DAMAGE_FAKE) ~= 0 or not mine(entity) then return end
    local p = Isaac.GetPlayer(0)
    if not p:IsDead() and not pending then
        pending = {before = health(p), kind = damageKind(flags, source),
            door = (flags & D.DAMAGE_CURSED_DOOR) ~= 0}
        if p:HasCollectible(CollectibleType.COLLECTIBLE_SCAPULAR) then
            pending.soul = p:GetSoulHearts()
            pending.red = p:GetHearts()
            pending.cooldown = p:GetDamageCooldown()
            pending.amount = amount
        end
    end
end, EntityType.ENTITY_PLAYER)

-- 只跟踪能直接拿走的物品。即爆炸弹是危险实体，不当作补给。
local drops = {}
for _, v in ipairs({V.PICKUP_HEART, V.PICKUP_COIN, V.PICKUP_KEY, V.PICKUP_BOMB,
    V.PICKUP_THROWABLEBOMB, V.PICKUP_POOP, V.PICKUP_GRAB_BAG, V.PICKUP_PILL,
    V.PICKUP_LIL_BATTERY, V.PICKUP_TAROTCARD, V.PICKUP_TRINKET}) do drops[v] = true end

local function lifting(p)
    local item = p.QueuedItem and p.QueuedItem.Item
    if item then return item.ID end
end

mod:AddCallback(C.MC_PRE_PICKUP_COLLISION, function(_, pickup, collider)
    if not running or not mine(collider) or pickup.Wait > 0 then return end
    local v, sub = pickup.Variant, pickup.SubType
    local pedestal = v == V.PICKUP_COLLECTIBLE
    if pedestal and sub <= 0 then return end
    if not pedestal and not drops[v] then return end
    if v == V.PICKUP_BOMB and (sub == BombSubType.BOMB_TROLL or sub == BombSubType.BOMB_SUPERTROLL
        or sub == BombSubType.BOMB_GOLDENTROLL) then return end
    if pickup:GetSprite():IsPlaying("Collect") then return end
    local id = GetPtrHash(pickup)
    if candidates[id] then return end
    local p = Isaac.GetPlayer(0)
    -- 结算后价格可能清零。提前保存商店标记和价格，覆盖心价、金币、游魂免费交易。
    local sale = pickup:IsShopItem() or pickup.Price ~= 0
    candidates[id] = {ptr = EntityPtr(pickup), sub = sub, touched = pickup.Touched,
        lifting = lifting(p), pedestal = pedestal, sale = sale,
        coins = p:GetNumCoins(), price = pickup.Price}
end)

local function confirmPickups(p)
    local trades, other = 0, {}
    for _, c in pairs(candidates) do
        local entity = c.ptr.Ref
        local item = entity and entity:ToPickup()
        local gone = not item or not item:Exists()
        local taken = not gone and (item:GetSprite():IsPlaying("Collect") or
            (not c.touched and item.Touched) or item:IsDead())
        if c.pedestal then
            taken = taken or (lifting(p) == c.sub and c.lifting ~= c.sub)
                or (not gone and item.SubType ~= c.sub)
        end
        -- 碰到买不起的商品、满血时碰到红心均不算拾取。
        if gone and not c.pedestal then taken = true end
        if gone and c.price > 0 and p:GetNumCoins() < c.coins then taken = true end
        if taken then
            if c.sale then trades = trades + 1
            else other[#other+1] = c.pedestal and "ITEM" or "DROP" end
        end
    end
    candidates = {}
    -- 同一商品只发送交易；同帧其他独立拾取排在交易之后。
    for _ = 1, trades do emit("TRADE") end
    for _, tag in ipairs(other) do emit(tag) end
    return trades > 0
end

local function use(tag, p, flags)
    if not running or not mine(p) or used[tag] then return end
    if ((flags or 0) & (U.USE_CARBATTERY | U.USE_MIMIC | U.USE_VOID)) ~= 0 then return end
    used[tag] = true
    actions[#actions+1] = tag
end

mod:AddCallback(C.MC_USE_ITEM, function(_, _, _, p, flags, slot)
    if slot == A.SLOT_POCKET or slot == A.SLOT_POCKET2 or slot == A.SLOT_SECONDARY then
        use("POCKET", p, flags)
    elseif slot == A.SLOT_PRIMARY then use("ACTIVE", p, flags) end
end)
local function consumable(_, _, p, flags) use("CONSUMABLE", p, flags) end
mod:AddCallback(C.MC_USE_CARD, consumable)
mod:AddCallback(C.MC_USE_PILL, consumable)

-- 按爆炸特效而非炸弹消失判断，兼容即爆炸弹和玩家炸弹。
mod:AddCallback(C.MC_POST_EFFECT_INIT, function(_, effect)
    if running and effect.Variant == EffectVariant.BOMB_EXPLOSION then
        actions[#actions+1] = "BOMB"
    end
end, EffectVariant.BOMB_EXPLOSION)

-- Boss 的普通、快踩动画以 Shoot 标记落地，卡牌等特效没有标记。
local impacts = {Stomp=27, QuickStompBegin=27, QuickStomp=7, QuickStompEnd=7}
local function stomp(_, e)
    if not running then return end
    if e.Type == EntityType.ENTITY_MOM and e.Variant ~= 10 then return end
    local sprite, data = e:GetSprite(), e:GetData()
    local anim, frame = sprite:GetAnimation(), sprite:GetFrame()
    local mark = impacts[anim]
    local last = data.yokonexStomp
    if not last or last.anim ~= anim or frame < last.frame then
        last = {anim=anim, frame=-1}
        data.yokonexStomp = last
    end
    if mark and not last.sent and ((e.Type == EntityType.ENTITY_MOM and sprite:IsEventTriggered("Shoot"))
        or (last.frame < mark and frame >= mark and (last.frame >= 0 or frame == mark))) then
        last.sent = true
        actions[#actions+1] = "STOMP"
    end
    last.frame = frame
end
mod:AddCallback(C.MC_NPC_UPDATE, stomp, EntityType.ENTITY_MOM)
mod:AddCallback(C.MC_POST_EFFECT_UPDATE, stomp, EffectVariant.MOM_FOOT_STOMP)

-- 肩衣在剩半心时补一魂心，可能抵消扣血，甚至令结算后的总血量反而增加。
local function damageConfirmed(p, hit)
    if health(p) < hit.before then return true end
    if not hit.soul then return false end
    local red, soul = p:GetHearts(), p:GetSoulHearts()
    if red + soul ~= 3 or soul < 2 then return false end
    local lost = hit.red + hit.soul - 1
    if lost <= 0 or lost ~= hit.amount then return false end
    if red < hit.red or soul > hit.soul then return true end
    -- 纯魂心受整心伤害时数量可能完全不变，额外要求出现受伤冷却。
    return lost == 2 and p:GetDamageCooldown() > hit.cooldown
end

local function checkDeath(nowDead)
    if nowDead and not dead then emit("DIED") end
    dead = nowDead
end

mod:AddCallback(C.MC_POST_UPDATE, function()
    if not running then return end
    local p = Isaac.GetPlayer(0)
    if not p then return end
    checkDeath(p:IsDead())
    updateGhost(p)
    local traded = confirmPickups(p)
    -- 延后一帧判定致命伤，支付心价的交易不重复报告运营伤害。
    if queued and not dead then emit(queued) end
    queued = nil
    if pending and not dead and damageConfirmed(p, pending) and not (traded and pending.kind == "COST") then
        queued = pending.kind
        -- 刺门扣血可能先于切房。仅合并下一次过门，未实际扣血时不抑制进房。
        if pending.door then doorFrames = 30 end
    end
    pending, machine = nil, false
    for _, tag in ipairs(actions) do emit(tag) end
    actions, used = {}, {}
    if level then
        emit("LEVEL")
    elseif room and not dead and doorFrames == 0 then
        -- 无怪房首次进入也可能已清场，是否回访只看首次访问标记。
        if game:GetRoom():IsFirstVisit() then emit("ROOM") end
    end
    if room or level then doorFrames = 0
    elseif doorFrames > 0 then doorFrames = doorFrames - 1 end
    level, room = false, false
end)

mod:AddCallback(C.MC_POST_GAME_END, function(_, gameOver)
    if running and gameOver then checkDeath(true) end
    running = false
    reset()
end)
emit("READY")
