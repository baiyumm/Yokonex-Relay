using System;
using System.Collections.Generic;
namespace Yokonex.Dodeca;

internal enum AttackOwner { Fracture, Fate11, Fish, Strip, Pool }
internal sealed class NativeAttack(AttackOwner owner,int repeatMs,params DemoPattern[] parts) {
    public readonly AttackOwner Owner=owner;
    public readonly DemoPattern[] Parts=parts;
    public readonly int RepeatMs=repeatMs;
    private long next;
    public bool Available(long now)=>now>=next;
    public void Connect(long now)=>next=RepeatMs==0?long.MaxValue:now+RepeatMs;
    public string Name=>Owner switch {
        AttackOwner.Fracture=>LockText.Names[3],
        AttackOwner.Fate11=>LockText.Names[4]+" · 11点",
        AttackOwner.Fish=>FloatingFish.Name,
        AttackOwner.Strip=>"贯穿长条",
        _=>"滞留圆圈"
    };
    static DemoPattern Cut(double degrees)=>new("bp_cleave_fixed","定点劈砍",[
        ("warningDelay",0),("spawnDelay",3000),("numPoints",1),
        ("posX_0",960),("posY_0",540),("rot_0",degrees)]);
    static DemoPattern Circles(ReadOnlySpan<(int X,int Y)> pts){
        List<(string,double)> args=[("warningDelay",0),("spawnDelay",3000),("trgBinary",1),
            ("radius",FractureRule.Radius),("numPoints",pts.Length)];
        for(int i=0;i<pts.Length;i++){args.Add(($"posX_{i}",pts[i].X));args.Add(($"posY_{i}",pts[i].Y));}
        return new("bp_circle_position","多点圆爆",args.ToArray());
    }
    public static NativeAttack Fracture(FractureRule c)=>new(AttackOwner.Fracture,0,
        c.Attack==FractureAttack.Cleave?Cut(c.Degrees):Circles(c.Centers));
    public static NativeAttack Wave(Volley w)=>new(AttackOwner.Fate11,0,Cut(w.Angle),Circles(w.Points));
    public static NativeAttack Lines(Extra[] lines,bool fish){
        var first=lines[0];
        List<(string,double)> args=[("warningDelay",0),("spawnDelay",first.Warn),("trgBinary",1),
            ("width",first.Size),("numLines",2*lines.Length)];
        // Native lines extend forward. Two opposing halves cover both ends even on a diagonal.
        int k=0;
        foreach(var a in lines){
            var (x,y,len)=a.StripOrigin();
            double u=Math.Cos(a.Angle*Math.PI/180),v=Math.Sin(a.Angle*Math.PI/180);
            for(int j=0;j<2;j++,k++){
                double d=len/2+(j==0?-10:10);
                args.Add(($"posX_{k}",x+u*d));args.Add(($"posY_{k}",y+v*d));
                args.Add(($"rot_{k}",(a.Angle+360+180*j)%360));
            }
        }
        return new(fish?AttackOwner.Fish:AttackOwner.Strip,0,
            new DemoPattern("bp_line_direction","贯穿长条",args.ToArray()));
    }
    public static NativeAttack Pool(Extra a,bool fish){
        var owner=fish?AttackOwner.Fish:AttackOwner.Pool;
        if(a.Duration<=a.Period)return new(owner,0,new DemoPattern("bp_circle_position","水爆",[
            ("warningDelay",0),("spawnDelay",a.Warn),("radius",a.Size),("trgBinary",1),
            ("numPoints",1),("posX_0",a.X),("posY_0",a.Y)]));
        // pjb_water whirlpool has a base radius of 195. Keep the radius constant.
        double scale=a.Size/195.0;
        return new(owner,a.Period,new DemoPattern("bp_water_targeted","滞留水涡",[
            ("warningDelay",0),("spawnDelay",a.Warn),("eraseDelay",a.Warn+a.Duration),
            ("scale",scale),("scaleEnd",scale),("numPoints",1),("posX_0",a.X),("posY_0",a.Y)]));
    }
}
