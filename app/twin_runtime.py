"""Local Azure Digital Twins-style runtime for the practice POC.

Mirrors the operations in the Digital Twins note:
- upload DTDL models
- create / update twins (JSON Patch)
- relationships
- SQL-like query
- commands (reset)
"""

from __future__ import annotations

import json
import random
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"


class TwinRuntime:
    def __init__(self) -> None:
        self.models: dict[str, dict[str, Any]] = {}
        self.twins: dict[str, dict[str, Any]] = {}
        self.relationships: dict[str, dict[str, Any]] = {}
        self.telemetry_log: list[dict[str, Any]] = []
        self._seed()

    def _seed(self) -> None:
        for path in sorted(MODELS_DIR.glob("*.json")):
            model = json.loads(path.read_text(encoding="utf-8"))
            self.models[model["@id"]] = model

        self.create_twin(
            "hq-building",
            {
                "$metadata": {"$model": "dtmi:poc:Building;1"},
                "name": "HQ Office",
                "address": "Practice Campus",
            },
        )
        self.create_twin("floor-1", {"$metadata": {"$model": "dtmi:poc:Floor;1"}, "level": 1})
        self.create_twin("floor-2", {"$metadata": {"$model": "dtmi:poc:Floor;1"}, "level": 2})

        rooms = [
            ("room-lobby", "Lobby", 800, "floor-1", 22.4, 45.0),
            ("room-lab", "IoT Lab", 420, "floor-1", 26.8, 38.0),
            ("room-conf", "Conference", 350, "floor-2", 23.1, 41.0),
            ("room-server", "Server Room", 180, "floor-2", 31.2, 28.0),
        ]
        for twin_id, name, area, floor, temp, humidity in rooms:
            self.create_twin(
                twin_id,
                {
                    "$metadata": {"$model": "dtmi:poc:Room;1"},
                    "name": name,
                    "areaSqFt": area,
                },
            )
            thermo_id = f"thermo-{twin_id.split('-', 1)[1]}"
            status = "alert" if temp > 25 else "ok"
            self.create_twin(
                thermo_id,
                {
                    "$metadata": {"$model": "dtmi:poc:Thermostat;1"},
                    "temperature": temp,
                    "humidity": humidity,
                    "status": status,
                },
            )
            self.create_relationship(twin_id, f"{twin_id}-contains-{thermo_id}", "contains", thermo_id)
            self.create_relationship(floor, f"{floor}-contains-{twin_id}", "contains", twin_id)

        self.create_relationship("hq-building", "hq-contains-floor-1", "contains", "floor-1")
        self.create_relationship("hq-building", "hq-contains-floor-2", "contains", "floor-2")

    def list_models(self) -> list[dict[str, Any]]:
        return list(self.models.values())

    def create_twin(self, twin_id: str, body: dict[str, Any]) -> dict[str, Any]:
        model_id = body.get("$metadata", {}).get("$model")
        if not model_id or model_id not in self.models:
            raise ValueError(f"Unknown model: {model_id}")
        twin = {"$dtId": twin_id, **body}
        twin.setdefault("$metadata", {})["$model"] = model_id
        self.twins[twin_id] = twin
        return twin

    def get_twin(self, twin_id: str) -> dict[str, Any]:
        if twin_id not in self.twins:
            raise KeyError(twin_id)
        return self.twins[twin_id]

    def patch_twin(self, twin_id: str, ops: list[dict[str, Any]]) -> dict[str, Any]:
        twin = self.get_twin(twin_id)
        for op in ops:
            if op.get("op") != "replace":
                raise ValueError("Only replace is supported in this POC")
            path = op["path"].lstrip("/")
            if path.startswith("$"):
                raise ValueError("Cannot patch metadata fields")
            twin[path] = op["value"]
        if twin.get("$metadata", {}).get("$model") == "dtmi:poc:Thermostat;1":
            temp = float(twin.get("temperature", 0))
            twin["status"] = "alert" if temp > 25 else "ok"
        return twin

    def create_relationship(
        self, source_id: str, relationship_id: str, name: str, target_id: str
    ) -> dict[str, Any]:
        if source_id not in self.twins or target_id not in self.twins:
            raise KeyError("Source or target twin does not exist")
        rel = {
            "$relationshipId": relationship_id,
            "$sourceId": source_id,
            "$relationshipName": name,
            "$targetId": target_id,
        }
        self.relationships[relationship_id] = rel
        return rel

    def list_relationships(self) -> list[dict[str, Any]]:
        return list(self.relationships.values())

    def invoke_command(self, twin_id: str, command: str) -> dict[str, Any]:
        twin = self.get_twin(twin_id)
        if command != "reset":
            raise ValueError(f"Unsupported command: {command}")
        model = twin.get("$metadata", {}).get("$model")
        if model != "dtmi:poc:Thermostat;1":
            raise ValueError("reset is only defined on Thermostat")
        twin["temperature"] = 22.0
        twin["humidity"] = 40.0
        twin["status"] = "ok"
        return {
            "twinId": twin_id,
            "command": "reset",
            "resetTime": datetime.now(timezone.utc).isoformat(),
            "twin": twin,
        }

    def query(self, query: str) -> list[dict[str, Any]]:
        text = " ".join(query.strip().split())
        match = re.match(
            r"SELECT \* FROM digitaltwins(?: WHERE (?P<where>.+))?$",
            text,
            flags=re.IGNORECASE,
        )
        if not match:
            raise ValueError(
                'POC query support: SELECT * FROM digitaltwins [WHERE <property> >|<|= <value>]'
            )
        results = list(self.twins.values())
        where = match.group("where")
        if not where:
            return results
        pred = re.match(
            r"(?P<field>[A-Za-z0-9_]+)\s*(?P<op>>=|<=|!=|>|<|=)\s*(?P<value>.+)$",
            where.strip(),
        )
        if not pred:
            raise ValueError("Unsupported WHERE clause")
        field = pred.group("field")
        op = pred.group("op")
        raw = pred.group("value").strip().strip("'\"")
        try:
            value: Any = float(raw)
        except ValueError:
            value = raw

        def compare(left: Any) -> bool:
            if left is None:
                return False
            if isinstance(value, float):
                try:
                    left = float(left)
                except (TypeError, ValueError):
                    return False
            ops = {
                ">": left > value,
                "<": left < value,
                ">=": left >= value,
                "<=": left <= value,
                "=": left == value,
                "!=": left != value,
            }
            return ops[op]

        return [twin for twin in results if compare(twin.get(field))]

    def graph(self) -> dict[str, Any]:
        nodes = []
        for twin_id, twin in self.twins.items():
            model = twin.get("$metadata", {}).get("$model", "")
            kind = model.split(":")[-1].split(";")[0]
            nodes.append(
                {
                    "id": twin_id,
                    "kind": kind,
                    "label": twin.get("name") or twin.get("level") or twin_id,
                    "temperature": twin.get("temperature"),
                    "status": twin.get("status"),
                    "twin": twin,
                }
            )
        edges = [
            {
                "id": rel["$relationshipId"],
                "source": rel["$sourceId"],
                "target": rel["$targetId"],
                "name": rel["$relationshipName"],
            }
            for rel in self.relationships.values()
        ]
        return {"nodes": nodes, "edges": edges}

    def tick_telemetry(self) -> list[dict[str, Any]]:
        events = []
        for twin_id, twin in self.twins.items():
            if twin.get("$metadata", {}).get("$model") != "dtmi:poc:Thermostat;1":
                continue
            drift = random.uniform(-0.6, 0.7)
            temp = round(float(twin.get("temperature", 22.0)) + drift, 1)
            humidity = max(20.0, min(70.0, float(twin.get("humidity", 40.0)) + random.uniform(-1.2, 1.2)))
            twin["temperature"] = temp
            twin["humidity"] = round(humidity, 1)
            twin["status"] = "alert" if temp > 25 else "ok"
            event = {
                "twinId": twin_id,
                "telemetry": "currentTemperature",
                "value": temp,
                "humidity": twin["humidity"],
                "status": twin["status"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            events.append(event)
        self.telemetry_log.extend(events)
        self.telemetry_log = self.telemetry_log[-200:]
        return events
