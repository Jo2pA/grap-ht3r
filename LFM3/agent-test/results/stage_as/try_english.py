# Try translation prompts for search_expand.toEnglish (stage AS prep, logged to try_english.jsonl). python3 -I try_english.py
import json, urllib.request, time
QS = ["今時点で、動画ではなくblender modelの動きを生成するモデルはあるの？ Web で調べて、日本語で、出典を付けて答えて。",
      "写真1枚から、ぐるっと回して見られる立体のデータを作るAIはある？ Web で調べて、日本語で、出典を付けて答えて。"]
SYS = "You translate Japanese requests into English web search queries. Reply with the English query only (at most 10 English words). Never reply in Japanese. Leave out instructions about answer language, length or citations."
def call(msgs):
    b = json.dumps({"messages": msgs, "max_tokens": 60, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False}}).encode()
    r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8082/v1/chat/completions", b, {"Content-Type": "application/json"}), timeout=60)
    return json.load(r)["choices"][0]["message"]["content"]
for q in QS:
    for name, msgs in [("sys+user", [{"role": "system", "content": SYS}, {"role": "user", "content": q}]),
                       ("fewshot", [{"role": "system", "content": SYS}, {"role": "user", "content": "長い文章を短くまとめてくれるAIはある？ 日本語で答えて。"}, {"role": "assistant", "content": "AI text summarization tool"}, {"role": "user", "content": q}])]:
        out = call(msgs); print(name, "|", out.strip()[:120])
        open("try_english.jsonl", "a").write(json.dumps({"t": time.time(), "variant": name, "q": q, "out": out}, ensure_ascii=False) + "\n")
