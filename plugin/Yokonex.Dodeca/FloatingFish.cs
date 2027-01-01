using System;
namespace Yokonex.Dodeca;

internal sealed class FloatingFish(Random rng){
    public const string Key="tr_floating_fish",Name="浮空小鱼",Description="浮空小鱼会不断向你发动攻击。";
    public const string Original="一条神秘地漂浮着的鱼，仿佛在空中游泳。#这在JRPG风格的奇幻场景中很常见。#基于战利品和技能的冷却时间总和改变大小。";
    public const int Radius=65;
    public ActiveExtra? Body {get;private set;}
    public int Boss {get;private set;}
    public long SpawnAt {get;private set;}
    public long AttackAt {get;private set;}
    private long last;
    private double vx,vy;
    public bool Spawn(long t,int boss,double max){
        if(Body!=null || t<SpawnAt || boss<0 || max<=0 || !double.IsFinite(max))return false;
        Boss=boss;
        Body=new ActiveExtra(Extra.Minion(rng.Next(180,1741),rng.Next(150,931),Radius,max*.2,10000,3600000)){FromFish=true};
        AttackAt=t+10000;last=t;
        Direction(rng.NextDouble()*Math.Tau);
        return true;
    }
    private void Direction(double angle){vx=78*Math.Cos(angle);vy=78*Math.Sin(angle);}
    public void Swim(long t){
        if(Body==null || t<=last)return;
        double dt=(t-last)/1000.0;last=t;
        var a=Body.Spec;
        double x=a.X+dt*vx,y=a.Y+dt*vy;
        int nx=x<Radius?1:x>1920-Radius?-1:0;
        int ny=y<Radius?1:y>1080-Radius?-1:0;
        if(nx!=0 || ny!=0){
            // At corners keep both inward constraints.
            double spread=nx*ny==0?Math.PI/3:Math.PI/12;
            Direction(Math.Atan2(ny,nx)+(rng.NextDouble()*2-1)*spread);
        }
        Body.Move(Math.Clamp(x,Radius,1920-Radius),Math.Clamp(y,Radius,1080-Radius));
    }
    public double Defeat(long t){
        if(Body==null || Body.Hp>0)return 0;
        double cost=Body.Spec.Health/4;
        Body=null;SpawnAt=t+10000;
        return cost;
    }
    public Extra[] Fire(long t,double x,double y){
        if(Body==null || Body.Hp<=0 || Body.Start<0 || t-Body.LastSeen>350 || t<AttackAt || !double.IsFinite(x+y))return [];
        AttackAt=t+10000;
        x=Math.Clamp(x,0,1920);y=Math.Clamp(y,0,1080);
        double angle=Math.Atan2(y-Body.Spec.Y,x-Body.Spec.X)*180/Math.PI;
        Extra Drop(int offset)=>Extra.Pool(Math.Clamp(x+offset*Math.Sin(angle*Math.PI/180),0,1920),
            Math.Clamp(y-offset*Math.Cos(angle*Math.PI/180),0,1080),108,350,offset==0?1700:offset<0?2200:2700);
        return rng.Next(4) switch{
            0=>[Extra.Strip(x,y,200,angle,2100)],
            1=>[Extra.Strip(x,y,125,angle,2600),Extra.Strip(x,y,125,angle+90,2600)],
            2=>[Extra.Pool(x,y,165,4000,2000)],
            _=>[Drop(0),Drop(-240),Drop(240)]
        };
    }
}
