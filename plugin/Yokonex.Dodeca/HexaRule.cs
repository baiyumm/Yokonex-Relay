using System;
namespace Yokonex.Dodeca;
internal static class HexaRule {
    public static double Outgoing(double finalAmount,int effects,bool playerSource)=>
        playerSource && (effects&4)!=0 && finalAmount>0 ? finalAmount*0.5 : finalAmount;
    public static bool Convert(int effects,bool enragePattern,long flags,bool explicitPulse)=>
        (effects&4)!=0 && enragePattern && (flags>=0 ? (flags&4)!=0 : explicitPulse);
    public static (double BossCost,long Hp,bool Revived) Pulse(double bossMax,long hp,long max,int effects){
        if((effects&4)==0 || hp<=0 || bossMax<=0)return (0,hp,false);
        bool linked=(effects&2)!=0;
        bool revived=linked && hp==1;
        return (bossMax/20.0,revived?Math.Max(1,max):linked?hp-1:hp,revived);
    }
}

// Deferred damage executes after the spawning pattern has returned.
internal sealed class EnrageWarnings {
    private readonly System.Collections.Generic.HashSet<int> sources=new();
    public bool Mark(int source)=>source>=0 && sources.Add(source);
    public bool Matches(int source,long flags)=>flags>=0 && (flags&4)!=0 && sources.Contains(source);
    public void Reset()=>sources.Clear();
}
