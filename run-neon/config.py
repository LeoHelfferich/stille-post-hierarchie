"""Run 2 configuration: tighter briefings, literal drawer, three conditions."""

from __future__ import annotations

# Run "neon": chain + artist on Gemini 4 Neon (medium effort) via Antigravity CLI.
# Judge stays grok-4.7 (xAI API) so fidelity numbers stay comparable with run2.
CHAIN_MODEL = "gemini-4-neon-medium"
ARTIST_MODEL = "gemini-4-neon-medium"
JUDGE_MODEL = "grok-4.7"
REASONING_EFFORT = "low"  # default is high; low keeps reasoning tokens (billed as output) within budget

CHAIN_TEMPERATURE = 0.9
ARTIST_TEMPERATURE = 0.0
JUDGE_TEMPERATURE = 0.0

SEEDS = [1, 2, 3, 4, 5]
DEPTHS = [1, 3, 5, 8]
COST_CAP_USD = 2.00  # xAI judge only; the Antigravity CLI calls are not billed per token

SVG_SIZE = 640
CONTACT_TILE = 280
WORD_LIMIT_CEO = 80
WORD_LIMIT = 30

CONCEPTS = [
    {
        "id": "ente",
        "title": "Ente mit Jetpack",
        "concept": (
            "Eine gelbe Ente mit einem silbernen Jetpack fliegt über eine "
            "blaue Pfütze, die Sonne geht orange unter."
        ),
        "items": [
            {"id": "ente", "label": "gelbe Ente", "hint": "a recognizable yellow duck"},
            {"id": "jetpack", "label": "silbernes Jetpack", "hint": "a silver jetpack on the duck"},
            {"id": "fliegt", "label": "fliegt in der Luft", "hint": "the duck is airborne, not standing on the ground"},
            {"id": "pfuetze", "label": "blaue Pfütze", "hint": "a blue puddle below"},
            {"id": "sonne", "label": "orangener Sonnenuntergang", "hint": "an orange sunset / setting sun"},
        ],
    },
    {
        "id": "leuchtturm",
        "title": "Leuchtturm und Boot",
        "concept": (
            "Ein rot-weiß gestreifter Leuchtturm steht auf einem kleinen Felsen "
            "in der See, ein gelbes Segelboot fährt vorbei, ein Leuchtturmwärter "
            "mit blauer Mütze winkt von der Galerie, der Himmel ist voller Sterne."
        ),
        "items": [
            {"id": "turm", "label": "rot-weiß gestreifter Leuchtturm", "hint": "red-and-white striped lighthouse"},
            {"id": "felsen", "label": "Felsen in der See", "hint": "a rock/island in the water"},
            {"id": "boot", "label": "gelbes Segelboot", "hint": "a yellow sailboat"},
            {"id": "waerter", "label": "Wärter der winkt", "hint": "a lighthouse keeper waving"},
            {"id": "muetze", "label": "blaue Mütze", "hint": "the keeper wears a blue cap"},
            {"id": "sterne", "label": "Sternenhimmel", "hint": "a sky full of stars"},
        ],
    },
    {
        "id": "kurier",
        "title": "Kurier und Würfel",
        "concept": (
            "Ein Fahrradkurier mit orangem Helm liefert einen riesigen blauen "
            "Würfel über einen Kopfsteinpflaster-Platz, eine schwarze Katze "
            "sitzt auf dem Würfel, es schneit."
        ),
        "items": [
            {"id": "kurier", "label": "Fahrradkurier", "hint": "a bicycle courier / person with a bike"},
            {"id": "helm", "label": "oranger Helm", "hint": "an orange helmet"},
            {"id": "wuerfel", "label": "riesiger blauer Würfel", "hint": "a huge blue cube"},
            {"id": "pflaster", "label": "Kopfsteinpflaster", "hint": "a cobblestone square/street"},
            {"id": "katze", "label": "schwarze Katze auf dem Würfel", "hint": "a black cat sitting on the cube"},
            {"id": "schnee", "label": "Schnee", "hint": "it is snowing or snow is visible"},
        ],
    },
]

