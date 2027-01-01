"""Generate the optional Rabbit & Steel ItemSheet. Run alongside loot_icons.py."""
import csv
from pathlib import Path

OUT=Path(__file__).with_name("YokonexLoot")
OUT.mkdir(exist_ok=True)
rows=[["spriteNumber",19],[]]
names=[["key","level","English","Japanese","Chinese"]]
descriptions=names.copy()
ini=[]

def item(key,name,en,desc,english,*,uses=1,**stats):
    key="it_yokonex_"+key
    rows.extend([[key,len(names)-1,"#D5AEFF"],[]])
    names.append([key,0,"Yokonex "+en,"Yokonex "+en,"役次元"+name])
    descriptions.append([key,0,english,english,desc])
    if uses>1:
        stats.update(showSqVar=1,lootHbDispType="cooldown" if key=="it_yokonex_necklace" else "varAm")
        trigger("onSquarePickup0","tcond_square_self")
        rows.extend([["quickPattern","tpat_hb_square_set_var","varIndex",0,"amount",uses],[]])
    ini.append("["+key+"]")
    for k,v in dict(type="loot",weaponType="loot",treasureType="all",**stats).items():
        ini.append(f'{k}="{v}"')
    ini.append("")
    return uses

def trigger(event,condition=None):
    rows.append(["trigger",event]+([condition] if condition else []))

def penalty():
    # The pickup count belongs to this square, so different items never share progress.
    rows.extend([["quickPattern","tpat_hb_flash_item_source","quiet",0],
                 ["condition","tcond_equal","r_playerId",0],["set","tset_debug",8735510+len(names)-1],[]])

def counted(event,selector=None,*,uses):
    trigger(event,selector)
    if uses>1:
        rows.extend([["quickPattern","tpat_hb_square_add_var","varIndex",0,"amount",-1],
                     ["condition","tcond_hb_check_square_var",0,0],
                     ["quickPattern","tpat_hb_square_set_var","varIndex",0,"amount",uses]])
    penalty()

def reduce_time(target,amount,*args,gcd=False):
    trigger("cdCalc2b")
    rows.extend([["target","ttrg_hotbarslots_self_"+target,*args],
        ["quickPattern","tpat_hb_add_"+("gcd" if gcd else "cooldown")+"_permanent","amount",-amount],[]])

for name,en,skill,zh,n in [("枪","Spear","primary","主",5),("匕首","Dagger","secondary","辅",3),
                           ("刀","Katana","special","特殊",1),("盾","Shield","defensive","防御",1)]:
    shield=skill=="defensive"
    effect="防御技能的冷却时间减少5秒。" if shield else zh+"技能伤害提升40%。"
    buff="Reduce Defensive cooldown by 5s." if shield else f"Your {skill.title()} deals 40% more damage."
    freq=f"每发动{n}次" if n>1 else "每次发动"
    remaining=item(skill,name,en,effect+"#"+freq+zh+"技能，受到一次惩罚。",
         buff+f"#Suffer a penalty every {n} {skill.title()} use(s).",uses=n,**({} if shield else {skill+"Mult":0.4}))
    if shield:reduce_time("weapontype",5000,4)
    counted("hotbarUsedProc","tcond_hb_"+skill,uses=remaining)

remaining=item("watch","怀表","Pocket Watch","所有技能的全局冷却时间减少0.3秒。#每发动10次技能，受到一次惩罚。",
     "Reduce all ability GCDs by 0.3s.#Suffer a penalty every 10 ability uses.",uses=10)
reduce_time("abilities",300,gcd=True)
counted("hotbarUsedProc","tcond_hb_self_weapon",uses=remaining)

remaining=item("cloak","披风","Cloak","显著加快移动速度。#你每移动20步，便受到一次惩罚。",
     "Significantly increases movement speed.#Suffer a penalty every 20 Rabbitleaps.",uses=20,charspeed=3)
counted("distanceTickBattle",uses=remaining)

remaining=item("hourglass","沙漏","Hourglass","所有战利品的冷却时间减少4秒。#每触发5次有冷却时间的战利品，受到一次惩罚。",
     "Reduce loot cooldowns by 4s.#Suffer a penalty every 5 loot cooldown activations.",uses=5)
