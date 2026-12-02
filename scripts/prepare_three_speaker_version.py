"""Prepare a timed three-speaker recording script."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = json.loads((ROOT / "docs/receipts/slides-content.json").read_text())
times = [
    ("0:00", "0:20"),
    ("0:20", "1:00"),
    ("1:00", "1:50"),
    ("1:50", "2:40"),
    ("2:40", "3:35"),
    ("3:35", "4:15"),
    ("4:15", "5:00"),
    ("5:00", "5:45"),
    ("5:45", "6:10"),
    ("6:10", "6:50"),
    ("6:50", "7:30"),
    ("7:30", "8:15"),
    ("8:15", "8:45"),
    ("8:45", "9:30"),
]
for i, slide in enumerate(spec["slides"]):
    slide["speaker"] = (
        "Ali"
        if i < 5
        else "Harini"
        if i < 9
        else "Arfan"
        if i < 13
        else "Ali"
        if i == 13
        else "Optional appendix"
    )
    slide["timing"] = "–".join(times[i]) if i < 14 else "Outside the ten-minute recording"

spec["slides"][0]["narration"] = (
    "Hi, we're Ali, Harini and Arfan. Our project asks whether recent measurements can predict chloride at a stream's next monitoring visit. I'll introduce the data and modelling approach, Harini will explain the main results, and Arfan will cover the additional experiments and conclusions."
)
spec["slides"][4]["narration"] = (
    spec["slides"][4]["narration"].removesuffix(
        " Harini will now explain how these models performed."
    )
    + " Harini will now explain how these models performed."
)
spec["slides"][5]["narration"] = "Thanks, Ali. " + spec["slides"][5]["narration"].removeprefix(
    "Thanks, Ali. "
)
spec["slides"][8]["narration"] = (
    "We also checked earlier years and a different training loss. The backtest module forecasts 2016 through 2020 with expanding fitting histories and separately determined station eligibility. The median beats both squared-error and absolute-error boosting in every fold. These settings came from later validation years, so this is exploratory. Arfan will explain the classifier and sensitivity checks."
)
spec["slides"][9]["narration"] = "Thanks, Harini. " + spec["slides"][9]["narration"].removeprefix(
    "Thanks, Harini. "
)
spec["slides"][12]["narration"] = (
    "The seasonal median is the strongest tested benchmark for average absolute error. Choosing an event detector requires costs for misses and false alarms. The primary models omit physical drivers. Further work needs validated river matching and prospective availability checks. The broader lesson is to test strong baselines and choose metrics that match the monitoring decision."
)
spec["main_slide_count"] = 14
output = ROOT / "docs/receipts/slides-three-speakers.json"
output.write_text(json.dumps(spec, indent=2) + "\n")
lines = [
    "MSE 446 — THREE-SPEAKER VIDEO TRANSCRIPT",
    "",
    "Technical presentation: approximately 9:30. Timing requires rehearsal.",
    "Ali: slides 1–5 and closing slide 14. Harini: slides 6–9. Arfan: slides 10–13.",
    "Slides 15–18 are optional supporting material, outside this script.",
    "Keep all three speakers visible and audible.",
    "",
]
for i, s in enumerate(spec["slides"][:14], 1):
    lines += [
        "=" * 70,
        f"SLIDE {i}: {s['title']}",
        f"SPEAKER: {s['speaker']}    TARGET: {s['timing']}",
        "",
        s["narration"],
        "",
    ]
lines += [
    "REHEARSAL CHECK",
    "Run one uninterrupted rehearsal. Keep handoffs short and pause for the key figures. Verify the final recording duration.",
]
(ROOT / "deliverables/video-transcript-three-speakers.txt").write_text("\n".join(lines) + "\n")
print("Prepared three-speaker transcript and 18-slide specification")
