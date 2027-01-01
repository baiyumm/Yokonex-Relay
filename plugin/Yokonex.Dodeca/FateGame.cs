using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private Fate? fate;
    private readonly Random fateRng=new();
    private double fxPlayerX,fxPlayerY;
    private long globalEnd;
    private long speedReport=-1,sealReport=-1;
    private int reportedSlots;
    private readonly long[] delay=new long[4];
    private readonly int[] pendingCd=new int[4];
    private readonly Dictionary<int,int> skillMap=new();
    private void ResetFate(){
        fate=null;
        Array.Clear(delay);Array.Clear(pendingCd);
        globalEnd=0;skillMap.Clear();speedReport=sealReport=-1;reportedSlots=0;
        if(!inBattle || (Effects()&16)==0)return;
        fate=new Fate(fateRng,msg=>Log(msg,false),count=>combat.PenaltyFrom($"{LockText.Names[4]} · {fate!.PenaltyFace}点",count));
        fate.Start(Number(game.FindGlobalValue("gametime")));
        Log("D20 armed "+fate.Now,false);
    }
    private int SkillIndex(CInstance* s){
        if(s==null || Number(game.FindValue(s,"playerId"))!=0)return -1;
        int data=(int)Number(game.FindValue(s,"dataId"));
        if(data<0)return -1;
        if(!skillMap.TryGetValue(data,out int slot))
            skillMap[data]=slot=Combat.Skill(Key(At(game.FindGlobalValue("itemData"),data),0));
        return slot;
    }
    private void FateStep(){
        if(fate is not {} f || !inBattle)return;
        long t=Number(game.FindGlobalValue("gametime"));
        if(t<0 || t==f.Now)return;
        if(t<f.Now || (Effects()&16)==0){ResetFate();return;}
        var pl=At(At(game.FindGlobalValue("player"),0),0);
        if(pl==null || pl->Type!=RValueType.Object || pl->Object==null || Hp()<=0)return;
        var player=pl->Object;
        var px=game.FindValue(player,"distMovePrevX");
        var py=game.FindValue(player,"distMovePrevY");
        double x=Numeric(px)?px->ToDouble():player->x;
        double y=Numeric(py)?py->ToDouble():player->y;
        bool moved=Math.Abs(x-fxPlayerX)+Math.Abs(y-fxPlayerY)>.01;
        fxPlayerX=x;fxPlayerY=y;
        f.Tick(t,moved);
        if(f.Refresh==15 && f.Has(20)){globalEnd=0;Array.Clear(delay);Array.Clear(pendingCd);}
        if(f.Refresh!=0 && !f.Has(20))f.Refresh=0;
    }
    private void FateCast(int slot){
        if(fate is not {} f || (uint)slot>=4)return;
        if(f.Block(slot))Log($"D20 cast during seal t={f.Now} slot={slot}",false);
        int extra=f.Cast(slot);
        if(extra<=0)return;
        pendingCd[slot]+=extra;
        Log($"D20 extend slot={slot} by={extra}",false);
    }
    private void FateSlot(CInstance* s){
        if(fate is not {} f || !inBattle || (f.Refresh==0 && (pendingCd[0]|pendingCd[1]|pendingCd[2]|pendingCd[3])==0))return;
        int slot=SkillIndex(s);
        if(slot<0)return;
        var start=game.FindValue(s,"cooldownStarted");
        var length=game.FindValue(s,"cooldownLength");
        if((f.Refresh&(1<<slot))!=0){
            f.Refresh&=~(1<<slot);
            if(start!=null && start->Type==RValueType.Real)start->Real=f.Now-Math.Max(0,Number(length))-1;
            var stock=game.FindValue(s,"stock");
            long max=Number(At(game.FindValue(s,"cdData"),6));
            if(stock!=null && stock->Type==RValueType.Real && max is >0 and <100)stock->Real=max;
            Log("D20 refresh slot="+slot,false);
        }
        int add=pendingCd[slot];
        if(add==0)return;
        pendingCd[slot]=0;
        long left=Math.Max(0,Number(start)+Number(length)-f.Now);
        delay[slot]=f.Now+left+add;
        if(start!=null && length!=null && start->Type==RValueType.Real && length->Type==RValueType.Real){
            start->Real=f.Now;length->Real=left+add;
        }
        Log($"D20 cooldown slot={slot} remaining={left} extra={add}",false);
    }
    private IHook<ScriptDelegate>? controlHook;
    private bool applyingSlow;
    private RValue* FateControl(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        var original=controlHook!.OriginalFunction;
        if(applyingSlow || !inBattle || fate is not {} f || !f.Has(9) || s==null)
            return original(s,o,r,n,a);
        RValue* speed=null;
        RValue saved=default;
        double slowed=0;
        try{
            if(Number(game.FindValue(s,"playerId"))==0 && Number(game.FindValue(s,"teamId"))==0){
                var field=game.FindValue(s,"movementSpeed");
                if(Numeric(field)){
                    long now=Number(game.FindGlobalValue("gametime"));
                    double before=field->ToDouble();
                    slowed=f.MovementSpeed(before,now);
                    if(slowed<before){
                        saved=*field;
                        speed=field;
                        *speed=new RValue(slowed);
                        applyingSlow=true;
                        if(speedReport!=f.Until[9]){
                            speedReport=f.Until[9];
                            Log($"D20 control speed t={now} {before:F2}->{slowed:F2} until={speedReport}",false);
                        }
                    }
                }else Log("D20 control speed field unavailable");
            }
        }catch(Exception ex){Log("D20 control "+ex.GetType().Name);}
        try{return original(s,o,r,n,a);}
        finally{
            // Do not overwrite a new speed assigned by the game during control.
            if(speed!=null && speed->Type==RValueType.Real && speed->Real==slowed)*speed=saved;
            applyingSlow=false;
        }
    }
    private void InitFate(){
        Register("scr_player_update_control",FateControl,out controlHook);
        foreach(string name in new[]{"scr_hotbarslot_can_use","scr_hotbarslot_can_use_auto","scr_hotbarslot_can_queue",
            "scr_hbbuff_add_gcd","tcond_random","tcond_random_def","scr_player_luck_calc"}){
            IHook<ScriptDelegate>? hook=null;
            RValue* Handler(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
                var v=hook!.OriginalFunction(s,o,r,n,a);
                if(fate is not {} f || !inBattle || s==null)return v;
                try{
                    if(name=="scr_hbbuff_add_gcd"){
                        if(f.Has(8) && n>=3 && a!=null && Number(a[2])>0 && SkillIndex(s)>=0){
                            globalEnd=f.Now+Number(a[2])+400;
                            Log($"D20 GCD until {globalEnd}",false);
                        }
                    }else if(name=="scr_player_luck_calc"){
                        if(f.Has(15) && Numeric(v) && Number(game.FindValue(s,"playerId"))==0)*v=new RValue(-1.0);
                    }else if(name.StartsWith("tcond_")){
                        if(f.Has(15) && v!=null && Number(game.FindValue(s,"teamId"))!=1 &&
                           (v->Type==RValueType.Bool || Numeric(v)))*v=new RValue(false);
                    }else if(v!=null && v->ToBool()){
                        int slot=SkillIndex(s);
                        if(slot>=0 && (f.Block(slot) || delay[slot]>f.Now || pendingCd[slot]>0 ||
                            (globalEnd>f.Now && Number(At(game.FindValue(s,"cdData"),2))>0))){
                            *v=new RValue(false);
                            if(f.Block(slot)){
                                long end=Math.Max(f.Until[6],f.Mute[slot]);
                                if(sealReport!=end){sealReport=end;reportedSlots=0;}
                                if((reportedSlots&(1<<slot))==0){
                                    reportedSlots|=1<<slot;
                                    Log($"D20 seal t={f.Now} slot={slot} check={name} until={end}",false);
                                }
                            }
                        }
                    }
                }catch(Exception ex){Log("D20 "+name+" "+ex.GetType().Name);}
                return v;
            }
            Register(name,Handler,out hook);
            if(hook!=null)patternCallbacks.Add(hook);
        }
    }
}