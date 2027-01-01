using System;
namespace Yokonex.Dodeca;

internal enum FractureAttack { Cleave, Circles }
internal enum CutPhase { Waiting, Warning, Impact }
internal sealed class FractureRule {
    public const int WarningMs=3000,ImpactMs=380;
    public const int Radius=200;
    public FractureAttack Attack {get;private set;}
    private FractureAttack next;
    private readonly (int X,int Y)[] centers=new (int,int)[5];
    private int count;
    public ReadOnlySpan<(int X,int Y)> Centers=>centers.AsSpan(0,count);
    public CutPhase Phase {get;private set;}
    public long Since {get;private set;}
    public long VisibleAt {get;private set;}=-1;
    public double X {get;private set;}
    public double Y {get;private set;}
    // RNS battle patterns use degrees in screen coordinates (+Y points down).
    public double Degrees=>(Math.Atan2(Y,X)*180/Math.PI+360)%360;
    private long due,lastShown;
    private readonly Random random;
    public FractureRule(Random random){this.random=random;}
    private void RollCircles(){
        // Take distinct sectors, then jitter each center. Overlaps form one hit zone.
        Span<int> sectors=stackalloc int[]{0,1,2,3,4,5};
        count=random.Next(3,6);
        for(int i=0;i<count;i++){
            int pick=random.Next(i,sectors.Length);
            int sector=sectors[pick];
            sectors[pick]=sectors[i];
            centers[i]=(sector%3*640+random.Next(100,541),sector/3*540+random.Next(100,441));
        }
    }
    public void Start(long now){
        Phase=CutPhase.Waiting;
        Since=now;
        count=0;
        Attack=next=FractureAttack.Cleave;
        due=now+random.Next(9000,14001)-WarningMs;
        VisibleAt=-1;
    }
    // Start the countdown on the first rendered frame. Never hit after a hidden warning.
    public void Shown(long now){
        if(Phase!=CutPhase.Warning)return;
        if(VisibleAt<0 || now-lastShown>350)VisibleAt=now;
        lastShown=now;
    }
    // Native telegraphs own hit timing and visibility after dispatch.
    public bool NativeWarning(long now){
        if(Phase==CutPhase.Warning){VisibleAt=Since;lastShown=now;}
        var previous=Phase;
        Step(now);
        return previous!=Phase && Phase==CutPhase.Warning;
    }
    public bool Step(long now){
        if(now<Since){Start(now);return false;}
        if(Phase==CutPhase.Impact && now-Since>=ImpactMs)Phase=CutPhase.Waiting;
        if(Phase==CutPhase.Waiting && now>=due){
            Attack=next;
            if(Attack==FractureAttack.Circles)RollCircles();
            else{
                count=0;
                var angle=random.NextDouble()*Math.Tau;
                X=Math.Cos(angle);Y=Math.Sin(angle);
            }
            Since=now;Phase=CutPhase.Warning;
        }
        if(Phase!=CutPhase.Warning || VisibleAt<0 || now-lastShown>350 || now-VisibleAt<WarningMs)return false;
        Since=now;Phase=CutPhase.Impact;
        // Retain the current geometry until its impact animation finishes.
        next=Attack==FractureAttack.Cleave?FractureAttack.Circles:FractureAttack.Cleave;
        due=now+random.Next(4500,7001)-WarningMs;
        VisibleAt=-1;
        return true;
    }
    public bool Contains(double x,double y){
        if(Attack==FractureAttack.Cleave)return (x-960)*X+(y-540)*Y>=-1e-7;
        foreach(var (cx,cy) in Centers){
            double dx=x-cx,dy=y-cy;
            if(dx*dx+dy*dy<=Radius*Radius)return true;
        }
        return false;
    }
    public static (long Hp,bool Revived) Resolve(long hp,long max,int effects){
        if(hp<=0 || (effects&10)!=10)return (hp,false);
        return hp==1?(Math.Max(1,max),true):(hp-1,false);
    }
}