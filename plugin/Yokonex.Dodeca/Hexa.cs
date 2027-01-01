using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private IHook<ScriptDelegate>? enemyDamage;
    private readonly Dictionary<long,string> patterns=new();
    private readonly List<IHook<ScriptDelegate>> patternCallbacks=new();
    private string? pulseScope;
    private readonly EnrageWarnings warnings=new();
    private int traceHits,traceDamage;
    private void ResetWarnings(){
        warnings.Reset();
        traceHits=traceDamage=0;
    }
    private double EnemyHp(int i){
        var value=At(At(game.FindGlobalValue("playerHp"),1),i);
        return Numeric(value)?value->ToDouble():double.NaN;
    }
    private int OnlyEnemy(){
        var row=At(game.FindGlobalValue("playerHp"),1);
        int found=-1;
        for(int k=0;k<Math.Min(Count(row),256);k++){
            if(k==fishSlot || !(EnemyHp(k)>0))continue;
            if(found>=0)return -1;
            found=k;
        }
        return found;
    }
    private void WatchEnrage(string signal){
        if(game.ScriptFindId(signal)<100000)return;
        IHook<ScriptDelegate>? hook=null;
        RValue* OnSignal(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
            try{
                if(signal is "scrbp_boss_heal" or "scrdt_encounter")ResetWarnings();
                else if(inBattle && (Effects()&4)!=0){
                    long source=s==null?-1:Number(game.FindValue(s,"playerId"));
                    int index=source is >=0 and <=255 && EnemyHp((int)source)>0?(int)source:OnlyEnemy();
                    if(warnings.Mark(index) || index<0)Log($"Hexa warning={signal} source={source} matched={index}",false);
                }
            }catch(Exception ex){Log("Warning "+ex.GetType().Name);}
            return hook!.OriginalFunction(s,o,r,n,a);
        }
        Register(signal,OnSignal,out hook);
        if(hook!=null)patternCallbacks.Add(hook);
    }
    private void InitHexa(){
        Register("scr_pattern_deal_damage_enemy_subtract",OnEnemyDamage,out enemyDamage);
        foreach(string signal in new[]{"scrbp_make_warning_enrage","scrbp_make_warning_enrage_burst",
            "scrbp_make_warning_enrage_burst_ext","scrbp_warning_msg_enrage","scrbp_boss_heal","scrdt_encounter"})
            WatchEnrage(signal);
        string[] names=[
            "bp_enrage","bp_enrage_activate","bp_enrage_single","bp_enrage_single_pos","bp_enrage_star",
            "bp_mouse_paladin1_enrage_activate","bp_sanct_owl1_enrage_pt2","bp_wolf_steeltooth_faceoff_enrage",
            "scrbp_trigger_enrage"
        ];
        string[] bosses=["aurum_blackcat","bird_valedictorian","depths_hound","dragon_mythril",
            "frog_idol","heart_witch","mouse_paladin","rabbit_queen","sanct_flower","sanct_owl",
            "wolf_snowfur","wolf_steeltooth"];
        foreach(string name in names.Concat(bosses.SelectMany(b=>new[]{"bp_"+b+"0_enrage","bp_"+b+"1_enrage"}))){
            long id=game.ScriptFindId(name);
            if(id<100000 || !patterns.TryAdd(id,name))continue;
            // Some attacks use script references rather than numeric actionScript IDs.
            IHook<ScriptDelegate>? handle=null;
            RValue* Run(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
                string? previous=pulseScope;
                pulseScope=name;
                try{return handle!.OriginalFunction(s,o,r,n,a);}
                finally{pulseScope=previous;}
            }
            Register(name,Run,out handle);
            if(handle!=null)patternCallbacks.Add(handle);
        }
        Log($"Hexa patterns={patterns.Count} callbacks={patternCallbacks.Count}");
    }
    private RValue* OnEnemyDamage(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var original=enemyDamage!.OriginalFunction;
        bool apply=false,player=false;
        double bossMax=0,scaled=0,initial=double.NaN,raw=0;
        int targetIndex=-1;
        Source kind=Source.Other;
        if((!inBattle && !meter.Active) || a==null || n<3 || Number(a[0])!=1 || !Numeric(a[2]))
            return original(s,o,r,n,a);
        try{
            raw=a[2]->ToDouble();
            scaled=raw;
            targetIndex=(int)Number(a[1]);
            if(s!=null){
                long team=Number(game.FindValue(s,"teamId"));
                long pid=Number(game.FindValue(s,"playerId"));
                long owner=Number(game.FindValue(s,"afflTeamId"));
                var bar=game.FindValue(s,"hbId");
                long hb=Number(bar);
                player=team==0 || (owner==0 && hb<0) || (team<0 && pid==0 && hb>=0);
                if(targetIndex!=fishSlot && player && raw>0 && (potions.Wrath || potions.Envy))bossMax=BossMax(targetIndex);
                scaled=PotionScale(HexaRule.Outgoing(raw,inBattle?Effects():0,player),player,bossMax>0?EnemyHp(targetIndex):0,bossMax);
                apply=scaled!=raw && double.IsFinite(scaled);
                kind=DamageMeter.Classify(Numeric(bar)?hb:-2,player,hb<0 && Number(game.FindValue(s,"statusId"))>=0);
            }
            if(raw>0 && (meter.Active || targetIndex==fishSlot))initial=EnemyHp(targetIndex);
        }catch(Exception ex){Log("Outgoing "+ex.GetType().Name);}
        var saved=a[2];
        RValue amount=new(scaled);
        if(apply)a[2]=&amount;
        RValue* result;
        try{result=original(s,o,r,n,a);}
        finally{if(apply)a[2]=saved;}
        if(inBattle && raw>0 && targetIndex>=0 && targetIndex!=fishSlot && s!=null && (fish!=null || haveMinion)){
            try{CleanupAdds(s);}catch(Exception ex){Log("Add cleanup "+ex.Message);}
        }
        if(double.IsFinite(initial)){
            try{
                double after=EnemyHp(targetIndex);
                if(fishSlot>=0 && targetIndex==fishSlot && (after<=0 || LiveFish()!=null)){
                    if(initial>after)Log($"NativeFish damage={initial-after} source={kind} hp={after} focused={fishFocused}",false);
                    if(after<=0 && fish?.Body is {} body)body.Hp=0;
                    return result;
                }
                meter.Add(kind,initial,after,raw,scaled,player);
                if(bossMax>0)WrathDamage(targetIndex,bossMax,initial,after);
                if(meter.Hits>0 && meter.Hits%50==0 && initial>after)Log(meter.Report(),false);
                if(traceDamage++<12)
                    Log($"Meter target={targetIndex} source={kind} raw={raw} scaled={scaled} before={initial} after={after} loss={initial-after}",false);
            }catch(Exception ex){Log("Damage check "+ex.GetType().Name);}
        }
        return result;
    }
    private bool ConvertEnrage(CInstance* s,CInstance* o,RValue* r,int n,RValue** a,int effects){
        if(s==null || enemyDamage==null)return false;
        var script=game.FindValue(s,"actionScript");
        long action=Number(script);
        long flags=Number(game.FindValue(s,"damageFlags"));
        long source=Number(game.FindValue(s,"playerId"));
        string? name=pulseScope??patterns.GetValueOrDefault(action);
        if(source is <0 or >255)return false;
        string reference="";
        if(name==null && script!=null && script->Type is RValueType.Ref or RValueType.String){
            reference=game.GetString(script);
            foreach(var known in patterns.Values){
                if(reference==known || reference=="gml_Script_"+known || reference.EndsWith(" "+known,StringComparison.Ordinal)){
                    name=known;break;
                }
            }
        }
        if(name==null && warnings.Matches((int)source,flags))name="deferred_enrage";
        bool explicitPulse=name is "bp_enrage_single" or "bp_enrage_single_pos" or "bp_enrage_activate" or "scrbp_trigger_enrage";
        if(traceHits++<24 || (flags>=0 && (flags&4)!=0))
            Log($"Hexa incoming pattern={name??"-"} action={action} kind={Describe(script)} ref={reference} flags={flags} source={source}",false);
        if(!HexaRule.Convert(effects,name!=null,flags,explicitPulse) || source is <0 or >255)return false;
        int index=(int)source;
        var health=At(At(game.FindGlobalValue("playerHp"),1),index);
        var hp=At(At(game.FindGlobalValue("playerHp"),0),0);
        if(!Numeric(health) || health->ToDouble()<=0 || hp==null || hp->Type!=RValueType.Real || hp->Real<=0)return false;
        double bossBefore=health->ToDouble();
        double max=BossMax(index);
        if(!double.IsFinite(max) || max<=0)return false;
        seenHp=Math.Max(seenHp,Number(hp));
        long hpBefore=Number(hp);
        var outcome=HexaRule.Pulse(max,hpBefore,MaxHp(),effects);
        // Call the native HP subtraction directly, bypassing outgoing modifiers.
        RValue team=new(1.0),boss=new((double)index),amount=new(PotionScale(outcome.BossCost,true,bossBefore,max)),result=default;
        RValue** args=stackalloc RValue*[3];args[0]=&team;args[1]=&boss;args[2]=&amount;
        try{
            if((effects&2)!=0){
                // Allow normal hit effects once. Skip the Octa multiplier and set the
                // linked pulse result before the frame sampler can count the hit again.
                insideDamage=true;
                try{damage!.OriginalFunction(s,o,r,n,a);}
                finally{insideDamage=false;}
                var live=At(At(game.FindGlobalValue("playerHp"),0),0);
                if(live!=null && live->Type==RValueType.Real){
                    live->Real=outcome.Hp;
                    PotionHit(hpBefore,outcome.Hp,outcome.Revived,false);
                }
            }
            bossBefore=EnemyHp(index);
            enemyDamage.OriginalFunction(s,o,&result,3,args);
            meter.Add(Source.Enrage,bossBefore,EnemyHp(index));
            CleanupAdds(s);
            if(potions.Wrath)WrathDamage(index,max,bossBefore,EnemyHp(index));
            combat.Enrage();
            if((effects&2)!=0){
                scanUntil=Environment.TickCount64+350;
                combat.OctaHit(outcome.Hp,outcome.Revived,(effects&1)!=0);
            }
            Log($"Enrage {name} boss={index} max={max} cost={amount.Real} actual={bossBefore-EnemyHp(index)} hp={outcome.Hp} revive={outcome.Revived}",false);
        }catch(Exception ex){Log("Enrage "+ex.GetType().Name);}
        return true;
    }
}
