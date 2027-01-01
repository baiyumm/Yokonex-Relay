using System.Runtime.InteropServices;
using Reloaded.Mod.Interfaces;
using Reloaded.Mod.Interfaces.Internal;
using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces;
using RNSReloaded.Interfaces.Structs;

namespace Yokonex.Dodeca;

// Single-player diagnostic build. No changes to the player's save or inventory.
public unsafe partial class Mod : IMod {
    private IRNSReloaded game=null!;
    private readonly string report=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"RabbitSteel","Dodeca-check.txt");
    private readonly HashSet<string> seen=new();
    private Combat combat=null!;
    private long poll,scanUntil;
    private void Send(string lines){
        try {
            File.AppendAllText(Path.Combine(Path.GetDirectoryName(report)!,"YokonexRelay.log"),lines);
            Log("Relay "+lines.Replace("tset_debug     ","").Trim().Replace("\r\n"," | "),false);
        } catch(Exception ex){Log("Write failed "+ex.GetType().Name);}
    }
    private int dodeca=-1;
    private long next;
    private bool equipped;
    private long previousHp=-1;
    private IHook<ScriptDelegate>? trigger,noSource,all;
    private void Log(string text,bool once=true) {
        if (once && !seen.Add(text)) return;
        try {File.AppendAllText(report,DateTime.Now.ToString("HH:mm:ss.fff")+" "+text+Environment.NewLine);}
        catch(IOException) {} catch(UnauthorizedAccessException) {}
    }
    public void Start(IModLoaderV1 loader) {
        Log("Started 0.30.2 Native Fish TEST");
        var handle=loader.GetController<IRNSReloaded>();
        if(handle==null || !handle.TryGetTarget(out var provider)){Log("No provider");return;}
        game=provider;
        combat=new Combat(Send);
        combat.OnPenalty=name=>Log($"Penalty source={name}",false);
        game.OnReady+=Ready;
    }
    private void Ready() {
        game.LimitOnlinePlay();
        game.registerVanillaMod("Yokonex.Dodeca");
        game.OnExecuteIt+=Frame;
        InitHexa();
        InitShowcase();
        InitMinionHits();
        Register("scr_itemsys_erase_potions",OnPotionExpiry,out potionExpiry);
        InitFate();
        InitLockLabels();
        Register("scr_itemsys_pickup_loot",OnStorePickup,out storePickup);
        InitHudFonts();
        Register("scr_itemsys_populate_loot",OnLootTable,out lootTable);
        Register("scr_itemsys_create_item",OnLootItem,out lootItem);
        if(!game.addRoutineHook("show_debug_message",LootMessage,out lootMessage))
            Log("Unavailable show_debug_message");
        Register("scr_pattern_deal_damage_ally",OnDamage,out damage);
        Register("scr_trigger_call",OnCall,out trigger);
        Register("scr_trigger_call_nosource",OnNoSource,out noSource);
        Register("scr_trigger_call_nosource_varmap",OnAll,out all);
        Register("scr_hotbarslot_draw_var",OnDisplay,out display);
        Register("scr_draw_bubble_number",OnBubble,out bubble);
        Register("scr_hbbuff_add_squarevar",OnChange,out change);
        if(display!=null){
            game.addRoutineHook("draw_text",Text,out text);
            game.addRoutineHook("draw_text_transformed",Scaled,out scaled);
        }
        Log("Ready");
    }
    private IHook<RoutineDelegate>? lootMessage;
    private void LootMessage(RValue* r,CInstance* s,CInstance* o,int n,RValue* a){
        try {
            if(n>0 && a!=null && a->Type==RValueType.String){
                string message=game.GetString(a);
                int code=Growth.Code(message);
                if(code!=0)GrowthMarker(code);
                else if(potions.Mark(message))Log("Potion active "+message.Trim(),false);
                else if(message.Contains("873532",StringComparison.Ordinal))
                    PotionPenalty(potions.CountProc(message),"proc "+message.Trim(),message.Contains("8735325")?"色域药水":"懒惰药水");
                else combat.LootMessage(message);
            }
        } catch(Exception ex){Log("Loot message "+ex.GetType().Name);}
        lootMessage!.OriginalFunction(r,s,o,n,a);
    }
    private void Register(string script,ScriptDelegate callback,out IHook<ScriptDelegate>? handle) {
        handle=null;
        if(game.ScriptFindId(script)<100000 || !game.addScriptHook(script,callback,out handle))
            Log("Unavailable "+script);
    }
    private static bool Numeric(RValue* v)=>v!=null && v->Type is RValueType.Real or RValueType.Int32 or RValueType.Int64;
    private long Number(RValue* v)=>Numeric(v)?game.utils.RValueToLong(v):-1;
    private static int Count(RValue* v)=>v!=null && v->Type==RValueType.Array?v->ArrayLength():0;
    private static RValue* At(RValue* v,int i)=>i>=0 && i<Count(v)?v->Get(i):null;
    private string Key(RValue* data,int idx) {
        var k=At(At(data,idx),0);
        return k!=null && k->Type==RValueType.String?game.GetString(k):"";
    }
    private int Effects(){
        if(dodeca<0 || Number(At(game.FindGlobalValue("playerNum"),0))!=1)return 0;
        return library.Effects;
    }
    private bool Selected()=>(Effects()&1)!=0;
    private void Frame(ExecuteItArguments e) {
        combat.PumpPenalties();
        WatchLocks(e);
        var now=Environment.TickCount64;
        if(e.Code==null || (now<next && (!combat.Tracking || (now<poll && now>scanUntil))))return;
        string? name=Marshal.PtrToStringAnsi((nint)e.Code->Name);
        if(combat.Tracking && now<=scanUntil && name=="gml_Object_obj_hotbarSlot_Step_0"){
            try {Slot(e.Self,false);}catch(Exception ex){Log("Slot "+ex.GetType().Name);}
            return;
        }
        if(name is not ("gml_Object_obj_charselectSystem_v2_Step_0" or
            "gml_Object_obj_charselectSystem_v2_single_Step_0" or
            "gml_Object_obj_hotbarSystemPlayer_Step_0" or
            "gml_Object_obj_hotbarSystemAlpha_Step_0"))return;
        try {
            if(combat.Active && now>=poll){
                poll=now+45;
                if(!Selected())combat.End();
                else Sample();
            }
            if(now<next)return;
            next=now+350;
            if(pendingReward!=0)FlushRewards(now);
            var data=game.FindGlobalValue("trinketData");
            int n=Count(data);
            if(n<5 || n>512){equipped=false;combat.End();return;}
            if(Key(data,dodeca)!="tr_bind_0"){
                dodeca=-1;
                for(int i=0;i<n;i++)if(Key(data,i)=="tr_bind_0"){dodeca=i;break;}
            }
            if(dodeca<0){equipped=false;combat.End();return;}
            CheckStats(data);
            RefreshLockLabels(data);
            CheckLoot();
            var teamSize=Number(At(game.FindGlobalValue("playerNum"),0));
            if(teamSize==1)UpdateSelection(Number(At(game.FindGlobalValue("playerTrinket"),0)));
            else if(teamSize>1){nativeId=ringNative=-1;library.Clear();formation.Clear();}
            bool active=Selected();
            if(active!=equipped) Log("Selected "+active,false);
            equipped=active;
            // Potion markers may arrive after the first scan of a solo battle.
            if(teamSize!=1)inBattle=false;
            if(!inBattle)fate=null;
            if(!active)combat.End();
            if(active){
                long hp=Number(At(At(game.FindGlobalValue("playerHp"),0),0));
                if(previousHp!=hp){Log($"HP {hp}",false);previousHp=hp;}
            }
            Log("slot="+Number(At(game.FindGlobalValue("playerTrinket"),0))+" team="+Number(At(game.FindGlobalValue("playerNum"),0)));
        } catch(Exception ex){equipped=false;combat.End();Log("Frame "+ex.GetType().Name);}
    }
    private void CheckStats(RValue* data) {
        var stats=game.FindGlobalValue("trinketStat");
        var first=At(stats,dodeca);
        int columns=Count(first);
        if(columns==0 || columns>100)return;
        // Match the four distinct HBCROSS flags, never a fixed stat offset.
        for(int k=0;k<4;k++){
            if(Key(data,dodeca+k)!="tr_bind_"+k || Count(At(stats,dodeca+k))!=columns){
                Log("Nonconsecutive keys");return;
            }
        }
        for(int j=0;j<columns;j++){
            var field=first->Get(j);
            var other1=stats->Get(dodeca+1)->Get(j);
            var other2=stats->Get(dodeca+2)->Get(j);
            var other3=stats->Get(dodeca+3)->Get(j);
            if(field==null || other1==null || other2==null || other3==null ||
               field->Type!=RValueType.Real || other1->Type!=RValueType.Real ||
               other2->Type!=RValueType.Real || other3->Type!=RValueType.Real)continue;
            if(!DodecaRule.Matches(field->Real,other1->Real,other2->Real,other3->Real))continue;
            var fifth=At(stats,dodeca+4);
            if(Key(data,dodeca+4)=="tr_bind_4" && Count(fifth)==columns){
                // The only debuff described for Icosa is speed. Reject ambiguous layouts.
                int speed=-1;
                for(int m=0;m<columns;m++){
                    var val=fifth->Get(m);
                    if(m==j || val==null || val->Type!=RValueType.Real || val->Real==0)continue;
                    Log($"Icosa stat {m}={val->Real}");
                    if(val->Real<0 && val->Real>=-99 && speed==-1 &&
                       Number(first->Get(m))==0 && Number(stats->Get(dodeca+1)->Get(m))==0 &&
                       Number(stats->Get(dodeca+2)->Get(m))==0 && Number(stats->Get(dodeca+3)->Get(m))==0)
                        speed=m;
                    else {speed=-2;break;}
                }
                if(speed>=0){fifth->Get(speed)->Real=0;Log($"Icosa speed column={speed} cleared");}
                else Log("Icosa speed not identified");
            }
            field->Real=other1->Real=other2->Real=other3->Real=0;
            Log($"Skill restrictions column={j} cleared for locks 0..3");
            return;
        }
    }
    private long Hp()=>Number(At(At(game.FindGlobalValue("playerHp"),0),0));
    private void Sample(){
        if(!insideDamage && combat.Sample(Hp()))scanUntil=Environment.TickCount64+250;
    }
    private void Slot(CInstance* self,bool cast){
        if(self==null || Number(game.FindValue(self,"playerId"))!=0)return;
        var id=Number(game.FindValue(self,"dataId"));
        if(id<0 || id>100000)return;
        string key=Key(At(game.FindGlobalValue("itemData"),(int)id),0);
        if(cast){
            Log($"Cast id={id} key={key} unique={Number(game.FindValue(self,"uniqueId"))}");
            library.Cast(Combat.Skill(key),Environment.TickCount64);
            FateCast(Combat.Skill(key));
            if(Selected())combat.Cast(key);
        } else if(Combat.Limited(key)){
            var square=game.FindValue(self,"sqId");
            long count=ReadSquare(square);
            var map=game.FindGlobalValue("squareMap");
            long index=Number(square);
            if(count<0 && index is >=0 and <100000)
                count=ReadSquare(At(map,(int)index));
            Log($"Loot {key} sq={Describe(square)} map={Describe(map)} itemSys={Describe(game.FindGlobalValue("itemSys"))} vars={Describe(game.FindValue(self,"vars"))} count={count}");
            if(count>=0)combat.Loot(key,count);
        }
    }
    private string Describe(RValue* v){
        if(v==null)return "-";
        if(Numeric(v))return Number(v).ToString();
        if(Count(v)>0)return $"array[{Count(v)}] first={Number(At(v,0))}";
        return v->Type.ToString();
    }
    private long ReadSquare(RValue* square){
        if(square==null || square->Type!=RValueType.Object || square->Object==null)return -1;
        var obj=square->Object;
        long first=Number(game.FindValue(obj,"sqVar0"));
        if(first>=0)return first;
        return Number(At(game.FindValue(obj,"vars"),0));
    }
    private IHook<ScriptDelegate>? display,change;
    private IHook<RoutineDelegate>? text,scaled;
    private string? drawing;
    private IHook<ScriptDelegate>? bubble;
    private RValue* OnBubble(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        // The native bubble clamps argument 2 to 999 before drawing its digits.
        if(n>=3 && a!=null && growth.Any && Numeric(a[2])){
            long token=Number(a[2]);
            int id=drawing==null?0:Growth.Item(drawing);
            if(id==0 && token is >=21001 and <=21004)id=(int)token-21000;
            if(id!=0 && growth.Has(id)){
                var saved=a[2];
                RValue value=new((double)GrowthValue(id));
                Log($"Growth bubble item={id} raw={token} value={value.Real}");
                a[2]=&value;
                try{return bubble!.OriginalFunction(s,o,r,n,a);}
                finally{a[2]=saved;}
            }
        }
        return bubble!.OriginalFunction(s,o,r,n,a);
    }
    private string Args(int n,RValue** a){
        var fields=new List<string>();
        for(int i=0;a!=null && i<Math.Min(10,n);i++)fields.Add(Describe(a[i]));
        return string.Join(",",fields);
    }
    private RValue* OnChange(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        try{
            if(combat.Tracking){
                scanUntil=Environment.TickCount64+350;
                Log("Square change "+Args(n,a));
            }
        }catch(Exception ex){Log("Change "+ex.GetType().Name);}
        // The sheet reserves four numeric tokens for the native square counter.
        if(n==4 && a!=null && Number(a[0])==0 && Number(a[2])==0){
            long token=Number(a[3]);
            if(token is >=21001 and <=21004 && growth.Has((int)token-21000)){
                var saved=a[3];
                RValue current=new((double)GrowthValue((int)token-21000));
                a[3]=&current;
                Log($"Growth square slot={Number(a[1])} id={token-21000} value={current.Real}");
                try{return change!.OriginalFunction(s,o,r,n,a);}
                finally{a[3]=saved;}
            }
        }
        return change!.OriginalFunction(s,o,r,n,a);
    }
    private RValue* OnDisplay(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        string? previous=drawing;
        drawing=null;
        try{
            if((combat.Tracking || growth.Any) && s!=null && Number(game.FindValue(s,"playerId"))==0){
                long id=Number(game.FindValue(s,"dataId"));
                if(id is >=0 and <100000){
                    string key=Key(At(game.FindGlobalValue("itemData"),(int)id),0);
                    if(growth.Has(Growth.Item(key)))drawing=key;
                    else if(combat.Tracking && Combat.Limited(key)){
                        drawing=key;
                        if(Environment.TickCount64<=scanUntil)Log("Display "+key+" "+Args(n,a));
                    }
                }
            }
        }catch(Exception ex){Log("Display "+ex.GetType().Name);}
        try{return display!.OriginalFunction(s,o,r,n,a);}
        finally{drawing=previous;}
    }
    // Only the small numeric label rendered inside a known 1P loot counter.
    private void Counter(int n,RValue* a){
        if(drawing==null || n<3 || a==null)return;
        try{
            var v=a+2;
            long count=Number(v);
            if(v->Type==RValueType.String && !long.TryParse(game.GetString(v),out count))return;
            if(count is >=0 and <=99){
                Log($"Counter {drawing} {count}");
                combat.Loot(drawing,count);
            }
        }catch(Exception ex){Log("Counter "+ex.GetType().Name);}
    }
    private void DrawCounter(RoutineDelegate original,RValue* r,CInstance* s,CInstance* o,int n,RValue* a){
        int id=drawing==null?0:Growth.Item(drawing);
        if(id!=0 && a!=null && n>=3 && (Numeric(a+2) ||
            (a[2].Type==RValueType.String && int.TryParse(game.GetString(a+2),out _)))){
            var previous=a[2];
            try{
                a[2]=Label(GrowthValue(id).ToString());
                original(r,s,o,n,a);
            }finally{a[2]=previous;}
            return;
        }
        Counter(n,a);
        original(r,s,o,n,a);
    }
    private void Text(RValue* r,CInstance* s,CInstance* o,int n,RValue* a){
        ObserveTextFont(s,n,a);
        DrawCounter(text!.OriginalFunction,r,s,o,n,a);
    }
    private void Scaled(RValue* r,CInstance* s,CInstance* o,int n,RValue* a){
        ObserveTextFont(s,n,a);
        DrawCounter(scaled!.OriginalFunction,r,s,o,n,a);
    }
    private void CountStatus(CInstance* self){
        if(self==null || (!library.Active(StatusAccessories.Holy) && !library.Active(StatusAccessories.Brush)) ||
           Number(At(game.FindGlobalValue("playerNum"),0))!=1)return;
        var flag=game.FindValue(self,"isBuff");
        long buff=flag!=null && flag->Type==RValueType.Bool?(flag->Real>0.5?1:0):Number(flag);
        long sourceTeam=Number(game.FindValue(self,"teamId")),source=Number(game.FindValue(self,"playerId"));
        long targetTeam=Number(game.FindValue(self,"aflTeamId")),target=Number(game.FindValue(self,"aflPlayerId"));
        int n=library.Status.Count(library,buff,sourceTeam,source,targetTeam,target);
        if(n==0)return;
        if(n==5)combat.PenaltyFrom(buff==1?"圣符":"画刷");
        long status=Number(game.FindValue(self,"statusId"));
        Log($"Status {(buff==1?"Holy":"Brush")} id={status} source={sourceTeam}/{source} target={targetTeam}/{target} count={n}/5 penalty={n==5}",false);
    }
    private long shieldAt=-1000;
    private void Observe(string source,CInstance* self,int argc,RValue** argv) {
        if(argc<1 || argv==null || dodeca<0)return;
        try{
            long id=Number(argv[0]);
            if(id==62 && source=="nosrc" && inBattle && self!=null && floofs.GoldActive &&
               library.Active(Floof.Gold) && floofs.Proc(Number(game.FindValue(self,"teamId")),Number(game.FindValue(self,"playerId"))))
                FloofPenalty(1,"Gold luckyProc",Balls.Gold);
            if(id==StatusAccessories.Applied && source=="call"){CountStatus(self);return;}
            if(id==23 && source=="nosrc"){
                library.Status.Reset();
                growth.Reset();pendingReward=0;bankBefore=-1;
            }
            if(id==26 && source=="nosrc"){
                if(pendingReward!=0)FlushRewards();
                growth.Begin();
            }
            if(id is not (23 or 26 or 28 or 38 or 44 or 51 or 53))return;
            if(source=="nosrc" && id is 23 or 26 or 28){
                try{PotionBattle(id);}catch(Exception ex){Log("Potion battle "+ex.GetType().Name);}
                ResetWarnings();
                if(id==28 && inBattle && self!=null)CleanupAdds(self);
                inBattle=id==26;
                DemoBoundary(id==23);
                circle=null;
                ClearPatterns();
                if(inBattle && library.Active(FloatingFish.Key))fish=new FloatingFish(patternRandom);
                floofs.Reset();
                ResetCut();
                ResetFate();
                if(id==26)BeginMeter();
                else FinishMeter();
                if(inBattle){
                    seenHp=Hp();
                    Log($"Start effects={Effects()} spell={DemoActive} native={nativeId} floof={library.Active(Floof.Key)} variants={Floof.Selected(library)} holy={library.Active(StatusAccessories.Holy)} brush={library.Active(StatusAccessories.Brush)} hp={seenHp} max={MaxHp()}",false);
                }
                if(id==23 && (Effects()&15)>1 && !Selected())combat.Reset();
            }
            if(id==44 && source=="call" && inBattle && library.Selected.Count>0)Slot(self,true);
            if(!Selected()){combat.End();return;}
            long now=Environment.TickCount64;
            if(source=="nosrc"){
                if(id==23){combat.Reset();return;}
                if(id==26){scanUntil=now+450;combat.Start(Hp());return;}
                if(id==28){Sample();combat.End();return;}
            }
            if(!combat.Active)return;
            if(id==38 && now-shieldAt>40){
                shieldAt=now;scanUntil=now+300;combat.Shield();
            }
            if(id is 51 or 53){scanUntil=now+300;Sample();}
        } catch(Exception ex){Log("Event "+ex.GetType().Name);}
    }
    private RValue* OnCall(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(checkingPurchase && n>0 && a!=null && Number(a[0])==74)storeGoldChanged=true;
        Observe("call",s,n,a);return trigger!.OriginalFunction(s,o,r,n,a);
    }
    private RValue* OnNoSource(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        Observe("nosrc",s,n,a);return noSource!.OriginalFunction(s,o,r,n,a);
    }
    private RValue* OnAll(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        Observe("all",s,n,a);return all!.OriginalFunction(s,o,r,n,a);
    }
    public Action Disposing=>()=>{if(game!=null){game.OnReady-=Ready;game.OnExecuteIt-=Frame;}};
    public bool CanSuspend()=>false;
    public bool CanUnload()=>false;
    public void Unload(){}
    public void Resume(){}
    public void Suspend(){}
}
