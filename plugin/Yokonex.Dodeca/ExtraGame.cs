using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private readonly List<Plan> plans=new();
    private readonly List<ActiveExtra> hazards=new();
    private readonly Queue<Extra> chains=new();
    private long patternTime=-1,worldDraw=-1;
    private bool haveMinion;
    private FloatingFish? fish;

    private int fishTrace;
    private int FishBoss(){
        int best=-1;
        double highest=0;
        int count=BossCount();
        for(int i=0;i<count;i++){
            if(i==fishSlot || !(EnemyHp(i)>0))continue;
            double max=BossMax(i);
            if(double.IsFinite(max) && max>highest){best=i;highest=max;}
        }
        return best;
    }
    private void FishStep(CInstance* host,long t){
        if(fish is not {} f)return;
        f.Swim(t);
        SyncFish(f,t);
        if(f.Body is {Hp:<=0} dead){
            ForgetUnit();
            hazards.Remove(dead);
            double cost=f.Defeat(t);
            int index=f.Boss;
            double before=EnemyHp(index);
            Log($"Fish defeated t={t} respawn={f.SpawnAt} boss={index} cost={cost}",false);
            if(enemyDamage!=null && before>0 && cost>0){
                RValue team=new(1.0),boss=new((double)index),amount=new(cost),result=default;
                RValue** args=stackalloc RValue*[3];
                args[0]=&team;args[1]=&boss;args[2]=&amount;
                enemyDamage.OriginalFunction(host,host,&result,3,args);
                double after=EnemyHp(index);
                meter.Add(Source.Other,before,after);
                CleanupAdds(host);
                if(potions.Wrath)WrathDamage(index,cost*20,before,after);
                Log($"Fish boss={index} hp={before}->{after}",false);
            }
            return;
        }
        if(f.Body==null && t>=f.SpawnAt){
            int boss=FishBoss();
            if(boss<0)Log("Fish waiting for live boss");
            if(boss>=0 && f.Spawn(t,boss,BossMax(boss))){
                hazards.Add(f.Body!);
                Log($"Fish spawn t={t} boss={boss} hp={f.Body!.Hp} next={f.AttackAt}",false);
            }
        }
    }
    private readonly Random patternRandom=new();
    private void ClearPatterns(){
        bossesSeen=addsFinished=false;ForgetUnit();fish=null;fishTrace=0;hazards.Clear();plans.Clear();chains.Clear();
        haveMinion=false;patternTime=worldDraw=impactAt=-1;
    }
    // One call schedules a single attack, a fixed cadence (min=max), or random gaps.
    // No schedules are registered by default.
    private bool Schedule(Extra spec,int delay=0,int min=0,int max=0){
        if(!inBattle || !spec.Valid || delay<0 || min<0 || max<min || max>3600000 ||
           (min==0?max!=0:min<100) || Number(At(game.FindGlobalValue("playerNum"),0))!=1)return false;
        long t=Number(game.FindGlobalValue("gametime"));
        if(t<0)return false;
        plans.Add(new Plan(spec,t+delay,min,max));
        return true;
    }
    private void ChainPattern(CInstance* host){
        if(!inBattle || chains.Count==0 || Number(game.FindValue(host,"teamId"))!=1)return;
        var c=chains.Dequeue();
        game.battlePatterns.tether_fixed(host,host,warningDelay:0,spawnDelay:c.Warn,
            eraseDelay:c.Warn+c.Duration,radius:c.Size,position:(c.X,c.Y),targetMask:1);
        Log($"Extra tether {c}",false);
    }
    private void ExtraStep(CInstance* host){
        worldDraw=-1;
        if(!inBattle || (fish==null && hazards.Count==0 && plans.Count==0 && impactAt<0))return;
        long t=Number(game.FindGlobalValue("gametime"));
        if(t<0 || t==patternTime)return;
        if(t<patternTime || Number(At(game.FindGlobalValue("playerNum"),0))!=1){ClearPatterns();return;}
        patternTime=t;
        if(CleanupAdds(host))return;
        if(impactAt>=0 && t-impactAt>=420)impactAt=-1;
        for(int i=plans.Count-1;i>=0;i--){
            var plan=plans[i];
            if(plan.Take(t,patternRandom) is not {} spec)continue;
            if(plan.Next==long.MaxValue)plans.RemoveAt(i);
            if(spec.Kind==ExtraKind.Chain)chains.Enqueue(spec);
            else if(spec.Kind==ExtraKind.Minion)hazards.Add(new ActiveExtra(spec));
            else QueueShots([spec],false);
        }
        if(fish!=null)FishStep(host,t);
        if(hazards.Count==0 || !inBattle)return;
        double x=double.NaN,y=double.NaN;
        var pl=At(At(game.FindGlobalValue("player"),0),0);
        if(pl!=null && pl->Type==RValueType.Object && pl->Object!=null && Hp()>0){
            var p=pl->Object;
            var px=game.FindValue(p,"distMovePrevX");
            var py=game.FindValue(p,"distMovePrevY");
            x=Numeric(px)?px->ToDouble():p->x;
            y=Numeric(py)?py->ToDouble():p->y;
        }
        haveMinion=false;
        for(int i=hazards.Count-1;i>=0;i--){
            var h=hazards[i];
            if(h.Expired(t)){hazards.RemoveAt(i);continue;}
            if(h.Spec.Kind==ExtraKind.Minion){
                haveMinion=true;
                if(h.FromFish && fish is {} f){
                    if(LiveFish()==null)continue;
                    var shots=f.Fire(t,x,y);
                    if(shots.Length>0)Log($"Fish attack t={t} kind={shots[0].Kind} count={shots.Length} next={f.AttackAt}",false);
                    QueueShots(shots,true);
                }else if(h.Aim(t,x,y) is {} normal)QueueShots([normal],false);
            }
        }
    }

    // Observe player patterns at their collision checks, even if no boss was hit.
    // The vanilla projectile list is read-only. No fictitious enemy in playerHp.
    private void InitMinionHits(){
        Register("scr_enemy_spawn_draw_focus0",ObserveRing,out fishRing);
        foreach(string shape in new[]{"circle","bullet","line","ray","cone"}){
            IHook<ScriptDelegate>? hook=null;
            RValue* Hit(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
                if(haveMinion && inBattle && s!=null){
                    try{MinionHits(s,shape);}
                    catch(Exception ex){Log("Minion contact "+shape+" "+ex.GetType().Name);}
                }
                return hook!.OriginalFunction(s,o,r,n,a);
            }
            Register("scr_pattern_update_"+shape+"_collision",Hit,out hook);
            if(hook!=null)patternCallbacks.Add(hook);
        }
    }
    private void MinionHits(CInstance* s,string shape){
        if(Number(game.FindValue(s,"teamId"))!=0 || Number(game.FindValue(s,"playerId"))!=0)return;
        var enabled=game.FindValue(s,"collisionOn");
        if(enabled!=null && !enabled->ToBool())return;
        var list=game.FindValue(s,"projectiles");
        var strength=game.FindValue(s,"strength");

        if(list==null || (!Numeric(list) && list->Type!=RValueType.Ref) || !Numeric(strength) || strength->ToDouble()<=0)return;
        double damage=PotionScale(HexaRule.Outgoing(strength->ToDouble(),Effects(),true),true,0,0);
        int count=(int)(game.ExecuteCodeFunction("ds_list_size",s,s,[*list])?.ToDouble()??0);
        if(fish!=null && fishTrace++<5)Log($"Fish shape={shape} projectiles={count} strength={Describe(strength)}",false);
        for(int i=0;i<count;i++){
            var entry=game.ExecuteCodeFunction("ds_list_find_value",s,s,[*list,(double)i]);
            if(entry is not RValue row || Count(&row)<8)continue;
            if(fish!=null && i==0 && fishTrace<=5)Log($"Fish {shape} fields={Count(&row)} xy={Number(At(&row,4))},{Number(At(&row,5))}",false);
            static double Field(RValue row,int k){
                var v=At(&row,k);
                return Numeric(v)?v->ToDouble():double.NaN;
            }
            double x=Field(row,4),y=Field(row,5),a=Field(row,6),b=Field(row,7),width=Field(row,8);
            if(!double.IsFinite(x+y+a+b))continue;
            long id=Number(At(&row,Count(&row)-1));
            if(id<=0)id=row.Pointer!=0?(long)row.Pointer:i;
            foreach(var h in hazards){
                if(h.Spec.Kind!=ExtraKind.Minion || h.FromFish)continue;
                bool hit=shape=="bullet"?
                    h.Bullet(patternTime,s->ID,id,x,y,Math.Clamp(double.IsFinite(width)?width:6,2,50)):
                    h.Contact(shape,x,y,a,b,width);
                if(h.Damage(patternTime,s->ID,id,damage,hit,shape=="ray"))
                    Log($"Minion {shape} damage={damage:F1} hp={h.Hp:F1}",false);
            }
        }
    }
}
