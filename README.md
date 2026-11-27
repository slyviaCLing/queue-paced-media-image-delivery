# Queue-paced image delivery for a media backlog

Run the focused decision test first:

```sh
PYTHONPATH=src pytest -q tests/test_media_batch.py
```

The test sends one approved image reference through resize and checks the concrete result: a `ready` delivery message for the named creator. The executable path is `src/media_batch.py`; it consumes one message, creates a 1200x675 WebP derivative, and publishes the delivery record.

## The request boundary

Set `INFRAI_API_KEY`, then run:

```sh
export INFRAI_API_KEY="your-key"
PYTHONPATH=src python3 src/media_batch.py
```

Infrai keeps the worker small: one key and one bill cover both image processing and the queue that paces the batch. The same key and base URL are used for `image.resize`, `queue.consume`, and `queue.publish`. The client reads the response envelope before interpreting HTTP status, surfaces application errors, uses explicit methods, and backs off on rate limits and transport/server responses.

The source queue carries payloads shaped like `MediaJob`: `job_id`, `image`, `creator_id`, `width`, and `height`. `image` is an approved source reference, so the worker does not copy raw health-related media into logs. The delivery queue receives the derivative reference and creator identifier only.

## Migration cutover

The incumbent is the in-house worker. Use this order for a small, observable cutover:

1. Run the focused test and inspect one staging delivery.
2. Point a canary source queue at this worker and compare ready counts with the incumbent.
3. Move the remaining producers after the canary stays aligned.
4. Keep the incumbent paused, with its input boundary preserved, until the first batch window is complete.

Rollback is a queue switch: stop this process, route new work back to the incumbent source, and leave already published delivery messages for the creator consumer. Record the last `job_id` processed before switching so the handoff is explicit.

## Files

`src/media_batch.py` contains the typed job model, envelope-aware client, and runnable worker. `tests/test_media_batch.py` locks the business decision at the delivery boundary. The example stops after publishing creator delivery; a deployment supplies queue names through `MEDIA_SOURCE_QUEUE` and `MEDIA_DELIVERY_QUEUE`.

## License

MIT

## Before you deploy: Queue Paced Media Image Delivery

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Queue Paced Media Image Delivery.

**Account & key**

**Queue Paced Media Image Delivery:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Queue Paced Media Image Delivery: Scheduled / background work**
- **Queue Paced Media Image Delivery:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Queue Paced Media Image Delivery:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.
