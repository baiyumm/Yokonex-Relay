using System;
using System.Collections.Generic;
using System.Numerics;

namespace Yokonex.Dodeca;
internal sealed class Formation {
    private readonly List<int> pins=new();
    public IReadOnlyList<int> Pins=>pins;
    public bool Has(int id)=>pins.Contains(id);
    public void Arrange(int main,IReadOnlyList<int> selectedLocks){
        if(main is <0 or >4){Clear();return;}
        pins.Clear();
        foreach(int k in selectedLocks)
            if(k!=main && k is >=0 and <5)pins.Add(k);
    }
    public void Clear(){pins.Clear();last=-1;}
    private long last=-1;
    private Vector2 origin;
    private readonly Vector2[] positions=new Vector2[5];
    private readonly Vector2[] speeds=new Vector2[5];
    public Vector2 Position(int index)=>positions[index];
    public void Move(Vector2 anchor,long now,int main,float spacing,int away=-1){
        long elapsed=now-last;
        bool reset=last<0 || elapsed>220 || Vector2.DistanceSquared(origin,anchor)>160*160;
        origin=anchor;last=now;
        float dt=Math.Clamp(elapsed,0,65)/1000f;
        int rank=0;
        foreach(int id in pins){
            if(id==main)continue;
            int side=rank%2==0?-1:1;
            float wave=(float)(now%600000)*0.003f+id*1.6f;
            Vector2 offset=new(away*(rank/2+1)*spacing, side*spacing*0.57f+MathF.Sin(wave)*2.4f);
            var target=anchor+offset;
            if(reset || !alive[id]){
                positions[id]=target;speeds[id]=Vector2.Zero;alive[id]=true;
            }else{
                // Exact critically damped spring with a slightly longer delay on the outside.
                float w=24-rank*2;
                float decay=MathF.Exp(-w*dt);
                var delta=positions[id]-target;
                var v=speeds[id]+w*delta;
                positions[id]=target+(delta+dt*v)*decay;
                speeds[id]=(speeds[id]-w*dt*v)*decay;
                var lag=positions[id]-target;
                if(lag.LengthSquared()>spacing*spacing*.36f)positions[id]=target+Vector2.Normalize(lag)*spacing*.6f;
            }
            rank++;
        }
        for(int i=0;i<5;i++)if(!Has(i)||i==main)alive[i]=false;
    }
    private readonly bool[] alive=new bool[5];
}
