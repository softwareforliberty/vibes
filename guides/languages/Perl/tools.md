# Perl Tools

The free/open source tools that lint, format and check Perl code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [perltidy](https://metacpan.org/pod/Perl::Tidy) | GPL-2.0-or-later | Formatting | Formatting |
| [Perl::Critic](https://metacpan.org/pod/Perl::Critic) | Artistic-1.0-Perl OR GPL-1.0-or-later | Linting, Auditing, Code quality | Linting, security policies, complexity limits and unused code |
| [CPAN::Audit](https://metacpan.org/pod/CPAN::Audit) | Artistic-1.0-Perl OR GPL-1.0-or-later | Auditing | Checking CPAN dependencies against known vulnerabilities |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [prove](https://metacpan.org/pod/prove) (`App::Prove`) | Artistic-1.0-Perl OR GPL-1.0-or-later | Code quality, Testing | Running the tests, or only the files named |
| [Devel::Cover](https://metacpan.org/pod/Devel::Cover) | Artistic-1.0-Perl OR GPL-1.0-or-later | Code quality | Measuring test coverage |
| [App::Test::Generator](https://metacpan.org/dist/App-Test-Generator) (`test-generator-mutate`) | GPL-2.0 | Code quality | Mutation testing |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.perltidyrc`](.perltidyrc) | perltidy |
| [`.perlcriticrc`](.perlcriticrc) | Perl::Critic |
| [`.jscpd.json`](.jscpd.json) | jscpd |

## Formatting

perltidy owns layout. Put the settings in `.perltidyrc`, starting from the
*Perl Best Practices* preset:

```text
--perl-best-practices
# The preset puts a space inside parentheses that hold more than one
# token. Keep them tight, as coding-style.md shows: f($x, $y).
--paren-tightness=2
--nostandard-output
--nostandard-error-output
--warning-output
```

Format files in place, deleting the backup copies:

```sh
perltidy -b -bext='/' lib/My/App/UserStore.pm
```

In CI, fail on any file perltidy would change:

```sh
git ls-files '*.pl' '*.pm' '*.t' | while read -r file; do
  perltidy --assert-tidy -o /dev/null "$file" || exit 1
done
```

Don't hand-format code perltidy will rewrite, and don't argue with its
output in review.

## Linting

Code must pass Perl::Critic with **no violations**:

```sh
perlcritic lib bin t
```

Put the settings in `.perlcriticrc`:

```ini
severity = 3
verbose  = 8
# Test files have no shebang. Treat them as programs, not modules.
program-extensions = .pl .t

# Every file starts with use v5.36, which this policy rejects as a
# version string.
[-ValuesAndExpressions::ProhibitVersionStrings]

[Subroutines::ProhibitExcessComplexity]
max_mccabe = 10
```

Severity 3 adds the *Perl Best Practices* policies on top of the most
serious ones. Never silence a policy with a `## no critic` comment without
naming the policy and giving the reason on the same line.

Use Perl::Critic 1.144 or later with PPI 1.281 or later. Older releases
don't know that `use v5.36` turns on warnings and signatures, so they
report every file.

## Auditing

### Security analysis

No Opengrep or other FOSS taint analyser supports Perl. Perl::Critic's
policies are the closest check, and severity 3 in the
[linting](#linting) config includes the ones that catch the unsafe patterns
in [idioms.md](idioms.md#security):

- `InputOutput::ProhibitTwoArgOpen` and
  `InputOutput::ProhibitBarewordFileHandles` for unsafe `open` calls.
- `BuiltinFunctions::ProhibitStringyEval` for string `eval`.
- `InputOutput::ProhibitBacktickOperators` for shell commands built from
  strings.

Run programs that handle untrusted input under taint mode (`-T`) in their
tests too, so Perl itself rejects unchecked data.

### Dependency vulnerabilities

The OSV database has no CPAN ecosystem, so use CPAN::Audit. It checks the
dependencies a project declares against the CPAN Security Advisory
database, and fails when any has a known vulnerability:

```sh
cpan-audit deps .
```

Commit the `cpanfile.snapshot` lockfile for applications, so the audited
versions are the ones that get installed.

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

Fail the build on any subroutine with a cyclomatic complexity over 10. A
subroutine past that limit is hard to test and should be split. The
`Subroutines::ProhibitExcessComplexity` setting in the
[linting](#linting) config enforces it.

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format perl --min-tokens 50 --exit-code 1 lib
```

### Dead code

Perl::Critic's `Subroutines::ProhibitUnusedPrivateSubroutines` and
`Variables::ProhibitUnusedVariables` policies report unused private
subroutines, and variables declared without a value (`my $x;`) that are
never used. No tool finds unused public subroutines, because Perl can call
them by name at run time.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
cover -delete
HARNESS_PERL_SWITCHES=-MDevel::Cover prove -lr t
cover -report text
```

Devel::Cover has no minimum of its own. Check the branch total in its
summary in CI, and fail the build when it's under 80%.

### Mutation testing

`test-generator-mutate`, from App::Test::Generator, makes small changes to
the modules, such as turning `>=` into `>`, and runs the tests against each
one with `prove`. A change the tests still pass, a surviving mutant, is
behaviour no test pins down. A full run is slow, so `scripts/audit`
mutates only the modules changed since the base branch, and skips the run
when the branch has no commits of its own:

```sh
base=$(git rev-list --reverse origin/main..HEAD | head -1)
rm -f mutation.json
[ -z "$base" ] || test-generator-mutate --changed_only --base_sha "$base" \
  --min-score 80 --json mutation.json
```

- `--changed_only` compares the parent of `--base_sha` with `HEAD`, so
  pass the branch's first commit, as here, not the base branch itself.
  Without `--base_sha` it looks only at the last commit.
- It mutates only `.pm` files under `lib/`, and only what's committed.
- With `--changed_only`, an existing `mutation.json` is merged into the
  new results, so delete it first, or old survivors are counted again.

Install it with `cpanm App::Test::Generator@0.47`, the version this guide
was checked with.

`--min-score` makes the run exit non-zero when the mutation score, the
share of mutants the tests kill, is under 80%. That's the same bar as
coverage. Some mutants can't be killed, because they don't change what
the code does, so 100% is rarely reachable; 80% leaves room for them and
still fails a change whose tests check little.

The terminal shows only the counts, and the output of every `prove` run.
The survivors are in `mutation.json`; list them with:

```sh
perl -MJSON::PP -0777 -ne 'printf "%s:%d %s\n", @$_{qw(file line description)}
  for @{ decode_json($_)->{survived} }' mutation.json
```

```text
lib/My/Price.pm:8 Numeric boundary flip >= to >
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. Each entry's `hint` suggests the kind of test
that's missing.

The tool has no time limit per mutant, so a mutant that removes a loop's
exit or a recursion's base case hangs the run. Wrap such lines, and lines
whose mutants can't change behaviour, in `## MUTANT_SKIP_BEGIN` and
`## MUTANT_SKIP_END` comments, rather than writing a test that contorts
the code.

### Testing

[prove](https://metacpan.org/pod/prove) runs the `*.t` files in `t/` with
Test2 or Test::More, each file a TAP program. Checked with prove (TAP::Harness
3.48), Perl 5.40.5, Test2::V0 0.000162, Bash 5.2.37, shfmt 3.14.1 and
ShellCheck 0.11.0. It needs no network.

```sh
prove -lrv t/price.t   # one file
prove -lrv t/billing   # a folder of tests
prove --dry -lr t      # list the test files
```

- A test inside a file can't be picked out: a Test2 or Test::More file runs
  top to bottom, so the file is the nearest. Use one file for each concern.
- No convention pairs `lib/Shop/Price.pm` with a test file, so the script
  takes test files and folders only. Nothing is built.
- `-l` puts `lib/` on `@INC`, and `-r` lets a folder hold folders. `-v`
  prints each `ok N - name` line and each failure in full; without it,
  prove prints one line for each file. Without `--state`, prove writes
  nothing, and without `HARNESS_PERL_SWITCHES=-MDevel::Cover`, no
  `cover_db/`.
- A file or folder that matches nothing needs no detection: prove prints
  `Cannot detect source of 't/nope.t'!` and exits 2, whether or not
  another name matches, and runs the names that match first. A failing
  test and a file that dies both exit 1, and no failing test exits 2.
  `--dry` can't list a test, only its file.

### Architecture

Perl has no private modules or subs, and no maintained FOSS tool checks
the dependencies between a project's own modules. A naming convention,
Perl::Critic and a search in `scripts/check`
[enforce the layers](../../../architecture/README.md#enforce-it) instead.

Make each layer a namespace with a module of the same name, such as
`App::Core` in `lib/App/Core.pm`, with the modules under it in
`lib/App/Core/`. The names are examples: replace them with the layers in
the project's `design.md`.

A layer's entry points are its modules outside an `Internal` namespace,
and their subs whose names don't start with `_`. Keep the rest under
`Internal`, such as `App::Core::Internal::Format`, which only the layer's
own modules use. A sub whose name starts with `_` is private to its
package.

Perl::Critic's `Subroutines::ProtectPrivateSubs` policy reports a call to
a `_` sub from outside its package, such as `App::Core::_salute()` or
`App::Core->_salute()`, in the tests too. It's at severity 3, so
[Linting](#linting) already runs it, but the `verbose = 8` format leaves
out the file name. `scripts/check` runs it on its own with `--verbose 1`,
which prints the file and line, and exits 2 on a breach:

```sh
perlcritic --quiet --verbose 1 \
  --single-policy Subroutines::ProtectPrivateSubs lib bin t
```

```text
t/core/salute.t:6:4:Private subroutine/method used
```

Then fail `scripts/check` when the core names an edge, or when code outside
a layer, tests included, names one of its internal modules. A breach prints
the file, the line and the code:

```sh
if find lib/App/Core.pm lib/App/Core -type f -exec grep -nE \
    'App(::|/)(Adapters|CLI)([^[:alnum:]_]|$)' /dev/null {} + | grep .; then
  echo 'the core must not use an edge' >&2
  exit 1
fi

for c in Core Adapters CLI; do
  if find lib bin t -type f ! -path "lib/App/${c}.pm" \
      ! -path "lib/App/${c}/*" -exec grep -nE \
      "App(::|/)${c}(::|/)Internal([^[:alnum:]_]|\$)" /dev/null {} + |
    grep .; then
    echo "use App::${c} only through its entry points" >&2
    exit 1
  fi
done
```

```text
t/core/breach.t:5:use App::Core::Internal::Format qw(title);
use App::Core only through its entry points
```

- The first search fails on a `use`, a `require` of the file, such as
  `require 'App/CLI.pm'`, and a call such as `App::CLI::run()`. A comment
  or POD that names an edge fails too: the core has no reason to know its
  edges.
- `/dev/null` makes grep name the file even when `find` passes it only one.
  `find` doesn't pass on grep's exit status, so the final `grep .` decides:
  it succeeds only when a line matched.
- Neither check sees a call through a class name held in a variable, such
  as `$class->_salute()`, which the policy can't tell from
  `$self->_salute()`. Nor do they see `require $name`, a string `eval`, or
  `can('_salute')`. Review must catch those.

To let one existing breach through, put
`## no critic (Subroutines::ProtectPrivateSubs)` on the line, with the
reason, or skip the file in the search with another `! -path`, with a
comment naming the breach and how to fix it.

Prove each check bites. For the second, the builder keeps a new test that
uses an internal module as `scripts/breaches/test-uses-internal.patch`:

```text
Rule: tests use a layer only through its entry points
Fails with: use App::Core only through its entry points

diff --git a/t/core/breach.t b/t/core/breach.t
new file mode 100644
index 0000000..c3d65d9
--- /dev/null
+++ b/t/core/breach.t
@@ -0,0 +1,9 @@
+use v5.36;
+use Test::More;
+
+# Breach: a test uses the core's internal module.
+use App::Core::Internal::Format qw(title);
+
+is(title('ada'), 'Ada', 'reaches past the entry point');
+
+done_testing();
```

## Sources

- [prove: run tests through a TAP harness](https://metacpan.org/pod/prove)
- [`test-generator-mutate` documentation](https://metacpan.org/dist/App-Test-Generator/view/bin/test-generator-mutate)
- [Perl::Critic: `Subroutines::ProtectPrivateSubs`](https://metacpan.org/pod/Perl::Critic::Policy::Subroutines::ProtectPrivateSubs)
- [`perlcritic`: `--verbose` formats](https://metacpan.org/pod/perlcritic)
