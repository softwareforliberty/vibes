# Dart Tools

The free/open source tools that lint, format and check Dart code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [Dart SDK](https://dart.dev/tools) (`dart format`, `dart analyze`, `dart pub`) | BSD-3-Clause | Formatting, Linting, Auditing | Formatting, static analysis, and dependency advisories |
| [lints](https://pub.dev/packages/lints) | BSD-3-Clause | Linting | The Dart team's recommended lint rule set |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [dart_code_linter](https://pub.dev/packages/dart_code_linter) | MIT | Code quality | Measuring function complexity, length and nesting |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [test](https://pub.dev/packages/test) (`dart test`) | BSD-3-Clause | Code quality, Testing | Running the tests, or only the ones named |
| [coverage](https://pub.dev/packages/coverage) | BSD-3-Clause | Code quality | Measuring test coverage |
| [mutation_test](https://pub.dev/packages/mutation_test) | BSD-3-Clause | Code quality | Mutation testing |
| [import_lint](https://pub.dev/packages/import_lint) | MIT | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the project root. Each one matches the settings this
guide describes.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, including IntelliJ IDEA and Android Studio |
| [`analysis_options.yaml`](analysis_options.yaml) | `dart analyze` and dart_code_linter |
| [`.opengrep/dart.yaml`](.opengrep/dart.yaml) | Opengrep: starter rules for the [security idioms](idioms.md#security) |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`mutation_test.xml`](mutation_test.xml) | mutation_test |

## Configuration

Code must pass both checks with **no errors, warnings or lints**:

```sh
dart format --output=none --set-exit-if-changed .
dart analyze --fatal-infos
```

`--fatal-infos` fails the build on lint findings too, which the analyzer
otherwise reports only as information.

`analysis_options.yaml`:

```yaml
---
include: package:lints/recommended.yaml

analyzer:
  language:
    strict-casts: true
    strict-inference: true
    strict-raw-types: true

linter:
  rules:
    - always_declare_return_types
    - avoid_dynamic_calls
    - directives_ordering
    - only_throw_errors
    - prefer_final_locals
    - prefer_relative_imports
    - prefer_single_quotes
    - public_member_api_docs
    - type_annotate_public_apis
    - unawaited_futures
    - unreachable_from_main

dart_code_linter:
  metrics:
    cyclomatic-complexity: 10
    source-lines-of-code: 60
    maximum-nesting-level: 3
```

- The three `strict-` modes stop implicit casts from `dynamic`, inference
  that falls back to `dynamic`, and generic types used without type
  arguments.
- The extra lint rules enforce the [style guide](coding-style.md): sorted
  imports, single quotes, annotated and documented public APIs, and `final`
  locals. `unawaited_futures` enforces the
  [async rules](idioms.md#async-code).
- The `dart_code_linter` block sets the limits that
  [Complexity](#complexity) checks.
- `dart format` owns layout, and the analyzer checks only for bugs and
  conventions, so the two never conflict. Run `dart fix --apply` to apply
  the analyzer's automatic fixes.

## Auditing

### Security analysis

Opengrep's Dart support is experimental, so treat its findings as a review
list and check the results by hand when you upgrade it.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Write rules for the patterns the [security idioms](idioms.md#security)
forbid, such as `Process.run()` with `runInShell: true` and SQL built by
string interpolation.

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `pubspec.lock` and checks every pinned
version against the OSV database.

```sh
osv-scanner scan source -r .
```

`dart pub get` also prints a warning for any resolved package with a
security advisory in the GitHub Advisory Database. Don't add an advisory to
`ignored_advisories` in `pubspec.yaml` without a comment saying why it
doesn't apply.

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

lizard doesn't support Dart, so use dart_code_linter, an open-source fork of
Dart Code Metrics. Fail the build on any function with a cyclomatic
complexity over 10 or more than 60 lines of code. A function past either
limit is hard to test and should be split.

The limits are in the `dart_code_linter` block of `analysis_options.yaml`
(see [Configuration](#configuration)). The command only reports a function
past a limit, so `--set-exit-on-violation-level=warning` makes it fail the
build:

```sh
dart run dart_code_linter:metrics analyze lib \
    --set-exit-on-violation-level=warning
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format dart --min-tokens 50 --exit-code 1 lib
```

### Dead code

The analyzer reports unused imports, private declarations, fields and local
variables, and code that can never run, as warnings that
`dart analyze --fatal-infos` already fails on. For applications, the
`unreachable_from_main` lint in the [configuration](#configuration) also
reports public declarations that nothing reachable from `main()` uses.

### Coverage

Measure line coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

The `coverage` package runs the tests and writes an LCOV report to
`coverage/lcov.info`. `--branch-coverage` collects branch data for the
report as well:

```sh
dart run coverage:test_with_coverage --branch-coverage --fail-under=80
```

### Mutation testing

mutation_test makes small changes to the code, such as turning `>=` into
`>`, and runs `dart test` against each one. A change the tests still pass,
a surviving mutant, is behavior no test pins down. Each mutant runs the
whole suite, so `scripts/audit` mutates only the files under `lib` changed
since the base branch, and skips the run when there are none:

```sh
files=$(git diff --name-only --diff-filter=d origin/main... -- 'lib/*.dart')
[ -z "$files" ] || dart run mutation_test --rules mutation_test.xml \
  --builtin --format junit $files
```

Add it as a dev dependency. This guide was checked with mutation_test
1.8.1, which runs on any Dart 3 SDK; dart_mutant and butcher need Dart 3.11
or later, newer than the [baseline](coding-style.md#language-baseline):

```sh
dart pub add --dev mutation_test:1.8.1
```

[`mutation_test.xml`](mutation_test.xml) holds only the threshold.
`--builtin` keeps the built-in mutation rules, which `--rules` would
otherwise turn off:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!-- Read by mutation_test, with its builtin rules, through --rules. -->
<mutations version="1.2">
  <!-- Fail the run when the tests detect under 80% of the mutants. -->
  <threshold failure="80">
    <rating over="95" name="A"/>
    <rating over="80" name="B"/>
    <rating over="60" name="C"/>
    <rating over="40" name="D"/>
    <rating over="20" name="E"/>
    <rating over="0" name="F"/>
  </threshold>
</mutations>
```

The run exits non-zero when the tests detect under 80% of the mutants.
That's the same bar as coverage. Some mutants can't be killed, because
they don't change what the code does, so 100% is rarely reachable; 80%
leaves room for them and still fails a change whose tests check little.
The rules are text patterns, not syntax-aware, so a mutant that doesn't
compile fails the tests and counts as detected, though no test caught it.
That raises the score without any test being stronger, and can lift weak
tests over the bar. So write rules that keep the code compiling, such as
swapping one comparison operator for another of the same type, and when
the score is near the bar, read the detected mutants too: one detected
only because it doesn't compile counts for nothing, and a test that
fails on it is still to write.

The console prints only the totals. The JUnit report,
`mutation-test-report/mutation-test.junit.xml`, lists each survivor as a
failure with its file, line and change:

```text
File: lib/src/price.dart
Line: 3
Original line:   if (total >= 100) {
Mutation:   if (total > 100) {
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. Add `mutation-test-report/` to `.gitignore`.

### Testing

[`dart test`](https://pub.dev/packages/test) runs the `package:test` tests
in `test/`, a `foo_test.dart` file for each `lib/.../foo.dart`. Checked with
Dart 3.14.1, test 1.33.0, Bash 5.2.21, shfmt 3.14.1 and ShellCheck 0.11.0.
After one `dart pub get`, it needs no network:

```bash
dart test test/price_test.dart                               # one file
dart test 'test/price_test.dart?full-name=cost heavy parcel' # one test
dart test test/billing                                       # a folder
```

- A test's `full-name` is its `group()` and `test()` names joined by
  spaces. `lib/src/price.dart` stands for `price_test.dart`, which the
  script finds under `test/`.
- Nothing is built: `dart test` compiles each file as it loads it. It can't
  list tests, so the script lists the `*_test.dart` files. It needs no
  flags, and writes nothing but the `.dart_tool/` cache. The default
  `expanded` reporter prints a line per test, and each failure in full.
- Names given together add up, and `dart test` fails only when none match,
  so the script runs each name apart. A name matching no test exits 79,
  `No tests ran`, and a failing test or a missing file exits 1, so the
  script checks each path, and exits 2 for 79 or a missing path.
- A test file that doesn't compile, such as one calling a function with no
  stub yet, fails to load: `dart test` prints `Failed to load` and exits
  1, as a failing test does. It hasn't run, so it isn't red: the script
  looks for that line and exits 3, saying the stub isn't finished. This
  exit 3 handling hasn't been run with Dart:
  ```bash
  log=$(mktemp)
  for target in "${targets[@]}"; do
    status=79 # nothing ran: no such file, or no such test
    if [[ -e ${target%%\?*} ]]; then
      status=0
      dart test "${target}" 2>&1 | tee -- "${log}" || status=$?
    fi
    ((status != 79)) || {
      echo "unknown test: ${target}" >&2
      exit 2
    }
    if grep -q 'Failed to load' -- "${log}"; then
      echo "test-one: ${target} didn't compile, so this isn't red:" \
        "finish the stub it calls" >&2
      exit 3
    fi
    ((status == 0)) || failed=1
  done
  exit "${failed}"
  ```

### Architecture

import_lint enforces the layers as the
[architecture guide](../../../architecture/README.md#enforce-it) asks: it fails
the build when a file imports a layer it may not use. It checks relative
imports as well as `package:` ones. It has no check for dependency cycles,
so write a rule for each import a layer may not make: when every allowed
import points inward, no cycle between layers can form.

Add it as a dev dependency with `dart pub add --dev import_lint`, then add
the rules to `analysis_options.yaml`. The paths are examples: replace them
with the layers in the project's `design.md`.

```yaml
plugins:
  import_lint: ^2.0.0

import_lint:
  severity: error
  rules:
    core_imports_no_edge:
      target: package:my_app/src/core/**
      from: package:my_app/src/{adapters,cli}/**
      except: []
    core_entry_points_only:
      target: package:my_app/{*.dart,src/{adapters,cli}/**}
      from: package:my_app/src/core/*/**
      except: []
```

- Each rule forbids files matching `target` from importing files matching
  `from`. Here the core may import no edge, and the edges may import the
  core.
- A component's entry points are the files directly in its directory, such
  as `lib/src/core/core.dart`, which can export what's kept in its
  subdirectories, such as `lib/src/core/internal/`. `core_entry_points_only`
  keeps those subdirectories from every file outside the core, while the
  core's own files import each other freely. import_lint can't say "any
  other component", so write a rule like it for each component, listing the
  others in `target`.
- `severity: error` makes the command exit 1 on a breach. It prints the file,
  line and rule of each forbidden import:

  ```sh
  dart run import_lint
  ```

- The `plugins` entry also runs the rules inside the analyzer, so
  `dart analyze --fatal-infos` and the IDE report the same breaches.

import_lint checks only the `import` lines of files in `lib/`. It skips the
tests in `test/` and every `export` line, so a test or a top-level `lib/`
file could reach past an entry point unseen. Add this check to
`scripts/check` to hold them to the entry points too. It prints each
offending line and fails:

```sh
if grep -rnE "^(import|export) .*src/[^/']+/[^/']+/" test lib/*.dart; then
  echo 'Only entry points may be imported here.' >&2
  exit 1
fi
```

## Sources

- [test package](https://pub.dev/packages/test)
- [Testing Dart](https://dart.dev/tools/dart-test)
- [mutation_test documentation](https://pub.dev/packages/mutation_test)
