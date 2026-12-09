"""Builds sing-box / Xray configs from parsed nodes + settings."""
import re

XRAY_ONLY_NETS = ("xhttp", "kcp")
PING_URL = "https://www.gstatic.com/generate_204"
SELF_PROCS = ["sing-box.exe", "xray.exe"]
IR_SITES = ["digikala.com", "aparat.com", "divar.ir", "snapp.ir", "tapsi.ir", "bale.ai",
            "eitaa.com", "rubika.ir", "shaparak.ir", "bmi.ir", "parsijoo.ir", "namnak.com"]

DNS_PRESETS = {  # tunnel DNS (goes through the proxy)
    "stable": ("https", "1.1.1.1"),
    "fast": ("udp", "8.8.8.8"),
    "secure": ("tls", "1.1.1.1"),
    "quad9": ("https", "9.9.9.9"),
}
BUILTIN_RESOLVERS = ["1.1.1.1", "8.8.8.8", "9.9.9.9", "223.5.5.5"]


def needs_xray(n):
    p = n["p"]
    return n["protocol"] in ("vless", "vmess", "trojan") and p.get("net") in XRAY_ONLY_NETS


def xray_supported(n):
    return n["protocol"] in ("vless", "vmess", "trojan", "shadowsocks", "socks")


# ------------------------------------------------------------------ sing-box
def _sb_tls(n, s, fragment):
    p = n["p"]
    sec = p.get("security", "none")
    if n["protocol"] == "trojan" and sec == "none":
        sec = "tls"
    if sec not in ("tls", "reality"):
        return None
    t = {"enabled": True}
    sni = p.get("sni") or (p.get("host") if p.get("net") in ("ws", "httpupgrade", "http") else "") or n["server"]
    t["server_name"] = sni
    if p.get("insecure"):
        t["insecure"] = True
    if p.get("alpn"):
        t["alpn"] = p["alpn"]
    fp = p.get("fp")
    if fp or sec == "reality":
        t["utls"] = {"enabled": True, "fingerprint": fp or "chrome"}
    if sec == "reality":
        t["reality"] = {"enabled": True, "public_key": p.get("pbk", ""), "short_id": p.get("sid", "")}
    elif fragment:
        t["fragment"] = True
    return t


def _sb_transport(p):
    net = p.get("net", "tcp")
    host, path = p.get("host", ""), p.get("path", "") or "/"
    if net == "ws":
        t = {"type": "ws", "path": path.split("?")[0] or "/"}
        m = re.search(r"[?&]ed=(\d+)", path)
        if m:
            t["max_early_data"] = int(m.group(1))
            t["early_data_header_name"] = "Sec-WebSocket-Protocol"
        if host:
            t["headers"] = {"Host": host}
        return t
    if net == "grpc":
        return {"type": "grpc", "service_name": p.get("service") or p.get("path", "").strip("/")}
    if net == "http":
        t = {"type": "http", "path": path}
        if host:
            t["host"] = [h.strip() for h in host.split(",")]
        return t
    if net == "httpupgrade":
        t = {"type": "httpupgrade", "path": path}
        if host:
            t["host"] = host
        return t
    return None


