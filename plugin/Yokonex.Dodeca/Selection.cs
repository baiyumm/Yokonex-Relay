using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    private readonly AccessoryLibrary library=new();
    private readonly Dictionary<int,int> rings=new();
    private int nativeId=-1,ringNative=-1,gridPage=-1;
    private long menuTime=-1000;
    private bool nativeChanged;
    private readonly GridPress press=new();
    // Gameplay is keyed by the selected entry, independent of its visual slot.
    private static int AccessoryEffect(string key)=>key switch {
        "tr_bind_0"=>1, "tr_bind_1"=>2, "tr_bind_2"=>4, "tr_bind_3"=>8, "tr_bind_4"=>16, _=>0
    };
    private void Catalog(){
        var data=game.FindGlobalValue("trinketData");
        int count=Count(data);
        if(count<5 || count>512 || library.Count==count)return;
        for(int i=0;i<count;i++){
            var row=At(data,i);
            string key=Key(data,i);
            if(!key.StartsWith("tr_",StringComparison.Ordinal))continue;
            int mask=AccessoryEffect(key);
            string name=mask!=0 && i-dodeca is >=0 and <5?LockText.Names[i-dodeca]:Key(row,1);
            int ring=(int)Number(At(row,17));
            bool isRing=key is "tr_normal_ring" or "tr_magic_ring" || key.StartsWith("tr_magic_ring_",StringComparison.Ordinal);
            library.Register(new(i,key,name,isRing,mask));
            if(isRing && ring>=0)rings[ring]=i;
        }
        Log($"Catalog {library.Count} rings={string.Join(",",rings)}");
    }
    private void UpdateSelection(long row){
        if(row<0 || dodeca<0)return;
        Catalog();
        if(row==nativeId || !library.Known((int)row))return;
        bool initial=nativeId<0;
        nativeId=(int)row;
        var now=Environment.TickCount64;
        if(initial || now-menuTime<450){
            library.Toggle(nativeId);
            nativeChanged=true;
            SelectionLog();
        }else if(!library.Has(nativeId) && nativeId!=0){
            library.Toggle(nativeId);
            SelectionLog();
        }
    }
    private void KeepCurrent(){
        library.Clear();formation.Clear();
        if(nativeId>0)library.Toggle(nativeId);
        SelectionLog();
    }
    private void SelectionLog(){
        int main=library.LockIndex(nativeId);
        formation.Arrange(main,library.Locks);
        flashUntil=Environment.TickCount64+380;
        Log($"Display native={nativeId} active=[{string.Join(",",library.Selected)}] following=[{string.Join(",",formation.Pins)}] mask={library.Effects}",false);
    }
    private readonly List<(int Id,double X,double Y)> markerCells=new();
    private long nextGrid;
    private int Cell(RValue* grid,int row,int col){
        var cell=At(At(grid,row),col);
        return Numeric(cell)?(int)Number(cell):-1;
    }
    private void SyncRing(int clicked=-1){
        var field=At(game.FindGlobalValue("playerRing"),0);
        if(!Numeric(field))return;
        int ring=(int)Number(field);
        if(ring==ringNative && clicked==ring && rings.TryGetValue(ring,out int current)){
            library.Toggle(current);SelectionLog();
        }
        if(ring!=ringNative && rings.TryGetValue(ring,out int id)){
            if(ring>0 || ringNative>=0){
                library.Toggle(id);
                SelectionLog();
            }
            ringNative=ring;
        }
    }
    private void Preview(CInstance* self){
        long now=Environment.TickCount64;
        if(now-menuTime>450){nativeChanged=false;press.Reset();}
        menuTime=now;
        UpdateSelection(Number(At(game.FindGlobalValue("playerTrinket"),0)));
        bool changed=nativeChanged;
        nativeChanged=false;
        if(self->x<0 || self->y<0)return;
        RValue Call(string fn,params RValue[] a)=>game.ExecuteCodeFunction(fn,self,self,a)??new RValue();
        double w=Call("display_get_gui_width").ToDouble(),h=Call("display_get_gui_height").ToDouble();
        if(w<400 || h<240)return;
        double scale=Math.Min(w/1920,h/1080);
        double mx=Call("device_mouse_x_to_gui",0.0).ToDouble(-1);
        double my=Call("device_mouse_y_to_gui",0.0).ToDouble(-1);
        bool click=press.Read(Call("mouse_check_button",1.0).ToBool(),Call("mouse_check_button_pressed",1.0).ToBool());
        var align=Call("draw_get_halign");var valign=Call("draw_get_valign");var alpha=Call("draw_get_alpha");
        if(!Numeric(&align)||!Numeric(&valign)||!Numeric(&alpha))return;
        double height=Call("string_height",Label("88")).ToDouble();
        if(height<1)return;
        void Box(double x,double y,double width,double size,int c){
            Call("draw_rectangle_color",x,y,x+width,y+size,c,c,c,c,false);
        }
        void Caption(string key,double x,double y,double size,int color){
            double zoom=scale*size/height;
            Call("draw_text_transformed_color",x,y,Label(key),zoom,zoom,0.0,color,color,color,color,1.0);
        }
        try{
            Call("draw_set_halign",1.0);Call("draw_set_valign",1.0);
            Call("draw_set_alpha",1.0);
            int rows=(int)Number(game.FindValue(self,"rowNum")),cols=(int)Number(game.FindValue(self,"columnNum"));
            var ids=game.FindValue(self,"trId");
            var cellRings=game.FindValue(self,"ringId");
            var keys=game.FindValue(self,"trKey");
            var xs=game.FindValue(self,"xPos");var ys=game.FindValue(self,"yPos");
            int page=(int)Number(game.FindValue(self,"backColor"));
            if(page!=gridPage){
                gridPage=page;
                nextGrid=0;
                Log($"Grid {page} {rows}x{cols} first={Cell(ids,0,0)},{Cell(ids,0,1)} key={Key(At(keys,0),1)} xy={Cell(xs,0,0)},{Cell(ys,0,0)} ring={Cell(cellRings,0,0)}");
            }
            if(now>=nextGrid || click){
                nextGrid=now+400;
                markerCells.Clear();
                bool relative=Cell(xs,0,0)<0;
                var offsetsX=game.FindValue(self,"mousesq_x");
                var offsetsY=game.FindValue(self,"mousesq_y");
                int cell=0;
                for(int r=0;r<Math.Min(rows,10);r++)for(int c=0;c<Math.Min(cols,12);c++){
                    int id=Cell(ids,r,c);
                    if(id<0 && !rings.TryGetValue(Cell(cellRings,r,c),out id))continue;
                    if(!library.Known(id))continue;
                    double x=Cell(xs,r,c),y=Cell(ys,r,c);
                    if(relative){x+=self->x;y+=self->y;}
                    if(x<45 || x>w-45 || y<85 || y>h-50){
                        var ox=At(offsetsX,cell);var oy=At(offsetsY,cell);
                        if(!Numeric(ox)||!Numeric(oy))continue;
                        x=self->x+ox->ToDouble();y=self->y+oy->ToDouble();
                    }
                    cell++;
                    markerCells.Add((id,x,y));
                }
                Log($"Grid mapped {page} cells={markerCells.Count}");
            }
            // The native equip border and hover cursor are independent. Only a
            // confirmed native change or a new press on the current cell toggles it.
            int clickedRing=-1;
            if(click && my>85*scale){
                double halfW=Number(game.FindValue(self,rows==1?"spacingX2":"spacingX"))*.5;
                double halfH=Number(game.FindValue(self,rows==1?"spacingY2":"spacingY"))*.5;
                int target=GridPress.Hit(markerCells,mx,my,halfW,halfH);
                if(target>=0 && library.Known(target)){
                    if(library[target].Ring)
                        clickedRing=(int)Number(At(At(game.FindGlobalValue("trinketData"),target),17));
                    else if(GridPress.Repeat(target,nativeId,changed)){
                        library.Toggle(target);
                        SelectionLog();
                    }
                    Log($"Grid press id={target} native={nativeId} changed={changed} ring={clickedRing}",false);
                }
            }
            SyncRing(clickedRing);
            int count=formation.Pins.Count;
            double width=340+158*count;
            double X(double v)=>(w-width*scale)/2+v*scale;
            double Y(double v)=>v*scale;
            Box(X(0),Y(10),width*scale,Y(66),0x241D19);
            Caption("已选 "+library.Selected.Count,X(65),Y(34),18,0xCDFF82);
            Caption("跟随 "+count,X(65),Y(56),14,0xDED4CD);
            Box(X(132),Y(16),200*scale,Y(54),0x453829);
            Caption(library.Known(nativeId)?library[nativeId].Name:"无装饰",X(232),Y(33),18,0xFFFFFF);
            Caption("原版佩戴",X(232),Y(57),14,0xA8DEFF);
            for(int i=0;i<count;i++){
                double start=338+158*i;
                Box(X(start),Y(16),152*scale,Y(54),0x38312C);
                Caption(library[dodeca+formation.Pins[i]].Name,X(start+76),Y(33),18,0xFFFFFF);
                Caption("魔锁跟随",X(start+76),Y(57),14,0x9DFF78);
            }
            foreach(var (id,x,y) in markerCells){
                if(!library.Has(id))continue;
                bool shown=id==nativeId || formation.Has(library.LockIndex(id)) ||
                    (library[id].Ring && rings.GetValueOrDefault(ringNative,-1)==id);
                double baseY=y+(rows==1?59:51)*scale;
                Box(x-27*scale,baseY,54*scale,8*scale,0x201718);
                Box(x-25*scale,baseY+2*scale,50*scale,4*scale,shown?0x9DFF78:0xFFC591);
            }
        }finally{
            Call("draw_set_alpha",alpha);Call("draw_set_halign",align);Call("draw_set_valign",valign);
        }
    }
}