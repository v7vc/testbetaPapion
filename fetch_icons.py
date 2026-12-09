import os, sys, urllib.request

SET = "lucide"
ICONS = ["house", "globe", "link", "scroll-text", "plus", "zap", "trash-2", "refresh-cw", "power", "badge-check",
         "server", "gauge", "settings", "x", "ellipsis-vertical", "external-link", "chevron-down", "chevron-up",
         "chevron-left", "chevron-right", "shield", "shield-check", "network", "languages", "palette", "sun-moon",
         "timer", "split", "route", "waypoints", "layers", "ruler", "battery-plus", "hourglass", "upload",
         "history", "info", "cpu", "cloud-download", "arrow-up", "arrow-down", "clipboard-paste"]
BLANK = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"></svg>'
os.makedirs("assets/icons", exist_ok=True)
ok = 0
for name in ICONS:
    url = f"https://api.iconify.design/{SET}/{name}.svg?color=%23ffffff&height=64"
    path = f"assets/icons/{name}.svg"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; Papion-Build/1.0)"})
        data = urllib.request.urlopen(req, timeout=20).read()
        if b"<svg" not in data:
            raise ValueError("response is not an SVG")
        open(path, "wb").write(data)
        ok += 1
    except Exception as e:
        print(f"::warning::icon {SET}:{name} failed: {e}")
        if not os.path.exists(path):
            open(path, "wb").write(BLANK)
print(f"{ok}/{len(ICONS)} icons downloaded")
sys.exit(0 if ok else 1)
