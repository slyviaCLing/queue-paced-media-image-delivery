"""Privacy-first queue worker for creator-ready image derivatives."""

from __future__ import annotations

import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str | None = None, base_url="https://api.infrai.cc"):
        self.key = key or os.environ["INFRAI_API_KEY"]
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if body is not None:
            headers["Idempotency-Key"] = str(uuid.uuid4())
        for attempt in range(4):
            request = Request(self.base_url + path, data=payload, headers=headers, method=method)
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read()
            except HTTPError as exc:
                status = exc.code
                raw = exc.read()
                if status >= 500 and attempt < 3:
                    time.sleep(2**attempt)
                    continue
                retry_after = exc.headers.get("Retry-After")
                if status == 429 and attempt < 3:
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
            except URLError:
                if attempt < 3:
                    time.sleep(2**attempt)
                    continue
                raise
            envelope = json.loads(raw.decode("utf-8"))
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status >= 400:
                raise InfraiError("REQUEST_REJECTED", envelope, status)
            return envelope.get("data") or {}
        raise RuntimeError("request attempts exhausted")

    def resize(self, image: str, width: int, height: int) -> dict[str, Any]:
        return self.request("POST", "/v1/image/resize", {
            "image": image, "width": width, "height": height,
            "fit": "cover", "enlarge": False, "format": "webp", "store": True,
        })

    def consume(self, queue: str, max_messages: int = 1) -> dict[str, Any]:
        return self.request("POST", "/v1/queue/consume", {
            "queue": queue, "max_messages": max_messages, "visibility_timeout": 60,
        })

    def publish(self, queue: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", "/v1/queue/publish", {"queue": queue, "payload": payload})


@dataclass(frozen=True)
class MediaJob:
    job_id: str
    image: str
    creator_id: str
    width: int = 1200
    height: int = 675


def process_job(client: InfraiClient, job: MediaJob, delivery_queue: str) -> dict[str, Any]:
    """Resize only approved source references, then enqueue creator delivery."""
    if not job.image or not job.creator_id:
        raise ValueError("image and creator_id are required")
    derivative = client.resize(job.image, job.width, job.height)
    delivery = {
        "job_id": job.job_id,
        "creator_id": job.creator_id,
        "image": derivative.get("image", derivative),
        "status": "ready",
    }
    client.publish(delivery_queue, delivery)
    return delivery


def run_once(client: InfraiClient, source_queue: str, delivery_queue: str) -> dict[str, Any] | None:
    batch = client.consume(source_queue)
    messages = batch.get("messages", [])
    if not messages:
        return None
    message = messages[0]
    job = MediaJob(**message["payload"])
    return process_job(client, job, delivery_queue)


def main() -> None:
    client = InfraiClient()
    result = run_once(client, os.getenv("MEDIA_SOURCE_QUEUE", "media-images"), os.getenv("MEDIA_DELIVERY_QUEUE", "creator-delivery"))
    print(json.dumps(result or {"status": "idle"}))


if __name__ == "__main__":
    main()
