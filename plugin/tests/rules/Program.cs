using System.Linq;
using System;
using Yokonex.Dodeca;
double[][] stats = [new double[39],new double[39],new double[39],new double[39]];
int[] expected = [528,1056,2112,4224];
for(int i=0;i<4;i++)stats[i][37]=expected[i];
int Clear() {
    int hits=0;
    for(int j=0;j<39;j++){
        if(!DodecaRule.Matches(stats[0][j],stats[1][j],stats[2][j],stats[3][j]))continue;
        for(int k=0;k<4;k++)stats[k][j]=0;
        hits++;
    }
    return hits;
}
if(Clear()!=1 || Clear()!=0 || stats[0][37]!=0)throw new Exception();
for(int i=1;i<4;i++)if(stats[i][37]!=0)throw new Exception();
if(DodecaRule.Matches(528,32,64,128)||DodecaRule.Matches(529,1056,2112,4224)||DodecaRule.Matches(528,1056,2112,0))throw new Exception();
Console.WriteLine("Replay OK: all four skill locks removed. Repeated and mismatched cases OK.");

var lines=new System.Text.StringBuilder();
var c=new Combat(text=>lines.Append(text));
c.Cast("mv_wizard_0");c.Sample(0);c.Reset();c.Start(3);
foreach(var key in new[]{"mv_wizard_0","mv_wizard_1_diamond","mv_wizard_2","mv_wizard_3","it_potion_0"})c.Cast(key);
c.Loot("it_emerald_chestplate",1);c.Shield();c.Loot("it_emerald_chestplate",0);c.Loot("it_emerald_chestplate",0);
System.Threading.Thread.Sleep(275);
c.Shield();c.Sample(2);c.Sample(2);c.Sample(1);c.Loot("it_ruby_circlet",1);c.Sample(0);c.Loot("it_ruby_circlet",0);c.Sample(0);c.Cast("mv_wizard_0");
c.Start(3);c.End();c.Sample(1);
System.IO.File.WriteAllText(System.AppContext.BaseDirectory+"replay.txt",lines.ToString());

var group=new Formation();
group.Arrange(0,[0,1,2,3,4]);
for(int t=0;t<4000;t+=16){
    var pos=new System.Numerics.Vector2(t<1400?t*.25f:t<2600?350-(t-1400)*.25f:50,125);
    group.Move(pos,t,0,30);
    for(int i=1;i<=4;i++){
        float gap=System.Numerics.Vector2.Distance(group.Position(i),pos);
        if(group.Position(i).X>=pos.X || !float.IsFinite(gap) || gap<12 || gap>85)throw new Exception("gap "+gap);
        for(int j=1;j<i;j++)if(System.Numerics.Vector2.Distance(group.Position(i),group.Position(j))<18)throw new Exception("overlap");
    }
}
group.Move(new(960,540),4100,0,30);
if(group.Position(1).X!=930)throw new Exception();
group.Clear();
Console.WriteLine("Formation motion, spacing, turn, teleport and reset OK.");

if(OctaRule.Resolve(3,3,3)!=(3,false) || OctaRule.Resolve(1,2,3)!=(2,false)
   || OctaRule.Resolve(5,3,5)!=(1,false) || OctaRule.Resolve(2,1,5)!=(5,true)
   || OctaRule.Resolve(1,0,3)!=(3,true) || OctaRule.Resolve(1,-1,3)!=(3,true))
    throw new Exception("Octa rule");
lines.Clear();c.Reset();c.Start(3);
for(int life=0;life<100;life++){
    c.Shield();c.OctaHit(1,false,true);c.Sample(1);
    c.Shield();c.OctaHit(3,true,true);c.Sample(3);
    c.Cast("mv_wizard_0");
    if(!c.Active)throw new Exception("Octa stopped");
}
c.End();c.Reset();c.OctaHit(1,false,false);c.OctaHit(3,true,false);c.OctaHit(3,true,false);
System.IO.File.WriteAllText(System.AppContext.BaseDirectory+"octa.txt",lines.ToString());
Console.WriteLine("Octa: blocked, healed, multi-damage, lethal, 100 repeated revivals and standalone OK.");

if(HexaRule.Outgoing(101,4,true)!=50.5 || HexaRule.Outgoing(100,7,true)!=50 ||
   HexaRule.Outgoing(100,3,true)!=100 || HexaRule.Outgoing(100,7,false)!=100 ||
   HexaRule.Outgoing(-4,7,true)!=-4)throw new Exception("Hexa multiplier");
if(HexaRule.Convert(4,false,4,false) || HexaRule.Convert(4,true,0,false) ||
   HexaRule.Convert(2,true,4,true) || !HexaRule.Convert(4,true,6,false))
    throw new Exception("Hexa classification");
if(HexaRule.Pulse(1000,3,3,4)!=(50.0,3,false) || HexaRule.Pulse(1000,3,3,6)!=(50.0,2,false) ||
   HexaRule.Pulse(1000,2,3,6)!=(50.0,1,false) || HexaRule.Pulse(1000,1,3,6)!=(50.0,3,true))
   throw new Exception("Hexa chain");
lines.Clear();c.Reset();c.Enrage();
foreach(int set in new[]{6,7}){
    c.Reset();if(set==7)c.Start(3);
    long remaining=3;
    double bossHp=1010;
    for(int tick=0;tick<20;tick++){
        var pulse=HexaRule.Pulse(1010,remaining,3,set);
        remaining=pulse.Hp;
        bossHp-=pulse.BossCost;
        c.Enrage();
        c.OctaHit(remaining,pulse.Revived,(set&1)!=0);
        c.Sample(remaining);
    }
    if(bossHp!=0 || remaining!=1)throw new Exception("20 pulses");
    c.End();
}
System.IO.File.WriteAllText(System.AppContext.BaseDirectory+"hexa.txt",lines.ToString());
Console.WriteLine("Hexa: half damage, classification, 20x5%, Octa fixed one, revival and Dodeca OK.");

var warnings=new EnrageWarnings();
if(warnings.Matches(0,4))throw new Exception("early piercing");
warnings.Mark(0);
if(warnings.Matches(0,0)||warnings.Matches(1,4)||warnings.Matches(0,-1))throw new Exception("wrong hit");
for(int i=0;i<20;i++){
    if(!HexaRule.Convert(7,warnings.Matches(0,4),4,false))throw new Exception("lost delayed pulse");
}
warnings.Reset();
if(warnings.Matches(0,4))throw new Exception("phase leak");
Console.WriteLine("Deferred flags=4 after warning, separate source, normal hits, phase reset OK.");

