#nullable enable
namespace Yokonex.Dodeca;

internal static class LockText {
    internal static readonly string[] Names=["十二面中继魔锁","八面不死魔锁","六面狂暴魔锁","四面破碎魔锁","二十面命运魔锁"];
    private static readonly string[] Faces=["十二","八","六","四","二十"];
    private static readonly string[] Skills=["主","辅","特殊","防御"];
    private static readonly string[] Descriptions=[
        "你感觉有一股来自役界的能量连接了你，#在传输某种信号",
        "你将不会死亡，#但会承受双倍的痛楚",
        "你感觉双手无力，#被迫直面狂暴的攻势",
        "战场破碎不堪，#来自役界的斩击横扫半数战场",
        "你的命运由役界投掷，#但谁说会有好事发生呢"
    ];

    // Match only the base Chinese labels and effect text, never unlock requirements.
    internal static string? Replace(string value,int id){
        if((uint)id>=5)return null;
        if(value==Faces[id]+"面体魔锁")return Names[id];
        if(id==4)return value=="一种神奇的魔法束缚。#这个束缚让你的腿脚变得疲惫。#携带时，适度减缓移动速度。"?Descriptions[4]:null;
        if(value.StartsWith("一种神奇的魔法束缚。",System.StringComparison.Ordinal) &&
           value.EndsWith("禁用"+Skills[id]+"技能。",System.StringComparison.Ordinal))
            return Descriptions[id];
        return null;
    }
}