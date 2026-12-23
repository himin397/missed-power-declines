"""実験/234 の試験（作り物）。使い方：.venv/bin/python -I 実験/test_234_記録なしで外す.py"""
import importlib.util
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
s = importlib.util.spec_from_file_location("m234", os.path.join(HERE, "234_記録なしで外す.py"))
M = importlib.util.module_from_spec(s)
s.loader.exec_module(M)
bad, done = [], 0


def ck(name, ok):
    global done
    done += 1
    if not ok:
        bad.append(name)
        print("×", name)


g = np.random.default_rng(0)
v = np.repeat(g.uniform(4, 11.99, (6000, 1)), 3, 1)
p = v ** 3 * g.normal(1, .05, v.shape)
a, b = np.arange(4000), np.arange(6000)
ck("ふつうの行は残す", M.usable(p, v, a, b).mean() > .999)
q = p.copy()
q[100, 0], q[5000, 1], q[5001, 1], q[5002, 2], q[5003, 2] = 0, .3 * p[5000, 1], .75 * p[5001, 1], np.nan, -5
u = M.usable(q, v, a, b)
ck("0・半分に満たない・空・負の行を外し、少し低いだけの行は残す", not u[100, 0] and not u[5000, 1] and u[5001, 1] and not u[5002, 2] and not u[5003, 2] and u[5000, 0])
w = v.copy()
w[7, 0] = np.nan
ck("風速が無い行は外す", not M.usable(p, w, a, b)[7, 0])
r = p.copy()
r[4000:] *= .3
ck("中央値は学ぶ期間だけから作る（比べる期間に下がった行は外れる）", M.usable(r, v, a, b)[4000:].mean() < .01 and M.usable(r, v, a, b)[:4000].mean() > .999)
t = p.copy()
t[4000:] *= .95
ck("5% の低下では外れない", M.usable(t, v, a, b)[4000:].mean() > .999)
few = v.copy()
few[4000:, 0] = 15.0
ck("学ぶ期間に 30 行も無い風速では、外さない", M.usable(p, few, a, b)[4000:, 0].all())
print(f"{done - len(bad)}/{done}")
raise SystemExit(bool(bad))
