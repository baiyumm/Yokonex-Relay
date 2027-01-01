using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    private long impactAt=-1;
    private bool guarded;
    private double impactX,impactY;
    private readonly Dictionary<string,RValue> extraAssets=new();
    private RValue? ExtraAsset(CInstance* self,string name){
        if(extraAssets.TryGetValue(name,out var v))return v;
        var id=game.ExecuteCodeFunction("asset_get_index",self,self,[Label(name)]);
        if(id.HasValue && (id.Value.Type==RValueType.Ref || id.Value.ToDouble(-1)>=0)){
            extraAssets[name]=id.Value;
            return id;
        }
        return null;
    }
    // Feedback only. Never invoke the vanilla ally damage or invulnerability path.
    private void AttackFeedback(CInstance* self,long t,double x,double y,bool blocked=false){
        if(!double.IsFinite(x+y) || t<0)return;
        bool play=impactAt<0 || t-impactAt>=90;
        impactAt=t;impactX=x;impactY=y;guarded=blocked;
        worldDraw=-1;
        if(!play)return;
        try{
            var pl=At(At(game.FindGlobalValue("player"),0),0);
            if(pl!=null && pl->Type==RValueType.Object && pl->Object!=null)
                game.ExecuteScript("scr_char_set_colorflash",pl->Object,self,[blocked?0xFFE481:0xEEEFFF,0.8,150.0]);
            if(ExtraAsset(self,blocked?"sound_hit_shield":"sound_hit_ally") is RValue sound)
                game.ExecuteCodeFunction("audio_play_sound",self,self,[sound,1.0,false]);
        }catch(Exception ex){Log("Attack sound "+ex.GetType().Name);}
    }
    private void DrawExtra(CInstance* self){
        long t=Math.Max(patternTime,impactAt);
        if(!inBattle || t<0 || worldDraw==t || (impactAt<0 && hazards.Count==0))return;
        worldDraw=t;
        RValue? Call(string fn,params RValue[] args)=>game.ExecuteCodeFunction(fn,self,self,args);
        var prior=Call("draw_get_alpha");
        if(!prior.HasValue)return;
        void Alpha(double a)=>Call("draw_set_alpha",Math.Clamp(a,0,1));
        bool Line(double x,double y,double ex,double ey,double width,int color)=>
            Call("draw_line_width_color",x,y,ex,ey,width,(double)color,(double)color).HasValue;
        bool Ring(double x,double y,double r,int color,bool outline=true)=>
            Call("draw_circle_color",x,y,r,(double)color,(double)color,outline).HasValue;
        bool Sprite(RValue id,double frame,double x,double y,double scale,double angle,double opacity)=>
            Call("draw_sprite_ext",id,frame,x,y,scale,scale,angle,0xFFFFFF,opacity).HasValue;
        const int red=0x6250FF,light=0xE5FAFF;
        try{
            foreach(var h in hazards){
                var a=h.Spec;
                double x=a.X,y=a.Y,r=a.Size;
                double elapsed=h.Start<0?0:t-h.Start;
                bool visible=false;
                if(a.Kind==ExtraKind.Minion){
                    if(h.FromFish){
                        if(LiveFish()!=null){DrawFishRing(elapsed);h.Show(t);}
                        continue;
                    }
                    Alpha(.85);
                    visible=Ring(x,y,r,red);
                    double bob=4*Math.Sin(t/250.0);
                    if(ExtraAsset(self,"spr_effect_jellycat") is RValue cat)
                        Sprite(cat,Math.Floor(elapsed/80)%Math.Max(1,Call("sprite_get_number",cat)?.ToDouble(1)??1),x,y+bob,r/100,0,1);
                    else Ring(x,y+bob,.86*r,0xCC68AE,false);
                    if(h.Flash>=0 && t-h.Flash<140){Alpha(.63);Ring(x,y,r,light,false);}
                    double top=y-r-13;
                    Alpha(1);
                    Line(x-r-2,top,x+r+2,top,12,0x251633);
                    Line(x-r,top,x-r+2*r*h.Hp/a.Health,top,7,red);
                }
                if(visible)h.Show(t);
            }
            if(impactAt<0)return;
            double p=Math.Clamp((t-impactAt)/420.0,0,1),fade=1-p;
            double hx=impactX,hy=impactY;
            Alpha(fade*.68);
            Ring(hx,hy,32+52*p,guarded?0xFFE481:red,false);
            Alpha(fade);
            Ring(hx,hy,30+74*p,light);
            if(guarded){
                Ring(hx,hy,52+52*p,0xFFE481);
                return;
            }
            if(ExtraAsset(self,"spr_effect_blade_hit") is RValue hit){
                double frames=Call("sprite_get_number",hit)?.ToDouble(1)??1;
                Sprite(hit,Math.Floor(p*Math.Max(0,frames-1)),hx,hy,1.55,25,fade);
            }
            for(int j=0;j<12;j++){
                double angle=j*Math.PI/6+.25,u=Math.Cos(angle),v=Math.Sin(angle);
                double d=9+78*Math.Sqrt(p),end=d+(j%3==0?66:25)*fade;
                Line(hx+d*u,hy+d*v,hx+end*u,hy+end*v,1+8*fade,red);
                Line(hx+d*u,hy+d*v,hx+end*u,hy+end*v,1+4*fade,light);
            }
        }finally{Call("draw_set_alpha",prior.Value);}
    }
}
