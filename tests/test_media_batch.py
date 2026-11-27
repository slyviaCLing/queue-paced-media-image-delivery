from media_batch import MediaJob, process_job


class FakeClient:
    def __init__(self):
        self.published = []

    def resize(self, image, width, height):
        assert (image, width, height) == ("asset-17", 1200, 675)
        return {"image": "derived-17"}

    def publish(self, queue, payload):
        self.published.append((queue, payload))


def test_ready_derivative_is_delivered_to_creator_queue():
    client = FakeClient()
    result = process_job(client, MediaJob("job-17", "asset-17", "creator-4"), "creator-delivery")

    assert result == {
        "job_id": "job-17",
        "creator_id": "creator-4",
        "image": "derived-17",
        "status": "ready",
    }
    assert client.published == [("creator-delivery", result)]
