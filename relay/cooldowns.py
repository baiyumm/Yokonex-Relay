"""In-memory scheduler. A multi-group event occupies one position in each FIFO."""
import re
from collections import Counter

def rule(seconds, names):
    text = str(seconds).strip() or "0"
    if not re.fullmatch(r"[0-9]{1,5}(?:[.][0-9]{1,3})?", text) or float(text)>86400:
        raise ValueError("请填写 0 至 86400 秒，最多三位小数。")
    groups = list(dict.fromkeys(re.split(r"[,，、\s]+", names.strip(" ,，、")))) if names.strip() else []
    if any(not re.fullmatch(r"[\w.-]{1,24}", g) for g in groups):
        raise ValueError("组名可用中文、字母、数字、下划线、点和短横线，最长 24 字。")
    return [float(text), groups]

class Cooldowns:
    def __init__(self, rules):
        self.rules = rules
        self.pending = []
        self.until = {}

    def groups(self, key):
        seconds, names = self.rules.get(key, (0, []))
        return names or ([":"+key] if seconds else [])

    def ready(self, key, now):
        return all(self.until.get(g, 0)<=now for g in self.groups(key))

    def next_index(self, now):
        blocked = set()
        for i, key in enumerate(self.pending):
            groups = self.groups(key)
            if blocked.isdisjoint(groups) and self.ready(key, now):
                return i
            # A+B waiting on A must also keep its place in B.
            blocked.update(groups)
        return None

    def sent(self, key, now):
        seconds = self.rules.get(key, (0, []))[0]
        for g in self.groups(key):
            self.until[g] = now + seconds

    def status(self, now, labels):
        counts = Counter(g for key in self.pending for g in self.groups(key))
        for g in sorted(self.until.keys() | counts.keys()):
            left = max(0, self.until.get(g, 0)-now)
            if left or counts[g]:
                name = labels[g[1:]] if g.startswith(":") else g
                yield f"{name}   {left:.1f} 秒   等待 {counts[g]}"
