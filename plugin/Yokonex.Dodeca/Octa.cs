using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private IHook<ScriptDelegate>? damage;
    private readonly Floof floofs=new();
    private void FloofPenalty(int count,string source,Balls triggered){
        if(count<=0)return;
        if((triggered&Balls.White)!=0)combat.PenaltyFrom("毛球球");
        if((triggered&Balls.Gold)!=0)combat.PenaltyFrom("金毛球球");
        if((triggered&Balls.Rainbow)!=0)combat.PenaltyFrom("彩虹毛球球");
        if((triggered&Balls.Moon)!=0)combat.PenaltyFrom("月光毛球球",triggered==Balls.Moon?count:1);
        Log($"Floof source={source} penalties={count}",false);
    }
    private bool inBattle,insideDamage;
    private long seenHp;
    private long MaxHp(){
        var stats=At(At(game.FindGlobalValue("playerStat"),0),0);
        long max=Number(At(stats,1)); // stat.none=0, stat.hp=1
        return max is >0 and <=999?max:seenHp;
    }
    private RValue* OnDamage(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var original=damage!.OriginalFunction;
        if(!inBattle || insideDamage || n<1 || a==null)return original(s,o,r,n,a);
        int effects=0,spellIndex=0;
        Balls selected=Balls.None;
        bool normalBoss=false,testing=false;
        long team=-1,source=-1,flags=-1;
        long before=0;
        try{
            if(Number(a[0])==0){
                effects=Effects();
                if(Number(At(game.FindGlobalValue("playerNum"),0))==1){
                    selected=Floof.Selected(library);testing=library.Active(Showcase.Key);
                }
            }
            if(HasNativeSources && s!=null && Number(a[0])==0){
                try{
                    spellIndex=SpellIndex(s);
                    if(spellTraces++<10)Log($"Spell check source={spellIndex} team={Number(game.FindValue(s,"teamId"))} hp={Hp()}",false);
                }catch(Exception ex){Log("Spell lookup "+ex.Message);}
            }
            if(spellIndex==0 && (effects&4)!=0 && ConvertEnrage(s,o,r,n,a,effects)){
                if(r!=null)*r=new RValue((effects&2)!=0?1.0:0.0);
                return r;
            }
            if(spellIndex>0 || testing || selected!=Balls.None || (effects&2)!=0 || (potions.TrackHp && Number(a[0])==0))before=Hp();
            if(spellIndex==0 && before>0 && s!=null && (selected!=Balls.None || potions.Pride)){
                team=Number(game.FindValue(s,"teamId"));
                source=Number(game.FindValue(s,"playerId"));
                flags=Number(game.FindValue(s,"damageFlags"));
                var script=game.FindValue(s,"actionScript");
                bool enrage=pulseScope!=null || patterns.ContainsKey(Number(script)) ||
                    (script!=null && (script->Type is RValueType.Ref or RValueType.String) &&
                     game.GetString(script).Contains("_enrage",StringComparison.Ordinal));
                normalBoss=Floof.NormalBoss(team,source,flags,enrage);
            }
        }catch(Exception ex){Log("Octa pre "+ex.GetType().Name);}
        if(before<=0)return original(s,o,r,n,a);
        if(spellIndex>0)return SpellDamage(s,o,r,n,a,spellIndex,before);
        insideDamage=true;
        try{
            var result=original(s,o,r,n,a);
            try{
                var hp=At(At(game.FindGlobalValue("playerHp"),0),0);
                if(hp==null || hp->Type!=RValueType.Real || !inBattle)return result;
                long after=Number(hp);
                if(after>=before)return result;
                seenHp=Math.Max(seenHp,before);
                long max=Math.Max(before,MaxHp());
                var triggered=floofs.Hit(selected,Number(game.FindGlobalValue("gametime")),before,after,normalBoss);
                bool immortal=(effects&2)!=0,white=(triggered&Balls.White)!=0;
                var outcome=Floof.Settle(triggered,before,after,max,immortal,testing);
                if(immortal || white || outcome.Revived){
                    hp->Real=outcome.Hp;
                    scanUntil=Environment.TickCount64+350;
                }
                PotionHit(before,outcome.Hp,outcome.Revived,normalBoss);
                if(triggered!=Balls.None)FloofPenalty(Floof.Count(triggered),$"boss {triggered} before={before} native={after} final={outcome.Hp} revive={outcome.Revived}",triggered);
                if(!normalBoss && (selected!=Balls.None || potions.Pride))
                    Log($"Ignored hit for Floof/Pride team={team} source={source} flags={flags}",false);
                if(immortal){
                    combat.OctaHit(outcome.Hp,outcome.Revived,(effects&1)!=0);
                    Log($"Octa before={before} native={after} final={outcome.Hp} max={max} revive={outcome.Revived}",false);
                }else if(testing && outcome.Revived){
                    if((effects&1)!=0)combat.OctaHit(outcome.Hp,true,true);
                    Log($"Showcase revive before={before} native={after} restored={outcome.Hp}",false);
                }else if(white && (effects&1)!=0)combat.Sample(outcome.Hp);
            }catch(Exception ex){Log("Octa post "+ex.GetType().Name);}
            return result;
        }finally{insideDamage=false;}
    }
}
