namespace Yokonex.Dodeca;

internal sealed class Showcase {
    public const string Name="咒缚毛球球";
    public static double Encode(int generation,int index)=>generation*65536.0+index;
    public static int Decode(double token,int generation,int count){
        double index=token-generation*65536.0;
        return index>=1 && index<=count && index==(int)index?(int)index:0;
    }
    public const string Key="tr_floof_ball_spell";
    public const string Original="一个被黑暗魔法缠绕的毛球球。#只有真正充满野心的人才能拥有。#你受到伤害时，毛球球会凌乱。# #……你真的很想让我说什么吗？";
    public const string Description="每5秒依次施放一种招式。#被这些招式击中时，不损失生命，#改为触发1次惩罚。#受到致命伤害时，恢复全部生命。";
    public int Index {get;private set;}
    private long last=-1,remaining=5000,epoch=-1;
    public long Elapsed {get;private set;}
    public bool BattleTick(long now,long trainingTime,int count){
        if(now>=0 && epoch<0)epoch=now;
        Elapsed=System.Math.Max(Elapsed,System.Math.Max(trainingTime,epoch<0?0:now-epoch));
        return Tick(Elapsed,count);
    }
    public void Reset(){Index=0;remaining=5000;Pause();}
    public void Pause(){last=epoch=-1;Elapsed=0;}
    public bool Tick(long now,int count){
        if(now<0 || Index>=count)return false;
        if(last>=0 && now>last)remaining-=now-last;
        last=now;
        return remaining<=0;
    }
    public void Advance(){Index++;remaining=5000;}
}
