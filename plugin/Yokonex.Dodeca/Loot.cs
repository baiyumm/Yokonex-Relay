using Reloaded.Hooks.Definitions;
using RNSReloaded.Interfaces.Structs;

namespace Yokonex.Dodeca;

public unsafe partial class Mod {
    // Diagnostics only. Record possible loot IDs during table generation, never
    // replace a choice until the argument layout is confirmed on this game build.
    private IHook<ScriptDelegate>? lootTable,lootItem;
    private int tableDepth,tableCount,dataCount;
    private readonly List<string> candidates=new();
    private void CheckLoot(){
        var items=game.FindGlobalValue("itemData");
        int count=Count(items);
        if(count==dataCount || count<1 || count>20000)return;
        dataCount=count;
        var keys=new List<string>();
        for(int i=0;i<count;i++){
            var key=Key(At(items,i),0);
            if(key.StartsWith("it_yokonex_",StringComparison.Ordinal) || key.StartsWith("pt_yokonex_",StringComparison.Ordinal))keys.Add(i+"="+key);
        }
        Log("Loot sheet "+keys.Count+" "+string.Join(",",keys));
    }
    private RValue* OnLootTable(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(tableDepth++==0)candidates.Clear();
        try{return lootTable!.OriginalFunction(s,o,r,n,a);}
        finally{
            if(--tableDepth==0 && ++tableCount<=100)
                Log("Loot table "+tableCount+" candidates "+string.Join(" / ",candidates),false);
        }
    }
    private RValue* OnLootItem(CInstance* s,CInstance* o,RValue* r,int n,RValue** a){
        if(n>0 && a!=null){
            try{
                long id=Number(a[0]);
                var items=game.FindGlobalValue("itemData");
                if(id>=0 && id<Count(items)){
                    string key=Key(At(items,(int)id),0);
                    if(checkingPurchase && key.StartsWith("pt_",StringComparison.Ordinal))purchasedPotion=true;
                    if(key.StartsWith("pt_yokonex_",StringComparison.Ordinal))
                        Log($"Potion created key={key} args={Args(n,a)}",false);
                }
            }catch(Exception ex){Log("Potion item "+ex.GetType().Name);}
        }
        if(tableDepth>0 && tableCount<100 && candidates.Count<32 && a!=null){
            try{
                var data=game.FindGlobalValue("itemData");
                var ids=new List<string>();
                for(int i=0;i<n && i<12;i++){
                    long id=Number(a[i]);
                    if(id<0 || id>=Count(data))continue;
                    string key=Key(At(data,(int)id),0);
                    if(key.StartsWith("it_",StringComparison.Ordinal))ids.Add(i+"="+key);
                }
                candidates.Add(string.Join(",",ids));
            }catch(Exception e){Log("Loot check "+e.GetType().Name);}
        }
        return lootItem!.OriginalFunction(s,o,r,n,a);
    }
}