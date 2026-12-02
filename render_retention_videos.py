from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time
from PIL import Image, ImageDraw, ImageOps
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

# Retention-Optimized Configuration:
# - Clean ASCII / Devanagari badges (ZERO EMOJIS to avoid tofu boxes)
# - Safe-zone compliant layout (bottom 22% & right 14% clear of UI)
# - Hook at t=0.0s, loop ending linking directly to hook
# - Pattern interrupts with rapid punch pans and zoom pulses
RETENTION_CONFIG = {
    "wings": {
        "title": "Why fuel is stored in airplane wings",
        "badge_color": "linear-gradient(135deg, #0284C7, #0369A1)",
        "badge_dot": "#38BDF8",
        "hl_color": "#38BDF8",
        "hl_border": "#0284C7",
        "master_mp4_name": "Why_Fuel_Is_Stored_In_Wings_Hindi_Master.mp4",
        "proof_name": "Why_Fuel_Is_Stored_In_Wings_Hindi_Proof.jpg",
        "beats": [
            {
                "id": "wing_01_hook",
                "badge": "A380 • 250 TONNES",
                "shots": [
                    {"id": "wing_01_hook_a", "ratio": 0.45, "pan": "punch_zoom", "text": "एक A380 विमान में 250 टन से भी ज़्यादा ईंधन इसके पंखों में भरा जाता है...", "hls": ["A380 विमान", "250 टन"]},
                    {"id": "wing_01_hook_b", "ratio": 0.55, "pan": "pan_up", "text": "...और यह कोई इत्तेफ़ाक नहीं है—पंख खुद एक विशाल फ्यूल टैंक हैं!", "hls": ["इत्तेफ़ाक नहीं", "फ्यूल टैंक"]},
                ]
            },
            {
                "id": "wing_02_hollow",
                "badge": "HOLLOW WING STRUCTURE",
                "shots": [
                    {"id": "wing_02_hollow_a", "ratio": 0.50, "pan": "pan_right", "text": "विमान के पंख अंदर से पूरी तरह खोखले होते हैं...", "hls": ["पंख अंदर से", "खोखले"]},
                    {"id": "wing_02_hollow_b", "ratio": 0.50, "pan": "zoom_in", "text": "...भीतरी बीम्स और रिब्स को सील कर फ्यूल टैंक बनाया जाता है, जिससे अलग टैंक का वज़न बचता है!", "hls": ["सील", "वज़न बचता है"]},
                ]
            },
            {
                "id": "wing_03_relief",
                "badge": "WING RELIEF • विंग रिलीफ",
                "shots": [
                    {"id": "wing_03_relief_a", "ratio": 0.50, "pan": "pan_left", "text": "उड़ान के दौरान हवा का लिफ्ट पंखों को ऊपर की ओर मोड़ता है...", "hls": ["हवा का लिफ्ट", "ऊपर मोड़ता"]},
                    {"id": "wing_03_relief_b", "ratio": 0.50, "pan": "punch_zoom", "text": "...लेकिन ईंधन का भारी वज़न उन्हें नीचे दबाता है—इंजीनियर्स इसे 'विंग रिलीफ' कहते हैं!", "hls": ["ईंधन का वज़न", "विंग रिलीफ"]},
                ]
            },
            {
                "id": "wing_04_balance",
                "badge": "CENTRE OF GRAVITY",
                "shots": [
                    {"id": "wing_04_balance_a", "ratio": 0.50, "pan": "zoom_in", "text": "पंख सेंटर ऑफ ग्रेविटी यानी संतुलन केंद्र के ठीक पास होते हैं...", "hls": ["सेंटर ऑफ ग्रेविटी", "संतुलन केंद्र"]},
                    {"id": "wing_04_balance_b", "ratio": 0.50, "pan": "pan_right", "text": "...ईंधन जलने पर भी विमान का संतुलन नहीं बिगड़ता, और टेल में फ्यूल शिफ्ट कर फाइन-ट्यूनिंग होती है!", "hls": ["संतुलन नहीं बिगड़ता", "फाइन-ट्यूनिंग"]},
                ]
            },
            {
                "id": "wing_05_safety",
                "badge": "PASSENGER SAFETY",
                "shots": [
                    {"id": "wing_05_safety_a", "ratio": 0.50, "pan": "pan_left", "text": "पंख पैसेंजर केबिन से काफी दूरी पर स्थित होते हैं...", "hls": ["पैसेंजर केबिन", "काफी दूरी"]},
                    {"id": "wing_05_safety_b", "ratio": 0.50, "pan": "zoom_in", "text": "...किसी भी आपात स्थिति में ईंधन का यात्रियों से दूर रहना सबसे सुरक्षित है!", "hls": ["आपात स्थिति", "सबसे सुरक्षित"]},
                ]
            },
            {
                "id": "wing_06_drain",
                "badge": "DRAIN PRIORITY ORDER",
                "shots": [
                    {"id": "wing_06_drain_a", "ratio": 0.50, "pan": "zoom_out", "text": "विमान सबसे पहले सेंटर टैंक का ईंधन खर्च करते हैं...", "hls": ["सेंटर टैंक", "खर्च"]},
                    {"id": "wing_06_drain_b", "ratio": 0.50, "pan": "pan_up", "text": "...ताकि पंखों में वज़न ज़्यादा देर तक बना रहे और विंग बेंडिंग कम हो!", "hls": ["पंखों में वज़न", "विंग बेंडिंग कम"]},
                ]
            },
            {
                "id": "wing_07_coolant",
                "badge": "HEAT EXCHANGER COOLANT",
                "shots": [
                    {"id": "wing_07_coolant_a", "ratio": 0.50, "pan": "pan_right", "text": "जेट फ्यूल इंजन के लिए एक शक्तिशाली कूलेंट का काम भी करता है...", "hls": ["जेट फ्यूल", "शक्तिशाली कूलेंट"]},
                    {"id": "wing_07_coolant_b", "ratio": 0.50, "pan": "zoom_in", "text": "...गर्म इंजन ऑयल और हाइड्रॉलिक फ्लूइड को जलने से पहले ईंधन के हीट एक्सचेंजर से ठंडा किया जाता है!", "hls": ["हीट एक्सचेंजर", "ठंडा किया जाता है"]},
                ]
            },
            {
                "id": "wing_08_freeze",
                "badge": "JET A-1 FREEZING LIMIT",
                "shots": [
                    {"id": "wing_08_freeze_a", "ratio": 0.50, "pan": "punch_zoom", "text": "माइनस 56 डिग्री की ठंड में जेट ए-वन ईंधन माइनस 47 के फ्रीजिंग पॉइंट के करीब आ सकता है...", "hls": ["जेट ए-वन", "माइनस 47°C"]},
                    {"id": "wing_08_freeze_b", "ratio": 0.50, "pan": "zoom_out", "text": "...लंबी उड़ानों पर पायलट लगातार इसके तापमान की निगरानी करते हैं!", "hls": ["पायलट लगातार", "तापमान की निगरानी"]},
                ]
            },
            {
                "id": "wing_09_outro",
                "badge": "INFINITE REPLAY LOOP",
                "shots": [
                    {"id": "wing_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "मशीनों के ऐसे ही छिपे हुए साइंस के लिए फॉलो करें...", "hls": ["छिपे साइंस", "फॉलो करें"]},
                    {"id": "wing_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...और यही कारण है कि विमान का सारा ईंधन इसके पंखों में पैक किया जाता है!", "hls": ["सारा ईंधन", "पंखों में पैक"]},
                ]
            },
        ]
    },
    "windows": {
        "title": "Why airplane windows have holes",
        "badge_color": "linear-gradient(135deg, #0EA5E9, #0284C7)",
        "badge_dot": "#7DD3FC",
        "hl_color": "#7DD3FC",
        "hl_border": "#0EA5E9",
        "master_mp4_name": "Why_Airplane_Windows_Have_Holes_Hindi_Master.mp4",
        "proof_name": "Why_Airplane_Windows_Have_Holes_Hindi_Proof.jpg",
        "beats": [
            {
                "id": "win_01_hook",
                "badge": "BREATHER HOLE LIFESAVER",
                "shots": [
                    {"id": "win_01_hook_a", "ratio": 0.45, "pan": "punch_zoom", "text": "हवाई जहाज़ की खिड़की में बना यह छोटा सा छेद...", "hls": ["हवाई जहाज़ की खिड़की", "छोटा सा छेद"]},
                    {"id": "win_01_hook_b", "ratio": 0.55, "pan": "pan_up", "text": "...35,000 फीट की ऊंचाई पर चुपचाप आपकी जान बचा रहा है!", "hls": ["35,000 फीट", "जान बचा रहा है"]},
                ]
            },
            {
                "id": "win_02_panes",
                "badge": "3 ACRYLIC PANES",
                "shots": [
                    {"id": "win_02_panes_a", "ratio": 0.50, "pan": "pan_right", "text": "विमान की हर यात्री खिड़की में ऐक्रेलिक की तीन परतें होती हैं...", "hls": ["ऐक्रेलिक", "तीन परतें"]},
                    {"id": "win_02_panes_b", "ratio": 0.50, "pan": "zoom_out", "text": "...आउटर पेन, मिडिल पेन और इनर स्क्रैच पेन—और यह छेद बीच वाले शीशे में होता है!", "hls": ["आउटर, मिडिल, इनर", "बीच वाले शीशे में"]},
                ]
            },
            {
                "id": "win_03_pressure",
                "badge": "8 PSI CABIN PRESSURE",
                "shots": [
                    {"id": "win_03_pressure_a", "ratio": 0.50, "pan": "punch_zoom", "text": "उड़ान की ऊंचाई पर प्रेशराइज़्ड केबिन खिड़की पर आठ पी-एस-आई का भारी दबाव डालता है...", "hls": ["प्रेशराइज़्ड केबिन", "आठ पी-एस-आई"]},
                    {"id": "win_03_pressure_b", "ratio": 0.50, "pan": "zoom_in", "text": "...जबकि बाहर का वातावरण बेहद पतला और खतरनाक वैक्यूम जैसा होता है!", "hls": ["बाहर का वातावरण", "खतरनाक वैक्यूम"]},
                ]
            },
            {
                "id": "win_04_hole_load",
                "badge": "PRESSURE EQUALIZATION",
                "shots": [
                    {"id": "win_04_hole_load_a", "ratio": 0.50, "pan": "zoom_in", "text": "इस ब्रीदर होल की मदद से केबिन और मिडिल पेन के बीच दबाव बराबर हो जाता है...", "hls": ["ब्रीदर होल", "दबाव बराबर"]},
                    {"id": "win_04_hole_load_b", "ratio": 0.50, "pan": "pan_right", "text": "...जिससे केबिन प्रेशर का पूरा लोड सिर्फ सबसे मजबूत बाहरी शीशे पर पड़ता है!", "hls": ["पूरा लोड", "मजबूत बाहरी शीशे"]},
                ]
            },
            {
                "id": "win_05_failsafe",
                "badge": "FAIL-SAFE REDUNDANCY",
                "shots": [
                    {"id": "win_05_failsafe_a", "ratio": 0.50, "pan": "pan_left", "text": "मिडिल पेन एक बैकअप सुरक्षा की तरह काम करता है...", "hls": ["मिडिल पेन", "बैकअप सुरक्षा"]},
                    {"id": "win_05_failsafe_b", "ratio": 0.50, "pan": "punch_zoom", "text": "...अगर बाहरी शीशे में दरार आ जाए, तो बीच वाला शीशा तुरंत पूरा दबाव संभाल लेता है!", "hls": ["दरार आ जाए", "पूरा दबाव"]},
                ]
            },
            {
                "id": "win_06_scratch",
                "badge": "SCRATCH GUARD PANE",
                "shots": [
                    {"id": "win_06_scratch_a", "ratio": 0.50, "pan": "pan_right", "text": "अंदर का जो शीशा आप छूते हैं, वह सिर्फ एक स्क्रैच गार्ड है...", "hls": ["अंदर का शीशा", "स्क्रैच गार्ड"]},
                    {"id": "win_06_scratch_b", "ratio": 0.50, "pan": "zoom_in", "text": "...ताकि असली प्रेशर संभालने वाले शीशों पर कोई खरोंच न आए!", "hls": ["असली प्रेशर शीशों", "कोई खरोंच न आए"]},
                ]
            },
            {
                "id": "win_07_moisture",
                "badge": "FROST DOT CONDENSATION",
                "shots": [
                    {"id": "win_07_moisture_a", "ratio": 0.50, "pan": "pan_left", "text": "यह छेद खिड़की के पैनल्स से नमी को भी बाहर निकालता है...", "hls": ["नमी को बाहर", "निकालता"]},
                    {"id": "win_07_moisture_b", "ratio": 0.50, "pan": "zoom_out", "text": "...ताकि धुंध न जमे—और नन्ही बर्फ की बिंदी इसी छेद के चारों ओर बनती है!", "hls": ["धुंध न जमे", "बर्फ की बिंदी"]},
                ]
            },
            {
                "id": "win_08_comet",
                "badge": "1954 COMET LESSON",
                "shots": [
                    {"id": "win_08_comet_a", "ratio": 0.50, "pan": "punch_zoom", "text": "1950 के दशक में कोमेट विमानों की चौकोर खिड़कियों के कोनों पर क्रैक आने से हादसे हुए...", "hls": ["कोमेट विमानों", "चौकोर खिड़कियों"]},
                    {"id": "win_08_comet_b", "ratio": 0.50, "pan": "zoom_in", "text": "...जिसके बाद एविएशन में गोल खिड़कियाँ और यह ब्रीदर होल अनिवार्य कर दिए गए!", "hls": ["गोल खिड़कियाँ", "ब्रीदर होल अनिवार्य"]},
                ]
            },
            {
                "id": "win_09_outro",
                "badge": "INFINITE REPLAY LOOP",
                "shots": [
                    {"id": "win_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "अगली बार उड़ान भरते हुए इस छेद को ज़रूर देखना...", "hls": ["उड़ान भरते हुए", "छेद को देखना"]},
                    {"id": "win_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...और इसी वजह से खिड़की का यह छोटा सा छेद चुपचाप आपकी जान बचाता है!", "hls": ["छोटा सा छेद", "जान बचाता है"]},
                ]
            },
        ]
    },
    "birds": {
        "title": "Why birds don't get electrocuted",
        "badge_color": "linear-gradient(135deg, #EAB308, #CA8A04)",
        "badge_dot": "#FEF08A",
        "hl_color": "#FACC15",
        "hl_border": "#CA8A04",
        "master_mp4_name": "Why_Birds_Dont_Get_Electrocuted_Hindi_Master.mp4",
        "proof_name": "Why_Birds_Dont_Get_Electrocuted_Hindi_Proof.jpg",
        "beats": [
            {
                "id": "bird_01_hook",
                "badge": "100,000 VOLTS NO SHOCK",
                "shots": [
                    {"id": "bird_01_hook_a", "ratio": 0.45, "pan": "punch_zoom", "text": "एक पक्षी एक लाख वोल्ट के हाई-टेंशन नंगे तार पर बैठकर भी...", "hls": ["एक लाख वोल्ट", "हाई-टेंशन तार"]},
                    {"id": "bird_01_hook_b", "ratio": 0.55, "pan": "pan_up", "text": "...बिना किसी झटके के बिल्कुल सुरक्षित रहता है!", "hls": ["बिना किसी झटके", "बिल्कुल सुरक्षित"]},
                ]
            },
            {
                "id": "bird_02_voltage",
                "badge": "VOLTAGE DIFFERENTIAL",
                "shots": [
                    {"id": "bird_02_voltage_a", "ratio": 0.50, "pan": "pan_right", "text": "बिजली कभी अपने आप नहीं बहती—उसे बहने के लिए वोल्टेज का अंतर चाहिए...", "hls": ["बिजली", "वोल्टेज का अंतर"]},
                    {"id": "bird_02_voltage_b", "ratio": 0.50, "pan": "zoom_out", "text": "...बिल्कुल वैसे ही जैसे पानी सिर्फ ढलान या ऊंचाई के अंतर पर ही बहता है!", "hls": ["पानी सिर्फ", "ढलान के अंतर"]},
                ]
            },
            {
                "id": "bird_03_same_wire",
                "badge": "EQUIPOTENTIAL CIRCUIT",
                "shots": [
                    {"id": "bird_03_same_wire_a", "ratio": 0.50, "pan": "pan_left", "text": "पक्षी के दोनों पैर एक ही तार के संपर्क में होते हैं...", "hls": ["दोनों पैर", "एक ही तार"]},
                    {"id": "bird_03_same_wire_b", "ratio": 0.50, "pan": "punch_zoom", "text": "...दोनों पैरों पर वोल्टेज समान होने से शरीर से ज़ीरो करंट बहता है!", "hls": ["वोल्टेज समान", "ज़ीरो करंट"]},
                ]
            },
            {
                "id": "bird_04_resistance",
                "badge": "LEAST RESISTANCE PATH",
                "shots": [
                    {"id": "bird_04_resistance_a", "ratio": 0.50, "pan": "zoom_in", "text": "बिजली हमेशा न्यूनतम प्रतिरोध यानी कम रुकावट वाला रास्ता चुनती है...", "hls": ["न्यूनतम प्रतिरोध", "कम रुकावट"]},
                    {"id": "bird_04_resistance_b", "ratio": 0.50, "pan": "pan_right", "text": "...एल्युमिनियम का तार पक्षी के शरीर से हज़ारों गुना बेहतर कंडक्टर है!", "hls": ["एल्युमिनियम का तार", "हज़ारों गुना बेहतर"]},
                ]
            },
            {
                "id": "bird_05_ground",
                "badge": "NO GROUND CIRCUIT",
                "shots": [
                    {"id": "bird_05_ground_a", "ratio": 0.50, "pan": "pan_left", "text": "पक्षी भले ही एक लाख वोल्ट पर हो, लेकिन ज़मीन से न जुड़े होने से...", "hls": ["एक लाख वोल्ट", "ज़मीन से न जुड़े"]},
                    {"id": "bird_05_ground_b", "ratio": 0.50, "pan": "zoom_out", "text": "...सर्किट पूरा नहीं होता और करंट को धरती में जाने का कोई रास्ता नहीं मिलता!", "hls": ["सर्किट पूरा नहीं", "कोई रास्ता नहीं"]},
                ]
            },
            {
                "id": "bird_06_danger",
                "badge": "SHORT-CIRCUIT HAZARD",
                "shots": [
                    {"id": "bird_06_danger_a", "ratio": 0.50, "pan": "punch_zoom", "text": "खतरा तब होता है जब बड़े पक्षी दो तारों को एक साथ छू लें...", "hls": ["बड़े पक्षी", "दो तारों को छू लें"]},
                    {"id": "bird_06_danger_b", "ratio": 0.50, "pan": "pan_up", "text": "...जिससे शॉर्ट-सर्किट होकर हर साल लगभग हज़ारों पक्षियों की जान चली जाती है!", "hls": ["शॉर्ट-सर्किट", "लगभग हज़ारों"]},
                ]
            },
            {
                "id": "bird_07_spacing",
                "badge": "1.5M TYPICAL SPACING",
                "shots": [
                    {"id": "bird_07_spacing_a", "ratio": 0.50, "pan": "pan_right", "text": "इसीलिए पावर ग्रिड कंपनियाँ तारों के बीच आमतौर पर लगभग डेढ़ मीटर की दूरी रखती हैं...", "hls": ["आमतौर पर", "लगभग डेढ़ मीटर"]},
                    {"id": "bird_07_spacing_b", "ratio": 0.50, "pan": "zoom_out", "text": "...और खंभों पर इंसुलेटेड पर्च व डायवर्टर लगाती हैं!", "hls": ["इंसुलेटेड पर्च", "डायवर्टर"]},
                ]
            },
            {
                "id": "bird_08_linemen",
                "badge": "FARADAY SUIT HELICOPTER",
                "shots": [
                    {"id": "bird_08_linemen_a", "ratio": 0.50, "pan": "pan_left", "text": "इंसान भी इसी सिद्धांत का उपयोग कर हेलीकॉप्टर से लाइव लाइन की मरम्मत करते हैं...", "hls": ["हेलीकॉप्टर से", "लाइव लाइन मरम्मत"]},
                    {"id": "bird_08_linemen_b", "ratio": 0.50, "pan": "punch_zoom", "text": "...वे मेटल का फैराडे सूट पहनकर समान वोल्टेज पर बिल्कुल सुरक्षित रहते हैं!", "hls": ["फैराडे सूट", "बिल्कुल सुरक्षित"]},
                ]
            },
            {
                "id": "bird_09_outro",
                "badge": "INFINITE REPLAY LOOP",
                "shots": [
                    {"id": "bird_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "साइंस के ऐसे ही दिलचस्प रहस्यों के लिए फॉलो करें...", "hls": ["दिलचस्प रहस्यों", "फॉलो करें"]},
                    {"id": "bird_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...और यही फिजिक्स का नियम है जिससे पक्षी एक लाख वोल्ट पर भी सुरक्षित रहते हैं!", "hls": ["फिजिक्स का नियम", "एक लाख वोल्ट"]},
                ]
            },
        ]
    }
}


def _probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return max(0.5, float(res.stdout.strip()))


def apply_scrim_and_overscan(src_path: Path, out_path: Path, target_w: int = 1166, target_h: int = 2074) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src_path) as im:
        im = ImageOps.fit(im.convert("RGBA"), (target_w, target_h), method=Image.Resampling.LANCZOS)
        scrim = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(scrim)
        # Gradient starts at 60% of canvas height to preserve subtitle contrast
        grad_start_y = int(target_h * 0.60)
        grad_height = target_h - grad_start_y

        for y in range(grad_start_y, target_h):
            prog = (y - grad_start_y) / float(grad_height)
            alpha = int(210 * (prog ** 1.3))
            draw.line([(0, y), (target_w, y)], fill=(6, 12, 18, alpha))

        combined = Image.alpha_composite(im, scrim)
        combined.convert("RGB").save(out_path, format="JPEG", quality=95)
    return out_path


# SAFE ZONE CAPTION CARD:
# Dimensions: 880px wide, 320px high
# Positioned at x=75px (leaving 125px clear on the right for social UI)
# Positioned at y=1220px (leaving bottom 380px clear for social UI)
def render_safe_zone_caption(badge: str, text: str, highlights: list[str], badge_bg: str, dot_color: str, hl_color: str, hl_border: str, out_png: Path, page) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    formatted = text
    for kw in highlights:
        formatted = formatted.replace(kw, f'<span class="hl">{kw}</span>')

    html = f"""<!DOCTYPE html>
<html lang="hi">
<head>
<meta charset="utf-8" />
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@700;800;900&family=Inter:wght@800;900&display=swap');
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0; padding: 0;
    width: 880px; height: 320px;
    background: transparent;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: flex-start;
    font-family: 'Noto Sans Devanagari', 'Inter', system-ui, sans-serif;
  }}
  .card {{
    width: 880px;
    background: rgba(10, 18, 28, 0.92);
    backdrop-filter: blur(28px);
    border: 2px solid rgba(56, 189, 248, 0.35);
    border-radius: 26px;
    padding: 22px 30px 24px 30px;
    box-shadow: 0 16px 44px rgba(0,0,0,0.7), inset 0 1px 0 rgba(255,255,255,0.15);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}
  .badge-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    background: {badge_bg};
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 900;
    letter-spacing: 1.2px;
    padding: 6px 18px;
    border-radius: 999px;
    box-shadow: 0 4px 14px rgba(0,0,0,0.3);
  }}
  .dot {{
    width: 8px; height: 8px;
    border-radius: 50%;
    background: {dot_color};
    box-shadow: 0 0 8px {dot_color};
  }}
  .caption-text {{
    color: #F8FAFC;
    font-size: 33px;
    font-weight: 800;
    line-height: 1.36;
    letter-spacing: -0.2px;
    margin: 0;
    text-shadow: 0 2px 8px rgba(0,0,0,0.8);
  }}
  .hl {{
    color: {hl_color};
    background: rgba(255,255,255,0.08);
    border-bottom: 3px solid {hl_border};
    padding: 2px 8px;
    border-radius: 6px;
    font-weight: 900;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="badge-row">
      <div class="badge"><span class="dot"></span>{badge}</div>
    </div>
    <p class="caption-text">{formatted}</p>
  </div>
</body>
</html>"""
    page.set_content(html, wait_until="networkidle")
    page.screenshot(path=str(out_png), omit_background=True)
    return out_png


def build_motion_clip(scrim: Path, cap_png: Path, duration: float, pan: str, out_mp4: Path) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(1, int(round(duration * 30.0)))

    # Enhanced pattern interrupt movements
    if pan == "punch_zoom":
        # Rapid 0.3s scale punch at t=0 then slow drift
        crop_filter = (
            f"scale=eval=frame:w='1166*(1+0.05*min(1,t/0.3)+0.03*t/{duration})':h='2074*(1+0.05*min(1,t/0.3)+0.03*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    elif pan == "zoom_in":
        crop_filter = (
            f"scale=eval=frame:w='1166*(1+0.07*t/{duration})':h='2074*(1+0.07*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    elif pan == "zoom_out":
        crop_filter = (
            f"scale=eval=frame:w='1166*(1.07-0.07*t/{duration})':h='2074*(1.07-0.07*t/{duration})',"
            f"crop=1080:1920:(in_w-1080)/2:(in_h-1920)/2"
        )
    elif pan == "pan_right":
        x_expr = f"'min(86, t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_left":
        x_expr = f"'max(0, 86 - t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_up":
        y_expr = f"'min(70, t*(70/{duration}))'"
        crop_filter = f"crop=1080:1920:x=43:y={y_expr}"
    else:
        crop_filter = "crop=1080:1920:43:50"

    # Overlay subtitle strictly in safe zone:
    # x = 75px (centered with left bias away from right-side UI buttons)
    # y = 1240px (leaving 360px at bottom clear for TikTok/Reels UI)
    filter_complex = (
        f"[0:v]loop=loop={frames}:size=1:start=0,setpts=N/30/TB,"
        f"{crop_filter},format=yuv420p[base];"
        f"[base][1:v]overlay=x=75:y=1240[vout]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(scrim),
        "-i", str(cap_png),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-c:v", "h264_qsv",
        "-b:v", "5500k",
        "-preset", "veryfast",
        "-r", "30",
        "-t", f"{duration:.3f}",
        "-pix_fmt", "nv12",
        str(out_mp4),
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        cmd[cmd.index("h264_qsv")] = "libx264"
        cmd[cmd.index("nv12")] = "yuv420p"
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    return out_mp4


def generate_proof_sheet(images: list[Path], out_jpg: Path) -> Path:
    w, h = 360, 640
    cols = 3
    rows = (len(images) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (10, 18, 28))
    for idx, p in enumerate(images):
        with Image.open(p) as im:
            thumb = ImageOps.fit(im.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
            sheet.paste(thumb, ((idx % cols) * w, (idx // cols) * h))
    sheet.save(out_jpg, format="JPEG", quality=90)
    return out_jpg


def produce_retention_video(vkey: str, cfg: dict):
    t0 = time.monotonic()
    vdir = Path(f"out_parallel_videos/{vkey}")
    audio_dir = vdir / "audio"
    scrim_dir = vdir / "scrims_retention"
    caption_dir = vdir / "captions_retention"
    clips_dir = vdir / "clips_retention"
    scrim_dir.mkdir(exist_ok=True, parents=True)
    caption_dir.mkdir(exist_ok=True, parents=True)
    clips_dir.mkdir(exist_ok=True, parents=True)

    print(f"\n>> [Retention Production] Assembling '{cfg['title']}'...")
    subshot_items = []
    proof_images = []

    # 1. Scrims & timing for all 18 sub-shots
    for beat in cfg["beats"]:
        bid = beat["id"]
        badge = beat["badge"]
        audio_stem = audio_dir / f"{bid}.wav"
        beat_dur = _probe_duration(audio_stem)

        for shot in beat["shots"]:
            sid = shot["id"]
            ratio = shot["ratio"]
            shot_dur = round(beat_dur * ratio, 3)
            img_src = artifact_dir / f"{sid}.jpg"
            proof_images.append(img_src)

            scrim_path = scrim_dir / f"{sid}_scrim.jpg"
            apply_scrim_and_overscan(img_src, scrim_path)

            subshot_items.append({
                "sid": sid,
                "badge": badge,
                "text": shot["text"],
                "hls": shot["hls"],
                "pan": shot["pan"],
                "duration": shot_dur,
                "scrim_path": scrim_path,
            })

    # 2. Safe zone captions
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 880, "height": 320})
        for item in subshot_items:
            cap_png = caption_dir / f"{item['sid']}_cap.png"
            render_safe_zone_caption(
                badge=item["badge"],
                text=item["text"],
                highlights=item["hls"],
                badge_bg=cfg["badge_color"],
                dot_color=cfg["badge_dot"],
                hl_color=cfg["hl_color"],
                hl_border=cfg["hl_border"],
                out_png=cap_png,
                page=page,
            )
            item["caption_png"] = cap_png
        browser.close()

    # 3. Clips (QSV encoded)
    clip_paths = []
    for item in subshot_items:
        out_mp4 = clips_dir / f"{item['sid']}.mp4"
        build_motion_clip(
            scrim=item["scrim_path"],
            cap_png=item["caption_png"],
            duration=item["duration"],
            pan=item["pan"],
            out_mp4=out_mp4,
        )
        clip_paths.append(out_mp4)

    # 4. Stream concat & mux with master audio
    concat_txt = vdir / "concat_retention.txt"
    with open(concat_txt, "w", encoding="utf-8") as f:
        for cp in clip_paths:
            f.write(f"file '{cp.resolve().as_posix()}'\n")

    master_mp4 = vdir / cfg["master_mp4_name"]
    master_audio = audio_dir / "final_master.wav"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-i", str(master_audio),
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(master_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    proof_jpg = vdir / cfg["proof_name"]
    generate_proof_sheet(proof_images, proof_jpg)

    # Copy to workspace root and brain artifact dir
    root_mp4 = workspace_dir / cfg["master_mp4_name"]
    root_proof = workspace_dir / cfg["proof_name"]
    brain_mp4 = artifact_dir / cfg["master_mp4_name"]
    brain_proof = artifact_dir / cfg["proof_name"]

    for src, dst in [(master_mp4, root_mp4), (master_mp4, brain_mp4), (proof_jpg, root_proof), (proof_jpg, brain_proof)]:
        dst.write_bytes(src.read_bytes())

    t_total = time.monotonic() - t0
    dur = _probe_duration(root_mp4)
    print(f"  ✓ [DONE] '{cfg['title']}' rendered in {t_total:.1f}s | 18 Cuts | Duration: {dur:.1f}s | {root_mp4.name}")
    return root_mp4, root_proof


def main():
    print("="*75)
    print(" PARALLEL VIDEO RENDERING V3 (RETENTION-OPTIMIZED MASTER EDITION)")
    print(" Safe-Zone Captions • Big Numbers • Pattern Interrupts • Loop Endings")
    print("="*75)
    t_global = time.monotonic()

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(produce_retention_video, k, v) for k, v in RETENTION_CONFIG.items()]
        results = [f.result() for f in futures]

    print("\n" + "="*75)
    print(f" ALL 3 VIDEOS SUCCESSFULLY GENERATED IN {time.monotonic() - t_global:.1f} SECONDS!")
    print("="*75)


if __name__ == "__main__":
    main()
