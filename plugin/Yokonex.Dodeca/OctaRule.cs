using System;
namespace Yokonex.Dodeca;
internal static class OctaRule {
    public static (long Hp,bool Revived) Resolve(long before,long after,long max){
        if(before<=0 || after>=before || max<before)return (after,false);
        // Apply the additional loss after the game has handled shields and invulnerability.
        long remaining=after-(before-after);
        return remaining<=0?(max,true):(remaining,false);
    }
}
