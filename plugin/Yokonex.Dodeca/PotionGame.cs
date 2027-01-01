using RNSReloaded.Interfaces.Structs;
using Reloaded.Hooks.Definitions;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private readonly Potions potions=new();
    private IHook<ScriptDelegate>? potionExpiry;
    private long potionHp=-1,potionTick=-1;
    private RValue* OnPotionExpiry(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var result=potionExpiry!.OriginalFunction(s,o,r,n,a);
        potions.ClearArea();
        Log("Potions expired",false);
        return result;
    }
    private void PotionPenalty(int count,string reason,string name="暴食药水"){
        if(count<=0)return;
        combat.PenaltyFrom(name,count);
        Log($"Potion {reason} penalties={count}",false);
    }
    private void PotionHealth(long hp){
        if(hp<0)return;
        if(potionHp>=0 && hp>potionHp && potions.Gluttony)
            PotionPenalty(potions.Heal(hp-potionHp),$"heal {potionHp}->{hp}");
        potionHp=hp;
    }
    private void PotionHit(long before,long after,bool revived,bool normalBoss){
        if(!potions.TrackHp)return;
        try{
            PotionHealth(before);
            potionHp=after;
            if(!revived && before<=after)return;
            long now=Number(game.FindGlobalValue("gametime"));
            int count=potions.Hurt(now,revived?after:0,normalBoss);
            PotionPenalty(potions.PrideCount,"first hit","傲慢药水");
            PotionPenalty(count-potions.PrideCount,$"hit t={now} hp={before}->{after} revive={revived}");
        }catch(Exception ex){Log("Potion hit "+ex.GetType().Name);}
    }
    private bool AnyAboveHalf(){
        var enemies=At(game.FindGlobalValue("playerHp"),1);
        for(int i=0;i<Math.Min(Count(enemies),256);i++){
            if(i==fishSlot)continue;
            double hp=EnemyHp(i);
            if(hp>0 && Potions.AboveHalf(hp,BossMax(i)))return true;
        }
        return false;
    }
    private void PotionStep(){
        long now=Number(game.FindGlobalValue("gametime"));
        if(now<0 || now==potionTick)return;
        potionTick=now;
        if(potions.TrackHp)PotionHealth(Hp());
        int count=potions.Tick(now,potions.Envy && AnyAboveHalf());
        PotionPenalty(count-potions.PrideCount,$"timer t={now}","嫉妒药水");
        PotionPenalty(potions.PrideCount,$"timer t={now}","傲慢药水");
    }
    private double PotionScale(double raw,bool player,double hp,double maximum){
        bool moving=false;
        if(player && potions.Sloth){
            var pl=At(At(game.FindGlobalValue("player"),0),0);
            moving=true;
            if(pl!=null && pl->Type==RValueType.Object && pl->Object!=null){
                var x=game.FindValue(pl->Object,"moveX");
                var y=game.FindValue(pl->Object,"moveY");
                if(Numeric(x) && Numeric(y))moving=Math.Abs(x->ToDouble())+Math.Abs(y->ToDouble())>0.001;
            }
        }
        return potions.Scale(raw,player,moving,Potions.AboveHalf(hp,maximum),growth.Bonus);
    }
    private void PotionBattle(long id){
        bool solo=Number(At(game.FindGlobalValue("playerNum"),0))==1;
        if(id!=28 || !solo){
            potionTick=-1;
            if(id==23 || !solo)potions.ClearArea();
            else{
                potionHp=Hp();
                potions.Begin(true,Number(game.FindGlobalValue("gametime")));
            }
            return;
        }
        if(potions.NeedsTick)PotionStep();
        if(potions.Gluttony){
            var health=At(At(game.FindGlobalValue("playerHp"),0),0);
            long current=Number(health),max=MaxHp();
            if(current>0 && max>current){
                PotionHealth(current);
                switch(health->Type){
                    case RValueType.Real:health->Real=max;break;
                    case RValueType.Int32:health->Int32=(int)max;break;
                    case RValueType.Int64:health->Int64=max;break;
                }
                PotionHealth(max);
                Log($"Gluttony refill hp={current}->{max}",false);
            }
        }
        var reward=potions.End();
        if(reward.Gold==0)return;
        var gold=At(game.FindGlobalValue("playerGold"),0);
        if(Count(gold)>0)gold=At(gold,0);
        long before=Number(gold);
        if(before>=0){
            switch(gold->Type){
                case RValueType.Real:gold->Real+=reward.Gold;break;
                case RValueType.Int32:gold->Int32+=reward.Gold;break;
                case RValueType.Int64:gold->Int64+=reward.Gold;break;
            }
        }
        combat.PenaltyFrom("贪婪药水",reward.Penalties);
        Log($"Greed gold={before}->{Number(gold)} penalties={reward.Penalties}",false);
    }
    private double BossMax(int index){
        var target=At(At(game.FindGlobalValue("player"),1),index);
        if(target!=null && target->Type==RValueType.Object && target->Object!=null){
            var display=game.FindValue(target->Object,"displayMaxHp");
            if(Numeric(display) && display->ToDouble()>0)return display->ToDouble();
        }
        // Some game builds expose the enemy as a Ref, not a CInstance.
        return Number(At(At(At(game.FindGlobalValue("playerStat"),1),index),1));
    }
    private void WrathDamage(int index,double max,double before,double after){
        int count=potions.Damage(index,max,before,after);
        if(count==0)return;
        combat.PenaltyFrom("暴怒药水",count);
        Log($"Wrath boss={index} max={max} hp={before}->{after} penalties={count}",false);
    }
}
