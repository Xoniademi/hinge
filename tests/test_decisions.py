from copy import deepcopy
from itertools import product
import json
from pathlib import Path
import random
import unittest

from hinge_votes import evaluate, _planes, _plan
from hinge_votes._input import decode

SAMPLE = json.loads(Path("examples/twins.json").read_text())


def scalar(doc, ruling):
    def value(v):
        if type(v) is bool:
            return v
        return ruling[v.lstrip("!")] != v.startswith("!")

    delta = [0, 0, 0]
    for case in doc["cases"]:
        for side, sign in (("base", -1), ("candidate", 1)):
            counts = [0, 0, 0]
            for a, b in case[side]:
                x, y = value(a), value(b)
                for i, flag in enumerate((x, y, x and y)):
                    counts[i] += flag
            for i, n in enumerate(counts):
                if n >= case["need"]:
                    delta[i] += case["weight"] * sign
    return all(delta[i] >= doc["margin"][a]
               for i, a in enumerate(("security", "utility", "joint")))


def brute_plan(rows, costs):
    if len(set(rows.values())) == 1:
        return 0
    choices = []
    for j, cost in enumerate(costs):
        parts = [{x: ok for x, ok in rows.items() if x[j] == v} for v in (0, 1)]
        if all(parts):
            choices.append(cost + max(brute_plan(p, costs) for p in parts))
    return min(choices)


class Decisions(unittest.TestCase):
    def test_reference(self):
        rng = random.Random(117)
        for _ in range(240):
            cases = []
            used = set()
            pool = [True, False, "a", "b", "!a", "c", "!d", "!b"]
            for i in range(rng.randint(1, 5)):
                n = rng.randint(1, 5)
                case = {"id": f"x{i}", "weight": rng.randint(1, 9), "need": rng.randint(1,n)}
                for side in ("base", "candidate"):
                    case[side] = [rng.choices(pool, k=2) for _ in range(n)]
                    used.update(x.lstrip("!") for r in case[side] for x in r if type(x) is str)
                cases.append(case)
            names = sorted(used)
            costs = {x: rng.randint(1, 9) for x in names}
            margin = {x: rng.randint(-1, 1) for x in ("security", "utility", "joint")}
            d = dict(costs=costs, margin=margin, cases=cases)
            result = evaluate(d)
            rows = {bits: scalar(d, dict(zip(names, bits)))
                    for bits in product((False, True), repeat=len(names))}
            self.assertEqual(sum(rows.values()), result["passing"])
            self.assertEqual(brute_plan(rows, list(costs.values())), result["plan"]["worst_cost"])
            for j, name in enumerate(names):
                flips = sum(v != rows[x[:j]+(True,)+x[j+1:]]
                            for x, v in rows.items() if not x[j])
                self.assertEqual(result["pivotal_pairs"].get(name, 0), flips)
            for goal in ("pass", "fail"):
                proof = result["sufficient_"+goal]
                if proof is None:
                    self.assertNotIn(goal == "pass", rows.values())
                else:
                    self.assertEqual(evaluate(d, proof)["status"], goal)
                    for key in proof:
                        shorter = {k: v for k, v in proof.items() if k != key}
                        self.assertEqual(evaluate(d, shorter)["status"], "review")

    def test_examples(self):
        result = evaluate(SAMPLE)
        self.assertEqual(result["irrelevant"], ["legacy"])
        self.assertEqual(result["plan"]["next"], "format")
        self.assertEqual(evaluate(SAMPLE, {"format": False})["status"], "fail")
        self.assertEqual(evaluate(SAMPLE, {"scope": True, "format": True})["status"], "pass")

    def test_joint_vs_separate(self):
        case = dict(id="x", weight=1, need=1, base=[[True, True],[False, False]],
                    candidate=[[True, False], [False, True]])
        r = evaluate(dict(costs={}, margin=SAMPLE["margin"], cases=[case]))
        self.assertEqual(r["axis_passing"], {"security": 1, "utility": 1, "joint": 0})
        self.assertEqual(r["status"], "fail")

    def test_limit(self):
        names = [f"x{i}" for i in range(16)]
        case = dict(id="x", weight=1, need=1, base=[[True, True]]*16,
                    candidate=[[v, True] for v in names])
        d = dict(costs=dict.fromkeys(names, 1), margin=SAMPLE["margin"], cases=[case])
        r = evaluate(d)
        self.assertEqual(r["passing"], 65535)
        self.assertIsNone(r["plan"])
        self.assertEqual(evaluate(d, {"x0": True})["status"], "pass")

    def test_worst_branch(self):
        # All three variables matter, but testing the switch first avoids paying for both.
        u, (a, b, c) = _planes(3)
        p = _plan((a & b) | ((u ^ a) & c), [0,1,2], list("abc"), dict(a=2,b=7,c=9))
        self.assertEqual((p["next"], p["worst_cost"]), ("a", 11))

    def test_unknown_and_malformed(self):
        for field, bad in (("candidate", []), ("need", True), ("base", [[1, 1]]*3),
                           ("id", "../x"), ("weight", -1), ("extra", None)):
            d = deepcopy(SAMPLE)
            d["cases"][0][field] = bad
            with self.assertRaises(ValueError):
                evaluate(d)
        for fixed in ({"scope": 1}, {"wrong": False}):
            with self.assertRaises(ValueError):
                evaluate(SAMPLE, fixed)
        with self.assertRaises(ValueError):
            decode(b'{"a":1,"a":2}')
