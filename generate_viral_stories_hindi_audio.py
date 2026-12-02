from __future__ import annotations

import asyncio
from pathlib import Path
import re
import subprocess
import edge_tts

VIRAL_STORIES_DATA = {
    "lottery": [
        ("lottery_01_hook", "अंतिम संस्कार के बाद परिवार ने उनका पुराना बटुआ कूड़े में फेंक दिया... <break time=\"250ms\"/> तीन दिन बाद पता चला कि उसमें 28 करोड़ की चीज़ थी!"),
        ("lottery_02_lonely", "अठहत्तर साल के राघव कई सालों से अकेले रहते थे। <break time=\"200ms\"/> बच्चे कभी-कभार ही आते, और ज़्यादातर तभी फोन करते जब उन्हें पैसों की ज़रूरत होती।"),
        ("lottery_03_greed", "जब उनका निधन हुआ, तो रिश्तेदार हर तरफ़ से दौड़े चले आए। <break time=\"200ms\"/> शोक मनाने नहीं... बल्कि उनकी जायदाद और सामान पर कब्ज़ा जमाने के लिए!"),
        ("lottery_04_trash", "घर में कुछ न मिला—न सोना, न कैश। <break time=\"250ms\"/> गुस्से में एक भतीजे ने वही घिसा-पिटा पुराना बटुआ उठाया और सीधे कचरे के डिब्बे में फेंक दिया!"),
        ("lottery_05_will", "दो दिन बाद, वसीयत पढ़ने के लिए पूरा परिवार वकील के दफ़्तर में जुटा। <break time=\"250ms\"/> वकील के अगले वाक्य ने कमरे में सन्नाटा खींच दिया!"),
        ("lottery_06_jackpot", "'मेरे बटुए में एक लॉटरी टिकट है... जो भी उसका मालिक होगा, वही मेरी पूरी संपत्ति का इकलौता वारिस बनेगा!' <break time=\"250ms\"/> और वह लॉटरी पूरे 28 करोड़ रुपये जीत चुकी थी!"),
        ("lottery_07_chaos", "अचानक सबको बटुआ याद आया! <break time=\"200ms\"/> वे बदहवास होकर लैंडफिल भागे, कचरे के पहाड़ों को छानने लगे, बुलडोज़र बुलाए और लाखों के इनाम रख दिए!"),
        ("lottery_08_worker", "लेकिन बटुआ पहले ही मिल चुका था! <break time=\"250ms\"/> एक सफ़ाई कर्मचारी को वह मिला। उसने उन पैसों से अपनी बीमार माँ की जान बचाई... और अपने गाँव में एक मुफ्त अस्पताल बनवाया!"),
        ("lottery_09_moral", "परिवार सिर्फ़ दौलत चाहता था... और वह बुज़ुर्ग सही इंसान। <break time=\"300ms\"/> इस दौलत का असली हकदार कौन था—परिवार या सफ़ाई कर्मचारी? कमेंट में ज़रूर बताएं!"),
    ],
    "voice20": [
        ("voice_01_hook", "फ़ोन अचानक ज़ोर-ज़ोर से बजने लगा... <break time=\"300ms\"/> लेकिन जिसने उसके होश उड़ा दिए, वह था कॉलर का नाम... <break time=\"1000ms\"/> पापा!"),
        ("voice_02_attic", "तीस साल का आरव माँ के गुज़रने के बाद उनका पुराना कमरा साफ़ कर रहा था। <break time=\"200ms\"/> धूल से भरे एक बक्से में उसे एक पुराना नोकिया फ़ोन मिला, जिसे दशकों से किसी ने नहीं छुआ था।"),
        ("voice_03_battery", "इतने सालों में तो बैटरी पूरी तरह मर चुकी होनी चाहिए थी... <break time=\"250ms\"/> लेकिन चार्जर लगाते ही स्क्रीन पर जादुई रोशनी चमक उठी!"),
        ("voice_04_incoming", "कुछ ही सेकंड बाद, फ़ोन ज़ोर-ज़ोर से थरथराने लगा। <break time=\"250ms\"/> स्क्रीन पर एक कॉलर आईडी चमक रही थी... 'पापा'!"),
        ("voice_05_terror", "आरव के हाथ कांपने लगे, माथे पर ठंडा पसीना आ गया। <break time=\"250ms\"/> उसके पिता की मौत तो बीस साल पहले ही हो चुकी थी!"),
        ("voice_06_answer", "थरथराते हाथों से उसने कॉल उठाया। <break time=\"300ms\"/> दूसरी तरफ़ कोई नहीं बोला... फिर एक पुरानी रिकॉर्ड की गई आवाज़ गूंज उठी!"),
        ("voice_07_father_msg", "'बेटा, अगर तुम यह सुन रहे हो... तो तुम मेरी उम्र से भी बड़े हो चुके हो। <break time=\"200ms\"/> ज़िंदगी आसान नहीं होगी, लोग छूटेंगे... लेकिन कभी कड़वे मत बनना।'"),
        ("voice_08_lessons", "'अपनी माँ का ख़्याल रखना, सपनों के पीछे भागना... और कभी अपनी क़ीमत पर शक मत करना। <break time=\"250ms\"/> मुझे मरने का डर नहीं था बेटा... बस डर था कि कहीं तुम यह न भूल जाओ कि तुमसे कितना प्यार किया गया था!'"),
        ("voice_09_loop", "आरव के आंसू फ़ोन की स्क्रीन पर गिर पड़े। <break time=\"300ms\"/> अगर आपको अपने किसी खोए हुए अपने का आख़िरी संदेश सुनने को मिले... तो वह कौन होगा? कमेंट में उनका नाम लिखें।"),
    ],
    "failed_exam": [
        ("failed_01_hook", "इस लड़के ने स्कूल की हर परीक्षा में लगभग ज़ीरो स्कोर किया था... <break time=\"250ms\"/> और पाँच साल बाद उसी स्कूल ने उसे मुख्य अतिथि बनाकर मंच पर बुलाया!"),
        ("failed_02_mockery", "हर किसी का मानना था कि राहुल ज़िंदगी में कभी कुछ नहीं कर पाएगा। <break time=\"200ms\"/> शिक्षक डांटते और क्लास के बच्चे उसका मज़ाक उड़ाते।"),
        ("failed_03_report", "हर रिपोर्ट कार्ड पर सिर्फ़ लाल निशान होते। माता-पिता निराश थे... <break time=\"200ms\"/> और हर परीक्षा का सिर्फ़ एक ही नतीजा निकलता था: नाकामी!"),
        ("failed_04_midnight", "लेकिन किसी को नहीं पता था कि राहुल हर रात अपने कमरे में क्या कर रहा था! <break time=\"250ms\"/> जब बाकी छात्र किताबें रट रहे थे, वह रात भर कोडिंग कर एक नई दुनिया बना रहा था।"),
        ("failed_05_board_fail", "फिर बोर्ड परीक्षा का रिज़ल्ट आया। वह फिर फेल हो गया! <break time=\"200ms\"/> पूरे कस्बे ने उसे 'लूज़र' कह दिया। राहुल ने सफ़ाई देना बंद किया... और अपने काम में जुटा रहा।"),
        ("failed_06_exit", "पाँच साल बाद... जिस ऐप को उसने अपने छोटे से कमरे में बनाया था, <break time=\"250ms\"/> वह लाखों डॉलर यानी करोड़ों रुपये में बिक गई! हर बड़े अख़बार में उसकी तस्वीर छप गई।"),
        ("failed_07_ovation", "उसी स्कूल ने अपनी गोल्डन जुबली पर राहुल को चीफ़ गेस्ट बनाकर बुलाया। <break time=\"200ms\"/> पूरा ऑडिटोरियम खड़े होकर तालियों की गड़गड़ाहट से गूंज उठा!"),
        ("failed_08_question", "प्रिंसिपल ने पूछा—'राहुल, तुम्हारी इस ऐतिहासिक कामयाबी का सबसे बड़ा राज़ क्या है?' <break time=\"250ms\"/> राहुल मुस्कुराया..."),
        ("failed_09_punchline", "'सालों तक सब मुझे बताते रहे कि मैं क्या नहीं कर सकता... किसी ने यह नहीं पूछा कि मैं क्या कर सकता हूँ!' <break time=\"300ms\"/> लोगों ने आपके बारे में किस बात को सबसे कम आंका? कमेंट में ज़रूर बताएं!"),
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

    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(speech_concat)]
    res = subprocess.run(dur_cmd, capture_output=True, text=True, check=True)
    dur = float(res.stdout.strip())

    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{dur},"
        f"volume='if(between(t,0,20),0.07,if(between(t,20,50),0.13,if(between(t,50,55),0.015,if(between(t,55,85),0.10,0.18))))':eval=frame[bg];"
        f"[0:a]volume=1.25[spk];"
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
    print("=" * 75)
    print(" SYNTHESIZING 3 VIRAL REEL AUDIO TRACKS (PURE HINDI, DIGITAL SILENCE)")
    print("=" * 75)
    music_path = Path("v7/music/Inspired.mp3")

    for vkey, beats in VIRAL_STORIES_DATA.items():
        vdir = Path(f"out_viral_stories/{vkey}/audio")
        print(f"\nProcessing '{vkey}' beats...")
        for bid, text in beats:
            wav_path = vdir / f"{bid}.wav"
            await synth_beat(text, wav_path)
            print(f"  ✓ Synthesized {bid}.wav")

        master_wav = vdir / "final_master.wav"
        build_ducked_master(vdir, beats, music_path, master_wav)

    print("\nAll 3 viral story audio tracks successfully synthesized!")


if __name__ == "__main__":
    asyncio.run(main())
