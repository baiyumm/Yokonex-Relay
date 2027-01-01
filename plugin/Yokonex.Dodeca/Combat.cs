using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

#nullable enable
namespace Yokonex.Dodeca;
internal sealed class Combat(Action<string> output,Func<long>? clock=null) {
    private long hp=-1;
    private readonly Dictionary<string,long> gems=new();
    private static readonly string[] keys=["it_sapphire_violin","it_emerald_chestplate","it_amethyst_bracelet","it_topaz_charm","it_ruby_circlet","it_phoenix_charm"];
    private long lootUntil;
    public static bool Limited(string key)=>Array.IndexOf(keys,key)>=0;
    public bool Tracking=>Active || Environment.TickCount64<lootUntil;
    public bool Active {get;private set;}
    private void Emit(int id,params (string name,string value)[] extra) {
        long now=Now;
        string tag=(8735200+id).ToString();
        string Line(string k,string v)=>$"tset_debug     {k}     {v}        time {now}\r\n";
        string lines=Line(tag,tag);
        foreach(var (key,value) in extra)lines+=Line(key,value);
        output(lines);
    }
    // The optional item sheet filters for 1P. Keep simultaneous procs distinct.
    public void LootMessage(string message){
        if(!message.Contains("8735",StringComparison.Ordinal))return;
        var match=Regex.Match(message,@"^\s*tset_debug\s+(873551[1-8]|8735214)\s+\1\s+time\s+\d+\s*$");
        if(!match.Success)return;
        int tag=int.Parse(match.Groups[1].Value);
        PenaltyFrom(tag==8735214?"旧版役次元战利品":LootNames[tag-8735511]);
    }
    public void Reset(){End();Emit(0);}
    public void Start(long current){
        gems.Clear();hp=current;Active=true;Emit(1);
    }
    public void End(){Active=false;hp=-1;lootUntil=0;}
    public bool Sample(long current){
        if(!Active || current<0)return false;
        long prev=hp;hp=current;
        if(prev<=current)return false;
        if(current==0){End();lootUntil=Environment.TickCount64+350;}
        Emit(2,("r_hp",current.ToString()));
        return true;
    }
    // An Octa revival never closes the fight. A standalone Octa only reports death.
    public void OctaHit(long restored,bool revived,bool relay){
        if(relay && Active){
            hp=restored;
            Emit(2,("r_hp",restored.ToString()));
        }
        if(revived)Emit(12);
    }
    // Keep pending hits across End(): a lethal Floof can close the fight immediately.
    private long Now=>clock?.Invoke()??Environment.TickCount64;
    private static readonly string[] LootNames=["役次元枪","役次元匕首","役次元刀","役次元盾","役次元怀表","役次元披风","役次元沙漏","役次元项链"];
    private readonly Queue<string> pendingPenalties=new();
    private readonly Queue<(string Name,long Until)> notices=new();
    public Action<string>? OnPenalty {get;set;}
    public IReadOnlyCollection<(string Name,long Until)> Notices {
        get{
            long now=Now;
            while(notices.Count>0 && notices.Peek().Until<=now)notices.Dequeue();
            return notices;
        }
    }
    private long nextPenalty;
    public void Penalty(int count=1)=>PenaltyFrom("惩罚",count);
    public void PenaltyFrom(string name,int count=1){
        for(int i=0;i<count;i++)pendingPenalties.Enqueue(name);
        PumpPenalties();
    }
    public void PumpPenalties(){
        if(pendingPenalties.Count==0 || Now<nextPenalty)return;
        // Schedule from actual delivery so a stalled frame never causes a burst.
        string source=pendingPenalties.Dequeue();
        Emit(14);
        nextPenalty=Now+350;
        _=Notices;
        notices.Enqueue((source,Now+3000));
        OnPenalty?.Invoke(source);
    }
    public void Enrage()=>Emit(13);
    public void Shield(){if(Active)Emit(3);}
    public static int Skill(string key){
        if(!key.StartsWith("mv_",StringComparison.Ordinal))return -1;
        var match=Regex.Match(key,@"^mv_[a-zA-Z0-9_]+_([0-3])(?:_[a-zA-Z]+)?$");
        return match.Success?match.Groups[1].Value[0]-'0':-1;
    }
    public void Cast(string key){
        int slot=Skill(key);
        if(Active && slot>=0)Emit(5+slot);
    }
    public void Loot(string key,long count){
        int index=Array.IndexOf(keys,key);
        if(!Tracking || index<0 || count<0 || count>99 || (gems.TryGetValue(key,out long last) && last==count))return;
        // Use a stable virtual slot per gem type in the relay protocol.
        Emit(11,("u_link",key),($"ths{index}_sqVar0",count.ToString()));
        gems[key]=count;
    }
}