reduce_time("loot",4000)
counted("cdLootProc","tcond_pl_self",uses=remaining)

remaining=item("necklace","项链","Necklace","运气会变得很好。#每隔[CD]，获得持续[HBSL]的[LUCKY]。#获得[LUCKY]时，或每触发10次几率效果，受到一次惩罚。",
     "You feel very lucky.#Gain [LUCKY] for [HBSL] every [CD].#Suffer a penalty on gaining [LUCKY] or every 10 chance procs.",
     uses=10,luck=0.15,hbsType="hbs_lucky",hbsLength=3000,
     cooldownType="time",cooldown=10000,hbInput="auto")
# A real auto loot cooldown starts with combat, and respects cooldown modifiers.
trigger("autoStart","tcond_hb_auto_pl")
rows.extend([["quickPattern","tpat_hb_run_cooldown"],[]])
trigger("hotbarUsed","tcond_hb_self")
rows.extend([["quickPattern","tpat_hb_run_cooldown"],
             ["target","ttrg_player_self"],["set","tset_hbs_def"],["attackPattern","ipat_apply_hbs_starflash"],[]])
# Only the actual buff grant/refresh flashes, never the cast as well.
for event in ("hbsCreated","hbsRefreshed"):
    trigger(event)
    rows.extend([["condition","tcond_equal","s_aflPlayerId","r_playerId"],
                 ["condition","tcond_equal","s_aflTeamId","r_teamId"],
                 ["condition","tcond_equal","s_statusId","r_hbsType"]])
    penalty()
counted("luckyProc","tcond_pl_self",uses=remaining)

# Native potion inventory handles purchases, slot replacement and regional expiry.
# Only owned potions announce themselves at the start of each battle.
def potion(key,name,en,desc,english,marker,color,*,event=None,selector=None):
    key="pt_yokonex_"+key
    rows.extend([[key,len(names)-1,color],[]])
    names.append([key,0,en,en,name])
    descriptions.append([key,0,english,english,desc])
    ini.extend(["["+key+"]",'type="potion"','weaponType="potion"','treasureType="potion"',""])
    if event=="luckyProc":ini.insert(-1,'luck="0.20"')
    if event:
        trigger(event,selector)
        rows.extend([["condition","tcond_equal","r_playerId",0],["set","tset_debug",marker+10],[]])
    trigger("battleStart2")
    rows.extend([["condition","tcond_equal","r_playerId",0],["set","tset_debug",marker],[]])

potion("greed","贪婪药水","Potion of Greed",
       "每场战斗结束时额外获得8金币，#并触发2次惩罚。持续到本区域结束。",
       "Gain 8 extra gold and trigger 2 penalties after each battle.#Lasts until the next area.",8735311,"#FFD35C")
potion("wrath","暴怒药水","Potion of Wrath",
       "所有伤害提高30%。每场战斗中，#每累计造成首领最大生命值33%的伤害，#触发1次惩罚。持续到本区域结束。",
       "Deal 30% more damage. Each battle, trigger a penalty for every#33% of a boss's max HP dealt. Lasts until the next area.",8735312,"#FF5840")
potion("gluttony","暴食药水","Potion of Gluttony",
       "战斗结束时回满生命。每累计恢复3点生命，#触发1次惩罚。不死魔锁复活按生命上限计。#持续到本区域结束。",
       "Heal to full after battle. Trigger 1 penalty per 3 HP restored.#Octa revivals count as max HP. Lasts until the next area.",8735313,"#FF993E")
potion("pride","傲慢药水","Potion of Pride",
       "每场战斗伤害提高80%，首次因首领普通攻击#掉血时失效，触发2次惩罚，此后每10秒触发1次。#持续到本区域结束。",
       "Deal 80% more damage until first damaged by a normal boss attack each battle.#Then trigger 2 penalties and 1 more every 10s. Lasts one area.",8735314,"#E0EBFF")
