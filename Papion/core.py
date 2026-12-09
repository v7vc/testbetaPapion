import os, sys, json, subprocess, threading, socket, time, ctypes, random, urllib.request, concurrent.futures as cf
from . import store, engine

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CTL_PORT = 9090


def base_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def exe(name):
    return os.path.join(base_dir(), "bin", name)


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def core_versions():
    out = {}
    for name in ("sing-box.exe", "xray.exe"):
        p = exe(name)
        if not os.path.exists(p):
            continue
        try:
            arg = ["version"]
            r = subprocess.run([p] + arg, capture_output=True, text=True, creationflags=NOWIN,
                               encoding="utf-8", errors="ignore", timeout=6)
            out[name] = (r.stdout.strip().splitlines() or ["?"])[0]
        except Exception:
            out[name] = "?"
    return out


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def set_system_proxy(enable, port=10808):
    import winreg
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                         r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
                         0, winreg.KEY_SET_VALUE)
    winreg.SetValueEx(key, "ProxyEnable", 0, winreg.REG_DWORD, 1 if enable else 0)
    if enable:
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, f"127.0.0.1:{port}")
        winreg.SetValueEx(key, "ProxyOverride", 0, winreg.REG_SZ, "<local>;*.ir")
    winreg.CloseKey(key)
    wininet = ctypes.windll.Wininet
    wininet.InternetSetOptionW(0, 39, 0, 0)
    wininet.InternetSetOptionW(0, 37, 0, 0)


def _write(name, cfg):
    os.makedirs(store.APPDATA, exist_ok=True)
    path = os.path.join(store.APPDATA, name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=1)
    return path


def http_via(proxy_port, url, timeout, accept=(200, 204)):
    """GET url through a local HTTP proxy. Returns ms or -1."""
    h = urllib.request.ProxyHandler({"http": f"http://127.0.0.1:{proxy_port}",
                                     "https": f"http://127.0.0.1:{proxy_port}"})
    op = urllib.request.build_opener(h)
    t = time.time()
    try:
        with op.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as r:
            r.read(64)
            if r.status in accept:
                return max(1, int((time.time() - t) * 1000))
    except Exception:
        pass
    return -1


def _spawn(cmd, cwd):
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="ignore", creationflags=NOWIN, cwd=cwd)


def ping_nodes(nodes, s, timeout, on_result):
    """Pings all nodes through real proxy cores. on_result(node_id, ms) is called live."""
    if not nodes:
        return
    base = random.randint(21000, 40000)
    sb, xr, ports = engine.ping_configs(nodes, s, base)
    procs = []
    try:
        if sb:
            p = _write("ping-sb.json", sb)
            procs.append(_spawn([exe("sing-box.exe"), "run", "-c", p], os.path.dirname(exe("sing-box.exe"))))
        if xr:
            p = _write("ping-xr.json", xr)
            procs.append(_spawn([exe("xray.exe"), "run", "-c", p], os.path.dirname(exe("xray.exe"))))
        for pr in procs:
            threading.Thread(target=lambda pr=pr: [None for _ in pr.stdout], daemon=True).start()
        time.sleep(1.2)
        for n in nodes:
            if n["id"] not in ports:
                on_result(n["id"], -1)

        def one(n):
            port = ports[n["id"]]
            ms = http_via(port, engine.PING_URL, timeout, accept=(204, 200))
            on_result(n["id"], ms)

        with cf.ThreadPoolExecutor(8) as ex:
            list(ex.map(one, [n for n in nodes if n["id"] in ports]))
    finally:
        for pr in procs:
            try:
                pr.kill()
            except Exception:
                pass


class Core:
    def __init__(self, on_log):
        self.proc = None
        self.xproc = None
        self.on_log = on_log
        self.proxy_set = False
        self.port = 10808

    def running(self):
        return self.proc is not None and self.proc.poll() is None

    def start(self, node, s):
        if self.running():
            self.stop()
        sb = exe("sing-box.exe")
        if not os.path.exists(sb):
            raise RuntimeError("sing-box.exe not found.")
        self.port = s["port"]
        xray_port = None
        if engine.needs_xray(node):
            xe = exe("xray.exe")
            if not os.path.exists(xe):
                raise RuntimeError("This config needs the Xray core (xray.exe) but it is missing.")
            xray_port = free_port()
            xp = _write("xray.json", engine.xray_config(node, s, xray_port))
            self.xproc = _spawn([xe, "run", "-c", xp], os.path.dirname(xe))
            threading.Thread(target=self._pump, args=(self.xproc, "xray"), daemon=True).start()
            time.sleep(0.8)
            if self.xproc.poll() is not None:
                raise RuntimeError("Xray core stopped right away. Check the log.")
        path = _write("config.json", engine.singbox_config(node, s, CTL_PORT, xray_port))
        cwd = os.path.dirname(sb)
        chk = subprocess.run([sb, "check", "-c", path], capture_output=True, text=True,
                             encoding="utf-8", errors="ignore", creationflags=NOWIN, cwd=cwd)
        if chk.returncode != 0:
            raise RuntimeError((chk.stderr or chk.stdout or "config error").strip())
        self.proc = _spawn([sb, "run", "-c", path], cwd)
        threading.Thread(target=self._pump, args=(self.proc, "sing-box"), daemon=True).start()
        # wait until the mixed inbound accepts connections (max ~8s) instead of a blind sleep
        ok = False
        for _ in range(40):
            if not self.running():
                break
            try:
                socket.create_connection(("127.0.0.1", self.port), timeout=0.3).close()
                ok = True
                break
            except Exception:
                time.sleep(0.2)
        if not ok:
            self.stop()
            raise RuntimeError("The core stopped right away. Check the log.")
        if s["mode"] == "proxy":
            set_system_proxy(True, self.port)
            self.proxy_set = True
        # connectivity probe through the tunnel; warn (don't fail) when it doesn't answer
        self.on_log("probe: " + ("ok" if http_via(self.port, engine.PING_URL, 8) > 0 else "no answer from gstatic"))

    def _pump(self, proc, tag):
        for line in proc.stdout:
            self.on_log(f"[{tag}] {line.rstrip()}")

    def stop(self):
        if self.proxy_set:
            try:
                set_system_proxy(False)
            except Exception:
                pass
            self.proxy_set = False
        for attr in ("proc", "xproc"):
            p = getattr(self, attr)
            if p:
                try:
                    p.terminate()
                    p.wait(timeout=4)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
                setattr(self, attr, None)


def traffic_stream(stop_evt, cb):
    """Reads sing-box Clash API /traffic (bytes per second up/down)."""
    while not stop_evt.is_set():
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{CTL_PORT}/traffic", timeout=5) as r:
                for line in r:
                    if stop_evt.is_set():
                        return
                    j = json.loads(line)
                    cb(j.get("up", 0), j.get("down", 0))
        except Exception:
            time.sleep(1)


def speed_test(proxy_port, on_progress, secs=8):
    """Download speed in Mbps through the local proxy (Cloudflare)."""
    h = urllib.request.ProxyHandler({"https": f"http://127.0.0.1:{proxy_port}"})
    op = urllib.request.build_opener(h)
    t0, got = time.time(), 0
    try:
        with op.open(urllib.request.Request("https://speed.cloudflare.com/__down?bytes=100000000",
                                            headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
            while time.time() - t0 < secs:
                b = r.read(65536)
                if not b:
                    break
                got += len(b)
                on_progress(got * 8 / 1e6 / max(time.time() - t0, 0.1))
    except Exception:
        pass
    return got * 8 / 1e6 / max(time.time() - t0, 0.1)
