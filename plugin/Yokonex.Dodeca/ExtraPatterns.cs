using System;
using System.Collections.Generic;
namespace Yokonex.Dodeca;

internal enum ExtraKind { Strip, Pool, Chain, Minion }
// World units, degrees clockwise from +X, and game milliseconds.
internal sealed record Extra(ExtraKind Kind,double X,double Y,double Size,int Warn,int Duration,
    int Period=1000,double Angle=0,double Health=0) {
    public static Extra Strip(double x,double y,double width,double degrees,int warn=3000)=>
        new(ExtraKind.Strip,x,y,width,warn,350,Angle:degrees);
    public static Extra Pool(double x,double y,double radius,int duration,int warn=3000,int period=1000)=>
        new(ExtraKind.Pool,x,y,radius,warn,duration,period);
    public static Extra Chain(double x,double y,double length,int duration,int warn=1500)=>
        new(ExtraKind.Chain,x,y,length,warn,duration);
    public static Extra Minion(double x,double y,double radius,double hp,int period=4500,int lifetime=60000)=>
        new(ExtraKind.Minion,x,y,radius,0,lifetime,period,Health:hp);
    public bool Valid=>double.IsFinite(X+Y+Size+Angle+Health) && X is >=0 and <=1920 && Y is >=0 and <=1080 &&
        Size is >0 and <=2400 && Duration is >0 and <=3600000 && Warn is >=0 and <=60000 &&
        Period>=100 && (Kind!=ExtraKind.Minion || Health>0);
    public (double X,double Y,double Length) StripOrigin(){
        // Project arena corners onto the strip so both ends are outside the field.
        double angle=Angle*Math.PI/180,u=Math.Cos(angle),v=Math.Sin(angle);
        double center=(960-X)*u+(540-Y)*v;
        double half=960*Math.Abs(u)+540*Math.Abs(v)+40;
        return (X+(center-half)*u,Y+(center-half)*v,2*half);
    }
    public bool Contains(double x,double y){
        double dx=x-X,dy=y-Y;
        if(Kind!=ExtraKind.Strip)return dx*dx+dy*dy<=Size*Size;
        double a=Angle*Math.PI/180;
        return Math.Abs(dy*Math.Cos(a)-dx*Math.Sin(a))<=Size/2+1e-7;
    }
}

internal sealed class Plan(Extra spec,long first,int min,int max){
    public long Next=first;
    public Extra? Take(long t,Random rng){
        if(t<Next)return null;
        Next=min==0?long.MaxValue:t+rng.Next(min,max+1);
        return spec;
    }
}

internal sealed class ActiveExtra(Extra spec){
    public Extra Spec {get;private set;}=spec;
    public bool FromFish {get;init;}
    public void Move(double x,double y)=>Spec=Spec with {X=x,Y=y};
    public long Start=-1,LastSeen=-1,NextHit,Flash=-1;
    public double Hp=spec.Health;
    private bool fired;
    private int volley;
    private readonly Dictionary<(int,long),long> contacts=new();
    public long Impact=>Start+Spec.Warn;
    private long warningAt=-1,burstAt=-1;
    public bool TakeVisual(long now,out bool warning){
        warning=now<Impact;
        if(Start<0 || Spec.Kind is not (ExtraKind.Pool or ExtraKind.Strip) ||
            now-LastSeen>350 || Expired(now))return false;
        if(warning){
            if(warningAt==Start || Impact-now<120)return false;
            warningAt=Start;
        }else{
            if(burstAt==Start || now-Impact>180)return false;
            burstAt=Start;
        }
        return true;
    }
    public bool Expired(long now)=>Start>=0 && (now>=Impact+Spec.Duration || (Spec.Kind==ExtraKind.Minion && Hp<=0));
    public void Show(long now){
        if(Start<0 || (now-LastSeen>350 && LastSeen<Impact))Start=now;
        LastSeen=now;
    }
    public bool Strike(long now,double x,double y){
        if(Start<0 || now<Impact || now-LastSeen>350 || Expired(now) || now<NextHit)return false;
        if(Spec.Kind==ExtraKind.Strip || (Spec.Kind==ExtraKind.Pool && Spec.Duration<=Spec.Period)){
            if(fired)return false;
            fired=true;
        }else if(Spec.Kind!=ExtraKind.Pool)return false;
        if(!Spec.Contains(x,y))return false;
        NextHit=now+Spec.Period;
        return true;
    }
    public Extra? Aim(long t,double px,double py){
        if(Spec.Kind!=ExtraKind.Minion || Start<0 || t-LastSeen>350 || Expired(t) ||
           t<Start+Spec.Period || t<NextHit || !double.IsFinite(px+py))return null;
        NextHit=t+Spec.Period;
        return volley++%2==0
            ? Extra.Strip(Spec.X,Spec.Y,150,Math.Atan2(py-Spec.Y,px-Spec.X)*180/Math.PI,1800)
            : Extra.Pool(Math.Clamp(px,0,1920),Math.Clamp(py,0,1080),145,3500,1800);
    }
    public bool Damage(long t,int pattern,long projectile,double amount,bool intersects,bool continuous=false){
        if(!intersects || Start<0 || Spec.Kind!=ExtraKind.Minion || Expired(t) || t-LastSeen>350 ||
           !double.IsFinite(amount) || amount<=0)return false;
        var key=(pattern,projectile);
        if(contacts.TryGetValue(key,out long last) && (!continuous || t-last<500))return false;
        contacts[key]=t;
        Flash=t;
        Hp=Math.Max(0,Hp-amount);
        return true;
    }
    private readonly Dictionary<(int,long),(long Time,double X,double Y)> tracks=new();
    public bool Bullet(long now,int pattern,long projectile,double x,double y,double radius){
        var key=(pattern,projectile);
        bool known=tracks.TryGetValue(key,out var prior);
        tracks[key]=(now,x,y);
        if(known && now>=prior.Time && now-prior.Time<=100 &&
           Math.Abs(prior.X-x)+Math.Abs(prior.Y-y)<500)
            return Segment(prior.X,prior.Y,x,y,radius);
        return Overlap(x,y,radius);
    }
    public bool Contact(string shape,double x,double y,double a,double b,double width){
        if(!double.IsFinite(x+y+a+b))return false;
        double angle=a*Math.PI/180,dx=Math.Cos(angle),dy=-Math.Sin(angle);
        return shape switch{
            "circle"=>Overlap(x,y,a),
            "bullet"=>Overlap(x,y,Math.Clamp(double.IsFinite(width)?width:6,2,50)),
            "line"=>Segment(x,y,x+dx*width,y+dy*width,Math.Abs(b)/2),
            "ray"=>Segment(x,y,x+dx*2400,y+dy*2400,Math.Abs(b)/2),
            "cone"=>Overlap(x,y,width) && ((Spec.X-x)*dx+(Spec.Y-y)*dy>=
                Math.Sqrt(Math.Pow(Spec.X-x,2)+Math.Pow(Spec.Y-y,2))*Math.Cos(b*Math.PI/360)-Spec.Size),
            _=>false
        };
    }
    public bool Overlap(double x,double y,double radius){
        double dx=Spec.X-x,dy=Spec.Y-y,r=Spec.Size+radius;
        return radius>=0 && dx*dx+dy*dy<=r*r;
    }
    public bool Segment(double x,double y,double ex,double ey,double radius){
        double dx=ex-x,dy=ey-y,len=dx*dx+dy*dy;
        double u=len==0?0:Math.Clamp(((Spec.X-x)*dx+(Spec.Y-y)*dy)/len,0,1);
        return Overlap(x+dx*u,y+dy*u,radius);
    }
}
