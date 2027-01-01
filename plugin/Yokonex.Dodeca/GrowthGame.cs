using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private readonly Growth growth=new();
    private bool purchasedPotion;
    private int pendingReward;
    private long rewardDue,bankBefore=-1,bankDue;
    private long Level(){
        var v=At(game.FindGlobalValue("playerLv"),0);
        return Number(Count(v)>0?At(v,0):v);
    }
    private void GrowthBalance(long gold){
        int prior=growth.Spent;
        int count=growth.Balance(gold);
        if(count>0)combat.PenaltyFrom("役次元金兔存钱罐",count);
        if(count>0 || prior!=growth.Spent)
            Log($"Growth bank gold={gold} remaining={20-growth.Spent} penalties={count}",false);
    }
    private void GrowthEnd(int id){
        long gold=ShopGold(),level=Level();
        int count=growth.Finish(id,gold,level);
        if(count>0)combat.PenaltyFrom(id switch{1=>"役次元魔药坩埚",2=>"役次元金兔存钱罐",3=>"役次元凯旋战旗",4=>"役次元星羽笔记",_=>throw new ArgumentOutOfRangeException(nameof(id))},count);
        Log($"Growth end item={id} potions={growth.Potions} wins={growth.Wins} gold={gold} level={level} bonus={growth.Bonus} penalties={count}",false);
    }
    private void FlushRewards(long now=long.MaxValue){
        // Fallback for missing gold notifications, or leaving the reward screen early.
        int mask=pendingReward;
        foreach(int id in new[]{2,4}){
            if((mask&(1<<id))==0 || now<(id==2?bankDue:rewardDue))continue;
            pendingReward&=~(1<<id);
            GrowthEnd(id);
        }
    }
    private void GrowthMarker(int code){
        if(Number(At(game.FindGlobalValue("playerNum"),0))!=1)return;
        int id=code%10;
        long gold=ShopGold();
        growth.Equip(id,gold);
        if(id==2)GrowthBalance(gold);
        if(code==42)bankBefore=gold;
        if(code==22){
            Log($"Growth bank native reward gold={bankBefore}->{gold}",false);
            bankBefore=-1;
        }
        if(code==32 && (pendingReward&4)!=0){
            bankDue=Environment.TickCount64+350;
        }
        if(code/10==2 && id!=1){
            if(id is 2 or 4){
                pendingReward|=1<<id;
                if(id==2)bankDue=Environment.TickCount64+8000;
                else rewardDue=Environment.TickCount64+1800;
            }else GrowthEnd(id);
        }
        Log($"Growth marker={code} counter={growth.Counter(id,Level())} gold={gold} level={Level()}",false);
    }
    private int GrowthValue(int id){
        int value=growth.Counter(id,id==4?Level():0);
        // Purchase notifications may occur before the checkout hook returns.
        if(id==1 && checkingPurchase && purchasedPotion && storeGoldChanged)value++;
        return value;
    }
}
