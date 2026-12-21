# Digital Twins Practice POC

**GitHub repository:** [https://github.com/bk199012/digital-twins-poc](https://github.com/bk199012/digital-twins-poc)

> This URL will work after you create the GitHub repo named `digital-twins-poc` under account `bk199012` and push this project.

## Description of the POC

This is a small **practice Proof of Concept** for Digital Twins, based on *Digital Twins note.odt*.

The note covers **DTDL** (Digital Twin Definition Language) and Azure Digital Twins APIs: models, twins, relationships, JSON Patch updates, SQL-like queries, and commands. This POC implements those same concepts **locally**, so you can practice without an Azure Digital Twins instance.

It simulates a small **HQ Office** as a live twin graph:

**Building → Floor → Room → Thermostat**

- DTDL models define structure (properties, telemetry, commands, relationships)
- Twins are instances of those models (building, floors, rooms, thermostats)
- Relationships connect twins (`contains`)
- Thermostats emit live temperature telemetry
- A query finds hot twins: `SELECT * FROM digitaltwins WHERE temperature > 25`
- A `reset` command returns a thermostat to 22°C

A simple web dashboard at `http://127.0.0.1:8000` shows the graph, alerts, query results, and twin details.

## What it maps from the note

| Note concept | In this POC |
| --- | --- |
| DTDL Interface / Property / Telemetry / Command / Relationship | `models/*.json` |
| Create models | Loaded at startup from `models/` |
| Create twins | Seeded building graph + `PUT /api/twins/{id}` |
| Patch properties | `PATCH /api/twins/{id}` |
| Query | `POST /api/query` with `SELECT * FROM digitaltwins WHERE temperature > 25` |
| Relationships | Building → Floor → Room → Thermostat (`contains`) |
| Command `reset` | `POST /api/twins/{id}/commands/reset` |

## Run

```powershell
cd "D:\DigitalTwins POC"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Sample graph

- Building: `hq-building`
- Floors: `floor-1`, `floor-2`
- Rooms: Lobby, IoT Lab, Conference, Server Room
- Each room has a thermostat with live temperature drift

Thermostats with **temperature > 25** show as `alert`. Use **Invoke reset command** to set a thermostat back to 22°C.

## Next step (real Azure)

The note’s Azure path is the same operations against an Azure Digital Twins instance (`DigitalTwinsClient` + `DefaultAzureCredential`). This POC is the local practice layer first.
