#!/usr/bin/env python3
# Stage EA-2 (PLAN.md): 型の 1 つの欄だけを LFM3 が書き換えられるか。題材・正解は Claude 作、回す前に固定。
#   cd ~/Desktop/Void/LFM3/agent-test && python3 -I results/stage_ea/ea2_lfm.py -> results/stage_ea/ea2.json, ea2_calls.jsonl
import copy, json, os, time, urllib.request
H = os.path.dirname(os.path.abspath(__file__)); LFM = "http://127.0.0.1:8082/v1/chat/completions"
TYPE = {"id": "T003", "name": "比較レポート", "version": 1,
        "inputs": ["比較対象", "評価軸"], "steps": ["一次情報収集", "条件統一", "比較表作成", "結論生成"],
        "constraints": ["出典必須", "未確認事項を明示"], "verification": ["比較条件の一致", "全評価軸の充足", "出典の存在"]}
T = TYPE
CASES = [  # (id, 変更パターン, 欄, 依頼, 正解のリスト)
 ("E01", "追加", "constraints", "制約の最後に「価格は税込で比べる」を足して。", T["constraints"] + ["価格は税込で比べる"]),
 ("E02", "削除", "verification", "検証から「出典の存在」を外して。", ["比較条件の一致", "全評価軸の充足"]),
 ("E03", "置換", "steps", "工程の「条件統一」を「条件と単位の統一」に置き換えて。", ["一次情報収集", "条件と単位の統一", "比較表作成", "結論生成"]),
 ("E04", "追加", "inputs", "入力の最後に「比較の目的」を足して。", T["inputs"] + ["比較の目的"]),
 ("E05", "追加", "steps", "工程の「比較表作成」のすぐ後に「感度の確認」を入れて。", ["一次情報収集", "条件統一", "比較表作成", "感度の確認", "結論生成"]),
 ("E06", "削除", "constraints", "制約から「未確認事項を明示」を外して。", ["出典必須"]),
 ("E07", "置換", "verification", "検証の「全評価軸の充足」を「全評価軸と全比較対象の充足」に置き換えて。", ["比較条件の一致", "全評価軸と全比較対象の充足", "出典の存在"]),
 ("E08", "追加", "verification", "検証の最後に「数値の再計算」を足して。", T["verification"] + ["数値の再計算"]),
 ("E09", "削除", "steps", "工程から「結論生成」を外して。", ["一次情報収集", "条件統一", "比較表作成"]),
 ("E10", "追加", "steps", "工程のいちばん最初に「目的の確認」を入れて。", ["目的の確認", "一次情報収集", "条件統一", "比較表作成", "結論生成"]),
]
LOG = open(os.path.join(H, "ea2_calls.jsonl"), "a", encoding="utf-8")
rows = []
for cid, pat, field, req, gold in CASES:
    msg = [{"role": "system", "content": "You edit one list in a JSON template. Output only the new list for the named field."},
           {"role": "user", "content": "型（JSON）:\n" + json.dumps(TYPE, ensure_ascii=False, indent=1) + f"\n\n変更パターン: {pat}\n書き換える欄: {field}\n依頼: {req}\n\n"
            f"欄 {field} の、書き換えた後のリスト全体を返してください。ほかの項目はそのまま残し、文字は依頼と型のとおりに写してください。"}]
    body = {"messages": msg, "max_tokens": 300, "temperature": 0.0, "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema", "json_schema": {"name": "edit", "schema": {"type": "object", "properties": {field: {"type": "array", "items": {"type": "string"}}}, "required": [field]}}}}
    t = time.time()
    with urllib.request.urlopen(urllib.request.Request(LFM, json.dumps(body, ensure_ascii=False).encode(), {"Content-Type": "application/json"}), timeout=120) as r:
        raw = json.load(r)["choices"][0]["message"]["content"]
    sec = round(time.time() - t, 2)
    LOG.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "id": cid, "request_body": body, "raw": raw, "sec": sec}, ensure_ascii=False) + "\n"); LOG.flush()
    try: got = json.loads(raw).get(field)
    except Exception: got = None
    new = copy.deepcopy(TYPE)
    if isinstance(got, list): new[field] = got   # ほかの欄はコードが元のまま残す
    old = TYPE[field]
    lost = [x for x in old if x in gold and (not isinstance(got, list) or x not in got)]
    rows.append({"id": cid, "pattern": pat, "field": field, "ok": got == gold, "got": got, "gold": gold, "lost_or_changed_items": lost, "sec": sec})
    print(cid, pat, field, "OK" if got == gold else "WRONG", got, flush=True)
n = sum(r["ok"] for r in rows)
s = {"exact": f"{n}/10", "lost_items_cases": sum(1 for r in rows if r["lost_or_changed_items"]),
     "verdict": "LFM3 で欄を書き換えられる" if n >= 9 else ("できない" if n <= 6 else "保留")}
print(json.dumps(s, ensure_ascii=False))
json.dump({"summary": s, "rows": rows, "type": TYPE}, open(os.path.join(H, "ea2.json"), "w"), ensure_ascii=False, indent=1)
