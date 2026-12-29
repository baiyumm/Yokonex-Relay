"""以撒插件 1.2.0 日志解析，无网关发送逻辑。"""
import ctypes,uuid
from pathlib import Path
MARKERS = {
    b"DAMAGED": "isaac_rep_plus.player_damaged",
    b"DIED": "isaac_rep_plus.player_died",
    b"COST": "isaac_rep_plus.resource_damage",
    b"ROOM": "isaac_rep_plus.room_entered",
    b"LEVEL": "isaac_rep_plus.floor_entered",
    b"DROP": "isaac_rep_plus.pickup_collected",
    b"ITEM": "isaac_rep_plus.collectible_gained",
    b"ACTIVE": "isaac_rep_plus.active_used",
    b"POCKET": "isaac_rep_plus.pocket_active_used",
    b"CONSUMABLE": "isaac_rep_plus.consumable_used",
    b"BOMB": "isaac_rep_plus.bomb_exploded",
    b"GHOST": "isaac_rep_plus.jacob_ghost",
    b"STOMP": "isaac_rep_plus.mom_stomp",
    b"TRADE": "isaac_rep_plus.trade_completed",
}
PREFIX = b"[INFO] - Lua Debug: [YokonexIsaac:v1] "


def default_log():
    # 读取 Windows 实际“文档”路径，兼容重定向到其他磁盘的目录。
    buf = ctypes.create_unicode_buffer(260)
    ok = ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0
    docs = Path(buf.value) if ok else Path.home() / "Documents"
    return docs / "My Games" / "Binding of Isaac Repentance+" / "log.txt"


class Tail:
    def __init__(self):
        self.ghost = False
        self.position = None
        self.anchor = b""
        self.partial = b""
        self.session = str(uuid.uuid4())

    def poll(self, path):
        # 首次启动跳过旧日志。游戏重启后即使文件已重新增长，也检查上次读取位置的内容。
        try:
            with path.open("rb") as stream:
                size = stream.seek(0, 2)
                if self.position is None:
                    self.position = size
                    if size:
                        stream.seek(size - 1)
                        self.partial = b"" if stream.read(1) == b"\n" else b"?"
                stream.seek(self.position - len(self.anchor))
                if size < self.position or stream.read(len(self.anchor)) != self.anchor:
                    self.position = 0
                    self.ghost = False
                    self.partial = b""
                    self.session = str(uuid.uuid4())
                stream.seek(self.position)
                chunk = stream.read(262144)
                end = stream.tell()
                stream.seek(max(0, end - 96))
                anchor = stream.read(min(end, 96))
                self.position, self.anchor = end, anchor
        except OSError:
            if self.position is None:
                self.position = 0
            return []

        # 按完整行严格匹配，忽略乱码、其他 Mod 输出和未写完的记录。
        lines = (self.partial + chunk).split(b"\n")
        tail = lines.pop()
        self.partial = tail if len(tail) <= 128 else b"?"
        return self.decode(lines)

    def decode(self, lines):
        events = []
        for line in lines:
            if not line.startswith(PREFIX):
                continue
            marker = line[len(PREFIX):].removesuffix(b"\r")
            if marker in (b"START", b"LEVEL", b"ENDGHOST", b"DIED"):
                self.ghost = False
            elif marker == b"GHOST":
                self.ghost = True
            if marker == b"START":
                self.session = str(uuid.uuid4())
            elif marker in MARKERS:
                events.append((MARKERS[marker], self.session))
        return events



EVENTS={'isaac_rep_plus.player_damaged': '惩罚性伤害', 'isaac_rep_plus.player_died': '玩家死亡', 'isaac_rep_plus.resource_damage': '运营性伤害', 'isaac_rep_plus.room_entered': '进入房间', 'isaac_rep_plus.floor_entered': '进入新层', 'isaac_rep_plus.pickup_collected': '拾取掉落物', 'isaac_rep_plus.collectible_gained': '拾取道具', 'isaac_rep_plus.active_used': '使用主动道具', 'isaac_rep_plus.pocket_active_used': '使用副手主动道具', 'isaac_rep_plus.consumable_used': '使用副手消耗品', 'isaac_rep_plus.bomb_exploded': '炸弹爆炸', 'isaac_rep_plus.trade_completed': '完成交易', 'isaac_rep_plus.jacob_ghost': '里雅各幽灵（每3秒）', 'isaac_rep_plus.mom_stomp': '妈腿踩下'}