var meter=new DamageMeter();
meter.Begin();
for(int k=0;k<50;k++)meter.Add(Source.Primary,200,149.5,101,50.5,true);
meter.Add(Source.Status,20,10,20,10,true);
meter.Add(Source.Loot,40,40);
meter.Add(Source.Other,22,30);
meter.Add(Source.Special,50,double.NaN);
meter.Add(Source.Enrage,46.45,0);
meter.Add(Source.Defensive,3,-4,14,7,true);
meter.Finish();
meter.Add(Source.Loot,200,0);
if(meter.Total!=2584.45 || meter.PlayerLoss!=2538 || meter.Hits!=53 || meter.Loss[(int)Source.Enrage]!=46.45)
    throw new Exception(meter.Report());
Console.WriteLine(meter.Report());
meter.Begin();
if(meter.Total!=0 || meter.Hits!=0 || meter.Loss[0]!=0 ||
   DamageMeter.Classify(2,true,false)!=Source.Secondary ||
   DamageMeter.Classify(5,true,false)!=Source.Loot ||
   DamageMeter.Classify(-1,true,false)!=Source.Status ||
   DamageMeter.Classify(1,false,false)!=Source.Other)throw new Exception("Meter reset or source");

var fixture=System.IO.File.ReadAllLines(System.IO.Path.Combine(System.AppContext.BaseDirectory,"meter-fixture.txt"));
for(int battle=0;battle<2;battle++){
    meter.Begin();
    for(int j=0;j<12;j++){
        var fields=fixture[12*battle+j].Split(' ');
        double Val(int col)=>double.Parse(fields[col],System.Globalization.CultureInfo.InvariantCulture);
        meter.Add(Source.Other,Val(3),Val(4),Val(1),Val(2),true);
    }
    meter.Finish();
    if(meter.Total!=(battle==0?1008:1312.5) || meter.RawPlayer!=meter.Total*2 || meter.Hits!=12)
        throw new Exception("Recorded battle replay failed");
    Console.WriteLine("Recorded HP deltas: "+meter.Report());
}

var signals=new System.Collections.Generic.List<string>();
long penaltyTime=0;
var lootRelay=new Combat(signals.Add,()=>penaltyTime);
lootRelay.LootMessage("tset_debug     8735214     8735213        time 786");
for(int i=0;i<2;i++)lootRelay.LootMessage("tset_debug     8735214     8735214        time 78730");
if(signals.Count!=1)throw new Exception("overlapping loot penalties");
penaltyTime=350;lootRelay.PumpPenalties();
if(signals.Count!=2 || !signals[0].Contains("8735214"))throw new Exception("loot penalty");
Console.WriteLine("Loot signals OK");

var fracture=new FractureRule(new Random(123));
fracture.Start(0);
long priorCut=0,priorAttack=0;
int strikes=0,waves=0,counts=0,overlaps=0;
(int X,int Y)[] preview=[];
for(long t=0;t<1200000;t+=10){
    if(fracture.Step(t)){
        if(priorAttack!=0 && (t-priorAttack<4500 || t-priorAttack>7010))throw new Exception("overlap timing");
        priorAttack=t;
        if(fracture.Attack==FractureAttack.Cleave){
            long period=t-priorCut;
            if(strikes!=waves || period<9000 || period>14020)throw new Exception("cut timing");
            priorCut=t;strikes++;
            var rad=fracture.Degrees*Math.PI/180;
            if(Math.Abs(Math.Cos(rad)-fracture.X)>1e-8 || Math.Abs(Math.Sin(rad)-fracture.Y)>1e-8)
                throw new Exception("native direction");
            for(int direction=0;direction<8;direction++){
                double dx=Math.Cos(direction*Math.PI/4),dy=Math.Sin(direction*Math.PI/4);
                bool inEffect=Math.Cos(direction*Math.PI/4-rad)>=-1e-7;
                if(inEffect!=fracture.Contains(960+dx,540+dy))throw new Exception("native half-plane");
            }
            if(!fracture.Contains(960,540) || !fracture.Contains(960+fracture.X,540+fracture.Y)
                || fracture.Contains(960-fracture.X,540-fracture.Y))throw new Exception("half plane");
        }else{
            var spots=fracture.Centers.ToArray();
            if(++waves!=strikes || spots.Length is <3 or >5 || !spots.SequenceEqual(preview))throw new Exception("circle wave");
            counts|=1<<spots.Length;
            if(spots.Select(c=>(c.X/640,c.Y/540)).Distinct().Count()!=spots.Length)throw new Exception("cluster");
            foreach(var (x,y) in spots){
                if(!fracture.Contains(x,y)||!fracture.Contains(x+FractureRule.Radius,y))throw new Exception("circle boundary");
                foreach(var b in spots){
                    if(x>=b.X || (x-b.X)*(x-b.X)+(y-b.Y)*(y-b.Y)>4*FractureRule.Radius*FractureRule.Radius)continue;
                    if(!fracture.Contains((x+b.X)/2.0,(y+b.Y)/2.0))throw new Exception("overlap");
                    overlaps++;
                }
            }
            if(fracture.Contains(-500,-500))throw new Exception("outside");
        }
        if(fracture.Step(t))throw new Exception("duplicate attack");
    }
    if(fracture.Phase==CutPhase.Warning && fracture.VisibleAt<0)preview=fracture.Centers.ToArray();
    fracture.Shown(t);
}
if(strikes<85 || counts!=56 || overlaps==0)throw new Exception("missing pattern");
Console.WriteLine($"Alternation: {strikes} cleaves, {waves} waves, {overlaps} overlapping pairs OK");
fracture.Start(0);
fracture.Step(12000);
fracture.Shown(12000);
if(fracture.Step(20000))throw new Exception("unseen cut");
for(long t=20000;t<23000;t+=10){
    fracture.Shown(t);
    if(fracture.Step(t))throw new Exception("early cut");
}
if(!fracture.Step(23000))throw new Exception("3s");
if(fracture.Step(27000) || fracture.Attack!=FractureAttack.Circles)throw new Exception("expected circles");
fracture.Shown(27000);
if(fracture.Step(31000))throw new Exception("unseen circle");
for(long t=31000;t<34000;t+=10){
    fracture.Shown(t);
    if(fracture.Step(t))throw new Exception("early circle impact");
}
if(!fracture.Step(34000))throw new Exception("circle 3s");
fracture.Start(23001);
if(fracture.Centers.Length!=0 || fracture.Attack!=FractureAttack.Cleave)throw new Exception("circle reset");
if(fracture.Step(23002) || fracture.Phase!=CutPhase.Waiting)throw new Exception("phase reset");
for(int m=8;m<16;m++){
    bool linked=(m&2)!=0;
    if(FractureRule.Resolve(3,5,m)!=(linked?2L:3L,false) ||
       FractureRule.Resolve(1,5,m)!=(linked?5L:1L,linked))throw new Exception("tetra + octa");
}
signals.Clear();
penaltyTime=700;lootRelay.Penalty();
if(signals.Count!=1 || !signals[0].Contains("8735214"))throw new Exception("tetra penalty");
Console.WriteLine($"Fracture {strikes} cuts: timings, angle, hidden warning, reset, 8 combinations OK");