potion("lust","色域药水","Potion of Lust",
       "所有概率提高20个百分点。#每触发10次概率效果，触发1次惩罚。#持续到本区域结束。",
       "Gain 20 percentage points of luck. Trigger 1 penalty#every 10 chance procs. Lasts until the next area.",8735315,"#FF77D9",event="luckyProc",selector="tcond_pl_self")
potion("sloth","懒惰药水","Potion of Sloth",
       "站立不动时伤害提高60%，移动时失效。#每移动20步，触发1次惩罚。#持续到本区域结束。",
       "Deal 60% more damage while stationary. Trigger 1 penalty#every 20 Rabbitleaps. Lasts until the next area.",8735316,"#6CC9FF",event="distanceTickBattle")
potion("envy","嫉妒药水","Potion of Envy",
       "首领生命高于50%时，对其伤害提高60%，#此状态每累计10秒，触发1次惩罚。#持续到本区域结束。",
       "Deal 60% more damage to bosses above half HP.#Trigger 1 penalty per 10s above half. Lasts one area.",8735317,"#60F49A")

# Growth loot. Refresh the native sqVar0 on pickup, battle boundaries and changes.
def growth(index,key,name,en,desc,english,reward=None):
    item(key,name,en,desc,english,showSqVar=1,lootHbDispType="varAm")
    def refresh(event,code,condition=None):
        trigger(event,condition)
        rows.extend([["condition","tcond_equal","r_playerId",0],["set","tset_debug",8735400+code+index],
                     ["quickPattern","tpat_hb_square_set_var","varIndex",0,"amount",21000+index],[]])
    refresh("onSquarePickup0",0,"tcond_square_self")
    refresh("battleStart2",10)
    refresh("battleEnd4",20)
    if index==1:
        refresh("onSquarePickup2",30)
    if index==2:
        refresh("onGoldChange",30)
    if index==4:
        refresh("onLevelup",30)
    if reward:
        trigger("battleEnd1")
        if index==2:
            rows.extend([["condition","tcond_equal","r_playerId",0],["set","tset_debug",8735442],
                         ["quickPattern",reward[0],"amount",reward[1]],[]])
            return
        rows.extend([["condition","tcond_equal","r_playerId",0],["target","ttrg_player_self"],
                     ["attackPattern",reward[0],"amount",reward[1]],[]])

growth(1,"cauldron","魔药坩埚","Witch's Cauldron",
       "每购买一瓶药水，叠加1层。#每层使你造成的伤害提升8%。#购药叠层后，每有3层，受到一次惩罚。",
       "Gain a stack for each potion you buy.#Deal 8% more damage per stack.#After each purchase, suffer a penalty for every 3 stacks.")
growth(2,"bank","金兔存钱罐","Golden Bunny Bank",
       "战斗结束后，获得5枚金粒。#此时每持有40枚金粒，受到一次惩罚。#每花费20枚金粒，受到一次惩罚。",
       "Gain 5 gold after battle, then suffer a penalty for every 40 gold held.#Suffer a penalty for every 20 gold spent.",("tpat_player_add_gold",5))
growth(3,"banner","凯旋战旗","Victory Banner",
       "战斗结束后，叠加1层。#每层使你造成的伤害提升8%。#叠加后每有3层，受到一次惩罚。",
       "After battle, gain a stack, then suffer a penalty for every 3 stacks.#Deal 8% more damage per stack.")
growth(4,"journal","星羽笔记","Starfeather Journal",
       "战斗结束后，获得200点XP。#此时你的等级每有15级，受到一次惩罚。",
       "Gain 200 XP after battle, then suffer a penalty for every 15 levels.",("ipat_blue_rose",200))

for filename,records in dict(Items=rows,Names=names,Descriptions=descriptions,
        SheetList=[["Sheet Type","filename"],["NameSheet","Names"],["DescriptionSheet","Descriptions"],["ItemSheet","Items"]]).items():
    width=max(map(len,records))
    with (OUT/(filename+".csv")).open("w",encoding="utf8",newline="") as f:
        csv.writer(f).writerows(r+[""]*(width-len(r)) for r in records)
(OUT/"Items.ini").write_text("\n".join(ini),encoding="utf8")