def singbox_outbound(n, s, tag="proxy"):
    p, proto = n["p"], n["protocol"]
    ob = {"tag": tag, "type": proto, "server": n["server"], "server_port": int(n["port"])}
    mux_ok = s.get("mux", False)
    if proto in ("vless", "vmess", "trojan"):
        tls = _sb_tls(n, s, s.get("fragment", False))
        if tls:
            ob["tls"] = tls
        tr = _sb_transport(p)
        if tr:
            ob["transport"] = tr
    if proto == "vless":
        ob["uuid"] = p["uuid"]
        ob["packet_encoding"] = "xudp"
        if p.get("flow") == "xtls-rprx-vision" and not _sb_transport(p):
            ob["flow"] = "xtls-rprx-vision"
            mux_ok = False
    elif proto == "vmess":
        ob.update({"uuid": p["uuid"], "security": p.get("scy") or "auto",
                   "alter_id": p.get("aid", 0), "packet_encoding": "xudp"})
    elif proto == "trojan":
        ob["password"] = p["password"]
    elif proto == "shadowsocks":
        ob.update({"method": p["method"], "password": p["password"]})
        if p.get("plugin"):
            ob["plugin"] = p["plugin"]
            ob["plugin_opts"] = p.get("plugin_opts", "")
    elif proto == "hysteria2":
        ob["password"] = p["password"]
        ob["tls"] = {"enabled": True, "server_name": p.get("sni") or n["server"],
                     "insecure": p.get("insecure", False)}
        if p.get("alpn"):
            ob["tls"]["alpn"] = p["alpn"]
        if p.get("obfs"):
            ob["obfs"] = {"type": p["obfs"], "password": p.get("obfs_password", "")}
        if p.get("mport"):
            ob["server_ports"] = [x.replace("-", ":") for x in p["mport"].split(",")]
        mux_ok = False
    elif proto == "tuic":
        ob.update({"uuid": p["uuid"], "password": p["password"], "congestion_control": p["cc"],
                   "udp_relay_mode": p["udp_mode"],
                   "tls": {"enabled": True, "server_name": p.get("sni") or n["server"],
                           "insecure": p.get("insecure", False), "alpn": p.get("alpn") or ["h3"]}})
        mux_ok = False
    elif proto == "socks":
        ob["version"] = "5"
        if p.get("user"):
            ob.update({"username": p["user"], "password": p["password"]})
        mux_ok = False
    if mux_ok and proto in ("vless", "vmess", "trojan", "shadowsocks"):
        ob["multiplex"] = {"enabled": True, "protocol": "h2mux", "max_connections": 4, "padding": True}
    return ob


def _local_dns_servers(s):
    mode = s.get("resolvers_mode", "builtin")
    custom = [x.strip() for x in s.get("resolvers", []) if x.strip()]
    servers = []
    if mode == "custom" and custom:
        for i, ip in enumerate(custom):
            servers.append({"tag": f"dns-local-{i}" if i else "dns-local", "type": "udp", "server": ip})
    else:
        servers.append({"tag": "dns-local", "type": "local"})
    return servers


def singbox_config(n, s, ctl_port=9090, xray_port=None):
    mode = s["mode"]
    port = s["port"]
    inbounds = [{"type": "mixed", "tag": "mixed-in", "listen": "127.0.0.1", "listen_port": port}]
    if mode == "tun":
        addr = ["172.19.0.1/30"] + (["fdfe:dcba:9876::1/126"] if s["ipv6"] else [])
        tun = {"type": "tun", "tag": "tun-in", "address": addr, "auto_route": True,
               "strict_route": bool(s.get("killswitch", True)), "stack": s.get("stack", "gvisor")}
        if s.get("mtu"):
            tun["mtu"] = int(s["mtu"])
        inbounds.append(tun)

    if xray_port:  # node handled by Xray, sing-box only chains to it
        proxy = {"tag": "proxy", "type": "socks", "server": "127.0.0.1", "server_port": xray_port, "version": "5"}
    else:
        proxy = singbox_outbound(n, s)

    dtype, dserver = DNS_PRESETS.get(s.get("tunnel_dns", "stable"), DNS_PRESETS["stable"])
    if s.get("tunnel_dns") == "custom" and s.get("custom_dns"):
        dtype, dserver = "udp", s["custom_dns"].strip()
    remote = {"tag": "dns-remote", "type": dtype, "server": dserver, "detour": "proxy"}
    servers = [remote] + _local_dns_servers(s)
    dns_rules = []
    smart = s.get("routing") == "smart"
    direct_suffix = (["ir"] + IR_SITES) if smart else []
    if direct_suffix:
        dns_rules.append({"domain_suffix": direct_suffix, "server": "dns-local"})
    if s.get("fakedns") and mode == "tun":
        servers.append({"tag": "dns-fake", "type": "fakeip", "inet4_range": "198.18.0.0/15",
                        "inet6_range": "fc00::/18"})
        dns_rules.append({"query_type": ["A", "AAAA"], "server": "dns-fake"})
    dns = {"servers": servers, "rules": dns_rules, "final": "dns-remote"}
    if not s["ipv6"]:
        dns["strategy"] = "ipv4_only"

    rules = [{"action": "sniff"}, {"protocol": "dns", "action": "hijack-dns"},
             {"process_name": SELF_PROCS, "outbound": "direct"},
             {"ip_is_private": True, "outbound": "direct"}]
    split = s.get("split_mode", "off")
    apps = [a.strip() for a in s.get("split_apps", []) if a.strip()]
    if split == "exclude" and apps:
        rules.append({"process_name": apps, "outbound": "direct"})
    if smart:
        rules.append({"domain_suffix": direct_suffix, "outbound": "direct"})
    for d in s.get("direct_domains", []):
        if d.strip():
            rules.append({"domain_suffix": [d.strip().lstrip(".")], "outbound": "direct"})
    final = "proxy"
    if split == "only" and apps:
        rules.append({"process_name": apps, "outbound": "proxy"})
        final = "direct"
    if s.get("routing") == "direct":
        final = "direct"
    return {
        "log": {"level": "info", "timestamp": True},
        "dns": dns,
        "inbounds": inbounds,
        "outbounds": [proxy, {"type": "direct", "tag": "direct"}],
        "route": {"auto_detect_interface": True, "default_domain_resolver": "dns-local",
                  "final": final, "rules": rules},
        "experimental": {"clash_api": {"external_controller": f"127.0.0.1:{ctl_port}"}},
    }


