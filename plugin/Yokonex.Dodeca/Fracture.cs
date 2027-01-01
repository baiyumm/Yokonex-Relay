namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private readonly FractureRule cut=new(new Random());
    private bool cutEnabled;
    private long cutTime=-1;
    private void ResetCut(){
        cutEnabled=inBattle && (Effects()&8)!=0;
        cutTime=-1;
    }
    private void CutStep(long now){
        if((Effects()&8)==0){cutEnabled=false;return;}
        if(cutTime<0 || now<cutTime)cut.Start(now);
        cutTime=now;
        if(cut.NativeWarning(now))pendingAttacks.Enqueue(NativeAttack.Fracture(cut));
    }
}
