"""Share-link parser. Every link becomes a node dict:
{name, protocol, server, port, link, p: {...normalised params...}}"""
import base64, json, re, urllib.request
from urllib.parse import urlparse, parse_qs, unquote

UA = "Papion/2.0 (v2rayN compatible)"


def _b64(s):
    s = re.sub(r"\s+", "", s).replace("-", "+").replace("_", "/")
    s += "=" * (-len(s) % 4)
    return base64.b64decode(s).decode("utf-8", "ignore")


def _q(qs, *keys, d=""):
    for k in keys:
        v = qs.get(k)
        if v and v[0] != "":
            return v[0]
    return d


def _bool(v):
    return str(v).lower() in ("1", "true", "yes")


def _tls_params(qs, security, host=""):
    p = {"security": security,
         "sni": _q(qs, "sni", "peer", "serverName"),
         "fp": _q(qs, "fp", "fingerprint"),
         "alpn": [a for a in _q(qs, "alpn").split(",") if a],
         "insecure": _bool(_q(qs, "allowInsecure", "insecure", "allow_insecure", d="0")),
         "pbk": _q(qs, "pbk"), "sid": _q(qs, "sid"), "spx": _q(qs, "spx")}
    if security == "reality" and not p["fp"]:
        p["fp"] = "chrome"
    return p


def _net_params(qs):
    net = _q(qs, "type", "net", d="tcp").lower()
    if net in ("h2",):
        net = "http"
    if net == "splithttp":
        net = "xhttp"
    if net == "mkcp":
        net = "kcp"
    extra = _q(qs, "extra")
    try:
        extra = json.loads(extra) if extra else None
    except Exception:
        extra = None
    return {"net": net, "host": _q(qs, "host"), "path": unquote(_q(qs, "path")),
            "service": _q(qs, "serviceName", "service"), "mode": _q(qs, "mode"),
            "extra": extra, "header": _q(qs, "headerType", "header"),
            "seed": _q(qs, "seed"), "authority": _q(qs, "authority")}


def _vmess(link):
    j = json.loads(_b64(link[8:]))
    net = (j.get("net") or "tcp").lower()
    if net == "h2":
        net = "http"
    if net == "splithttp":
        net = "xhttp"
    tls = (j.get("tls") or "").lower()
    p = {"uuid": j["id"], "aid": int(j.get("aid") or 0), "scy": j.get("scy") or "auto",
         "security": "tls" if tls == "tls" else "none",
         "sni": j.get("sni") or "", "fp": j.get("fp") or "",
         "alpn": [a for a in (j.get("alpn") or "").split(",") if a],
         "insecure": _bool(j.get("allowInsecure", "0")), "pbk": "", "sid": "", "spx": "",
         "net": net, "host": j.get("host") or "", "path": j.get("path") or "",
         "service": j.get("path") or "", "mode": "", "extra": None,
         "header": j.get("type") or "", "seed": j.get("path") or "", "authority": ""}
    return "vmess", j["add"], int(j["port"]), p, j.get("ps", "")


def _vless(link):
    u = urlparse(link)
    qs = parse_qs(u.query)
    sec = _q(qs, "security", d="none").lower()
    p = {"uuid": unquote(u.username or ""), "flow": _q(qs, "flow"),
         "encryption": _q(qs, "encryption", d="none")}
    p.update(_tls_params(qs, sec))
    p.update(_net_params(qs))
    return "vless", u.hostname, u.port, p, unquote(u.fragment)


def _trojan(link):
    u = urlparse(link)
    qs = parse_qs(u.query)
    sec = _q(qs, "security", d="tls").lower()
    p = {"password": unquote(u.username or ""), "flow": _q(qs, "flow")}
    p.update(_tls_params(qs, sec))
    p.update(_net_params(qs))
    return "trojan", u.hostname, u.port, p, unquote(u.fragment)


