using System;
using System.Text.RegularExpressions;
namespace Yokonex.Dodeca;

// Inventory markers are refreshed each battle. Only adventureStart clears progress.
internal sealed class Growth {
    private int owned,finished;
    private long balance=-1;
    public int Potions {get;private set;}
    public int Wins {get;private set;}
    public int Spent {get;private set;}
    public bool Has(int id)=>(owned & (1<<id))!=0;
    public bool Any=>owned!=0;
    public static int Item(string key)=>key switch{
        "it_yokonex_cauldron"=>1,"it_yokonex_bank"=>2,
        "it_yokonex_banner"=>3,"it_yokonex_journal"=>4,_=>0
    };
    public int Bonus=>8*((Has(1)?Potions:0)+(Has(3)?Wins:0));
    public int Counter(int id,long level)=>id switch{
        1=>Potions,2=>20-Spent,3=>Wins,4=>(int)Math.Max(0,level),_=>0
    };
    public static int Code(string msg){
        if(!msg.Contains("87354",StringComparison.Ordinal))return 0;
        if(Regex.IsMatch(msg,@"^\s*tset_debug\s+8735442\s+8735442\s+time\s+\d+\s*$"))return 42;
        var m=Regex.Match(msg,@"^\s*tset_debug\s+(87354[0-3][1-4])\s+\1\s+time\s+\d+\s*$");
        return m.Success?int.Parse(m.Groups[1].Value)-8735400:0;
    }
    public void Reset(){Begin();Potions=Wins=Spent=0;}
    public void Begin(){owned=finished=0;balance=-1;}
    public void Equip(int id,long gold){
        if(id==2 && !Has(2))balance=gold;
        owned|=1<<id;
    }
    public int Buy()=>Has(1)?(++Potions)/3:0;
    public int Balance(long gold){
        if(!Has(2) || gold<0)return 0;
        long amount=Spent+Math.Max(0,balance-gold);
        balance=gold;
        Spent=(int)(amount%20);
        return (int)(amount/20);
    }
    public int Finish(int id,long gold,long level){
        if(!Has(id) || (finished & (1<<id))!=0)return 0;
        finished|=1<<id;
        return id switch{
            2=>(int)(Math.Max(0,gold)/40),3=>++Wins/3,4=>(int)(Math.Max(0,level)/15),_=>0
        };
    }
}
