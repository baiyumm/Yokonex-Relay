"""Replay generated trigger rows against the documented square variables."""
from pathlib import Path
import csv,collections
root=Path(__file__).resolve().parents[1]/"YokonexLoot"
rules=collections.defaultdict(list)
for op,fn,*args in csv.reader((root/"Items.csv").open(encoding="utf8")):
    if op.startswith("pt_yokonex_"):key=op[11:]
    elif op.startswith("it_yokonex_"):key=op[11:]
    elif op=="trigger":rule=rules[key,fn,args[0]]=[]
    elif op and op!="spriteNumber":rule.append((fn,args))
import configparser
stats=configparser.ConfigParser()
stats.read(root/"Items.ini")
counts=collections.Counter()
flashes=collections.Counter()
timers=collections.Counter()
def fire(k,event,selector="",**params):
    values=dict(r_playerId=0,r_teamId=0,r_hbsType=123,**{})
    values.update(params)
    for fn,a in rules[k,event,selector]:
        if fn=="ttrg_hotbarslot_self" or fn in ("ttrg_player_self","tset_hbs_def"):continue
        if fn=="tcond_equal":
            if str(values.get(a[0],a[0]))!=str(values.get(a[1],a[1])):return 0
        elif fn=="tpat_hb_square_add_var":counts[k,a[1]]+=int(a[3])
        elif fn=="tpat_hb_square_set_var":counts[k,a[1]]=int(a[3])
        elif fn=="tcond_hb_check_square_var":
            if counts[k,a[0]]!=int(a[1]):return 0
        elif fn=="tpat_hb_flash_item_source":
            assert a[:2]==["quiet","0"]
            flashes[k]+=1
        elif fn=="tpat_hb_run_cooldown":timers[k]+=1
        elif fn=="tset_debug":
            assert int(a[0])==8735511+("primary","secondary","special","defensive","watch","cloak","hourglass","necklace").index(k)
            return 1
        elif fn=="ipat_apply_hbs_starflash":return 2
        else:raise ValueError(fn)
    return 0
for item,n in zip(("primary","secondary","special","defensive","watch","cloak","hourglass","necklace"),(5,3,1,1,10,20,5,10)):
    event,sel={"cloak":("distanceTickBattle",""),"hourglass":("cdLootProc","tcond_pl_self"),"necklace":("luckyProc","tcond_pl_self")}.get(item,("hotbarUsedProc","tcond_hb_"+("self_weapon" if item=="watch" else item)))
    entry=stats["it_yokonex_"+item]
    if n>1:
        assert entry["showSqVar"]=='"1"'
        assert entry["lootHbDispType"]==('"cooldown"' if item=="necklace" else '"varAm"')
        fire(item,"onSquarePickup0","tcond_square_self")
        assert counts[item,"0"]==n
    for i in range(1,n*3+1):
        assert fire(item,event,sel)==int(i%n==0),(item,i)
        assert flashes[item]==i//n
        if n>1:assert counts[item,"0"]==n-i%n
entry=stats["it_yokonex_necklace"]
assert entry["hbInput"]=='"auto"' and entry["cooldown"]=='"10000"' and entry["hbsLength"]=='"3000"'
fire("necklace","autoStart","tcond_hb_auto_pl")
assert timers["necklace"]==1
fire("necklace","luckyProc","tcond_pl_self")
assert fire("necklace","hotbarUsed","tcond_hb_self")==2
assert timers["necklace"]==2 and flashes["necklace"]==3
for ev in ["hbsCreated","hbsRefreshed"]:
    for status,player,team in [(123,0,0),(123,1,0),(456,0,0),(123,0,1)]:
        assert fire("necklace",ev,s_statusId=status,s_aflPlayerId=player,s_aflTeamId=team)==int((status,player,team)==(123,0,0))
assert counts["necklace","0"]==9 and flashes["necklace"]==5
for item,target,ms in [("defensive","weapontype",-5000),("watch","abilities",-300),("hourglass","loot",-4000)]:
    apply,change=rules[item,"cdCalc2b",""]
    assert apply[0]=="ttrg_hotbarslots_self_"+target and int(change[1][1])==ms
    if item=="defensive":assert apply[1][0]=="4"
print("8 loot triggers, 3 cooldown modifiers, remaining counts, flashes, cooldown restarts, owner/status filters OK")


for j,k in enumerate(("greed","wrath","gluttony","pride","lust","sloth","envy")):
    marker=str(8735311+j)
    entry=stats["pt_yokonex_"+k]
    assert all(entry[prop]=='"potion"' for prop in ("type","weaponType","treasureType"))
    cond,emit=rules[k,"battleStart2",""]
    assert cond[0]=="tcond_equal" and cond[1][:2]==["r_playerId","0"]
    assert emit[0]=="tset_debug" and emit[1][0]==marker
assert stats["pt_yokonex_lust"]["luck"]=='"0.20"'
for k,event,sel,tag in [("lust","luckyProc","tcond_pl_self","8735325"),("sloth","distanceTickBattle","","8735326")]:
    assert rules[k,event,sel][-1][1][0]==tag
print("7 native potion rows, single-player checks and battle markers OK")

for i,k in enumerate(("cauldron","bank","banner","journal"),1):
    entry=stats["it_yokonex_"+k]
    assert entry["showSqVar"]=='"1"' and entry["lootHbDispType"]=='"varAm"'
    events=["onSquarePickup0","battleStart2","battleEnd4"]
    if i!=3:events.append({1:"onSquarePickup2",2:"onGoldChange",4:"onLevelup"}[i])
    for phase,ev in enumerate(events):
        cond,marker,counter=rules[k,ev,"tcond_square_self" if phase==0 else ""]
        assert cond[0]=="tcond_equal" and cond[1][:2]==["r_playerId","0"]
        assert marker[0]=="tset_debug" and marker[1][0]==str(8735400+phase*10+i)
        assert counter[0]=="tpat_hb_square_set_var" and counter[1][:4]==["varIndex","0","amount",str(21000+i)]
for k,pattern,amount in [("journal","ipat_blue_rose","200")]:
    owner,target,reward=rules[k,"battleEnd1",""]
    assert owner[0]=="tcond_equal" and target[0]=="ttrg_player_self" and reward[0]==pattern and reward[1][:2]==["amount",amount]
owner,marker,reward=rules["bank","battleEnd1",""]
assert owner[0]=="tcond_equal" and marker[1][0]=="8735442" and reward[0]=="tpat_player_add_gold" and reward[1][:2]==["amount","5"]
assert len(stats.sections())==19
print("4 growth items, 15 triggers, native counters and rewards OK")
