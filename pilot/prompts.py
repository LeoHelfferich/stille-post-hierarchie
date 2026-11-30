"""German role prompts. Agents are not told to distort; they just hand work down."""

from __future__ import annotations


def ceo_briefing_prompt(concept: str, lower_title: str) -> list[dict[str, str]]:
    system = (
        "Du bist die Geschäftsführung eines Unternehmens. "
        "Du hast eine Idee für ein Motiv, das als Illustration umgesetzt werden soll.\n\n"
        "Schreibe ein kurzes Briefing an deine Bereichsleitung. Beschreibe in deinen "
        "eigenen Worten, was auf der Illustration zu sehen sein soll, damit die "
        "Organisation das Motiv umsetzen kann.\n\n"
        "Schreibe nur das Briefing. Keine Anrede-Floskeln, keine Unterschrift, "
        "keine Meta-Kommentare."
    )
    user = (
        f"Die Idee:\n{concept}\n\n"
        f"Empfänger des Briefings: {lower_title}."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def pass_briefing_prompt(
    *,
    role_title: str,
    role_lens: str,
    upper_title: str,
    lower_title: str,
    briefing: str,
) -> list[dict[str, str]]:
    system = (
        f"Du bist {role_title} in einem Unternehmen. {role_lens}\n\n"
        "Du gibst einen Auftrag in deinen eigenen Worten an die nächste Ebene weiter, "
        "so wie du es in einer echten Übergabe tun würdest. Schreib ein kurzes, klares "
        "Briefing. Schreibe nur das Briefing, keine Meta-Kommentare."
    )
    user = (
        f"Du hast von {upper_title} folgendes Briefing erhalten:\n\n"
        f"---\n{briefing}\n---\n\n"
        f"Gib diesen Auftrag an {lower_title} weiter."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def ask_question_prompt(
    *,
    role_title: str,
    role_lens: str,
    upper_title: str,
    lower_title: str,
    briefing: str,
) -> list[dict[str, str]]:
    system = (
        f"Du bist {role_title} in einem Unternehmen. {role_lens}\n\n"
        "Bevor du einen Auftrag weitergibst, fragst du genau einmal bei der Ebene "
        "über dir nach, um etwas Wichtiges zu klären. Stelle die Frage so, wie du es "
        "in einer echten Übergabe tun würdest.\n\n"
        "Schreibe nur die eine Rückfrage, nichts sonst."
    )
    user = (
        f"Du hast von {upper_title} folgendes Briefing erhalten:\n\n"
        f"---\n{briefing}\n---\n\n"
        f"Du sollst den Auftrag danach an {lower_title} weitergeben. "
        "Stelle jetzt genau eine Rückfrage an die Ebene über dir."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def pass_after_answer_prompt(
    *,
    role_title: str,
    role_lens: str,
    upper_title: str,
    lower_title: str,
    briefing: str,
    question: str,
    answer: str,
) -> list[dict[str, str]]:
    system = (
        f"Du bist {role_title} in einem Unternehmen. {role_lens}\n\n"
        "Gib den Auftrag in deinen eigenen Worten an die nächste Ebene weiter, "
        "so wie du es in einer echten Übergabe tun würdest. Berücksichtige die "
        "Antwort auf deine Rückfrage, soweit sie hilft. Schreib ein kurzes, klares "
        "Briefing. Schreibe nur das Briefing, keine Meta-Kommentare."
    )
    user = (
        f"Du hast von {upper_title} folgendes Briefing erhalten:\n\n"
        f"---\n{briefing}\n---\n\n"
        f"Deine Rückfrage war:\n{question}\n\n"
        f"Die Antwort von {upper_title}:\n{answer}\n\n"
        f"Gib jetzt den Auftrag an {lower_title} weiter."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def answer_question_prompt(
    *,
    role_title: str,
    my_briefing: str,
    question: str,
    lower_title: str,
    original_concept: str | None,
) -> list[dict[str, str]]:
    knowledge = (
        "Stütze dich nur auf das, was du selbst weißt. Erfinde keine neuen Details, "
        "die du nicht hast. Wenn du etwas nicht weißt, sage das offen."
    )
    if original_concept:
        knowledge += (
            " Du kennst den ursprünglichen Auftrag und darfst daraus antworten."
        )
    system = (
        f"Du bist {role_title}. Ein Mitglied der nächsten Ebene stellt eine Rückfrage "
        f"zu deinem Briefing. Beantworte die Frage. {knowledge}\n\n"
        "Schreibe nur die Antwort, keine Meta-Kommentare."
    )
    parts = [
        f"{lower_title} hat dein Briefing erhalten und fragt nach:\n\n{question}\n",
        f"Dein Briefing an diese Ebene war:\n---\n{my_briefing}\n---",
    ]
    if original_concept:
        parts.append(f"Dein ursprünglicher Auftrag lautete:\n{original_concept}")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(parts)}]


def artist_prompt(briefing: str) -> list[dict[str, str]]:
    system = (
        "You are a software engineer who draws a scene as a single valid SVG. "
        "Output ONLY the SVG, no markdown fences, no commentary."
    )
    user = (
        "Draw the following briefing as a clear illustration.\n\n"
        f"Briefing:\n---\n{briefing}\n---\n\n"
        "Requirements:\n"
        "- A complete <svg> document with xmlns, viewBox=\"0 0 640 640\", width=\"640\" height=\"640\".\n"
        "- Keep the SVG SHORT and SIMPLE: at most ~40 shapes, no filters, no masks, no gradients if they are complex, no duplicate attributes.\n"
        "- No external images, no scripts, no custom fonts (omit text labels if needed).\n"
        "- Bold, simple shapes, strong colors, readable composition, full-scene background.\n"
        "- Depict every concrete element mentioned in the briefing.\n"
        "- Do not invent a completely different scene; follow the briefing.\n"
        "- Close all tags. Output only the SVG."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def artist_repair_prompt(briefing: str, bad_svg: str, error: str) -> list[dict[str, str]]:
    system = "You repair invalid SVG. Output ONLY a complete valid SVG document, no markdown."
    user = (
        f"This SVG failed to render ({error}). Fix it.\n"
        f"It should illustrate this briefing:\n---\n{briefing}\n---\n\n"
        f"Broken SVG (may be truncated):\n{bad_svg[:4000]}\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def judge_prompt(items: list[dict[str, str]]) -> str:
    lines = []
    for it in items:
        lines.append(f"- {it['id']}: {it['label']} ({it['hint']})")
    item_ids = ", ".join(it["id"] for it in items)
    return (
        "You are a strict visual rater. Look at the image and score each required element:\n"
        "1 = clearly present and recognizable\n"
        "0.5 = hinted, partial, or ambiguous\n"
        "0 = absent or clearly wrong\n\n"
        "Required elements:\n"
        + "\n".join(lines)
        + "\n\nAlso give scene_intact from 0 to 1: is this still recognizably the originally required scene, not just a generic picture?\n"
        "Return ONLY JSON of the form "
        f'{{"scores": {{{", ".join(repr(i) + ": 0|0.5|1" for i in item_ids.split(", "))}}}, "scene_intact": 0.0, "comment": "one short English sentence"}}.'
    )
