using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {
    // Borrow the game's loaded language font. Never allocate or delete a game font.
    private RValue? hudFont;
    private string fontSource="inherited";
    private bool fontReported,switchReported,foundChinese;
    private static bool ValidFont(RValue value)=>value.Type is RValueType.Ref or RValueType.Real or RValueType.Int32 or RValueType.Int64;
    private static string FontId(RValue value)=>value.Type==RValueType.Ref?"ref"+value.Int32:value.ToDouble(-1).ToString();
    private void RememberFont(CInstance* s,string source,bool chinese){
        var value=game.ExecuteCodeFunction("draw_get_font",s,s,[]);
        if(value is not RValue font || !ValidFont(font) || (font.Type!=RValueType.Ref && font.ToDouble()<0))return;
        hudFont=font;foundChinese=chinese;fontSource=source;
        Log($"HUD language font {FontId(font)} via {source}");
    }
    private void ObserveTextFont(CInstance* s,int n,RValue* args){
        if(foundChinese || n<3 || args==null || args[2].Type!=RValueType.String)return;
        try{
            foreach(char c in game.GetString(args+2)){
                if(c is >= '\u4e00' and <= '\u9fff'){RememberFont(s,"Chinese text",true);return;}
            }
        }catch(Exception ex){Log("HUD text sample "+ex.GetType().Name);}
    }
    private void InitHudFonts(){
        foreach(string name in new[]{"scr_lang_set_font","scr_lang_font_unload","scr_lang_font_load"}){
            IHook<ScriptDelegate>? hook=null;
            RValue* Handle(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
                if(name!="scr_lang_set_font"){
                    hudFont=null;foundChinese=fontReported=switchReported=false;fontSource="inherited";
                }
                var result=hook!.OriginalFunction(s,o,r,n,a);
                if(name=="scr_lang_set_font" && !hudFont.HasValue){
                    try{RememberFont(s,name,false);}catch(Exception ex){Log("HUD font "+ex.GetType().Name);}
                }
                return result;
            }
            Register(name,Handle,out hook);
            if(hook!=null)labelHooks.Add(hook);
        }
    }
}