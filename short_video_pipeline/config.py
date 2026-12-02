from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import hashlib
import os


@dataclass
class BeatSpec:
    beat_id: str
    narration_hi: str
    search_queries: list[str]
    target_duration_s: float = 3.2
    instruct: str | None = None
    motion: str = "push_in"  # push_in | pan_right | pan_left | pull_out


@dataclass
class PipelineConfig:
    topic: str
    job_id: str
    workspace_dir: Path = field(default_factory=lambda: Path("out_short_video"))
    width: int = 1080
    height: int = 1920
    fps: int = 30
    target_total_s: float = 55.0

    # Real media gate: no silent fallback template cards
    min_unique_media_assets: int = 8
    allow_local_media_dir: Path | None = None
    wikimedia_user_agent: str = "ShortVideoPipeline/7.0 (local-windows-renderer)"

    # Canonical Rv Audio voice synthesis (strict, no generic TTS fallback)
    strict_rv_voice_only: bool = True
    voicestudio_base_url: str = field(
        default_factory=lambda: os.getenv("VOICESTUDIO_BASE_URL", "http://localhost:3900/v1").rstrip("/")
    )
    voicestudio_api_key: str = field(
        default_factory=lambda: os.getenv("VOICESTUDIO_API_KEY", "local")
    )
    voicestudio_voice_id: str = field(
        default_factory=lambda: os.getenv("VOICESTUDIO_VOICE_ID", "rv_audio")
    )
    voicestudio_model: str = field(
        default_factory=lambda: os.getenv("VOICESTUDIO_MODEL", "omnivoice")
    )
    voicestudio_language: str = "hi"
    voicestudio_speed: float = 1.12
    voicestudio_seed: int | None = 42
    edge_tts_voice: str = "hi-IN-MadhurNeural"

    # Audio mixing & LUFS target
    music_bed_path: Path | None = None
    music_gain_db: float = -16.0
    duck_amount_db: float = -8.0
    target_lufs: float = -14.0
    true_peak_dbtp: float = -1.0

    # Windows QSV encoding with libx264 fallback
    prefer_qsv: bool = True
    qsv_quality: int = 23
    crf_fallback: int = 20

    # QA thresholds
    max_duplicate_keyframe_ratio: float = 0.20
    smoke_test_seconds: float | None = None

    @property
    def topic_hash(self) -> str:
        return hashlib.sha256(self.topic.strip().lower().encode("utf-8")).hexdigest()[:12]

    @property
    def job_dir(self) -> Path:
        return self.workspace_dir / f"{self.job_id}_{self.topic_hash}"

    @property
    def cache_dir(self) -> Path:
        return self.workspace_dir / ".cache"

    def ensure_dirs(self) -> None:
        for d in (
            self.workspace_dir,
            self.job_dir,
            self.job_dir / "media",
            self.job_dir / "audio",
            self.job_dir / "captions",
            self.job_dir / "clips",
            self.job_dir / "qa",
            self.cache_dir / "tts",
            self.cache_dir / "media",
        ):
            d.mkdir(parents=True, exist_ok=True)


def default_stepwells_beats() -> list[BeatSpec]:
    """Tighter ~54s Hindi script with natural punctuation and brisk pacing."""
    return [
        BeatSpec(
            beat_id="hook",
            narration_hi="ज़मीन के नीचे छिपे ये प्राचीन बावड़ी इंजीनियरिंग के कमाल थे।",
            search_queries=["Chand Baori Abhaneri stepwell architecture India", "Rani ki Vav Patan stepwell"],
            target_duration_s=3.4,
            instruct="Crisp, hooky documentary opening in Hindi",
            motion="push_in",
        ),
        BeatSpec(
            beat_id="origin_1",
            narration_hi="सदियों पहले शुष्क इलाकों में बारिश की हर बूंद सहेजने के लिए इन्हें बनाया गया।",
            search_queries=["Chand Baori steps geometry India", "ancient Indian stepwell water architecture"],
            target_duration_s=3.8,
            instruct="Engaging historical narration",
            motion="pan_right",
        ),
        BeatSpec(
            beat_id="origin_2",
            narration_hi="उल्टे पिरामिड जैसी सीढ़ियां जलस्तर घटने-बढ़ने पर भी पानी तक पहुंच देती थीं।",
            search_queries=["Chand Baori geometric stairs Rajasthan", "stepwell descending steps India"],
            target_duration_s=3.8,
            instruct="Clear, informative tone",
            motion="pull_out",
        ),
        BeatSpec(
            beat_id="decline",
            narration_hi="आधुनिक पाइपलाइन और कंक्रीट के दौर में कई बावड़ियां उपेक्षित रह गईं।",
            search_queries=["abandoned historic stepwell India stone", "old stone well ruins India", "Agrasen ki Baoli Delhi stone"],
            target_duration_s=3.5,
            instruct="Slightly reflective documentary tone",
            motion="pan_left",
        ),
        BeatSpec(
            beat_id="rani_vav",
            narration_hi="पाटन की रानी की वाव जैसी संरचनाएं कला और जल प्रबंधन का संगम हैं।",
            search_queries=["Rani ki Vav sculptures Patan Gujarat", "Rani ki Vav stepwell architecture"],
            target_duration_s=3.8,
            instruct="Admiring, vivid narration",
            motion="push_in",
        ),
        BeatSpec(
            beat_id="cooling_1",
            narration_hi="गहराई में जाने पर हवा का तापमान बाहर के मुकाबले काफी ठंडा रहता था।",
            search_queries=["Rani ki Vav subterranean galleries", "deep stone corridor stepwell India", "Adalaj stepwell Gujarat architecture"],
            target_duration_s=3.5,
            instruct="Steady explanatory pace",
            motion="pan_right",
        ),
        BeatSpec(
            beat_id="filtration",
            narration_hi="रेतीली और पथरीली परतों से छनकर भूजल प्राकृतिक रूप से संचित होता था।",
            search_queries=["Chand Baori water well masonry", "Agrasen ki Baoli Delhi steps", "ancient Indian stepwell masonry"],
            target_duration_s=3.6,
            instruct="Clear technical explanation",
            motion="pull_out",
        ),
        BeatSpec(
            beat_id="community",
            narration_hi="गर्मियों में ये सीढ़ियां लोगों के ठहरने और सामुदायिक जुड़ाव की जगह बनती थीं।",
            search_queries=["Adalaj stepwell subterranean pavilion", "traditional Indian pavilion pillars stone stepwell"],
            target_duration_s=3.6,
            instruct="Warm narrative cadence",
            motion="pan_left",
        ),
        BeatSpec(
            beat_id="revival",
            narration_hi="आज जल संकट के दौर में इन पारंपरिक जल स्रोतों का पुनरुद्धार बेहद अहम है।",
            search_queries=["Agrasen ki Baoli Delhi steps", "Adalaj stepwell Gujarat architecture"],
            target_duration_s=3.6,
            instruct="Forward-looking documentary voice",
            motion="push_in",
        ),
        BeatSpec(
            beat_id="outro",
            narration_hi="क्या शहरों की प्यास बुझाने में ये प्राचीन बावड़ियां फिर रास्ता दिखा सकती हैं?",
            search_queries=["Chand Baori sunset architecture Rajasthan", "Rani ki Vav wide view Gujarat"],
            target_duration_s=3.8,
            instruct="Thought-provoking closing question",
            motion="pull_out",
        ),
    ]
