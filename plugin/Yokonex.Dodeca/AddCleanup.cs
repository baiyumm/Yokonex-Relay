using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private bool bossesSeen,addsFinished;
    // scrbp_spawn_add reserves slots below playerNum[1] for the encounter roster.
    private int BossCount(){
        long count=Number(At(game.FindGlobalValue("playerNum"),1));
        return count is >0 and <=256 ? (int)count : 0;
    }
    private bool CleanupAdds(CInstance* host){
        if(addsFinished)return true;
        if(fish==null && hazards.Count==0 && plans.Count==0)return false;
        int count=BossCount();
        if(count==0)return false;
        for(int i=0;i<count;i++){
            double hp=EnemyHp(i);
            if(!double.IsFinite(hp))return false;
            if(hp>0){bossesSeen=true;return false;}
        }
        if(!bossesSeen)return false;
        // A summon can be between allocation and registration on the lethal frame.
        int slot=fishSlot>=0?fishSlot:pendingSlot;
        if(slot>=count){
            var unit=UnitAt(1,slot);
            double hp=EnemyHp(slot);
            if(fishSlot<0 && (unit==null || unit->ID==previousId) && Environment.TickCount64<bindUntil)return true;
            if(unit!=null && (fishSlot>=0?unit->ID==fishInstance:unit->ID!=previousId) &&
               Number(game.FindValue(unit,"teamId"))==1 && Number(game.FindValue(unit,"playerId"))==slot &&
               double.IsFinite(hp) && hp>0){
                if(enemyDamage==null || host==null)return true;
                RValue team=new(1.0),target=new((double)slot),amount=new(hp),result=default;
                RValue** args=stackalloc RValue*[3];
                args[0]=&team;args[1]=&target;args[2]=&amount;
                enemyDamage.OriginalFunction(host,host,&result,3,args);
                double after=EnemyHp(slot);
                Log($"NativeFish victory cleanup slot={slot} hp={hp}->{after}");
                if(after>0)return true;
            }
        }
        // Do not run the ordinary fish KO reward or its respawn timer.
        addsFinished=true;
        ForgetUnit();fish=null;haveMinion=false;
        hazards.RemoveAll(h=>h.Spec.Kind==ExtraKind.Minion);
        plans.Clear();pendingAttacks.Clear();
        Log($"Victory cleanup bosses={count} extra units retired",false);
        return true;
    }
}
