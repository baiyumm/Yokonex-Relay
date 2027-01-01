using RNSReloaded.Interfaces.Structs;
namespace Reloaded.Hooks.Definitions {public record IHook<T>(T OriginalFunction);}
namespace RNSReloaded.Interfaces.Structs {
 public unsafe delegate RValue* ScriptDelegate(CInstance* s,CInstance* o,RValue* r,int n,RValue** a);
 public enum RValueType{Real,Object}
 public struct CInstance{public int ID;public float x,y;}
 public unsafe struct RValue(double x){
    public RValueType Type=RValueType.Real;
    public CInstance* Object=null;
    public double Real=x;
    public static implicit operator RValue(double v)=>new(v);
    public double ToDouble(double fallback)=>Real;
 }
}
namespace Yokonex.Dodeca {
public unsafe partial class Mod{
 private FloatingFish? fish=new(new Random(2));
 private bool haveMinion;
 private List<ActiveExtra> hazards=new();
 private List<Plan> plans=new();
 private Queue<int> pendingAttacks=new();
 private Reloaded.Hooks.Definitions.IHook<ScriptDelegate>? enemyDamage;
 private Mod game=>this;
 private RValue* v;
 private int slot=1,grants,spawns;private bool delay;
 private RValue* At(RValue* a,int k)=>a==v?v+(k+1)*4:a+k;
 private RValue* FindGlobalValue(string k)=>k=="playerNum"?v+30:k=="player"?v:v+16;
 private int Count(RValue* a)=>4;
 private int ScriptFindId(string k)=>100001;
 private double EnemyHp(int i)=>v[17+i].Real;
 private double BossMax(int i)=>1000;
 private bool Numeric(RValue* p)=>p!=null;
 private long Number(RValue* p)=>(long)p->Real;
 private RValue* FindValue(CInstance* u,string k)=>v+(k switch{"playerId"=>21,"teamId"=>22,"focusPlayerId"=>23,_=>24});
 private RValue Label(string k)=>0;
 private void Log(string msg,bool once=true)=>Console.WriteLine(msg);
 private RValue? ExecuteScript(string k,CInstance* s,CInstance* o,RValue[] args){
  if(k=="scrbp_spawn_add"){spawns++;if(slot==1 && !delay){v[9].Object->ID++;v[18]=999;}return new RValue(slot);}
  grants++;return null;
 }
 public static void Main()=>new Mod().Test();
 void Test(){
  var mem=stackalloc RValue[40];v=mem;
  for(int i=0;i<40;i++)v[i]=0;
  CInstance boss=new(){ID=20},unit=new(){ID=30},player=new(){ID=12};
  v[4]=new(0){Type=RValueType.Object,Object=&player};
  v[8]=new(0){Type=RValueType.Object,Object=&boss};
  v[9]=new(0){Type=RValueType.Object,Object=&unit};
  v[17]=5000;v[21]=1;v[22]=1;v[23]=1;
  fish!.Spawn(0,0,5000);
  slot=0;TrySummon(&boss);
  if(fishSlot!=-1||grants!=0||EnemyHp(0)!=5000)throw new Exception("boss");
  ForgetUnit();slot=1;v[18]=100;TrySummon(&boss);TrySummon(&boss);
  if(fishSlot!=1||grants!=1||EnemyHp(1)!=1000)throw new Exception("registration");
  v[18]=400;SyncFish(fish,20);
  if(!fishFocused||fish.Body!.Hp!=400||unit.x<=0)throw new Exception("sync");
  int rings=0;
  fishRing=new((s,o,r,n,a)=>{rings++;return r;});
  DrawFishRing(500);ObserveRing(&unit,&unit,null,0,null);DrawFishRing(900);
  if(rings!=2)throw new Exception("double ring");
  unit.ID=42;unit.x=30;SyncFish(fish,30);
  if(unit.x!=30||fishSlot!=-1)throw new Exception("slot reuse");
  ForgetUnit();v[18]=0;delay=true;TrySummon(&boss);
  if(fishSlot!=-1)throw new Exception("occupied slot");
  int old=spawns;unit.ID++;TrySummon(&boss);
  if(fishSlot!=1||spawns!=old||EnemyHp(1)!=400)throw new Exception("deferred bind");
  int kills=0;
  enemyDamage=new((s,o,r,n,a)=>{kills++;v[17+(int)a[1]->Real]=0;return r;});
  v[31]=1;
  if(CleanupAdds(&boss))throw new Exception("early");
  hazards.Add(fish.Body!);pendingAttacks.Enqueue(1);
  v[17]=0;v[19]=500;
  if(!CleanupAdds(&boss)||kills!=1||haveMinion||EnemyHp(1)!=0||fish!=null||hazards.Count!=0||pendingAttacks.Count!=0||EnemyHp(2)!=500)throw new Exception("victory");
  CleanupAdds(&boss);
  fish=new(new Random(1));addsFinished=false;v[31]=2;v[18]=250;
  if(CleanupAdds(&boss)||kills!=1)throw new Exception("second boss");
  v[18]=0;fishSlot=2;fishInstance=33;v[10]=v[9];
  if(!CleanupAdds(&boss)||kills!=1||EnemyHp(2)!=500)throw new Exception("foreign add");
  Console.WriteLine("Victory, multi-boss, instance reuse, no double kill OK");
  Console.WriteLine("Native fish slot safety, focus, HP, position and ring dispatch OK");
 }
}
}