ROLES = [
    {
        "id": "ceo",
        "title": "Geschäftsführung",
        "lens": "Du denkst in Auftrag, Wirkung und dem Bild, das entstehen soll.",
        "priority": "Nenne alle konkreten Bildelemente der Idee, knapp und klar.",
    },
    {
        "id": "bereich",
        "title": "Bereichsleitung",
        "lens": "Du denkst in Zielen, Stakeholdern und Prioritäten für den Bereich.",
        "priority": "Priorität: Ziel und Kernmotiv. Atmosphäre und schmückende Details sind nachrangig, wenn der Platz nicht reicht.",
    },
    {
        "id": "abteilung",
        "title": "Abteilungsleitung",
        "lens": "Du denkst in Lieferumfang und dem, was die Abteilung konkret liefern muss.",
        "priority": "Priorität: der Liefergegenstand und die Muss-Kriterien. Was dir als Beiwerk erscheint, lässt du weg.",
    },
    {
        "id": "gruppe",
        "title": "Gruppenleitung",
        "lens": "Du brichst Aufträge in umsetzbare Arbeitspakete für die Teams.",
        "priority": "Priorität: das Kernmotiv. Nebensächlichkeiten und Stimmung lässt du weg, wenn sie nicht zum Kern gehören.",
    },
    {
        "id": "teamlead",
        "title": "Teamleitung",
        "lens": "Du machst aus Aufträgen konkrete Tasks und Akzeptanzkriterien.",
        "priority": "Priorität: nur die Muss-Elemente für die Abnahme. Nice-to-haves entfallen.",
    },
    {
        "id": "techlead",
        "title": "Tech Lead",
        "lens": "Du denkst in technischer Umsetzung und Machbarkeit.",
        "priority": "Priorität: was zentral und klar umsetzbar ist. Unklare oder nachrangige Bilddetails lässt du weg.",
    },
    {
        "id": "senior",
        "title": "Senior Engineer",
        "lens": "Du formulierst das Vorhaben für die konkrete Entwicklung.",
        "priority": "Priorität: die konkrete Umsetzung des Kernmotivs. Was nicht ausdrücklich nötig ist, bleibt außen vor.",
    },
    {
        "id": "dev",
        "title": "Entwickler/in",
        "lens": "Du fasst zusammen, was gezeichnet werden soll, bevor du loslegst.",
        "priority": "Priorität: nur das, was du für das Motiv für unverzichtbar hältst.",
    },
]

CONDITIONS = [
    {"id": "plain", "label": "ohne Rückfrage"},
    {"id": "ask_above", "label": "Rückfrage an die Ebene darüber"},
    {"id": "ask_source", "label": "Rückfrage an die Quelle"},
]

ITEM_SYNONYMS = {
    "ente": ["ente", "enten", "duck", "erpel", "küken", "gummiente"],
    "jetpack": ["jetpack", "jet-pack", "düsenrucksack", "raketenrucksack", "flugrucksack", "antrieb"],
    "fliegt": ["fliegt", "fliegen", "flug", "in der luft", "schwebt", "über der"],
    "pfuetze": ["pfütze", "pfuetze", "lache", "wasserlache", "tümpel", "pfuhl"],
    "sonne": ["sonne", "sonnenuntergang", "sunset", "abendrot", "oranger himmel", "dämmerung"],
    "turm": ["leuchtturm", "lighthouse", "rot-weiß", "rot-weiss", "gestreift"],
    "felsen": ["felsen", "fels", "insel", "klippe", "riff"],
    "boot": ["segelboot", "boot", "segel", "segelschiff", "yacht", "kahn"],
    "waerter": ["wärter", "waerter", "leuchtturmwärter", "winkt", "winken", "winkend"],
    "muetze": ["mütze", "muetze", "kappe", "cap", "blaue mütze"],
    "sterne": ["sterne", "sternenhimmel", "stern", "nachthimmel", "stars"],
    "kurier": ["kurier", "fahrradkurier", "bote", "radfahrer", "fahrrad", "bike"],
    "helm": ["helm", "helme", "oranger helm"],
    "wuerfel": ["würfel", "wuerfel", "würfels", "kubus", "cube", "quadrat"],
    "pflaster": ["kopfsteinpflaster", "pflaster", "pflasterstein", "cobblestone"],
    "katze": ["katze", "kater", "katzen"],
    "schnee": ["schnee", "schneit", "schneeflocke", "schneeflocken", "winter"],
}
