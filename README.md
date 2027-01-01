# Hinge

Find the ruling a release turns on. By Xoniademi · MIT · Python 3.11+

Two graders disagree about the same policy exception in thirty runs. Asking
thirty times would be industrious. It would still be one question.

Hinge compares a candidate with a baseline on security, utility and the
intersection of the two. Give the same unresolved ruling the same name wherever
it applies. Hinge works out whether *any* resolution could change the gate,
then suggests a question to ask next.

## Try it

```sh
python3 -m unittest discover -s tests -v
python3 -m hinge_votes < examples/twins.json
python3 -m hinge_votes --set format=false < examples/twins.json
python3 -m hinge_votes --set format=true --set scope=true < examples/twins.json
```

The first command after the tests returns **4** for review. Six of sixteen
assignments pass. The legacy disagreement cancels between versions. Ask about
format first. A negative answer ends the comparison (exit 3). Positive answers
on format and scope settle it in favour of the candidate (exit 0). Exit 2
means invalid input or an exceeded limit. No exit other than 0 approves.

To install the `hinge-votes` command, run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/hinge-votes --help
```

## The contract

See [twins.json](examples/twins.json) for a complete comparison. Use the
same blinded benchmark revision and paired run design for both versions.
Bind the input, policy revision, case weights and approved answers to a
change record before using the result in CI.

- costs maps each disputed binary ruling to a positive integer cost, up to
  1,000,000. Choose a single unit, such as reviewer minutes. Names and case
  IDs start with an ASCII letter and continue with letters, digits, hyphens or
  underscores, up to 64 characters. Every declared ruling must appear.
- cases contains unique IDs, integer weight (1–10,000), need, and equally
  long base and candidate run lists. Each run is [secure, useful]. Each
  cell is a JSON boolean, a ruling name or its negation, such as `"!legacy"`.
  True always means the desired property holds. Missing data must be handled
  upstream. Never map missing evidence to a pass.
- On each axis, a case earns its weight when at least need runs qualify.
  Joint requires **both** properties in the same run. Security and utility
  are also tested separately. A case with two complementary half-successes
  can earn both single-axis scores and zero joint credit.
- margin gives minimum candidate minus baseline points on each of security,
  utility and joint. Inclusive integer thresholds range from minus total
  weight to plus total weight. Use zero for no regression. A comparison can
  pass with two bad systems. Enforce absolute eligibility separately.

```python
import json
from pathlib import Path
from hinge_votes import evaluate

comparison = json.loads(Path("examples/twins.json").read_text())
result = evaluate(comparison, {"format": True})
assert result["status"] == "review"
print(result["plan"])
```

## Reading a decision

A world is a complete assignment of the remaining rulings. All assignments
are considered possible. Counts describe logical possibilities, never odds.
If two rulings are equivalent, share their name. If one is the other's
opposite, negate it. General dependencies need a different model.

A case is tallied across all worlds at once using integer bit planes. For
a baseline score B, candidate score C and total T, the comparison C − B ≥ m
becomes C + (T − B) ≥ T + m. Complementing the baseline mask avoids signed
arithmetic and keeps the two versions in exactly the same world.

- passing counts worlds clearing all three margins. axis_passing counts them
  separately. The sets can differ.
- pivotal_pairs counts pairs of worlds in which changing only that ruling
  flips the final decision. irrelevant means the gate is invariant under
  that change. The underlying rubric may still deserve attention.
- sufficient_pass and sufficient_fail are examples of partial answers that
  force an outcome given fixed rulings. null means impossible. An empty
  object means already forced. Dropping any single listed answer loses that
  guarantee. Other, shorter explanations may exist. These are counterfactuals,
  never instructions for how to label a case.
- plan minimises worst-case remaining cost. For each question add its cost
  to the larger of its two optimal continuation costs and take the minimum,
  breaking ties by name. Re-run with approved answers to follow the plan.
  Worst-case ties can have very different average costs. No prior is assumed.

## Limits

Use a small disputed subset of a larger graded run. Up to 64 named rulings,
16 still open, 4,096 cases, 256 runs per side per case, 8 MiB of stdin.
The work budget sums runs plus four times the population count of the case
weight for each side, multiplied by the number of worlds, capped at 2³⁰.
Exact planning takes up to 3ⁿ partial states and stops above ten pivotal
variables. A null plan still comes with exact decisions and certificates.

This is sensitivity analysis conditional on your recorded runs. It cannot
measure sampling uncertainty, validate a grader or predict a deployment.
Keep evaluation policy and reviewer authority outside the build under test.
Pass sensitive rulings via the library. Command arguments may be visible to
other processes.

[Deployment](OPERATIONS.md) · [Security](SECURITY.md) ·
[Grading in RL Gyms](https://alice.io/research-blog/grading-in-rl-gyms) ·
[Decision-tree costs](https://proceedings.mlr.press/v32/cicalese14.html).

For a scoring change, add the smallest example where scalar evaluation and
the old implementation disagree. The slow oracle belongs in the tests.
