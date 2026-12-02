from __future__ import annotations

import asyncio
import re
from pathlib import Path
import subprocess
import edge_tts

# Audio configuration with SSML, natural prosody (+0% rate), and loop endings
SCRIPTS_DATA = {
    "wings": [
        ("wing_01_hook", "एक A380 विमान में <break time=\"200ms\"/> 250 टन से भी ज़्यादा ईंधन इसके पंखों में भरा जाता है—और यह कोई इत्तेफ़ाक नहीं है!"),
        ("wing_02_hollow", "विमान के पंख अंदर से पूरी तरह खोखले होते हैं। <break time=\"250ms\"/> भीतरी बीम्स और रिब्स को सील कर दिया जाता है—यानी पंख खुद ही एक विशाल फ्यूल टैंक है!"),
        ("wing_03_relief", "उड़ान के दौरान हवा का लिफ्ट पंखों को ऊपर की ओर मोड़ता है, <break time=\"200ms\"/> लेकिन ईंधन का भारी वज़न उन्हें नीचे दबाता है—इंजीनियर्स इसे विंग रिलीफ कहते हैं!"),
        ("wing_04_balance", "पंख सेंटर ऑफ ग्रेविटी के ठीक पास होते हैं। <break time=\"250ms\"/> ईंधन जलने पर भी विमान का संतुलन नहीं बिगड़ता, और टेल में फ्यूल शिफ्ट कर इसे बैलेंस किया जाता है।"),
        ("wing_05_safety", "पंख पैसेंजर केबिन से काफी दूरी पर होते हैं। <break time=\"250ms\"/> किसी भी आपातकालीन स्थिति में ईंधन का यात्रियों से दूर रहना सबसे सुरक्षित होता है।"),
        ("wing_06_drain", "ज़्यादातर एयरलाइनर सबसे पहले सेंटर टैंक का ईंधन खर्च करते हैं, <break time=\"250ms\"/> ताकि पंखों में वज़न ज़्यादा देर तक बना रहे और विंग्स पर स्ट्रेस कम हो।"),
        ("wing_07_coolant", "जेट फ्यूल इंजन के लिए कूलेंट का काम भी करता है— <break time=\"250ms\"/> गर्म इंजन ऑयल और हाइड्रॉलिक फ्लूइड इसी ईंधन के हीट एक्सचेंजर से ठंडे होते हैं।"),
        ("wing_08_freeze", "माइनस 56 डिग्री की ऊंचाई पर जेट ए-वन ईंधन का तापमान <break time=\"250ms\"/> माइनस 47 डिग्री के फ्रीजिंग पॉइंट तक पहुंच सकता है, जिस पर पायलट लगातार नज़र रखते हैं।"),
        ("wing_09_outro", "मशीनों के ऐसे ही छिपे हुए साइंस के लिए फॉलो करें— <break time=\"300ms\"/> और यही कारण है कि विमान का सारा ईंधन इसके पंखों में पैक किया जाता है!"),
    ],
    "windows": [
        ("win_01_hook", "हवाई जहाज़ की खिड़की में बना यह छोटा सा छेद <break time=\"250ms\"/> 35,000 फीट की ऊंचाई पर चुपचाप आपकी जान बचा रहा है!"),
        ("win_02_panes", "विमान की खिड़की में ऐक्रेलिक की तीन परतें होती हैं— <break time=\"250ms\"/> आउटर पेन, मिडिल पेन और इनर पेन। और यह नन्हा छेद बीच वाले शीशे में होता है।"),
        ("win_03_pressure", "उड़ान की ऊंचाई पर प्रेशराइज़्ड केबिन खिड़की पर <break time=\"300ms\"/> आठ पी-एस-आई का भारी दबाव डालता है, जबकि बाहर खतरनाक शून्य जैसा दबाव होता है।"),
        ("win_04_hole_load", "इस ब्रीदर होल की मदद से केबिन का हवा का दबाव संतुलित होता है, <break time=\"250ms\"/> और पूरा लोड सिर्फ सबसे मजबूत बाहरी शीशे पर पड़ता है।"),
        ("win_05_failsafe", "मिडिल पेन एक बैकअप की तरह काम करता है— <break time=\"300ms\"/> अगर बाहरी शीशे में दरार आ जाए, तो बीच वाला शीशा तुरंत पूरा केबिन प्रेशर संभाल लेता है!"),
        ("win_06_scratch", "अंदर का जो शीशा आप छूते हैं, वह सिर्फ एक स्क्रैच गार्ड है— <break time=\"250ms\"/> ताकि असली प्रेशर संभालने वाले शीशों पर कोई खरोंच न आए।"),
        ("win_07_moisture", "यह छेद खिड़की के पैनल्स से नमी को भी बाहर निकालता है, <break time=\"250ms\"/> जिससे खिड़की पर धुंध नहीं जमती और बर्फ की नन्ही बिंदी इसी छेद पर बनती है।"),
        ("win_08_comet", "1950 के दशक में कोमेट विमानों की चौकोर खिड़कियों के कोनों पर क्रैक आने से हादसे हुए थे, <break time=\"250ms\"/> जिसके बाद गोल खिड़कियाँ और यह ब्रीदर होल अनिवार्य किए गए।"),
        ("win_09_outro", "अगली बार उड़ान भरते हुए इस छेद को ज़रूर देखना— <break time=\"300ms\"/> और इसी वजह से खिड़की का यह छोटा सा छेद चुपचाप आपकी जान बचाता है!"),
    ],
    "birds": [
        ("bird_01_hook", "एक पक्षी एक लाख वोल्ट के हाई-टेंशन नंगे तार पर बैठकर भी <break time=\"250ms\"/> बिना किसी झटके के बिल्कुल सुरक्षित रहता है!"),
        ("bird_02_voltage", "बिजली कभी अपने आप नहीं बहती— <break time=\"250ms\"/> उसे बहने के लिए दो पॉइंट्स के बीच वोल्टेज का अंतर चाहिए, बिल्कुल वैसे ही जैसे पानी ढलान पर बहता है।"),
        ("bird_03_same_wire", "पक्षी के दोनों पैर एक ही तार पर होते हैं। <break time=\"250ms\"/> दोनों पैरों पर वोल्टेज बिल्कुल समान होने के कारण शरीर से ज़ीरो करंट बहता है!"),
        ("bird_04_resistance", "बिजली हमेशा न्यूनतम प्रतिरोध यानी कम रुकावट का रास्ता चुनती है। <break time=\"250ms\"/> एल्युमिनियम का तार पक्षी के शरीर से हज़ारों गुना बेहतर कंडक्टर है।"),
        ("bird_05_ground", "पक्षी भले ही एक लाख वोल्ट पर हो, लेकिन ज़मीन से न जुड़े होने के कारण <break time=\"250ms\"/> सर्किट पूरा नहीं होता और करंट धरती में नहीं जा पाता।"),
        ("bird_06_danger", "खतरा तब होता है जब बड़े पक्षी के पंख दो अलग तारों को एक साथ छू लें— <break time=\"250ms\"/> जिससे शॉर्ट-सर्किट होकर लगभग हज़ारों पक्षियों की जान चली जाती है।"),
        ("bird_07_spacing", "इसीलिए पावर ग्रिड कंपनियाँ खंभों पर तारों के बीच आमतौर पर लगभग डेढ़ मीटर की सुरक्षित दूरी रखती हैं, <break time=\"250ms\"/> और इंसुलेटेड पर्च लगाती हैं।"),
        ("bird_08_linemen", "इंसान भी इसी सिद्धांत का उपयोग कर हेलीकॉप्टर से लाइव लाइन की मरम्मत करते हैं— <break time=\"300ms\"/> वे मेटल का फैराडे सूट पहनकर समान वोल्टेज पर सुरक्षित रहते हैं!"),
        ("bird_09_outro", "साइंस के ऐसे ही दिलचस्प रहस्यों के लिए फॉलो करें— <break time=\"300ms\"/> और यही फिजिक्स का वह नियम है जिससे पक्षी एक लाख वोल्ट पर भी सुरक्षित रहते हैं!"),
    ]
}


