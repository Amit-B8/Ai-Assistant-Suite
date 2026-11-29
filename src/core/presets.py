"""Persona descriptions shared by prompts, local demos, and the UI."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Preset:
    instruction: str
    heading: str
    question_focus: str


PRESETS = {
    "General Reader": Preset("Use clear, plain-English explanations for everyday readers.", "Key ideas", "key idea"),
    "Student": Preset("Emphasize study notes, exam-style questions, and definitions.", "Study notes", "study fact"),
    "Professional": Preset("Use an executive tone. Emphasize key takeaways and explicitly stated action items; never invent tasks.",
                           "Executive takeaways", "workplace takeaway"),
    "Researcher": Preset("Preserve technical depth, methodology, limitations, and precise source citations where provided.",
                         "Evidence and methodology", "evidence detail"),
}


def get_preset(name="General Reader") -> Preset:
    try:
        return PRESETS[name]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Unknown persona: {name}") from exc
