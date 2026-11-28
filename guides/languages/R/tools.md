# R Tools

The free/open source tools that lint, format and check R code, and how to run
them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [styler](https://styler.r-lib.org/) | MIT | Formatting | Formatting code to the tidyverse style |
| [lintr](https://lintr.r-lib.org/) | MIT | Linting, Auditing, Code quality | Style, correctness and complexity checks |
| [cyclocomp](https://github.com/gaborcsardi/cyclocomp) | MIT | Code quality | Measuring function complexity for lintr |
| [R CMD check](https://cran.r-project.org/doc/manuals/r-release/R-exts.html#Checking-packages) | GPL-2 or GPL-3 | Linting | Checking a package's code, documentation and dependencies |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [testthat](https://testthat.r-lib.org/) | MIT | Code quality, Testing | Running the tests, or only the ones named |
| [covr](https://covr.r-lib.org/) | MIT | Code quality | Measuring test coverage |
| [muttest](https://jakubsob.github.io/muttest/) | MIT | Code quality | Mutation testing |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.lintr`](.lintr) | lintr |
| [`.Rbuildignore`](.Rbuildignore) | `R CMD build` |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/r.yaml`](.opengrep/r.yaml) | Opengrep |

## Configuration

Code must pass all three checks with **no errors, warnings or notes**:

```sh
Rscript -e 'styler::style_pkg(dry = "fail")'
lib="$(mktemp -d)"
R CMD INSTALL --library="${lib}" .
R_LIBS="${lib}" \
  Rscript -e 'if (length(lintr::lint_package())) quit(status = 1)'
out="$(mktemp -d)"
(cd "${out}" && R CMD build "${OLDPWD}" &&
  _R_CHECK_CRAN_INCOMING_=false R CMD check --as-cran --no-manual ./*.tar.gz)
grep -qx 'Status: OK' "${out}"/*.Rcheck/00check.log
```

- **Install the package before linting it.** lintr's
  `object_usage_linter()` finds a package's imports through its installed
  copy. Without one, it reports every function imported from another
  package, such as `read_xml` from `@importFrom xml2 read_xml`, as `no
  visible global function definition`. Installing into a temporary
  library leaves nothing in the project.
- **`R CMD check` exits 0 on warnings and notes,** and fails only on
  errors. The last line fails the check unless the log's status is `OK`.
- **Build and check in a temporary directory.** Run in the project, they
  leave a tarball and a `.Rcheck` directory behind, which the commit gate
  refuses as untracked files.
- `_R_CHECK_CRAN_INCOMING_=false` skips CRAN's incoming checks. They need
  the network, and report every package that isn't on CRAN yet as a new
  submission. Run a full `R CMD check --as-cran` before submitting to CRAN.
- `--no-manual` skips building the PDF manual, which needs LaTeX. The
  documentation checks still run.

Put the lintr settings in `.lintr` at the package root:

```
linters: linters_with_defaults(
    line_length_linter(80L),
    cyclocomp_linter(complexity_limit = 10L),
    undesirable_function_linter()
  )
exclusions: list(
    "tests/testthat.R" = list(undesirable_function_linter = Inf)
  )
encoding: "UTF-8"
```

- styler owns layout. Don't hand-format code it will rewrite.
- lintr's default linters check the naming, assignment, spacing and quote
  rules in the style guide. `cyclocomp_linter()` isn't a default, so the
  config adds it.
- `tests/testthat.R` calls `library()` to load the package under test, so
  `undesirable_function_linter()` skips that one file.
- `R CMD check` catches undeclared dependencies, undocumented arguments and
  code that uses undefined variables.

`R CMD check` reports any hidden file in the package as a note, so
`.Rbuildignore` keeps the tool config files out of the built package.
Each line is a regular expression matched against paths from the package
root:

```text
^\.editorconfig$
^\.jscpd\.json$
^\.lintr$
^\.opengrep$
```

## Auditing

### Security analysis

`undesirable_function_linter()`, enabled in the
[configuration](#configuration), flags functions the idioms ban, such as
`attach()` and `setwd()`.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS licence. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source licence, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Opengrep's R support is experimental. The starter rules in
[`.opengrep/r.yaml`](.opengrep/r.yaml) cover the unsafe calls in the
[security idioms](idioms.md#security), such as `eval(parse(...))` and
`readRDS()`; test them against known examples before relying on them.

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads renv's `renv.lock` and checks every pinned
version against the OSV database.

```sh
osv-scanner scan source -r .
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

lizard doesn't support R. `cyclocomp_linter()`, set in the
[configuration](#configuration), fails the lint on any function with a
cyclomatic complexity over 10. No FOSS tool limits function length in R, so
review long functions by hand and split any that do more than one thing.

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format r --min-tokens 50 --exit-code 1 R
```

### Dead code

lintr's default `object_usage_linter()` reports local variables that are
assigned but never used. No FOSS tool finds unused functions across a
package, so check that every internal function has a caller before keeping
it.

### Coverage

Measure line coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
Rscript -e 'cov <- covr::package_coverage()
  print(cov)
  if (covr::percent_coverage(cov) < 80) quit(status = 1)'
```

### Mutation testing

muttest makes small changes to the package's code, such as turning `>=`
into `>`, and runs the testthat tests against each one. A change the tests
still pass, a surviving mutant, is behaviour no test pins down. A full run
is slow, so `scripts/audit` mutates only the files in `R/` changed since
the base branch, and skips the run when there are none:

```sh
files=$(git diff --name-only --diff-filter=d origin/main... -- 'R/*.R')
[ -z "$files" ] || Rscript -e 'plan <- muttest::muttest_plan(
    c(
      muttest::arithmetic_operators(),
      muttest::comparison_operators(),
      muttest::logical_operators(),
      muttest::condition_mutations()
    ),
    source_files = commandArgs(trailingOnly = TRUE)
  )
  if (nrow(plan) > 0) {
    score <- muttest::muttest(plan)
    if (is.na(score) || score < 0.8) quit(status = 1)
  }' $files
```

- The mutators are operators and conditions, where a missing test most
  often hides. Add others from the
  [mutator reference](https://jakubsob.github.io/muttest/articles/mutators.html)
  as the tests grow.
- A changed file with nothing to mutate makes an empty plan, which passes.

Install it as a development dependency, listed under `Suggests`. This
guide was checked with muttest 0.3.0 and testthat 3.3.2.

`muttest()` returns the mutation score, the share of mutants the tests
kill, and the command exits non-zero when it's under 80%. That's the same
bar as coverage. Some mutants can't be killed, because they don't change
what the code does, so 100% is rarely reachable; 80% leaves room for them
and still fails a change whose tests check little.

Under `Survived Mutants`, the report prints each survivor with its file,
mutator, line and a diff:

```text
price.R  >= → >
  7-   if (total >= 100) {
  7+   if (total > 100) {
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. muttest has no way to skip a single mutant,
so if one can't change behaviour, leave it to the margin under 80% rather
than writing a test that contorts the code.

### Testing

[testthat](https://testthat.r-lib.org/) runs the `test-*.R` files in
`tests/testthat/`, a `test-price.R` for each `R/price.R`. Checked with
testthat 3.3.2, pkgload 1.5.3, R 4.6.2, Bash 5.3.15, shfmt 3.14.1 and
ShellCheck 0.11.0. It needs no network.

```sh
# One file. Add desc = "a heavy parcel costs 500" to run one test.
Rscript -e 'testthat::test_file("tests/testthat/test-price.R",
  package = "shop", load_package = "source", stop_on_failure = TRUE)'
# A folder. Only files directly in it run, not those in its subfolders.
Rscript -e 'testthat::test_dir("tests/testthat", package = "shop",
  load_package = "source")'
```

- `R/price.R` stands for `tests/testthat/test-price.R`. Nothing is built:
  `load_package = "source"` loads `R/` with pkgload. `test_file` exits 0
  when a test fails unless `stop_on_failure = TRUE`; `test_dir` has it on.
- The default reporter prints a line for each file and each failure in
  full, not a line for each test. It writes nothing, so no flags are needed.
  testthat can't list tests, so the script lists the `test_that("...")`
  lines with `grep`.
- A `desc` that matches no test makes testthat abort with exit 1, as a
  failing test does, and so does a missing file. The script takes an
  argument that isn't a test file, folder or `R/` file for a description,
  finds it in the test files with `grep`, and exits 2 for each that no
  file holds, before it runs anything:
  ```bash
  local -a files
  mapfile -t files < <(grep -lF "\"${arg}\"" "${dir}"/test-*.R || true)
  ((${#files[@]} > 0)) || return 1
  ```
  The caller prints `unknown test: <name>` and exits 2 when `resolve`
  fails. It relies on double-quoted descriptions, as the style guide says.

### Architecture

Make each layer its own package, in its own directory, so the package
system [enforces the layers](../../../architecture/README.md#enforce-it).
The names are examples: replace them with the layers in the project's
`design.md`. The core, `appcore` in `core/`, lists no other layer in its
`DESCRIPTION`. Each edge lists the layers it uses under `Imports`.

`R CMD check` warns about a call through `::` to a package the
`DESCRIPTION` doesn't list, and the check under
[Configuration](#configuration) fails on any warning:

```text
* checking dependencies in R code ... WARNING
'::' or ':::' import not declared from: ‘appcli’
```

So the core can't call an edge through `::` without listing it. Fail
`scripts/check` on any mention of an edge in the core's directory, which
catches the listing too:

```sh
if find core -type f -exec grep -nE \
    '(^|[^[:alnum:].])app(adapters|cli)([^[:alnum:].]|$)' /dev/null {} + |
  grep .; then
  echo 'the core must not use an edge' >&2
  exit 1
fi
```

```text
core/DESCRIPTION:12:Imports: appadapters
the core must not use an edge
```

A package's entry points are the functions its `NAMESPACE` exports. Other
packages can still reach the rest with `:::`, and the `R CMD check` under
[Configuration](#configuration) doesn't report it. Fail on any `:::`, in
the code and the tests:

```sh
if find core adapters cli -name '*.R' -exec grep -n ':::' /dev/null {} + |
  grep .; then
  echo 'use a package only through its exports' >&2
  exit 1
fi
```

- `/dev/null` makes grep name the file even when `find` passes it only one.
  `find` doesn't pass on grep's exit status, so the final `grep .` decides:
  it succeeds only when a line matched.
- Review must catch what the searches can't see: `get()`,
  `getFromNamespace()`, `asNamespace()` and `environment()` reach
  unexported functions with no `:::`.

A package's own tests can call its unexported functions with no `:::` at
all, because `test_check()` runs them in a copy of the package's namespace.
Run them in a child of the global environment instead, which sees only the
exports that `library()` attached. In each package's `tests/testthat.R`,
such as `core/tests/testthat.R`:

```r
library(testthat)
library(appcore)

# Run the tests with only the exports in scope, as callers see them.
test_check("appcore", env = new.env(parent = globalenv()))
```

A test that calls an internal function then fails under `R CMD check`,
naming the file and line:

```text
── Error ('test-breach.R:3:3'): title_case() capitalises ───────────────────────
Error in `title_case("ada")`: could not find function "title_case"
```

`devtools::test()` and `testthat::test_local()` don't read `testthat.R`, and
give the tests every function, so only `R CMD check` catches it.

`scripts/check` runs the commands under [Configuration](#configuration) in
each package, core first. It installs each package into a temporary
library first: the next packages' checks need it, and lintr finds a
package's imports through its installed copy. With `set -e`:

```sh
lib="$(mktemp -d)"
R_LIBS="${lib}"
export R_LIBS
for pkg in core adapters cli; do
  R CMD INSTALL --library="${lib}" "${pkg}"
  (
    cd "${pkg}"
    Rscript -e 'styler::style_pkg(dry = "fail")'
    Rscript -e 'if (length(lintr::lint_package())) quit(status = 1)'
    out="$(mktemp -d)"
    (cd "${out}" && R CMD build "${OLDPWD}" &&
      _R_CHECK_CRAN_INCOMING_=false R CMD check --as-cran --no-manual \
        ./*.tar.gz)
    grep -qx 'Status: OK' "${out}"/*.Rcheck/00check.log
  )
done
```

To let one existing breach through, skip its file in the search with
`! -path`, with a comment naming the breach and how to fix it.

Prove each check bites. For the last, the builder keeps a new core test
that calls an internal function as
`scripts/breaches/test-calls-internal.patch`:

```text
Rule: tests use a package only through its exports
Fails with: could not find function "title_case"

diff --git a/core/tests/testthat/test-breach.R b/core/tests/testthat/test-breach.R
new file mode 100644
index 0000000..4be5960
--- /dev/null
+++ b/core/tests/testthat/test-breach.R
@@ -0,0 +1,4 @@
+# Breach: a test calls an internal function.
+test_that("title_case() capitalises", {
+  expect_identical(title_case("ada"), "Ada")
+})
```

## Sources

- [testthat: run tests](https://testthat.r-lib.org/reference/test_file.html)
- [muttest documentation](https://jakubsob.github.io/muttest/)
- [Writing R Extensions: package dependencies](https://cran.r-project.org/doc/manuals/r-release/R-exts.html#Package-Dependencies)
- [Writing R Extensions: package namespaces](https://cran.r-project.org/doc/manuals/r-release/R-exts.html#Package-namespaces)
- [testthat: `test_dir()`](https://testthat.r-lib.org/reference/test_dir.html)
