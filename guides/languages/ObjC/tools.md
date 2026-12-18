# Objective-C Tools

The free/open source tools that lint, format and check Objective-C code, and
how to run them. They enforce the rules in [coding-style.md](coding-style.md)
and [idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [clang-format](https://clang.llvm.org/docs/ClangFormat.html) | Apache-2.0 with LLVM exception | Formatting | Formatting, applied automatically |
| [clang-tidy](https://clang.llvm.org/extra/clang-tidy/) | Apache-2.0 with LLVM exception | Linting | Linting naming and bug-prone patterns |
| [Bear](https://github.com/rizsotto/Bear) | GPL-3.0-or-later | Linting | Recording a Make build's compile commands for clang-tidy |
| [Clang Static Analyzer](https://clang-analyzer.llvm.org/) | Apache-2.0 with LLVM exception | Linting, Auditing, Code quality | Finding leaks, nil misuse and API misuse along every code path |
| [Clang](https://clang.llvm.org/) | Apache-2.0 with LLVM exception | Linting, Auditing, Code quality, Testing | Compiling, and linting through its warning flags; sanitizers, and coverage with llvm-cov; building the test programs |
| [Infer](https://fbinfer.com/) | MIT | Auditing | Inter-procedural analysis for nil dereferences, leaks and retain cycles |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |

## Config files

Copy these files to the same paths in the repository. Every config shown
below is the full contents of one of these files.

| File | Read by |
| --- | --- |
| [.editorconfig](.editorconfig) | Every editor with EditorConfig support, including Xcode; CLion |
| [.clang-format](.clang-format) | clang-format, and CLion when set to use it |
| [.clang-tidy](.clang-tidy) | clang-tidy |
| [.inferconfig](.inferconfig) | Infer |
| [.jscpd.json](.jscpd.json) | jscpd |

## Formatting

Commit this `.clang-format` at the repository root, and run clang-format on
every changed file before committing. A formatter ends layout debates and
keeps diffs free of whitespace noise.

```yaml
---
Language: Cpp
BasedOnStyle: Google
ColumnLimit: 100
DerivePointerAlignment: false
IncludeBlocks: Preserve
PointerAlignment: Right
---
Language: ObjC
BasedOnStyle: Google
ColumnLimit: 100
DerivePointerAlignment: false
PointerAlignment: Right
```

clang-format formats `.m` files and Objective-C headers with the `ObjC`
section, and plain C headers with the `Cpp` section. Without a `Cpp`
section, it refuses to format a header that holds only C.
`IncludeBlocks: Preserve` keeps the import groups as written, as Google's
Objective-C style already does.

Check every file in CI. `--dry-run --Werror` prints each change clang-format
would make, and exits non-zero if there is one:

```sh
clang-format --dry-run --Werror $(git ls-files '*.h' '*.m')
```

To format the files in place, run it with `-i`:

```sh
clang-format -i $(git ls-files '*.h' '*.m')
```

## Linting

Commit this `.clang-tidy` at the repository root. Code must pass it with no
warnings.

```yaml
---
Checks: >
  bugprone-*,
  clang-analyzer-*,
  google-objc-*,
  objc-*,
  readability-braces-around-statements,
  -bugprone-easily-swappable-parameters
WarningsAsErrors: "*"
```

- Suppress a warning only on the line that needs it, with
  `// NOLINT(check-name)` and a reason. A bare `NOLINT` hides every check,
  including ones nobody meant to silence.
- Run the static analyzer over the whole build with `scan-build`, for example
  `scan-build --status-bugs make`. It follows paths across functions, and
  finds bugs that per-file checks miss.

clang-tidy reads each file's compile flags from a compilation database,
`compile_commands.json`. CMake writes one into the build directory when
`CMAKE_EXPORT_COMPILE_COMMANDS` is on. Then run clang-tidy on every source
file. `WarningsAsErrors` makes it exit non-zero on any warning:

```sh
cmake -S . -B build -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
clang-tidy -p build $(git ls-files '*.m')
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
clang -fobjc-arc -Wall -Wextra -Wdocumentation -Wimplicit-retain-self \
    -Wnullable-to-nonnull-conversion
```

- `-fobjc-arc` turns on Automatic Reference Counting. All code uses ARC.
- `-Wimplicit-retain-self` flags blocks that capture `self` through an
  instance variable without saying so (see [idioms.md](idioms.md#blocks)).
- `-Wnullable-to-nonnull-conversion` enforces the
  [nullability annotations](coding-style.md#nullability).
- `-Wdocumentation` checks [API comments](coding-style.md#api-documentation) against the
  declarations they describe.

## Auditing

### Security analysis

The Clang Static Analyzer is the main security check (see
[Linting](#linting)). It fails the build on any finding when run with
`--status-bugs`:

```sh
scan-build --status-bugs make
```

Infer adds deeper inter-procedural analysis for nil dereferences, resource
leaks and retain cycles. Run it in CI on large code bases, where bugs cross
many methods. It reads this `.inferconfig` from the repository root, which
makes it fail on any issue it finds:

```json
{
  "fail-on-issue": true
}
```

```sh
infer run -- make
```

Opengrep doesn't support Objective-C, so the Clang Static Analyzer and Infer
are the security analysis for Objective-C code.

Run the test suite under AddressSanitizer and UndefinedBehaviorSanitizer, and
the concurrent tests under ThreadSanitizer in a separate build. They catch
out-of-bounds access, use after free, undefined behavior and data races at
the moment they happen, on paths static analysis can miss.

```sh
clang -fobjc-arc -g -fsanitize=address,undefined -fno-sanitize-recover=all \
    -fno-omit-frame-pointer -framework Foundation -o tests tests.m
clang -fobjc-arc -g -fsanitize=thread -framework Foundation \
    -o tests-tsan tests.m
```

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads Swift Package Manager's `Package.resolved`
(OSV-Scanner 2.4 or later) and checks every pinned version against the OSV
database.

```sh
osv-scanner scan source -r .
```

OSV-Scanner doesn't document support for CocoaPods' `Podfile.lock`, and no
other maintained FOSS tool audits it. Prefer Swift Package Manager for new
dependencies. For each pod you keep, record its version and follow its
security advisories.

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
lizard -l objectivec -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format objectivec --formats-exts "objectivec:h" --min-tokens 50 \
    --exit-code 1 src
```

jscpd's `objectivec` format reads only `.m` and `.mm` files.
`--formats-exts` adds `.h` headers to it, so they're checked against each
other and the `.m` files.

### Dead code

`-Wall` and `-Wextra` turn on Clang's `-Wunused-*` warnings for unused
variables, parameters and functions, and the static analyzer reports dead
stores. They find unused code within one file.

No maintained FOSS tool finds unused Objective-C methods across a whole
program. A method can be called by name at run time, so no tool can prove it
unused. Review public headers for methods nothing calls.

### Coverage

Build the tests with Clang's source-based coverage, run them, then report with
llvm-cov. Coverage shows which lines the tests never run. Use it to find
untested error paths, and question any change that lowers it.

```sh
clang -fobjc-arc -fprofile-instr-generate -fcoverage-mapping \
    -framework Foundation -o tests tests.m
LLVM_PROFILE_FILE=tests.profraw ./tests
llvm-profdata merge -sparse tests.profraw -o tests.profdata
llvm-cov report ./tests -instr-profile=tests.profdata
```

### Mutation testing

No maintained free tool mutates Objective-C methods. Mull, the mutation
tester for C and C++, is a Clang plugin and compiles `.m` files, but it
mutates only the plain C functions in them: checked with Mull 0.37.0, a
method gets no mutants. A tool that mutates only the C functions would
report a high score for code it never tested, so `scripts/audit` runs no
mutation testing.

Rely instead on the test reviewer, which checks that the tests pin down
the behavior, and on [coverage](#coverage) to find code no test runs. A
new test shows it can fail by failing on its assertion before the code it
tests is written, as the test-driven development skill says. Don't break
working code by hand to see a test fail: when one passes at once, read
the code that makes it pass.

### Testing

The tests are test programs the project builds, with no framework: one for
each module, such as `price_tests` for `src/ABCPrice.m`. A program holds a
table of test names and blocks, and runs the tests named on its command
line, or every test when given none. Checked with Apple Clang 21.0.0 and
CMake 4.4.4 on macOS, clang-format and clang-tidy 19.1.7 on Linux without
ARC, with `clang-analyzer-osx.cocoa.Dealloc` and `-Wincomplete-implementation`
off, and the script with Bash 5.3.20, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
cmake --build build --target price_tests     # build only this program
build/price_tests                            # run one test program
build/price_tests heavy_parcel               # run one test by name
build/price_tests light_parcel heavy_parcel  # run several, in that order
build/price_tests --list                     # list its tests, one per line
```

- Objective-C has no convention that pairs a source file with its tests,
  so a source file can't stand for them. Name each program after its
  module, and run the program.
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
- The Coverage commands above build one `tests.m` as `tests`. With
  several programs, build and run each the same way.

`scripts/test-one` takes `<program>` to run a whole test program, and
`<program>:<test>` to run one test, giving each name only to its own
program. It exits 2, naming it, for a program the project doesn't build,
and passes on the programs' exit status. With no argument it lists every
test as `<program>:<test>`, from each program's `--list`. The names stay
the same when a project has one program.

An example for two programs, `price_tests` and `parse_tests`: a runner
that every program shares, the first program, its CMake targets and the
script. The code under test is `ABCPriceShipping()` in `src/ABCPrice.m`:
500 cents for a parcel over 5 kilograms, and 200 otherwise.

`tests/ABCTestRunner.h`:

```objc
// The part of a test program that every program shares.

#import <Foundation/Foundation.h>

NS_ASSUME_NONNULL_BEGIN

/// A test: its name, and the block that runs it and says if it passed.
@interface ABCTest : NSObject

@property(nonatomic, readonly, copy) NSString *name;
@property(nonatomic, readonly, copy) BOOL (^run)(void);

+ (instancetype)testWithName:(NSString *)name run:(BOOL (^)(void))run;
- (instancetype)initWithName:(NSString *)name run:(BOOL (^)(void))run NS_DESIGNATED_INITIALIZER;
- (instancetype)init NS_UNAVAILABLE;

@end

/// Returns whether `want` equals `got`. When it doesn't, prints the file, line
/// and both values to standard error.
BOOL ABCExpectEqual(NSInteger want, NSInteger got, const char *file, int line);

#define ABC_EXPECT_EQUAL(want, got) ABCExpectEqual((want), (got), __FILE__, __LINE__)

/// Runs the tests named in `args`, in that order, or every test when `args` is
/// empty, and returns the exit status: 0 when all pass, 1 when one fails, 2 for
/// a name that matches no test, before running any. `--list` prints the names.
int ABCRunTests(NSArray<ABCTest *> *tests, NSArray<NSString *> *args);

NS_ASSUME_NONNULL_END
```

`tests/ABCTestRunner.m`:

```objc
// The part of a test program that every program shares.

#import "ABCTestRunner.h"

@implementation ABCTest

+ (instancetype)testWithName:(NSString *)name run:(BOOL (^)(void))run {
  return [[self alloc] initWithName:name run:run];
}

- (instancetype)initWithName:(NSString *)name run:(BOOL (^)(void))run {
  self = [super init];
  if (self) {
    _name = [name copy];
    _run = [run copy];
  }
  return self;
}

@end

static void ABCWrite(FILE *stream, NSString *line) { fputs(line.UTF8String, stream); }

BOOL ABCExpectEqual(NSInteger want, NSInteger got, const char *file, int line) {
  if (want == got) {
    return YES;
  }
  ABCWrite(stderr, [NSString stringWithFormat:@"%s:%d: want %ld, got %ld\n", file, line, (long)want,
                                              (long)got]);
  return NO;
}

static BOOL ABCRunOne(ABCTest *test) {
  if (test.run()) {
    ABCWrite(stdout, [NSString stringWithFormat:@"ok %@\n", test.name]);
    return YES;
  }
  ABCWrite(stderr, [NSString stringWithFormat:@"FAIL %@\n", test.name]);
  return NO;
}

static ABCTest *_Nullable ABCFindTest(NSArray<ABCTest *> *tests, NSString *name) {
  for (ABCTest *test in tests) {
    if ([test.name isEqualToString:name]) {
      return test;
    }
  }
  return nil;
}

int ABCRunTests(NSArray<ABCTest *> *tests, NSArray<NSString *> *args) {
  if (args.count == 1 && [args[0] isEqualToString:@"--list"]) {
    for (ABCTest *test in tests) {
      ABCWrite(stdout, [test.name stringByAppendingString:@"\n"]);
    }
    return 0;
  }
  NSMutableArray<ABCTest *> *selected = [NSMutableArray array];
  BOOL known = YES;
  for (NSString *arg in args) {
    ABCTest *test = ABCFindTest(tests, arg);
    if (!test) {
      ABCWrite(stderr, [NSString stringWithFormat:@"unknown test: %@\n", arg]);
      known = NO;
      continue;
    }
    [selected addObject:test];
  }
  if (!known) {
    return 2;
  }
  BOOL passed = YES;
  for (ABCTest *test in args.count == 0 ? tests : selected) {
    passed = ABCRunOne(test) && passed;
  }
  return passed ? 0 : 1;
}
```

`tests/price_tests.m`; `parse_tests.m` has the same shape:

```objc
// Tests for ABCPrice.h.

#import <Foundation/Foundation.h>

#import "ABCPrice.h"
#import "ABCTestRunner.h"

int main(void) {
  @autoreleasepool {
    NSArray<ABCTest *> *tests = @[
      [ABCTest testWithName:@"light_parcel"
                        run:^BOOL {
                          return ABC_EXPECT_EQUAL(200, ABCPriceShipping(1));
                        }],
      [ABCTest testWithName:@"heavy_parcel"
                        run:^BOOL {
                          return ABC_EXPECT_EQUAL(500, ABCPriceShipping(6));
                        }],
      [ABCTest testWithName:@"five_kilos_is_light"
                        run:^BOOL {
                          return ABC_EXPECT_EQUAL(200, ABCPriceShipping(5));
                        }],
    ];
    NSArray<NSString *> *arguments = NSProcessInfo.processInfo.arguments;
    NSArray<NSString *> *args = [arguments subarrayWithRange:NSMakeRange(1, arguments.count - 1)];
    return ABCRunTests(tests, args);
  }
}
```

The targets, in the `CMakeLists.txt` that holds the `app_core` library, which
links `-framework Foundation`, and the `app_warnings` target from the
[CMake guide](../../build/CMake/idioms.md#warnings), after
`add_compile_options(-fobjc-arc)`:

```cmake
foreach(program IN ITEMS price_tests parse_tests)
    add_executable(${program} tests/${program}.m tests/ABCTestRunner.m)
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

`project()` must enable the `OBJC` language, for example
`project(app LANGUAGES C OBJC)`.

Each layer's `CMakeLists.txt` declares its target, its headers and the
layers it may use. The target names are examples: replace them with the
layers in the project's `design.md`. `adapters/CMakeLists.txt`:

```cmake
add_library(app_adapters STATIC src/console.m)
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
add_library(app_core STATIC src/core.m src/internal/parse.m)
target_include_directories(
    app_core
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/include"
    PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src"
)

add_executable(app_core_tests tests/core_test.m)
target_link_libraries(app_core_tests PRIVATE app_core)
add_test(NAME app_core_tests COMMAND app_core_tests)
```

The core's own files `#import "internal/parse.h"`. An edge or a core test that
does fails to compile, and the compiler names the header it can't find. A
public header includes only public headers, or its callers fail the same way.

The compiler looks for a quoted header in the including file's own folder
first, so a test's `"../src/internal/parse.h"` gets around all of this. Fail
`scripts/check` on any include path that climbs with `..`. A breach prints the
file, the line and the include:

```sh
if grep -rnE '#[[:space:]]*(include|import)[[:space:]]*["<][^">]*\.\./' \
    core adapters cli; then
  echo 'include headers through a target, not a relative path' >&2
  exit 1
fi
```

The build hides headers, not symbols: a file that declares a private function
or method itself still links, so review must catch that. When existing code
needs a private header, give that one target the layer's `src` directory, with
a comment naming the breach and how to fix it; the build can't exempt a single
include.

## Sources

- [CMake: building one target](https://cmake.org/cmake/help/latest/manual/cmake.1.html#build-a-project)
- [Mull setup and configuration](https://mull-project.com/getting-started/setup/)
