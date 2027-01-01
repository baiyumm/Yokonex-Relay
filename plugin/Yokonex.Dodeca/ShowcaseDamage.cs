using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    // Pattern-local vars survive delayed collisions. Never infer ownership from the
    // boss id, script name, or current slide: native attacks can share all three.
    private const string SpellSource="yokonexSpellSource";
    private IHook<ScriptDelegate>? spellSpawn,spellReact;
    private int spellChild,spellTraces;
    private long spellBefore;
    private bool spellConnected;

    private void InitSpellDamage(){
        Register("scrbp_add_pattern_pos",OnSpellSpawn,out spellSpawn);
        Register("scr_char_get_hit_ally",OnSpellReact,out spellReact);
        Log($"Spell hooks spawn={spellSpawn!=null} react={spellReact!=null}",false);
    }
    private bool HasNativeSources=>inBattle && (DemoActive || nativeAttacks.Count>0);
    private int SpellIndex(CInstance* pattern){
        if(pattern==null || !HasNativeSources || Number(game.FindValue(pattern,"teamId"))!=1 ||
           game.FindValue(pattern,"vars")==null)return 0;
        var value=game.ExecuteScript("sbgv",pattern,pattern,[Label(SpellSource),0.0]);
        int source=Showcase.Decode(value?.ToDouble(0)??0,demoGeneration,65535);
        if(source<=DemoPattern.All.Length)return DemoActive?source:0;
        return nativeAttacks.ContainsKey(source)?source:0;
    }
    // scrbp_add_pattern_pos initializes and updates a child synchronously.
    // Capture the actual parent, including for delayed chains outside DemoCast.
    private RValue* OnSpellSpawn(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var original=spellSpawn!.OriginalFunction;
        if(!HasNativeSources)return original(s,o,r,n,a);
        int saved=spellChild;
        try{
            try{spellChild=castingSource!=0?castingSource:SpellIndex(s);}
            catch(Exception ex){spellChild=0;Log("Spell parent "+ex.Message);}
            return original(s,o,r,n,a);
        }finally{spellChild=saved;}
    }
    private void StampSpellChild(CInstance* child){
        if(spellChild==0 || child==null || !HasNativeSources)return;
        try{
            if(Number(game.FindValue(child,"teamId"))!=1 || SpellIndex(child)==spellChild)return;
            game.ExecuteScript("sbsv",child,child,[Label(SpellSource),Showcase.Encode(demoGeneration,spellChild)]);
        }catch(Exception ex){Log("Spell child "+ex.Message);}
    }
    private void RestoreSpellHp(){
        var hp=At(At(game.FindGlobalValue("playerHp"),0),0);
        if(hp==null || hp->Type!=RValueType.Real || !(hp->Real<spellBefore))return;
        hp->Real=spellBefore;
        spellConnected=true;
    }
    private RValue* OnSpellReact(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        // At this point the shield/iframes have resolved, but the native animation,
        // HP display, invulnerability and KO feedback have not yet read the result.
        if(spellBefore>0){
            try{RestoreSpellHp();}catch(Exception ex){Log("Spell react "+ex.Message);}
        }
        return spellReact!.OriginalFunction(s,o,r,n,a);
    }
    private RValue* SpellDamage(CInstance* s,CInstance* o,RValue* r,int n,RValue** a,int index,long before){
        nativeAttacks.TryGetValue(index,out var attack);
        if(attack!=null && !attack.Available(Number(game.FindGlobalValue("gametime")))){
            if(r!=null)*r=new RValue(0.0);
            return r;
        }
        insideDamage=true;
        spellBefore=before;
        spellConnected=false;
        try{
            return damage!.OriginalFunction(s,o,r,n,a);
        }finally{
            try{
                // Also handle damage paths which omit the native hit animation.
                RestoreSpellHp();
                if(spellConnected){
                    if(attack!=null)NativePenalty(attack,before);
                    else combat.PenaltyFrom(Showcase.Name);
                }
                string label=attack?.Name??DemoPattern.All[index-1].Script;
                if(spellConnected || spellTraces<10)
                    Log($"Spell hit #{index} {label} hp={before}->{Hp()} penalty={(spellConnected?1:0)}",false);
            }catch(Exception ex){Log("Spell settle "+ex.Message);}
            finally{spellBefore=0;spellConnected=false;insideDamage=false;}
        }
    }
}
