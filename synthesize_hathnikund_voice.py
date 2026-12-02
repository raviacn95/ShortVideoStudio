"""
synthesize_hathnikund_voice.py — Crime-Reporting Investigative Hindi Narration (11 Beats)
======================================================================================
Case: Hathnikund Barrage Case (Uttarakhand & Uttar Pradesh, Sep 2025 - May 2026)
Style: Cold-open forensic anomaly hook -> chronological backtrack -> digital trail ->
       canal search dead-end -> 7-month FSL DNA breakthrough -> seamless loop.
Guardrails: Zero graphic detail, zero victim faces, explicit legal hedging for sub-judice trial.
"""
import asyncio
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from short_video_pipeline.voice.indic_dramatic_prosody_engine import indic_voice_engine

HATHNIKUND_BEATS = [
    ("beat_01", "सोलह अक्टूबर को हथिनीकुंड बैराज के पानी में एक अज्ञात शव मिला। चेहरा पहचान से बाहर था। लेकिन सात महीने बाद फॉरेंसिक लैब की एक रिपोर्ट ने दो राज्यों का सबसे उलझा केस खोल दिया।", "fast_hook"),
    ("beat_02", "इस जांच की पहली कड़ी सात सितंबर दो हज़ार पच्चीस को देहरादून के विकासनगर से जुड़ी, जब बाईस साल की रिया कश्यप अचानक लापता हो गई।", "authoritative_punchy"),
    ("beat_03", "रिया के पिता गोपाल कश्यप ने पुलिस में गुमशुदगी दर्ज कराई और धकरानी गांव के शाहबाज़ पर पहले से परेशान करने का आरोप लगाया।", "deep_tension"),
    ("beat_04", "अब पुलिस ने दो बड़े डिजिटल सबूत खंगालने शुरू किए — मोबाइल कॉल डिटेल रिकॉर्ड और सड़कों के सीसीटीवी कैमरे।", "fast_hook"),
    ("beat_05", "डिजिटल ट्रैकिंग सीधे शाहबाज़ तक पहुंची। गिरफ्तारी के बाद पुलिस का कहना है कि उसने कुल्हाल इलाके में गला घोंटने का दावा किया।", "deep_tension"),
    ("beat_06", "पुलिस के मुताबिक इसमें उसका साथी फैज़ान और एक नाबालिग भी शामिल थे, और आरोप है कि शव शक्ति नहर में फेंका गया। हालांकि अदालत में अभी ट्रायल बाकी है।", "authoritative_punchy"),
    ("beat_07", "गोताखोरों ने शक्ति नहर को कई दिनों तक खंगाला, लेकिन नहर खाली रही। सिर्फ मौके के पास एक दुपट्टा और कथित मोटरसाइकिल ज़ब्त की गई।", "deep_tension"),
    ("beat_08", "नहर से निकलकर यमुना की धारा सहारनपुर के हथिनीकुंड बैराज तक आती है — और सोलह अक्टूबर को वहीं एक अज्ञात शव बरामद हुआ।", "authoritative_punchy"),
    ("beat_09", "कड़ी पहचान असंभव थी। ऐसे में सवाल उठा कि क्या उत्तर प्रदेश में मिला शव उत्तराखंड की उसी लापता बेटी का है? सच जानने का एक ही वैज्ञानिक रास्ता बचा — डीएनए जांच।", "deep_tension"),
    ("beat_10", "माता-पिता के सैंपल फॉरेंसिक साइंस लैब भेजे गए। सात महीने बाद मई दो हज़ार छब्बीस में डीएनए मैच कन्फर्म हुआ — और इसी रिपोर्ट ने जमानत के विरोध को मज़बूत किया।", "authoritative_punchy"),
    ("beat_11", "नहर के पानी ने सात महीने तक राज़ छिपाए रखा, लेकिन डीएनए ने हर शक की परत खोल दी — और बैराज पर मिला वह अज्ञात शव बन गया सबसे बड़ा सबूत।", "deep_tension"),
]


async def main():
    out_dir = Path("assets/crime_hathnikund/audio")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n{'='*72}\n🎙️ Synthesizing Crime-Reporting Hook & Narration: Hathnikund Case\n{'='*72}")
    for b_id, text, mode in HATHNIKUND_BEATS:
        mp3_out = out_dir / f"{b_id}.mp3"
        wav_tmp = out_dir / f"{b_id}_cine.wav"
        await indic_voice_engine.synthesize_cinematic_voice(
            text=text,
            output_path=wav_tmp,
            voice_mode=mode,
            preferred_provider="indic_free",
            voice_name="hi-IN-MadhurNeural",
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(wav_tmp), "-c:a", "libmp3lame", "-b:a", "192k", str(mp3_out)
        ], check=True)
        if wav_tmp.exists():
            wav_tmp.unlink()
        print(f"  ✓ {b_id}.mp3 [{mode}] ({mp3_out.stat().st_size:,} bytes)")
        await asyncio.sleep(0.25)

    print("\n🎉 All 11 Crime-Reporting narration beats synthesized!")


if __name__ == "__main__":
    asyncio.run(main())
