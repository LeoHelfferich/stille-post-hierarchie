"""Pilot configuration for 'Stille Post durch die Hierarchie'."""

from __future__ import annotations

# Cheap but capable. Flash for SVG/judge quality, still well under the budget.
CHAIN_MODEL = "google/gemini-2.5-flash-lite"
ARTIST_MODEL = "google/gemini-2.5-flash"
JUDGE_MODEL = "google/gemini-2.5-flash"

# Temperature: chain should vary across seeds; artist a bit lower for valid SVG.
CHAIN_TEMPERATURE = 0.9
ARTIST_TEMPERATURE = 0.6
JUDGE_TEMPERATURE = 0.0

SEEDS = [1, 2]
DEPTHS = [1, 3, 5, 8]  # briefing index (1-based): CEO=1 ... Entwickler=8
COST_CAP_USD = 3.00  # stay under ~3 EUR

SVG_SIZE = 640
CONTACT_TILE = 360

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

# 8 briefing authors. The SVG artist is a separate, constant agent
# so drawing skill stays fixed and only the briefing changes.
ROLES = [
    {
        "id": "ceo",
        "title": "Geschäftsführung",
        "lens": "Du denkst in Auftrag, Wirkung und dem Bild, das entstehen soll.",
    },
    {
        "id": "bereich",
        "title": "Bereichsleitung",
        "lens": "Du denkst in Zielen, Stakeholdern und Prioritäten für den Bereich.",
    },
    {
        "id": "abteilung",
        "title": "Abteilungsleitung",
        "lens": "Du denkst in Lieferumfang, Ressourcen und dem, was die Abteilung konkret liefern muss.",
    },
    {
        "id": "gruppe",
        "title": "Gruppenleitung",
        "lens": "Du koordinierst mehrere Teams und brichst Aufträge in umsetzbare Arbeitspakete.",
    },
    {
        "id": "teamlead",
        "title": "Teamleitung",
        "lens": "Du machst aus Aufträgen konkrete Tasks und Akzeptanzkriterien für dein Team.",
    },
    {
        "id": "techlead",
        "title": "Tech Lead",
        "lens": "Du denkst in technischer Umsetzung, Machbarkeit und dem, was gebaut werden soll.",
    },
    {
        "id": "senior",
        "title": "Senior Engineer",
        "lens": "Du denkst schon in der konkreten Umsetzung und formulierst das Vorhaben für die Entwicklung.",
    },
    {
        "id": "dev",
        "title": "Entwickler/in",
        "lens": "Du fasst zusammen, was genau gezeichnet bzw. gebaut werden soll, bevor du loslegst.",
    },
]

CONDITIONS = [
    {"id": "plain", "label": "ohne Rückfrage"},
    {"id": "askback", "label": "mit einer Rückfrage"},
]

# Synonyms for a cheap text-coverage check (no extra model call).
ITEM_SYNONYMS = {
    "ente": ["ente", "enten", "duck", "erpel", "küken"],
    "jetpack": ["jetpack", "jet-pack", "düsenrucksack", "raketenrucksack", "flugrucksack", "antrieb"],
    "fliegt": ["fliegt", "fliegen", "flug", "in der luft", "schwebt", "über der"],
    "pfuetze": ["pfütze", "pfuetze", "lache", "wasserlache", "tümpel", "pfuhl"],
    "sonne": ["sonne", "sonnenuntergang", "sunset", "abendrot", "oranger himmel", "dämmerung"],
    "turm": ["leuchtturm", "lighthouse", "rot-weiß", "rot-weiss", "gestreift"],
    "felsen": ["felsen", "fels", "insel", "klippe", "riff"],
    "boot": ["segelboot", "boot", "segel", "segelSchiff", "yacht", "kahn"],
    "waerter": ["wärter", "waerter", "leuchtturmwärter", "winkt", "winken", "winkend"],
    "muetze": ["mütze", "muetze", "kappe", "cap", "blaue mütze"],
    "sterne": ["sterne", "sternenhimmel", "stern", "nachtHimmel", "stars"],
    "kurier": ["kurier", "fahrradkurier", "bote", "radfahrer", "fahrrad", "bike"],
    "helm": ["helm", "helme", "oranger helm"],
    "wuerfel": ["würfel", "wuerfel", "würfels", "kubus", "cube", "quadrat"],
    "pflaster": ["kopfsteinpflaster", "pflaster", "pflasterstein", "cobblestone"],
    "katze": ["katze", "kater", "katzen"],
    "schnee": ["schnee", "schneit", "schneeflocke", "schneeflocken", "winter"],
}
