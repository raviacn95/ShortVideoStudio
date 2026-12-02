from __future__ import annotations

from studio.publish.graph import IgError


class MockInsights:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.rate_once = False
        self.values = {
            "views": 100.0,
            "reach": 80.0,
            "likes": 10.0,
            "comments": 2.0,
            "shares": 5.0,
            "saves": 4.0,
            "avg_watch_time": 3.2,
            "followers": 1000.0,
        }

    def metrics(self, media_id: str) -> dict[str, float]:
        self.calls.append(media_id)
        if self.rate_once:
            self.rate_once = False
            raise IgError("instagram rate limit", rate_limit=True)
        return dict(self.values)


class Holder:
    client: MockInsights = MockInsights()

    def reset(self) -> MockInsights:
        self.client = MockInsights()
        return self.client


holder = Holder()
