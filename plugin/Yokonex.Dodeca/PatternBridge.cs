using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private readonly Dictionary<int,NativeAttack> nativeAttacks=new();
    private readonly Queue<NativeAttack> pendingAttacks=new();
    private int castingSource;
    private long lastNativeStep=-1;
    private bool DriverNeeded=>inBattle && (DemoActive && showcase.Index<DemoPattern.All.Length ||
        cutEnabled || fish!=null || fate!=null || pendingAttacks.Count>0 || plans.Count>0 || hazards.Count>0 || chains.Count>0);
    private void QueueShots(Extra[] shots,bool fromFish){
        if(shots.Length==0)return;
        if(shots[0].Kind==ExtraKind.Strip)pendingAttacks.Enqueue(NativeAttack.Lines(shots,fromFish));
        else foreach(var shot in shots)pendingAttacks.Enqueue(NativeAttack.Pool(shot,fromFish));
    }
    private void NativeStep(CInstance* host){
        if(demoBusy || castingSource!=0 || !DriverNeeded)return;
        long now=Number(game.FindGlobalValue("gametime"));
        if(now<0 || now==lastNativeStep || Number(game.FindValue(host,"teamId"))!=1 ||
           Number(At(game.FindGlobalValue("playerNum"),0))!=1 || Hp()<=0)return;
        lastNativeStep=now;
        if(CleanupAdds(host))return;
        if(fish!=null && !nativeAttempted)TrySummon(host);
        if(cutEnabled)CutStep(now);
        if(fate!=null)FatePattern(host);
        if(chains.Count>0)ChainPattern(host);
        while(pendingAttacks.TryDequeue(out var attack)){
            int source=DemoPattern.All.Length+nativeAttacks.Count+1;
            if(source>65535){Log("Native attack source limit");return;}
            nativeAttacks.Add(source,attack);
            foreach(var entry in attack.Parts){
                try{
                    DispatchPattern(host,entry,source);
                    Log($"Native cast #{source} owner={attack.Owner} {entry.Script} t={now}",false);
                }catch(Exception ex){Log($"Native failed #{source} {entry.Script} {ex.Message}",false);}
            }
        }
    }
    private void DispatchPattern(CInstance* host,DemoPattern entry,int source){
        int script=game.ScriptFindId(entry.Script);
        if(script<100000)throw new InvalidOperationException("missing "+entry.Script);
        var args=new RValue[entry.Args.Length*2+2];
        for(int i=0;i<entry.Args.Length;i++){
            args[2*i]=Label(entry.Args[i].Key);
            args[2*i+1]=entry.Args[i].Value;
        }
        args[^2]=Label(SpellSource);
        args[^1]=Showcase.Encode(demoGeneration,source);
        int prior=castingSource;
        castingSource=source;
        try{
            if(!game.ExecuteScript("bpatt_var",host,host,args).HasValue ||
               !game.ExecuteScript("bpatt_add",host,host,[new RValue(script)]).HasValue)
                throw new InvalidOperationException("pattern dispatch unavailable");
        }finally{
            castingSource=prior;
            game.ExecuteScript("bpatt_var_reset",host,host,[]);
        }
    }
    private void NativePenalty(NativeAttack attack,long before){
        attack.Connect(Number(game.FindGlobalValue("gametime")));
        if(attack.Owner==AttackOwner.Fate11 && fate!=null){fate.Penalty(1,11);return;}
        combat.PenaltyFrom(attack.Name);
        if(attack.Owner!=AttackOwner.Fracture)return;
        int effects=Effects();
        if((effects&10)!=10)return;
        var hp=At(At(game.FindGlobalValue("playerHp"),0),0);
        if(hp==null || hp->Type!=RValueType.Real)return;
        seenHp=Math.Max(seenHp,before);
        var result=FractureRule.Resolve(before,MaxHp(),effects);
        hp->Real=result.Hp;
        PotionHit(before,result.Hp,result.Revived,false);
        combat.OctaHit(result.Hp,result.Revived,(effects&1)!=0);
    }
}
