using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;
namespace Yokonex.Dodeca;

internal sealed class Potions {
    private readonly Dictionary<int,double> progress=new();
    private bool active,greed,prideBroken;
    public bool Wrath {get;private set;}
    public bool Gluttony {get;private set;}
    public bool Pride {get;private set;}
    public bool Lust {get;private set;}
    public bool Sloth {get;private set;}
    public bool Envy {get;private set;}
    public bool TrackHp=>Gluttony || (Pride && !prideBroken);
    public bool NeedsTick=>TrackHp || Pride || Envy;
    private int heals,steps,procs;
    private long nextPride,lastTick,envyTime;
    public void ClearArea(){Begin(false);heals=steps=procs=0;}
    public void Begin(bool solo,long time=0){
        active=solo;
        greed=Wrath=Gluttony=Pride=Lust=Sloth=Envy=prideBroken=false;
        nextPride=envyTime=0;lastTick=time;
        progress.Clear();
    }
    // Native potion slots are removed by the game between areas. Never
    // carry a marker into the next fight without a fresh inventory trigger.
    public bool Mark(string message){
        if(!active || !message.Contains("873531",StringComparison.Ordinal))return false;
        var match=Regex.Match(message,@"^\s*tset_debug\s+(873531[1-7])\s+\1\s+time\s+\d+\s*$");
        if(!match.Success)return false;
        switch(match.Groups[1].Value){
            case "8735311":greed=true;break;
            case "8735312":Wrath=true;break;
            case "8735313":Gluttony=true;break;
            case "8735314":Pride=true;break;
            case "8735315":Lust=true;break;
            case "8735316":Sloth=true;break;
            case "8735317":Envy=true;break;
        }
        return true;
    }
    public (int Gold,int Penalties) End(){
        bool pay=active && greed;
        Begin(false);
        return pay?(8,2):(0,0);
    }
    public int CountProc(string message){
        if(!active || (!Lust && !Sloth) || !message.Contains("873532",StringComparison.Ordinal))return 0;
        if(Lust && Regex.IsMatch(message,@"^\s*tset_debug\s+8735325\s+8735325\s+time\s+\d+\s*$"))
            return ++procs%10==0?1:0;
        if(Sloth && Regex.IsMatch(message,@"^\s*tset_debug\s+8735326\s+8735326\s+time\s+\d+\s*$"))
            return ++steps%20==0?1:0;
        return 0;
    }
    public int Heal(long restored){
        if(!Gluttony || restored<=0 || restored>999)return 0;
        heals+=(int)restored;
        int count=heals/3;
        heals%=3;
        return count;
    }
    public int PrideCount {get;private set;}
    public int Hurt(long time,long revivedMax,bool normalBoss){
        PrideCount=0;
        int count=Heal(revivedMax);
        if(!normalBoss || !Pride || prideBroken)return count;
        prideBroken=true;
        nextPride=time+10000;
        PrideCount=2;
        return count+2;
    }
    public int Tick(long time,bool aboveHalf){
        PrideCount=0;
        if(!active || time<=lastTick)return 0;
        if(Envy && aboveHalf)envyTime+=time-lastTick;
        lastTick=time;
        int count=(int)(envyTime/10000);
        envyTime%=10000;
        if(prideBroken && time>=nextPride){
            int due=1+(int)((time-nextPride)/10000);
            nextPride+=10000L*due;
            PrideCount=due;
            count+=due;
        }
        return count;
    }
    public static bool AboveHalf(double hp,double max)=>max>0 && hp>max*0.5;
    public double Scale(double damage,bool player,bool moving=false,bool aboveHalf=false,int growthBonus=0){
        if(!player || damage<=0)return damage;
        int bonus=growthBonus+(Wrath?30:0)+(Pride && !prideBroken?80:0)+(Sloth && !moving?60:0)+(Envy && aboveHalf?60:0);
        return damage*((100+bonus)/100.0);
    }
    public int Damage(int boss,double maximum,double before,double after){
        if(!Wrath || boss<0 || !double.IsFinite(maximum) || maximum<=0 ||
           !double.IsFinite(before) || !double.IsFinite(after) || before<=0 || after>=before)return 0;
        double lost=Math.Min(maximum,before-Math.Max(0,after));
        double percent=progress.GetValueOrDefault(boss)+lost/maximum*100;
        int count=(int)Math.Floor((percent+1e-9)/33);
        progress[boss]=Math.Max(0,percent-33*count);
        return count;
    }
}