// Match current Chinese base-game labels; ignore other languages, unlocks and lock 5.
if(LockText.Replace("十二面体魔锁",0)!="十二面中继魔锁")throw new Exception("lock Names 0");
if(LockText.Replace("八面体魔锁",1)!="八面不死魔锁")throw new Exception("lock Names 1");
if(LockText.Replace("六面体魔锁",2)!="六面狂暴魔锁")throw new Exception("lock Names 2");
if(LockText.Replace("四面体魔锁",3)!="四面破碎魔锁")throw new Exception("lock Names 3");
if(LockText.Replace("二十面体魔锁",4)!="二十面命运魔锁")throw new Exception("lock Names 4");
if(LockText.Replace("一种神奇的魔法束缚。#这个束缚让你的手臂变得无力。#携带时，禁用主技能。",0)!="你感觉有一股来自役界的能量连接了你，#在传输某种信号")throw new Exception("lock Descriptions 0");
if(LockText.Replace("一种神奇的魔法束缚。#这个束缚让你的反应变得迟缓。#携带时，禁用辅技能。",1)!="你将不会死亡，#但会承受双倍的痛楚")throw new Exception("lock Descriptions 1");
if(LockText.Replace("一种神奇的魔法束缚。#这个束缚让你的意识变得模糊。#携带时，禁用特殊技能。",2)!="你感觉双手无力，#被迫直面狂暴的攻势")throw new Exception("lock Descriptions 2");
if(LockText.Replace("一种神奇的魔法束缚。#这个束缚让你的感官变得混乱。#携带时，禁用防御技能。",3)!="战场破碎不堪，#来自役界的斩击横扫半数战场")throw new Exception("lock Descriptions 3");
if(LockText.Replace("一种神奇的魔法束缚。#这个束缚让你的腿脚变得疲惫。#携带时，适度减缓移动速度。",4)!="你的命运由役界投掷，#但谁说会有好事发生呢")throw new Exception("lock Descriptions 4");
if(LockText.Replace("以随机路线（全区域/混沌）完成1次旅程。",0)!=null)throw new Exception("lock Descriptions 0");
if(LockText.Replace("以随机路线（全区域/混沌）完成2次旅程。",1)!=null)throw new Exception("lock Descriptions 1");
if(LockText.Replace("以随机路线（全区域/混沌）完成3次旅程。",2)!=null)throw new Exception("lock Descriptions 2");
if(LockText.Replace("以随机路线（全区域/混沌）完成4次旅程。",3)!=null)throw new Exception("lock Descriptions 3");
if(LockText.Replace("以随机路线（全区域/混沌）完成5次旅程。",4)!=null)throw new Exception("lock Descriptions 4");
Console.WriteLine("Lock names, descriptions and untouched unlocks OK");

var mix=new AccessoryLibrary();
var displayGroup=new Formation();
for(int i=0;i<80;i++){
    bool magic=i>=52 && i<=56;
    string key=magic?"tr_bind_"+(i-52):i==33?"tr_steady_flame":"tr_other"+i;
    mix.Register(new(i,key,key,false,magic?1<<(i-52):0));
    mix.Toggle(i);
}
foreach(int main in new[]{53,26,67,69,64,63,55,33,52,56}){
    int host=mix.LockIndex(main);
    displayGroup.Arrange(host,mix.Locks);
    if(mix.Selected.Count!=80 || mix.Effects!=31 || !mix.Active("tr_steady_flame"))throw new Exception("lost effects");
    if(displayGroup.Pins.Count!=(host<0?0:4) || displayGroup.Has(host))throw new Exception("native visual");
}
mix.Cast(0,1200);
if(mix.Pulse("tr_steady_flame",1300)<=0)throw new Exception("ordinary effect");
mix.Toggle(52);
displayGroup.Arrange(4,mix.Locks);
if(displayGroup.Pins.Count!=3 || displayGroup.Has(0) || mix.Effects!=30)throw new Exception("removed lock");
mix.Clear();displayGroup.Arrange(4,mix.Locks);
if(displayGroup.Pins.Count!=0 || mix.Effects!=0)throw new Exception("reset");
Console.WriteLine("Native accessories, 80 effect selections, lock-only formation, removal and reset OK");
var mouse=new GridPress();
(int,double,double)[] cells=[(52,1180,670),(53,1400,670),(54,960,790)];
if(GridPress.Hit(cells,1200,688,110,60)!=52 || GridPress.Hit(cells,960,793,110,60)!=54 ||
   GridPress.Hit(cells,285,500,110,60)!=-1 || GridPress.Repeat(52,52,true) ||
   GridPress.Repeat(53,52,false))throw new Exception("mouse hit");
var repeated=new AccessoryLibrary();
repeated.Register(new(52,"tr_bind_0","relay",false,1));
for(int i=0;i<6;i++){
    if(!mouse.Read(true,true) || mouse.Read(true,false) || mouse.Read(false,false))throw new Exception("mouse press");
    if(i==0)repeated.Toggle(52);
    if(GridPress.Repeat(52,52,i==0))repeated.Toggle(52);
    if(repeated.Has(52)!=(i%2==0))throw new Exception("repeat toggle");
}
if(GridPress.Hit([(80,1520,490)],1520,490,120,70)!=80)throw new Exception("ring cell");
Console.WriteLine("Six clicks on same cell, hold, native change, empty area and ring page OK");

