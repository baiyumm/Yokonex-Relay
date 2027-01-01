using RNSReloaded.Interfaces.Structs;
namespace Yokonex.Dodeca;
public unsafe partial class Mod {

    private RValue? warningSprite,ringSprite,fillSprite;
    private bool spritesChecked;

    // Resolve indices by name from the installed game's sprite directory only.
    // Never assume an index is stable between game updates.
    private static Dictionary<string,int> SpriteDirectory(){
        var ids=new Dictionary<string,int>();
        using var file=File.Open(Path.Combine(Path.GetDirectoryName(Environment.ProcessPath!)!,"data.win"),
            FileMode.Open,FileAccess.Read,FileShare.ReadWrite);
        using var reader=new BinaryReader(file);
        if(reader.ReadUInt32()!=0x4D524F46)return ids; // FORM
        file.Position=8;
        while(file.Position+8<=file.Length){
            var tag=reader.ReadUInt32();
            var size=reader.ReadUInt32();
            if(size>file.Length-file.Position)break;
            if(tag!=0x54525053){file.Position+=size;continue;} // SPRT
            int count=reader.ReadInt32();
            if(count<1 || count>100000 || count*4+4>size)break;
            long table=file.Position;
            for(int i=0;i<count && ids.Count<3;i++){
                file.Position=table+4*i;
                file.Position=reader.ReadUInt32();
                long name=reader.ReadUInt32();
                int width=reader.ReadInt32(),height=reader.ReadInt32();
                if(width!=height || (width!=256 && width!=512))continue;
                file.Position=name;
                var bytes=reader.ReadBytes(32);
                int end=Array.IndexOf(bytes,(byte)0);
                if(end<=0)continue;
                string key=System.Text.Encoding.ASCII.GetString(bytes,0,end);
                if(key is "spr_focus_circle" or "spr_effect_faded_circle" or "spr_pattern_warning")ids[key]=i;
            }
            break;
        }
        return ids;
    }
    private void ResolveSprites(CInstance* self){
        spritesChecked=true;
        Dictionary<string,int>? directory=null;
        RValue? Asset(string key){
            var id=game.ExecuteCodeFunction("asset_get_index",self,self,[Label(key)]);
            Log($"Sprite lookup {key} type={id?.Type} value={id?.ToDouble(-1)}");
            if(id.HasValue && (id.Value.Type==RValueType.Ref || id.Value.ToDouble(-1)>=0))return id;
            directory??=SpriteDirectory();
            if(!directory.TryGetValue(key,out int index))return null;
            Log($"Sprite directory {key} index={index}");
            return new RValue((double)index);
        }
        warningSprite=Asset("spr_pattern_warning");
        ringSprite=Asset("spr_focus_circle");
        fillSprite=Asset("spr_effect_faded_circle");
    }

}
