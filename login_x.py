#!/usr/bin/env python3
"""Login to X via cookie injection"""
import json, websocket, urllib.request, sys, time, subprocess

profile_id = sys.argv[1] if len(sys.argv) > 1 else "868431cd-8230-4db4-b837-a6f990cd3b39"

def get_env(key):
    try:
        line = subprocess.check_output(["grep", "^"+key+"=", "/root/.env"], text=True).strip()
        return line.split("=", 1)[1].strip("\"").strip("\"")
    except:
        return ""

AUTH_TOKEN=get_en...nCT0 = get_env("X_CT0")

tabs = json.loads(urllib.request.urlopen("http://localhost:8080/api/profiles/"+profile_id+"/cdp/json/list").read())
ws = websocket.create_connection(tabs[0]["webSocketDebuggerUrl"], timeout=30)

ws.send(json.dumps({"id":1,"method":"Network.enable","params":{}}))
ws.recv()
for c in [
    {"name":"auth_token","value":AUTH_TOKEN,"domain":".x.com","path":"/","httpOnly":True,"secure":True},
    {"name":"ct0","value":CT0,"domain":".x.com","path":"/","httpOnly":True,"secure":True},
]:
    ws.send(json.dumps({"id":2,"method":"Network.setCookie","params":c}))
    ws.recv()

ws.send(json.dumps({"id":3,"method":"Page.enable","params":{}}))
ws.recv()
ws.send(json.dumps({"id":4,"method":"Page.navigate","params":{"url":"https://x.com/home"}}))
ws.recv()
time.sleep(8)
ws.send(json.dumps({"id":5,"method":"Runtime.evaluate","params":{"expression":"document.title","returnByValue":True}}))
for _ in range(50):
    r = json.loads(ws.recv())
    if r.get("id")==5:
        print(r.get("result",{}).get("result",{}).get("value","?"))
        break
ws.close()
print("X LOGIN OK")
