import json, os, uuid, copy, time
from . import links

APPDATA = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Papion")
FILE = os.path.join(APPDATA, "data.json")

SETTINGS = {
    "mode": "tun", "port": 10808, "routing": "smart", "tunnel_dns": "stable", "custom_dns": "",
    "resolvers_mode": "builtin", "resolvers": [], "direct_domains": [],
    "split_mode": "off", "split_apps": [], "keep_bg": True,
    "autoconnect": False, "killswitch": True, "autoreconnect": True,
    "mux": False, "fragment": True, "stack": "gvisor", "mtu": 0, "fakedns": True, "ipv6": True,
    "theme": "night_violet", "accent": 0, "lang": "en",
    "auto_update_subs": True, "remove_finished": True, "group_protocol": True,
    "auto_ping": True, "ping_timeout": 6,
}
DEFAULT = {"subs": [], "servers": [], "selected": None, "best": False, "settings": SETTINGS}


def load():
    db = {}
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            db = json.load(f)
    except Exception:
        pass
    for k, v in DEFAULT.items():
        if k != "settings":
            db.setdefault(k, copy.deepcopy(v))
    st = db.setdefault("settings", {})
    for k, v in SETTINGS.items():           # migrate v1 flat keys
        if k not in st:
            st[k] = db.pop(k, copy.deepcopy(v)) if k in db else copy.deepcopy(v)
    st["mode"] = st["mode"] if st["mode"] in ("tun", "proxy") else "tun"
    fixed = []
    for s in db["servers"]:                  # re-parse old entries (they had "outbound", no "p")
        if "p" not in s:
            r = links.parse_link(s.get("link", ""))
            if not r:
                continue
            r.update({"id": s["id"], "sub": s.get("sub")})
            s = r
        fixed.append(s)
    db["servers"] = fixed
    return db


def save(db):
    os.makedirs(APPDATA, exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def add_servers(db, items, sub=None):
    have = {s["link"] for s in db["servers"] if s.get("sub") == sub}
    n = 0
    for it in items:
        if it["link"] in have:
            continue
        it = dict(it)
        it["id"] = uuid.uuid4().hex[:10]
        it["sub"] = sub
        db["servers"].append(it)
        n += 1
    save(db)
    return n


def replace_sub(db, sub_id, items, info=None):
    sel = next((s for s in db["servers"] if s["id"] == db["selected"]), None)
    db["servers"] = [s for s in db["servers"] if s.get("sub") != sub_id]
    n = add_servers(db, items, sub_id)
    sub = next((x for x in db["subs"] if x["id"] == sub_id), None)
    if sub is not None:
        sub["updated"] = int(time.time())
        if info:
            sub["info"] = info
    if sel and sel.get("sub") == sub_id:
        again = next((s for s in db["servers"] if s.get("sub") == sub_id and s["link"] == sel["link"]), None)
        db["selected"] = again["id"] if again else None
    save(db)
    return n


def remove_server(db, sid):
    db["servers"] = [s for s in db["servers"] if s["id"] != sid]
    if db["selected"] == sid:
        db["selected"] = None
    save(db)


def remove_sub(db, sub_id):
    db["subs"] = [s for s in db["subs"] if s["id"] != sub_id]
    sel = db["selected"]
    db["servers"] = [s for s in db["servers"] if s.get("sub") != sub_id]
    if not any(s["id"] == sel for s in db["servers"]):
        db["selected"] = None
    save(db)


def sub_finished(sub):
    """True when the sub's data ran out or it expired."""
    i = sub.get("info") or {}
    used = i.get("upload", 0) + i.get("download", 0)
    if i.get("total") and used >= i["total"]:
        return True
    return bool(i.get("expire") and i["expire"] < time.time())
