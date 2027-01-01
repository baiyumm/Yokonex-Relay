using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private readonly DamageMeter meter=new();
    private bool meterVisible=true;
    private long lastHotbar=-1000,lastToggle=-1000;
    private readonly Dictionary<string,RValue> labels=new();
    private readonly string[] sourceLabels=["主技能","次技能","特殊技能","防御技能","战利品","持续伤害","其他","狂暴反伤"];
    // GameMaker colors use BGR order.
    private readonly int[] tints=[0xC2E577,0xFFD07A,0xF5AEBF,0xEBC66A,0x80D8FC,0xC992EF,0xBAA798,0x7A86FF];
    private int shownHits=-1;
    private int[] sorted=[];
    private string[] values=new string[8];
    private string sum="0";
    private void FinishMeter(){
        if(!meter.Active)return;
        meter.Finish();
        Log(meter.Report(),false);
    }
    private void BeginMeter(){
        FinishMeter();
        if(Number(At(game.FindGlobalValue("playerNum"),0))!=1)return;
        meter.Begin();
        shownHits=-1;
    }
    private void MeterFrame(CInstance* self,byte draw){
        try{
            long now=Environment.TickCount64;
            if(draw==2)lastHotbar=now;
            else if(now-lastHotbar<200)return;
            if(DemoActive)DemoClock();
            if(!meter.Active && meter.Hits==0 && combat.Notices.Count==0)return;
            if(Number(At(game.FindGlobalValue("playerNum"),0))!=1){
                FinishMeter();
                return;
            }
            if(now-lastToggle>200 && Pressed(119)){
                lastToggle=now;
                meterVisible=!meterVisible;
                Log($"Meter visible={meterVisible}",false);
            }
            if(!meterVisible && fate==null && combat.Notices.Count==0 && !DemoActive)return;
            if(shownHits!=meter.Hits){
                shownHits=meter.Hits;
                sorted=Enumerable.Range(0,8).Where(i=>meter.Loss[i]>0).OrderByDescending(i=>meter.Loss[i]).ToArray();
                foreach(int i in sorted)values[i]=DamageMeter.Amount(meter.Loss[i]);
                sum=DamageMeter.Amount(meter.Total);
            }
            RenderMeter(self);
        }catch(Exception ex){Log("HUD "+ex.GetType().Name);}
    }
    private RValue Label(string key){
        if(labels.TryGetValue(key,out var label))return label;
        // Keep only fixed labels and single digits; never allocate a game string per hit.
        if(key.All(c=>c<128))label=new RValue(key);
        else{
            var chars=key.Select(c=>game.ExecuteCodeFunction("chr",[(double)c])??new RValue("?")).ToArray();
            label=game.ExecuteCodeFunction("string_concat",chars)??new RValue("?");
        }
        labels[key]=label;
        return label;
    }
    private void RenderMeter(CInstance* self){
        RValue Call(string fn,params RValue[] args)=>game.ExecuteCodeFunction(fn,self,self,args)??new RValue();
        double w=Call("display_get_gui_width").ToDouble(),h=Call("display_get_gui_height").ToDouble();
        if(w<400 || h<240)return;
        double scale=Math.Min(w/1600,h/900);
        double left=w-254*scale,top=90*scale;
        var align=Call("draw_get_halign");
        var valign=Call("draw_get_valign");
        var alpha=Call("draw_get_alpha");
        if(!Numeric(&align)||!Numeric(&valign)||!Numeric(&alpha))return;
        var previousFont=Call("draw_get_font");
        bool switchFont=ValidFont(previousFont) && hudFont.HasValue;
        double fontHeight=0;
        double X(double x)=>left+x*scale;
        double Y(double y)=>top+y*scale;
        void Rect(double x,double y,double width,double height,int color){
            Call("draw_rectangle_color",X(x),Y(y),X(x+width),Y(y+height),color,color,color,color,false);
        }
        void TextAt(string key,double x,double y,int color,double size=17){
            double zoom=scale*size/fontHeight;
            Call("draw_text_transformed_color",X(x),Y(y),Label(key),zoom,zoom,0.0,color,color,color,color,1.0);
        }
        void NumberAt(string val,double y,int color,double size){
            double x=220;
            for(int j=val.Length-1;j>=0;j--){
                x-=size*(val[j]=='.'?0.33:0.62);
                TextAt(val[j].ToString(),x,y,color,size);
            }
        }
        try{
            if(switchFont)Call("draw_set_font",hudFont.GetValueOrDefault());
            fontHeight=Call("string_height",Label("88")).ToDouble();
            if(fontHeight<1)return;
            if(!fontReported || (switchFont && !switchReported)){
                fontReported=true;switchReported=switchFont;
                Log($"HUD font previous={FontId(previousFont)} selected={FontId(Call("draw_get_font"))} source={fontSource} height={fontHeight} cnWidth={Call("string_width",Label("命运")).ToDouble()}",false);
            }
            Call("draw_set_halign",0.0);Call("draw_set_valign",0.0);
            if(DemoActive && demoCaption!=null){
                Call("draw_set_alpha",0.84);
                Rect(0,-42,234,36,0x291D26);
                Call("draw_set_alpha",1.0);
                TextAt(demoCaption,10,-36,0xFCE2BB,16);
            }
            if(meterVisible){
            Call("draw_set_alpha",0.82);
            Rect(0,0,234,sorted.Length*31+72,0x261C1A);
            Call("draw_set_alpha",1.0);
            Rect(0,0,3,42,0xC2E577);
            TextAt(meter.Active?"本场实伤":"上场实伤",13,10,0xE8FFF2,19);
            NumberAt(sum,9,0xC2E577,21);
            Rect(13,39,207,1,0x52413D);
            double y=46;
            foreach(int i in sorted){
                TextAt(sourceLabels[i],13,y,0xF5F2F0);
                NumberAt(values[i],y,0xFFFFFF,17);
                Rect(13,y+20,207,3,0x4A3835);
                Rect(13,y+20,Math.Max(1,207*meter.Loss[i]/meter.Total),3,tints[i]);
                y+=31;
            }
            TextAt("F8",13,y,0xC2E577,14);
            TextAt("隐藏统计",37,y,0xC9BBB4,14);
            }
            double y0=meterVisible?sorted.Length*31+80:0;
            var alerts=combat.Notices;
            double step=alerts.Count>6?29:36;
            foreach(var alert in alerts){
                Rect(0,y0,234,step-3,0x302039);
                Rect(0,y0,3,step-3,0x7874FF);
                TextAt(alert.Name,10,y0+(step-21)/2,0xE4DDFF,16);
                TextAt("惩罚",191,y0+(step-21)/2,0x9290FF,15);
                y0+=step;
            }
            if(fate is { } f){
                var rows=f.Rows().ToArray();
                int accent=f.Face==20?0x77D9FF:f.Face==1?0x7874FF:0xFFB6D9;
                Call("draw_set_alpha",.87);
                Rect(0,y0,234,61+rows.Length*23,0x302039);
                Call("draw_set_alpha",1.0);
                Rect(0,y0,3,31,accent);
                TextAt("D20",12,y0+6,accent,17);
                TextAt(Fate.Titles[f.Face],58,y0+6,0xFFFFFF,17);
                if(f.Face!=0)NumberAt(f.Face.ToString(),y0+5,accent,20);
                Rect(12,y0+30,208,3,0x584457);
                Rect(12,y0+30,208*Math.Clamp((f.Next-f.Now)/(f.Half?5000.0:10000.0),0,1),3,accent);
                TextAt("下次投掷",12,y0+37,0xE3CBDB,15);
                NumberAt(((f.Next-f.Now+999)/1000).ToString(),y0+37,accent,16);
                double line=y0+58;
                Log("D20 HUD ready");
                foreach(var (title,ms) in rows){
                    TextAt(title,12,line,0xFFF1FB,15);
                    if(ms!=0)NumberAt((ms<0?-ms:(ms+999)/1000).ToString(),line,accent,16);
                    line+=23;
                }
            }
            Log($"HUD ready draw={lastHotbar>0} size={w}x{h}");
        }finally{
            if(switchFont)Call("draw_set_font",previousFont);
            Call("draw_set_alpha",alpha);
            Call("draw_set_halign",align);
            Call("draw_set_valign",valign);
        }
    }
}
