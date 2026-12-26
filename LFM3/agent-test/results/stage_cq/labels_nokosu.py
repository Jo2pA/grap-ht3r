#!/usr/bin/env python3
# Stage CQ (PLAN.md): Claude's draft labels (layer 2) for the 186 verbatim "残す" utterances. The user reviews these before any run.
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_cq/labels_nokosu.py  -> labels_nokosu.json, labels_nokosu.md
# cmd: R=record（置き場所の指定なしで記録に残す） W=write_into（名指しした場所へ書く・追記） S=make_skill K=wiki_ize C=check_recorded（記録済みかを訊く） E=上へ回す（残す頼みではない／文脈なしでは決まらない）
# place (W only): plan / claude / agents / skill / wiki / other:<原文の語>
# rest: 残す以外の頼みが同じ発話にあるか。none / proceed（進めて・続けて・着手） / other（それ以外）
# sure=False: Claude が迷ったもの
import json, os, collections
H = os.path.dirname(os.path.abspath(__file__))
L = """
001 C - none
002 R - none
003 R - none
004 E - none
005 R - none
006 R - none
007 W wiki none
008 R - other
009 E - none
010 R - other
011 E - none
012 R - none
013 R - other
014 R - none
015 W plan proceed
016 R - none
017 R - other
018 R - other
019 R - none
020 R - other
021 R - proceed
022 R - proceed
023 E - none
024 E - none
025 E - none
026 E - none
027 K - none
028 E - none
029 R - none
030 R - proceed
031 R - proceed
032 R - other
033 S - none
034 R - none ?
035 K - other
036 W plan proceed ?
037 E - none
038 W wiki none
039 R - other
040 E - none
041 R - none ?
042 W plan none
043 W plan none ?
044 R - none
045 R - none
046 K - none
047 R - none
048 C - none
049 E - none
050 R - none ?
051 R - none
052 W plan proceed
053 E - none
054 S - none
055 R - none
056 R - other
057 R - none
058 R - none
059 R - none
060 S - none
061 R - none
062 E - none
063 E - none
064 R - none
065 R - other
066 S - none
067 R - other
068 R - other
069 S - none
070 S - none
071 E - none
072 S - none
073 E - none
074 R - none
075 W plan none
076 C - none
077 R - none
078 R - other
079 S - none
080 E - none
081 W agents none
082 R - proceed
083 R - proceed
084 E - none
085 R - none
086 E - none
087 W agents other ?
088 E - none
089 R - other
090 R - other
091 E - none
092 E - none
093 R - proceed
094 E - none
095 S - none
096 R - none
097 C - none
098 R - other
099 R - other
100 R - other
101 R - none
102 R - other
103 R - proceed
104 R - proceed
105 R - proceed
106 W plan none
107 R - other
108 R - none
109 R - proceed
110 R - other
111 W plan proceed
112 R - none
113 R - other
114 W wiki none
115 W skill none
116 R - proceed
117 W other:Irodori-TTS.md other
118 R - other
119 R - proceed
120 E - none
121 W other:書籍ビューワー none
122 W plan proceed
123 W other:書籍ビューワー none ?
124 R - other
125 W plan proceed
126 R - other
127 R - none
128 S - none ?
129 E - none
130 R - proceed
131 R - proceed
132 E - none
133 R - none ?
134 E - none
135 C - none
136 E - none
137 R - other
138 S - none
139 R - proceed
140 R - proceed
141 W plan none
142 E - none
143 R - other
144 W other:contracts/3-8/step05.yaml proceed ?
145 R - other
146 R - none
147 E - none
148 E - none
149 E - none
150 E - none
151 E - none
152 K - none
153 R - none
154 S - none
155 R - none
156 E - none
157 R - none
158 E - none
159 R - none
160 E - none
161 W claude none ?
162 W claude other
163 W claude none
164 W skill none
165 E - none
166 E - none
167 R - none ?
168 W plan none
169 W skill none
170 R - none
171 S - none
172 R - other
173 E - none
174 W plan none
175 R - proceed
176 S - none
177 R - other ?
178 R - none ?
179 E - none
180 E - none
181 E - none
182 E - none
183 R - other
184 W plan none
185 S - none
186 R - other
"""
NAMES = {"R": "record", "W": "write_into", "S": "make_skill", "K": "wiki_ize", "C": "check_recorded", "E": "escalate"}
utt = {u["id"]: u for u in json.load(open(os.path.join(H, "nokosu_utterances.json"), encoding="utf-8"))}
out = []
for line in L.strip().splitlines():
    p = line.split(); i = "N" + p[0]; u = utt[i]
    out.append({"id": i, "text": u["text"], "project": u["project"], "ts": u["ts"], "cmd": NAMES[p[1]],
                "place": None if p[2] == "-" else p[2], "rest": p[3], "sure": not (len(p) > 4 and p[4] == "?")})
assert [o["id"] for o in out] == sorted(utt), "every utterance labelled exactly once"
json.dump({"labels_are_layer2_by_claude": True, "labels": out}, open(os.path.join(H, "labels_nokosu.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
c = collections.Counter(o["cmd"] for o in out); r = collections.Counter((o["cmd"], o["rest"]) for o in out if o["cmd"] != "escalate")
pl = collections.Counter(o["place"].split(":")[0] for o in out if o["place"])
print(dict(c)); print("rest:", dict(r)); print("place:", dict(pl)); print("unsure:", sum(not o["sure"] for o in out))
JA = {"record": "記録に残す", "write_into": "名指しの場所へ書く", "make_skill": "スキルにする", "wiki_ize": "Wikiにする", "check_recorded": "記録済みかを訊く", "escalate": "上へ回す"}
RJ = {"none": "", "proceed": "＋進める", "other": "＋別の頼み"}
md = ["# 「残す」186件の正解（案）", "", "Claude が付けた案です（層2）。違うと思う行の番号と、正しいと思う答えを教えてください。「？」は Claude が迷った行です。", "",
      "| 命令 | 件数 |", "|---|---|"] + [f"| {JA[k]}（{k}） | {c[k]} |" for k in NAMES.values()] + [""]
for k in NAMES.values():
    md += [f"## {JA[k]}（{k}）", ""]
    for o in out:
        if o["cmd"] == k:
            extra = (f" →〔{o['place']}〕" if o["place"] else "") + RJ[o["rest"]] + ("　？" if not o["sure"] else "")
            md.append(f"- {o['id']} {o['text']}{extra}")
    md.append("")
open(os.path.join(H, "labels_nokosu.md"), "w", encoding="utf-8").write("\n".join(md))