FateTests.Run();
{
    foreach(int degree in new[]{0,45,90,137,180,270,333}){
        var lineSpec=Extra.Strip(320,290,155,degree);
        var origin=lineSpec.StripOrigin();
        double angle=degree*Math.PI/180;
        foreach(int xx in new[]{0,1920})foreach(int yy in new[]{0,1080}){
            double along=(xx-origin.X)*Math.Cos(angle)+(yy-origin.Y)*Math.Sin(angle);
            if(along<0 || along>origin.Length)throw new Exception("native segment");
        }
        var lineFx=new ActiveExtra(lineSpec);
        if(lineFx.TakeVisual(0,out _))throw new Exception("hidden warning");
        lineFx.Show(100);
        if(!lineFx.TakeVisual(101,out var warn) || !warn || lineFx.TakeVisual(102,out _) ||
           lineFx.TakeVisual(3150,out _))throw new Exception("visual timing");
        lineFx.Show(3200);
        if(!lineFx.TakeVisual(3200,out warn) || !warn)throw new Exception("resume warning");
        for(int t=3300;t<6200;t+=100)lineFx.Show(t);
        if(!lineFx.TakeVisual(6200,out warn) || warn || lineFx.TakeVisual(6210,out _))throw new Exception("burst");
    }
    var dropFx=new ActiveExtra(Extra.Pool(100,100,50,350,1000));
    for(int i=0;i<1000;i+=100)dropFx.Show(i);
    if(dropFx.Strike(1000,0,0) || dropFx.Strike(1010,100,100))throw new Exception("late splash");
    var sweep=new ActiveExtra(Extra.Minion(500,500,50,300));
    if(sweep.Bullet(0,1,10,400,500,6) || !sweep.Bullet(20,1,10,600,500,6) ||
        sweep.Bullet(30,1,11,400,500,6) || sweep.Bullet(300,1,11,600,500,6))throw new Exception("swept bullet");
    Console.WriteLine("Native FX: geometry, telegraphs, gap recovery, one-shot pools and swept bullet OK");
}
{
    var fishTest=new FloatingFish(new Random(15));
    if(!fishTest.Spawn(0,1,12500) || fishTest.Body.Hp!=2500 || fishTest.Spawn(1,1,12500))
        throw new Exception("fish spawn");
    var bodyFish=fishTest.Body;
    bodyFish.Show(0);
    int attacks=0,reflections=0,types=0;
    for(int t=100;t<=1200000;t+=100){
        var prev=bodyFish.Spec;
        fishTest.Swim(t);
        var pos=bodyFish.Spec;
        if(pos.X<65 || pos.X>1855 || pos.Y<65 || pos.Y>1015)throw new Exception("fish bounds");
        if(prev.X==65 || prev.X==1855 || prev.Y==65 || prev.Y==1015){
            double normal=prev.X==65?pos.X-prev.X:prev.X==1855?prev.X-pos.X:prev.Y==65?pos.Y-prev.Y:prev.Y-pos.Y;
            if(normal<3.8999 && pos.X!=65 && pos.X!=1855 && pos.Y!=65 && pos.Y!=1015)
                throw new Exception("fish reflection");
            reflections++;
        }
        bodyFish.Show(t);
        var shots=fishTest.Fire(t,960,540);
        if((t%10000==0)!=(shots.Length>0) || shots.Any(a=>!a.Valid))throw new Exception("fish clock");
        if(shots.Length>0){
            attacks++;
            types|=shots.Length==3?8:shots.Length==2?4:shots[0].Kind==ExtraKind.Pool?2:1;
        }
    }
    if(types!=15 || attacks!=120 || reflections<20)throw new Exception("fish coverage");
    if(!bodyFish.Damage(1200000,1,1,3000,true) || fishTest.Defeat(1200000)!=625 ||
        fishTest.Defeat(1200001)!=0 || fishTest.Spawn(1209999,1,12500) ||
        !fishTest.Spawn(1210000,1,12500) || fishTest.Body.Hp!=2500 || fishTest.AttackAt!=1220000)
        throw new Exception("fish KO");
    Console.WriteLine($"Floating Fish: {reflections} bounces, 120 attacks, four types, HP, KO, respawn OK");
}
{
    long hudClock=0;
    var history=new System.Collections.Generic.List<string>();
    var hud=new Combat(_=>{},()=>hudClock){OnPenalty=history.Add};
    hud.PenaltyFrom("毛球球");
    hud.PenaltyFrom("金毛球球");
    for(int i=8735511;i<=8735518;i++)hud.LootMessage($"tset_debug {i} {i} time 111");
    hud.End();
    for(int i=1;i<=8;i++){hudClock=i*350;hud.PumpPenalties();}
    if(hud.Notices.Count!=9 || hud.Notices.First().Name!="毛球球" || hud.Notices.Last().Name!="役次元沙漏")throw new Exception("HUD order");
    hudClock=3000;
    if(hud.Notices.Count!=8 || hud.Notices.First().Name!="金毛球球")throw new Exception("HUD timer");
    hudClock=3150;hud.PumpPenalties();
    if(history.Count!=10 || history.Last()!="役次元项链")throw new Exception("HUD source");
    hudClock=6150;
    if(hud.Notices.Count!=0)throw new Exception("HUD expiry");
    var fateHud=new Fate(new Random(2),_=>{},_=>{});
    fateHud.Roll(4);
    int cursed=Array.IndexOf(fateHud.Curse,8000L);
    fateHud.Roll(19);fateHud.Cast(cursed);
    if(fateHud.PenaltyFace!=4)throw new Exception("HUD curse");
    var potHud=new Potions();
    potHud.Begin(true,1000);
    foreach(int n in new[]{8735313,8735314,8735317})potHud.Mark($"tset_debug {n} {n} time 1000");
    if(potHud.Hurt(1000,6,true)!=4 || potHud.PrideCount!=2 || potHud.Tick(11000,true)!=2 || potHud.PrideCount!=1)
        throw new Exception("HUD simultaneous potions");
    Console.WriteLine("HUD FIFO, 3s, 8 loot tags, delayed curse and mixed potions OK");
}
{
    var beam=Extra.Strip(960,540,200,0);
    if(!beam.Valid || !beam.Contains(0,440) || !beam.Contains(1920,640) || beam.Contains(960,641) ||
        !Extra.Strip(600,0,90,90).Contains(645,1080) || Extra.Strip(0,0,60,45).Contains(140,200) ||
        !Extra.Strip(0,0,60,45).Contains(600,600) || Extra.Chain(1,2,-1,1000).Valid)throw new Exception("strip geometry");
    var rope=Extra.Chain(50,250,200,5000);
    if(!rope.Valid || !rope.Contains(250,250) || rope.Contains(251,250))throw new Exception("chain length");
    var timed=new Plan(rope,100,5000,5000);
    var diceExtra=new Random(7);
    if(timed.Take(99,diceExtra)!=null || timed.Take(100,diceExtra)!=rope || timed.Next!=5100)throw new Exception("fixed");
    var randPlan=new Plan(beam,0,1200,2200);
    for(int j=0;j<100;j++){
        long first=randPlan.Next;
        if(randPlan.Take(first,diceExtra)!=beam || randPlan.Next-first is <1200 or >2200)throw new Exception("random");
    }
    var strip=new ActiveExtra(beam);
    if(strip.Strike(4200,960,540))throw new Exception("unseen");
    strip.Show(0);
    for(int t=100;t<3000;t+=100){
        if(strip.Strike(t,960,540))throw new Exception("warning");
        strip.Show(t);
    }
    if(!strip.Strike(3000,960,540) || strip.Strike(3010,960,540) || !strip.Expired(3350))throw new Exception("one hit");
    var miss=new ActiveExtra(Extra.Strip(0,0,20,0,100));
    miss.Show(0);
    if(miss.Strike(100,0,200) || miss.Strike(150,0,0))throw new Exception("late strip entry");
    var pool=new ActiveExtra(Extra.Pool(500,500,100,3000,500,1000));
    var extraOut=new System.Collections.Generic.List<string>();
    long extraClock=0;
    var extraRelay=new Combat(extraOut.Add,()=>extraClock);
    for(int t=0;t<=4000;t+=50){
        extraClock=t;
        if(pool.Strike(t,t==500?700:600,500))extraRelay.Penalty();
        pool.Show(t);
    }
    if(extraOut.Count!=3 || !pool.Expired(3500))throw new Exception("pool ticks");
    if(args.Contains("--extra-sample"))Console.Write(string.Concat(extraOut));
    var mob=new ActiveExtra(Extra.Minion(500,500,50,120,1000));
    mob.Show(0);
    if(!mob.Contact("circle",600,500,50,0,0) || mob.Contact("circle",601,500,50,0,0) ||
       !mob.Contact("line",300,500,0,20,400) || mob.Contact("line",0,500,0,20,200) ||
       !mob.Contact("ray",500,750,90,10,1) || !mob.Contact("cone",300,500,0,60,300) ||
       !mob.Contact("bullet",555,500,0,0,6) || mob.Overlap(560,500,6))throw new Exception("hitbox");
    if(!mob.Damage(50,1,2,30,true) || mob.Damage(51,1,2,30,true) || mob.Damage(52,2,2,30,false))throw new Exception("dedup");
    mob.Show(1000);
    if(mob.Aim(1000,700,500)?.Kind!=ExtraKind.Strip || mob.Damage(1000,1,2,30,true) ||
       !mob.Damage(1000,2,2,20,true,true) || mob.Damage(1100,2,2,20,true,true))throw new Exception("aim");
    mob.Show(2000);
    if(mob.Aim(2000,700,500)?.Kind!=ExtraKind.Pool || mob.Hp!=70 || !mob.Damage(2000,3,1,90,true) ||
       mob.Hp!=0 || !mob.Expired(2000) || mob.Aim(3000,500,500)!=null)throw new Exception("minion death");
    Console.WriteLine("Extra attacks: strip edges, tether, pool x3, minion aim/contacts/KO, schedules OK");
}
{
    var cfg=CircleOptions.Fixed(10,20);
    var safe=new SafeCircle(cfg,new Random(4),100);
    safe.Step(10099,0,0);
    if(safe.Active)throw new Exception("early circle");
    safe.Step(10100,0,0);
    if(!safe.Active || safe.Due!=-1)throw new Exception("hidden circle");
    safe.Step(12100,0,0);
    safe.Drawn();
    if(safe.Due!=17100 || !safe.Contains(safe.X+160,safe.Y) || safe.Contains(safe.X+161,safe.Y))throw new Exception("circle edge");
    for(long t=12200;t<17100;t+=100){
        if(safe.Step(t,0,0)!=null)throw new Exception("early hit");
        safe.Drawn();
    }
    if(safe.Step(17100,safe.X,safe.Y)!=true || safe.Next!=32100 || safe.Step(17100,0,0)!=null)
        throw new Exception("safe or duplicate");
    safe.Step(32100,0,0);safe.Drawn();
    if(safe.Step(37100,0,0)!=null || safe.Due!=-1)throw new Exception("invisible miss");
    safe.Drawn();
    if(safe.Step(37200,double.NaN,0)!=null || safe.Due!=-1)throw new Exception("invalid player");
    safe.Drawn();
    var outputCircle=new System.Collections.Generic.List<string>();
    var relayCircle=new Combat(outputCircle.Add,()=>123456);
    for(long t=37300;t<=42500;t+=100){
        if(safe.Step(t,0,0)==false)relayCircle.Penalty();
        safe.Drawn();
    }
    if(outputCircle.Count!=1 || safe.Result!=false || safe.Next!=57200)throw new Exception("circle miss");
    if(args.Contains("--circle-sample"))Console.Write(string.Concat(outputCircle));
    var randomCircle=new SafeCircle(CircleOptions.Randomized(6,11),new Random(12),0);
    long last=0;
    int seenIntervals=0;
    for(int j=0;j<100;j++){
        long startRing=randomCircle.Next;
        long gap=startRing-last;
        if(gap<6000 || gap>11000)throw new Exception("random interval");
        seenIntervals|=1<<(int)(gap/1000);
        last=startRing;
        randomCircle.Step(startRing,0,0);randomCircle.Drawn();
        if(randomCircle.X<340 || randomCircle.X>1580 || randomCircle.Y<260 || randomCircle.Y>820)throw new Exception("off screen");
        for(long t=startRing+250;t<startRing+5000;t+=250){
            randomCircle.Step(t,randomCircle.X,randomCircle.Y);randomCircle.Drawn();
        }
        if(randomCircle.Step(startRing+5000,0,0)!=false)throw new Exception("outside last frame");
    }
    if(seenIntervals!=4032)throw new Exception("interval spread");
    var single=new SafeCircle(CircleOptions.Once(0,1),new Random(),0);
    single.Step(0,0,0);single.Drawn();
    for(int t=200;t<1000;t+=200){single.Step(t,0,0);single.Drawn();}
    if(single.Step(1000,0,0)!=false)throw new Exception("one shot");
    single.Step(999999,0,0);
    if(single.Active || single.Result!=null)throw new Exception("one shot repeated");
    try{CircleOptions.Randomized(5,10);throw new Exception("invalid accepted");}
    catch(ArgumentOutOfRangeException){}
    Console.WriteLine("Circles: fixed, 100 random, timing, visibility, edge, late entry/exit, single penalty, one-shot OK");
}

