# Java Tools

The free/open source tools that lint, format and check Java code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [javac](https://openjdk.org/) (OpenJDK) | GPLv2 with Classpath Exception | Linting | Compiling, and linting through its warning flags |
| [google-java-format](https://github.com/google/google-java-format) | Apache-2.0 | Formatting | Formatting: applies the whole [Layout](coding-style.md#layout) section automatically |
| [Checkstyle](https://checkstyle.org/) | LGPL-2.1+ | Linting | Checking naming, Javadoc and the style rules the formatter can't fix |
| [Error Prone](https://errorprone.info/) | Apache-2.0 | Linting, Code quality | Compile-time bug detection, including unused code |
| [PMD](https://pmd.github.io/) | BSD-style | Linting, Code quality | Static analysis for unused code, error-prone patterns and complexity |
| [SpotBugs](https://spotbugs.github.io/) | LGPL-2.1+ | Auditing | Bytecode analysis for bugs, and the host for Find Security Bugs |
| [Find Security Bugs](https://find-sec-bugs.github.io/) | LGPL-3.0 | Auditing | SpotBugs plugin that finds injection, crypto and other security bugs |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/) | Apache-2.0 | Auditing | Checking the resolved build classpath against known vulnerabilities |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [JaCoCo](https://www.jacoco.org/jacoco/) | EPL-2.0 | Code quality | Measuring test coverage, and failing the build below a minimum |
| [PIT](https://pitest.org/) | Apache-2.0 | Code quality | Mutation testing |
| [Gradle](https://docs.gradle.org/current/userguide/java_testing.html) | Apache-2.0 | Code quality, Testing | Running the tests, or only the ones named |
| [Maven Surefire](https://maven.apache.org/surefire/maven-surefire-plugin/) | Apache-2.0 | Code quality, Testing | Running the tests under Maven, or only the ones named |
| [ArchUnit](https://www.archunit.org/) | Apache-2.0 | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`build.gradle.kts`](build.gradle.kts) | Gradle: javac warnings, Error Prone, PMD, SpotBugs, Find Security Bugs, dependency locking, OWASP Dependency-Check, JaCoCo and PIT |
| [`pmd-ruleset.xml`](pmd-ruleset.xml) | PMD |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/java.yaml`](.opengrep/java.yaml) | Opengrep |

`build.gradle.kts` is a template: merge its settings into the project's own
build script. Checkstyle uses the `google_checks.xml` configuration bundled
in its jar, which matches this guide, so there's no Checkstyle file to copy.

## Recommended setup

Format, then check. Code must build with **no warnings** and no findings.

```sh
# Format every Java file in place
java -jar google-java-format-<version>-all-deps.jar --replace $(git ls-files '*.java')

# Style checks, using the Google configuration that ships with Checkstyle.
# It reports warnings by default; the property makes each one an error.
java -Dorg.checkstyle.google.severity=error \
  -jar checkstyle-<version>-all.jar -c /google_checks.xml src/

# Static analysis with the project rule set, which builds on PMD's quickstart rules
pmd check --no-progress --no-cache -d src -R pmd-ruleset.xml -f text
```

- Compile with `-Xlint:all -Werror`, so every compiler warning fails the
  build.
- Run Error Prone as a compiler plugin (`-Xplugin:ErrorProne`). Its install
  guide lists the extra flags each build tool needs.
- Because the formatter owns layout, never hand-format code it will rewrite.
  Run it before every commit.

## Auditing

### Security analysis

Run SpotBugs with the Find Security Bugs plugin on every build. It analyses
the compiled bytecode, so it also sees code that generated sources and
annotation processors produce. Apply it through the SpotBugs Gradle or Maven
plugin, add Find Security Bugs as a SpotBugs plugin dependency, and fail the
build on any finding.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS licence. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source licence, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads Gradle's `gradle.lockfile` and Maven's
`pom.xml`, and checks every pinned version against the OSV database.

```sh
osv-scanner scan source -r .
```

- In Gradle, turn on dependency locking so there's a lockfile to commit:
  `dependencyLocking { lockAllConfigurations() }` in the build script, then
  `./gradlew dependencies --write-locks` whenever a dependency changes.
- Maven has no lockfile. OSV-Scanner resolves `pom.xml`'s transitive
  dependencies through deps.dev, which needs network access.
- OWASP Dependency-Check's Gradle and Maven plugins check the resolved
  classpath during the build. Use it when the build itself must fail on a
  vulnerable dependency. The template fails the build on any vulnerability
  with a CVSS score of 7 or more. It needs an NVD API key to download its
  database.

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
lizard -l java -C 10 -L 60 -w src/
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format java --min-tokens 50 --exit-code 1 src/
```

### Dead code

Error Prone's `UnusedVariable` and `UnusedMethod` checks report unused locals,
parameters, fields and private methods as compiler warnings, so
`-Xlint:all -Werror` turns them into build failures. PMD's quickstart rule set
also reports unused private fields, methods and local variables.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

In Gradle, the `jacoco` plugin's `jacocoTestCoverageVerification` task
enforces the minimum; the template sets 80% for both lines and branches and
runs it as part of `check`. In Maven, run the `jacoco-maven-plugin` `check`
goal with the same limits.

### Mutation testing

PIT makes small changes to the compiled code, such as turning `>=` into
`>`, and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behaviour no test pins down. A full run is slow, so
`scripts/audit` mutates only the code changed since the base branch, and
skips the run when there is none.

The command turns each changed file into a class pattern, such as
`com.example.app.Pricing*`. The `*` takes in nested classes too, and any
other class whose name starts the same:

```sh
classes=$(git diff --name-only --diff-filter=d origin/main... \
  -- 'src/main/java/*.java' |
  sed -e 's|^src/main/java/||' -e 's|\.java$|*|' -e 's|/|.|g' |
  paste -sd, -)
[ -z "$classes" ] || ./gradlew pitest -PpitestTargets="$classes"
```

The settings are in the `pitest` block of
[`build.gradle.kts`](build.gradle.kts). This guide was checked with PIT
1.30.2 and its Gradle plugin 1.19.0. PIT runs JUnit 5 and 6 tests through
its JUnit 5 plugin, which the template adds.

`mutationThreshold` makes the run fail when the mutation score, the share
of mutants the tests kill, is under 80%. That's the same bar as coverage.
Some mutants can't be killed, because they don't change what the code
does, so 100% is rarely reachable; 80% leaves room for them and still
fails a change whose tests check little. `failWhenNoMutations` is off, so
a change with nothing to mutate, such as a new interface, passes. Run
without `pitestTargets`, PIT mutates every class in the project's `group`.

The CSV report lists every mutant with its class, mutator, method, line
and status. Find the survivors with `grep`:

```text
$ grep SURVIVED build/reports/pitest/mutations.csv
Pricing.java,com.example.app.Pricing,org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator,discounted,9,SURVIVED,none
```

Read it as a missing test: here, `ConditionalsBoundaryMutator` turned the
`>=` on line 9 into `>`, and no test passes exactly 100, so the boundary
isn't pinned down. Write the test that fails on the mutant, not one that
just runs the line. `NO_COVERAGE` means no test reaches the line at all.
`build/reports/pitest/index.html` shows each mutant on its source line.

PIT can't suppress a single mutant, but it skips any class or method
annotated with an annotation named `DoNotMutate`. If a method's mutants
can't change behaviour, declare that annotation in the project, with
`CLASS` retention, and put it on the method with a comment saying why,
rather than writing a test that contorts the code.

### Testing

[Gradle](https://docs.gradle.org/current/userguide/java_testing.html) and
[Maven Surefire](https://maven.apache.org/surefire/maven-surefire-plugin/)
run the JUnit tests in `src/test/java`, a `FooTest` class beside each `Foo`.
Checked with Gradle 9.9.1, Maven 3.10.0, Surefire 3.6.1, JUnit 6.1.3 and
JDK 21, and the script with Bash 5.3.9, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
./gradlew test --offline --rerun --tests PriceTest               # one class
./gradlew test --offline --rerun --tests PriceTest.heavyParcel   # one test
./gradlew test --offline --rerun --tests 'com.example.app.core*' # a package
./gradlew testClasses --offline                                  # build only
```

```sh
mvn -o test -Djacoco.skip=true -Dtest=PriceTest                 # one class
mvn -o test -Djacoco.skip=true -Dtest='PriceTest#heavyParcel'   # one test
mvn -o test -Djacoco.skip=true -Dtest='com.example.app.core.**' # a package
mvn -o test-compile                                             # build only
```

- Neither tool runs a file: a class is the nearest, so give the full name
  when two packages hold a `PriceTest`. A source file stands for its test
  class by name: `Price.java` is `PriceTest` in the same package.
- `testClasses` and `test-compile` build only what changed, which `test`
  does first too. Neither tool can list tests. With no argument the script
  prints the `*Test.java` files, which it also takes as names.
- A name that matches no test fails like a failing test, with exit 1:
  Gradle prints `No tests found for given includes`, Maven `No tests
  matching pattern`. But a name next to one that matches is ignored, and
  Maven's `Class#nope` runs no test and exits 0. The script checks each
  name against the sources first, and exits 2 for any it can't place:
  ```bash
  known() {
    local pat=$1 file=src/test/java/${1//.//} method=${1##*.}
    [[ -d ${file%/\*} || -f ${file}.java ]] && return 0
    [[ -f ${file%/*}.java ]] || return 1
    grep -q "void ${method}(" "${file%/*}.java"
  }
  for name in "$@"; do
    pat=$(pattern "${name}")
    if ! known "${pat}"; then
      echo "unknown test: ${name}" >&2
      exit 2
    fi
    filters+=(--tests "${pat}")
  done
  ```
  The Maven script differs only in giving `-Dtest` the names as
  `Class#method` and `package.**`.
- Gradle prints a line per test and each failure in full, through the
  `testLogging` in the `tasks.test` block of [Architecture](#architecture).
  Surefire prints a line per class and each failure in full.
- `--rerun` stops Gradle replaying an up-to-date `test`; `--offline` and
  `-o` stop any download. JaCoCo's agent rewrites its `.exec` file, but the
  gate's `./gradlew check` runs `test` again, and `-Djacoco.skip=true`
  stops Maven's agent writing it.

### Architecture

Check the dependency rules between the project's layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks. Where each
layer is its own Gradle subproject, the build already rejects a forbidden
dependency; ArchUnit checks the rest as a test, and also finds cycles.

Add ArchUnit's JUnit 6 support to the test dependencies, and make Gradle
print the whole failure. Put the `import` at the top of `build.gradle.kts`.
With JUnit 5, use `archunit-junit5` instead.

```kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit6:1.5.1")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    // Print each broken rule's violations in the build log.
    testLogging.exceptionFormat = TestExceptionFormat.FULL
    // Print a line for each test that passes or fails.
    testLogging.events("passed", "failed")
}
```

Write the rules as a test. This one stops the core depending on the edges,
which may depend on the core, and forbids cycles between the top-level
packages. It also gives each component a front door. Each top-level
package, such as `com.example.app.core`, is a component, and the classes
directly in it are its entry points. Its subpackages, such as
`core.pricing`, are private: the component's own classes may use them, and
other components may not. The package names are examples: replace them with
the layers in the project's `design.md`.

```java
package com.example.app;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;
import static com.tngtech.archunit.library.modules.syntax.ModuleRuleDefinition.modules;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

/** The dependency rules between the layers in design.md. */
@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.DoNotIncludeTests.class)
class ArchitectureTest {
  /** The core depends on no edge; the edges may depend on the core. */
  @ArchTest
  static final ArchRule CORE_DOES_NOT_DEPEND_ON_EDGES =
      noClasses()
          .that()
          .resideInAPackage("com.example.app.core..")
          .should()
          .dependOnClassesThat()
          .resideInAnyPackage("com.example.app.adapters..", "com.example.app.cli..");

  /** No two top-level packages depend on each other. */
  @ArchTest
  static final ArchRule NO_CYCLES =
      slices().matching("com.example.app.(*)..").should().beFreeOfCycles();

  /** Other components use only the classes in a component's top-level package. */
  @ArchTest
  static final ArchRule ONLY_ENTRY_POINTS =
      modules()
          .definedByPackages("com.example.app.(*)..")
          .should()
          .onlyDependOnEachOtherThroughClassesThat()
          .resideInAPackage("com.example.app.*");
}
```

ArchUnit marks `modules()` as experimental, so its syntax may change in a
later release.

That test skips the test classes, so a core test could still use
`core.pricing`. Check the tests in a second class that imports only them.
Keep each test in its component's top-level package, beside the entry
points it tests.

```java
package com.example.app;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

/** The tests use each component only through its entry points. */
@AnalyzeClasses(packages = "com.example.app", importOptions = ImportOption.OnlyIncludeTests.class)
class TestsUseEntryPointsTest {
  /** No test uses a class in a component's subpackage. */
  @ArchTest
  static final ArchRule TESTS_USE_ONLY_ENTRY_POINTS =
      noClasses().should().dependOnClassesThat().resideInAPackage("com.example.app.*.*..");
}
```

Where each component is its own subproject with a `module-info.java`,
exporting only the entry package (`exports com.example.app.core;`) makes
the compiler reject the rest too: `package com.example.app.core.pricing is
not visible`. The component's own tests still see every package, so keep
the test rule.

`scripts/check` runs them with the other tests. A broken rule fails the
build and lists each dependency that breaks it, with its file and line:

```sh
./gradlew test
```

An edge that uses `core.pricing` fails `ONLY_ENTRY_POINTS` with a line such
as `Method <com.example.app.adapters.OrderStore.save(int)> calls method
<com.example.app.core.pricing.Discounts.discount(int)> in
(OrderStore.java:7)`. To allow one known breach, add a regular expression
matching that line to `src/test/resources/archunit_ignore_patterns.txt`,
under a `#` comment naming the violation and how to fix it.

## Sources

- [PIT quick start](https://pitest.org/quickstart/) and
  [mutators](https://pitest.org/quickstart/mutators/)
- [PIT FAQ](https://pitest.org/faq/)
- [gradle-pitest-plugin](https://gradle-pitest-plugin.solidsoft.info/)
- [Gradle: test filtering](https://docs.gradle.org/current/userguide/java_testing.html#test_filtering)
- [Surefire: running a single test](https://maven.apache.org/surefire/maven-surefire-plugin/examples/single-test.html)
