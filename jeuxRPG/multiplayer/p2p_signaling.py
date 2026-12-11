import json
import threading
import time
from collections import defaultdict, deque


class P2PSignalingBroker:
    def __init__(
        self, clock=None, message_ttl=45, max_pending=128, max_message_bytes=16384
    ):
        self.clock = clock or time.time
        self.message_ttl = message_ttl
        self.max_pending = max_pending
        self.max_message_bytes = max_message_bytes
        self._queues = defaultdict(deque)
        self._lock = threading.Lock()
        self._closed = False

    def _validate(self, message):
        if not isinstance(message, dict) or message.get("type") not in {
            "offer",
            "answer",
            "ice",
        }:
            raise ValueError("Type de signalisation inconnu.")
        if message["type"] in {"offer", "answer"}:
            description = message.get("description")
            if (
                not isinstance(description, dict)
                or description.get("type") != message["type"]
                or not isinstance(description.get("sdp"), str)
                or not 1 <= len(description["sdp"]) <= 12000
            ):
                raise ValueError("Description WebRTC invalide.")
            normalized = {
                "type": message["type"],
                "description": {
                    "type": description["type"],
                    "sdp": description["sdp"],
                },
            }
        else:
            candidate = message.get("candidate")
            if (
                not isinstance(candidate, dict)
                or not isinstance(candidate.get("candidate"), str)
                or not 1 <= len(candidate["candidate"]) <= 4096
            ):
                raise ValueError("Candidat ICE invalide.")
            normalized = {
                "type": "ice",
                "candidate": {
                    key: candidate[key]
                    for key in (
                        "candidate",
                        "sdpMid",
                        "sdpMLineIndex",
                        "usernameFragment",
                    )
                    if key in candidate
                },
            }
        size = len(
            json.dumps(normalized, separators=(",", ":"), ensure_ascii=False).encode(
                "utf-8"
            )
        )
        if size > self.max_message_bytes:
            raise ValueError("Message de signalisation trop volumineux.")
        return normalized

    def _prune(self, queue, now):
        while queue and now - queue[0]["created_at"] > self.message_ttl:
            queue.popleft()

    def publish(self, session_id, sender_id, recipient_id, message):
        if not all(
            isinstance(value, str) and value
            for value in (session_id, sender_id, recipient_id)
        ):
            raise ValueError("Identifiants de signalisation invalides.")
        if sender_id == recipient_id:
            raise ValueError("Un pair ne peut pas se signaler lui-même.")
        normalized = self._validate(message)
        now = self.clock()
        with self._lock:
            if self._closed:
                raise RuntimeError("Signalisation arrêtée.")
            queue = self._queues[(session_id, recipient_id)]
            self._prune(queue, now)
            if len(queue) >= self.max_pending:
                raise OverflowError("Boîte de signalisation pleine.")
            queue.append(
                {
                    "session_id": session_id,
                    "from_player_id": sender_id,
                    "message": normalized,
                    "created_at": now,
                }
            )

    def poll(self, session_id, recipient_id):
        now = self.clock()
        with self._lock:
            if self._closed:
                return []
            key = (session_id, recipient_id)
            queue = self._queues.get(key)
            if queue is None:
                return []
            self._prune(queue, now)
            messages = list(queue)
            queue.clear()
            self._queues.pop(key, None)
            return [
                {
                    "session_id": item["session_id"],
                    "from_player_id": item["from_player_id"],
                    "message": item["message"],
                }
                for item in messages
            ]

    def close(self):
        with self._lock:
            self._closed = True
            self._queues.clear()