# ---------------------------------------------------------------------- Xray
def _xr_stream(n, s, fragment):
    p, proto = n["p"], n["protocol"]
    net = p.get("net", "tcp")
    sec = p.get("security", "none")
    if proto == "trojan" and sec == "none":
        sec = "tls"
    ss = {"network": {"http": "h2", "grpc": "grpc"}.get(net, net), "security": sec}
    host, path = p.get("host", ""), p.get("path", "") or "/"
    if sec == "tls":
        ss["tlsSettings"] = {"serverName": p.get("sni") or host or n["server"],
                             "allowInsecure": bool(p.get("insecure")),
                             "fingerprint": p.get("fp") or "chrome"}
        if p.get("alpn"):
            ss["tlsSettings"]["alpn"] = p["alpn"]
    elif sec == "reality":
        ss["realitySettings"] = {"serverName": p.get("sni") or n["server"], "fingerprint": p.get("fp") or "chrome",
                                 "publicKey": p.get("pbk", ""), "shortId": p.get("sid", ""),
                                 "spiderX": p.get("spx", "")}
    if net == "ws":
        ss["wsSettings"] = {"path": path, "headers": ({"Host": host} if host else {})}
    elif net == "grpc":
        ss["grpcSettings"] = {"serviceName": p.get("service") or path.strip("/"),
                              "authority": p.get("authority", "")}
    elif net == "http":
        ss["httpSettings"] = {"path": path, "host": [h for h in host.split(",") if h]}
    elif net == "httpupgrade":
        ss["httpupgradeSettings"] = {"path": path, "host": host}
    elif net == "xhttp":
        x = {"path": path, "mode": p.get("mode") or "auto"}
        if host:
            x["host"] = host
        if p.get("extra"):
            x["extra"] = p["extra"]
        ss["xhttpSettings"] = x
    elif net == "kcp":
        ss["kcpSettings"] = {"header": {"type": p.get("header") or "none"}, "seed": p.get("seed", "")}
    elif net == "tcp" and p.get("header") == "http":
        ss["tcpSettings"] = {"header": {"type": "http", "request": {"headers": {"Host": [host] if host else []},
                                                                      "path": [path]}}}
    if fragment and sec != "none":
        ss["sockopt"] = {"dialerProxy": "fragment"}
    return ss


