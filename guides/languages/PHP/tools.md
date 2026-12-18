# PHP Tools

The free/open source tools that lint, format and check PHP code, and how to run
them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [PHP-CS-Fixer](https://cs.symfony.com/) | MIT | Formatting | Formatting and style fixes |
| [PHPStan](https://phpstan.org/) | MIT | Linting | Static analysis and type checking |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [Psalm](https://psalm.dev/) | MIT | Auditing | Taint analysis of untrusted input |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [Composer](https://getcomposer.org/) (`composer audit`) | MIT | Auditing | Checking packages against the Packagist advisory database |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [dead-code-detector](https://github.com/shipmonk-rnd/dead-code-detector) | MIT | Code quality | Finding unused classes, methods and constants (PHPStan extension) |
| [PHPUnit](https://phpunit.de/) | BSD-3-Clause | Code quality, Testing | Running tests and reporting coverage |
| [PCOV](https://github.com/krakjoe/pcov) | PHP-3.01 | Code quality | Collecting coverage data for PHPUnit |
| [Infection](https://infection.github.io/) | BSD-3-Clause | Code quality | Mutation testing |
| [Deptrac](https://github.com/deptrac/deptrac) | MIT | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.php-cs-fixer.dist.php`](.php-cs-fixer.dist.php) | PHP-CS-Fixer |
| [`phpstan.neon`](phpstan.neon) | PHPStan and dead-code-detector |
| [`psalm.xml`](psalm.xml) | Psalm |
| [`phpunit.xml.dist`](phpunit.xml.dist) | PHPUnit |
| [`bin/check-coverage.php`](bin/check-coverage.php) | The coverage check in CI |
| [`infection.json5`](infection.json5) | Infection |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/php.yaml`](.opengrep/php.yaml) | Opengrep |

## Configuration

Code must pass both tools with **no errors**:

```sh
vendor/bin/php-cs-fixer fix --dry-run --diff   # check
vendor/bin/php-cs-fixer fix                    # apply fixes
vendor/bin/phpstan analyse
```

`.php-cs-fixer.dist.php` at the project root:

```php
<?php

declare(strict_types=1);

$finder = PhpCsFixer\Finder::create()
    ->in([__DIR__ . '/src', __DIR__ . '/tests']);

return (new PhpCsFixer\Config())
    ->setRiskyAllowed(true)
    ->setRules([
        '@PER-CS' => true,
        'declare_strict_types' => true,
    ])
    ->setFinder($finder);
```

`phpstan.neon` at the project root:

```neon
includes:
    - vendor/shipmonk/dead-code-detector/rules.neon

parameters:
    level: max
    paths:
        - src
        - tests
```

- `declare_strict_types` is marked "risky" because it changes how PHP
  converts arguments, which is why risky rules are allowed.
- PHPStan runs at its highest level, so every value needs a known type.

## Auditing

### Security analysis

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Psalm's taint analysis follows user input (`$_GET`, `$_POST`, request
bodies) through the code and reports any path that reaches a dangerous sink
unescaped: SQL, shell commands, HTML output, `unserialize()`. Use Psalm for
taint analysis only; PHPStan stays the type checker and dead-code finder.
Psalm 7 runs its type checks in the same pass, so `psalm.xml` sets the most
lenient error level (8) and turns off its unused-code checks, and the two
tools don't report the same problems.

```sh
vendor/bin/psalm --taint-analysis
```

`psalm.xml` at the project root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<psalm errorLevel="8" findUnusedCode="false">
  <projectFiles>
    <directory name="src"/>
  </projectFiles>
</psalm>
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `composer.lock` and checks every pinned
version against the OSV database.

```sh
osv-scanner scan source -r .
```

A library that doesn't commit `composer.lock` is scanned in CI after
`composer install`, which writes one.

`composer audit` checks the installed packages against the Packagist
security advisories, and needs no extra tool:

```sh
composer audit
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
lizard -l php -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format php --min-tokens 50 --exit-code 1 src
```

### Dead code

dead-code-detector is a PHPStan extension, so it runs as part of
`phpstan analyse` and reports unused classes, methods and constants. PHPStan
already analyses `tests` as well as `src`, so code used only by tests isn't
reported as dead. The `includes` entry in `phpstan.neon` (see
[Configuration](#configuration)) loads its rules.

### Coverage

Measure coverage on every test run, and fail the build when line coverage
falls below 80%. Raise the minimum as coverage grows; never lower it to make
a build pass.

PCOV collects line coverage for PHPUnit, and is faster than a debugger-based
driver. `phpunit.xml.dist` tells PHPUnit which code to measure:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<phpunit bootstrap="vendor/autoload.php" failOnWarning="true" failOnRisky="true">
  <testsuites>
    <testsuite name="default">
      <directory>tests</directory>
    </testsuite>
  </testsuites>
  <!-- Coverage is measured for this code only. -->
  <source>
    <include>
      <directory>src</directory>
    </include>
  </source>
</phpunit>
```

PHPUnit has no built-in minimum, so write a Clover report and check it:

```sh
php -d pcov.enabled=1 vendor/bin/phpunit --coverage-clover build/clover.xml
php bin/check-coverage.php build/clover.xml 80
```

`bin/check-coverage.php`:

```php
<?php

declare(strict_types=1);

[, $report, $minimum] = $argv;

$metrics = simplexml_load_file($report)->project->metrics;
$total = (int) $metrics['statements'];
$covered = (int) $metrics['coveredstatements'];
$percent = $total === 0 ? 100.0 : 100 * $covered / $total;

if ($percent < (float) $minimum) {
    fwrite(STDERR, sprintf(
        "Line coverage %.1f%% is below %s%%.\n",
        $percent,
        $minimum,
    ));
    exit(1);
}
```

### Mutation testing

Infection makes small changes to the code, such as turning `>=` into `>`,
and runs the tests against each one. A change the tests still pass, an
escaped mutant, is behavior no test pins down. A full run is slow, so
`scripts/audit` mutates only the lines added or changed since the base
branch:

```sh
vendor/bin/infection --git-diff-lines --git-diff-base=origin/main \
  --with-uncovered --show-mutations=max --no-progress
```

Install it as a development dependency, and allow its
`infection/extension-installer` Composer plugin when asked. This guide
was checked with Infection 0.35.9:

```sh
composer require --dev infection/infection:0.35.9
```

It uses PCOV to find the tests that reach each mutant, and runs only
those. It won't run without a config file, so copy
[`infection.json5`](infection.json5) into the project root:

```json5
{
    "$schema": "vendor/infection/infection/resources/schema.json",
    "source": {
        "directories": ["src"]
    },
    "minMsi": 80,
    "ignoreMsiWithNoMutations": true
}
```

- `minMsi` makes the run exit non-zero when the mutation score indicator,
  the share of mutants the tests kill, is under 80%. That's the same bar
  as coverage. Some mutants can't be killed, because they don't change
  what the code does, so 100% is rarely reachable; 80% leaves room for
  them and still fails a change whose tests check little.
- `--with-uncovered` also mutates lines no test runs, and counts them
  against the score. Without it, Infection skips them, so a change with
  no tests at all would pass.
- `ignoreMsiWithNoMutations` lets a change with nothing to mutate, such
  as one that only edits comments, pass. Without it, the score is 0% and
  the run fails.

The report lists each escaped mutant under a heading with its file, line
and mutator, such as `src/Price.php:12 [M] GreaterThanOrEqualTo`, then a
diff:

```text
@@ @@
     /** Applies a 10% discount to totals of 100 or more. */
     public static function discount(float $total): float
     {
-        if ($total >= 100) {
+        if ($total > 100) {
             return $total * 0.9;
         }
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. If a mutant can't change behavior, ignore
that mutator for the method in `infection.json5`, with the reason in a
comment, rather than writing a test that contorts the code.

### Testing

[PHPUnit](https://phpunit.de/) runs the `*Test.php` classes in `tests/`, a
`tests/PriceTest.php` for each `src/Price.php`. Checked with PHPUnit 13.4.8,
PHP 8.5.13, Bash 5.2.37, shfmt 3.14.1 and ShellCheck 0.11.0.

```sh
phpunit() {
  vendor/bin/phpunit --do-not-record-test-run-history --testdox "$@"
}
phpunit tests/PriceTest.php                      # one file
phpunit --filter '/PriceTest::testHeavyParcel$/' # one test
phpunit tests/Billing                            # a folder
phpunit --list-tests                             # list the tests
```

- `src/Price.php` stands for its mirror `tests/PriceTest.php`. Nothing is
  built. `--filter` is a regex on `Class::method`: end it with `$`, or
  `testHeavy` also runs `testHeavyParcel`.
- `--do-not-record-test-run-history` stops `.phpunit.result.cache`.
  `--testdox` prints a line per test, and each failure in full. No network.
- A name matching no test (`No tests executed!`) exits 1, like a failing test;
  a missing file or an erroring test exits 2. The script takes an argument
  that isn't a file as a name, exits 2 for one that lists no test, then runs
  each apart and turns a failure into 1. An error that names code that
  doesn't exist yet, `Class "…" not found` or `Call to undefined method`,
  is a missing stub: the test hasn't run, so it isn't red, and the script
  exits 3 for it, saying so. This exit 3 handling hasn't been run with
  PHPUnit:
  ```bash
  for arg in "$@"; do
    [[ ${arg} == src/* ]] && arg=tests/${arg#src/} && arg=${arg%.php}Test.php
    [[ -e ${arg} ]] && runs+=("${arg}") && continue
    runs+=("--filter=/${arg}\$/")
    if ! grep -q '^ - ' < <("${phpunit[@]}" --list-tests "${runs[-1]}"); then
      echo "unknown test: ${arg}" >&2 && status=2
    fi
  done
  ((status == 0)) || exit 2
  log=$(mktemp)
  missing='Error: (Class|Interface|Trait|Enum) "[^"]+" not found'
  missing+='|Call to undefined (method|function)'
  for run in "${runs[@]}"; do
    rc=0
    "${phpunit[@]}" "${run}" 2>&1 | tee -- "${log}" || rc=$?
    if ((rc == 2)) && grep -qE -- "${missing}" "${log}"; then
      echo "test-one: ${run} calls code that doesn't exist yet, so this" \
        "isn't red: add its stub" >&2
      exit 3
    fi
    ((rc == 0)) || exit 1
  done
  ```

### Architecture

Deptrac sorts the project's classes into layers and checks every dependency
between them against a ruleset, so the core can't come to depend on its
edges. It's how PHP projects
[enforce their layers](../../../architecture/README.md#enforce-it).

Install it with `composer require --dev deptrac/deptrac`. It exits non-zero
when any dependency breaks the ruleset:

```sh
vendor/bin/deptrac analyse --no-progress
```

It reads `deptrac.yaml` from the repository root. The rules depend on each
project's layers, so there's no template for them here. The layer names and
directories are examples: replace them with the layers in the project's
`design.md`.

```yaml
---
deptrac:
  paths:
    - src
    - tests
  layers:
    - name: Core
      collectors:
        - type: directory
          value: src/Core/[^/]+$
        - type: directory
          value: src/Core/.+/
          private: true
    - name: Adapters
      collectors:
        - type: directory
          value: src/Adapters/[^/]+$
        - type: directory
          value: src/Adapters/.+/
          private: true
    - name: Cli
      collectors:
        - type: directory
          value: src/Cli/[^/]+$
        - type: directory
          value: src/Cli/.+/
          private: true
    - name: Tests
      collectors:
        - type: directory
          value: tests/.*
  ruleset:
    Core: ~
    Adapters:
      - Core
    Cli:
      - Core
      - Adapters
    Tests:
      - Core
      - Adapters
      - Cli
```

Each layer in `ruleset` lists the layers it may depend on, and `~` means
none: the core depends on nothing, the edges may depend on the core, and
the tests may depend on every layer. Deptrac has no cycle check of its own,
but a ruleset that only allows dependencies in one direction keeps the
layers from forming a cycle. Cycles between classes in the same layer
aren't checked.

A layer's entry points are the classes directly in its directory, such as
`src/Core/Checkout.php`; `[^/]+$` matches only those files. The second
collector, marked `private: true`, adds the classes in its subdirectories,
such as `src/Core/Internal/Total.php`, to the layer, but only the layer's
own classes may use them. Give each component's layer the same pair. The
`Tests` layer brings the tests in `tests/` into the check, so they too can
use only the entry points. A class that uses another layer's private class
breaks `DependsOnPrivateLayer`:

```text
DependsOnPrivateLayer   MyApp\Adapters\Store must not depend on MyApp\Core\Internal\Total
```

Deptrac caches its results in `.deptrac.cache`; add it to `.gitignore`.

## Sources

- [PHPUnit: the command-line test runner](https://docs.phpunit.de/en/13.0/textui.html)
- [Infection documentation](https://infection.github.io/guide/)
