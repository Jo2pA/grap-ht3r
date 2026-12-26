#!/usr/bin/env python3
import importlib.util, json, math, pathlib, sys
path=pathlib.Path(sys.argv[1]).resolve()
spec=importlib.util.spec_from_file_location("candidate_calculator", path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
cases=[(100.0,0.08,108.0),(12.5,0.06,13.25),(0.0,0.10,0.0)]
results=[]
for subtotal,rate,expected in cases:
    actual=module.total_with_tax(subtotal,rate)
    passed=math.isclose(actual,expected,rel_tol=0,abs_tol=1e-9)
    results.append({"subtotal":subtotal,"tax_rate":rate,"expected":expected,"actual":actual,"passed":passed})
print(json.dumps({"verifier":"P0 fixed tax contract v1","passed":all(x["passed"] for x in results),"cases":results},ensure_ascii=False,sort_keys=True))
sys.exit(0 if all(x["passed"] for x in results) else 1)
