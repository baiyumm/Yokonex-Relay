namespace Yokonex.Dodeca;

internal static class MoneyPouch {
    public const string Key="tr_money_pouch";
    public const string Original="结实的钱袋，可以装金粒。#你已经有一个了，不过这个也不错。#有很多金粒的时候，会闪闪发光。";
    public const string Description="每购买一件商品，触发1次惩罚。#技能升级也算，角色升级除外。";

    // The two fixed shop slots are Full Heal and Level Up. Other slots
    // include loot and skill upgrades. Do not filter out storeSlotUpgrade.
    public static bool Counts(long slot,long heal,long skill,long before,long after,bool settled){
        if(slot<0 || (slot<2 && heal!=1 && skill!=1))return false;
        return settled || (after>=0 && before>after);
    }
}
