using RNSReloaded.Interfaces.Structs;
using Reloaded.Hooks.Definitions;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private IHook<ScriptDelegate>? fishRing;
    private bool nativeRingSeen;
    private RValue* ObserveRing(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(s!=null && fishSlot>=0 && s->ID==fishInstance && !nativeRingSeen){
            nativeRingSeen=true;
            Log($"NativeFish ring automatic slot={fishSlot}",false);
        }
        return fishRing!.OriginalFunction(s,o,r,n,a);
    }
    private bool DrawFishRing(double elapsed){
        var unit=LiveFish();
        if(unit==null)return false;
        if(!nativeRingSeen && elapsed>=300 && fishRing!=null){
            RValue result=default;
            fishRing.OriginalFunction(unit,unit,&result,0,null);
            Log("NativeFish ring supplemental");
        }
        return nativeRingSeen || fishRing!=null;
    }
    private int fishSlot=-1,fishInstance=-1;
    private bool nativeAttempted,fishFocused;
    private int pendingSlot=-1,previousId=-1;
    private long bindUntil,retryAt;
    private void ForgetUnit(){
        fishSlot=fishInstance=pendingSlot=previousId=-1;
        retryAt=bindUntil=0;
        nativeRingSeen=fishFocused=nativeAttempted=false;
    }
    private CInstance* UnitAt(int team,int slot){
        var value=At(At(game.FindGlobalValue("player"),team),slot);
        return value!=null && value->Type==RValueType.Object?value->Object:null;
    }
    private CInstance* LiveFish(){
        if(fishSlot<0 || !(EnemyHp(fishSlot)>0))return null;
        var unit=UnitAt(1,fishSlot);
        return unit!=null && unit->ID==fishInstance?unit:null;
    }
    private void TrySummon(CInstance* host){
        if(nativeAttempted || fish?.Body is not {} body || body.Hp<=0)return;
        long now=Environment.TickCount64;
        if(now<retryAt)return;
        try{
            var spec=body.Spec;
            if(pendingSlot<0){
                retryAt=now+500;
                if(game.ScriptFindId("scrbp_spawn_add")<100000 || game.ScriptFindId("scrbp_spawn_set_special_flags")<100000)return;
                var units=At(game.FindGlobalValue("player"),1);
                int size=Count(units);
                if(size<1 || size>256 || UnitAt(1,fish.Boss)==null)return;
                // HP arrays outlive enemies. The allocator reuses indices, not live instances.
                var prior=new Dictionary<int,int>();
                for(int i=0;i<size;i++){
                    var before=UnitAt(1,i);
                    if(before!=null)prior[i]=before->ID;
                }
                var result=game.ExecuteScript("scrbp_spawn_add",host,host,
                    [Label("en_spawn_fishpool"),spec.X,spec.Y,spec.Health]);
                int assigned=(int)(result?.ToDouble(-1)??-1);
                if(assigned<0 || assigned>=256 || assigned==fish.Boss){
                    Log($"NativeFish allocator busy slot={assigned}");return;
                }
                pendingSlot=assigned;
                previousId=prior.GetValueOrDefault(assigned,-1);
                bindUntil=now+750;
                retryAt=0;
            }
            int slot=pendingSlot;
            var unit=UnitAt(1,slot);
            if(unit==null || unit->ID==previousId || Number(game.FindValue(unit,"teamId"))!=1 ||
               Number(game.FindValue(unit,"playerId"))!=slot){
                if(now>=bindUntil){
                    Log($"NativeFish bind timeout slot={slot} old={previousId}",false);
                    pendingSlot=-1;retryAt=now+500;
                }
                return;
            }
            nativeAttempted=true;
            pendingSlot=-1;
            fishSlot=slot;fishInstance=unit->ID;
            // Match the ordinary vulnerable phase of bp_summon_fishpool, without its AOE or shield.
            game.ExecuteScript("scrbp_spawn_set_special_flags",host,host,[(double)slot,66.0]);
            void Set(RValue* v,double value){if(Numeric(v))*v=new RValue(value);}
            Set(game.FindValue(unit,"radius"),spec.Size);
            Set(game.FindValue(unit,"vanishAlpha"),1);
            // Native spawn health is difficulty-scaled. This accessory already scales with boss HP.
            foreach(string key in new[]{"playerStat","playerBaseStat"})
                Set(At(At(At(game.FindGlobalValue(key),1),slot),1),spec.Health);
            Set(At(At(game.FindGlobalValue("playerHp"),1),slot),body.Hp);
            Set(game.FindValue(unit,"displayMaxHp"),spec.Health);
            foreach(string key in new[]{"displayHp","floatingHealth"})Set(game.FindValue(unit,key),body.Hp);
            Log($"NativeFish registered slot={slot} instance={fishInstance} previous={previousId} hp={EnemyHp(slot)} max={BossMax(slot)} radius={spec.Size}",false);
        }catch(Exception ex){Log("NativeFish spawn "+ex.Message);}
    }
    private void SyncFish(FloatingFish f,long t){
        if(fishSlot<0 || f.Body is not {} body)return;
        double hp=EnemyHp(fishSlot);
        if(hp<=0){body.Hp=0;return;}
        var unit=LiveFish();
        if(unit==null){

            Log($"NativeFish detached slot={fishSlot} hp={hp}",false);
            ForgetUnit();
            return;
        }
        if(!double.IsFinite(hp))return;
        if(body.Hp<=0)return;
        if(hp<body.Hp)body.Flash=t;
        body.Hp=Math.Max(0,hp);
        if(hp<=0)return;
        unit->x=(float)body.Spec.X;unit->y=(float)body.Spec.Y;
        var player=UnitAt(0,0);
        bool focused=player!=null && Number(game.FindValue(player,"focusPlayerId"))==fishSlot;
        if(focused!=fishFocused){
            fishFocused=focused;
            Log($"NativeFish target={focused} slot={fishSlot} t={t}",false);
        }
    }
}
