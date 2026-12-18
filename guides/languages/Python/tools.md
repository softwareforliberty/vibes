# Python Tools

The free/open source tools that lint, format and check Python code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [Ruff](https://docs.astral.sh/ruff/) | MIT | Formatting, Linting, Auditing | Formatting, import sorting, linting and security checks |
| [mypy](https://mypy-lang.org/) | MIT | Linting | Static type checking |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [pip-audit](https://github.com/pypa/pip-audit) | Apache-2.0 | Auditing | Checking installed packages against known vulnerabilities |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [Vulture](https://github.com/jendrikseipp/vulture) | MIT | Code quality | Finding unused code |
| [pytest](https://docs.pytest.org/) | MIT | Code quality, Testing | Running the tests, or only the ones named |
| [Coverage.py](https://coverage.readthedocs.io/) | Apache-2.0 | Code quality | Measuring test coverage |
| [mutmut](https://mutmut.readthedocs.io/) | BSD-3-Clause | Code quality | Mutation testing |
| [import-linter](https://github.com/seddonym/import-linter) | BSD-2-Clause | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`pyproject.toml`](pyproject.toml) | Ruff, mypy, Vulture, Coverage.py and mutmut |
| [`vulture_whitelist.py`](vulture_whitelist.py) | Vulture |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/python.yaml`](.opengrep/python.yaml) | Opengrep |

## Configuration

Code must pass all three checks with **no errors or warnings**:

```sh
ruff format .
ruff check .
mypy .
```

Put the settings for every Python tool on this page in `pyproject.toml`:

```toml
# Template: merge these tool settings into the project's pyproject.toml.

[tool.ruff]
line-length = 88
target-version = "py310"

[tool.ruff.lint]
select = [
  "E", # pycodestyle errors
  "W", # pycodestyle warnings
  "F", # Pyflakes
  "I", # import sorting
  "N", # naming
  "D", # docstrings
  "UP", # modern syntax
  "B", # likely bugs
  "SIM", # simplifications
  "S", # security
  "RUF", # Ruff-specific checks
]
# Rules that conflict with the formatter.
ignore = ["W191", "E111", "E114", "E117", "D206", "D300"]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.per-file-ignores]
# pytest uses assert, and tests need no docstrings.
"tests/**" = ["S101", "D"]

[tool.mypy]
strict = true

[tool.vulture]
paths = ["src", "tests", "vulture_whitelist.py"]
# Vulture rates unused functions, classes and variables at 60%.
min_confidence = 60

[tool.coverage.run]
branch = true
source = ["src"]

[tool.coverage.report]
fail_under = 80
show_missing = true

[tool.mutmut]
source_paths = ["src/"]
pytest_add_cli_args_test_selection = ["tests/"]
```

- `ruff format` owns layout. Don't hand-format code it will rewrite, and
  don't argue with its output in review.

## Auditing

### Security analysis

Ruff's `S` rules, enabled in the [configuration](#configuration), are a port
of Bandit's checks. They catch the common unsafe calls: `eval()`, `pickle`
loads, `subprocess` with `shell=True`, and `yaml.load()` without a safe
loader.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `requirements.txt`, `poetry.lock` and
`Pipfile.lock` and checks every pinned version against the OSV database.

```sh
osv-scanner scan source -r .
```

pip-audit checks the packages actually installed in the environment, which
catches anything installed outside the lockfile. `--strict` fails on any
package it can't look up, and the project itself isn't published, so
install the project editable (`pip install -e .`) and skip editable
packages:

```sh
pip-audit --strict --skip-editable
```

### Secrets

Scan the working tree and the full git history for committed secrets. A
secret that reaches history stays exposed after it's deleted, so rotate any
secret gitleaks finds, then remove it.

```sh
gitleaks git --redact
gitleaks dir --redact
```

## Code quality

### Complexity

Fail the build on any function with a cyclomatic complexity over 10 or more
than 60 lines of code. A function past either limit is hard to test and
should be split.

```sh
lizard -l python -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format python --min-tokens 50 --exit-code 1 src
```

### Dead code

Vulture finds unused functions, classes, variables and imports. Python is
dynamic, so it can't see every use: confirm each finding before deleting
it, and list names that are used indirectly (for example, by a framework) in
a whitelist file.

```sh
vulture
```

The paths and the confidence threshold come from `[tool.vulture]` in
`pyproject.toml`. It reads `tests` too, so code the tests use isn't
reported. The threshold is 60% because Vulture rates every unused
function, class and variable at 60%; a higher one reports only unused
imports, which Ruff already catches.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
coverage run -m pytest
coverage report
```

The settings are in `[tool.coverage]` in `pyproject.toml` (see
[Configuration](#configuration)).

### Mutation testing

mutmut makes small changes to the code, such as turning `>=` into `>`, and
runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
`scripts/audit` runs only the mutants in modules changed since the base
branch. mutmut names each mutant after its module, such as
`shop.price.x_discount__mutmut_2`, so the command turns each changed path
under `src/` into a module pattern:

```sh
modules=$(git diff --name-only --diff-filter=d origin/main... -- 'src/*.py' |
  sed -e 's|^src/||' -e 's|/__init__\.py$||' -e 's|\.py$||' \
    -e 's|/|.|g' -e 's|$|.*|')
if [ -n "$modules" ]; then
  rm -rf mutants
  mutmut run $modules > /dev/null
  mutmut results
  mutmut export-cicd-stats
  python - <<'END'
import json
import sys
from pathlib import Path

stats = json.loads(Path("mutants/mutmut-cicd-stats.json").read_text())
killed = stats["killed"] + stats["timeout"]
tested = killed + stats["survived"] + stats["no_tests"]
score = 100 * killed / tested if tested else 100
print(f"Mutation score: {score:.1f}%")
sys.exit(score < 80)
END
fi
```

- mutmut has no minimum of its own, so the script reads the counts mutmut
  exports and fails when the mutation score, the share of mutants the
  tests kill, is under 80%. That's the same bar as coverage. Some mutants
  can't be killed, because they don't change what the code does, so 100%
  is rarely reachable; 80% leaves room for them and still fails a change
  whose tests check little.
- `rm -rf mutants` clears results from earlier runs, which would otherwise
  count towards the score. Add `mutants/` to `.gitignore`.
- mutmut runs only on systems with `fork()`: Linux and macOS, or WSL on
  Windows. It reads `source_paths` and the test directory from
  `[tool.mutmut]` in `pyproject.toml` (see [Configuration](#configuration)).
- Install it as a development dependency. This guide was checked with
  mutmut 3.8.1.

`mutmut results` lists each survivor by name, and `mutmut show` prints its
diff:

```text
$ mutmut show shop.price.x_discount__mutmut_2
# shop.price.x_discount__mutmut_2: survived
--- src/shop/price.py
+++ src/shop/price.py
@@ -1,5 +1,5 @@
 def discount(total: float) -> float:
     """Apply a 10% discount to totals of 100 or more."""
-    if total >= 100:
+    if total >= 101:
         return total * 0.9
     return total
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. `no tests` means no test reaches the function
at all. If a mutant can't change behavior, mark the line
`# pragma: no mutate` with the reason, rather than writing a test that
contorts the code.

### Testing

[pytest](https://docs.pytest.org/) runs the `test_*.py` files in `tests/`,
a `test_price.py` for each `src/shop/price.py`. Checked with pytest 9.2.0,
Python 3.13.18, Bash 5.2.37, shfmt 3.14.1 and ShellCheck 0.11.0. It needs
no network.

```sh
pytest -q -p no:cacheprovider tests/test_price.py            # one file
pytest -q -p no:cacheprovider tests/test_price.py::test_heavy # one test
pytest -q -p no:cacheprovider tests/billing                  # a folder
pytest --collect-only -q -p no:cacheprovider                 # list tests
```

- `src/shop/price.py` stands for `tests/test_price.py`, which the script
  finds under `tests/` by name. Nothing is built.
- `-p no:cacheprovider` turns off the last-failed cache, which would change
  which tests run. Leave out `--cov`, so no coverage data is written;
  `fail_under` applies only to `coverage report`, not to these runs.
- `-q` prints a dot for each pass and each failure in full; `-v` prints a
  `PASSED` line for each test instead.
- A name that matches no test, alone or next to one that does, exits 4
  with `ERROR: not found:` naming it, and runs nothing. A file with no
  tests exits 5, and a collection error or an interrupted run exits 2. A
  failing test exits 1. A collection error is a test file that doesn't
  import, such as one importing a function with no stub yet: it hasn't
  run, so it isn't red. The end of the script's `main` maps 4 and 5 to 2,
  and 2 to 3, saying the stub isn't finished:
  ```bash
  local status=0
  pytest -q -p no:cacheprovider -- "${targets[@]}" || status=$?
  case ${status} in
    4 | 5) exit 2 ;; # A name matches no test; pytest names it above.
    2)
      # A test file that doesn't import, or an interrupted run.
      echo "test-one: the tests didn't collect, so this isn't red:" \
        "finish the stub they call" >&2
      exit 3
      ;;
    *) exit "${status}" ;;
  esac
  ```

### Architecture

import-linter checks the imports between the project's own packages against
a set of contracts, so the core can't come to depend on its edges. It's how
Python projects
[enforce their layers](../../../architecture/README.md#enforce-it).

Install it as a development dependency, and run it in an environment where
the project itself is installed (`pip install -e .`), because it finds the
packages by importing them. It exits non-zero when any contract is broken:

```sh
lint-imports
```

It reads its contracts from `pyproject.toml`. They depend on each project's
layers, so they aren't in the template; add them to the project's own file.
The package names here are examples: replace them with the layers in the
project's `design.md`.

```toml
[tool.importlinter]
root_packages = ["app", "tests"]

[[tool.importlinter.contracts]]
name = "The core doesn't depend on the edges"
type = "forbidden"
source_modules = ["app.core"]
forbidden_modules = ["app.adapters", "app.cli"]

[[tool.importlinter.contracts]]
name = "No import cycles between packages"
type = "acyclic_siblings"
ancestors = ["app"]

[[tool.importlinter.contracts]]
name = "Only a package's own modules import its private modules"
type = "private_modules"
```

The `forbidden` contract also catches indirect imports, such as `app.core`
importing a module that imports `app.adapters`. The edges may import the
core. The `acyclic_siblings` contract fails when the packages under `app`
import each other in a cycle.

The `private_modules` contract gives each package a front door. It needs
import-linter 2.17 or later. It follows Python's own convention: a module
whose name starts with `_` is private to the package that holds it. Name the
entry points plainly, such as `app/core/__init__.py` or
`app/core/greeting.py`, and keep the rest behind an underscore, such as
`app/core/_pricing.py` or a `_internal/` folder. The core's own modules may
import them. The edges and the tests may not, and a breach prints the import
and its line:

```text
- app.adapters.console -> app.core._pricing (l.1)
```

- One contract covers every package, so a new package needs no new rule.
- It checks only the packages in `root_packages`, so `tests` is listed
  there. Make it a package, with an `__init__.py` in `tests` and in each
  folder under it, and run `lint-imports` from the repository root, where
  it can import `tests`.
- To let one import through, list it in the contract's `ignore_imports`,
  such as `ignore_imports = ["app.adapters.console -> app.core._pricing"]`,
  with a comment naming the breach.

## Sources

- [pytest: how to invoke pytest](https://docs.pytest.org/en/stable/how-to/usage.html)
- [mutmut documentation](https://mutmut.readthedocs.io/)
