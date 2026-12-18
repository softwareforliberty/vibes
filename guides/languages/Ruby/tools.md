# Ruby Tools

The free/open source tools that lint, format and check Ruby code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [RuboCop](https://rubocop.org/) | MIT | Formatting, Linting, Code quality | Linting, formatting and complexity limits |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [bundler-audit](https://github.com/rubysec/bundler-audit) | GPL-3.0-or-later | Auditing | Checking gems against the Ruby Advisory Database |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [Reek](https://github.com/troessner/reek) | MIT | Code quality | Finding code smells |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [Flay](https://github.com/seattlerb/flay) | MIT | Code quality | Finding structurally similar code |
| [debride](https://github.com/seattlerb/debride) | MIT | Code quality | Finding unused methods |
| [RSpec](https://rspec.info/) | MIT | Code quality, Testing | Running the specs, or only the ones named |
| [SimpleCov](https://github.com/simplecov-ruby/simplecov) | MIT | Code quality | Measuring test coverage |
| [Evilution](https://github.com/marinazzio/evilution) | MIT | Code quality | Mutation testing |
| [Packwerk](https://github.com/Shopify/packwerk) | MIT | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.rubocop.yml`](.rubocop.yml) | RuboCop |
| [`.reek.yml`](.reek.yml) | Reek |
| [`.simplecov`](.simplecov) | SimpleCov |
| [`debride_whitelist.txt`](debride_whitelist.txt) | debride |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/ruby.yaml`](.opengrep/ruby.yaml) | Opengrep |

## Configuration

Code must pass RuboCop with **no offenses**:

```sh
rubocop        # check
rubocop -a     # apply safe automatic fixes
```

Put the settings in `.rubocop.yml` at the project root:

```yaml
---
AllCops:
  TargetRubyVersion: 3.2
  NewCops: enable

Layout/LineLength:
  Max: 80

# Indent a chain broken after its receiver by one level, as
# coding-style.md shows, rather than aligning it with the receiver.
Layout/MultilineMethodCallIndentation:
  EnforcedStyle: indented

Style/AndOr:
  EnforcedStyle: always
```

- New cops are enabled as RuboCop adds them, so the rules keep up with the
  language.

## Auditing

### Security analysis

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Brakeman isn't listed: its license restricts commercial use, so it isn't
free/open source.

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `Gemfile.lock` and checks every pinned
version against the OSV database.

```sh
osv-scanner scan source -r .
```

bundler-audit checks the same lockfile against the Ruby Advisory Database,
and also flags gem sources fetched over insecure `http://` or `git://` URLs:

```sh
bundle-audit check --update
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
lizard -l ruby -C 10 -L 60 -w lib
```

RuboCop's `Metrics` cops already hold methods to tighter limits than these,
so lizard acts as a backstop for code where a cop has been disabled.

Reek finds design smells the metrics miss, such as feature envy, data
clumps and utility functions:

```sh
reek lib
```

`.reek.yml` turns off Reek's statement-count and parameter-count checks,
because RuboCop's `Metrics` cops already enforce those limits:

```yaml
---
detectors:
  # RuboCop's Metrics cops already limit method length and parameter
  # lists, so Reek doesn't report the same problems a second time.
  TooManyStatements:
    enabled: false
  LongParameterList:
    enabled: false
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format ruby --min-tokens 50 --exit-code 1 lib
```

Flay compares the shape of the code rather than its text, so it also catches
copies where only the names or literal values changed:

```sh
flay lib
```

### Dead code

debride lists methods that are never called. Ruby is dynamic, so it can't see
calls made through `send` or metaprogramming: confirm each finding before
deleting it, and list methods that are called indirectly in a whitelist
file.

```sh
debride --whitelist debride_whitelist.txt --focus lib lib test
```

debride reads the tests too, so methods the tests call aren't reported,
and `--focus lib` limits the report to the application code.

`debride_whitelist.txt` lists one method name per line. It starts empty;
add a name only after confirming the method is called indirectly.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

SimpleCov reads its settings from `.simplecov` when it's required. Require
and start it at the top of the test helper, before any application code
loads:

```ruby
# frozen_string_literal: true

require 'simplecov'
SimpleCov.start unless ENV.fetch('TEST_ONE', nil) == '1'
```

`scripts/test-one` sets `TEST_ONE`, so a run of a few specs neither fails
the minimum nor writes `coverage/`; see [Testing](#testing). Run the gate's
full suite as `env -u TEST_ONE bundle exec rspec`, so a variable left in
the shell can't switch the minimum off.

`.simplecov` holds only the settings, because SimpleCov 1.x warns when that
file calls `SimpleCov.start` itself:

```ruby
# frozen_string_literal: true

SimpleCov.configure do
  enable_coverage :branch
  minimum_coverage line: 80, branch: 80
end
```

### Mutation testing

Evilution makes small changes to the code, such as turning `>=` into `>`,
and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
`scripts/audit` mutates only the files under `lib/` changed since the base
branch, and skips the run when there are none:

```sh
files=$(git diff --name-only --diff-filter=d origin/main... -- 'lib/*.rb')
[ -z "$files" ] || bundle exec evilution run --min-score 0.8 $files
```

- `--min-score 0.8` makes the run exit non-zero when the mutation score,
  the share of mutants the tests kill, is under 80%. That's the same bar
  as coverage. Some mutants can't be killed, because they don't change
  what the code does, so 100% is rarely reachable; 80% leaves room for
  them and still fails a change whose tests check little.
- It also fails when a changed file has no spec it can find, so an
  untested file can't hide behind a passing score.
- It runs RSpec by default. For Minitest, add `--integration minitest`.
- Add it to the `development` and `test` groups of the `Gemfile`, pinned
  with `gem 'evilution', '1.5.1', require: false`. This guide was checked
  with Evilution 1.5.1. It needs Ruby 3.3 or later, so run the audit on a
  newer Ruby than the 3.2 baseline.

Use Evilution rather than mutant: mutant is better known, but it's under a
proprietary license, not a free/open source one.

The report groups survivors by line, with a diff:

```text
Survived mutations (1 coverage gap):
  lib/price.rb:7 (Price.discount) [3 mutations: comparison_replacement]
    --- a/lib/price.rb
    +++ b/lib/price.rb
    @@ -7,1 +7,1 @@
    -    return total * 0.9 if total >= 100
    +    return total * 0.9 if total == 100
```

Read it as a missing test: here the tests pass 100 and 99, but no total
above 100, so `==` passes as well as `>=`. Write the test that fails on the
mutant, not one that just runs the line. A timeout counts as a survivor.
If a mutant can't change behavior, end the line with
`# evilution:disable` and give the reason in a comment above it, rather
than writing a test that contorts the code. The marker must end the line:
any text after it turns it off.

### Testing

[RSpec](https://rspec.info/) runs the `*_spec.rb` files in `spec/`, a
`spec/price_spec.rb` for each `lib/price.rb`. Checked with RSpec 3.13.7,
Ruby 3.3.14, SimpleCov 1.3.2, Bash 5.2.37, shfmt 3.14.1 and ShellCheck
0.11.0. It needs no network.

```sh
bundle exec rspec spec/price_spec.rb                      # one file
bundle exec rspec -e 'Price costs 500 for a heavy parcel' # one example
bundle exec rspec spec/billing                            # a folder
bundle exec rspec --dry-run -f documentation              # list examples
```

- `lib/price.rb` stands for `spec/price_spec.rb`, which the script finds
  under `spec/` by name. Nothing is built. `-e` matches any example whose
  full description contains the text, so a name inside another runs both.
  A line number (`price_spec.rb:10`) past the last example runs the one
  before it, so name the example instead.
- `-f documentation` prints a line for each example and each failure in
  full; the default prints a dot.
- SimpleCov's minimum fails any run of a few specs with exit 2 and writes
  `coverage/`. The script sets `TEST_ONE=1`, and the helper skips
  `SimpleCov.start` when it is set, as the Coverage subsection shows.
- A name that matches no example is not an error: RSpec prints
  `0 examples, 0 failures` and exits 0. A missing file exits 1, and so
  does a failing example. The script takes an argument that isn't a file
  or under `lib/` for a name, dry-runs each, and exits 2 for any that finds
  nothing, and for a spec file, given or found for a file under `lib/`,
  that isn't there, before it runs anything:
  ```bash
  for name in "${names[@]}"; do
    if "${rspec[@]}" --dry-run -e "${name}" | grep -q '^0 examples'; then
      echo "unknown test: ${name}" >&2
      status=2
    fi
  done
  for file in "${files[@]}"; do
    [[ -e ${file%%:*} ]] || {
      echo "unknown test: ${file}: no such spec file" >&2
      status=2
    }
  done
  ((status == 0)) || exit 2
  ```
- A spec that doesn't load, such as one naming a class with no stub yet,
  prints `An error occurred while loading` and exits 1, as a failing
  example does. It hasn't run, so it isn't red: the script exits 3 for
  it, saying the stub isn't finished. This and the spec file check
  haven't been run with RSpec:
  ```bash
  status=0
  "${rspec[@]}" "${args[@]}" 2>&1 | tee -- "${log}" || status=$?
  if grep -q 'An error occurred while loading' -- "${log}"; then
    echo "test-one: the specs didn't load, so this isn't red: finish the" \
      "stub they call" >&2
    exit 3
  fi
  exit "${status}"
  ```

### Architecture

Packwerk splits a Rails application into packages and checks every constant
one package uses from another against the dependencies it declares, so the
core can't come to depend on its edges. It's how Ruby projects
[enforce their layers](../../../architecture/README.md#enforce-it).

Packwerk needs a Rails application, because it reads the autoload paths
Rails sets up. For a gem or other code without Rails, no maintained FOSS tool
checks these rules; a check in `scripts/check` that searches the `require`
and `require_relative` lines can enforce the simple ones.

Add `gem 'packwerk'` to the Gemfile's development group, then create its
binstub and configuration:

```sh
bundle binstub packwerk
bin/packwerk init
```

Run both checks. `validate` fails when the declared dependencies form a
cycle, and `check` fails when code uses a constant from a package it doesn't
depend on:

```sh
bin/packwerk validate
bin/packwerk check
```

Each package is a directory, holding code Rails autoloads, with a
`package.yml` that lists the packages it may use. The directories are
examples: replace them with the layers in the project's `design.md`. They
sit in `lib`, which Rails autoloads when `config/application.rb` calls
`config.autoload_lib`, so `lib/core/cart.rb` defines `Core::Cart`.

`lib/core/package.yml`:

```yaml
---
# The core depends on no other package.
enforce_dependencies: true
```

`lib/adapters/package.yml`:

```yaml
---
enforce_dependencies: true
dependencies:
  - lib/core
```

`lib/cli/package.yml`:

```yaml
---
enforce_dependencies: true
dependencies:
  - lib/core
  - lib/adapters
```

Packwerk's privacy checker gives each package a front door. It now lives in
a separate gem, so add `gem 'packwerk-extensions'` beside `packwerk`, and
load the checker in `packwerk.yml`:

```yaml
require:
  - packwerk/privacy/checker
```

Add `enforce_privacy: true` to every `package.yml`. Other packages may then
use only the constants in files marked public, with a `pack_public: true`
comment in their first five lines. Mark each entry point, such as
`lib/core/cart.rb`, and keep the rest beside it or in a folder such as
`lib/core/internal/`:

```ruby
# pack_public: true
# frozen_string_literal: true

module Core
  # The core's entry point.
  class Cart
    # ...
  end
end
```

The package's own files may use any of its constants. `check` fails on a
use of a private one from outside:

```text
Privacy violation: '::Core::Internal::Pricing' is private to 'lib/core' but referenced from 'lib/adapters'.
```

- Keep the tests in `test/`, outside the packages. They belong to the root
  package, so the checker holds them to the entry points too, and reports
  `referenced from '.'`. Tests inside a package's directory could use its
  private constants.
- Packwerk can also treat a folder as public, `app/public/` by default. Under
  `lib`, Rails would add that folder's name to every constant in it, such as
  `Core::Public::Cart`, so mark the files instead.

`bin/packwerk update-todo` records existing violations in
`package_todo.yml`, so `check` passes with them. Use it only when adopting
Packwerk in existing code, never to let a new violation through.

## Sources

- [RSpec Core: command line](https://rspec.info/features/3-13/rspec-core/command-line/)
- [Evilution README](https://github.com/marinazzio/evilution#readme)
