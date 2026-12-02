# Publish facts (read 2026-10-09)

Sources: Content Publishing (updated 2026-06-30), IG User Media (updated 2026-08-12), Refresh Access Token (updated 2025-07-17).

- Login used: Instagram API with Instagram Login. Host `graph.instagram.com`. Token: Instagram user token. Permissions: `instagram_business_basic`, `instagram_business_content_publish`. No Facebook Page. Examples on that guide use `v25.0`.
- Facebook Login is the other path. Host `graph.facebook.com`, token is a Page token, permissions `instagram_basic`, `instagram_content_publish`, `pages_read_engagement`. Media reference samples use `v26.0`. Resumable upload exists only on this path (`upload_type=resumable`, then `POST https://rupload.facebook.com/ig-api-upload/v26.0/{container}` with `Authorization: OAuth`, headers `offset` and `file_size`).
- Reel container: `POST /{ig-user-id}/media` with `media_type=REELS`, public `video_url`, `caption`, `share_to_feed`, `cover_url`, and `is_ai_generated=true` (both login types). Instagram Login has no resumable upload, so the file must be on a public URL. This repo stubs that URL and does not pick a storage vendor.
- Publish: poll `GET /{container}?fields=status_code` once a minute, at most 5 minutes. Values: `IN_PROGRESS`, `FINISHED`, `ERROR`, `EXPIRED` (24h), `PUBLISHED`. Then `POST /{ig-user-id}/media_publish` with `creation_id`. Success body is `{"id": media id}`.
- Rate limit: 100 API-published posts per Instagram account in a moving 24h, enforced on `media_publish`. Carousel limits section also says 50 posts per 24h. Containers: expire in 24h, 400 creates per 24h. Local cap in `configs/publish.yaml` is 2/day.
- Long-lived Instagram user token lasts 60 days. Refresh only if it is at least 24h old, unexpired, and has `instagram_business_basic`: `GET https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token`. Response includes `expires_in` seconds. No native Instagram schedule field; queue is local.
