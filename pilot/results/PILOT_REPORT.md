# Pilotbericht (19.11.2026, Europe/Berlin)

## Setup

- 3 Motive: Ente+Jetpack+Pfütze+Sonnenuntergang; Leuchtturm+Boot+Wärter+Sterne; Kurier+Würfel+Katze+Schnee
- 8 Ebenen: Geschäftsführung → Bereichsleitung → Abteilungsleitung → Gruppenleitung → Teamleitung → Tech Lead → Senior Engineer → Entwickler/in
- 2 Bedingungen, gleiches CEO-Briefing: ohne Rückfrage / genau eine Rückfrage an die Ebene darüber (Antwort nur aus deren Wissen)
- 2 Seeds, Artist zeichnet jedes Briefing (auch Zwischenstufen); zusätzlich Ebene 0 = Originalkonzept direkt gezeichnet
- Treue: Checkliste der Pflichtelemente, visuell von Gemini-2.5-Flash an der PNG; Textabdeckung per Synonymen; Zeichen-3-Gramm-Ähnlichkeit
- Kosten: 0,89 USD (klar unter 3 €)

## Zahlen (Mittel über 3 Motive × 2 Seeds, also n=6)

Visuelle Trefferquote (Pflichtelemente):

| Ebene | ohne Rückfrage | mit Rückfrage |
|------:|---------------:|--------------:|
| 1     | 0,87           | 0,83          |
| 3     | 0,69           | 0,70          |
| 5     | 0,72           | 0,69          |
| 8     | 0,57           | 0,46          |

Szene noch erkennbar (scene_intact): plain 0,97 → 0,63; askback 0,88 → 0,60.

Textabdeckung bleibt fast voll: plain 1,00 → 0,94; askback 1,00 → 0,89.
Die Objektnamen überleben die Kette. Der Verlust sitzt vor allem in der Zeichnung und in der Gewichtung, nicht im Verschwinden der Wörter.

Paarvergleich auf Ebene 8 (askback minus plain, gleiches CEO-Briefing):

- Ente Seed 1: +0,60 (0,30 → 0,90) — klare Rettung
- Ente Seed 2: −0,20
- Leuchtturm Seed 1: −0,25
- Leuchtturm Seed 2: −0,42
- Kurier Seed 1: +0,08
- Kurier Seed 2: −0,50
- Mittel: −0,11. Askback gewinnt 2 von 6, verliert 4.

Die Kurve ist nicht monoton (Artist-Varianz ist groß; selbst das Originalkonzept lag beim Kurier Seed 2 nur bei 0,67).

## Blick auf die Bilder

Am klarsten trägt Ente Seed 1: ohne Rückfrage wird aus der fliegenden Ente über der Pfütze im Sonnenuntergang ein gelber Schneemann in brauner Hose unter Mittagssonne. Mit Rückfrage bleibt die Ente mit Jetpack im Abendlicht erkennbar. Diese eine Reihe wäre posttauglich.

Über alle Motive und Seeds ist der Verfall ungleichmäßig: der Leuchtturm bleibt oft als Schema stehen, andere Reihen zerfallen, die Rückfrage rettet im Schnitt nicht und macht es häufig schlimmer.

## Urteil

Für einen Post ist die Idee stark, das Ergebnis dieses Pilots aber noch nicht tragfähig, wenn wir den Twist als Beleg verkaufen. Eine einzelne schöne Reihe als Gesetz zu zeigen wäre Rosinenpickerei.

Was wir gelernt haben, ist brauchbar: Nur nachfragen reicht nicht, wenn die Ebene darüber selbst nur ihr Briefing kennt. Und: Solange die Motivwörter im Ticket stehen, messen wir sonst vor allem Zeichnungsrauschen.

## Nächster Schritt (Vorschlag)

Zweiten, kleinen Lauf (ähnlich günstig) mit schärferem Protokoll:

1. Briefings hart kürzen (z. B. 50 Wörter) bzw. Rollen fest priorisieren lassen, damit Elemente wirklich aus dem Text fallen.
2. Zeichner kälter / wörtlicher, damit das Bild dem Briefing enger folgt.
3. Dritte Bedingung: Rückfrage darf bis zur Quelle (Originalauftrag). Hypothese, die zu den Daten passt: Nachfragen an die jeweilige Führungsebene kann stören; Nachfragen an die gemeinsame Quelle rettet das Bild.

Die Ente bleibt das Leitmotiv.
