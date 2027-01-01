namespace Yokonex.Dodeca;

internal sealed class StatusAccessories {
    public const string Holy="tr_holy_symbol",Brush="tr_paintbrush";
    public const string HolyOriginal="这个神圣符号能够驱散黑暗。#你看不懂上面写的字。#你有增益状态时，它会闪光。";
    public const string BrushOriginal="这支画刷好像有用不完的颜料。#战斗开始时，会给你的浮空圆环随机粉刷一个颜色。";
    public const string HolyDescription="每累计获得5次增益效果，触发1次惩罚。";
    public const string BrushDescription="每累计对敌人施加5次减益效果，#触发1次惩罚。";
    // hbsCreatedSelf is emitted once for the successfully applied status.
    // The same application can also raise hbsCreated or hbsRefreshed.
    public const int Applied=34;
    private int buffs,debuffs;
    public void Reset(){buffs=debuffs=0;}
    public void Remove(string key){
        if(key==Holy)buffs=0;
        if(key==Brush)debuffs=0;
    }
    public int Count(AccessoryLibrary selected,long buff,long sourceTeam,long sourceId,long targetTeam,long targetId){
        if(buff==1 && targetTeam==0 && targetId==0 && selected.Active(Holy)){
            int n=++buffs;
            if(n==5)buffs=0;
            return n;
        }
        if(buff==0 && sourceTeam==0 && sourceId==0 && targetTeam==1 && targetId>=0 && selected.Active(Brush)){
            int n=++debuffs;
            if(n==5)debuffs=0;
            return n;
        }
        return 0;
    }
}