{
    var book=new Growth();
    if(Growth.Code("tset_debug 8735442 8735442 time 50")!=42)throw new Exception("reward trace");
    if(Growth.Item("it_yokonex_cauldron")!=1 || Growth.Item("it_yokonex_bank")!=2 ||
       Growth.Item("it_yokonex_banner")!=3 || Growth.Item("it_yokonex_journal")!=4 ||
       Growth.Item("it_yokonex_watch")!=0)throw new Exception("growth icon keys");
    for(int id=1;id<=4;id++){
        foreach(int prefix in new[]{0,10,20,30}){
            var code=prefix+id;
            string tag=(8735400+code).ToString();
            if(Growth.Code($"tset_debug     {tag}     {tag}        time 90")!=code)throw new Exception("marker");
        }
        book.Equip(id,93);
    }
    if(Growth.Code("tset_debug 8735411 8735421 time 4")!=0 || book.Counter(2,0)!=20)throw new Exception("marker guard");
    if(book.Balance(80)!=0 || book.Counter(2,0)!=7 || book.Balance(70)!=1 || book.Balance(70)!=0 ||
       book.Counter(2,0)!=17 || book.Balance(120)!=0 || book.Balance(79)!=2 || book.Counter(2,0)!=16)throw new Exception("bank spend");
    for(int i=1;i<=6;i++)if(book.Buy()!=i/3)throw new Exception("potion checkout");
    var scale=new Potions();
    for(int win=1;win<=7;win++){
        book.Begin();
        if(book.Bonus!=0)throw new Exception("not equipped");
        for(int id=1;id<=4;id++)book.Equip(id,80);
        if(book.Counter(2,0)!=16 || book.Counter(1,0)!=6 || book.Counter(3,0)!=win-1 ||
           book.Counter(4,30)!=30 || book.Finish(1,80,30)!=0 || book.Finish(2,80,30)!=2 ||
           book.Finish(3,80,30)!=win/3 || book.Finish(4,80,30)!=2 || book.Bonus!=8*(6+win))
            throw new Exception("recurring reward");
        for(int id=1;id<=4;id++)if(book.Finish(id,80,30)!=0)throw new Exception("duplicate payout");
        if(Math.Abs(scale.Scale(100,true,false,false,book.Bonus)-(100+book.Bonus))>.001 ||
           scale.Scale(100,false,false,false,book.Bonus)!=100)throw new Exception("growth damage");
    }
    book.Reset();book.Buy();
    if(book.Bonus!=0 || book.Potions!=0 || book.Wins!=0 || book.Spent!=0)throw new Exception("new run");
    for(int id=1;id<=4;id++)book.Equip(id,39);
    if(book.Finish(2,39,14)!=0 || book.Finish(4,39,14)!=0)throw new Exception("below threshold");
    book.Begin();
    for(int id=1;id<=4;id++)book.Equip(id,40);
    long nowGrowth=10000;
    var batch=new System.Collections.Generic.List<string>();
    var queue=new Combat(batch.Add,()=>nowGrowth);
    queue.Penalty(book.Finish(2,40,15));
    queue.Penalty(book.Finish(4,40,15));
    queue.Penalty(book.Balance(0));
    for(int i=0;i<5;i++){nowGrowth+=350;queue.PumpPenalties();}
    if(batch.Count!=4)throw new Exception("growth queue");
    if(args.Contains("--growth-sample"))Console.Write(string.Concat(batch));
    Console.WriteLine("Growth: run reset, recurring thresholds, spending carry, 4 counters, damage, queue OK");
}

