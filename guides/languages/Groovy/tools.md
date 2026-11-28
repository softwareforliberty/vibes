# Groovy Tools

The free/open source tools that lint, format and check Groovy code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [CodeNarc](https://codenarc.github.io/CodeNarc/) | Apache-2.0 | Linting, Auditing, Code quality | Static analysis: style, naming, formatting, security, size and unused code |
| [npm-groovy-lint](https://nvuillam.github.io/npm-groovy-lint/) | MIT | Formatting, Linting | Runs CodeNarc from the command line, and formats and auto-fixes code |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [OWASP Dependency-Check](https://owasp.org/www-project-dependency-check/) | Apache-2.0 | Auditing | Checking the resolved build classpath against known vulnerabilities |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [JaCoCo](https://www.jacoco.org/jacoco/) | EPL-2.0 | Code quality | Measuring test coverage, and failing the build below a minimum |
| [PIT](https://pitest.org/) | Apache-2.0 | Code quality | Mutation testing |
| [Gradle](https://docs.gradle.org/current/userguide/java_testing.html) | Apache-2.0 | Code quality, Testing | Running the tests, or only the ones named |
| [ArchUnit](https://www.archunit.org/) | Apache-2.0 | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`codenarc.xml`](codenarc.xml) | CodeNarc, through Gradle's `codenarc` plugin |
| [`.groovylintrc.json`](.groovylintrc.json) | npm-groovy-lint |
| [`build.gradle.kts`](build.gradle.kts) | Gradle: CodeNarc, dependency locking, OWASP Dependency-Check, JaCoCo and PIT |
| [`.jscpd.json`](.jscpd.json) | jscpd |

`build.gradle.kts` is a template: merge its settings into the project's own
build script. `.groovylintrc.json` builds on npm-groovy-lint's recommended
rules and sets the same indentation, line length, complexity and method size
limits as `codenarc.xml`. It also requires a space after the colon in map
literals, which `npm-groovy-lint --format` would otherwise report.

## Recommended setup

Format, then check. Code must have no findings.

```sh
# Format and auto-fix every Groovy file, then report what's left
npm-groovy-lint --format
npm-groovy-lint
```

- In a Gradle build, also run CodeNarc through Gradle's built-in `codenarc`
  plugin, so the build fails on any finding.
- Set CodeNarc's formatting rules to match this guide: `Indentation` with 4
  spaces per level, and `LineLength` at 120.
- Because the formatter owns layout, never hand-format code it will rewrite.
  Run it before every commit.

The project's rule set, [`codenarc.xml`](codenarc.xml), adds CodeNarc's
security, size and unused-code rule sets to the formatting, import and brace
rules, so the checks in [Auditing](#auditing) and
[Code quality](#code-quality) run with the rest of the build:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<ruleset xmlns="http://codenarc.org/ruleset/1.0">
  <description>Project CodeNarc rules, matching the Groovy coding style.</description>
  <ruleset-ref path="rulesets/basic.xml"/>
  <ruleset-ref path="rulesets/braces.xml"/>
  <ruleset-ref path="rulesets/formatting.xml">
    <rule-config name="Indentation">
      <property name="spacesPerIndentLevel" value="4"/>
    </rule-config>
    <rule-config name="LineLength">
      <property name="length" value="120"/>
    </rule-config>
    <include name="ConsecutiveBlankLines"/>
    <include name="FileEndsWithoutNewline"/>
    <include name="Indentation"/>
    <include name="LineLength"/>
    <include name="TrailingWhitespace"/>
  </ruleset-ref>
  <ruleset-ref path="rulesets/imports.xml"/>
  <ruleset-ref path="rulesets/security.xml"/>
  <ruleset-ref path="rulesets/size.xml">
    <rule-config name="CyclomaticComplexity">
      <property name="maxMethodComplexity" value="10"/>
    </rule-config>
    <rule-config name="MethodSize">
      <property name="maxLines" value="60"/>
    </rule-config>
    <!-- CrapMetric reads a Cobertura report; this build uses JaCoCo. -->
    <exclude name="CrapMetric"/>
  </ruleset-ref>
  <ruleset-ref path="rulesets/unused.xml"/>
</ruleset>
```

## Auditing

### Security analysis

No maintained FOSS pattern or taint analyser supports Groovy source, and
Opengrep doesn't parse it. Run CodeNarc's `security` rule set instead, which
catches the unsafe patterns it knows about, and review any code that builds
shell commands, SQL or file paths from input by hand.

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
- Scripts that fetch dependencies with Grape (`@Grab`) have no lockfile, so
  no scanner can see them. Declare dependencies in the build instead.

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

lizard doesn't support Groovy, so CodeNarc's `size` rule set checks
complexity instead. Fail the build on any method with a cyclomatic complexity
over 10 or more than 60 lines, using the `CyclomaticComplexity` and
`MethodSize` settings above. A method past either limit is hard to test and
should be split. `CyclomaticComplexity` needs the GMetrics library on
CodeNarc's classpath.

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format groovy --min-tokens 50 --exit-code 1 src/
```

### Dead code

CodeNarc's `unused` rule set reports unused private methods, fields,
variables and parameters.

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

A Groovy file can hold several classes, so the command reads each changed
file's `package` line and mutates that package, which takes in its other
files and subpackages too:

```sh
packages=$(git diff --name-only --diff-filter=d origin/main... \
  -- 'src/main/groovy/*.groovy' |
  xargs -r sed -n 's/^package \(.*\)/\1.*/p' | sort -u | paste -sd, -)
[ -z "$packages" ] || ./gradlew pitest -PpitestTargets="$packages"
```

The settings are in the `pitest` block of
[`build.gradle.kts`](build.gradle.kts). This guide was checked with PIT
1.30.2 and its Gradle plugin 1.19.0. Spock runs on the JUnit Platform, so
PIT runs the specifications through its JUnit 5 plugin, which the template
adds.

By default PIT drops every mutant in a Groovy class, through its `FGROOVY`
filter, because dynamic Groovy compiles to call sites whose mutants don't
match the source. The template turns the filter off. In a `@CompileStatic`
class, which [idioms.md](idioms.md) asks for, the mutants match the
source. In dynamic code, operators such as `-` become method calls that
PIT can't mutate, so the score covers less of the code.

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
Pricing.groovy,com.example.app.Pricing,org.pitest.mutationtest.engine.gregor.mutators.ConditionalsBoundaryMutator,discounted,11,SURVIVED,none
```

Read it as a missing test: here, `ConditionalsBoundaryMutator` turned the
`>=` on line 11 into `>`, and no test passes exactly 100, so the boundary
isn't pinned down. Write the test that fails on the mutant, not one that
just runs the line. `NO_COVERAGE` means no test reaches the line at all.
`build/reports/pitest/index.html` shows each mutant on its source line.

PIT can't suppress a single mutant, but it skips any class or method
annotated with an annotation named `DoNotMutate`. If a method's mutants
can't change behaviour, declare that annotation in the project, with
`CLASS` retention, and put it on the method with a comment saying why,
rather than writing a test that contorts the code.

### Testing

[Gradle](https://gradle.org/) runs the [Spock](https://spockframework.org/)
specifications in `src/test/groovy`, a `FooSpec` beside each `Foo.groovy`.
Checked with Gradle 9.9.1, Bash 5.3.9, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
./gradlew test --offline --rerun --tests PriceSpec                # one class
./gradlew test --offline --rerun --tests 'PriceSpec.heavy parcel' # one test
./gradlew test --offline --rerun --tests 'com.example.app.core*'  # a package
./gradlew testClasses --offline                                   # build only
```

- Gradle runs a class, not a file: use the full name if two packages share
  one. `Price.groovy` stands for `PriceSpec`. Gradle can't list tests: the
  script prints the `*Spec.groovy` files instead.
- `testClasses` builds only what changed, as `test` does first. A name that
  matches no test fails with exit 1, like a failing test, and is ignored
  beside one that does. The script checks each against the sources first:
  ```bash
  known() {
    local pat=$1 file=src/test/groovy/${1//.//} method=${1##*.}
    [[ -d ${file%/\*} || -f ${file}.groovy ]] && return 0
    [[ -f ${file%/*}.groovy ]] || return 1
    grep -qF -e "def '${method}'(" -e "def \"${method}\"(" "${file%/*}.groovy"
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
- Gradle prints a line per test and each failure in full, through the
  `testLogging` in [Architecture](#architecture)'s `tasks.test`.
- `--rerun` stops Gradle replaying an up-to-date `test`, `--offline` any
  download. The gate's `./gradlew check` reruns `test` over JaCoCo's data.

### Architecture

Check the dependency rules between the project's layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks. Where each
layer is its own Gradle subproject, the build already rejects a forbidden
dependency; ArchUnit checks the rest as a test, and also finds cycles.

ArchUnit reads the compiled classes. Dynamic Groovy resolves method calls at
run time, so ArchUnit sees the classes the code names, such as parameter
types and `new`, but not each call. The explicit types
[coding-style.md](coding-style.md#types-and-def) asks for keep those
dependencies visible.

Add ArchUnit beside Spock in the test dependencies, and make Gradle print the
whole failure. Put the `import` at the top of `build.gradle.kts`. The rules
run inside a Spock specification, so the plain `archunit` library is enough.

```kotlin
import org.gradle.api.tasks.testing.logging.TestExceptionFormat

dependencies {
    testImplementation("org.spockframework:spock-core:2.5-groovy-4.0")
    testImplementation("com.tngtech.archunit:archunit:1.5.1")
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

Write the rules as a specification. This one stops the core depending on the
edges, which may depend on the core, and forbids cycles between the
top-level packages. It also gives each component a front door. Each
top-level package, such as `com.example.app.core`, is a component, and the
classes directly in it are its entry points. Its subpackages, such as
`core.pricing`, are private: the component's own classes may use them, and
other components may not. The tests use only the entry points too, so the
specification imports them separately. Keep each test in its component's
top-level package, beside the entry points it tests. The package names are
examples: replace them with the layers in the project's `design.md`.

```groovy
package com.example.app

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices
import static com.tngtech.archunit.library.modules.syntax.ModuleRuleDefinition.modules

import com.tngtech.archunit.core.domain.JavaClasses
import com.tngtech.archunit.core.importer.ClassFileImporter
import com.tngtech.archunit.core.importer.ImportOption
import spock.lang.Shared
import spock.lang.Specification

/** The dependency rules between the layers in design.md. */
class ArchitectureSpec extends Specification {

    @Shared
    JavaClasses classes = new ClassFileImporter()
        .withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
        .importPackages('com.example.app')

    @Shared
    JavaClasses tests = new ClassFileImporter()
        .withImportOption(ImportOption.Predefined.ONLY_INCLUDE_TESTS)
        .importPackages('com.example.app')

    def 'the core depends on no edge'() {
        when:
        noClasses()
            .that().resideInAPackage('com.example.app.core..')
            .should().dependOnClassesThat()
            .resideInAnyPackage('com.example.app.adapters..', 'com.example.app.cli..')
            .check(classes)

        then:
        noExceptionThrown()
    }

    def 'no two top-level packages depend on each other'() {
        when:
        slices().matching('com.example.app.(*)..').should().beFreeOfCycles().check(classes)

        then:
        noExceptionThrown()
    }

    def 'other components use only the classes in a component\'s top-level package'() {
        when:
        modules().definedByPackages('com.example.app.(*)..')
            .should().onlyDependOnEachOtherThroughClassesThat()
            .resideInAPackage('com.example.app.*')
            .check(classes)

        then:
        noExceptionThrown()
    }

    def 'the tests use only the classes in a component\'s top-level package'() {
        when:
        noClasses().should().dependOnClassesThat()
            .resideInAPackage('com.example.app.*.*..')
            .check(tests)

        then:
        noExceptionThrown()
    }

}
```

ArchUnit marks `modules()` as experimental, so its syntax may change in a
later release.

`scripts/check` runs it with the other tests. A broken rule fails the build
and lists each dependency that breaks it, with its file and line:

```sh
./gradlew test
```

An edge that uses `core.pricing` fails the third feature with a line such as
`Method <com.example.app.adapters.OrderStore.save(int)> references class
object <com.example.app.core.pricing.Discounts> in (OrderStore.groovy:7)`.
To allow one known breach, add a regular expression matching that line to
`src/test/resources/archunit_ignore_patterns.txt`, under a `#` comment
naming the violation and how to fix it.

## Sources

- [PIT quick start](https://pitest.org/quickstart/) and
  [mutators](https://pitest.org/quickstart/mutators/)
- [PIT FAQ](https://pitest.org/faq/)
- [gradle-pitest-plugin](https://gradle-pitest-plugin.solidsoft.info/)
- [Gradle: test filtering](https://docs.gradle.org/current/userguide/java_testing.html#test_filtering)
