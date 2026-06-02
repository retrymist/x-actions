#!/usr/bin/env python3
"""Navigate CloakBrowser to URL"""
import json, websocket, urllib.request, sys, time

profile_id = sys.argv[1] if len(sys.argv) > 1 else "868431cd-8230-4db4-b837-a6f990cd3b39"
url = sys.argv[2] if len(sys.argv) > 2 else "https://x.com"

tabs = json.loads(urllib.request.urlopen("http://localhost:8080/api/profiles/"+profile_id+"/cdp/json/list").read())
ws = websocket.create_connection(tabs[0]["webSocketDebuggerUrl"], timeout=30)
ws.send(json.dumps({"id":1,"method":"Page.enable","params":{}}))
ws.recv()
ws.send(json.dumps({"id":2,"method":"Page.navigate","params":{"url":url}}))
ws.recv()
time.sleep(5)
ws.send(json.dumps({"id":3,"method":"Runtime.evaluate","params":{"expression":"document.title","returnByValue":True}}))
for _ in range(50):
    r = json.loads(ws.recv())
    if r.get("id")==3:
        print(r.get("result",{}).get("result",{}).get("value","?"))
        break
ws.close()
