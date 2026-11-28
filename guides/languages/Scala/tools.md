# Scala Tools

The free/open source tools that lint, format and check Scala code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [Scala compiler](https://www.scala-lang.org/) (`scalac`) | Apache-2.0 | Linting, Code quality | Compiling, and linting through its warnings, including unused code |
| [scalafmt](https://scalameta.org/scalafmt/) | Apache-2.0 | Formatting | Formatting: applies [Layout](coding-style.md#layout) automatically |
| [scalafix](https://scalacenter.github.io/scalafix/) | BSD-3-Clause | Linting, Code quality | Rewrites and lint rules, including import order and unused code |
| [WartRemover](https://www.wartremover.org/) | Apache-2.0 | Linting | Rejecting unsafe constructs such as `null`, `var` and `Option.get` |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [sbt-dependency-check](https://github.com/nMoncho/sbt-dependency-check) | MIT | Auditing | Checking the resolved classpath against known vulnerabilities, using OWASP Dependency-Check |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [scoverage](https://github.com/scoverage/sbt-scoverage) | Apache-2.0 | Code quality | Measuring statement and branch coverage |
| [Stryker4s](https://stryker-mutator.io/docs/stryker4s/getting-started/) | Apache-2.0 | Code quality | Mutation testing |
| [sbt](https://www.scala-sbt.org/1.x/docs/Testing.html) | Apache-2.0 | Code quality, Testing | Running the tests, or only the ones named |
| [ArchUnit](https://www.archunit.org/) | Apache-2.0 | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.scalafmt.conf`](.scalafmt.conf) | scalafmt, and IntelliJ IDEA and Metals when set to use it |
| [`.scalafix.conf`](.scalafix.conf) | scalafix |
| [`build.sbt`](build.sbt) | sbt: compiler warnings, WartRemover, scoverage, sbt-dependency-check and Stryker4s |
| [`project/plugins.sbt`](project/plugins.sbt) | sbt: the scalafmt, scalafix, WartRemover, scoverage, sbt-dependency-check and Stryker4s plugins |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/scala.yaml`](.opengrep/scala.yaml) | Opengrep |

`build.sbt` and `project/plugins.sbt` are templates: merge their settings into
the project's own build.

## Recommended setup

Format, then check. Code must build with **no warnings** and no findings.

```sh
sbt "scalafmtCheckAll; scalafixAll --check; compile"
```

Pass the commands as one argument, separated by `;`. sbt 2 runs its
arguments as a single command line, so separate arguments don't work there.

Configure scalafmt in [`.scalafmt.conf`](.scalafmt.conf). Pin the version,
so every machine formats the same way. The settings indent parameter lists
once, never line code up in columns, and keep a `@param` description on its
tag's line, as [coding-style.md](coding-style.md) asks:

```hocon
version = "3.11.5"
runner.dialect = scala3
maxColumn = 100
indent.defnSite = 2
align.preset = none
docstrings.wrap = fold
rewrite.scala3.convertToNewSyntax = true
rewrite.scala3.removeOptionalBraces = true
rewrite.scala3.insertEndMarkerMinLines = 15
rewrite.trailingCommas.style = always
```

Configure scalafix in [`.scalafix.conf`](.scalafix.conf).
`OrganizeImports.removeUnused` removes unused imports, so `RemoveUnused`
handles only the other unused code; running both on imports makes them
conflict:

```hocon
rules = [
  OrganizeImports,
  RemoveUnused,
  DisableSyntax,
]
DisableSyntax.noNulls = true
DisableSyntax.noReturns = true
DisableSyntax.noVars = true
OrganizeImports.groups = ["*"]
OrganizeImports.removeUnused = true
RemoveUnused.imports = false
```

Add the plugins in [`project/plugins.sbt`](project/plugins.sbt):

```scala
// Template: merge these plugins into the project's project/plugins.sbt.
// Pin every plugin to its latest release when you copy it.

addSbtPlugin("org.scalameta" % "sbt-scalafmt" % "2.6.2")
addSbtPlugin("ch.epfl.scala" % "sbt-scalafix" % "0.14.9")
addSbtPlugin("org.wartremover" % "sbt-wartremover" % "3.6.3")
addSbtPlugin("org.scoverage" % "sbt-scoverage" % "2.4.4")
addSbtPlugin("net.nmoncho" % "sbt-dependency-check" % "2.0.0")
addSbtPlugin("io.stryker-mutator" % "sbt-stryker4s" % "1.1.1")
```

Turn on the compiler warnings, WartRemover, the coverage minimum, the
dependency audit and the mutation score minimum in
[`build.sbt`](build.sbt):

```scala
// Template: merge these tool settings into the project's build.sbt.

ThisBuild / scalaVersion := "3.3.9"

// scalafix's semantic rules (OrganizeImports, RemoveUnused) need SemanticDB.
ThisBuild / semanticdbEnabled := true

// Every compiler warning, including unused code, fails the build.
scalacOptions ++= Seq(
  "-deprecation",
  "-feature",
  "-Werror",
  "-Wunused:all",
  "-Wvalue-discard",
)

// Reject the unsafe constructs the idioms forbid. Tests may call Option.get.
wartremoverErrors ++= Seq(
  Wart.AsInstanceOf,
  Wart.Null,
  Wart.OptionPartial,
  Wart.Return,
  Wart.Var,
)
Test / compile / wartremoverErrors -= Wart.OptionPartial

// Fail the build when statement or branch coverage falls below 80%.
coverageMinimumStmtTotal := 80
coverageMinimumBranchTotal := 80
coverageFailOnMinimum := true

// Fail the build on any vulnerability with a CVSS score of 7 or more. The
// dependencyCheck task reads the key dynamically, which sbt's unused-key check
// can't see, so exclude it from that check.
dependencyCheckFailBuildOnCVSS := 7
Global / excludeLintKeys += dependencyCheckFailBuildOnCVSS

// Fail the mutation run when the mutation score falls below 80%. Stryker4s
// requires the low threshold to be above the break threshold.
strykerThresholdsHigh := 90
strykerThresholdsLow := 85
strykerThresholdsBreak := 80
```

- WartRemover's `Null`, `OptionPartial`, `Return`, `Var` and `AsInstanceOf`
  warts are errors, to back up the
  [absence and errors](idioms.md#absence-and-errors) idioms. Tests may relax
  `OptionPartial`.
- Because the formatter owns layout, never hand-format code it will rewrite.
  Run it before every commit.

## Auditing

### Security analysis

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS licence. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source licence, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

### Dependency vulnerabilities

OSV-Scanner doesn't read sbt builds, and sbt has no standard lockfile, so it
can't check Scala dependencies directly. Use sbt-dependency-check instead,
which runs OWASP Dependency-Check against the resolved classpath and fails the
build on a known vulnerability. [`project/plugins.sbt`](project/plugins.sbt)
adds it:

```sh
sbt dependencyCheck
```

- [`build.sbt`](build.sbt) sets the failure threshold, so any vulnerability
  with a CVSS score of 7 or more fails the build.
- Dependency-Check needs an NVD API key to download its database.
- Pin every dependency to an exact version. A version range makes the
  resolved classpath, and so the audit, change between builds.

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
lizard -l scala -C 10 -L 60 -w src/
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format scala --min-tokens 50 --exit-code 1 src/
```

### Dead code

The compiler's `-Wunused:all` warns about unused imports, private members,
local values and parameters, and `-Werror` makes each one a build failure.
scalafix's `RemoveUnused` rule deletes them automatically.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

[`build.sbt`](build.sbt) sets an 80% minimum for both statements and
branches with scoverage, and fails the build below it:

```sh
sbt "clean; coverage; test; coverageReport"
```

### Mutation testing

Stryker4s makes small changes to the code, such as turning `>=` into `>`,
and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behaviour no test pins down. A full run is slow, so
`scripts/audit` mutates only the source files changed since the base
branch, and skips the run when there are none:

```sh
args=$(git diff --name-only --diff-filter=d origin/main... \
  -- 'src/main/scala/*.scala' | sed 's/^/--mutate /' | paste -sd' ' -)
[ -z "$args" ] || sbt "stryker $args"
```

- Pass each file with its own `--mutate`. Stryker4s reads a
  comma-separated list as one pattern, which matches nothing, and the run
  then passes with no mutants.
- [`project/plugins.sbt`](project/plugins.sbt) adds the plugin. This guide
  was checked with Stryker4s 1.1.1 on sbt 1.13.1 and Scala 3.3.9. It runs
  the tests through sbt, so any test framework sbt runs works.

[`build.sbt`](build.sbt) sets the thresholds. `strykerThresholdsBreak`
makes the run exit non-zero when the mutation score, the share of mutants
the tests kill, is under 80%. That's the same bar as coverage. Some
mutants can't be killed, because they don't change what the code does, so
100% is rarely reachable; 80% leaves room for them and still fails a
change whose tests check little. Stryker4s refuses to start unless the low
threshold is above the break threshold, so the template sets it to 85.

The report prints each survivor with its file, line and column, and the
change:

```text
[info] 0. [Survived] [EqualityOperator]
[info] src/main/scala/com/example/app/Pricing.scala:7:14
[info] -	>=
[info] +	>
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. `NoCoverage` means no test reaches the code
at all. If a mutant can't change behaviour, disable its mutator on that
definition with `@SuppressWarnings(Array("stryker4s.mutation.<Mutator>"))`
and a comment saying why, rather than writing a test that contorts the
code.

### Testing

[sbt](https://www.scala-sbt.org/) runs the
[MUnit](https://scalameta.org/munit/) suites in `src/test/scala`, a
`FooSuite` beside each `Foo.scala`. Checked with sbt 1.13.1 and 2.1.1, MUnit
1.3.6, and the script with Bash 5.3.9, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
sbt 'testOnly com.example.app.core.PriceSuite -- -v'  # one suite
sbt 'testOnly *PriceSuite -- -v --tests=heavy.parcel' # one test
sbt 'testOnly com.example.app.core.* -- -v'           # a package
sbt Test/compile                                      # build only
```

- sbt runs a suite, not a file: `Price.scala` stands for `PriceSuite`.
  `--tests` takes one regular expression for the whole name, so write a
  space as `.`, and the script runs one `testOnly` for each test name.
- `Test/compile` builds only what changed. `show Test/definedTestNames`
  lists suites, not tests: the script prints the `*Suite.scala` files.
- A suite that matches nothing prints `No tests to run` and exits 0 (1 on
  sbt 2), and a test name that matches nothing runs none and exits 0. The
  script checks each name against the sources first:
  ```bash
  known() {
    local pat=$1 title=${1#*:} file=src/test/scala/${1%%:*}
    file=${file//.//}
    [[ -d ${file%/\*} || -f ${file}.scala ]] || return 1
    [[ ${pat} != *:* ]] || grep -qF "test(\"${title}\")" "${file}.scala"
  }
  for name in "$@"; do
    pat=$(pattern "${name}")
    if ! known "${pat}"; then
      echo "unknown test: ${name}" >&2
      exit 2
    fi
  done
  ```
- `-v` prints a line for each test; failures print in full without it.
- sbt needs no flag offline once its cache is filled, and `testOnly` runs
  every time. Only sbt 2's `test` skips suites that haven't changed.

### Architecture

Check the dependency rules between the project's layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks. Where each
layer is its own sbt subproject, `dependsOn` already rejects a forbidden
dependency; ArchUnit checks the rest as a test, and also finds cycles. It
reads the compiled classes, so it works on Scala code too.

Add ArchUnit to the test dependencies in `build.sbt`. ArchUnit logs through
SLF4J, so add `slf4j-nop` too, unless the tests already have an SLF4J
provider:

```scala
// ArchUnit logs through SLF4J: slf4j-nop stops the "no providers" warning.
libraryDependencies ++= Seq(
  "com.tngtech.archunit" % "archunit" % "1.5.1" % Test,
  "org.slf4j" % "slf4j-nop" % "2.0.19" % Test,
)
```

Write the rules as a test. This one, in [MUnit](https://scalameta.org/munit/),
stops the core depending on the edges, which may depend on the core, and
forbids cycles between the top-level packages. It also gives each component
a front door. Each top-level package, such as `com.example.app.core`, is a
component, and the classes directly in it are its entry points. Its
subpackages, such as `core.pricing`, are private: the component's own
classes may use them, and other components may not. The tests use only the
entry points too, so the suite imports them separately. Keep each test in
its component's top-level package, beside the entry points it tests. Any
test framework works: a broken rule throws an `AssertionError`. The package
names are examples: replace them with the layers in the project's
`design.md`.

```scala
package com.example.app

import com.tngtech.archunit.core.domain.JavaClasses
import com.tngtech.archunit.core.importer.ClassFileImporter
import com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses
import com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices
import com.tngtech.archunit.library.modules.syntax.ModuleRuleDefinition.modules

/** The dependency rules between the layers in design.md. */
class ArchitectureSuite extends munit.FunSuite:
  // Check the main code only: skip the directory or jar that this suite, and
  // so every test class, was loaded from.
  private val testCode = getClass.getProtectionDomain.getCodeSource.getLocation.getPath
  private val classes: JavaClasses = ClassFileImporter()
    .withImportOption(location => !location.contains(testCode))
    .importPackages("com.example.app")
  private val tests: JavaClasses = ClassFileImporter()
    .withImportOption(location => location.contains(testCode))
    .importPackages("com.example.app")

  test("the core depends on no edge") {
    noClasses()
      .that()
      .resideInAPackage("com.example.app.core..")
      .should()
      .dependOnClassesThat()
      .resideInAnyPackage("com.example.app.adapters..", "com.example.app.cli..")
      .check(classes)
  }

  test("no two top-level packages depend on each other") {
    slices()
      .matching("com.example.app.(*)..")
      .should()
      .beFreeOfCycles()
      .check(classes)
  }

  test("other components use only the classes in a component's top-level package") {
    modules()
      .definedByPackages("com.example.app.(*)..")
      .should()
      .onlyDependOnEachOtherThroughClassesThat()
      .resideInAPackage("com.example.app.*")
      .check(classes)
  }

  test("the tests use only the classes in a component's top-level package") {
    noClasses()
      .should()
      .dependOnClassesThat()
      .resideInAPackage("com.example.app.*.*..")
      .check(tests)
  }
end ArchitectureSuite
```

ArchUnit marks `modules()` as experimental, so its syntax may change in a
later release.

ArchUnit's own `DoNotIncludeTests` option finds test classes by the output
paths of Maven, Gradle and IntelliJ IDEA. sbt uses different paths, and sbt 2
loads classes from its cache, so the suite skips its own location instead.

Scala's qualified access also keeps the private parts in: declare
`private[core] object Discounts` in `core.pricing`, and the compiler rejects
its use outside `core`, though with an unclear message: `Expected a term,
but found a type: Discounts`. The core's own tests still see it, so keep
the suite's rule for tests.

`scripts/check` runs it with the other tests. A broken rule fails the build
and lists each dependency that breaks it, with its file and line. sbt 2's
`test` reruns only the suites whose code, or code they call, has changed.
This suite reads the main code without calling it, so `test` skips it
after a change to the main code alone: run `testFull`. sbt 1 has no
`testFull`, and its `test` runs every suite.

```sh
sbt testFull
```

An edge that uses `core.pricing` fails with a line such as `Method
<com.example.app.adapters.OrderStore$.save(int)> calls method
<com.example.app.core.pricing.Discounts$.discount(int)> in
(OrderStore.scala:6)`. To allow one known breach, add a regular expression
matching that line to `src/test/resources/archunit_ignore_patterns.txt`,
under a `#` comment naming the violation and how to fix it.

## Sources

- [Stryker4s getting started](https://stryker-mutator.io/docs/stryker4s/getting-started/)
- [Stryker4s configuration](https://stryker-mutator.io/docs/stryker4s/configuration/)
- [Supported mutators](https://stryker-mutator.io/docs/mutation-testing-elements/supported-mutators/)
- [sbt: testing](https://www.scala-sbt.org/1.x/docs/Testing.html)
- [MUnit: filtering tests](https://scalameta.org/munit/docs/filtering.html)
