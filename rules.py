"""Kurallar, kişiye eşleme ve zaman süzgeci. Harici bağımlılık yok."""
from dataclasses import dataclass

MESSAGES = {
    "kask": "Lütfen kaskınızı takın.",
    "gozluk": "Lütfen koruyucu gözlüğünüzü takın.",
    "eldiven": "Lütfen eldivenlerinizi takın.",
    "onluk": "Lütfen iş önlüğünüzü kontrol edin.",
    "kablo": "Dikkat. Kablo bölgesinde şüpheli hasar görüldü.",
}
NEGATIVE = {"nohardhat": "kask", "nogoggles": "gozluk", "nogloves": "eldiven"}
POSITIVE = {"hardhat": "kask", "goggles": "gozluk", "gloves": "eldiven",
            "labcoat": "onluk", "apron": "onluk"}

def normalize(name):
    return "".join(ch for ch in name.lower() if ch.isalnum())

def inside(point, box):
    x, y = point
    a, b, c, d = box
    return a <= x <= c and b <= y <= d

def center(box):
    a, b, c, d = box
    return (a+c)/2, (b+d)/2

@dataclass
class Detection:
    label: str
    box: tuple
    track: int | None = None

def evaluate(detections, torso_points, zone, apron_active=True):
    people = [d for d in detections if d.label == "person" and d.track is not None]
    evidence = {p.track: set() for p in people}
    def owner(point):
        ids = [p.track for p in people if inside(point, p.box)]
        return ids[0] if len(ids) == 1 else None
    for d in detections:
        who = owner(center(d.box))
        if who is not None:
            evidence[who].add(d.label)
    visible = set()
    for points in torso_points:
        ids = {owner(point) for point in points}
        if len(ids) == 1:
            visible.update(ids)
    violations = set()
    for p in people:
        a,b,c,d = p.box
        if not inside(((a+c)/2,d), zone):
            continue
        labels = evidence[p.track]
        for label, rule in NEGATIVE.items():
            if label in labels:
                violations.add((p.track, rule))
        if apron_active and p.track in visible and not labels.intersection({"labcoat","apron"}):
            # Any ambiguous coat near this torso also suppresses the missing-coat warning.
            if not any(x.label in {"labcoat","apron"} and inside(center(x.box),p.box)
                       for x in detections):
                violations.add((p.track, "onluk"))
    return violations

class AlarmGate:
    def __init__(self, hold=3.0, max_gap=2.0, cooldown=20.0):
        self.hold, self.max_gap, self.cooldown = hold, max_gap, cooldown
        self.since, self.spoken = {}, {}
        self.last = None

    def update(self, active, now):
        if self.last is None or not 0 <= now-self.last <= self.max_gap:
            self.since.clear()
        self.last = now
        self.since = {k:self.since.get(k, now) for k in active}
        confirmed = {k for k,start in self.since.items() if now-start >= self.hold}
        phrases = sorted({rule for _,rule in confirmed
                          if now-self.spoken.get(rule,float("-inf")) >= self.cooldown})
        self.spoken.update({rule:now for rule in phrases})
        return confirmed, phrases
