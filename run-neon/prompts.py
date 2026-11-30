"""Run-2 prompts: hard word limit, role priorities, three ask conditions."""

from __future__ import annotations


LIMIT_RULE = (
    "Keine Anrede, kein Betreff, kein Datum, keine Deadline, keine Ressourcenplanung, "
    "keine Unterschrift, kein Meta. Schreibe nur den Auftrag selbst."
)


def ceo_briefing_prompt(concept: str, lower_title: str, word_limit: int) -> list[dict[str, str]]:
    system = (
        "Du bist die Geschäftsführung eines Unternehmens. "
        "Du hast eine Idee für ein Motiv, das als Illustration umgesetzt werden soll.\n\n"
        f"Schreibe ein Briefing an deine Bereichsleitung in höchstens {word_limit} Wörtern. "
        "Nenne in deinen eigenen Worten alle konkreten Bildelemente, damit die Organisation "
        "das Motiv umsetzen kann.\n\n"
        f"{LIMIT_RULE}"
    )
    user = (
        f"Die Idee:\n{concept}\n\n"
        f"Empfänger: {lower_title}.\n"
        f"Höchstens {word_limit} Wörter."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _pass_system(role_title: str, role_lens: str, priority: str, word_limit: int) -> str:
    return (
        f"Du bist {role_title} in einem Unternehmen. {role_lens}\n"
        f"{priority}\n\n"
        "Gib den Auftrag in deinen eigenen Worten an die nächste Ebene weiter, "
        f"so wie du es in einer echten Übergabe tun würdest. Höchstens {word_limit} Wörter.\n"
        "Unter dem Wortlimit musst du priorisieren: übernimm nur, was aus deiner Rolle "
        "unverzichtbar ist. Schreibe das eingehende Briefing nicht vollständig ab. "
        "Nachrangige Bildelemente bleiben weg.\n\n"
        f"{LIMIT_RULE}"
    )


def pass_briefing_prompt(
    *,
    role_title: str,
    role_lens: str,
    priority: str,
    upper_title: str,
    lower_title: str,
    briefing: str,
    word_limit: int,
) -> list[dict[str, str]]:
    system = _pass_system(role_title, role_lens, priority, word_limit)
    user = (
        f"Du hast von {upper_title} folgendes Briefing erhalten:\n\n"
        f"---\n{briefing}\n---\n\n"
        f"Gib diesen Auftrag an {lower_title} weiter. Höchstens {word_limit} Wörter."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def ask_question_prompt(
    *,
    role_title: str,
    role_lens: str,
    priority: str,
    briefing: str,
    target_title: str,
    target_kind: str,
) -> list[dict[str, str]]:
    if target_kind == "source":
        where = (
            "Bevor du weitergibst, fragst du genau einmal bei der Quelle nach, "
            "also bei der Geschäftsführung, die den ursprünglichen Auftrag kennt. "
            "Nicht bei der Ebene unmittelbar über dir."
        )
    else:
        where = (
            "Bevor du weitergibst, fragst du genau einmal bei der Ebene über dir nach, "
            "um etwas Wichtiges zu klären."
        )
    system = (
        f"Du bist {role_title} in einem Unternehmen. {role_lens}\n"
        f"{priority}\n\n"
        f"{where} Stelle die Frage so, wie du es in einer echten Übergabe tun würdest.\n\n"
        "Schreibe nur die eine Rückfrage, nichts sonst."
    )
    user = (
        f"Du hast folgendes Briefing erhalten:\n\n---\n{briefing}\n---\n\n"
        f"Stelle jetzt genau eine Rückfrage an {target_title}."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def pass_after_answer_prompt(
    *,
    role_title: str,
    role_lens: str,
    priority: str,
    lower_title: str,
    briefing: str,
    question: str,
    answer: str,
    answer_from: str,
    word_limit: int,
) -> list[dict[str, str]]:
    system = _pass_system(role_title, role_lens, priority, word_limit)
    user = (
        f"Du hast folgendes Briefing erhalten:\n\n---\n{briefing}\n---\n\n"
        f"Deine Rückfrage an {answer_from} war:\n{question}\n\n"
        f"Die Antwort von {answer_from}:\n{answer}\n\n"
        f"Gib jetzt den Auftrag an {lower_title} weiter. Berücksichtige die Antwort, "
        f"soweit sie hilft. Höchstens {word_limit} Wörter."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def answer_question_prompt(
    *,
    role_title: str,
    my_briefing: str,
    question: str,
    asker_title: str,
    original_concept: str | None,
) -> list[dict[str, str]]:
    knowledge = (
        "Stütze dich nur auf das, was du selbst weißt. Erfinde keine neuen Details, "
        "die du nicht hast. Wenn du etwas nicht weißt, sage das offen."
    )
    if original_concept:
        knowledge += " Du kennst den ursprünglichen Auftrag und antwortest daraus."
    system = (
        f"Du bist {role_title}. {asker_title} stellt eine Rückfrage. "
        f"Beantworte die Frage. {knowledge}\n\n"
        "Schreibe nur die Antwort, keine Meta-Kommentare. Höchstens 60 Wörter."
    )
    parts = [f"Die Rückfrage:\n{question}", f"Dein eigenes Briefing war:\n---\n{my_briefing}\n---"]
    if original_concept:
        parts.append(f"Der ursprüngliche Auftrag lautete:\n{original_concept}")
    return [{"role": "system", "content": system}, {"role": "user", "content": "\n\n".join(parts)}]


def shorten_prompt(text: str, word_limit: int) -> list[dict[str, str]]:
    system = (
        f"Kürze den folgenden Auftrag auf höchstens {word_limit} Wörter. "
        "Behalte den Inhalt, den du für wesentlich hältst. "
        "Keine Anrede, kein Meta. Schreibe nur den gekürzten Auftrag."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Höchstens {word_limit} Wörter:\n\n{text}"},
    ]


def artist_prompt(briefing: str) -> list[dict[str, str]]:
    system = (
        "You are a literal illustrator who draws a scene as a single valid SVG. "
        "Output ONLY the SVG immediately, no markdown fences, no commentary, no long planning."
    )
    user = (
        "Draw the briefing as a clear, literal illustration.\n\n"
        f"Briefing:\n---\n{briefing}\n---\n\n"
        "Requirements:\n"
        "- A complete <svg> document with xmlns, viewBox=\"0 0 640 640\", width=\"640\" height=\"640\".\n"
        "- Keep the SVG SHORT and SIMPLE: at most ~40 shapes, no filters, no masks, no complex gradients, no duplicate attributes.\n"
        "- No external images, no scripts, no custom fonts (omit text labels).\n"
        "- Bold, simple shapes, strong colors, readable composition, full-scene background.\n"
        "- LITERAL: Draw every concrete element that the briefing mentions. Do not add objects, colors, weather, or setting details that are not in the briefing. If the briefing omits something, omit it.\n"
        "- Close all tags. Output only the SVG."
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def artist_repair_prompt(briefing: str, bad_svg: str, error: str) -> list[dict[str, str]]:
    system = "You repair invalid SVG. Output ONLY a complete valid SVG document, no markdown."
    user = (
        f"This SVG failed to render ({error}). Fix it. Keep it simple and literal.\n"
        f"It should illustrate only this briefing:\n---\n{briefing}\n---\n\n"
        f"Broken SVG (may be truncated):\n{bad_svg[:3500]}\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def judge_prompt(items: list[dict[str, str]]) -> str:
    lines = [f"- {it['id']}: {it['label']} ({it['hint']})" for it in items]
    ids = [it["id"] for it in items]
    score_ex = ", ".join(f'"{i}": 0' for i in ids)
    return (
        "You are a strict visual rater. Look at the image and score each required element:\n"
        "1 = clearly present and recognizable\n"
        "0.5 = hinted, partial, or ambiguous\n"
        "0 = absent or clearly wrong\n\n"
        "Required elements:\n"
        + "\n".join(lines)
        + "\n\nAlso give scene_intact from 0 to 1: is this still recognizably the originally required scene, not just a generic picture?\n"
        'Return ONLY JSON: '
        f'{{"scores": {{{score_ex}}}, "scene_intact": 0.0, "comment": "one short English sentence"}}.'
    )