async def synth_beat(text: str, out_wav: Path):
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    pattern = re.compile(r'<break\s+time=["\']?(\d+)ms["\']?\s*/?>')

    parts = []
    last_idx = 0
    for match in pattern.finditer(text):
        before = text[last_idx:match.start()].strip()
        ms = int(match.group(1))
        if before:
            parts.append(("text", before))
        parts.append(("silence", ms))
        last_idx = match.end()
    remaining = text[last_idx:].strip()
    if remaining:
        parts.append(("text", remaining))

    if not parts:
        parts = [("text", text)]

    # If there is only 1 plain text part and no silence tags, synthesize directly
    if len(parts) == 1 and parts[0][0] == "text":
        temp_mp3 = out_wav.with_suffix(".mp3")
        communicate = edge_tts.Communicate(parts[0][1], voice="hi-IN-MadhurNeural", rate="+0%", pitch="+0Hz")
        await communicate.save(str(temp_mp3))
        cmd = [
            "ffmpeg", "-y",
            "-i", str(temp_mp3),
            "-af", "highpass=f=120",
            "-ar", "44100",
            "-ac", "1",
            str(out_wav)
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        temp_mp3.unlink(missing_ok=True)
        return

    # Multiple parts: synthesize text pieces and generate digital silence for breaks
    temp_dir = out_wav.parent / f"temp_{out_wav.stem}"
    temp_dir.mkdir(parents=True, exist_ok=True)
    chunk_wavs = []
    try:
        for i, (kind, val) in enumerate(parts):
            chunk_file = temp_dir / f"chunk_{i}.wav"
            if kind == "text":
                temp_mp3 = temp_dir / f"chunk_{i}.mp3"
                comm = edge_tts.Communicate(val, voice="hi-IN-MadhurNeural", rate="+0%", pitch="+0Hz")
                await comm.save(str(temp_mp3))
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(temp_mp3),
                    "-af", "highpass=f=120", "-ar", "44100", "-ac", "1",
                    str(chunk_file)
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                temp_mp3.unlink(missing_ok=True)
            else:
                sec = val / 1000.0
                subprocess.run([
                    "ffmpeg", "-y", "-f", "lavfi",
                    "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{sec:.3f}",
                    str(chunk_file)
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            chunk_wavs.append(chunk_file)

        concat_txt = temp_dir / "concat.txt"
        with open(concat_txt, "w", encoding="utf-8") as f:
            for cw in chunk_wavs:
                f.write(f"file '{cw.resolve().as_posix()}'\n")

        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_txt),
            "-c", "copy",
            str(out_wav)
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        for cw in chunk_wavs:
            cw.unlink(missing_ok=True)
        if (temp_dir / "concat.txt").exists():
            (temp_dir / "concat.txt").unlink(missing_ok=True)
        try:
            temp_dir.rmdir()
        except Exception:
            pass


def build_ducked_master(audio_dir: Path, beats: list[tuple[str, str]], music_path: Path, out_master: Path):
    audio_dir.mkdir(parents=True, exist_ok=True)
    beat_wavs = [audio_dir / f"{bid}.wav" for bid, _ in beats]

    concat_txt = audio_dir / "concat_beats.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for bw in beat_wavs:
            f.write(f"file '{bw.resolve().as_posix()}'\n")

    speech_concat = audio_dir / "speech_concat.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c", "copy",
        str(speech_concat)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Get speech duration
    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(speech_concat)]
    res = subprocess.run(dur_cmd, capture_output=True, text=True, check=True)
    dur = float(res.stdout.strip())

    # Mix speech with ducked background music (-14 LUFS standard)
    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{dur},volume=0.10[bg];"
        f"[0:a]volume=1.20[spk];"
        f"[bg][spk]amix=inputs=2:duration=first:dropout_transition=2,volume=1.0[aout]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(speech_concat),
        "-i", str(music_path),
        "-filter_complex", filter_complex,
        "-map", "[aout]",
        "-ar", "44100",
        "-ac", "1",
        str(out_master)
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"  ✓ Master Audio synthesized: {out_master.name} (Duration: {dur:.1f}s)")


async def main():
    print("="*75)
    print(" SYNTHESIZING RETENTION-OPTIMIZED HINDI AUDIO (SSML, PROSODY, LOOP ENDINGS)")
    print("="*75)
    music_path = Path("v7/music/Inspired.mp3")

    for vkey, beats in SCRIPTS_DATA.items():
        vdir = Path(f"out_parallel_videos/{vkey}/audio")
        print(f"\nProcessing '{vkey}' beats...")
        for bid, text in beats:
            wav_path = vdir / f"{bid}.wav"
            await synth_beat(text, wav_path)
            print(f"  ✓ Synthesized {bid}.wav")

        master_wav = vdir / "final_master.wav"
        build_ducked_master(vdir, beats, music_path, master_wav)

    print("\nAll 3 audio tracks synthesized with retention-engineered prosody & loops!")


if __name__ == "__main__":
    asyncio.run(main())
