from fastapi import FastAPI, Request, HTTPException
from sse_starlette.sse import EventSourceResponse
from logs.storage import storage
import json
import time
from pydantic import BaseModel, Field
from typing import Optional, Literal, Dict, Any

app = FastAPI(title="HIAS Truth Layer - Logging Service")

# ── Event Schema (Phase 1 & 2) ──────────────────────────────────────────────
class EventSchema(BaseModel):
    trace_id: str
    user_id: str
    method: Literal["FACE", "RFID", "MANUAL", "SYSTEM"]
    decision: Literal["ALLOW", "DENY", "N/A"]
    timestamp: float = Field(default_factory=time.time)
    source: Literal["CONTROLLER", "DEVICE", "MANUAL"]
    device_id: Optional[str] = "N/A"
    event_type: str = "GENERIC_EVENT"
    payload: Dict[str, Any] = {}

# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.post("/events")
async def capture_event(raw_data: Dict[str, Any]):
    """
    Phase 1, 2, 4, 6: Schema Enforcement, Source Attribution, Compatibility, Failures.
    """
    try:
        # Phase 2: Source Attribution Logic
        if "source" not in raw_data:
            if raw_data.get("method") in ["FACE", "RFID"]:
                raw_data["source"] = "DEVICE"
            elif raw_data.get("method") == "MANUAL":
                raw_data["source"] = "MANUAL"
            else:
                raw_data["source"] = "CONTROLLER"

        # Phase 4: Compatibility
        if raw_data.get("method") == "FACEE":
            raw_data["method"] = "FACE"
        if raw_data.get("method") == "RFID": # RFID is RFID, but ensure it's uppercase
            pass

        # Validate against schema
        event = EventSchema(**raw_data)
        
        e_type = raw_data.get("event_type", "SYSTEM_EVENT")
        
        stored = storage.append_event(event.dict(), event_type=e_type)
        return {"status": "success", "event_hash": stored["hash"]}

    except Exception as e:
        # Phase 1 & 6: failure event standardization
        failure_event = {
            "trace_id": raw_data.get("trace_id", "UNKNOWN"),
            "user_id": raw_data.get("user_id", "UNKNOWN"),
            "method": "SYSTEM",
            "decision": "DENY",
            "source": "CONTROLLER",
            "timestamp": time.time(),
            "error": str(e),
            "raw_input": raw_data
        }
        
        f_type = "INVALID_INPUT_FAILURE"
        if "trace_id" not in raw_data:
            f_type = "SCHEMA_VIOLATION"
        
        storage.append_event(failure_event, event_type=f_type)
        raise HTTPException(status_code=400, detail={"status": "error", "message": str(e)})

@app.get("/events/stream")
async def stream_events():
    """
    Phase 5: SSE Real-Time Validation.
    """
    async def event_generator():
        async for event in storage.subscribe():
            yield {"event": "message", "data": json.dumps(event)}

    return EventSourceResponse(event_generator())

@app.get("/logs/health")
async def health_check():
    return storage.get_health()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
