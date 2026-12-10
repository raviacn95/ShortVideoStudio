---
name: share-video-phone
description: Make a phone-friendly copy of a finished video (under 30 MB) and publish it as a private claude.ai artifact so the user can watch on their phone via a link. Use when the user asks for a link to watch a created video, or when SendUserFile says the file exceeds the upload limit.
---

# Share a video to the phone

1. Compress (720p, mono, ~900 kbps; a 4-min film is ~20 MB):
   `ffmpeg -y -i final.mp4 -vf scale=1280:-2 -c:v libx264 -preset slow -crf 28 -maxrate 900k -bufsize 1800k -pix_fmt yuv420p -c:a aac -b:a 80k -ac 1 -movflags +faststart share/video_phone.mp4`
   Per-file artifact limit is 32 MiB; the phone upload limit is 30 MB. Longer films: lower `-maxrate` (e.g. 600k) or crop to 540p.
2. `share/index.html` = a tiny page with `<video controls playsinline preload="metadata" src="video_phone.mp4">` and a title.
3. Publish with `publish_files` (index.html + the mp4, title, icon). To update, republish with the same `slug` and `base_version`.
4. The artifact is private to the owner; they open the link signed in to claude.ai on the phone. Say so, and that Claude cannot make it public.
5. Do not publish anything the user did not ask to share; nothing goes to Instagram or YouTube without an explicit yes.
