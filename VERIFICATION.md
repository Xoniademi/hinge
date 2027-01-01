# Verification on 1 January 2027

8 unittest methods passed on CPython 3.12.16 using an installed wheel
in a fresh virtual environment with isolated imports. All 8 also passed
from source on CPython 3.13.5. The packaged CLI was invoked outside the
source directory. Its example exit codes and rejection of invalid input
were checked. See tests/test_cli.py for the automated cases.

The suite compares 240 seeded examples to an independent scalar evaluator
and exhaustive cost calculation. It tests ruling certificates and removal
of each term, joint credit, cancellation, malformed comparisons, a branch
where the first question changes the optimal cost, and the 16-variable limit.

The oracle checks arithmetic and logical implications. It cannot determine
whether your rubric really shares a decision across two different cases.
Have a domain reviewer establish that link before gating a release.

## Repeat locally

From the extracted directory on Linux, using the included wheel, run

```sh
(cd dist && sha256sum -c SHA256SUMS)
python3 -m venv .check
.check/bin/python -I -m pip install --no-index --no-deps dist/*.whl
.check/bin/python -I -m unittest discover -s tests -v
```

The workflow YAML was parsed locally. GitHub-hosted automation, Python
3.11, third-party security review and operation at production load were
not verified. No external account, network service or API key is needed
to reproduce the local tests. The wheel digest is an integrity check.
Authenticate the release through a trusted channel before deployment.

Wheel SHA-256

```
c328adae09cb6c86172afa60623188d9de7e33ec078b12a711435440fad7f07b
```
