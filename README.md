# Papion (Windows)

VPN client on the sing-box core, with Xray as a helper for transports sing-box doesn't have (XHTTP, mKCP).
Animated UI: Connect / Speed / Settings, subscriptions, grouped servers, live ping, themes, English + فارسی.

## What is supported
| Protocol | Core |
|---|---|
| VLESS / VMess / Trojan over TCP, WS, gRPC, HTTP/2, HTTPUpgrade, TLS, **Reality** | sing-box |
| VLESS / VMess / Trojan over **XHTTP** (also Reality+XHTTP) and mKCP | Xray (chained behind sing-box automatically) |
| Shadowsocks (incl. obfs / v2ray-plugin), Hysteria2, TUIC, SOCKS5 | sing-box |

## Ping
Every server is tested with a real request through its own proxy core to `https://www.gstatic.com/generate_204`.
The timeout is the "Ping timeout" slider in Settings.

## Build the exe
1. Push this folder to a GitHub repo (branch `main`).
2. Actions → "Build Papion" → Run workflow → download artifact `Papion-windows` (`Papion.exe`).
3. Run it as administrator (TUN needs it). The exe already contains sing-box, Xray and wintun.

Change versions with `SINGBOX_VERSION` in `.github/workflows/build.yml`.

## Run from source
```
pip install -r requirements.txt
python fetch_icons.py && python make_icon.py
# put sing-box.exe, xray.exe, wintun.dll into ./bin
python main.py
```
