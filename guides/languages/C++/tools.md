# C++ Tools

The free/open source tools that lint, format and check C++ code, and how to run
them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [clang-format](https://clang.llvm.org/docs/ClangFormat.html) | Apache-2.0 with LLVM exception | Formatting | Formatting, applied automatically |
| [clang-tidy](https://clang.llvm.org/extra/clang-tidy/) | Apache-2.0 with LLVM exception | Linting | Linting naming, modernization and bug-prone patterns |
| [Bear](https://github.com/rizsotto/Bear) | GPL-3.0-or-later | Linting | Recording a Make build's compile commands for clang-tidy |
| [Clang](https://clang.llvm.org/) | Apache-2.0 with LLVM exception | Linting, Auditing, Code quality, Testing | Compiling, and linting through its warning flags; sanitizers, and coverage with llvm-cov; building the test programs |
| [Clang Static Analyzer](https://clang-analyzer.llvm.org/) | Apache-2.0 with LLVM exception | Auditing | Finding leaks, null dereferences and API misuse along every code path |
| [Cppcheck](https://cppcheck.sourceforge.io/) | GPL-3.0-or-later | Auditing, Code quality | Finding undefined behavior, leaks and unused functions |
| [Flawfinder](https://dwheeler.com/flawfinder/) | GPL-2.0-or-later | Auditing | Flagging calls to risky C library functions |
| [Infer](https://fbinfer.com/) | MIT | Auditing | Inter-procedural analysis for null dereferences, leaks and data races |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [Mull](https://mull-project.com/) | Apache-2.0 | Code quality | Mutation testing |

## Config files

Copy these files to the same paths in the repository. Every config shown
below is the full contents of one of these files.

| File | Read by |
| --- | --- |
| [.editorconfig](.editorconfig) | Every editor with EditorConfig support; CLion; Visual Studio and VS Code (C/C++ extension) |
| [.clang-format](.clang-format) | clang-format, and CLion and Visual Studio when set to use it |
| [.clang-tidy](.clang-tidy) | clang-tidy |
| [.inferconfig](.inferconfig) | Infer |
| [.jscpd.json](.jscpd.json) | jscpd |
| [.opengrep/cpp.yaml](.opengrep/cpp.yaml) | Opengrep |
| [mull.yml](mull.yml) | Mull |

## Formatting

Commit this `.clang-format` at the repository root, and run clang-format on
every changed file before committing. A formatter ends layout debates and
keeps diffs free of whitespace noise.

```yaml
---
Language: Cpp
BasedOnStyle: Google
DerivePointerAlignment: false
IncludeBlocks: Preserve
PointerAlignment: Right
```

`IncludeBlocks: Preserve` sorts includes within each group and keeps the
groups as written. clang-format can't tell other libraries' headers from this
project's, so it would merge those two
[include groups](coding-style.md#include-order).

Check every file in CI. `--dry-run --Werror` prints each change clang-format
would make, and exits non-zero if there is one:

```sh
clang-format --dry-run --Werror $(git ls-files '*.cc' '*.h')
```

To format the files in place, run it with `-i`:

```sh
clang-format -i $(git ls-files '*.cc' '*.h')
```

## Linting

Commit this `.clang-tidy` at the repository root. Code must pass it with no
warnings.

```yaml
---
Checks: >
  bugprone-*,
  cppcoreguidelines-*,
  google-*,
  misc-*,
  modernize-*,
  performance-*,
  readability-*,
  -bugprone-easily-swappable-parameters,
  -google-readability-todo,
  -modernize-use-trailing-return-type,
  -performance-enum-size,
  -readability-identifier-length
WarningsAsErrors: "*"
CheckOptions:
  readability-identifier-naming.ClassCase: CamelCase
  readability-identifier-naming.StructCase: CamelCase
  readability-identifier-naming.EnumCase: CamelCase
  readability-identifier-naming.FunctionCase: CamelCase
  readability-identifier-naming.MethodCase: CamelCase
  readability-identifier-naming.VariableCase: lower_case
  readability-identifier-naming.ParameterCase: lower_case
  readability-identifier-naming.PrivateMemberSuffix: _
  readability-identifier-naming.ProtectedMemberSuffix: _
  readability-identifier-naming.NamespaceCase: lower_case
  readability-identifier-naming.ConstexprVariableCase: CamelCase
  readability-identifier-naming.ConstexprVariablePrefix: k
  readability-identifier-naming.GlobalConstantCase: CamelCase
  readability-identifier-naming.GlobalConstantPrefix: k
  readability-identifier-naming.StaticConstantCase: CamelCase
  readability-identifier-naming.StaticConstantPrefix: k
  readability-identifier-naming.EnumConstantCase: CamelCase
  readability-identifier-naming.EnumConstantPrefix: k
  readability-identifier-naming.MacroDefinitionCase: UPPER_CASE
  readability-identifier-naming.MacroDefinitionIgnoredRegexp: ^[A-Z0-9_]+_$
  readability-implicit-bool-conversion.AllowPointerConditions: true
```

- The disabled checks conflict with rules in this guide: TODO format,
  ordinary return types, short local names and `int` as the default integer.
  `MacroDefinitionIgnoredRegexp` lets include guards end in `_`.
  `AllowPointerConditions` permits the
  [`if (ptr)`](coding-style.md#statements-and-expressions) form.
- Suppress a warning only on the line that needs it, with
  `// NOLINT(check-name)` and a reason. A bare `NOLINT` hides every check,
  including ones nobody meant to silence.

clang-tidy reads each file's compile flags from a compilation database,
`compile_commands.json`. CMake writes one into the build directory when
`CMAKE_EXPORT_COMPILE_COMMANDS` is on. Then run clang-tidy on every source
file. `WarningsAsErrors` makes it exit non-zero on any warning:

```sh
cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
clang-tidy -p build $(git ls-files '*.cc')
```

For a Make build, [Bear](https://github.com/rizsotto/Bear) writes the
database while it runs the build:

```sh
mkdir -p build
bear --output build/compile_commands.json -- make
```

## Compiler warnings

Code must build with **no warnings** using at least these flags:

```sh
clang++ -std=c++20 -Wall -Wextra -Wpedantic -Wconversion -Wshadow \
    -Wold-style-cast -Wnon-virtual-dtor -Woverloaded-virtual -Wdocumentation
```

- `-Wold-style-cast` enforces the [no C-style casts](coding-style.md#casts) rule.
- `-Wdocumentation` checks [API comments](coding-style.md#api-documentation) against the
  declarations they describe.

## Auditing

### Security analysis

Run the Clang Static Analyzer over the whole build with `scan-build`. It
follows paths across functions, and finds leaks, null dereferences and
use-after-move bugs that per-file checks miss.

```sh
scan-build --status-bugs make
```

Run Cppcheck over the whole source tree. It finds undefined behavior,
out-of-bounds access and leaks that the compiler doesn't warn about.

```sh
cppcheck --std=c++20 --enable=warning,portability --inline-suppr \
    --error-exitcode=1 -I include src
```

Run Flawfinder to flag calls to C library functions with a history of misuse,
such as `strcpy()` and `sprintf()`. Review every hit at level 3 or above.

```sh
flawfinder --minlevel=3 --error-level=3 src
```

Infer adds deeper inter-procedural analysis for null dereferences, resource
leaks and data races. Run it in CI on large code bases, where bugs cross many
functions. It reads this `.inferconfig` from the repository root, which makes
it fail on any issue it finds:

```json
{
  "fail-on-issue": true
}
```

```sh
infer run -- make
```

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Run the test suite under AddressSanitizer and UndefinedBehaviorSanitizer, and
the concurrent tests under ThreadSanitizer in a separate build. They catch
out-of-bounds access, use after free,
[undefined behavior](idioms.md#integers-and-undefined-behavior) and data
races at the moment they happen, on paths static analysis can miss.

```sh
clang++ -std=c++20 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
    -fno-omit-frame-pointer -o tests tests.cpp
clang++ -std=c++20 -g -fsanitize=thread -o tests-tsan tests.cpp
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads Conan's `conan.lock` and checks every pinned
version against the OSV database.

```sh
osv-scanner scan source -r .
```

OSV-Scanner doesn't read vcpkg manifests, and no maintained FOSS tool maps
vendored sources to known vulnerabilities. Record the version of every
vendored library, and follow its security advisories.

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
lizard -l cpp -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format cpp --formats-exts "cpp:h,hh,hpp" --min-tokens 50 \
    --exit-code 1 src
```

jscpd's `cpp` format reads `.cc`, `.cpp` and `.cxx` files, but no headers.
`--formats-exts` adds `.h`, `.hh` and `.hpp`, so headers are checked
against each other and the source files.

### Dead code

`-Wall` and `-Wextra` turn on Clang's `-Wunused-*` warnings for unused
variables, parameters, functions and private fields. Add
`-Wunused-member-function` and `-Wunused-template`, which `-Wall` leaves out.
They find unused code within one file.

Cppcheck's `unusedFunction` check finds functions that nothing calls across
the whole program. It needs every source file in a single run:

```sh
cppcheck --std=c++20 --enable=unusedFunction --error-exitcode=1 \
    -I include src
```

### Coverage

Build the tests with Clang's source-based coverage, run them, then report with
llvm-cov. Coverage shows which lines the tests never run. Use it to find
untested error paths, and question any change that lowers it.

```sh
clang++ -std=c++20 -fprofile-instr-generate -fcoverage-mapping \
    -o tests tests.cpp
LLVM_PROFILE_FILE=tests.profraw ./tests
llvm-profdata merge -sparse tests.profraw -o tests.profdata
llvm-cov report ./tests -instr-profile=tests.profdata
```

### Mutation testing

Mull makes small changes to the code, such as turning `>` into `>=`, and
runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
[mull.yml](mull.yml) limits it to the lines changed since the base branch.
Set `gitDiffRef` there to the project's base branch. Mull runs
`git diff origin/main` as it compiles, which also counts changes made on
the base branch since the branch began, so fetch and rebase first.

Mull is a Clang plugin: install the plugin for the Clang you build with,
such as `mull-19` for `clang++-19`. Compile every file with the plugin,
the tests too, so that templates and inline functions in headers are
mutated where the tests instantiate them; `mull.yml` keeps the tests
themselves from being mutated. Compile one file per command, because
`-grecord-command-line` breaks when one command compiles several. Then
`mull-runner` runs the tests against every mutant:

```sh
mkdir -p build-mull
for f in src/*.cpp tests.cpp; do
    clang++-19 -std=c++20 -g -grecord-command-line \
        -fpass-plugin=/usr/lib/mull-ir-frontend-19 \
        -c "$f" -o "build-mull/$(basename "$f" .cpp).o"
done
clang++-19 -o build-mull/tests build-mull/*.o
mull-runner --mutation-score-threshold 80 build-mull/tests
```

- `mull-runner` exits non-zero when the mutation score, the share of
  mutants the tests kill, is under 80%. That's the same bar as coverage.
  Some mutants can't be killed, because they don't change what the code
  does, so Mull's default of 100% is rarely reachable; 80% leaves room for
  them and still fails a change whose tests check little.
- With no changed lines there are no mutants, and `mull-runner` exits
  zero.
- A test fails by exiting non-zero, so any test framework works, such as
  GoogleTest or Catch2.
- On macOS, install Mull with Homebrew (`mull-project/mull/mull@19`) and
  build with that LLVM's `clang++`: Apple's Clang can't load the plugin,
  which is in `/opt/homebrew/lib`.
- This guide was checked with Mull 0.37.0, which has plugins for LLVM 16
  to 23.

Mull prints each survivor as a compiler warning at the code it changed:

```text
[info] Survived mutants (1/2):
src/price.hpp:9:16: warning: Survived: Replaced > with >= [cxx_gt_to_ge]
    if (weight > 5) {
               ^
[info] Mutation score: 50%
```

Read it as a missing test: here, no test passes a weight of exactly 5, so
the boundary isn't pinned down. Write the test that fails on the mutant,
not one that just runs the line. If a mutant can't change behavior, put
`// mull-ignore-next: cxx_gt_to_ge` above the line, with the reason,
rather than writing a test that contorts the code.

### Testing

The tests are test programs the project builds, with no framework: one for
each module, such as `price_tests` for `src/price.cc`. A program holds a
table of test names and functions, and runs the tests named on its command
line, or every test when given none. This subsection was checked with
Clang 19.1.7, CMake 3.31.6, clang-format and clang-tidy 19.1.7 and
Cppcheck 2.17.1, and its script with Bash 5.2.37, shfmt 3.8.0 and
ShellCheck 0.10.0.

```sh
cmake --build build --target price_tests     # build only this program
build/price_tests                            # run one test program
build/price_tests heavy_parcel               # run one test by name
build/price_tests light_parcel heavy_parcel  # run several, in that order
build/price_tests --list                     # list its tests, one per line
```

- C++ has no convention that pairs a source file with its tests, so a
  source file can't stand for them. Name the program after the module, and
  run that program. For several modules, name several programs.
- The `cmake --build` line builds the program and the library it links,
  and only what changed, in `build/`.
- A program checks every name before it runs any. For one it doesn't
  know, it prints `unknown test: <name>` to standard error, runs nothing
  and exits 2, even when the other names are good. A failing test exits 1,
  so 2 is always a name that matches no test.
- A program that doesn't build exits 3, never 1: `scripts/test-one`
  shows the build's output and says the program didn't build. A test
  that couldn't compile hasn't run, so it isn't red: finish the stub it
  calls, and run it again.
- The output is quiet already: `ok <name>` for each pass, and for each
  failure `FAIL <name>`, with the file, line and both values before it.
- The programs read and write no files, and need no network. Build
  coverage in its own directory, such as `build-cov`, so running the
  tests here writes no `.profraw` files for the gate to read.
- The Coverage and Mutation testing commands above build one `tests.cpp`
  as `tests`. With several programs, build and run each the same way.

`scripts/test-one` takes `<program>` to run a whole test program, and
`<program>:<test>` to run one test, giving each name only to its own
program. It exits 2, naming it, for a program the project doesn't build,
and passes on the programs' exit status. With no argument it lists every
test as `<program>:<test>`, from each program's `--list`. The names stay
the same when a project has one program.

An example for two programs, `price_tests` and `parse_tests`: a runner
that every program shares, the first program, its CMake targets and the
script.

`tests/runner.h`:

```cpp
// The part of a test program that every program shares.

#ifndef SHOP_TESTS_RUNNER_H_
#define SHOP_TESTS_RUNNER_H_

#include <source_location>
#include <span>
#include <vector>

namespace shop::testkit {

/// A test: its name, and the function that runs it and says if it passed.
struct Test {
  const char *name;
  bool (*run)();
};

/// Returns whether `want` equals `got`. When it doesn't, prints the file,
/// line and both values to standard error.
bool Expect(int want, int got,
            std::source_location where = std::source_location::current());

/// Runs the tests named in `args`, in that order, or every test when `args`
/// is empty, and returns the exit status: 0 when all pass, 1 when one fails,
/// 2 for a name that matches no test, before running any. `--list` prints
/// the names.
int RunTests(const std::vector<Test> &tests, std::span<char *const> args);

}  // namespace shop::testkit

#endif  // SHOP_TESTS_RUNNER_H_
```

`tests/runner.cc`:

```cpp
// The part of a test program that every program shares.

#include "runner.h"

#include <algorithm>
#include <iostream>
#include <source_location>
#include <span>
#include <string_view>
#include <vector>

namespace shop::testkit {
namespace {

const Test *Find(const std::vector<Test> &tests, std::string_view name) {
  const auto found = std::ranges::find_if(
      tests, [name](const Test &test) { return test.name == name; });
  return found == tests.end() ? nullptr : &*found;
}

bool RunOne(const Test &test) {
  if (test.run()) {
    std::cout << "ok " << test.name << '\n';
    return true;
  }
  std::cerr << "FAIL " << test.name << '\n';
  return false;
}

}  // namespace

bool Expect(int want, int got, std::source_location where) {
  if (want == got) {
    return true;
  }
  std::cerr << where.file_name() << ':' << where.line() << ": want " << want
            << ", got " << got << '\n';
  return false;
}

int RunTests(const std::vector<Test> &tests, std::span<char *const> args) {
  if (args.size() == 1 && std::string_view(args[0]) == "--list") {
    for (const Test &test : tests) {
      std::cout << test.name << '\n';
    }
    return 0;
  }
  bool known = true;
  for (const char *arg : args) {
    if (Find(tests, arg) == nullptr) {
      std::cerr << "unknown test: " << arg << '\n';
      known = false;
    }
  }
  if (!known) {
    return 2;
  }
  bool passed = true;
  if (args.empty()) {
    for (const Test &test : tests) {
      passed = RunOne(test) && passed;
    }
  }
  for (const char *arg : args) {
    passed = RunOne(*Find(tests, arg)) && passed;
  }
  return passed ? 0 : 1;
}

}  // namespace shop::testkit
```

`tests/price_tests.cc`, which tests `PriceShipping()` in `src/price.cc`: it
returns 500 cents for a weight over 5 kilograms, and 200 otherwise.
`parse_tests.cc` has the same shape:

```cpp
// Tests for price.h.

#include <cstddef>
#include <span>
#include <vector>

#include "price.h"
#include "runner.h"

namespace shop {
namespace {

constexpr int kLightCents = 200;
constexpr int kHeavyCents = 500;
constexpr int kHeaviestLightKilos = 5;

bool LightParcel() { return testkit::Expect(kLightCents, PriceShipping(1)); }

bool HeavyParcel() {
  return testkit::Expect(kHeavyCents, PriceShipping(kHeaviestLightKilos + 1));
}

bool HeaviestLightParcelIsLight() {
  return testkit::Expect(kLightCents, PriceShipping(kHeaviestLightKilos));
}

}  // namespace
}  // namespace shop

int main(int argc, char **argv) {
  const std::vector<shop::testkit::Test> tests = {
      {.name = "light_parcel", .run = shop::LightParcel},
      {.name = "heavy_parcel", .run = shop::HeavyParcel},
      {.name = "heaviest_light_parcel_is_light",
       .run = shop::HeaviestLightParcelIsLight},
  };
  const std::span<char *const> args(argv, static_cast<std::size_t>(argc));
  return shop::testkit::RunTests(tests, args.subspan(1));
}
```

The targets, in the `CMakeLists.txt` that holds the `app_core` library and
the `app_warnings` target from the
[CMake guide](../../build/CMake/idioms.md#warnings):

```cmake
foreach(program IN ITEMS price_tests parse_tests)
    add_executable(${program} tests/${program}.cc tests/runner.cc)
    target_include_directories(${program} PRIVATE tests)
    target_link_libraries(
        ${program}
        PRIVATE app_core $<BUILD_INTERFACE:app_warnings>
    )
    add_test(NAME ${program} COMMAND ${program})
endforeach()
```

`scripts/test-one`:

```bash
#!/usr/bin/env bash
#
# Run only the tests given, while you work: `<program>` runs a whole test
# program, `<program>:<test>` one test. The gate runs every test before
# each commit.

set -euo pipefail

# Every test program the project builds, as its CMake target.
readonly PROGRAMS=(price_tests parse_tests)

# Builds one test program, incrementally. One that doesn't build hasn't
# run, so it isn't red: it shows the build's output, says so and returns
# 3.
build() {
  local output
  if output="$(cmake -S . -B build 2>&1 \
    && cmake --build build --target "$1" 2>&1)"; then
    return 0
  fi
  printf '%s\n' "${output}" >&2
  echo "test-one: $1 didn't build, so this isn't red: finish the stub" \
    "its tests call" >&2
  return 3
}

is_program() {
  local program
  for program in "${PROGRAMS[@]}"; do
    if [[ ${program} == "$1" ]]; then
      return 0
    fi
  done
  return 1
}

# Runs the tests the arguments name for one program: all of them when an
# argument is its bare name, none when no argument is for it.
run_program() {
  local program=$1 arg whole=0
  local -a names=()
  shift
  for arg in "$@"; do
    if [[ ${arg} == "${program}" ]]; then
      whole=1
    elif [[ ${arg} == "${program}:"* ]]; then
      names+=("${arg#*:}")
    fi
  done
  if ((whole)); then
    names=()
  elif ((${#names[@]} == 0)); then
    return 0
  fi
  build "${program}" || return 3
  "build/${program}" "${names[@]}"
}

main() {
  cd -- "$(git rev-parse --show-toplevel)"
  local arg program status=0 rc
  for arg in "$@"; do
    if ! is_program "${arg%%:*}"; then
      echo "unknown test program: ${arg%%:*}" >&2
      return 2
    fi
  done
  for program in "${PROGRAMS[@]}"; do
    if (($# == 0)); then
      build "${program}"
      "build/${program}" --list | sed "s/^/${program}:/"
      continue
    fi
    rc=0
    run_program "${program}" "$@" || rc=$?
    if ((rc > status)); then
      status=${rc}
    fi
  done
  return "${status}"
}

main "$@"
```

### Architecture

The build enforces the layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks, so no
extra tool is needed. With [CMake](../../build/CMake/idioms.md), make each layer its
own library target with its own include directory. A source file finds only
the headers of its own target and of the targets it links, so a core file
that includes an edge's header fails to compile. Never include another
layer's header by a relative path, or add include directories with the
directory-wide `include_directories()`: both get around the check.

Each layer's `CMakeLists.txt` declares its target, its headers and the
layers it may use. The target names are examples: replace them with the
layers in the project's `design.md`. `adapters/CMakeLists.txt`:

```cmake
add_library(app_adapters STATIC src/console.cc)
target_include_directories(
    app_adapters
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include"
)
target_link_libraries(app_adapters PUBLIC app_core)
```

The core's target links no other layer. CMake allows a cycle between static
libraries, so a core that links an edge would still build. Check for it at
the end of the top-level `CMakeLists.txt`, after the `add_subdirectory()`
calls:

```cmake
# CMake allows a cycle between static libraries, so check that the core
# links no edge.
get_target_property(app_core_links app_core LINK_LIBRARIES)
foreach(edge IN ITEMS app_adapters app_cli)
    if(edge IN_LIST app_core_links)
        message(FATAL_ERROR "app_core must not link ${edge}")
    endif()
endforeach()
```

A breach fails the build. The check names the edge the core links, and the
compiler names the header it can't find:

```sh
cmake -S . -B build
cmake --build build
```

Each layer's entry points are the headers in its `include` directory. Keep its
other headers under `src`, such as `src/internal/parse.h`, and add `src` as a
`PRIVATE` include directory, so only the layer's own files find them. Build
its tests as a separate target that links the layer, so they see only the
entry points, as callers do. `core/CMakeLists.txt`:

```cmake
add_library(app_core STATIC src/core.cc src/internal/parse.cc)
target_include_directories(
    app_core
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include"
    PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src"
)

add_executable(app_core_tests tests/core_test.cc)
target_link_libraries(app_core_tests PRIVATE app_core)
add_test(NAME app_core_tests COMMAND app_core_tests)
```

The core's own files `#include "internal/parse.h"`. An edge or a core test
that does fails to compile, and the compiler names the header it can't find. A
public header includes only public headers, or its callers fail the same way.

The compiler looks for a quoted header in the including file's own folder
first, so a test's `"../src/internal/parse.h"` gets around all of this. Fail
`scripts/check` on any include path that climbs with `..`. A breach prints the
file, the line and the include:

```sh
if grep -rnE '#[[:space:]]*include[[:space:]]*["<][^">]*\.\./' \
    core adapters cli; then
  echo 'include headers through a target, not a relative path' >&2
  exit 1
fi
```

The build hides headers, not symbols: a file that declares a private function
itself still links, so review must catch that. When existing code needs a
private header, give that one target the layer's `src` directory, with a
comment naming the breach and how to fix it; the build can't exempt a single
include.

## Sources

- [CMake: building one target](https://cmake.org/cmake/help/latest/manual/cmake.1.html#build-a-project)
- [Mull setup and configuration](https://mull-project.com/getting-started/setup/)
- [Mull: diff-based mutations](https://mull-project.com/guides/diff-based-mutations/)
- [Mull: disable mutants with annotations](https://mull-project.com/guides/annotations/)
- [mull-runner reference](https://mull-project.com/reference/mull-runner/)
