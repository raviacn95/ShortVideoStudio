from __future__ import annotations

from pathlib import Path


class MockClient:
    def __init__(self) -> None:
        self.writes: list[str] = []
        self.reads: list[str] = []
        self.status_of: dict[str, str] = {}
        self.media_of: dict[str, str] = {}
        self.seq = 0
        self.drop_after_publish = False
        self.force_status = ""

    def create_reel(self, video: Path, cover: Path, caption: str, video_url: str = "", cover_url: str = "") -> str:
        self.writes.append("create_container")
        self.seq += 1
        cid = f"container-{self.seq}"
        self.status_of[cid] = "FINISHED"
        return cid

    def poll(self, container_id: str) -> str:
        self.reads.append("status_code")
        if self.force_status:
            return self.force_status
        return self.status_of.get(container_id, "FINISHED")

    def status(self, container_id: str) -> str:
        self.reads.append("status_code")
        return self.status_of.get(container_id, "")

    def media_publish(self, container_id: str) -> str:
        self.writes.append("media_publish")
        media_id = f"media-{self.seq}"
        self.media_of[container_id] = media_id
        self.status_of[container_id] = "PUBLISHED"
        if self.drop_after_publish:
            self.drop_after_publish = False
            raise TimeoutError("dropped after media_publish")
        return media_id

    def find_media(self, container_id: str) -> str:
        self.reads.append("list_recent")
        media_id = self.media_of.get(container_id)
        if not media_id:
            raise RuntimeError("no recent media")
        return media_id

    def permalink(self, media_id: str) -> str:
        self.reads.append("permalink")
        return f"https://www.instagram.com/reel/{media_id}/"

    def comment(self, media_id: str, message: str) -> None:
        self.writes.append("comment")


class Holder:
    client: MockClient = MockClient()

    def reset(self) -> MockClient:
        self.client = MockClient()
        return self.client


holder = Holder()
