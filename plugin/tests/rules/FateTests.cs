using System;
using System.Linq;
using Yokonex.Dodeca;
internal static class FateTests {
    public static void Run(){
        void Check(bool ok,string key){if(!ok)throw new Exception("D20 "+key);}
        Fate New(int seed=7){var f=new Fate(new Random(seed),_=>{},_=>{});f.Start(0);return f;}
        var f=New();f.Tick(9999,true);Check(f.Face==0,"early");f.Tick(10000,true);Check(f.Face>0,"start");
        for(int seed=0;seed<500;seed++){
            for(int face=1;face<=20;face++){
                f=New(seed);f.Roll(face);
                var res=f.Result.Split(" + ").Select(int.Parse).ToArray();
                Check(res[0]==face && res.Length<=16,"bounded");
                if(face==1)Check(f.Penalties>=2 && res[1] is >=3 and <=19,"failure");
                if(face==2)Check(res.Length>=3 && res[1] is >=3 and <=19,"double");
                if(face==10)Check(res[1] is >=1 and <=6,"reroll");
                if(face==14){f.Tick(5000,true);Check(f.Face is >=1 and <=10,"half");}
                if(face==13)for(int i=0;i<30;i++){f.Tick(f.Next,true);Check(f.Face!=20,"forbid");}
            }
        }
        f=New();f.Roll(3);Check(f.Penalties==2,"two");
        f.Roll(4);for(int i=0;i<4;i++)f.Cast(i);Check(f.Penalties==3,"cursed slot");
        f.Tick(8000,true);for(int i=0;i<4;i++)f.Cast(i);Check(f.Penalties==3,"expire");
        f=New();f.Roll(5);f.Cast(-1);Check(f.RandomCasts==6,"loot ignored");
        for(int i=0;i<7;i++)f.Cast(i%4);Check(f.RandomCasts==0,"six");
        f=New();f.Roll(6);Check(Enumerable.Range(0,4).All(f.Block),"seal");
        f.Tick(5000,true);f.Roll(7);Check(Enumerable.Range(0,4).Count(f.Block)==1,"one seal");
        foreach(int n in new[]{8,9,15}){f=New();f.Roll(n);f.Tick(7999,true);Check(f.Has(n),"duration");f.Tick(8000,true);Check(!f.Has(n),"end");}
        f=New();f.Roll(12);Check(f.Cast(2)==10000 && f.Cast(3)==0,"debt");
        f=New();f.Roll(9);
        Check(Math.Abs(f.MovementSpeed(7.9,0)-5.8)<1e-8 && Math.Abs(f.MovementSpeed(9.3,7999)-7.2)<1e-8,"slow ranks");
        Check(f.MovementSpeed(2,1)==1.5 && f.MovementSpeed(0,1)==0 && f.MovementSpeed(7.9,8000)==7.9,"slow expiry");
        f.Tick(8001,true);Check(f.MovementSpeed(9,8001)==9,"speed restored");
        int sent=0;
        f=new Fate(new Random(7),_=>{},n=>sent+=n);f.Start(0);f.Roll(16);
        for(int t=0;t<=8500;t++){
            f.Tick(t,false);
            Check(sent==Math.Min(8,(t+500)/1000),"stationary repeat "+t);
        }
        f=New();f.Roll(16);f.Tick(500,false);f.Tick(600,true);f.Tick(999,false);
        f.Tick(1499,false);Check(f.Penalties==1,"movement cannot bypass cooldown");
        f.Tick(1500,false);Check(f.Penalties==2,"stationary after cooldown");
        f.Tick(1950,true);f.Tick(2200,true);f.Tick(2699,false);Check(f.Penalties==2,"moving resets stop timer");
        f.Tick(2700,false);Check(f.Penalties==3,"stop after movement");
        f.Tick(7600,false);f.Tick(8000,false);Check(f.Penalties==4,"no catch-up or extra after expiry");
        f=New();f.Roll(16);f.Tick(500,false);f.Roll(17);f.Tick(1000,false);
        Check(f.Penalties==1,"replay preserves cooldown");f.Tick(1500,false);Check(f.Penalties==2,"replay stop");
        Console.WriteLine("D20 9: -3 ranks for 8s. D20 16: 8 stationary penalties, cooldown, movement and expiry OK.");
        f=New();f.Roll(18);f.Roll(17);Check(f.Penalties==2,"repeat");f.Roll(19);Check(f.Penalties==2,"empty");
        f=New();f.Roll(20);Check(f.Refresh==15 && f.Luck && f.Has(20),"jackpot");
        f.Refresh=0;f.Luck=false;f.Roll(17);Check(f.Refresh==0 && !f.Luck,"no repeat jackpot");
        f=New();f.Roll(11);var w=f.Waves.Single();
        Check(!w.Ready(4000),"invisible");
        for(int j=0;j<4;j++){
            int t=3000*j;
            Check(w.Points.Length==4 && w.Points.All(p=>w.Hit(p.X,p.Y)),"zone");
            for(int k=0;k<3000;k+=100){w.Drawn(t+k);Check(!w.Ready(t+k),"early hit");}
            Check(w.Ready(t+3000) && w.Advance(t+3000)==(j!=3),"four waves");
        }
        Console.WriteLine("D20 OK: 10,000 initial rolls, 15,000 no-jackpot rolls, timers, casts, four waves.");
    }
}