if(!Floof.NormalBoss(1,0,0,false) || !Floof.NormalBoss(1,1,0,false) ||
   Floof.NormalBoss(1,0,4,false) || Floof.NormalBoss(1,0,0,true) ||
   Floof.NormalBoss(0,0,0,false) || Floof.NormalBoss(1,-1,0,false) || Floof.NormalBoss(1,0,-1,false))
    throw new Exception("boss filter");
for(int mask=0;mask<16;mask++){
    var items=new AccessoryLibrary();
    string[] keys=[Floof.Key,Floof.Gold,Floof.Rainbow,Floof.Moon];
    int expectedBalls=0;
    for(int j=0;j<4;j++){
        items.Register(new(j,keys[j],keys[j],false,0));
        if((mask&(1<<j))!=0){items.Toggle(j);expectedBalls++;}
    }
    var set=Floof.Selected(items);
    var f=new Floof();
    if(set!=(Balls)mask || f.Hit(set,0,3,3,true)!=0 || f.Hit(set,0,3,2,false)!=0 ||
       f.Tick(50000)!=0 || f.Proc(0,0))throw new Exception("pre-arm");
    var hit=f.Hit(set,51000,3,2,true);
    if(hit!=set || Floof.Count(hit)!=expectedBalls || f.Hit(set,52000,3,2,false)!=0 ||
       f.Hit(set,53000,3,2,true)!=(set&Balls.Rainbow))throw new Exception("stack");
    if(Floof.Settle(hit,3,2,4,true)!=((mask&1)!=0?(4L,true):(1L,false)) ||
       Floof.Settle(hit,3,2,4,false)!=((mask&1)!=0?(0L,false):(2L,false)))throw new Exception("lethal");
    if(f.Proc(1,0)||f.Proc(0,1))throw new Exception("other player");
    for(int j=1;j<=21;j++)if(f.Proc(0,0)!=((mask&2)!=0 && j%10==0))throw new Exception("gold");
    int moon=mask>>3;
    if(f.Tick(70999)!=0 || f.Tick(71000)!=moon || f.Tick(91000)!=moon || f.Tick(131000)!=2*moon)
        throw new Exception("moon");
    f.Reset();
    if(f.Tick(200000)!=0 || f.GoldActive || f.Hit(set,200000,1,0,true)!=set)throw new Exception("reset");
}
Console.WriteLine("Floof: 16 loadouts, normal boss, guard, revival, gold, rainbow, moon, reset OK");
signals.Clear();
long relayClock=1000;
var paced=new Combat(signals.Add,()=>relayClock);
var sampleBalls=new Floof();
var sampleSet=Balls.White|Balls.Gold|Balls.Rainbow|Balls.Moon;
paced.Penalty(Floof.Count(sampleBalls.Hit(sampleSet,1000,3,2,true)));
paced.Penalty(Floof.Count(sampleBalls.Hit(sampleSet,2000,3,2,true)));
for(int j=0;j<10;j++)if(sampleBalls.Proc(0,0))paced.Penalty(1);
paced.Penalty(sampleBalls.Tick(21000));
for(int j=0;j<8;j++){relayClock+=350;paced.PumpPenalties();}
if(signals.Count!=7)throw new Exception("floof queue");
if(args.Contains("--floof-sample"))Console.Write(string.Concat(signals));
signals.Clear();
relayClock=1000;
paced=new Combat(signals.Add,()=>relayClock);
var die=new Fate(new Random(3),_=>{},paced.Penalty);
paced.Penalty(Floof.Count(Balls.White|Balls.Gold|Balls.Moon));
paced.End();
die.Roll(3);
die.Roll(18);
if(signals.Count!=1)throw new Exception("first penalty must be immediate");
foreach(long due in new long[]{1350,1700,3000,3350,3700}){
    int prior=signals.Count;
    relayClock=due==3000?2049:due-1;
    paced.PumpPenalties();
    if(signals.Count!=prior)throw new Exception("early penalty");
    relayClock=due;
    paced.PumpPenalties();paced.PumpPenalties();
    if(signals.Count!=prior+1 || !signals.Last().Contains("8735214     8735214        time "+relayClock))
        throw new Exception("penalty pacing");
}
relayClock+=1000;paced.PumpPenalties();
if(signals.Count!=6 || die.Penalties!=3)throw new Exception("penalty count");
if(args.Contains("--relay-sample"))Console.Write(string.Concat(signals));
int randomSent=0;
var echo=new Fate(new Random(100),_=>{},n=>randomSent+=n);
for(int i=0;i<100;i++){
    echo.Roll(5);
    int prior=randomSent;
    echo.Cast(0);
    if(randomSent-prior!=(echo.Message=="惩罚"?1:0))throw new Exception("echo dispatch");
}
if(randomSent==0)throw new Exception("echo coverage");
Console.WriteLine("Floof + D20: 6 spaced penalties, lethal end, delayed frame and random casts OK.");

