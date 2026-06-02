#!/usr/bin/env python3
"""CDP JS injection — execute JS in CloakBrowser tab"""
import json, websocket, urllib.request, sys

profile_id = sys.argv[1] if len(sys.argv) > 1 else "868431cd-8230-4db4-b837-a6f990cd3b39"
js_file = sys.argv[2] if len(sys.argv) > 2 else None
js_code = sys.argv[3] if len(sys.argv) > 3 else None

if not js_file and not js_code:
    print("Usage: inject.py <profile_id> <js_file> OR inject.py <profile_id> -e <js_code>")
    sys.exit(1)

tabs = json.loads(urllib.request.urlopen("http://localhost:8080/api/profiles/"+profile_id+"/cdp/json/list").read())
# Use the first non-sw.js tab
ws_url = None
for t in tabs:
    if "sw.js" not in t.get("url",""):
        ws_url = t["webSocketDebuggerUrl"]
        break

if not ws_url:
    print("ERROR: No suitable tab found")
    sys.exit(1)

ws = websocket.create_connection(ws_url, timeout=30)

if js_file:
    with open(js_file) as f:
        js_code = f.read()

ws.send(json.dumps({"id":1,"method":"Runtime.evaluate","params":{"expression":js_code,"returnByValue":True}}))
for _ in range(50):
    r = json.loads(ws.recv())
    if r.get("id")==1:
        print(r.get("result",{}).get("result",{}).get("value","?"))
        break
ws.close()
