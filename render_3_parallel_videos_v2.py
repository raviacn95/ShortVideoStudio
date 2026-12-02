from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import time
from PIL import Image, ImageDraw, ImageOps
from playwright.sync_api import sync_playwright

artifact_dir = Path(r"C:\Users\ravir\.gemini\antigravity\brain\ea808f76-223e-427a-98b1-6cfc596c8c94")
workspace_dir = Path(r"c:\Users\ravir\OneDrive\Music\ShortVideoStudio")

VIDEOS_CONFIG_V2 = {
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
                "badge": "A380 • 250 टन ईंधन",
                "shots": [
                    {"id": "wing_01_hook_a", "ratio": 0.50, "pan": "zoom_in", "text": "एक A380 विमान 250 टन से भी ज़्यादा ईंधन ले जाता है...", "hls": ["A380 विमान", "250 टन"]},
                    {"id": "wing_01_hook_b", "ratio": 0.50, "pan": "pan_up", "text": "...और इसका ज़्यादातर हिस्सा पंखों में भरा होता है, जो कोई इत्तेफ़ाक नहीं है!", "hls": ["पंखों में भरा", "इत्तेफ़ाक नहीं"]},
                ]
            },
            {
                "id": "wing_02_hollow",
                "badge": "THE WING IS THE TANK",
                "shots": [
                    {"id": "wing_02_hollow_a", "ratio": 0.50, "pan": "pan_right", "text": "विमान के पंख अंदर से पूरी तरह खोखले होते हैं...", "hls": ["पंख अंदर से", "खोखले"]},
                    {"id": "wing_02_hollow_b", "ratio": 0.50, "pan": "zoom_out", "text": "...भीतरी बीम्स और रिब्स को सील कर दिया जाता है—यानी पंख खुद ही एक फ्यूल टैंक है!", "hls": ["पंख खुद ही", "फ्यूल टैंक"]},
                ]
            },
            {
                "id": "wing_03_relief",
                "badge": "WING RELIEF • विंग रिलीफ",
                "shots": [
                    {"id": "wing_03_relief_a", "ratio": 0.50, "pan": "pan_left", "text": "उड़ान के दौरान हवा का लिफ्ट पंखों को ऊपर की ओर मोड़ता है...", "hls": ["हवा का लिफ्ट", "ऊपर मोड़ता"]},
                    {"id": "wing_03_relief_b", "ratio": 0.50, "pan": "zoom_in", "text": "...लेकिन ईंधन का भारी वज़न उन्हें नीचे दबाता है—इंजीनियर्स इसे 'विंग रिलीफ' कहते हैं!", "hls": ["ईंधन का भारी वज़न", "विंग रिलीफ"]},
                ]
            },
            {
                "id": "wing_04_balance",
                "badge": "CENTRE OF GRAVITY • संतुलन",
                "shots": [
                    {"id": "wing_04_balance_a", "ratio": 0.50, "pan": "zoom_in", "text": "पंख गुरुत्वाकर्षण केंद्र यानी सेंटर ऑफ ग्रेविटी के ठीक पास होते हैं...", "hls": ["सेंटर ऑफ ग्रेविटी", "पास"]},
                    {"id": "wing_04_balance_b", "ratio": 0.50, "pan": "pan_right", "text": "...ईंधन जलने पर भी विमान का संतुलन नहीं बिगड़ता, और टेल में फ्यूल शिफ्ट कर फाइन-ट्यूनिंग होती है!", "hls": ["संतुलन नहीं बिगड़ता", "फाइन-ट्यूनिंग"]},
                ]
            },
            {
                "id": "wing_05_safety",
                "badge": "CABIN SAFETY • सुरक्षा",
                "shots": [
                    {"id": "wing_05_safety_a", "ratio": 0.50, "pan": "pan_left", "text": "पंख पैसेंजर केबिन से काफी दूरी पर स्थित होते हैं...", "hls": ["पैसेंजर केबिन", "काफी दूरी"]},
                    {"id": "wing_05_safety_b", "ratio": 0.50, "pan": "zoom_in", "text": "...आपातकालीन लैंडिंग की स्थिति में ईंधन का यात्रियों से दूर रहना जान बचाता है!", "hls": ["आपातकालीन लैंडिंग", "जान बचाता है"]},
                ]
            },
            {
                "id": "wing_06_drain",
                "badge": "DRAIN ORDER • बर्निंग क्रम",
                "shots": [
                    {"id": "wing_06_drain_a", "ratio": 0.50, "pan": "zoom_out", "text": "विमान सबसे पहले सेंटर टैंक का ईंधन खर्च करते हैं...", "hls": ["सेंटर टैंक", "खर्च"]},
                    {"id": "wing_06_drain_b", "ratio": 0.50, "pan": "pan_up", "text": "...ताकि पंखों में वज़न ज़्यादा से ज़्यादा देर तक बना रहे और विंग बेंडिंग कम हो!", "hls": ["पंखों में वज़न", "विंग बेंडिंग"]},
                ]
            },
            {
                "id": "wing_07_coolant",
                "badge": "FUEL = COOLANT • कूलेंट",
                "shots": [
                    {"id": "wing_07_coolant_a", "ratio": 0.50, "pan": "pan_right", "text": "जेट फ्यूल इंजन के लिए एक पावरफुल कूलेंट का काम भी करता है...", "hls": ["जेट फ्यूल", "पावरफुल कूलेंट"]},
                    {"id": "wing_07_coolant_b", "ratio": 0.50, "pan": "zoom_in", "text": "...गर्म इंजन ऑयल और हाइड्रॉलिक फ्लूइड को जलने से पहले ईंधन के हीट एक्सचेंजर से ठंडा किया जाता है!", "hls": ["हीट एक्सचेंजर", "ठंडा किया जाता है"]},
                ]
            },
            {
                "id": "wing_08_freeze",
                "badge": "-47°C FREEZE WATCH",
                "shots": [
                    {"id": "wing_08_freeze_a", "ratio": 0.50, "pan": "pan_left", "text": "माइनस 56 डिग्री सेल्सियस की ठंड में ईंधन माइनस 47 के फ्रीजिंग पॉइंट के करीब आ जाता है...", "hls": ["माइनस 56°C", "माइनस 47°C"]},
                    {"id": "wing_08_freeze_b", "ratio": 0.50, "pan": "zoom_out", "text": "...लंबी उड़ानों पर पायलट लगातार इसके तापमान की निगरानी करते हैं!", "hls": ["पायलट लगातार", "तापमान की निगरानी"]},
                ]
            },
            {
                "id": "wing_09_outro",
                "badge": "FOLLOW FOR MORE",
                "shots": [
                    {"id": "wing_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "रोज़मर्रा की मशीनों में छिपे ऐसे ही हैरान कर देने वाले साइंस के लिए...", "hls": ["छिपे साइंस", "हैरान"]},
                    {"id": "wing_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...अभी फॉलो और सब्सक्राइब करें!", "hls": ["फॉलो और सब्सक्राइब"]},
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
                "badge": "विंडो का रहस्य • BREATHER HOLE",
                "shots": [
                    {"id": "win_01_hook_a", "ratio": 0.50, "pan": "zoom_in", "text": "हवाई जहाज़ की खिड़की में बना यह छोटा सा नन्हा छेद...", "hls": ["खिड़की में बना", "छोटा सा छेद"]},
                    {"id": "win_01_hook_b", "ratio": 0.50, "pan": "pan_up", "text": "...35,000 फीट की ऊंचाई पर चुपचाप आपकी जान बचा रहा है!", "hls": ["35,000 फीट", "जान बचा रहा है"]},
                ]
            },
            {
                "id": "win_02_panes",
                "badge": "3 PANES • तीन परतें",
                "shots": [
                    {"id": "win_02_panes_a", "ratio": 0.50, "pan": "pan_right", "text": "विमान की हर यात्री खिड़की में ऐक्रेलिक की तीन परतें होती हैं...", "hls": ["खिड़की में", "तीन परतें"]},
                    {"id": "win_02_panes_b", "ratio": 0.50, "pan": "zoom_out", "text": "...आउटर पेन, मिडिल पेन और इनर स्क्रैच पेन—और यह छेद बीच वाले शीशे में होता है!", "hls": ["आउटर, मिडिल, इनर", "बीच वाले शीशे में"]},
                ]
            },
            {
                "id": "win_03_pressure",
                "badge": "8 PSI • केबिन प्रेशर",
                "shots": [
                    {"id": "win_03_pressure_a", "ratio": 0.50, "pan": "pan_left", "text": "उड़ान की ऊंचाई पर प्रेशराइज़्ड केबिन खिड़की पर 8 पाउंड प्रति वर्ग इंच का भारी दबाव डालता है...", "hls": ["प्रेशराइज़्ड केबिन", "8 PSI का दबाव"]},
                    {"id": "win_03_pressure_b", "ratio": 0.50, "pan": "zoom_in", "text": "...जबकि बाहर का वातावरण बेहद पतला और खतरनाक वैक्यूम जैसा होता है!", "hls": ["बाहर का वातावरण", "खतरनाक वैक्यूम"]},
                ]
            },
            {
                "id": "win_04_hole_load",
                "badge": "OUTER PANE = STRUCTURE",
                "shots": [
                    {"id": "win_04_hole_load_a", "ratio": 0.50, "pan": "zoom_in", "text": "इस 'ब्रीदर होल' की मदद से केबिन और मिडिल पेन के बीच का दबाव बराबर हो जाता है...", "hls": ["ब्रीदर होल", "दबाव बराबर"]},
                    {"id": "win_04_hole_load_b", "ratio": 0.50, "pan": "pan_right", "text": "...जिससे केबिन प्रेशर का पूरा लोड सिर्फ सबसे मजबूत बाहरी शीशे पर पड़ता है!", "hls": ["पूरा लोड", "मजबूत बाहरी शीशे"]},
                ]
            },
            {
                "id": "win_05_failsafe",
                "badge": "FAIL-SAFE • बैकअप सुरक्षा",
                "shots": [
                    {"id": "win_05_failsafe_a", "ratio": 0.50, "pan": "pan_left", "text": "मिडिल पेन एक शानदार फेल-सेफ बैकअप सिस्टम की तरह काम करता है...", "hls": ["मिडिल पेन", "फेल-सेफ बैकअप"]},
                    {"id": "win_05_failsafe_b", "ratio": 0.50, "pan": "zoom_out", "text": "...अगर बाहरी शीशे में दरार आ जाए, तो बीच वाला शीशा तुरंत पूरा केबिन प्रेशर संभाल लेता है!", "hls": ["दरार आ जाए", "पूरा केबिन प्रेशर"]},
                ]
            },
            {
                "id": "win_06_scratch",
                "badge": "SCRATCH GUARD • स्क्रैच गार्ड",
                "shots": [
                    {"id": "win_06_scratch_a", "ratio": 0.50, "pan": "pan_right", "text": "अंदर का जो प्लास्टिक शीशा आप छूते हैं, वह सिर्फ एक स्क्रैच गार्ड है...", "hls": ["प्लास्टिक शीशा", "स्क्रैच गार्ड"]},
                    {"id": "win_06_scratch_b", "ratio": 0.50, "pan": "zoom_in", "text": "...यह दोनों मुख्य शीशों को खरोंच और डैमेज से पूरी तरह बचाकर रखता है!", "hls": ["मुख्य शीशों", "पूरी तरह बचाकर"]},
                ]
            },
            {
                "id": "win_07_moisture",
                "badge": "FROST DOT • बर्फ की बिंदी",
                "shots": [
                    {"id": "win_07_moisture_a", "ratio": 0.50, "pan": "pan_left", "text": "यह छेद खिड़की के पैनल्स के बीच से नमी को बाहर निकलने का रास्ता देता है...", "hls": ["नमी को बाहर", "रास्ता"]},
                    {"id": "win_07_moisture_b", "ratio": 0.50, "pan": "zoom_out", "text": "...ताकि खिड़की पर कोहरा या धुंध न जमे—और इसी छेद पर नन्ही बर्फ की बिंदी बनती है!", "hls": ["धुंध न जमे", "बर्फ की बिंदी"]},
                ]
            },
            {
                "id": "win_08_comet",
                "badge": "COMET 1950s • गोल बनाम चौकोर",
                "shots": [
                    {"id": "win_08_comet_a", "ratio": 0.50, "pan": "pan_up", "text": "1950 के दशक में डी हैविलैंड कोमेट विमानों की चौकोर खिड़कियों के कोनों पर क्रैक आए थे...", "hls": ["कोमेट विमानों", "चौकोर खिड़कियों"]},
                    {"id": "win_08_comet_b", "ratio": 0.50, "pan": "zoom_in", "text": "...जिसके बाद एविएशन में गोल खिड़कियों और इस ब्रीदर होल को अनिवार्य कर दिया गया!", "hls": ["गोल खिड़कियों", "ब्रीदर होल अनिवार्य"]},
                ]
            },
            {
                "id": "win_09_outro",
                "badge": "FOLLOW FOR MORE",
                "shots": [
                    {"id": "win_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "अगली बार जब आप खिड़की से बाहर देखें, तो इस नन्हे छेद के साइंस को याद रखना...", "hls": ["नन्हे छेद का साइंस", "याद रखना"]},
                    {"id": "win_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...एविएशन और इंजीनियरिंग के ऐसे ही रहस्यों के लिए फॉलो करें!", "hls": ["इंजीनियरिंग के रहस्यों", "फॉलो करें"]},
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
                "badge": "100,000 VOLTS • हाई वोल्टेज",
                "shots": [
                    {"id": "bird_01_hook_a", "ratio": 0.50, "pan": "zoom_in", "text": "एक नन्हा पक्षी 1,00,000 वोल्ट के हाई-टेंशन बिजली के नंगे तार पर बिना झटके के बैठ जाता है...", "hls": ["1,00,000 वोल्ट", "हाई-टेंशन तार"]},
                    {"id": "bird_01_hook_b", "ratio": 0.50, "pan": "pan_up", "text": "...लेकिन अगर इंसान ज़मीन से इस तार को छू ले, तो पल भर में राख हो जाएगा!", "hls": ["इंसान ज़मीन से", "पल भर में राख"]},
                ]
            },
            {
                "id": "bird_02_voltage",
                "badge": "NO DIFFERENCE = NO FLOW",
                "shots": [
                    {"id": "bird_02_voltage_a", "ratio": 0.50, "pan": "pan_right", "text": "बिजली कभी अपने आप नहीं बहती—उसे बहने के लिए वोल्टेज का अंतर यानी पोटेंशियल डिफरेंस चाहिए...", "hls": ["बिजली", "वोल्टेज का अंतर"]},
                    {"id": "bird_02_voltage_b", "ratio": 0.50, "pan": "zoom_out", "text": "...बिल्कुल वैसे ही जैसे पानी सिर्फ ढलान या ऊंचाई के अंतर पर ही बहता है!", "hls": ["पानी सिर्फ", "ढलान के अंतर"]},
                ]
            },
            {
                "id": "bird_03_same_wire",
                "badge": "SAME VOLTAGE • समान वोल्टेज",
                "shots": [
                    {"id": "bird_03_same_wire_a", "ratio": 0.50, "pan": "pan_left", "text": "जब पक्षी तार पर बैठता है, तो उसके दोनों पैर एक ही तार के संपर्क में होते हैं...", "hls": ["दोनों पैर", "एक ही तार"]},
                    {"id": "bird_03_same_wire_b", "ratio": 0.50, "pan": "zoom_in", "text": "...दोनों पंजों पर वोल्टेज बिल्कुल समान होता है, इसलिए शरीर से ज़ीरो करंट बहता है!", "hls": ["वोल्टेज बिल्कुल समान", "ज़ीरो करंट"]},
                ]
            },
            {
                "id": "bird_04_resistance",
                "badge": "LEAST RESISTANCE • कम प्रतिरोध",
                "shots": [
                    {"id": "bird_04_resistance_a", "ratio": 0.50, "pan": "zoom_in", "text": "बिजली हमेशा सबसे कम रुकावट यानी न्यूनतम प्रतिरोध वाला रास्ता चुनती है...", "hls": ["सबसे कम रुकावट", "न्यूनतम प्रतिरोध"]},
                    {"id": "bird_04_resistance_b", "ratio": 0.50, "pan": "pan_right", "text": "...तांबे और एल्युमिनियम का तार पक्षी के मांस और हड्डियों से हज़ारों गुना बेहतर कंडक्टर है!", "hls": ["हज़ारों गुना", "बेहतर कंडक्टर"]},
                ]
            },
            {
                "id": "bird_05_ground",
                "badge": "NO GROUND PATH • अर्थिंग नहीं",
                "shots": [
                    {"id": "bird_05_ground_a", "ratio": 0.50, "pan": "pan_left", "text": "पक्षी का शरीर भले ही 1 लाख वोल्ट पर चार्ज हो जाए, लेकिन वह ज़मीन से नहीं जुड़ा होता...", "hls": ["1 लाख वोल्ट", "ज़मीन से नहीं जुड़ा"]},
                    {"id": "bird_05_ground_b", "ratio": 0.50, "pan": "zoom_out", "text": "...सर्किट खुला रहने के कारण करंट को धरती में जाने का कोई रास्ता नहीं मिलता!", "hls": ["सर्किट खुला रहने", "कोई रास्ता नहीं"]},
                ]
            },
            {
                "id": "bird_06_danger",
                "badge": "TWO POINTS = DANGER • खतरा",
                "shots": [
                    {"id": "bird_06_danger_a", "ratio": 0.50, "pan": "zoom_in", "text": "लेकिन पक्षी तब मरते हैं जब उनके बड़े पंख एक साथ दो अलग-अलग तारों को छू लें...", "hls": ["बड़े पंख", "दो अलग तारों"]},
                    {"id": "bird_06_danger_b", "ratio": 0.50, "pan": "pan_up", "text": "...या तार पर बैठे-बैठे मेटल के पोल को छू लें, जिससे खतरनाक शॉर्ट-सर्किट बन जाता है!", "hls": ["मेटल के पोल", "शॉर्ट-सर्किट"]},
                ]
            },
            {
                "id": "bird_07_spacing",
                "badge": "1.5M SAFE SPACING • सुरक्षित दूरी",
                "shots": [
                    {"id": "bird_07_spacing_a", "ratio": 0.50, "pan": "pan_right", "text": "इसीलिए पावर ग्रिड कंपनियाँ खंभों पर तारों के बीच कम से कम डेढ़ मीटर की दूरी रखती हैं...", "hls": ["तारों के बीच", "डेढ़ मीटर की दूरी"]},
                    {"id": "bird_07_spacing_b", "ratio": 0.50, "pan": "zoom_out", "text": "...और चील-बाज़ जैसे बड़े पक्षियों को बचाने के लिए खंभों पर इंसुलेटेड पर्च लगाए जाते हैं!", "hls": ["इंसुलेटेड पर्च", "पक्षी संरक्षण"]},
                ]
            },
            {
                "id": "bird_08_linemen",
                "badge": "FARADAY SUIT • लाइनमैन",
                "shots": [
                    {"id": "bird_08_linemen_a", "ratio": 0.50, "pan": "pan_left", "text": "इंसान भी इसी सिद्धांत का उपयोग कर हेलीकॉप्टर से लाइव 500kV तारों की मरम्मत करते हैं...", "hls": ["हेलीकॉप्टर से", "लाइव 500kV तार"]},
                    {"id": "bird_08_linemen_b", "ratio": 0.50, "pan": "zoom_in", "text": "...वे फैराडे सूट पहनते हैं जिससे वे तार के समान वोल्टेज पर आ जाते हैं और बिल्कुल सुरक्षित रहते हैं!", "hls": ["फैराडे सूट", "समान वोल्टेज पर"]},
                ]
            },
            {
                "id": "bird_09_outro",
                "badge": "FOLLOW FOR MORE",
                "shots": [
                    {"id": "bird_09_outro_a", "ratio": 0.50, "pan": "zoom_in", "text": "साइंस के ऐसे ही अद्भुत और दिलचस्प रहस्यों को आसान हिंदी में समझने के लिए...", "hls": ["अद्भुत रहस्य", "आसान हिंदी"]},
                    {"id": "bird_09_outro_b", "ratio": 0.50, "pan": "pan_up", "text": "...फॉलो करें, और इसे कभी भी खुद आज़माने की गलती न करें!", "hls": ["फॉलो करें", "गलती न करें"]},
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
        grad_start_y = int(target_h * 0.68)
        grad_height = target_h - grad_start_y

        for y in range(grad_start_y, target_h):
            prog = (y - grad_start_y) / float(grad_height)
            alpha = int(195 * (prog ** 1.35))
            draw.line([(0, y), (target_w, y)], fill=(8, 14, 20, alpha))

        combined = Image.alpha_composite(im, scrim)
        combined.convert("RGB").save(out_path, format="JPEG", quality=95)
    return out_path


def render_caption_png(badge: str, text: str, highlights: list[str], badge_bg: str, dot_color: str, hl_color: str, hl_border: str, out_png: Path, page) -> Path:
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
    width: 980px; height: 380px;
    background: transparent;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    justify-content: flex-end;
    align-items: center;
    font-family: 'Noto Sans Devanagari', 'Inter', system-ui, sans-serif;
  }}
  .card {{
    width: 940px;
    background: rgba(10, 18, 28, 0.90);
    backdrop-filter: blur(28px);
    border: 2px solid rgba(56, 189, 248, 0.35);
    border-radius: 28px;
    padding: 24px 34px 28px 34px;
    box-shadow: 0 16px 48px rgba(0,0,0,0.65), inset 0 1px 0 rgba(255,255,255,0.15);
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
    font-size: 19px;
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
    font-size: 34px;
    font-weight: 800;
    line-height: 1.38;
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

    if pan == "pan_right":
        x_expr = f"'min(86, t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_left":
        x_expr = f"'max(0, 86 - t*(86/{duration}))'"
        crop_filter = f"crop=1080:1920:x={x_expr}:y=30"
    elif pan == "pan_up":
        y_expr = f"'min(70, t*(70/{duration}))'"
        crop_filter = f"crop=1080:1920:x=43:y={y_expr}"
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
    else:
        crop_filter = "crop=1080:1920:43:50"

    filter_complex = (
        f"[0:v]loop=loop={frames}:size=1:start=0,setpts=N/30/TB,"
        f"{crop_filter},format=yuv420p[base];"
        f"[base][1:v]overlay=x=(1080-980)/2:y=1920-380-45[vout]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(scrim),
        "-i", str(cap_png),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-c:v", "h264_qsv",
        "-b:v", "5000k",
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
    # 18 images: 3 columns x 6 rows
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


def produce_single_video_v2(vkey: str, cfg: dict):
    t0 = time.monotonic()
    vdir = Path(f"out_parallel_videos/{vkey}")
    audio_dir = vdir / "audio"
    scrim_dir = vdir / "scrims_v2"
    caption_dir = vdir / "captions_v2"
    clips_dir = vdir / "clips_v2"
    scrim_dir.mkdir(exist_ok=True, parents=True)
    caption_dir.mkdir(exist_ok=True, parents=True)
    clips_dir.mkdir(exist_ok=True, parents=True)

    print(f"\n>> [Video Production V2 (Dual-Subshot Editorial)] Processing '{cfg['title']}'...")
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

    # 2. Captions
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 980, "height": 380})
        for item in subshot_items:
            cap_png = caption_dir / f"{item['sid']}_cap.png"
            render_caption_png(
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
    concat_txt = vdir / "concat_subshots_v2.txt"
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
    print(" PARALLEL VIDEO RENDERING V2 (PHOTOSYNTHESIS-GRADE 18-CUT EDITORIAL)")
    print(" 3 Videos: Airplane Wings | Window Holes | Bird Electrocution")
    print(" 54 Dual Sub-shots with Devanagari Kinetic Cards & Intel QSV Motion")
    print("="*75)
    t_global = time.monotonic()

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(produce_single_video_v2, k, v) for k, v in VIDEOS_CONFIG_V2.items()]
        results = [f.result() for f in futures]

    print("\n" + "="*75)
    print(f" ALL 3 VIDEOS SUCCESSFULLY GENERATED IN {time.monotonic() - t_global:.1f} SECONDS!")
    print("="*75)


if __name__ == "__main__":
    main()
