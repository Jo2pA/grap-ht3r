# Second try: request as quoted data + JSON schema output (stage AS prep, logged to try_english.jsonl). python3 -I try_english2.py
import json, urllib.request, time
QS = ["今時点で、動画ではなくblender modelの動きを生成するモデルはあるの？ Web で調べて、日本語で、出典を付けて答えて。",
      "写真1枚から、ぐるっと回して見られる立体のデータを作るAIはある？ Web で調べて、日本語で、出典を付けて答えて。",
      "曲の音声ファイルから、歌声だけを取り出せるソフトはある？ Web で調べて、日本語で、出典を付けて答えて。",
      "手書きの数式を撮った写真を、そのまま論文の数式の書き方に変換できるソフトはある？ Web で調べて、日本語で、出典を付けて答えて。"]
SCHEMA = {"type": "object", "properties": {"english_query": {"type": "string"}}, "required": ["english_query"]}
def call(q):
    msgs = [{"role": "system", "content": "You write English web search queries. Do not answer the request."},
            {"role": "user", "content": "Here is a request written in Japanese:\n<<<\n" + q + "\n>>>\nWrite one short English web search query (at most 10 words) that would find what the request is looking for. Leave out instructions about answer language, length or citations."}]
    b = json.dumps({"messages": msgs, "max_tokens": 80, "temperature": 0.1, "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": {"type": "json_schema", "json_schema": {"name": "out", "schema": SCHEMA}}}).encode()
    r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8082/v1/chat/completions", b, {"Content-Type": "application/json"}), timeout=60)
    return json.load(r)["choices"][0]["message"]["content"]
for q in QS:
    for rep in (1, 2):
        out = call(q); print(rep, "|", out.strip()[:140])
        open("try_english.jsonl", "a").write(json.dumps({"t": time.time(), "variant": "quoted+schema", "q": q, "out": out}, ensure_ascii=False) + "\n")
