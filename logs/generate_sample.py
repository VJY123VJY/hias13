import requests
import time
import uuid

BASE_URL = "http://localhost:8001"

def post_event(data):
    try:
        resp = requests.post(f"{BASE_URL}/events", json=data)
        if resp.status_code == 200:
            print(f"OK: {data.get('event_type')} | {data.get('trace_id')}")
        else:
            print(f"ERR: {resp.status_code} | {resp.text}")
    except Exception as e:
        print(f"FAILED: {e}")

def generate_20_events():
    print("Generating 20-event truth layer proof...")
    
    # 1-5: Access Requests (DEVICE Source)
    for i in range(1, 6):
        trace_id = f"tr-{100+i}"
        post_event({
            "trace_id": trace_id,
            "user_id": f"user_{i}",
            "method": "RFID" if i % 2 == 0 else "FACE",
            "decision": "N/A",
            "event_type": "ACCESS_REQUESTED"
        })
        time.sleep(0.1)

    # 6-10: Controller Decisions (CONTROLLER Source)
    for i in range(1, 6):
        trace_id = f"tr-{100+i}"
        post_event({
            "trace_id": trace_id,
            "user_id": f"user_{i}",
            "method": "RFID" if i % 2 == 0 else "FACE",
            "decision": "ALLOW" if i != 3 else "DENY",
            "source": "CONTROLLER",
            "event_type": "DECISION_MADE"
        })
        time.sleep(0.1)

    # 11-15: Relay Executions (Phase 3)
    for i in range(1, 6):
        trace_id = f"tr-{100+i}"
        post_event({
            "trace_id": trace_id,
            "user_id": f"user_{i}",
            "method": "SYSTEM",
            "decision": "N/A",
            "source": "DEVICE",
            "device_id": "relay-01",
            "event_type": "RELAY_TRIGGERED" if i != 3 else "RELAY_NOT_TRIGGERED"
        })
        time.sleep(0.1)

    # 16-18: Failures (Phase 6)
    post_event({
        "trace_id": "tr-999",
        "user_id": "unknown",
        "method": "RFID",
        "decision": "DENY",
        "event_type": "UNKNOWN_USER_DENIED"
    })
    
    post_event({
        "trace_id": "tr-888",
        "user_id": "user_1",
        "method": "FACE",
        "decision": "DENY",
        "event_type": "DUPLICATE_REJECTED",
        "payload": {"reason": "anti-passback"}
    })

    # Intentional Schema Break to test wrapping (Phase 1)
    post_event({
        "wrong_field": "invalid",
        "event_type": "CORRUPT_DATA"
    })

    # 19-20: Manual Overrides
    post_event({
        "trace_id": "tr-manual-01",
        "user_id": "admin",
        "method": "MANUAL",
        "decision": "ALLOW",
        "source": "MANUAL",
        "event_type": "OVERRIDE_EVENT"
    })
    
    post_event({
        "trace_id": "tr-manual-02",
        "user_id": "admin",
        "method": "MANUAL",
        "decision": "ALLOW",
        "source": "MANUAL",
        "event_type": "RELAY_TRIGGERED",
        "device_id": "relay-01"
    })

if __name__ == "__main__":
    generate_20_events()
