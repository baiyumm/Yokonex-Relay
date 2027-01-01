using System;
using System.Linq;
using System.Globalization;
namespace Yokonex.Dodeca;

internal enum Source { Primary, Secondary, Special, Defensive, Loot, Status, Other, Enrage }
internal sealed class DamageMeter {
    public readonly double[] Loss=new double[8];
    public int Hits {get;private set;}
    public double Total {get;private set;}
    public bool Active {get;private set;}
    public double RawPlayer {get;private set;}
    public double AdjustedPlayer {get;private set;}
    public double PlayerLoss {get;private set;}
    public void Begin(){
        Array.Clear(Loss);Hits=0;Total=RawPlayer=AdjustedPlayer=PlayerLoss=0;Active=true;
    }
    public void Finish()=>Active=false;
    public static Source Classify(long hb,bool player,bool status){
        if(!player)return Source.Other;
        if(status || hb==-1)return Source.Status;
        return hb switch {
            1=>Source.Primary,2=>Source.Secondary,3=>Source.Special,4=>Source.Defensive,
            >=5 and <=10=>Source.Loot,_=>Source.Other
        };
    }
    public void Add(Source source,double before,double after,double raw=0,double adjusted=0,bool player=false){
        if(!Active || !double.IsFinite(before) || !double.IsFinite(after) || before<=0 || after>=before)return;
        double lost=before-Math.Max(0,after);
        Loss[(int)source]+=lost;
        Total+=lost; Hits++;
        if(player){
            PlayerLoss+=lost;
            RawPlayer+=raw;
            AdjustedPlayer+=adjusted;
        }
    }
    public static string Amount(double n)=>n.ToString("0.##",CultureInfo.InvariantCulture);
    public string Report(){
        var bySource=Enum.GetValues<Source>().Where(k=>Loss[(int)k]>0)
            .Select(k=>k+"="+Amount(Loss[(int)k]));
        return $"Meter hits={Hits} total={Amount(Total)} playerRaw={Amount(RawPlayer)} adjusted={Amount(AdjustedPlayer)} playerLoss={Amount(PlayerLoss)} "+string.Join(" ",bySource);
    }
}