if(!MoneyPouch.Counts(0,1,0,30,20,true) ||
    MoneyPouch.Counts(1,0,0,30,20,true) ||
    !MoneyPouch.Counts(2,0,0,30,0,false) ||
    !MoneyPouch.Counts(6,0,1,50,20,true) ||
    MoneyPouch.Counts(6,0,1,5,5,false) ||
    MoneyPouch.Counts(2,0,0,5,10,false) ||
    MoneyPouch.Counts(-1,0,0,5,0,true))
    throw new Exception("Money Pouch settlement");
var pouchLibrary=new AccessoryLibrary();
pouchLibrary.Register(new(41,MoneyPouch.Key,"钱袋",false,0));
pouchLibrary.Toggle(41);
if(!pouchLibrary.Active(MoneyPouch.Key) || pouchLibrary.Locks.Count!=0)throw new Exception("pouch standalone");
pouchLibrary.Toggle(41);
if(pouchLibrary.Active(MoneyPouch.Key))throw new Exception("pouch removed");
Console.WriteLine("Money Pouch: heal, loot, skill upgrades count; level up, failed purchases and removal OK.");
signals.Clear();
relayClock=10000;
var shopper=new Combat(signals.Add,()=>relayClock);
foreach(var sale in new[]{(0,1,0),(1,0,0),(2,0,0),(6,0,1),(7,0,1)}){
    if(MoneyPouch.Counts(sale.Item1,sale.Item2,sale.Item3,60,40,true))shopper.Penalty();
}
for(int j=0;j<5;j++){relayClock+=350;shopper.PumpPenalties();}
if(signals.Count!=4)throw new Exception("Pouch queue");
if(args.Contains("--shop-sample"))Console.Write(string.Concat(signals));

var pot=new Potions();
string greedTag="tset_debug     8735311     8735311        time 900";
string wrathTag="tset_debug     8735312     8735312        time 900";
if(pot.Mark(greedTag) || pot.Mark(wrathTag))throw new Exception("out of fight");
pot.Begin(true);
if(pot.Mark("tset_debug 8735311 8735312 time 1") || !pot.Mark(greedTag) || !pot.Mark(greedTag) ||
   !pot.Mark(wrathTag) || pot.Scale(100,true)!=130 || pot.Scale(100,false)!=100 ||
   pot.Scale(HexaRule.Outgoing(100,4,true),true)!=65)throw new Exception("potion tags and multipliers");
if(pot.Damage(0,1000,1000,680)!=0 || pot.Damage(1,500,500,495)!=0 ||
   pot.Damage(0,1000,680,660)!=1 || pot.Damage(0,1000,660,660)!=0 ||
   pot.Damage(0,1000,660,700)!=0 || pot.Damage(0,1000,700,380)!=1 ||
   pot.Damage(0,1000,380,-2000)!=1 || pot.Damage(1,500,495,0)!=3 ||
   pot.Damage(1,0,30,0)!=0)throw new Exception("wrath thresholds");
if(pot.End()!=(8,2) || pot.End()!=(0,0) || pot.Scale(100,true)!=100)throw new Exception("duplicate end");
pot.Begin(true);
pot.Mark(greedTag);pot.Mark(wrathTag);
signals.Clear();relayClock=20000;
var potionRelay=new Combat(signals.Add,()=>relayClock);
potionRelay.Penalty(pot.Damage(0,1000,1000,0));
var reward=pot.End();
if(reward!=(8,2))throw new Exception("second battle");
potionRelay.Penalty(reward.Penalties);
for(int i=0;i<6;i++){relayClock+=350;potionRelay.PumpPenalties();}
if(signals.Count!=5)throw new Exception("potion relay");
if(args.Contains("--potion-sample"))Console.Write(string.Concat(signals));
pot.Begin(true);
if(pot.Damage(0,1000,1000,0)!=0 || pot.End()!=(0,0))throw new Exception("region expiry");
pot.Begin(false);
if(pot.Mark(greedTag) || pot.Mark(wrathTag))throw new Exception("solo only");
Console.WriteLine("Potion markers, +8, x1.30, 33/66/99%, multi-boss, overkill, expiry and 5 relay events OK.");

signals.Clear();
relayClock=30000;
var stopRelay=new Combat(signals.Add,()=>relayClock);
var stopDie=new Fate(new Random(7),_=>{},stopRelay.Penalty);
stopDie.Start(0);stopDie.Roll(16);
for(int frame=0;frame<=510;frame++){
    int ms=frame*1000/60;
    relayClock=30000+ms;
    stopDie.Tick(ms,false);
    stopRelay.PumpPenalties();
}
if(signals.Count!=8)throw new Exception("D20 stationary relay");
if(args.Contains("--stop-sample"))Console.Write(string.Concat(signals));

string PotionTag(int id)=>$"tset_debug     {id}     {id}        time 98000";
void EquipPotions(params int[] indices){
    pot.Begin(true,1000);
    foreach(int index in indices)if(!pot.Mark(PotionTag(8735310+index)))throw new Exception("missing potion marker");
}
void PotionCheck(bool ok,string label){if(!ok)throw new Exception("Potion "+label);}
pot.ClearArea();
EquipPotions(3,4);
PotionCheck(pot.Scale(100,true)==180 && pot.Scale(100,false)==100,"pride");
PotionCheck(pot.Hurt(1000,3,false)==1 && pot.Scale(100,true)==180,"plugin revive only heals");
PotionCheck(pot.Heal(2)==0 && pot.Hurt(1400,5,true)==4 && pot.Heal(2)==1,"revival max 5 plus 2, carry 1");
PotionCheck(pot.Hurt(1500,0,true)==0 && pot.Scale(100,true)==100,"first hit only");
PotionCheck(pot.Tick(11399,false)==0 && pot.Tick(11400,false)==1 && pot.Tick(21400,false)==1,"pride clock");
pot.End();EquipPotions(4);
PotionCheck(pot.Scale(100,true)==180 && pot.Tick(31000,false)==0,"pride resets after fight");
EquipPotions(5,6);
PotionCheck(pot.Scale(100,true)==160 && pot.Scale(100,true,true)==100,"sloth");
for(int i=0;i<9;i++)PotionCheck(pot.CountProc(PotionTag(8735325))==0,"luck early");
for(int i=0;i<19;i++)PotionCheck(pot.CountProc(PotionTag(8735326))==0,"step early");
pot.End();EquipPotions(5,6);
PotionCheck(pot.CountProc(PotionTag(8735325))==1 && pot.CountProc(PotionTag(8735326))==1,"area carry");
pot.ClearArea();
EquipPotions(3,5,6);
pot.Heal(2);
for(int i=0;i<9;i++)pot.CountProc(PotionTag(8735325));
for(int i=0;i<19;i++)pot.CountProc(PotionTag(8735326));
pot.ClearArea();EquipPotions(3,5,6);
PotionCheck(pot.Heal(1)==0 && pot.CountProc(PotionTag(8735325))==0 && pot.CountProc(PotionTag(8735326))==0,"expiry");
EquipPotions(7);
PotionCheck(!Potions.AboveHalf(50,100) && Potions.AboveHalf(50.01,100) && !Potions.AboveHalf(3,0),"half boundary");
PotionCheck(pot.Scale(100,true,false,true)==160 && pot.Scale(100,true)==100,"envy");
PotionCheck(pot.Tick(6000,true)==0 && pot.Tick(26000,false)==0 && pot.Tick(31000,true)==1,"envy time");
pot.ClearArea();EquipPotions(2,3,4,5,6,7);
PotionCheck(pot.Scale(100,true,false,true)==330 && pot.Scale(100,true,true,false)==210,"combined damage");
signals.Clear();relayClock=40000;
var sinsRelay=new Combat(signals.Add,()=>relayClock);
void EmitPotion(int count){if(count>0)sinsRelay.Penalty(count);}
EmitPotion(pot.Hurt(1000,6,true));
EmitPotion(pot.Tick(11000,true));
for(int i=0;i<10;i++)EmitPotion(pot.CountProc(PotionTag(8735325)));
for(int i=0;i<20;i++)EmitPotion(pot.CountProc(PotionTag(8735326)));
for(int i=0;i<10;i++){relayClock+=350;sinsRelay.PumpPenalties();}
PotionCheck(signals.Count==8,"queued penalties");
if(args.Contains("--sins-sample"))Console.Write(string.Concat(signals));
Console.WriteLine("Five potions: HP carry, revives, timers, probability procs, steps, damage, expiry and queue OK.");

