from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.twin_runtime import TwinRuntime

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"

runtime = TwinRuntime()
app = FastAPI(title="Digital Twins Practice POC", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class TwinCreate(BaseModel):
    twin: dict


class PatchBody(BaseModel):
    operations: list[dict]


class QueryBody(BaseModel):
    query: str


class RelationshipBody(BaseModel):
    relationshipId: str
    relationshipName: str
    targetId: str


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/models")
def list_models():
    return runtime.list_models()


@app.get("/api/twins")
def list_twins():
    return list(runtime.twins.values())


@app.get("/api/twins/{twin_id}")
def get_twin(twin_id: str):
    try:
        return runtime.get_twin(twin_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Twin not found")


@app.put("/api/twins/{twin_id}")
def create_twin(twin_id: str, body: TwinCreate):
    try:
        return runtime.create_twin(twin_id, body.twin)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.patch("/api/twins/{twin_id}")
def patch_twin(twin_id: str, body: PatchBody):
    try:
        return runtime.patch_twin(twin_id, body.operations)
    except KeyError:
        raise HTTPException(status_code=404, detail="Twin not found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/twins/{twin_id}/commands/{command}")
def invoke_command(twin_id: str, command: str):
    try:
        return runtime.invoke_command(twin_id, command)
    except KeyError:
        raise HTTPException(status_code=404, detail="Twin not found")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/twins/{source_id}/relationships/{relationship_id}")
def create_relationship(source_id: str, relationship_id: str, body: RelationshipBody):
    try:
        return runtime.create_relationship(
            source_id, relationship_id, body.relationshipName, body.targetId
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="Source or target twin not found")


@app.get("/api/relationships")
def list_relationships():
    return runtime.list_relationships()


@app.post("/api/query")
def query_twins(body: QueryBody):
    try:
        return {"value": runtime.query(body.query)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/graph")
def graph():
    return runtime.graph()


@app.post("/api/telemetry/tick")
def telemetry_tick():
    return {"events": runtime.tick_telemetry()}


@app.get("/api/telemetry")
def telemetry_log():
    return runtime.telemetry_log[-50:]
