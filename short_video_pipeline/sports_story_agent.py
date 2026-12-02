"""
sports_story_agent.py — Sports Story & Hero Prodigy Narrative Agent
Tailored specifically for inspiring sports icons and prodigies (such as Vaibhav Suryavanshi).
Follows the 6-Stage Viral Hero Arc:
1. Breakthrough Feat Hook
2. Unbelievable Records / Numbers
3. Village Ground Reality & Family Sacrifices
4. The Coach & 5 AM Practice Crucible
5. Turning Point Under Extreme Pressure
6. Future Prediction Narrative & Infinite Loop Ending
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class SportsStoryBeat:
    stage_id: str
    stage_title: str
    target_duration_s: float
    hindi_narration: str
    english_narration: str
    visual_cue: str
    big_number_callout: str | None = None
    sfx_cue: str = "ambient"
    camera_intent: str = "curiosity"


@dataclass
class SportsNarrativeReel:
    subject_name: str
    title: str
    target_duration_total_s: float
    beats: list[SportsStoryBeat]
    loop_bridge_line: str
    suggested_hashtags: list[str]

    def to_script_beats(self, language: str = "hi") -> list[dict[str, Any]]:
        """Converts sports beats to pipeline-compatible script beats."""
        result = []
        for idx, b in enumerate(self.beats):
            text = b.hindi_narration if language.startswith("hi") else b.english_narration
            result.append({
                "beat_id": f"beat_{idx+1}_{b.stage_id}",
                "role": b.stage_id,
                "text": text,
                "duration": b.target_duration_s,
                "visual_prompt": b.visual_cue,
                "big_number": b.big_number_callout,
                "camera_move": b.camera_intent,
                "sfx": b.sfx_cue,
            })
        return result


class SportsStoryAgent:
    def __init__(self):
        pass

    def build_vaibhav_suryavanshi_reel(self) -> SportsNarrativeReel:
        """
        Builds the 60s viral documentary script for 13-year-old prodigy Vaibhav Suryavanshi.
        """
        beats = [
            # Beat 1: The Breakthrough Feat Hook (0 - 4.5s)
            SportsStoryBeat(
                stage_id="breakthrough_hook",
                stage_title="1. The Impossible Feat",
                target_duration_s=4.5,
                hindi_narration="तेरह साल की उम्र में जब बच्चे स्कूल बैग संभालते हैं, तब इस लड़के ने पूरे आईपीएल ऑक्शन का इतिहास हिला दिया!",
                english_narration="At just 13 years old, while other kids were doing homework, this boy shook the entire IPL auction history!",
                visual_cue="Hero macro shot of teenage cricket prodigy batting under blazing stadium floodlights, cinematic dust",
                big_number_callout="13 YEARS OLD",
                sfx_cue="Stadium roar + sub-bass riser",
                camera_intent="punch",
            ),
            # Beat 2: Mind-Blowing Records (4.5 - 11.0s)
            SportsStoryBeat(
                stage_id="records_numbers",
                stage_title="2. Monumental Records",
                target_duration_s=6.5,
                hindi_narration="अट्ठावन गेंदों में इंटरनेशनल सेंचुरी, फर्स्ट-क्लास में दोहरा शतक, और राजस्थान रॉयल्स ने लगाई एक करोड़ दस लाख की बोली!",
                english_narration="A 58-ball international century, a first-class double hundred, and Rajasthan Royals signed him for ₹1.1 Crore!",
                visual_cue="Full-screen 160px typography slam: '₹1.1 CRORE / 58 BALLS', dark slate background with gold glow",
                big_number_callout="₹1.1 CRORE",
                sfx_cue="Impact hit thud",
                camera_intent="escalation",
            ),
            # Beat 3: Village Struggle & Sacrifices (11.0 - 20.5s)
            SportsStoryBeat(
                stage_id="village_struggle",
                stage_title="3. Rural Roots & Sacrifices",
                target_duration_s=9.5,
                hindi_narration="लेकिन इस चमक के पीछे है बिहार के समस्तीपुर का वो कच्चा मैदान, जहां पिता संजीव सूर्यवंशी ने बेटे के सपने के लिए अपनी पुश्तैनी ज़मीन तक गिरवी रख दी थी।",
                english_narration="Behind the glamour was a dusty village in Samastipur, Bihar, where father Sanjeev Suryavanshi mortgaged his ancestral farmland for his son's cricket kit.",
                visual_cue="Authentic dusty rural Indian cricket ground, father watching in silence from boundary line, patched shoes",
                big_number_callout=None,
                sfx_cue="Somber acoustic cello / quiet village ambiance",
                camera_intent="curiosity",
            ),
            # Beat 4: Coach & 5 AM Crucible (20.5 - 29.5s)
            SportsStoryBeat(
                stage_id="coach_crucible",
                stage_title="4. Relentless 5 AM Grind",
                target_duration_s=9.0,
                hindi_narration="रोज़ सुबह पांच बजे कड़ाके की ठंड में नेट्स पर पसीना बहाना, और खुद से दोगुनी उम्र के गेंदबाज़ों की 140 की रफ़्तार वाली गेंदों पर लगातार पुल शॉट लगाना।",
                english_narration="Every morning at 5 AM in freezing dawn fog, grinding in the nets, pulling 140 km/h bouncers bowled by men twice his age.",
                visual_cue="Intense close-up of batter's eyes behind helmet grille, sweat dripping, dawn fog in nets",
                big_number_callout="5 AM GRIND",
                sfx_cue="Bat hitting ball crack + heart beat",
                camera_intent="escalation",
            ),
            # Beat 5: Climax Under Pressure (29.5 - 41.5s)
            SportsStoryBeat(
                stage_id="climax_pressure",
                stage_title="5. The Stadium Crucible",
                target_duration_s=12.0,
                hindi_narration="और जब दुनिया के सबसे बड़े दिग्गजों के सामने बल्ला उठा, तो वैभव ने साबित कर दिया कि हुनर किसी उम्र का मोहताज नहीं होता।",
                english_narration="And when he stepped out before the biggest cricket legends in the world, Vaibhav proved that pure genius knows no age limit.",
                visual_cue="Slow-motion majestic lofted cover drive, ball sailing into crowd, stadium fireworks explosion",
                big_number_callout="WORLD RECORD",
                sfx_cue="Cheering crowd roar crescendo + fireworks",
                camera_intent="reveal",
            ),
            # Beat 6: Future Prediction & Infinite Loop Ending (41.5 - 50.0s)
            SportsStoryBeat(
                stage_id="future_prediction_loop",
                stage_title="6. Destiny & Infinite Loop",
                target_duration_s=8.5,
                hindi_narration="यह सिर्फ एक शुरुआत है, क्योंकि भारतीय क्रिकेट का अगला दशक इस नाम के इर्द-गिर्द घूमने वाला है — और यही वजह है कि...",
                english_narration="This is just chapter one, because the next decade of cricket belongs to Vaibhav Suryavanshi — and that is exactly why...",
                visual_cue="Low angle cinematic shot of Vaibhav raising bat to roaring stadium, seamless bridge back to beat 1",
                big_number_callout=None,
                sfx_cue="Uplifting orchestral swell + seamless cut",
                camera_intent="curiosity",
            ),
        ]

        return SportsNarrativeReel(
            subject_name="Vaibhav Suryavanshi",
            title="Vaibhav Suryavanshi: 13-Year-Old Crorepati Cricket Prodigy",
            target_duration_total_s=50.0,
            beats=beats,
            loop_bridge_line="और यही वजह है कि तेरह साल की उम्र में...",
            suggested_hashtags=["#VaibhavSuryavanshi", "#IPL2025", "#CricketProdigy", "#IndianCricket", "#Inspiration", "#UnderdogStory"],
        )

    def generate_custom_sports_reel(
        self,
        athlete_name: str,
        sport: str,
        record_feat: str,
        struggle_detail: str,
        language: str = "hi",
    ) -> SportsNarrativeReel:
        """Generates a custom sports documentary reel for any athlete using the 6-stage arc."""
        if language.startswith("hi"):
            b1_text = f"जब पूरी दुनिया सोच रही थी कि यह नामुमकिन है, तब {athlete_name} ने मैदान पर वो कर दिखाया जो इतिहास में पहले कभी नहीं हुआ!"
            b2_text = f"रिकॉर्ड्स देखिए: {record_feat}! हर खेल विशेषज्ञ हैरान रह गया।"
            b3_text = f"लेकिन इस मुकाम तक पहुंचने के लिए {struggle_detail} और अनगिनत कुर्बानियों का सामना करना पड़ा।"
            b4_text = f"हर सुबह बिना रुके अपनी सीमाओं को तोड़ना, और हर असफलता को अपने खेल की ताक़त बनाना।"
            b5_text = f"और जब सबसे बड़ा लम्हा आया, तो दुनिया ने देखा कि सच्चा चैंपियन दबाव में ही चमकता है।"
            b6_text = f"यह तो बस शुरुआत है, क्योंकि इस खिलाड़ी का सफ़र आने वाली पीढ़ियों को प्रेरित करेगा — और यही वजह है कि..."
        else:
            b1_text = f"When the world thought it was impossible, {athlete_name} stepped onto the field and achieved what had never been done in history!"
            b2_text = f"Look at the record: {record_feat}! Critics and champions were left speechless."
            b3_text = f"Yet behind the victory lay {struggle_detail} and years of unseen sacrifices."
            b4_text = f"Grinding every single dawn, refusing to quit, turning every defeat into unstoppable fuel."
            b5_text = f"And in the ultimate pressure moment, the whole world saw that true legends are born under fire."
            b6_text = f"This is only the beginning of a legacy that will inspire millions — and that is exactly why..."

        beats = [
            SportsStoryBeat("breakthrough_hook", "1. Feat", 4.5, b1_text, b1_text, f"Hero shot of {athlete_name} in action", "RECORD", "riser", "punch"),
            SportsStoryBeat("records_numbers", "2. Numbers", 6.0, b2_text, b2_text, f"Big number typographic card: {record_feat}", "MONUMENTAL", "impact", "escalation"),
            SportsStoryBeat("village_struggle", "3. Struggle", 9.0, b3_text, b3_text, f"Emotional training / background footage of {athlete_name}", None, "somber", "curiosity"),
            SportsStoryBeat("coach_crucible", "4. Crucible", 8.5, b4_text, b4_text, "Sweat, intense training montage", "NO EXCUSES", "heartbeat", "escalation"),
            SportsStoryBeat("climax_pressure", "5. Climax", 11.5, b5_text, b5_text, "Championship winning moment, roaring crowd", "CHAMPION", "cheer", "reveal"),
            SportsStoryBeat("future_prediction_loop", "6. Destiny", 7.5, b6_text, b6_text, f"Hero silhouette of {athlete_name}, loop bridge", None, "orchestral", "curiosity"),
        ]

        return SportsNarrativeReel(
            subject_name=athlete_name,
            title=f"The Untold Rise of {athlete_name}",
            target_duration_total_s=47.0,
            beats=beats,
            loop_bridge_line="And that is why...",
            suggested_hashtags=[f"#{athlete_name.replace(' ', '')}", f"#{sport}", "#Inspiration", "#SportsDocu"],
        )


# Global singleton
sports_story_agent = SportsStoryAgent()
