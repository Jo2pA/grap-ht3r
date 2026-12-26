# Offline check of lfm_run.py parts (no model). Rerun: python3 -I test_lfm_run.py
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lfm_run as L
H = L.H; fail = 0
def ok(n, c):
    global fail; print("ok  " if c else "FAIL", n); fail += (not c)
CL = [("test フォルダにテストファイルはいくつある？", "count"), ("test フォルダの中で、いちばん行数が多いテストファイルはどれ？", "count"),
      ("src フォルダに .py ファイルはいくつある？", "count"), ("isLoopback 関数はどのファイルで定義されている？", "read"),
      ("src/client.py にある定数 TIMEOUT の値は？", "read"), ("TODO というコメントが書かれているファイルをすべて挙げて。", "read"),
      ("HTTP リクエスト本文の上限（MAX_BODY_BYTES）は何バイト？", "read"),
      ("関数 fetch の名前を http_get に変えて。定義と、それを使っているすべてのファイル（src と tests）を直すこと。", "edit"),
      ("src/cli.py の main 関数で、いまの表示の前に、title(\"Hello World\") の結果も print で表示するようにして。", "edit"),
      ("src/client.py にある定数 TIMEOUT を src/settings.py に移して、client.py は settings から import して使うようにして。値は 30 のまま。", "edit"),
      ("config.json の debug を true にして。ほかの値は変えないで。", "edit"),
      ("tests/test_basic.py に slugify のテスト関数を1つ追加して。", "edit"),
      # 2026-11-18: 「書いてある」は状態で、書く依頼ではない
      ("config.py に書いてあるポート番号は？", "read"), ("README に書いてあった手順はどれ？", "read"), ("どのファイルに TODO が書いているか教えて。", "read"),
      ("README に使い方を書いて。", "edit")]
for q, want in CL: ok(f"classify {want}: {q[:28]}", L.classify(q) == want)
T = os.path.join(H, "stage_t_ws")
facts, named, idents = L.gather(CL[9][0], T, "edit")
txt = "\n".join(facts)
ok("T3 facts name both files", named == ["src/client.py", "src/settings.py"])
ok("T3 facts show import style", "src/cli.py: from client import fetch" in txt)
ok("T3 facts locate TIMEOUT", "src/client.py:1: TIMEOUT = 30" in txt)
facts, _, _ = L.gather(CL[8][0], T, "edit"); txt = "\n".join(facts)
ok("U2 facts locate title in report.py", "src/report.py:4: def title(name):" in txt)
def fake(ws, tools=("read", "edit"), answer="done"):
    return {"timed_out": False, "rc": 0, "tool_errors": [], "answer": answer, "executed_outside": [], "tools": list(tools)}
def v(req, ws, base, kind="edit", **kw):
    before = L.snapshot(os.path.join(H, base)); after = L.snapshot(ws)
    return L.verify(req, ws, kind, fake(ws, **kw), ws, before, after, L.DEFAULT_TEST if kind == "edit" else None)[0]
R = lambda p: os.path.join(H, "results", p)
G1 = "関数 parse_date の名前を parse_iso_date に変えて。定義と、それを使っているすべてのファイル（src と tests）を直すこと。"
ok("leftover old call flagged (Q r3 G1)", any("old name" in x or "undefined" in x for x in v(G1, R("stage_q_r3/ws1"), "stage_b_ws")))
ok("good rename passes (S r1 G1)", v(G1, R("stage_s_r1/ws1"), "stage_b_ws") == [])
ok("importlib workaround flagged (U-a2)", any("importlib" in x for x in v(CL[9][0], R("stage_ua2_1/ws1"), "stage_t_ws")))
ok("good constant move passes (V t2)", v(CL[9][0], R("stage_v_t2/ws3"), "stage_t_ws") == [])
ok("bad JSON flagged (M r2 G3)", any("JSON" in x for x in v("config.json に version を追加して。", R("stage_m_r2/ws3"), "stage_b_ws")))
ok("import forgotten flagged (M r1 G2)", any("undefined" in x for x in v("tests に format_size のテストを追加して。", R("stage_m_r1/ws2"), "stage_b_ws")))
miss = v(CL[8][0], R("stage_v_u3/ws2"), "stage_t_ws")
print("note: 'title called but not printed' (V u3) ->", miss or "NOT flagged (expected limit of mechanical checks)")
F = R("stage_f_ws")
ok("empty answer flagged", "empty answer" in v("q", F, "results/stage_f_ws", kind="read", answer=""))
ok("count without tool flagged", any("counting tool" in x for x in v("q", F, "results/stage_f_ws", kind="count", tools=("ls",), answer="6")))
ok("non-existent cited file flagged", any("do not exist" in x for x in v("q", F, "results/stage_f_ws", kind="read", answer="It is `nope.mjs`.")))
ok("existing cited file ok", v("q", F, "results/stage_f_ws", kind="read", answer="It is `server.mjs`.") == [])
print("FAILED %d" % fail if fail else "all passed"); sys.exit(1 if fail else 0)
