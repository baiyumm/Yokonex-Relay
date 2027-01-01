using System;

namespace Yokonex.Dodeca;

internal sealed record CircleOptions(int First,int Min,int Max,int Window,int Radius){
    // Seconds between appearances. Min=Max=0 is a one-shot.
    public static CircleOptions Once(int delay=0,int window=5,int radius=160)=>
        Create(delay,0,0,window,radius);
    public static CircleOptions Fixed(int first,int interval,int window=5,int radius=160)=>
        Create(first,interval,interval,window,radius);
    public static CircleOptions Randomized(int min,int max,int window=5,int radius=160)=>
        Create(-1,min,max,window,radius);
    private static CircleOptions Create(int first,int min,int max,int window,int radius){
        if(first is <-1 or >3600 || window is <1 or >60 || radius is <80 or >300 ||
           min<0 || max<min || max>3600 || (min==0 && (first<0 || max!=0)) ||
           (min!=0 && min<=window))throw new ArgumentOutOfRangeException(nameof(min));
        return new(first,min,max,window,radius);
    }
}

internal sealed class SafeCircle(CircleOptions options,Random rng,long start){
    public readonly int Radius=options.Radius;
    public int X {get;private set;}
    public int Y {get;private set;}
    public long Now {get;private set;}=start;
    public long Due {get;private set;}=-1;
    public long Next {get;private set;}=start+1000L*(options.First<0?rng.Next(options.Min,options.Max+1):options.First);
    public bool Active {get;private set;}
    public bool? Result {get;private set;}
    private long shown=-1;
    public double Left=>Due<0?1:Math.Clamp((Due-Now)/(options.Window*1000.0),0,1);
    public void Drawn(){
        if(!Active)return;
        if(shown<0 || Now-shown>350)Due=Now+options.Window*1000L;
        shown=Now;
    }
    public bool Contains(double x,double y)=>(x-X)*(x-X)+(y-Y)*(y-Y)<=Radius*Radius;
    public bool? Step(long now,double x,double y){
        if(now<Now)return null;
        Now=now;
        if(!Active){
            if(now<Next){
                if(now-Due>=400)Result=null;
                return null;
            }
            Result=null;
            // Keep the whole ring inside the arena and away from the HUD.
            X=rng.Next(180+Radius,1741-Radius);
            Y=rng.Next(100+Radius,981-Radius);
            Active=true;
            shown=Due=-1;
        }
        if(!double.IsFinite(x+y) || shown<0 || now-shown>350){
            shown=Due=-1;
            return null;
        }
        if(now<Due)return null;
        Active=false;
        int seconds=rng.Next(options.Min,options.Max+1);
        Next=seconds==0?long.MaxValue:Due+(seconds-options.Window)*1000L;
        Result=Contains(x,y);
        return Result;
    }
}
