using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private void FatePattern(CInstance* host){
        if(fate is not {} f || !inBattle || (!f.Luck && f.Waves.Count==0) ||
           Number(game.FindValue(host,"teamId"))!=1)return;
        if(f.Luck){
            f.Luck=false;
            if(f.Has(20)){
                game.battlePatterns.apply_hbs_synced(host,host,delay:0,hbs:"hbs_lucky",
                    hbsDuration:(int)(f.Until[20]-f.Now),targetMask:1);
                Log("D20 hbs_lucky requested",false);
            }
        }
        for(int i=f.Waves.Count-1;i>=0;i--){
            var w=f.Waves[i];
            if(w.Warned){
                if(f.Now<w.Due)continue;
                if(!w.Advance(f.Now)){f.Waves.RemoveAt(i);continue;}
            }
            w.Warned=true;
            w.Due=f.Now+3000;
            pendingAttacks.Enqueue(NativeAttack.Wave(w));
            Log($"D20 wave {w.Index+1} queued t={f.Now}",false);
        }
    }
}
