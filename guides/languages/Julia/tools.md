# Julia Tools

The free/open source tools that lint, format and check Julia code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | Licence | Category | Used for |
| --- | --- | --- | --- |
| [JuliaFormatter.jl](https://github.com/domluna/JuliaFormatter.jl) | MIT | Formatting | Formatting code to the Blue style |
| [JET.jl](https://github.com/aviatesk/JET.jl) | MIT | Linting | Finding type errors and type instability without running the code |
| [Aqua.jl](https://github.com/JuliaTesting/Aqua.jl) | MIT | Linting, Code quality | Checking ambiguities, type piracy, compat entries and stale dependencies |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [Test](https://docs.julialang.org/en/v1/stdlib/Test/) (`Pkg.test`) | MIT | Code quality, Testing | Running the tests, or only the files named |
| [Coverage.jl](https://github.com/JuliaCI/Coverage.jl) | MIT | Code quality | Measuring test coverage |
| [Gremlins.jl](https://github.com/SuperSeriousLab/Gremlins.jl) | MIT | Code quality | Mutation testing |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.JuliaFormatter.toml`](.JuliaFormatter.toml) | JuliaFormatter.jl |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/julia.yaml`](.opengrep/julia.yaml) | Opengrep |

## Configuration

Put the formatter settings in `.JuliaFormatter.toml` at the project root:

```toml
style = "blue"
```

Code must be formatted and pass the quality tests with **no failures**:

```sh
julia -e 'using JuliaFormatter; format(".", overwrite=false) || exit(1)'
julia --project -e 'using Pkg; Pkg.test()'
```

Run JET and Aqua from the test suite, in `test/runtests.jl`, so every test
run checks them:

```julia
using Aqua
using JET
using Surveys
using Test

@testset "code quality" begin
    Aqua.test_all(Surveys)
    JET.test_package(Surveys; target_modules=(Surveys,))
end
```

- JuliaFormatter owns layout. Don't hand-format code it will rewrite.
- `JET.test_package` reports calls that can't succeed and undefined names,
  without running the code. It doesn't report type instability: check
  suspect functions for that with JET's `@report_opt` (see
  [idioms.md](idioms.md)).
- `target_modules` keeps only the errors JET finds in the package's own
  code. Without it, JET also reports problems deep inside Base, such as
  every `convert` a struct's default constructor might call.
- Aqua checks for method ambiguities, type piracy, missing `[compat]`
  entries and unused dependencies, which are the package rules in
  [idioms.md](idioms.md).

## Auditing

### Security analysis

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS licence. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source licence, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Opengrep's Julia support is experimental. The starter rules in
[`.opengrep/julia.yaml`](.opengrep/julia.yaml) cover the unsafe calls in the
[security idioms](idioms.md#security), such as `eval(Meta.parse(...))` and
`deserialize()`; test them against known examples before relying on them.

### Dependency vulnerabilities

OSV-Scanner doesn't list Julia's `Manifest.toml` among its supported
lockfiles, and no other maintained FOSS tool checks Julia packages against
known vulnerabilities. Commit `Manifest.toml` for applications, keep every
dependency's `[compat]` entry current, and follow the security advisories of
the packages you depend on.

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

lizard doesn't support Julia, and no other maintained FOSS tool measures
Julia function complexity. Review long functions by hand, and split any
function longer than 60 lines or with deeply nested branches.

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format julia --min-tokens 50 --exit-code 1 src
```

### Dead code

Aqua's stale-dependency check, part of `Aqua.test_all()`, fails when a
package declares a dependency it never loads. No FOSS tool finds unused
functions, so check that every internal function has a caller before keeping
it.

### Coverage

Measure line coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
julia --project -e 'using Pkg; Pkg.test(coverage=true)'
julia -e 'using Coverage
    covered, total = get_summary(process_folder("src"))
    println("coverage: ", round(100 * covered / total; digits=1), "%")
    covered / total >= 0.8 || exit(1)'
```

### Mutation testing

Gremlins.jl makes small changes to the code in `src/`, such as turning `>=`
into `>`, and runs `test/runtests.jl` against each one. A change the tests
still pass, a surviving mutant, is behaviour no test pins down. A full run
is slow, so `scripts/audit` mutates only the files changed since the base
branch, and skips the run when there are none:

```sh
files=$(git diff --name-only --diff-filter=d origin/main... -- 'src/*.jl' |
  paste -sd, -)
cli=$(julia --project=@gremlins -e 'using Gremlins; print(pkgdir(Gremlins))')
[ -z "$files" ] || julia --project=@gremlins "$cli/bin/gremlins-cli.jl" \
  --pkg . --files "$files" --strong 0.9 --acceptable 0.8 --diff
```

Install it in its own shared environment, so it never becomes a
dependency of the package. This guide was checked with Gremlins.jl 0.4.0
on Julia 1.13:

```sh
julia --project=@gremlins \
  -e 'using Pkg; Pkg.add(name="Gremlins", version="0.4.0")'
```

- Leave out `--warm`. It's faster, but in testing it reported mutants as
  killed that the tests didn't catch, which inflates the score.
- A changed file with nothing to mutate, such as one holding only
  constants, fails the run with `No mutation sites found`. That isn't a
  weak test; check the message before adding tests.

`--acceptable` makes the run exit non-zero when the mutation score, the
share of mutants the tests kill, is under 80%. That's the same bar as
coverage. Some mutants can't be killed, because they don't change what
the code does, so 100% is rarely reachable; 80% leaves room for them and
still fails a change whose tests check little. `--strong` only labels the
result, and must be at least `--acceptable`.

`--diff` prints each survivor as a diff, and the last line, starting
`BAND`, gives the score:

```text
--- a/src/Price.jl
+++ b/src/Price.jl
@@ -11 +11 @@
-    if total >= 100
+    if total > 100
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. `NoCov` in the summary counts mutants on lines
no test runs; they don't count towards the score, so check
[coverage](#coverage) too. Gremlins.jl has no way to skip a single mutant,
so if one can't change behaviour, leave it to the margin under 80% rather
than writing a test that contorts the code.

### Testing

The [Test](https://docs.julialang.org/en/v1/stdlib/Test/) standard library
runs `@testset`s; `Pkg.test()` runs `test/runtests.jl`, which includes each
`test/*_test.jl` file. Checked with Julia 1.13.4, Bash 5.2.37, shfmt 3.14.1
and ShellCheck 0.11.0. After one `Pkg.instantiate()`, it needs no network.

```sh
julia --project test/price_test.jl # one file
(for f in test/billing/*_test.jl; do julia --project "${f}" || exit 1; done)
julia --project -e 'using Pkg; Pkg.precompile()' # build
find test -name '*_test.jl'                      # list
```

- Test can't run one `@testset` by name, so the file is the nearest. Each
  `*_test.jl` file has `using Shop` and `using Test`, so it runs alone. A
  folder is a loop that exits 1 at the first failing file: a plain loop
  would exit with the last file's status alone.
- Julia has no convention that pairs `src/price.jl` with a test file, so
  the script takes test files and folders only.
- `Pkg.precompile()` builds only the package and its dependencies, and
  later runs reuse it. A run writes nothing else: leave out
  `coverage=true`, which writes `.cov` files, and `Pkg.test`, which
  resolves the test environment again.
- The default output is a summary line for each `@testset`, and a failure
  in full. Julia has no per-test pass line.
- A missing file exits 1, as a failing test does, so the script checks each
  argument first and exits 2 for any that isn't a file or folder, before it
  runs anything. The first two lines are the loop's `else` branch:
  ```bash
  echo "unknown test: ${arg}" >&2
  status=2
  ((status == 0)) || exit 2
  ```

### Architecture

No maintained FOSS tool checks the dependencies between a Julia project's
own modules, so let the package system
[enforce the layers](../../../architecture/README.md#enforce-it). Make each
layer its own package, in its own directory under `lib/`, whose
`Project.toml` lists in `[deps]` only the layers it may use. Julia won't load
a package that uses one missing from its `[deps]`, so a forbidden `using`
fails to precompile:

```text
ERROR: LoadError: ArgumentError: Package AppCore does not have AppAdapters in its dependencies:
```

Create each layer with `Pkg.generate("lib/AppCore")`, which writes its
`Project.toml` and a fresh UUID. The package names are examples: replace them
with the layers in the project's `design.md`. The core lists no other layer,
and an edge lists the core, with a `[compat]` entry as for any dependency.
`lib/AppAdapters/Project.toml`:

```toml
name = "AppAdapters"
uuid = "93281a91-7a17-482a-bae8-ddee36e03d7f"
version = "0.1.0"

[deps]
AppCore = "02e5cf4b-2116-41ed-a3f4-9cc656c7c120"

[compat]
AppCore = "0.1"
```

The application, in the repository root, adds the layers by path once. That
records them in `Manifest.toml`, which an application commits (see
[idioms.md](idioms.md)):

```sh
julia --project -e 'using Pkg
    Pkg.develop([PackageSpec(path="lib/AppCore"),
        PackageSpec(path="lib/AppAdapters")])'
```

`scripts/check` then precompiles every package, and fails when one breaks
its `[deps]`. Pass `strict=true`: without it, Julia 1.13 prints the error
but exits 0.

```sh
julia --project -e 'using Pkg; Pkg.precompile(strict=true)'
```

Pkg only warns about a cycle in the declared dependencies, with
`Circular dependency detected`, and skips those packages. Keep every `[deps]`
pointing towards the core, and review a change to a layer's `[deps]` as a
change to the architecture.

A layer's front door is the names its package exports, or from Julia 1.11
declares `public`. Julia doesn't stop code reaching past them, as in
`AppCore.Format.title`, but
[ExplicitImports.jl](https://github.com/JuliaTesting/ExplicitImports.jl)
reports any import of, or qualified access to, a name that its module
doesn't make public. Keep the rest of a layer in unexported names and
submodules, such as `AppCore.Format`. Don't `export` from such a submodule:
`using AppCore.Format` would then bring its names in unchecked.

Run the checks in each layer's tests, over the package and over the test
files, so the tests use only the entry points too. In
`lib/AppAdapters/test/runtests.jl`:

```julia
using AppAdapters: AppAdapters
using ExplicitImports: check_all_explicit_imports_are_public,
    check_all_qualified_accesses_are_public
using Test

@testset "only entry points from outside" begin
    for (mod, file) in ((AppAdapters, pathof(AppAdapters)), (@__MODULE__, @__FILE__))
        @test check_all_explicit_imports_are_public(mod, file) === nothing
        @test check_all_qualified_accesses_are_public(mod, file) === nothing
    end
end
```

List ExplicitImports and Test under the layer's `[extras]` and `[targets]`,
with `[compat]` entries, and have `scripts/check` run every layer's tests:

```sh
julia --project -e 'using Pkg; Pkg.test(["AppCore", "AppAdapters"])'
```

A layer's own code may use its private names, and the checks follow the
files the tests `include`. A breach names the access and where it is:

```text
- `Format` is not public in `AppCore` but it was imported from `AppCore` at `/app/lib/AppAdapters/src/AppAdapters.jl:5:33`
```

To let one access through, pass its names to the check, as in
`ignore=(:Format, :title)`, with a comment naming the breach.

## Sources

- [Julia: the Test standard library](https://docs.julialang.org/en/v1/stdlib/Test/)
- [Pkg: testing packages](https://pkgdocs.julialang.org/v1/creating-packages/#Adding-tests-to-the-package)
- [Gremlins.jl documentation](https://github.com/SuperSeriousLab/Gremlins.jl#readme)
