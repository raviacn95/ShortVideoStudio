import asyncio
from pathlib import Path
import subprocess
import edge_tts

SCRIPTS = {
    "wings": {
        "title": "Why fuel is stored in airplane wings (Hindi)",
        "voice": "hi-IN-MadhurNeural",
        "rate": "+6%",
        "beats": [
            ("wing_01_hook", "एक A380 विमान में 250 टन से भी ज़्यादा ईंधन होता है, और यह सारा ईंधन इसके पंखों में भरा जाता है—और यह सिर्फ जगह बचाने के लिए नहीं है।"),
            ("wing_02_hollow", "हवाई जहाज़ के पंख अंदर से खोखले होते हैं। इनके अंदर के बीम और रिब्स पूरी तरह सील होते हैं, यानी पंख खुद ही एक विशाल फ्यूल टैंक है। अलग से टैंक न होने से वज़न बचता है।"),
            ("wing_03_relief", "उड़ान के दौरान हवा का लिफ्ट पंखों को ऊपर मोड़ता है, जबकि ईंधन का वज़न उन्हें नीचे दबाता है। दोनों ताकतें एक-दूसरे को संतुलित कर देती हैं, जिसे विंग रिलीफ कहते हैं।"),
            ("wing_04_balance", "पंख विमान के सेंटर ऑफ ग्रेविटी के ठीक पास होते हैं, इसलिए ईंधन जलने पर भी संतुलन नहीं बिगड़ता। जरूरत पड़ने पर पंप्स ईंधन को टेल तक भेजकर बैलेंस बनाए रखते हैं।"),
            ("wing_05_safety", "साथ ही, पंख पैसेंजर केबिन से काफी दूर होते हैं। किसी इमरजेंसी में ईंधन का केबिन से दूर होना सबसे सुरक्षित होता है।"),
            ("wing_06_drain", "ज़्यादातर विमान पहले सेंटर टैंक का ईंधन खर्च करते हैं, ताकि पंखों में वज़न बना रहे और स्ट्रक्चर पर दबाव कम रहे।"),
            ("wing_07_coolant", "ईंधन एक बेहतरीन कूलेंट का काम भी करता है। गर्म इंजन ऑयल और हाइड्रॉलिक फ्लूइड जलने से पहले ईंधन के जरिए ही ठंडे किए जाते हैं।"),
            ("wing_08_freeze", "बाहर माइनस 56 डिग्री की ठंड में ईंधन का तापमान माइनस 47 के करीब पहुंच सकता है, इसलिए पायलट लगातार इसका टेम्परेचर मॉनिटर करते हैं।"),
            ("wing_09_outro", "रोज़मर्रा की मशीनों के ऐसे ही छिपे हुए साइंस के लिए हमें अभी फॉलो करें!"),
        ]
    },
    "windows": {
        "title": "Why airplane windows have holes (Hindi)",
        "voice": "hi-IN-MadhurNeural",
        "rate": "+6%",
        "beats": [
            ("win_01_hook", "हवाई जहाज़ की खिड़की में बना यह छोटा सा छेद चुपचाप आपकी जान बचा रहा है।"),
            ("win_02_panes", "विमान की खिड़की सिर्फ एक कांच की नहीं होती। इसमें तीन परतें होती हैं—आउटर, मिडिल और इनर।"),
            ("win_03_pressure", "35,000 फीट की ऊंचाई पर प्रेशराइज्ड केबिन खिड़की के हर स्क्वायर इंच पर लगभग 8 पाउंड का भारी दबाव डालता है।"),
            ("win_04_hole_load", "मिडिल पेन का यह छोटा सा छेद केबिन के दबाव को आउटर पेन तक जाने देता है, जिससे सारा मुख्य दबाव सबसे मजबूत बाहरी शीशा झेलता है।"),
            ("win_05_failsafe", "मिडिल पेन एक बैकअप है। अगर कभी बाहरी शीशे में दरार आ जाए, तो यह तुरंत पूरा दबाव खुद संभाल लेता है।"),
            ("win_06_scratch", "अंदर का प्लास्टिक शीशा सिर्फ एक स्क्रैच गार्ड है, ताकि यात्रियों के हाथ असली खिड़की को न छुएं।"),
            ("win_07_moisture", "यह छेद खिड़की की नमी को भी बाहर निकालता है ताकि धुंध न जमे। खिड़की पर जो बर्फ की छोटी सी बिंदी दिखती है, वह इसी छेद की वजह से होती है।"),
            ("win_08_comet", "और खिड़कियां गोल ही क्यों होती हैं? 1950 के दशक में कोमेट विमानों की चौकोर खिड़कियों के कोनों पर तनाव बढ़ा और विमान क्रैश हो गए।"),
            ("win_09_outro", "अगली बार जब आप उड़ान भरेंगे, तो खिड़की का यह छेद जरूर देखना। फॉलो करना न भूलें!"),
        ]
    },
    "birds": {
        "title": "Why birds don't get electrocuted (Hindi)",
        "voice": "hi-IN-MadhurNeural",
        "rate": "+6%",
        "beats": [
            ("bird_01_hook", "एक पक्षी एक लाख वोल्ट के तार पर बैठकर भी बिल्कुल सुरक्षित रहता है—लेकिन एक छोटी सी गलती उसकी जान ले सकती है।"),
            ("bird_02_voltage", "बिजली तभी बहती है जब दो पॉइंट्स के बीच वोल्टेज का अंतर हो, बिल्कुल वैसे ही जैसे पानी सिर्फ ढलान पर बहता है।"),
            ("bird_03_same_wire", "पक्षी के दोनों पैर एक ही तार पर होते हैं, इसलिए दोनों पर बराबर वोल्टेज होता है। कोई अंतर नहीं, तो कोई करंट नहीं।"),
            ("bird_04_resistance", "साथ ही, धातु का तार शरीर की तुलना में बिजली को बहुत आसानी से रास्ता देता है, इसलिए करंट तार में ही बहता रहता है।"),
            ("bird_05_ground", "पक्षी भले ही एक लाख वोल्ट पर हो, लेकिन जमीन से न जुड़े होने के कारण करंट का कोई सर्किट पूरा नहीं होता।"),
            ("bird_06_danger", "खतरा तब होता है जब कोई बड़ा पक्षी जैसे चील एक साथ दो तारों को या तार और खंभे को छू ले। इससे भयानक शॉर्ट सर्किट हो जाता है।"),
            ("bird_07_spacing", "इसीलिए बिजली कंपनियाँ तारों के बीच कम से कम डेढ़ मीटर की दूरी रखती हैं, ताकि किसी बड़े पक्षी के पंख दोनों तारों को न छू सकें।"),
            ("bird_08_linemen", "लाइनमैन भी इसी सिद्धांत का इस्तेमाल करते हैं। वे स्पेशल कंडक्टिव सूट पहनकर उड़ते हुए हेलीकॉप्टर से भी चालू लाइनों पर काम करते हैं।"),
            ("bird_09_outro", "साइंस के ऐसे ही दिलचस्प रहस्यों के लिए फॉलो करें, और इसे कभी खुद आजमाने की कोशिश न करें!"),
        ]
    }
}


