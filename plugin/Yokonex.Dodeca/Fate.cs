using System;
using System.Collections.Generic;
namespace Yokonex.Dodeca;

internal sealed class Fate(Random dice,Action<string> record,Action<int> relayPenalty) {
    public static readonly string[] Titles=["等待投掷","大失败","祸不单行","双重代价","禁忌之技","错乱回声","万籁俱寂","封印","时滞","铅足","厄运重掷","末日四重奏","透支未来","希望破灭","命数折半","诸事不顺","永不停步","昨日重现","小小代价","平安无事","大成功"];
    public static readonly string[] Skills=["主技能","次技能","特殊","防御"];
    static readonly string[] events=["受击","格挡","阵亡","主技能","次技能","特殊技能","防御技能","战利品耗尽","狂暴","惩罚","战斗开始"];
    public long Now,Next;
    public int Face,Previous,RandomCasts,Debt,Penalties;
    public bool Half,NoJackpot;
    public string Message="";
    public long MessageEnd;
    public readonly long[] Until=new long[21],Mute=new long[4],Curse=new long[4];
    public readonly List<Volley> Waves=new();
    public int Refresh;
    public bool Luck;
    long stillFrom,cooldownUntil;
    public double MovementSpeed(double current,long time){
        if(!Has(9) || time<Now || time>=Until[9] || current<=1.5 || !double.IsFinite(current))return current;
        // Native movement speed is 7.9 + 0.7 per rank, bounded below by 1.5.
        return Math.Max(1.5,current-3*0.7);
    }
    public string Result="";
    readonly List<int> chain=new();
    public bool Has(int id)=>Until[id]>Now;
    public bool Block(int slot)=>slot>=0 && slot<4 && (Has(6)||Mute[slot]>Now);
    public void Start(long t){Now=t; Next=t+10000;}
    public void Tick(long t,bool moving){
        Now=t;
        if(t>=Next){
            int value=dice.Next(1,NoJackpot?20:21);
            if(Half)value=Math.Max(1,value/2);
            Roll(value);
        }
        if(!Has(16) || t<cooldownUntil)return;
        if(moving){stillFrom=t;return;}
        if(t-stillFrom<500)return;
        // No stationary time accrues during the unconditional cooldown.
        stillFrom=cooldownUntil=t+500;
        Penalty(1,16);
        record($"D20 stop t={t} cooldownUntil={cooldownUntil} earliest={cooldownUntil+500}");
    }
    public void Roll(int value){
        Previous=Face;Face=value;Next=Now+10000;Half=false;
        Result="";chain.Clear();
        int budget=16;
        void Apply(int n,int depth){
            if(depth>5 || budget--<=0)return;
            if(depth>0)chain.Add(n);
            Result+=(Result==""?"":" + ")+n;
            switch(n){
                case 1:Penalty(2,1);Apply(dice.Next(3,20),depth+1);break;
                case 2:
                    int a=dice.Next(3,20),b=dice.Next(3,19);
                    Apply(a,depth+1);Apply(b>=a?b+1:b,depth+1);break;
                case 3:Penalty(2,3);break;
                case 4:Curse[dice.Next(4)]=Now+8000;break;
                case 5:RandomCasts+=6;break;
                case 6:Until[n]=Now+5000;break;
                case 7:Mute[dice.Next(4)]=Now+8000;break;
                case 8:case 9:case 15:Until[n]=Now+8000;break;
                case 10:Apply(dice.Next(1,7),depth+1);break;
                case 11:Waves.Add(new Volley(dice,Now));break;
                case 12:Debt++;break;
                case 13:NoJackpot=true;break;
                case 14:Half=true;Next=Now+5000;break;
                case 16:Until[n]=Now+8000;stillFrom=Math.Max(Now,cooldownUntil);break;
                case 17:if(Previous is >0 and <20 && Previous!=17)Apply(Previous,depth+1);break;
                case 18:Penalty(1,18);break;
                case 19:break;
                case 20:Refresh=15;Luck=true;Until[n]=Now+10000;break;
            }
        }
        Apply(value,0);
        record($"D20 t={Now} roll={Result} next={Next} mute={Array.IndexOf(Mute,Now+8000)} curse={Array.IndexOf(Curse,Now+8000)}");
    }
    public int PenaltyFace {get;private set;}
    public void Penalty(int count=1,int face=11){
        PenaltyFace=face;
        Penalties+=count;
        relayPenalty(count);
        Notify(count==2?"惩罚 x2":"惩罚");
    }
    void Notify(string text){
        Message=text;MessageEnd=Now+2300;record($"D20 notice t={Now} {text} total={Penalties}");
    }
    public int Cast(int slot){
        if((uint)slot>=4)return 0;
        if(Curse[slot]>Now)Penalty(1,4);
        if(RandomCasts>0){
            RandomCasts--;
            var name=events[dice.Next(events.Length)];
            if(name=="惩罚")Penalty(1,5);
            else Notify("本地 · "+name);
        }
        var extra=Debt*10000;Debt=0;return extra;
    }
    public IEnumerable<(string,long)> Rows(){
        if(Now<(Next-(Half?5000:10000))+3000){
            for(int j=0;j<Math.Min(chain.Count,4);j++)yield return ("追加 · "+Titles[chain[j]],-chain[j]);
        }
        for(int i=0;i<4;i++){
            if(Curse[i]>Now)yield return ("禁忌 · "+Skills[i],Curse[i]-Now);
            if(Mute[i]>Now)yield return ("封锁 · "+Skills[i],Mute[i]-Now);
        }
        if(Has(6))yield return ("全部技能封锁",Until[6]-Now);
        if(Has(8))yield return ("全局冷却 +0.4 秒",Until[8]-Now);
        if(Has(9))yield return ("移速降低三档",Until[9]-Now);
        if(Has(15))yield return ("概率效果失效",Until[15]-Now);
        if(Has(16))yield return (Now<cooldownUntil?"停步惩罚冷却中":"停步满 0.5 秒受罚",Until[16]-Now);
        if(Has(20))yield return ("兔兔好运",Until[20]-Now);
        if(RandomCasts>0)yield return ("随机事件剩余次数",-RandomCasts);
        if(Debt>0)yield return ("下个技能延长秒数",-Debt*10);
        if(NoJackpot)yield return ("本场无大成功",0);
        if(Half)yield return ("下次点数折半",0);
        foreach(var wave in Waves)yield return ("末日四重奏 · "+(wave.Index+1)+"/4",Math.Max(0,wave.Due-Now));
        if(MessageEnd>Now)yield return (Message,0);
    }
}

