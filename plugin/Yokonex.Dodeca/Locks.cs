using System.Numerics;
using System.Runtime.InteropServices;
using RNSReloaded.Interfaces.Structs;

namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private readonly Formation formation=new();
    private readonly Dictionary<nint,byte> drawEvents=new();
    private long flashUntil;
    private bool replaying;
    private int current=-1;
    private bool Pressed(int key)=>game.ExecuteCodeFunction("keyboard_check_pressed",[(double)key])?.ToBool()??false;
    private void WatchLocks(ExecuteItArguments e){
        if(replaying || e.Code==null || e.Self==null || dodeca<0)return;
        try{
            var ptr=(nint)e.Code->Name;
            if(!drawEvents.TryGetValue(ptr,out byte draw)){
                draw=Marshal.PtrToStringAnsi(ptr) switch {
                    "gml_Object_obj_trinket_Draw_0"=>1,
                    "gml_Object_obj_hotbarSystemPlayer_Draw_64"=>2,
                    "gml_Object_obj_mouse_display_Draw_75"=>3,
                    "gml_Object_obj_itemTrinketboxDeco_Draw_75"=>4,
                    "gml_Object_obj_hotbarSystemPlayer_Step_0" or
                    "gml_Object_obj_hotbarSystemAlpha_Step_0"=>5,
                    "gml_Object_obj_pattern_Step_0"=>6,
                    "gml_Object_obj_hotbarSlot_Step_0"=>7,
                    "gml_Object_obj_enemy_Draw_0"=>8,
                    _=>(byte)0
                };
                drawEvents[ptr]=draw;
            }
            if(draw==0)return;
            if(draw==8){DrawBattleOverlays(e.Self);return;}
            if(draw==7){if(fate!=null)FateSlot(e.Self);return;}
            if(draw==6){
                if(demoDue && castingSource==0)DemoCast(e.Self,"step");
                if(DriverNeeded)NativeStep(e.Self);
                return;
            }
            if(draw==5){
                overlaysDrawn=false;
                DemoClock();
                if(circle!=null){circleDraw=-1;CircleStep(e.Self);}
                if(inBattle && floofs.MoonActive && library.Active(Floof.Moon))
                    FloofPenalty(floofs.Tick(Number(game.FindGlobalValue("gametime"))),"Moon timer",Balls.Moon);
                if(potions.NeedsTick)PotionStep();if(fate!=null)FateStep();ExtraStep(e.Self);return;}
            if(draw==4){
                if(Number(At(game.FindGlobalValue("playerNum"),0))==1){
                    Preview(e.Self);
                }
                return;
            }
            if(draw>=2){MeterFrame(e.Self,draw);return;}
            var self=e.Self;
            long player=Number(game.FindValue(self,"playerId"));
            long row=Number(game.FindValue(self,"trinketId"));
            long equippedId=Number(At(game.FindGlobalValue("playerTrinket"),0));
            if(player!=0 || Number(At(game.FindGlobalValue("playerNum"),0))!=1)return;
            if(row>=0 && row!=equippedId)return;
            UpdateSelection(equippedId);
            if(Pressed(118))KeepCurrent();
            try{DrawBattleOverlays(self);}catch(Exception ex){Log("Fracture draw "+ex.GetType().Name);}
            // The base game owns all native drawing. Only a worn lock can host extra locks.
            current=library.LockIndex(nativeId);
            if(current<0 || dodeca+current!=row)return;
            DrawGroup(self);
        }catch(Exception ex){Log("Locks "+ex.GetType().Name);}
    }
    private bool overlaysDrawn;
    private void DrawBattleOverlays(CInstance* self){
        if(!inBattle || overlaysDrawn)return;
        overlaysDrawn=true;
        DrawSafeCircle(self);
        DrawExtra(self);

    }
    private void DrawGroup(CInstance* self){
        var id=game.FindValue(self,"trinketId");
        if(id==null || id->Type!=RValueType.Real){Log("ID "+Describe(id));return;}
        var x=self->x;var y=self->y;
        if(!float.IsFinite(x+y) || Math.Abs(x)>10000 || Math.Abs(y)>10000)return;
        var now=Environment.TickCount64;
        if(now<flashUntil){
            double color=0x98ff75;
            double radius=28+(flashUntil-now)/65.0;
            game.ExecuteCodeFunction("draw_circle_color",self,self,[(double)x,(double)y,radius,color,color,true]);
        }
        if(formation.Pins.Count==0)return;
        var player=game.FindValue(self,"player");
        int side=player!=null && player->Type==RValueType.Object && player->Object!=null && player->Object->x<x ? 1:-1;
        formation.Move(new(x,y),now,current,48,side);
        // Draw each pinned lock through the native trinket event. Restore the main lock even on failure.
        var old=*id;
        try{
            replaying=true;
            foreach(int k in formation.Pins){
                if(k==current)continue;
                var pos=formation.Position(k);
                id->Real=dodeca+k;
                self->x=pos.X;self->y=pos.Y;
                game.ExecuteCodeFunction("event_perform",self,self,[8.0,0.0]);
                Log($"Following {k} main={current} ",true);
            }
        }finally{
            self->x=x;self->y=y;*id=old;replaying=false;
        }
    }
}