async def generate_single_beat(voice: str, rate: str, text: str, out_wav: Path) -> Path:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    tmp_mp3 = out_wav.with_suffix(".tmp.mp3")
    comm = edge_tts.Communicate(text, voice, rate=rate)
    await comm.save(str(tmp_mp3))
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(tmp_mp3),
            "-af", "highpass=f=120,volume=1.2",
            "-ar", "44100", "-ac", "1",
            str(out_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    tmp_mp3.unlink(missing_ok=True)
    return out_wav


def mix_master_audio(beat_wavs: list[Path], music_bed: Path, out_master_wav: Path) -> Path:
    concat_list = out_master_wav.parent / "beats_concat.txt"
    silence_wav = out_master_wav.parent / "silence_015.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.15", str(silence_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    with open(concat_list, "w", encoding="utf-8") as f:
        for bw in beat_wavs:
            f.write(f"file '{bw.resolve().as_posix()}'\n")
            f.write(f"file '{silence_wav.resolve().as_posix()}'\n")

    clean_narration = out_master_wav.parent / "narration_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(clean_narration)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(clean_narration)],
        capture_output=True, text=True, check=True,
    )
    dur = float(res.stdout.strip())

    filter_complex = (
        f"[1:a]volume=0.12,atrim=0:{dur + 0.4},afade=t=in:ss=0:d=0.4,afade=t=out:st={dur}:d=0.5[bg];"
        f"[0:a][bg]amix=inputs=2:duration=first:dropout_transition=2,"
        f"loudnorm=I=-14:LRA=7:TP=-1.5[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(clean_narration),
            "-i", str(music_bed),
            "-filter_complex", filter_complex,
            "-map", "[aout]",
            "-ar", "44100",
            str(out_master_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return out_master_wav


async def process_one_video(vkey: str, data: dict):
    audio_dir = Path(f"out_parallel_videos/{vkey}/audio")
    audio_dir.mkdir(parents=True, exist_ok=True)
    voice = data["voice"]
    rate = data["rate"]
    beat_wavs = []

    print(f"\n[Audio] Synthesizing 9 Hindi beats for '{data['title']}'...")
    tasks = []
    for bid, text in data["beats"]:
        out_wav = audio_dir / f"{bid}.wav"
        tasks.append(generate_single_beat(voice, rate, text, out_wav))

    beat_wavs = await asyncio.gather(*tasks)
    for bw in beat_wavs:
        res = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(bw)],
            capture_output=True, text=True, check=True,
        )
        print(f"  ✓ {bw.name}: {float(res.stdout.strip()):.2f}s")

    master_wav = audio_dir / "final_master.wav"
    music_bed = Path("v7/music/Inspired.mp3")
    mix_master_audio(beat_wavs, music_bed, master_wav)
    print(f"[Audio Complete] Master audio ready for '{vkey}': {master_wav} ({master_wav.stat().st_size/1024:.1f} KB)")


async def main():
    print("="*75)
    print(" PARALLEL HINDI AUDIO GENERATION FOR 3 SCIENCE/ENGINEERING VIDEOS")
    print(" Voice: hi-IN-MadhurNeural | Rate: +6% | Mastered to -14 LUFS")
    print("="*75)
    await asyncio.gather(
        process_one_video("wings", SCRIPTS["wings"]),
        process_one_video("windows", SCRIPTS["windows"]),
        process_one_video("birds", SCRIPTS["birds"]),
    )
    print("\nAll 3 Hindi audio tracks generated and mastered in parallel!")


if __name__ == "__main__":
    asyncio.run(main())