def xray_outbound(n, s, tag="proxy"):
    p, proto = n["p"], n["protocol"]
    ob = {"tag": tag, "protocol": proto}
    if proto == "vless":
        ob["settings"] = {"vnext": [{"address": n["server"], "port": int(n["port"]), "users": [
            {"id": p["uuid"], "encryption": p.get("encryption") or "none", "flow": p.get("flow", "")}]}]}
    elif proto == "vmess":
        ob["settings"] = {"vnext": [{"address": n["server"], "port": int(n["port"]), "users": [
            {"id": p["uuid"], "alterId": p.get("aid", 0), "security": p.get("scy") or "auto"}]}]}
    elif proto == "trojan":
        ob["settings"] = {"servers": [{"address": n["server"], "port": int(n["port"]), "password": p["password"]}]}
    elif proto == "shadowsocks":
        ob["settings"] = {"servers": [{"address": n["server"], "port": int(n["port"]),
                                       "method": p["method"], "password": p["password"]}]}
    elif proto == "socks":
        srv = {"address": n["server"], "port": int(n["port"])}
        if p.get("user"):
            srv["users"] = [{"user": p["user"], "pass": p["password"]}]
        ob["protocol"] = "socks"
        ob["settings"] = {"servers": [srv]}
    if proto in ("vless", "vmess", "trojan"):
        ob["streamSettings"] = _xr_stream(n, s, s.get("fragment", False))
        if s.get("mux") and not p.get("flow") and p.get("net") != "xhttp":
            ob["mux"] = {"enabled": True, "concurrency": 8}
    return ob


def _xr_base(s):
    outs = [{"tag": "direct", "protocol": "freedom", "settings": {}},
            {"tag": "block", "protocol": "blackhole", "settings": {}}]
    if s.get("fragment"):
        outs.append({"tag": "fragment", "protocol": "freedom", "settings": {
            "fragment": {"packets": "tlshello", "length": "100-200", "interval": "10-20"}}})
    return outs


def xray_config(n, s, socks_port):
    outs = [xray_outbound(n, s)] + _xr_base(s)
    return {"log": {"loglevel": "warning"},
            "inbounds": [{"tag": "in", "listen": "127.0.0.1", "port": socks_port, "protocol": "socks",
                          "settings": {"udp": True, "auth": "noauth"}}],
            "outbounds": outs}


# ------------------------------------------------------- multi-ping configs
def ping_configs(nodes, s, base_port):
    """One sing-box + one Xray config, each node gets its own HTTP inbound.
    Returns (singbox_cfg|None, xray_cfg|None, {node_id: port})."""
    sb_in, sb_out, sb_rules = [], [{"type": "direct", "tag": "direct"}], []
    xr_in, xr_out, xr_rules = [], _xr_base(s), []
    ports = {}
    ps = dict(s)
    ps["mux"] = False
    port = base_port
    for n in nodes:
        port += 1
        tag = "n%d" % port
        if needs_xray(n) or (xray_supported(n) and n["p"].get("net") == "xhttp"):
            if not xray_supported(n):
                continue
            xr_in.append({"tag": "i" + tag, "listen": "127.0.0.1", "port": port, "protocol": "http"})
            xr_out.insert(0, xray_outbound(n, ps, tag))
            xr_rules.append({"type": "field", "inboundTag": ["i" + tag], "outboundTag": tag})
        else:
            sb_in.append({"type": "mixed", "tag": "i" + tag, "listen": "127.0.0.1", "listen_port": port})
            sb_out.insert(0, singbox_outbound(n, ps, tag))
            sb_rules.append({"inbound": ["i" + tag], "outbound": tag})
        ports[n["id"]] = port
    sb = None
    if sb_in:
        sb = {"log": {"level": "error"},
              "dns": {"servers": [{"tag": "dns-local", "type": "local"}]},
              "inbounds": sb_in, "outbounds": sb_out,
              "route": {"default_domain_resolver": "dns-local", "auto_detect_interface": True,
                        "rules": [{"action": "sniff"}] + sb_rules, "final": "direct"}}
    xr = None
    if xr_in:
        xr = {"log": {"loglevel": "error"}, "inbounds": xr_in, "outbounds": xr_out,
              "routing": {"rules": xr_rules}}
    return sb, xr, ports