var statusLib=new AccessoryLibrary();
statusLib.Register(new(1,StatusAccessories.Holy,"圣符",false,0));
statusLib.Register(new(2,StatusAccessories.Brush,"画刷",false,0));
var statusCount=statusLib.Status;
int BuffGain()=>statusCount.Count(statusLib,1,0,0,0,0);
int ApplyDebuff(int target=0)=>statusCount.Count(statusLib,0,0,0,1,target);
void StatusCheck(bool ok){if(!ok)throw new Exception("Status accessory count");}
StatusCheck(BuffGain()==0 && ApplyDebuff()==0);
statusLib.Toggle(1);
StatusCheck(ApplyDebuff()==0 && BuffGain()==1);
statusLib.Toggle(2);
StatusCheck(statusLib.Effects==0 && statusLib.Locks.Count==0);
StatusCheck(statusCount.Count(statusLib,1,1,0,1,0)==0 &&
            statusCount.Count(statusLib,0,1,0,0,0)==0 &&
            statusCount.Count(statusLib,0,0,1,1,0)==0 &&
            statusCount.Count(statusLib,-1,0,0,1,0)==0 &&
            statusCount.Count(statusLib,1,0,0,0,1)==0);
for(int i=1;i<=4;i++)StatusCheck(ApplyDebuff(i%2)==i);
statusLib.Toggle(1);statusLib.Toggle(1);
StatusCheck(BuffGain()==1 && ApplyDebuff()==5 && ApplyDebuff()==1);
statusCount.Reset();
signals.Clear();relayClock=50000;
var statusRelay=new Combat(signals.Add,()=>relayClock);
for(int i=1;i<=10;i++){
    int holyCount=BuffGain(),brushCount=ApplyDebuff(i%2);
    StatusCheck(holyCount==(i-1)%5+1 && brushCount==holyCount);
    if(holyCount==5)statusRelay.Penalty();
    if(brushCount==5)statusRelay.Penalty();
    if(i==4)statusRelay.End();
}
for(int i=0;i<5;i++){relayClock+=350;statusRelay.PumpPenalties();}
StatusCheck(signals.Count==4);
if(args.Contains("--status-sample"))Console.Write(string.Concat(signals));
StatusCheck(BuffGain()==1 && ApplyDebuff()==1);
statusLib.Clear();statusLib.Toggle(1);statusLib.Toggle(2);
StatusCheck(BuffGain()==1 && ApplyDebuff()==1);
Console.WriteLine("Holy Symbol + Paintbrush: ownership, target, toggles, resets, 10 + 10 procs and four penalties OK.");

{
    var demo=new Showcase();
    var clockDemo=new Showcase();
    if(clockDemo.BattleTick(100,-1,4) || clockDemo.BattleTick(100,4999,4) ||
       !clockDemo.BattleTick(100,5000,4))throw new Exception("training clock");
    clockDemo.Advance();
    if(clockDemo.BattleTick(5100,5000,4) || clockDemo.BattleTick(8100,8000,4))
        throw new Exception("double tick");
    clockDemo.Pause();
    if(clockDemo.BattleTick(91000,-1,4) || !clockDemo.BattleTick(93000,-1,4))
        throw new Exception("resume after training");
    var deck=DemoPattern.All;
    void VerifyDemo(bool ok){if(!ok)throw new Exception("Showcase index "+demo.Index);}
    VerifyDemo(deck.Length==134 && deck.Select(e=>e.Script).Distinct().Count()==deck.Length);
    foreach(var e in deck){
        VerifyDemo(e.Script.StartsWith("bp_") && e.Title.Length>0 && e.Args.Length>0);
        var kv=e.Args.ToDictionary(a=>a.Key,a=>a.Value);
        VerifyDemo(kv.Values.All(double.IsFinite));
        if(kv.TryGetValue("eraseDelay",out double end))VerifyDemo(end>kv["spawnDelay"] && end<=5000);
        if(kv.TryGetValue("trgBinary",out double mask))VerifyDemo(mask==1);
    }
    VerifyDemo(!demo.Tick(800,deck.Length) && !demo.Tick(2800,deck.Length));
    demo.Pause();
    VerifyDemo(!demo.Tick(50000,deck.Length) && !demo.Tick(52999,deck.Length));
    for(int i=0;i<deck.Length;i++){
        long t=53000+5000*i;
        VerifyDemo(demo.Index==i && demo.Tick(t,deck.Length));
        demo.Advance();
        VerifyDemo(!demo.Tick(t,deck.Length) && !demo.Tick(t+4999,deck.Length));
    }
    VerifyDemo(!demo.Tick(2000000,deck.Length));
    demo.Reset();
    VerifyDemo(demo.Index==0 && !demo.Tick(0,deck.Length) && demo.Tick(20000,deck.Length));
    demo.Advance();
    VerifyDemo(!demo.Tick(20001,deck.Length));
    VerifyDemo(Floof.Settle(Balls.None,5,4,8,false,true)==(4L,false));
    VerifyDemo(Floof.Settle(Balls.None,5,4,8,true,true)==(3L,false));
    VerifyDemo(Floof.Settle(Balls.White,5,4,8,false,true)==(8L,true));
    for(int i=0;i<100;i++)VerifyDemo(Floof.Settle(Balls.None,1,0,8,false,true)==(8L,true));
    Console.WriteLine($"Showcase: {deck.Length} patterns, pause, carry, stop, reset, native damage, revives OK");
}
