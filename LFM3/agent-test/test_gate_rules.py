# python3 -I test_gate_rules.py   (2026-11-16, PLAN.md stage AO)
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gate_rules as g
# the 5 blind spots the rules were written from
assert g.hits("docs/progress.json の groups それぞれに、items はいくつある？") == ["G1"]
assert g.hits("docs/progress.json の項目のうち、status が met のものは全体の何 % ？") == ["G1"]
assert g.hits("rename したほうがいい関数名はある？") == ["G2"]
assert g.hits("このエラーメッセージ、もっと分かりやすくしてくれる？") == ["G3"]
# not hit
assert g.hits("parse_date に docstring を追加して。") == [] and g.hits("定数名は大文字にしたほうがいいので、全部直して。") == []
assert g.decide("G1", 0.1, "count") == "read" and g.decide("G2", 0.1, "edit") == "edit" and g.decide("G3", 0.5, "read") == "read"
print("ok")
