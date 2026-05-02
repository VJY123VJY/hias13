import json
import hashlib
import os
import time
import asyncio
from typing import Dict, Any, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "logs_data", "events.jsonl")

class LogStorage:
    def __init__(self):
        os.makedirs(os.path.join(BASE_DIR, "logs_data"), exist_ok=True)
        self.listeners: List[asyncio.Queue] = []
        self.last_hash = "0" * 64
        self.total_events = 0
        self.last_event_timestamp = 0
        self._init_storage()

    def _init_storage(self):
        """Load state from existing log file to ensure continuity."""
        if not os.path.exists(LOG_FILE):
            genesis_data = {"message": "System init", "type": "genesis", "source": "SYSTEM", "timestamp": time.time()}
            self.append_event(genesis_data, event_type="GENESIS")
        else:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        try:
                            last_log = json.loads(line)
                            self.last_hash = last_log["hash"]
                            self.last_event_timestamp = last_log["timestamp"]
                            self.total_events += 1
                        except Exception:
                            continue

    def append_event(self, event_data: Dict[str, Any], event_type: str = "GENERIC_EVENT"):
        """
        Append-only storage with hash chaining.
        """
        # Use provided timestamp or current time
        timestamp = event_data.get("timestamp", time.time())

        # Data to be hashed (excluding the hash itself)
        log_entry_pre = {
            "event_type": event_type,
            "timestamp": timestamp,
            "data": event_data,
            "prev_hash": self.last_hash
        }

        # Ensure consistent JSON representation for hashing
        event_json = json.dumps(log_entry_pre, sort_keys=True)
        
        # Calculate cryptographic hash
        combined = f"{self.last_hash}{event_json}"
        current_hash = hashlib.sha256(combined.encode('utf-8')).hexdigest()
        
        # Final log entry
        log_entry = log_entry_pre.copy()
        log_entry["hash"] = current_hash

        # Atomic append to file
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(log_entry) + "\n")

        # Update in-memory state
        self.last_hash = current_hash
        self.total_events += 1
        self.last_event_timestamp = timestamp

        # Emit to SSE listeners
        self._notify_listeners(log_entry)

        return log_entry

    def verify_integrity(self):
        """Verify the immutable hash chain of the entire log file."""
        if not os.path.exists(LOG_FILE):
            return True, "No log file found"

        calculated_prev_hash = "0" * 64
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    return False, f"Invalid JSON at line {line_num + 1}"

                # Check prev_hash link
                if event["prev_hash"] != calculated_prev_hash:
                    return False, f"Chain broken at line {line_num + 1}: hash link mismatch"

                # Re-verify current hash
                temp_entry = {
                    "event_type": event.get("event_type", "GENERIC_EVENT"),
                    "timestamp": event["timestamp"],
                    "data": event["data"],
                    "prev_hash": event["prev_hash"]
                }
                event_json = json.dumps(temp_entry, sort_keys=True)
                current_hash = hashlib.sha256(f"{event['prev_hash']}{event_json}".encode('utf-8')).hexdigest()

                if event["hash"] != current_hash:
                    return False, f"Integrity failure at line {line_num + 1}: hash mismatch"

                calculated_prev_hash = current_hash

        return True, "Integrity verified: all hashes match chain"

    def get_health(self):
        integrity_ok, message = self.verify_integrity()
        return {
            "last_event_timestamp": self.last_event_timestamp,
            "total_events": self.total_events,
            "system_status": "HEALTHY" if integrity_ok else "CORRUPTED",
            "integrity_message": message,
            "last_hash": self.last_hash
        }

    async def subscribe(self):
        """Generator for SSE events."""
        queue = asyncio.Queue()
        self.listeners.append(queue)
        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            if queue in self.listeners:
                self.listeners.remove(queue)

    def _notify_listeners(self, event):
        for queue in self.listeners:
            queue.put_nowait(event)

# Singleton instance
storage = LogStorage()
