using System;
using System.Collections.Generic;
using System.Linq;
namespace Yokonex.Dodeca;

internal sealed record Accessory(int Id,string Key,string Name,bool Ring,int Effects);
internal sealed class AccessoryLibrary {
    private readonly Dictionary<int,Accessory> entries=new();
    private readonly List<int> order=new();
    private readonly List<int> locks=new();
    private readonly HashSet<string> active=new(StringComparer.Ordinal);
    public IReadOnlyList<int> Selected=>order;
    public IReadOnlyList<int> Locks=>locks;
    public StatusAccessories Status {get;}=new();
    public int Effects {get;private set;}
    public bool Active(string key)=>active.Contains(key);
    public bool Has(int id)=>order.Contains(id);
    public bool Known(int id)=>entries.ContainsKey(id);
    public Accessory this[int id]=>entries[id];
    public int Count=>entries.Count;
    public void Register(Accessory item)=>entries[item.Id]=item;
    public int LockIndex(int id)=>Known(id)?entries[id].Key switch {
        "tr_bind_0"=>0,"tr_bind_1"=>1,"tr_bind_2"=>2,"tr_bind_3"=>3,"tr_bind_4"=>4,_=>-1
    }:-1;
    public void Clear(){
        Status.Reset();
        order.Clear();pulses.Clear();active.Clear();locks.Clear();Effects=0;
    }
    public void Toggle(int id){
        if(!entries.TryGetValue(id,out var item))return;
        if(item.Key=="tr_nothing"){Clear();return;}
        if(!order.Remove(id))order.Add(id);
        else {pulses.Remove(item.Key);Status.Remove(item.Key);}
        Effects=0;
        active.Clear();
        locks.Clear();
        foreach(int entry in order){
            var selected=entries[entry];
            active.Add(selected.Key);
            Effects|=selected.Effects;
            int index=LockIndex(entry);
            if(index>=0)locks.Add(index);
        }
    }
    private static readonly string[] skillItems=["tr_steady_flame","tr_sharp_fang","tr_scholar_cap","tr_golden_buckler"];
    private readonly Dictionary<string,long> pulses=new();
    public void Cast(int slot,long now){
        if((uint)slot<4 && Active(skillItems[slot]))pulses[skillItems[slot]]=now;
    }
    public double Pulse(string key,long now){
        if(!Active(key)||!pulses.TryGetValue(key,out long start))return 0;
        return Math.Clamp(1-(now-start)/450.0,0,1);
    }
}

internal sealed class GridPress {
    private bool down;
    public void Reset()=>down=false;
    public bool Read(bool held,bool pressed){
        bool fire=!down && (pressed || held);
        down=held;
        return fire;
    }
    public static bool Repeat(int target,int native,bool changed)=>target>=0 && target==native && !changed;
    public static int Hit(IReadOnlyList<(int Id,double X,double Y)> cells,double x,double y,double halfW,double halfH){
        double best=double.MaxValue;
        int id=-1;
        foreach(var cell in cells){
            double dx=Math.Abs(x-cell.X),dy=Math.Abs(y-cell.Y);
            if(dx>=halfW || dy>=halfH || dx*dx+dy*dy>=best)continue;
            best=dx*dx+dy*dy;
            id=cell.Id;
        }
        return id;
    }
}