def _ss(link):
    body, name = link[5:], ""
    if "#" in body:
        body, name = body.split("#", 1)
        name = unquote(name)
    plugin, popts = "", ""
    if "?" in body:
        body, query = body.split("?", 1)
        pl = _q(parse_qs(query), "plugin")
        if pl:
            parts = unquote(pl).split(";", 1)
            plugin, popts = parts[0], (parts[1] if len(parts) > 1 else "")
    body = body.rstrip("/")
    if "@" in body:
        userinfo, hostport = body.rsplit("@", 1)
        try:
            dec = _b64(userinfo)
        except Exception:
            dec = ""
        if ":" not in dec:
            dec = unquote(userinfo)
    else:
        dec = _b64(body)
        dec, hostport = dec.rsplit("@", 1)
    method, pw = dec.split(":", 1)
    host, port = hostport.rsplit(":", 1)
    p = {"method": method, "password": pw, "plugin": plugin, "plugin_opts": popts}
    return "shadowsocks", host.strip("[]"), int(port), p, name


def _hy2(link):
    u = urlparse(link)
    qs = parse_qs(u.query)
    p = {"password": unquote(u.username or "") + (":" + unquote(u.password) if u.password else ""),
         "sni": _q(qs, "sni"), "insecure": _bool(_q(qs, "insecure", "allowInsecure", d="0")),
         "obfs": _q(qs, "obfs"), "obfs_password": _q(qs, "obfs-password"),
         "alpn": [a for a in _q(qs, "alpn").split(",") if a], "mport": _q(qs, "mport")}
    return "hysteria2", u.hostname, u.port or 443, p, unquote(u.fragment)


def _tuic(link):
    u = urlparse(link)
    qs = parse_qs(u.query)
    p = {"uuid": unquote(u.username or ""), "password": unquote(u.password or ""),
         "sni": _q(qs, "sni"), "insecure": _bool(_q(qs, "allow_insecure", "insecure", d="0")),
         "alpn": [a for a in _q(qs, "alpn").split(",") if a],
         "cc": _q(qs, "congestion_control", d="bbr"), "udp_mode": _q(qs, "udp_relay_mode", d="native")}
    return "tuic", u.hostname, u.port, p, unquote(u.fragment)


def _socks(link):
    u = urlparse(link)
    user, pw = unquote(u.username or ""), unquote(u.password or "")
    if u.username and not u.password:
        try:
            user, pw = _b64(u.username).split(":", 1)
        except Exception:
            pass
    return "socks", u.hostname, u.port, {"user": user, "password": pw}, unquote(u.fragment)


_PARSERS = {"vmess://": _vmess, "vless://": _vless, "trojan://": _trojan, "ss://": _ss,
            "hysteria2://": _hy2, "hy2://": _hy2, "tuic://": _tuic,
            "socks://": _socks, "socks5://": _socks}


def parse_link(link):
    link = link.strip()
    for prefix, fn in _PARSERS.items():
        if link.lower().startswith(prefix):
            try:
                proto, host, port, p, name = fn(link)
                if not host or not port:
                    return None
            except Exception:
                return None
            return {"name": name or f"{host}:{port}", "protocol": proto, "server": host,
                    "port": port, "p": p, "link": link}
    return None


def parse_text(text):
    out, seen = [], set()
    for line in re.split(r"[\r\n]+", text):
        r = parse_link(line)
        if r and r["link"] not in seen:
            seen.add(r["link"])
            out.append(r)
    return out


def parse_subscription(body):
    body = body.strip()
    if "://" not in body[:60]:
        try:
            body = _b64(body)
        except Exception:
            pass
    return parse_text(body)


def parse_userinfo(h):
    """'upload=1; download=2; total=3; expire=4' -> dict of ints"""
    out = {}
    for part in (h or "").split(";"):
        if "=" in part:
            k, v = part.strip().split("=", 1)
            try:
                out[k] = int(float(v))
            except Exception:
                pass
    return out


def fetch(url, timeout=25):
    """Returns (nodes, userinfo dict)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read().decode("utf-8", "ignore")
        info = parse_userinfo(r.headers.get("subscription-userinfo", ""))
    return parse_subscription(body), info
