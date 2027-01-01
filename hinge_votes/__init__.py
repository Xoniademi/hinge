"""Exact paired evaluation under shared binary rubric decisions."""
from functools import cache
import re

from ._input import require

AXES = ("security", "utility", "joint")


def _id(name):
    require(type(name) is str and re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,63}", name),
            "invalid id")
    return name


def _int(x, lo, hi):
    require(type(x) is int and lo <= x <= hi, "integer outside limits")
    return x


def _keys(d, fields):
    require(type(d) is dict and set(d) == set(fields), "unexpected fields")


def _planes(n):
    """One bit per possible world. Variable i alternates in blocks of 2**i."""
    universe = (1 << (1 << n)) - 1
    return universe, [(universe // ((1 << (1 << i)) + 1)) << (1 << i)
                      for i in range(n)]


def _at_least(weighted, threshold, universe):
    """Bit-sliced add, then compare all world totals against a constant."""
    if threshold <= 0:
        return universe
    bits = []
    for mask, weight in weighted:
        while weight and mask:
            unit = weight & -weight
            pos = unit.bit_length() - 1
            carry = mask
            while carry:
                if pos >= len(bits):
                    bits.extend([0] * (pos + 1 - len(bits)))
                bits[pos], carry = bits[pos] ^ carry, bits[pos] & carry
                pos += 1
            weight -= unit
    if threshold.bit_length() > len(bits):
        return 0
    ge = universe
    for i, bit in enumerate(bits):
        ge = ge & bit if threshold & (1 << i) else ge | bit
    return ge


def _plan(pass_mask, positions, names, costs):
    """Remove irrelevant variables before solving the ternary-state recurrence."""
    u, variables = _planes(len(positions))
    projected = 0
    for world in range(1 << len(positions)):
        index = sum(((world >> k) & 1) << pos for k, pos in enumerate(positions))
        projected |= ((pass_mask >> index) & 1) << world

    @cache
    def solve(available):
        if not available & projected or not available & (u ^ projected):
            return 0, None
        best = None
        for pos, mask in zip(positions, variables):
            yes = available & mask
            no = available ^ yes
            if not yes or not no:
                continue
            name = names[pos]
            score = costs[name] + max(solve(no)[0], solve(yes)[0])
            if best is None or (score, name) < best:
                best = score, name
        return best

    worst, first = solve(u)
    result = {"next": first, "worst_cost": worst}
    if first is not None:
        yes = variables[positions.index(names.index(first))]
        result["remaining_cost"] = {"false": solve(u ^ yes)[0], "true": solve(yes)[0]}
    solve.cache_clear()
    return result


def _certificate(target, universe, names, variables):
    """Find a sufficient partial ruling, then remove individually redundant terms."""
    if not target:
        return None
    index = (target & -target).bit_length() - 1
    terms = {name: bool(index & (1 << i)) for i, name in enumerate(names)}
    for drop in names:
        compatible = universe
        for name, mask in zip(names, variables):
            if name in terms and name != drop:
                compatible &= mask if terms[name] else universe ^ mask
        if not compatible & (universe ^ target):
            del terms[drop]
    return terms


def evaluate(doc, rulings=None):
    """Report decision, conditional certificates and minimax review costs."""
    _keys(doc, ("costs", "margin", "cases"))
    costs, margin, cases = doc["costs"], doc["margin"], doc["cases"]
    rulings = {} if rulings is None else rulings
    require(type(costs) is dict and len(costs) <= 64, "invalid costs")
    for name, cost in costs.items():
        _id(name)
        _int(cost, 1, 1000000)
    require(type(rulings) is dict and rulings.keys() <= costs.keys()
            and all(type(x) is bool for x in rulings.values()), "bad ruling")
    names = sorted(costs.keys() - rulings.keys())
    require(len(names) <= 16, "too many open rulings")
    universe, variables = _planes(len(names))
    masks = dict(zip(names, variables))
    masks.update({key: universe if value else 0 for key, value in rulings.items()})
    used = set()

    def literal(value):
        if type(value) is bool:
            return universe if value else 0
        require(type(value) is str, "invalid literal")
        name = _id(value.removeprefix("!"))
        require(name in masks, "unknown ruling")
        used.add(name)
        return masks[name] ^ (universe if value.startswith("!") else 0)

    _keys(margin, AXES)
    require(type(cases) is list and 1 <= len(cases) <= 4096, "bad cases")
    paired = {a: [] for a in AXES}
    seen = set()
    total = work = 0
    for case in cases:
        _keys(case, ("id", "weight", "need", "base", "candidate"))
        key = _id(case["id"])
        require(key not in seen, "duplicate case")
        seen.add(key)
        weight = _int(case["weight"], 1, 10000)
        total += weight
        for side in ("base", "candidate"):
            runs = case[side]
            require(type(runs) is list and 1 <= len(runs) <= 256, "invalid runs")
            if side == "candidate":
                require(len(runs) == len(case["base"]), "unpaired runs")
            need = _int(case["need"], 1, len(runs))
            work += len(runs) + 4 * weight.bit_count()
            require(work * (1 << len(names)) <= 1 << 30, "world budget exceeded")
            columns = [[], [], []]
            for row in runs:
                require(type(row) is list and len(row) == 2, "expected verdict pair")
                secure, useful = map(literal, row)
                for col, m in zip(columns, (secure, useful, secure & useful)):
                    col.append((m, 1))
            for axis, col in zip(AXES, columns):
                mask = _at_least(col, need, universe)
                # candidate - baseline >= m iff candidate + !baseline >= total + m
                paired[axis].append((mask if side == "candidate" else universe ^ mask,
                                     weight))
    require(used == costs.keys(), "unreferenced ruling")
    passed = universe
    axis_counts = {}
    for axis in AXES:
        minimum = _int(margin[axis], -total, total)
        ok = _at_least(paired[axis], total + minimum, universe)
        axis_counts[axis] = ok.bit_count()
        passed &= ok
        paired[axis].clear()

    flips = {}
    for i, (name, mask) in enumerate(zip(names, variables)):
        diff = (passed ^ (passed >> (1 << i))) & (universe ^ mask)
        if diff:
            flips[name] = diff.bit_count()
    positions = [i for i, name in enumerate(names) if name in flips]
    status = "pass" if passed == universe else "fail" if not passed else "review"
    return {
        "status": status, "fixed": dict(rulings), "worlds": 1 << len(names),
        "passing": passed.bit_count(), "axis_passing": axis_counts,
        "pivotal_pairs": flips, "irrelevant": sorted(set(names) - flips.keys()),
        "sufficient_pass": _certificate(passed, universe, names, variables),
        "sufficient_fail": _certificate(universe ^ passed, universe, names, variables),
        "plan": _plan(passed, positions, names, costs) if len(positions) <= 10 else None,
    }
