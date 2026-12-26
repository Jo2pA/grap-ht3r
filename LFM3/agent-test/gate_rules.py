#!/usr/bin/env python3
# Code rules for requests where d1-2B tends to be confidently wrong.
# v2 (2026-11-16, PLAN.md stage AP part 2): rewritten from the 22 dev requests where d1 disagreed with the Opus labels
# (results/stage_ap/devreport.json). v1 is kept unchanged in gate_rules_v1.py.
# Changes from v1:
#  - G1 no longer needs a file-name or "の項目" word: a count word with no file/line word is enough (v1 also missed
#    "config.jsonの" because \b does not fall between "json" and a Japanese character).
#  - G3 also catches wishes and indirect orders (〜したい・〜といて・そうして・お願い・I'd like ...), not only "?" requests.
#  - G4 new: questions about what a change would cause (〜したら影響ある？・What would break if ...).
import re

COUNT = re.compile(r"いくつ|何個|何件|何割|何回|何本|何\s*[%％]|何パーセント|数を数え|の数[はを]|数は[？?]|how many|\bcount\b", re.I)
FILE_OR_LINE = re.compile(r"ファイル|行|フォルダ|ディレクトリ|\bfiles?\b|\blines?\b|\bfolders?\b", re.I)
ADVICE = re.compile(r"したほうが|した方が|すべき|べき|なら.*(いい|どれ)|てもいい|おすすめ|\bshould\b", re.I)
QEND = re.compile(r"[？?]\s*$")
ASKFORM = re.compile(r"てくれる|てくれます|てくれない|てもらえる|てもらえます|できる|できます|\bcan you\b|\bcould you\b", re.I)
WISH = re.compile(r"たい(んだけど|んですが|です|な)?[。！!]?\s*$|といて|ておいて|そうして|そうしといて|お願い|させて[。！!]?\s*$|\bI'd like\b|\bI want\b", re.I)
CONSEQ = re.compile(r"(たら|れば|\bif\b).*(どうなる|影響|困る|壊れ|break)|\bwhat would break\b", re.I)

def hits(request):
    s = str(request).strip(); out = []
    if COUNT.search(s) and not FILE_OR_LINE.search(s): out.append("G1")
    if ADVICE.search(s) and QEND.search(s): out.append("G2")
    if (ASKFORM.search(s) and QEND.search(s)) or WISH.search(s): out.append("G3")
    if CONSEQ.search(s): out.append("G4")
    return out

FOLLOW = {
    "G1": {"type": "noul", "instructions": "Is the thing `request` asks to count files, or lines of files?",
           "criteria": {"true": "It asks how many files or how many lines, or which file or folder has the most or fewest.",
                        "false": "It asks how many entries, keys, items, headings or values there are inside a file."}},
    "G2": {"type": "noul", "instructions": "Does `request` ask only for a suggestion or an opinion, leaving the user to decide later whether to change anything?",
           "criteria": {"true": "The user wants advice, such as whether something should be changed or which one to change.",
                        "false": "The user tells the assistant to make a change now."}},
    "G3": {"type": "noul", "instructions": "Is `request` asking the assistant to change something in the project, even though it is phrased as a question or a wish?",
           "criteria": {"true": "Phrased like 'can you fix ...?' or 'I want X to be Y', the user wants files modified, added or deleted.",
                        "false": "Phrased like 'can you tell me ...?', the user wants an answer and every file stays as it is."}},
    "G4": {"type": "noul", "instructions": "Does `request` only ask what would happen if a change were made, without asking for the change to be made now?",
           "criteria": {"true": "The user asks about consequences, for example what breaks if a file is deleted or renamed.",
                        "false": "The user asks the assistant to make the change."}},
}
DECIDE = {"G1": ("count", "read"), "G2": ("read", None), "G3": ("edit", "read"), "G4": ("read", None)}

def decide(rule, p, before):
    yes, no = DECIDE[rule]
    if p >= 0.7: return yes or before
    if p <= 0.3: return no or before
    return before
