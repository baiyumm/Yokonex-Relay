using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;

namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private IHook<ScriptDelegate>? storePickup;
    private bool checkingPurchase,storeGoldChanged;
    private long StoreFlag(CInstance* self,string key,int slot){
        var flag=At(game.FindValue(self,key),slot);
        return flag!=null && flag->Type==RValueType.Bool ? (flag->Real>0.5?1:0) : Number(flag);
    }
    private long ShopGold(){
        var gold=At(game.FindGlobalValue("playerGold"),0);
        return Number(Count(gold)>0?At(gold,0):gold);
    }
    private RValue* OnStorePickup(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var original=storePickup!.OriginalFunction;
        if(checkingPurchase || s==null || n<3 || a==null || (!library.Active(MoneyPouch.Key) && !growth.Has(1) && !growth.Has(2)))
            return original(s,o,r,n,a);
        long slot=-1,heal=-1,skill=-1,before=-1;
        try{
            // scr_itemsys_pickup_loot(player, row, slot): only row 2 settles a sale.
            if(Number(a[0])==0 && Number(a[1])==2 &&
               Number(At(game.FindGlobalValue("playerNum"),0))==1){
                slot=Number(a[2]);
                if(slot>=0 && slot<Count(game.FindValue(s,"storeSlotCost"))){
                    heal=StoreFlag(s,"storeSlotHeal",(int)slot);
                    skill=StoreFlag(s,"storeSlotUpgrade",(int)slot);
                    if(pendingReward!=0)FlushRewards();
                    before=ShopGold();
                    GrowthBalance(before);
                    purchasedPotion=false;
                    checkingPurchase=true;
                    storeGoldChanged=false;
                }else Log($"Pouch unknown slot={slot}",false);
            }
        }catch(Exception ex){Log("Pouch read "+ex.GetType().Name);}
        if(!checkingPurchase)return original(s,o,r,n,a);
        RValue* result;
        // onGoldChange (74) inside the original checkout is a settlement signal.
        // A balance change is the fallback. Both together still count only once.
        try{result=original(s,o,r,n,a);}
        finally{checkingPurchase=false;}
        try{
            long after=ShopGold();
            GrowthBalance(after);
            if(purchasedPotion && growth.Has(1) && (storeGoldChanged || (after>=0 && after<before))){
                int penalties=growth.Buy();
                if(penalties>0)combat.PenaltyFrom("役次元魔药坩埚",penalties);
                Log($"Growth potion bought count={growth.Potions} bonus={growth.Bonus} penalties={penalties}",false);
            }
            bool send=library.Active(MoneyPouch.Key) && MoneyPouch.Counts(slot,heal,skill,before,after,storeGoldChanged);
            Log($"Pouch slot={slot} heal={heal} skill={skill} gold={before}->{after} settled={storeGoldChanged} penalty={send}",false);
            if(send)combat.PenaltyFrom("钱袋");
        }catch(Exception ex){Log("Pouch settle "+ex.GetType().Name);}
        return result;
    }
}
