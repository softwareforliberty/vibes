# Rust Tools

The free/open source tools that lint, format and check Rust code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [rustfmt](https://github.com/rust-lang/rustfmt) | MIT OR Apache-2.0 | Formatting | Formatting, run as `cargo fmt` |
| [Clippy](https://github.com/rust-lang/rust-clippy) | MIT OR Apache-2.0 | Linting, Code quality | Finding bugs, unidiomatic code and risky casts |
| [Miri](https://github.com/rust-lang/miri) | MIT OR Apache-2.0 | Auditing | Detecting undefined behavior in `unsafe` code |
| [cargo-audit](https://github.com/rustsec/rustsec/tree/main/cargo-audit) | Apache-2.0 OR MIT | Auditing | Checking `Cargo.lock` against the RustSec advisory database |
| [cargo-deny](https://github.com/EmbarkStudios/cargo-deny) | MIT OR Apache-2.0 | Auditing | Enforcing allowed licenses and dependency sources |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [cargo-machete](https://github.com/bnjbvr/cargo-machete) | MIT | Code quality | Finding unused dependencies |
| [Cargo](https://doc.rust-lang.org/cargo/) | MIT OR Apache-2.0 | Testing | Building and running the tests with `cargo test` |
| [cargo-llvm-cov](https://github.com/taiki-e/cargo-llvm-cov) | Apache-2.0 OR MIT | Code quality | Measuring test coverage |
| [cargo-mutants](https://mutants.rs/) | MIT | Code quality | Mutation testing |

## Config files

Copy these files into the project root, merging the `Cargo.toml` settings
into the project's own manifest. Each one matches the settings this guide
describes.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, including RustRover |
| [`Cargo.toml`](Cargo.toml) | Cargo, rustc and Clippy: the edition, the minimum Rust version, the license and the lints |
| [`clippy.toml`](clippy.toml) | Clippy |
| [`deny.toml`](deny.toml) | cargo-deny |
| [`.opengrep/rust.yaml`](.opengrep/rust.yaml) | Opengrep: starter rules for the [unsafe code](idioms.md#unsafe-code) and [concurrency](idioms.md#concurrency) idioms |
| [`.jscpd.json`](.jscpd.json) | jscpd |

There's no `rustfmt.toml`: rustfmt runs with its defaults, and `cargo fmt`
takes the edition from `Cargo.toml`.

## Formatting

`rustfmt` owns layout, with its default settings. Code must come out of it
unchanged:

```sh
cargo fmt --all --check
```

## Linting

Code must pass Clippy with **no warnings**, across tests, examples and every
feature:

```sh
cargo clippy --all-targets --all-features -- -D warnings
```

Set the lints in `Cargo.toml`, so every build and editor applies them:

```toml
# Template: merge these settings into the project's Cargo.toml.

[package]
name = "example"
version = "0.1.0"
edition = "2024"
rust-version = "1.85"
license = "MIT OR Apache-2.0"

[lints.rust]
missing_docs = "warn"
unsafe_op_in_unsafe_fn = "deny"

[lints.clippy]
pedantic = { level = "warn", priority = -1 }
panic = "warn"
undocumented_unsafe_blocks = "warn"
unwrap_used = "warn"
```

- `pedantic` includes the cast lints that enforce
  [converting with `From` and `TryFrom`](coding-style.md#expressions).
- `unwrap_used` and `panic` enforce the rule that
  [library code doesn't panic](idioms.md#errors). `clippy.toml`, next to
  `Cargo.toml`, allows `unwrap()` in tests. It also lowers the
  `too_many_lines` limit, which `pedantic` turns on, to the 60 lines that
  [Complexity](#complexity) sets:

  ```toml
  # Clippy settings. Keep this file next to Cargo.toml.
  allow-unwrap-in-tests = true
  too-many-lines-threshold = 60
  ```

- `undocumented_unsafe_blocks` enforces the
  [`// SAFETY:` comment rule](coding-style.md#comments).
- Disable a lint only on the item it applies to, with a reason:
  `#[allow(clippy::cast_possible_truncation, reason = "value is < 256")]`.

## Auditing

### Security analysis

Run the tests under Miri in any crate that contains `unsafe` code. Miri
interprets the program and stops at undefined behavior, such as an
out-of-bounds read or a dangling reference, that ordinary tests can miss. It
needs the nightly toolchain:

```sh
cargo +nightly miri test
```

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `Cargo.lock` and checks every pinned version
against the OSV database.

```sh
osv-scanner scan source -r .
```

cargo-audit checks the same lockfile against the RustSec advisory database,
which also tracks unmaintained and yanked crates:

```sh
cargo audit
```

cargo-deny enforces the rules for what may enter the dependency tree: only
allowed licenses, and only crates from crates.io. Put the settings in
`deny.toml`:

```toml
# cargo-deny settings: allowed licenses and dependency sources.

[licenses]
allow = ["Apache-2.0", "BSD-3-Clause", "ISC", "MIT", "Unicode-3.0"]
unused-allowed-license = "allow"

[sources]
unknown-registry = "deny"
unknown-git = "deny"
```

cargo-deny checks the project's own crates too, so the `Cargo.toml`
template declares a `license`; `MIT OR Apache-2.0` is the Rust convention.
`unused-allowed-license = "allow"` stops warnings about allowed licenses
that no dependency uses yet.

```sh
cargo deny check licenses sources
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
lizard -l rust -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format rust --min-tokens 50 --exit-code 1 src
```

### Dead code

The compiler's `dead_code` lint finds unused private items, and the
`-D warnings` in [Linting](#linting) makes it fail the build. Remove dead code
rather than silencing the lint.

cargo-machete finds dependencies listed in `Cargo.toml` that no code uses. It
works by searching the source, so it can be wrong about crates used only
through macros; confirm a finding before removing the dependency:

```sh
cargo machete
```

### Coverage

Measure line coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
cargo llvm-cov --all-features --fail-under-lines 80
```

Branch coverage needs the nightly toolchain, so line coverage is the gate on
stable Rust.

### Mutation testing

cargo-mutants makes small changes to the code, such as turning `>` into
`>=` or replacing a function's body with a default value, and runs the
tests against each one. A change the tests still pass, a missed mutant, is
behavior no test pins down. A full run is slow, so `scripts/audit` tests
only the mutants in code changed since the base branch:

```sh
mkdir -p target
git diff --merge-base origin/main > target/mutants.diff
cargo mutants --in-diff target/mutants.diff
```

- cargo-mutants has no minimum score: it exits non-zero when any mutant in
  the change is missed or times out, so the bar is 100% of the changed
  code. That's stricter than the 80% coverage bar, and workable because a
  change has few mutants and a mutant that can't be caught can be
  excluded by name (see below).
- `--merge-base` diffs the working tree against the point the branch left
  `origin/main`, so changes made on the base branch since don't count.
  Replace `origin/main` with the project's base branch, and fetch it first.
- Results go in `mutants.out/`; add `/mutants.out*` to `.gitignore`.
- Install it with `cargo install --locked cargo-mutants@27.1.0`, the
  version this guide was checked with.

cargo-mutants prints each missed mutant with the change it made:

```text
MISSED   src/lib.rs:10:15: replace > with >= in shipping in 0s build + 0s test
5 mutants tested in 3s: 1 missed, 4 caught
```

Read it as a missing test: here, no test passes a weight of exactly 5, so
the boundary isn't pinned down. Write the test that fails on the mutant,
not one that just runs the line. `mutants.out/diff/` holds each mutant's
diff. If a mutant can't change behavior, exclude it by name in the
project's `.cargo/mutants.toml`, with the reason, rather than writing a
test that contorts the code. A mutant that changes behavior only for an
input callers don't pass yet still changes behavior: that input is the
missing test, so write it, never exclude the mutant:

```toml
# Mutants that can't change behavior, each with the reason.
exclude_re = [
  # Debug output only, which no caller reads.
  "replace <impl Debug for Parcel>::fmt",
]
```

### Testing

[Cargo](https://doc.rust-lang.org/cargo/commands/cargo-test.html) runs the
tests, in `tests/` files named for the module, `tests/price.rs` for
`src/price.rs`. Checked with Cargo 1.100.0, and the script with Bash
5.2.37, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
cargo test --offline --test price                    # one test file
cargo test --offline --tests -- --exact heavy_parcel # one test, by name
cargo test --offline --lib -- price::                # a module's unit tests
cargo test --offline -p app --tests                  # a package's tests
cargo test --offline --test price --no-run           # build only
cargo test --offline --tests -- --list               # list the tests
```

- `src/price.rs` stands for `tests/price.rs`; its unit tests use a path filter.
- `--test price` builds only that test binary, and `--no-run` stops there.
  `target/` keeps the builds.
- `--exact` matches the whole name, or `price` also runs `price_tests`. A
  unit test's name starts with its module path: `price::tests::doubles`.
- A name that matches no test is not an error: Cargo prints `running 0
  tests` and exits 0. A failing test or build exits 101. The script lists
  the tests first, and exits 2 for each name it can't place, naming it,
  before it runs anything:
  ```bash
  listed=$(cargo test --offline -q "${targets[@]}" -- --list)
  for name in "${names[@]}"; do
    grep -qx -- "${name}: test" <<<"${listed}" || {
      echo "unknown test: ${name}" >&2
      status=2
    }
  done
  ((status == 0)) || exit 2
  ```
- The default output has a `test <name> ... ok` or `FAILED` line for each
  test, and a failing test's panic message in full.
- `--offline` stops a run fetching crates. `--tests` leaves out the doc
  tests, which `cargo test --doc` runs. Only `target/` is written, as for
  the gate; coverage builds in its own directory.

### Architecture

The build enforces the layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks, so no
extra tool is needed. Make each layer its own crate in a Cargo workspace. A
crate can use only the crates its `Cargo.toml` lists, so a core that uses an
edge fails to compile, and Cargo rejects any dependency cycle between
crates.

The workspace's root `Cargo.toml` lists the layer crates:

```toml
[workspace]
members = ["crates/*"]
resolver = "3"
```

Each edge lists the core, and the core lists no other crate of the project.
The crate names are examples: replace them with the layers in the project's
`design.md`. `crates/app-adapters/Cargo.toml`:

```toml
[package]
name = "app-adapters"
version = "0.1.0"
edition = "2024"

[dependencies]
app-core = { path = "../app-core" }
```

The build breaks on a breach. A `use app_adapters::...` in `app-core` fails
with `cannot find module or crate`, and adding `app-adapters` to the core's
`[dependencies]` fails with `cyclic package dependency`:

```sh
cargo build --workspace
```

The binary crate that wires the parts lists every layer. With the rules in
each crate's `[dependencies]`, a change there is the only way to break them,
so review each one.

A crate's entry points are the `pub` items in its root, `src/lib.rs`.
Declare its other modules without `pub`, such as `mod store;` for
`src/store.rs`, and re-export what callers need with `pub use`. The crate's
own modules can use each other, but an edge that names a private module,
such as `app_core::store::names()`, fails with ``module `store` is
private``.

The crate's tests use the entry points too. Put them in its `tests/`
directory, such as `crates/app-core/tests/greeting.rs`. Each file there
builds as a separate crate, so it sees only what the edges see, and fails
the same way. `cargo build` skips the tests, so build them too:

```sh
cargo build --workspace --all-targets
```

A `#[cfg(test)]` module inside `src/` can reach the crate's private items,
and the compiler can't stop it. Only tests in `tests/` are held to the
entry points, so test a crate's behavior from there.

## Sources

- [The Cargo book: cargo test](https://doc.rust-lang.org/cargo/commands/cargo-test.html)
- [The rustc book: tests](https://doc.rust-lang.org/rustc/tests/index.html)
- [cargo-mutants: testing code changed in a diff](https://mutants.rs/in-diff.html)
- [cargo-mutants: exit codes](https://mutants.rs/exit-codes.html)
- [cargo-mutants: filtering mutants by name](https://mutants.rs/filter_mutants.html)
- [cargo-mutants: the mutants.out directory](https://mutants.rs/mutants-out.html)