internal sealed class Volley(Random random,long now){
    public int Index;
    public long Due=now+3000;
    public long Visible=-1,Last=-1;
    public bool Warned;
    public double Angle=random.Next(360);
    public readonly (int X,int Y)[] Points=Pick(random);
    static (int,int)[] Pick(Random r)=>[(r.Next(150,811),r.Next(120,461)),(r.Next(1110,1771),r.Next(120,461)),
        (r.Next(150,811),r.Next(620,961)),(r.Next(1110,1771),r.Next(620,961))];
    public void Drawn(long now){
        if(Visible<0 || now-Last>350){Visible=now;Due=now+3000;}
        Last=now;
    }
    public bool Ready(long now)=>Visible>=0 && now-Last<=350 && now>=Due;
    public bool Hit(double x,double y){
        double a=Angle*Math.PI/180;
        if((x-960)*Math.Cos(a)+(y-540)*Math.Sin(a)>=0)return true;
        foreach(var p in Points)if(Math.Pow(x-p.X,2)+Math.Pow(y-p.Y,2)<=40000)return true;
        return false;
    }
    public bool Advance(long now){
        if(++Index>=4)return false;
        Angle=random.Next(360);Pick(random).CopyTo(Points,0);
        Due=now+3000;Visible=Last=-1;Warned=false;
        return true;
    }
}