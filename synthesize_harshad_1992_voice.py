"""Strict Rv Audio for the 1992 securities-scam episode. Public record only. No method."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from short_video_pipeline.voice.indian_voice_engine import build_indian_voice_track, get_vocal_eq_chain

BEATS = [
    ("beat_01", "तेईस अप्रैल उन्नीस सौ बानवे — बॉम्बे स्टॉक एक्सचेंज का सेंसेक्स एक झटके में टूट गया। अख़बार ने एक दलाल का नाम छापा, हर्षद मेहता, और पूरे दलाल स्ट्रीट ने सांस रोक ली।"),
    ("beat_02", "इससे पहले हर्षद मेहता दलाल स्ट्रीट का सबसे चमकता नाम था। रिपोर्ट्स कहती हैं कि कुछ शेयरों के दाम महीनों में कई गुना उछले।"),
    ("beat_03", "बैंकों के बीच पैसा उधार देने का एक पुराना बाज़ार था। आरोप लगा कि इसी रास्ते से भारी रकम शेयरों में लगाई गई। कैसे, यह अदालत का सवाल रहा।"),
    ("beat_04", "तेईस अप्रैल को टाइम्स ऑफ इंडिया में सुचेता दलाल की रिपोर्ट छपी। दावा था कि स्टेट बैंक की रकम एक दलाल के जरिए शेयर बाज़ार में घुसी।"),
    ("beat_05", "आरोप था कि कई बैंक रसीदें असली नहीं थीं। भारतीय रिज़र्व बैंक और वित्त मंत्रालय ने जांच के आदेश दिए।"),
    ("beat_06", "सेंसेक्स गिरा। छोटे निवेशकों के पैसे फंसे। रिपोर्टों में आंकड़ा करीब चार हज़ार करोड़ तक बताया गया — यह अनुमान है, अंतिम फैसला नहीं।"),
    ("beat_07", "जून उन्नीस सौ बानवे में हर्षद मेहता गिरफ्तार हुए। सी-बी-आई ने कई बैंकों और दलालों की फ़ाइलें खोलीं।"),
    ("beat_08", "उन्होंने संसद की एक कमेटी के सामने बयान दिया। आरोपों का एक हिस्सा सार्वजनिक बयानों में आया, और कई नामों पर विवाद बना रहा।"),
    ("beat_09", "अदालतों में दर्जनों केस चले। कुछ बैंक अधिकारियों पर भी आरोप लगे। सज़ा और बरी दोनों हुए — एक लाइन में पूरा फैसला नहीं।"),
    ("beat_10", "इकतीस दिसंबर दो हज़ार एक को हर्षद मेहता की मौत हिरासत में हुई। कई मुकदमे उस दिन भी अधूरे थे।"),
    ("beat_11", "सेंसेक्स की वह गिरावट आज भी दलाल स्ट्रीट की चेतावनी है — जब कागज़ पर भरोसा टूटा, तो पूरा बाज़ार एक साथ गिरा।"),
]


def main() -> None:
    audio_dir = Path("assets/crime_harshad_1992/audio")
    work_dir = audio_dir / "rv_audio_work"
    audio_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)
    texts = [t for _, t in BEATS]
    summary = build_indian_voice_track(
        texts, work_dir, voice_key="rv_audio", style="hrithik_baritone",
        engine="auto", strict_rv_only=True, target_min_duration_s=82.0, target_max_duration_s=101.0,
    )
    eq = f"{get_vocal_eq_chain('hrithik_baritone')},loudnorm=I=-14.0:TP=-1.5:LRA=8"

    def _encode(item: tuple[int, str]) -> tuple[int, str, float]:
        idx, b_id = item
        out_mp3 = audio_dir / f"{b_id}.mp3"
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(work_dir / f"beat_{idx:02d}_master.wav"),
             "-af", eq, "-ar", "48000", "-ac", "2", "-c:a", "libmp3lame", "-b:a", "192k", str(out_mp3)],
            check=True,
        )
        return idx, b_id, float(summary["beat_durations_s"][idx])

    items = [(i, b_id) for i, (b_id, _) in enumerate(BEATS)]
    with ThreadPoolExecutor(max_workers=len(BEATS)) as pool:
        for idx, b_id, dur in sorted(pool.map(_encode, items), key=lambda x: x[0]):
            print(f"  {b_id}.mp3 {dur:.2f}s")
    shutil.copy2(summary["captions_ass"], audio_dir / "harshad_1992_captions.ass")
    print(f"Done {summary['total_duration_s']:.2f}s strict_rv_only=True")


if __name__ == "__main__":
    main()
