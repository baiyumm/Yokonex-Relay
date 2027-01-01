using RNSReloaded.Interfaces.Structs;
using Reloaded.Hooks.Definitions;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private readonly Showcase showcase=new();
    private bool demoDue,demoBusy;
    private int demoFailures,demoGeneration;
    private bool demoHostSeen,driverStarted,driverAttached;
    private IHook<ScriptDelegate>? demoUpdate,demoDriver,demoFirst;
    private const string DemoToken="yokonexShowcase";
    private void InitShowcase(){
        InitSpellDamage();
        Register("bp_nothing",OnDemoDriver,out demoDriver);
        Register("bp_circle_position",OnDemoFirst,out demoFirst);
        Register("scr_pattern_update",OnDemoUpdate,out demoUpdate);
        Log($"Showcase hooks update={demoUpdate!=null} driver={demoDriver!=null} probe={demoFirst!=null}",false);
    }
    private RValue* OnDemoFirst(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(demoBusy && DemoActive){
            try{Log($"Showcase entered bp_circle_position source={SpellIndex(s)}",false);}
            catch(Exception ex){Log("Spell probe "+ex.Message);}
        }
        return demoFirst!.OriginalFunction(s,o,r,n,a);
    }
    private RValue* OnDemoUpdate(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(spellChild!=0)StampSpellChild(s);
        if(s!=null && !demoBusy && castingSource==0 && DriverNeeded && (!driverStarted || demoDue)){
            try{
                if(Number(game.FindValue(s,"teamId"))==1){
                    if(!demoHostSeen){
                        demoHostSeen=true;
                        Log($"Showcase enemy pattern player={Number(game.FindValue(s,"playerId"))}",false);
                    }
                    if(!driverStarted)StartDriver(s);
                    if(demoDue && !driverAttached)DemoCast(s,"update");
                }
            }catch(Exception ex){Log("Showcase update "+ex.Message);}
        }
        return demoUpdate!.OriginalFunction(s,o,r,n,a);
    }
    // A target dummy may supply exactly one enemy pattern at battle start.
    // Make a child while the parent is live. Never retain a native host pointer.
    private void StartDriver(CInstance* host){
        driverStarted=true;
        if(demoDriver==null)return;
        int id=game.ScriptFindId("bp_nothing");
        if(id<100000)return;
        Log($"Showcase seed generation={demoGeneration}",false);
        try{
            if(!game.ExecuteScript("bpatt_var",host,host,[Label(DemoToken),new RValue((double)demoGeneration)]).HasValue ||
               !game.ExecuteScript("bpatt_add",host,host,[new RValue(id)]).HasValue)
                Log("Showcase seed failed",false);
        }finally{game.ExecuteScript("bpatt_var_reset",host,host,[]);}
    }
    private RValue* OnDemoDriver(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        // Unmarked vanilla no-ops always follow the game's original path.
        if(s!=null && driverStarted && DriverNeeded){
            try{
                var marker=game.ExecuteScript("sbgv",s,o,[Label(DemoToken),0.0]);
                if(marker.HasValue && marker.Value.ToDouble(-1)==demoGeneration){
                    if(!driverAttached){
                        driverAttached=true;
                        Log($"Showcase driver attached team={Number(game.FindValue(s,"teamId"))} generation={demoGeneration}",false);
                    }
                    // Register the next wake-up even when the arena has no enemy casts.
                    if(game.battleScripts.time_repeating(s,o,0,50) && !demoBusy && castingSource==0){
                        if(DemoActive)DemoClock(Number(game.FindValue(s,"intervalEnd")));
                        NativeStep(s);
                        if(demoDue)DemoCast(s,"timer");
                    }
                    if(DriverNeeded)return r;
                }
            }catch(Exception ex){Log("Showcase driver "+ex.Message);}
        }
        return demoDriver!.OriginalFunction(s,o,r,n,a);
    }
    private string? demoCaption;
    private bool DemoActive=>inBattle && library.Active(Showcase.Key);
    private void DemoBoundary(bool reset){
        if(reset){showcase.Reset();demoFailures=0;}
        else showcase.Pause();
        nativeAttacks.Clear();pendingAttacks.Clear();lastNativeStep=-1;
        demoGeneration++;spellTraces=0;
        demoDue=driverStarted=driverAttached=demoHostSeen=false;
        demoCaption=null;
    }
    private void DemoClock(long trainingTime=-1){
        if(demoBusy)return;
        if(!DemoActive){
            if(demoDue || demoCaption!=null)DemoBoundary(false);
            return;
        }
        if(showcase.Index>=DemoPattern.All.Length)return;
        long now=Number(game.FindGlobalValue("gametime"));
        if(demoCaption==null){
            demoCaption=$"准备  {showcase.Index+1}/{DemoPattern.All.Length}";
            Log($"Showcase clock start t={now} index={showcase.Index}",false);
        }
        if(showcase.BattleTick(now,trainingTime,DemoPattern.All.Length) && !demoDue){
            demoDue=true;
            Log($"Showcase due t={now} elapsed={showcase.Elapsed} host={demoHostSeen} driver={driverAttached}",false);
        }
    }
    // Use a live enemy pattern as the owner, just as for a native nested pattern.
    // Never call the attack body directly or synthesize a player hit.
    private void DemoCast(CInstance* host,string route){
        if(!demoDue || demoBusy || !DemoActive || Number(game.FindValue(host,"teamId"))!=1 ||
           Number(At(game.FindGlobalValue("playerNum"),0))!=1 || Hp()<=0)return;
        var all=DemoPattern.All;
        int index=showcase.Index;
        if(index>=all.Length)return;
        var entry=all[index];
        demoBusy=true;demoDue=false;
        string tag=$"{index+1}/{all.Length} {entry.Script}";
        try{
            Log($"Showcase start {tag} route={route} t={Number(game.FindGlobalValue("gametime"))}",false);
            DispatchPattern(host,entry,index+1);
            demoCaption=$"{index+1}/{all.Length}  {entry.Title}";
            Log($"Showcase queued {tag}",false);
        }catch(Exception ex){
            demoFailures++;
            demoCaption=$"{index+1}/{all.Length}  调用失败";
            Log($"Showcase failed {tag} {ex.Message}",false);
        }finally{
            showcase.Advance();demoBusy=false;
            if(showcase.Index==all.Length)Log($"Showcase finished total={all.Length} failed={demoFailures}",false);
        }
    }
}
