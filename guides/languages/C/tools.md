# C Tools

The free/open source tools that lint, format and check C code, and how to run
them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [GCC](https://gcc.gnu.org/) | GPLv3 | Linting, Auditing, Code quality, Testing | Compiling C, and linting through its warning flags; static analysis with `-fanalyzer`, sanitizers, and coverage with gcov; building the test programs |
| [Cppcheck](https://cppcheck.sourceforge.io/) | GPL-3.0-or-later | Auditing, Code quality | Finding undefined behavior, leaks and unused functions |
| [Flawfinder](https://dwheeler.com/flawfinder/) | GPL-2.0-or-later | Auditing | Flagging calls to risky C library functions |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [gcovr](https://gcovr.com/) | BSD-3-Clause | Code quality | Summarizing gcov coverage |
| [Mull](https://mull-project.com/) | Apache-2.0 | Code quality | Mutation testing |

## Config files

Copy these files to the same paths in the repository. Every config shown
below is the full contents of one of these files.

| File | Read by |
| --- | --- |
| [.editorconfig](.editorconfig) | Every editor with EditorConfig support; CLion; Visual Studio and VS Code (C/C++ extension) |
| [.jscpd.json](.jscpd.json) | jscpd |
| [.opengrep/c.yaml](.opengrep/c.yaml) | Opengrep |
| [gcovr.cfg](gcovr.cfg) | gcovr |
| [mull.yml](mull.yml) | Mull |

## Compiler warnings

Compiler warnings are the lint gate. Code must build with **no warnings**
using at least these flags:

```sh
gcc -std=c99 -Wall -Wextra -Wvla
```

- `-Wextra` turns on `-Wimplicit-fallthrough`, which enforces the
  [`fallthrough` rule](coding-style.md#switch).
- `-Wvla` enforces the [no variable-length arrays](coding-style.md#language-usage) rule.

## Auditing

### Security analysis

Build with GCC's static analyzer in a separate CI job. It follows paths
within and between functions, and reports leaks, double frees, use after free
and NULL dereferences. It's slower than a normal build, so it doesn't run on
every local compile.

```sh
gcc -std=c99 -Wall -Wextra -Wvla -fanalyzer -c file.c
```

Run Cppcheck over the whole source tree. It finds undefined behavior,
out-of-bounds access and leaks that the compiler doesn't warn about.

```sh
cppcheck --std=c99 --enable=warning,portability --inline-suppr \
    --error-exitcode=1 -I include src
```

Run Flawfinder to flag calls to C library functions with a history of misuse,
such as `strcpy()` and `sprintf()` (see the
[buffer and string rules](idioms.md#buffers-and-strings)). Review every hit at
level 3 or above.

```sh
flawfinder --minlevel=3 --error-level=3 src
```

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

Run the test suite under AddressSanitizer and UndefinedBehaviorSanitizer. They
catch out-of-bounds access, use after free and
[undefined behavior](idioms.md#undefined-behavior) at the moment it happens,
on paths static analysis can miss.

```sh
gcc -std=c99 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
    -fno-omit-frame-pointer -o tests tests.c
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
jscpd --format c --formats-exts "c:h" --min-tokens 50 --exit-code 1 src
```

jscpd's `c` format reads only `.c` files. `--formats-exts` adds `.h`
headers to it, so they're checked against each other and the `.c` files.

### Dead code

`-Wall` turns on `-Wunused-function`, `-Wunused-variable` and
`-Wunused-but-set-variable`, and `-Wextra` adds `-Wunused-parameter`. They
find unused code within one file.

Cppcheck's `unusedFunction` check finds non-static functions that nothing
calls. It needs the whole program in a single run:

```sh
cppcheck --std=c99 --enable=unusedFunction --error-exitcode=1 -I include src
```

### Coverage

Build the tests with `--coverage`, run them, then summarize the result with
gcovr. Coverage shows which lines the tests never run. Use it to find
untested error paths, and question any change that lowers it. Run gcovr from
the repository root, where it reads [gcovr.cfg](gcovr.cfg).

```sh
gcc -std=c99 --coverage -o tests tests.c
./tests
gcovr
```

### Mutation testing

Mull makes small changes to the code, such as turning `>` into `>=`, and
runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
[mull.yml](mull.yml) limits it to the lines changed since the base branch.
Set `gitDiffRef` there to the project's base branch. Mull runs
`git diff origin/main` as it compiles, which also counts changes made on
the base branch since the branch began, so fetch and rebase first.

Mull is a Clang plugin, so this build uses Clang, not GCC. Install the
plugin for the Clang you build with, such as `mull-19` for `clang-19`.
Compile every file with the plugin, the tests too, so that `static inline`
functions in headers are mutated where the tests use them; `mull.yml`
keeps the tests themselves from being mutated. Compile one file per
command, because `-grecord-command-line` breaks when one command compiles
several. Then `mull-runner` runs the tests against every mutant:

```sh
mkdir -p build-mull
for f in src/*.c tests.c; do
    clang-19 -std=c99 -g -grecord-command-line \
        -fpass-plugin=/usr/lib/mull-ir-frontend-19 \
        -c "$f" -o "build-mull/$(basename "$f" .c).o"
done
clang-19 -o build-mull/tests build-mull/*.o
mull-runner --mutation-score-threshold 80 build-mull/tests
```

- `mull-runner` exits non-zero when the mutation score, the share of
  mutants the tests kill, is under 80%. That's the same bar as coverage.
  Some mutants can't be killed, because they don't change what the code
  does, so Mull's default of 100% is rarely reachable; 80% leaves room for
  them and still fails a change whose tests check little.
- With no changed lines there are no mutants, and `mull-runner` exits
  zero.
- A test fails by exiting non-zero, so any test framework works.
- On macOS, install Mull with Homebrew (`mull-project/mull/mull@19`) and
  build with that LLVM's `clang`: Apple's Clang can't load the plugin,
  which is in `/opt/homebrew/lib`.
- This guide was checked with Mull 0.37.0, which has plugins for LLVM 16
  to 23.

Mull prints each survivor as a compiler warning at the code it changed:

```text
[info] Survived mutants (1/2):
src/price.c:13:16: warning: Survived: Replaced > with >= [cxx_gt_to_ge]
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
each module, such as `price_tests` for `src/price.c`. A program holds a
table of test names and functions, and runs the tests named on its command
line, or every test when given none. This subsection was checked with
GCC 14.2.0, CMake 3.31.6 and Cppcheck 2.17.1, and its script with Bash
5.2.37, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
cmake --build build --target price_tests     # build only this program
build/price_tests                            # run one test program
build/price_tests heavy_parcel               # run one test by name
build/price_tests light_parcel heavy_parcel  # run several, in that order
build/price_tests --list                     # list its tests, one per line
```

- C has no convention that pairs a source file with its tests, so a source
  file can't stand for them. Name the program after the module, and run
  that program. For several modules, name several programs.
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
  tests here writes no `.gcda` files for the gate to read.
- The Coverage and Mutation testing commands above build one `tests.c` as
  `tests`. With several programs, build and run each the same way.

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

```c
#ifndef RUNNER_H
#define RUNNER_H

#include <stddef.h>
#include <stdio.h>

struct test {
	const char *name;
	int (*run)(void); /* returns 0 when the test passes */
};

/* Fails the test, with the line and both values, unless they're equal. */
#define EXPECT_EQ(want, got)                                          \
	do {                                                          \
		long want_ = (want);                                  \
		long got_ = (got);                                    \
		if (want_ != got_) {                                  \
			fprintf(stderr, "%s:%d: want %ld, got %ld\n", \
				__FILE__, __LINE__, want_, got_);     \
			return 1;                                     \
		}                                                     \
	} while (0)

/*
 * Runs the named tests, or every test with no names, and returns the exit
 * status: 0 when all pass, 1 when one fails, 2 for a name it doesn't know.
 * `--list` prints the names instead.
 */
int run_tests(const struct test *tests, size_t n, int argc, char **argv);

#endif
```

`tests/runner.c`:

```c
#include "runner.h"

#include <stdio.h>
#include <string.h>

static const struct test *find(const struct test *tests, size_t n,
			       const char *name)
{
	size_t i;

	for (i = 0; i < n; i++) {
		if (strcmp(tests[i].name, name) == 0)
			return &tests[i];
	}
	return NULL;
}

static int run_one(const struct test *t)
{
	if (t->run() == 0) {
		printf("ok %s\n", t->name);
		return 0;
	}
	fprintf(stderr, "FAIL %s\n", t->name);
	return 1;
}

int run_tests(const struct test *tests, size_t n, int argc, char **argv)
{
	int failed = 0;
	int unknown = 0;
	int i;
	size_t t;

	if (argc == 2 && strcmp(argv[1], "--list") == 0) {
		for (t = 0; t < n; t++)
			puts(tests[t].name);
		return 0;
	}
	for (i = 1; i < argc; i++) {
		if (!find(tests, n, argv[i])) {
			fprintf(stderr, "unknown test: %s\n", argv[i]);
			unknown = 1;
		}
	}
	if (unknown)
		return 2;
	for (t = 0; argc == 1 && t < n; t++)
		failed |= run_one(&tests[t]);
	for (i = 1; i < argc; i++)
		failed |= run_one(find(tests, n, argv[i]));
	return failed;
}
```

`tests/price_tests.c`, which tests `price_shipping()` in `src/price.c`: it
returns 500 for a weight over 5, and 200 otherwise. `parse_tests.c` has the
same shape:

```c
#include "price.h"
#include "runner.h"

static int test_light_parcel(void)
{
	EXPECT_EQ(200, price_shipping(1));
	return 0;
}

static int test_heavy_parcel(void)
{
	EXPECT_EQ(500, price_shipping(9));
	return 0;
}

static int test_five_kilos_is_light(void)
{
	EXPECT_EQ(200, price_shipping(5));
	return 0;
}

int main(int argc, char **argv)
{
	static const struct test tests[] = {
		{"light_parcel", test_light_parcel},
		{"heavy_parcel", test_heavy_parcel},
		{"five_kilos_is_light", test_five_kilos_is_light},
	};

	return run_tests(tests, sizeof(tests) / sizeof(tests[0]), argc, argv);
}
```

The targets, in the `CMakeLists.txt` that holds the `app_core` library and
the `app_warnings` target from the
[CMake guide](../../build/CMake/idioms.md#warnings):

```cmake
foreach(program IN ITEMS price_tests parse_tests)
    add_executable(${program} tests/${program}.c tests/runner.c)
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
add_library(app_adapters STATIC src/console.c)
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
add_library(app_core STATIC src/core.c src/internal/parse.c)
target_include_directories(
    app_core
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include"
    PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src"
)

add_executable(app_core_tests tests/core_test.c)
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
