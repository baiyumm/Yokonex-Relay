using RNSReloaded.Interfaces.Structs;
using Reloaded.Hooks.Definitions;
namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    // The game rebuilds localized trinket rows on a language change or mod reload.
    // Read by key and content, since column offsets change between builds.
    // Some panels keep their own cached strings from before the first selection.
    // Use a local argument list for those panels; do not edit the caller's values.
    private readonly List<IHook<ScriptDelegate>> labelHooks=new();
    private void InitLockLabels(){
        foreach(string name in new[]{"scr_lang_draw_string_item","scr_lang_draw_itemdesc",
                                   "scr_lang_insert_newlines_item","scr_lang_draw_string_fancy"}){
            IHook<ScriptDelegate>? hook=null;
            RValue* Draw(CInstance* self,CInstance* other,RValue* result,int n,RValue** args){
                var draw=hook!.OriginalFunction;
                if(args!=null && n>0 && n<=32){
                    RValue label=default;
                    int replace=-1;
                    try{
                        for(int k=0;k<n && replace<0;k++){
                            if(args[k]==null || args[k]->Type!=RValueType.String)continue;
                            var value=game.GetString(args[k]);
                            var description=AccessoryDescription(value);
                            if(description!=null){
                                label=Label(description);
                                if(label.Type==RValueType.String && game.GetString(&label)==description)replace=k;
                                continue;
                            }
                            if(!value.EndsWith("面体魔锁",StringComparison.Ordinal) &&
                               !value.StartsWith("一种神奇的魔法束缚。",StringComparison.Ordinal))continue;
                            for(int id=0;id<5;id++){
                                var text=LockText.Replace(value,id);
                                if(text==null)continue;
                                label=Label(text);
                                if(label.Type==RValueType.String && game.GetString(&label)==text)replace=k;
                                break;
                            }
                        }
                    }catch(Exception ex){Log("Lock caption "+ex.GetType().Name);}
                    if(replace>=0){
                        RValue** local=stackalloc RValue*[n];
                        for(int j=0;j<n;j++)local[j]=args[j];
                        local[replace]=&label;
                        return draw(self,other,result,n,local);
                    }
                }
                return draw(self,other,result,n,args);
            }
            Register(name,Draw,out hook);
            if(hook!=null)labelHooks.Add(hook);
        }
    }
    private static string? AccessoryDescription(string value)=>value switch {
        Floof.Original=>Floof.Description,
        Floof.GoldOriginal=>Floof.GoldDescription,
        Floof.RainbowOriginal=>Floof.RainbowDescription,
        Floof.MoonOriginal=>Floof.MoonDescription,
        Showcase.Original=>Showcase.Description,
        FloatingFish.Original=>FloatingFish.Description,
        MoneyPouch.Original=>MoneyPouch.Description,
        StatusAccessories.HolyOriginal=>StatusAccessories.HolyDescription,
        StatusAccessories.BrushOriginal=>StatusAccessories.BrushDescription,
        _=>null
    };
    private long nextLabels;
    private void RefreshLockLabels(RValue* data){
        long now=Environment.TickCount64;
        if(now<nextLabels)return;
        nextLabels=now+1500;
        try{
            for(int i=0;i<Count(data);i++){
                var key=Key(data,i);
                if(key is Floof.Key or Floof.Gold or Floof.Rainbow or Floof.Moon or Showcase.Key or FloatingFish.Key or MoneyPouch.Key or StatusAccessories.Holy or StatusAccessories.Brush)
                    UpdateLabelFields(At(data,i),-1,1,key);
            }
            for(int i=0;i<5;i++){
                if(Key(data,dodeca+i)!="tr_bind_"+i)continue;
                var row=At(data,dodeca+i);
                UpdateLabelFields(row,i,1);
            }
        }catch(Exception ex){Log("Lock text "+ex.GetType().Name);}
    }
    private void UpdateLabelFields(RValue* row,int id,int depth,string? key=null){
        int n=Count(row);
        if(n<1 || n>128)return;
        for(int j=0;j<n;j++){
            var field=row->Get(j);
            if(field==null)continue;
            if(depth>0 && field->Type==RValueType.Array)UpdateLabelFields(field,id,depth-1,key);
            if(field->Type!=RValueType.String)continue;
            var value=game.GetString(field);
            var replacement=key switch {
                Floof.Key when value==Floof.Original=>Floof.Description,
                Floof.Gold when value==Floof.GoldOriginal=>Floof.GoldDescription,
                Floof.Rainbow when value==Floof.RainbowOriginal=>Floof.RainbowDescription,
                Floof.Moon when value==Floof.MoonOriginal=>Floof.MoonDescription,
                Showcase.Key when value==Showcase.Original=>Showcase.Description,
                FloatingFish.Key when value==FloatingFish.Original=>FloatingFish.Description,
                MoneyPouch.Key when value==MoneyPouch.Original=>MoneyPouch.Description,
                StatusAccessories.Holy when value==StatusAccessories.HolyOriginal=>StatusAccessories.HolyDescription,
                StatusAccessories.Brush when value==StatusAccessories.BrushOriginal=>StatusAccessories.BrushDescription,
                null=>LockText.Replace(value,id),
                _=>null
            };
            if(replacement==null)continue;
            var label=Label(replacement);
            if(label.Type!=RValueType.String || game.GetString(&label)!=replacement){
                Log($"Lock label encoding failed {id}");
                continue;
            }
            row->Set(j,label);
            var updated=row->Get(j);
            if(updated!=null && updated->Type==RValueType.String && game.GetString(updated)==replacement)
                Log(id<0?$"Localized {key} {replacement}":$"Localized tr_bind_{id} {replacement}");
        }
    }
}