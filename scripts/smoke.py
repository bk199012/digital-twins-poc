import json
import urllib.request

BASE = "http://127.0.0.1:8000"


def get(path):
    with urllib.request.urlopen(BASE + path) as response:
        return json.load(response)


def call(path, method="POST", payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        BASE + path,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as response:
        return json.load(response)


graph = get("/api/graph")
assert len(graph["nodes"]) == 11
assert len(graph["edges"]) == 10

hits = call("/api/query", payload={"query": "SELECT * FROM digitaltwins WHERE temperature > 25"})
assert all(t["temperature"] > 25 for t in hits["value"])
assert hits["value"], "expected at least one hot thermostat"

reset = call("/api/twins/thermo-server/commands/reset")
assert reset["twin"]["temperature"] == 22.0
assert reset["twin"]["status"] == "ok"

patched = call(
    "/api/twins/thermo-lab",
    method="PATCH",
    payload={"operations": [{"op": "replace", "path": "/temperature", "value": 29}]},
)
assert patched["status"] == "alert"

print("smoke ok", {"alerts": len(hits["value"]), "reset": reset["twin"]["status"]})
