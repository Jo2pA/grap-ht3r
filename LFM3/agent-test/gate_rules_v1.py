#!/usr/bin/env python3
# v1 (frozen copy, 2026-11-16, PLAN.md stage AO). Kept unchanged so stage AP part 2 can compare v1 and v2.
# Written from the 5 blind spots in routing_log/report.md section 4; to be judged only on new requests.
# Also holds the one follow-up question per rule (GS) and how code reads its answer.
import re

COUNT = re.compile(r"いくつ|何個|何件|何割|何\s*[%％]|何パーセント|how many", re.I)
CONTENT = re.compile(r"\.(json|ya?ml|toml|csv|md)\b|の項目|のキー|の要素|のうち|それぞれ", re.I)
ADVICE = re.compile(r"したほうが|した方が|すべき|べき|なら.*(いい|どれ)|てもいい|おすすめ|\bshould\b", re.I)
ASKFORM = re.compile(r"てくれる|てくれます|てもらえる|てもらえます|できる|できます|\bcan you\b|\bcould you\b", re.I)
QEND = re.compile(r"[？?]\s*$")

def hits(request):
    s = str(request).strip(); out = []
    if COUNT.search(s) and CONTENT.search(s): out.append("G1")
    if ADVICE.search(s) and QEND.search(s): out.append("G2")
    if ASKFORM.search(s) and QEND.search(s): out.append("G3")
    return out

FOLLOW = {
    "G1": {"type": "noul", "instructions": "Is the thing `request` asks to count files, or lines of files?",
           "criteria": {"true": "It asks how many files or how many lines, or which file or folder has the most or fewest.",
                        "false": "It asks how many entries, keys, items, headings or values there are inside a file."}},
    "G2": {"type": "noul", "instructions": "Does `request` ask only for a suggestion or an opinion, leaving the user to decide later whether to change anything?",
           "criteria": {"true": "The user wants advice, such as whether something should be changed or which one to change.",
                        "false": "The user tells the assistant to make a change now."}},
    "G3": {"type": "noul", "instructions": "Is `request` asking the assistant to change something in the project, even though it is phrased as a question?",
           "criteria": {"true": "Phrased like 'can you fix ...?', the user wants files modified, added or deleted.",
                        "false": "Phrased like 'can you tell me ...?', the user wants an answer and every file stays as it is."}},
}
# what code decides from each follow-up: (yes -> route, no -> route); between 0.3 and 0.7 the earlier decision stays
DECIDE = {"G1": ("count", "read"), "G2": ("read", None), "G3": ("edit", "read")}

def decide(rule, p, before):
    yes, no = DECIDE[rule]
    if p >= 0.7: return yes or before
    if p <= 0.3: return no or before
    return before
