# Insights facts (read 2026-10-09)

Source: Instagram Media Insights and the Insights guide, Instagram API with Instagram Login.

- Host `graph.instagram.com`. Endpoint `GET /{ig-media-id}/insights`. Permissions: `instagram_business_basic` and `instagram_business_manage_insights`. Token is an Instagram user token. Same login as publish (`v25.0`).
- Reels metrics used: `views` (plays), `reach`, `likes`, `comments`, `shares`, `saved` (saves), `ig_reels_avg_watch_time` (average watch time). `likes`, `views`, and `comments` are organic only.
- Media insights `period` is always `lifetime` and cannot be changed. Our 24h, 72h, and 7d rows are fetch times, not API periods.
- Data used for metrics can be delayed up to 48 hours. Missing data comes back as an empty set, not 0. Metrics are stored for up to 2 years.
- Insights webhooks are not available on Instagram Login. `total_likes` / `total_views` (ads included) are Facebook Login only, so this path does not use them.
