using System;
using System.Numerics;
namespace Yokonex.Dodeca;

[Flags]
internal enum Balls { None=0, White=1, Gold=2, Rainbow=4, Moon=8 }
internal sealed class Floof {
    public const string Key="tr_floof_ball",Gold="tr_floof_ball_gold",Rainbow="tr_floof_ball_rainbow",Moon="tr_floof_ball_true";
    public const string Original="这只毛球球是棉花搓出来的。#摸上去软软的，有风就会飘起来。#你受到伤害时，毛球球会凌乱。";
    public const string Description="每场战斗首次因首领普通攻击掉血时，#清空剩余生命并触发1次惩罚。";
    public const string GoldOriginal="这只金光闪闪的毛球球是棉花搓出来的。#非常精致。#你受到伤害时，毛球球会凌乱。";
    public const string GoldDescription="每场战斗首次因首领普通攻击掉血时，#触发1次惩罚。此后每触发10次概率效果，#再触发1次惩罚。";
    public const string RainbowOriginal="这只毛球球是棉花搓出来的，颜色令人难以置信。#你受到伤害时，毛球球会凌乱。";
    public const string RainbowDescription="每次因首领普通攻击掉血时，#触发1次惩罚。";
    public const string MoonOriginal="你怎么会拿到这个？#你为什么要得到这个，为什么要那么做？#你是疯了吗……？#……你受到伤害时，毛球球会凌乱。";
    public const string MoonDescription="每场战斗首次因首领普通攻击掉血时，#触发1次惩罚。此后每20秒再触发1次。";
    public static Balls Selected(AccessoryLibrary items)=>
        (items.Active(Key)?Balls.White:0) | (items.Active(Gold)?Balls.Gold:0) |
        (items.Active(Rainbow)?Balls.Rainbow:0) | (items.Active(Moon)?Balls.Moon:0);
    private Balls armed;
    private int lucky;
    private long nextMoon;
    public bool MoonActive=>(armed&Balls.Moon)!=0;
    public bool GoldActive=>(armed&Balls.Gold)!=0;
    public void Reset(){armed=Balls.None;lucky=0;nextMoon=0;}
    public static bool NormalBoss(long team,long source,long flags,bool enrage)=>
        team==1 && source is >=0 and <=255 && flags>=0 && (flags&4)==0 && !enrage;
    public static int Count(Balls triggered)=>BitOperations.PopCount((uint)triggered);
    public Balls Hit(Balls selected,long now,long before,long after,bool normal){
        if(!normal || before<=0 || after>=before)return Balls.None;
        var triggered=selected & (~armed | Balls.Rainbow);
        if((triggered&Balls.Moon)!=0)nextMoon=now+20000;
        armed|=selected;
        return triggered;
    }
    public bool Proc(long team,long player){
        if(!GoldActive || team!=0 || player!=0)return false;
        if(++lucky<10)return false;
        lucky=0;
        return true;
    }
    public int Tick(long now){
        if(!MoonActive || now<nextMoon)return 0;
        int count=1+(int)((now-nextMoon)/20000);
        nextMoon+=count*20000L;
        return count;
    }
    public static (long Hp,bool Revived) Settle(Balls triggered,long before,long after,long max,bool immortal,bool testing=false){
        if((triggered&Balls.White)!=0)return (immortal || testing)?(Math.Max(before,max),true):(0,false);
        if(testing && !immortal && before>0 && after<=0)return (Math.Max(before,max),true);
        return immortal?OctaRule.Resolve(before,after,max):(after,false);
    }
}
