using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private SafeCircle? circle;
    private readonly Random circleRng=new();
    private long circleFrame=-1,circleDraw=-1;
    private bool circleInside;
    // Only an explicit equipment or event rule starts this mechanic.
    // Examples: CircleOptions.Once(), Fixed(10,20), Randomized(15,30).
    private bool StartCircle(CircleOptions config){
        if(!inBattle || circle!=null || Number(At(game.FindGlobalValue("playerNum"),0))!=1)return false;
        long now=Number(game.FindGlobalValue("gametime"));
        if(now<0)return false;
        circleFrame=circleDraw=-1;
        circle=new SafeCircle(config,circleRng,now);
        Log($"Circle start now={now} next={circle.Next} settings={config}",false);
        return true;
    }
    private void CircleStep(CInstance* host){
        if(!inBattle || circle is not {} c)return;
        long now=Number(game.FindGlobalValue("gametime"));
        if(now<0 || now==circleFrame)return;
        if(now<c.Now){circle=null;return;}
        circleFrame=now;
        if(!c.Active && now<c.Next){
            c.Step(now,0,0);
            if(c.Next==long.MaxValue && c.Result==null)circle=null;
            return;
        }
        double x=double.NaN,y=double.NaN;
        var pl=At(At(game.FindGlobalValue("player"),0),0);
        if(pl!=null && pl->Type==RValueType.Object && pl->Object!=null && Hp()>0){
            var p=pl->Object;
            var px=game.FindValue(p,"distMovePrevX");
            var py=game.FindValue(p,"distMovePrevY");
            x=Numeric(px)?px->ToDouble():p->x;
            y=Numeric(py)?py->ToDouble():p->y;
        }
        bool? passed=c.Step(now,x,y);
        circleInside=c.Contains(x,y);
        if(passed is not bool success)return;
        if(!success){combat.PenaltyFrom("进圈判定");AttackFeedback(host,now,x,y);}
        Log($"Circle settle t={now} center={c.X},{c.Y} player={x:F1},{y:F1} inside={success} penalties={(success?0:1)} next={c.Next}",false);
    }

    // Native world-space sprites without bp_angel_circle_failure's attack.
    private void DrawSafeCircle(CInstance* self){
        if(!inBattle || circle is not {} c || (!c.Active && c.Result==null) || circleDraw==c.Now)return;
        double x=c.X,y=c.Y,r=c.Radius;
        double left=c.Left;
        bool done=c.Result!=null;
        double fade=done?Math.Clamp(1-(c.Now-c.Due)/400.0,0,1):1;
        int tint=done?(c.Result==true?0x8BFF85:0x7862FF):circleInside?0x87FF74:0xFFE34F;
        RValue? Call(string fn,params RValue[] args)=>game.ExecuteCodeFunction(fn,self,self,args);
        bool Sprite(RValue id,double scale,int color,double opacity)=>
            Call("draw_sprite_ext",id,0.0,x,y,scale,scale,0.0,(double)color,opacity*fade).HasValue;
        if(!spritesChecked)ResolveSprites(self);
        if(fillSprite is RValue fill)Sprite(fill,r/119,tint,circleInside?.46:.26);
        if(warningSprite is RValue warning)Sprite(warning,r/250,0xFFFFFF,.84);
        bool visible=ringSprite is RValue ring && Sprite(ring,r/242,tint,1);
        if(!visible)visible=Call("draw_circle_color",x,y,r,(double)tint,(double)tint,true).HasValue;
        if(!visible)return;
        circleDraw=c.Now;
        if(done){
            if(ringSprite is RValue burst)Sprite(burst,r*(1.4-.4*fade)/242,tint,.9);
            return;
        }
        if(c.Due<0)Log($"Circle shown t={c.Now} center={c.X},{c.Y} radius={r}",false);
        c.Drawn();
        if(left>.01){
            if(ringSprite is RValue countdown)Sprite(countdown,r*left/242,0xFFFFFF,.95);
            else Call("draw_circle_color",x,y,r*left,0xFFFFFF,0xFFFFFF,true);
        }
        // Four inward arrows distinguish a required position from red damage warnings.
        double d=r+7+18*(1-(c.Now%700)/700.0);
        for(int i=0;i<4;i++){
            double u=Math.Cos(i*Math.PI/2),v=Math.Sin(i*Math.PI/2);
            for(int j=-1;j<=1;j+=2){
                double ax=x+d*u,ay=y+d*v,bx=ax+18*u+15*j*v,by=ay+18*v-15*j*u;
                Call("draw_line_width_color",ax,ay,bx,by,9.0,0x392622,0x392622);
                Call("draw_line_width_color",ax,ay,bx,by,5.0,0xFFFFFF,(double)tint);
            }
        }
    }
}
