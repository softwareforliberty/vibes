# Fortran Tools

The free/open source tools that lint, format and check Fortran code, and how
to run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [GNU Fortran (gfortran)](https://gcc.gnu.org/fortran/) | GPLv3 | Linting, Auditing, Testing | Compiling, linting through its warnings, and runtime checks; building the test programs |
| [fpm](https://fpm.fortran-lang.org/) | MIT | Testing | Building and running the test programs, as a second runner |
| [Fortitude](https://github.com/PlasmaFAIR/fortitude) | MIT | Linting | Checking style and correctness rules |
| [findent](https://sourceforge.net/projects/findent/) | BSD-3-Clause | Formatting | Indenting source consistently |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [gcovr](https://gcovr.com/) | BSD-3-Clause | Code quality | Summarizing gcov test coverage |
| [universalmutator](https://github.com/agroce/universalmutator) | Apache-2.0 | Code quality | Mutation testing |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`fortitude.toml`](fortitude.toml) | Fortitude |
| [`gcovr.cfg`](gcovr.cfg) | gcovr |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`universalmutator.rules`](universalmutator.rules) | universalmutator |

## Compiler warnings

Compiler warnings are the lint gate. Code must build with **no warnings**
using at least these flags:

```sh
gfortran -std=f2018 -Wall -Wextra -Wimplicit-interface -fimplicit-none \
    -c file.f90
```

- `-std=f2018` rejects non-standard extensions.
- `-Wimplicit-interface` reports calls to procedures without an explicit
  interface, which the [module rule](idioms.md#modules) forbids.
- `-fimplicit-none` makes every file behave as if it had `implicit none`.
- CI adds `-Werror`. Leave it out of the default build, so a newer compiler's
  new warnings don't break builds for users.

Build the tests with runtime checks, so bounds, shape and arithmetic errors
stop the program where they happen:

```sh
gfortran -std=f2018 -g -fcheck=all -fbacktrace \
    -ffpe-trap=invalid,zero,overflow -finit-real=snan -o tests tests.f90
```

## Linting

Fortitude checks style and correctness rules the compiler doesn't, such as
missing `implicit none` and missing `intent`. Run it over the whole source
tree:

```sh
fortitude check
```

Put its settings in `fortitude.toml` at the project root:

```toml
[check]
line-length = 100
# C003 asks for implicit none (type, external). This guide writes plain
# implicit none, and gfortran's -Wimplicit-interface reports the calls
# without an explicit interface that C003 guards against.
ignore = ["C003"]
```

## Formatting

findent re-indents source to the [layout rules](coding-style.md#indentation).
It reads standard input and writes standard output, so CI compares its output
with the file:

```sh
findent -i4 < linalg.f90 | diff -u linalg.f90 -
```

findent only changes indentation. Spacing, case and line length are checked
by review and Fortitude. fprettify isn't listed because it has had no release
since 2020.

## Auditing

### Security analysis

No maintained FOSS tool does security analysis of Fortran source, and
Opengrep doesn't support Fortran. The closest check is running the tests
with the [runtime checks](#compiler-warnings) above and with
AddressSanitizer, which catch out-of-bounds access and use of freed memory as
they happen:

```sh
gfortran -std=f2018 -g -fsanitize=address,undefined -o tests tests.f90
```

### Dependency vulnerabilities

fpm writes no lockfile, and no vulnerability database covers Fortran
packages, so OSV-Scanner has nothing to check. Pin every dependency in
`fpm.toml` to a tag or commit (`tag = "v1.2.0"`), and follow the security
advisories of the packages you depend on.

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
lizard -l fortran -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format fortran --min-tokens 50 --exit-code 1 src
```

### Dead code

`-Wall` reports unused variables and dummy arguments, and `-Wextra` adds
unused named constants. No FOSS tool finds public procedures that nothing
calls, so check that every public procedure has a caller before keeping it.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

```sh
gfortran -std=f2018 --coverage -o tests tests.f90
./tests
gcovr --root .
```

gcovr reads the minimum from `gcovr.cfg` in the root directory:

```ini
# gcovr reads this file from the --root directory.
fail-under-branch = 80
```

### Mutation testing

universalmutator makes small changes to the code, such as turning `>=` into
`>`, and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. No maintained mutation
testing tool is written for Fortran. universalmutator works on any language,
because it rewrites the source text with regular expressions, so it's only as
good as its rules.

[`universalmutator.rules`](universalmutator.rules) holds the rules for Fortran.
They move each comparison's boundary, flip `==`, `/=` and the logical
operators, change arithmetic and numbers by one, and delete statements. They
leave comments and declarations alone, since changing those can't fail a test.
Pass it with `--only`: the built-in rules also add a `continue;` line after
each statement, which is a valid no-op in Fortran, so no test can kill it.

A full run is slow, so `scripts/audit` mutates only the source files changed
since the base branch. For each file, `mutate` writes the mutants that still
compile, and `analyze_mutants` copies each one over the file in turn, runs the
tests, and puts the file back. The last line fails when the tests kill fewer
than 80% of the mutants:

```sh
rm -rf .mutants
mkdir .mutants
files=$(git diff --name-only --diff-filter=d origin/main... -- 'src/*.f90')
for f in $files; do
  d=.mutants/$f
  mkdir -p "$d"
  mutate "$f" --only universalmutator.rules --mutantDir "$d" \
    --cmd "gfortran -std=f2018 -fsyntax-only -Ibuild -J$d $f"
  analyze_mutants "$f" 'make test' --mutantDir "$d" --prefix "$d/run"
done
killed=$(find .mutants -name run.killed.txt -exec cat {} + | wc -l)
total=$(find .mutants -name 'run.*killed.txt' -exec cat {} + | wc -l)
echo "Mutation score: $killed of $total mutants killed"
[ "$((killed * 100))" -ge "$((total * 80))" ]
```

Install it with pip, pinned to the version this guide was checked with:

```sh
pip install universalmutator==1.14.1
```

- Replace `make test` with the project's test command. It must rebuild from
  source, since each mutant replaces the file on disk.
- `--cmd` drops the mutants that don't compile, so a build failure isn't
  counted as a kill. `-Ibuild` names the directory that holds the project's
  `.mod` files, and `-J$d` keeps the check's own `.mod` files out of it. Name
  the file in `--cmd`, not the `MUTANT` placeholder, which crashes version
  1.14.1.
- A test run that takes longer than 30 seconds is stopped and counted as a
  kill. If the build and tests take longer, give `analyze_mutants` a larger
  `--timeout`.
- Run it on a clean working tree, and add `.mutants/` to `.gitignore`. If a run
  is interrupted, `git status` shows a file it left mutated.

80% is the same bar as coverage. Some mutants can't change what the code does,
so 100% is rarely reachable; 80% leaves room for them and still fails a change
whose tests check little.

`.mutants/<file>/run.notkilled.txt` lists the survivors of each file. Compare
one with the source to see what changed:

```text
$ diff src/grading.f90 .mutants/src/grading.f90/grading.mutant.9.f90
16c16
<     else if (score >= 50) then ! the pass mark
---
>     else if (score > 50) then ! the pass mark
```

Read it as a missing test: here, no test passes exactly 50, so the boundary
isn't pinned down. Write the test that fails on the mutant, not one that just
runs the line. A mutant that can't change behavior needs no test; the
threshold allows for it.

### Testing

The tests are test programs the project builds, with no framework: one for
each module, such as `price_tests` for `src/price.f90`. A program holds a
table of test names and functions, and runs the tests named on its command
line, or every test when given none. Checked with gfortran 14.2.0, CMake
3.31.6, Fortitude 0.10.1 and findent 4.3.5, and its script with Bash
5.2.37, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
cmake --build build --target price_tests     # build only this program
build/price_tests                            # run one test program
build/price_tests heavy_parcel               # run one test by name
build/price_tests light_parcel heavy_parcel  # run several, in that order
build/price_tests --list                     # list its tests, one per line
```

- Fortran has no convention that pairs a source file with its tests, so a
  source file can't stand for them. Name the program after the module.
- The `cmake --build` line builds only what changed, in `build/`, with the
  runtime checks of Compiler warnings.
- A program checks every name before it runs any. For one it doesn't
  know, it prints `unknown test: <name>` to standard error, runs nothing
  and exits 2, even when the other names are good. A failing test exits 1.
  A gfortran runtime error, such as a bounds violation, also exits 2, so
  the script checks every name against `--list` itself, and turns the
  program's own exit 2 into 1.
- A program that doesn't build exits 3, never 1: `scripts/test-one`
  shows the build's output and says the program didn't build. A test
  that couldn't compile hasn't run, so it isn't red: finish the stub it
  calls, and run it again.
- The output is quiet already: `ok <name>` for each pass, and for each
  failure `FAIL <name>`, with both values before it.
- The programs read and write no files, and need no network. Build coverage
  in its own directory, such as `build-cov`, so these runs write no
  `.gcda` files for the gate to read.
- The Coverage and Mutation testing commands above build one `tests.f90` as
  `tests`. With several programs, build and run each the same way.

`scripts/test-one` takes `<program>` to run a whole test program, and
`<program>:<test>` to run one test, giving each name only to its own
program. It exits 2, naming it, for a program the project doesn't build,
and passes on the programs' exit status, with 2 turned into 1. With no
argument it lists every test as `<program>:<test>`, from each program's
`--list`. The names stay the same when a project has one program.

An example for two programs, `price_tests` and `parse_tests`: a runner
that every program shares, the first program and its tests, the CMake
targets and the script. The other program has the same shape.

`test/runner.f90`:

```fortran
module runner
    use, intrinsic :: iso_fortran_env, only: error_unit, int32, output_unit
    implicit none
    private

    public :: test_type, run_tests, expect_equal

    abstract interface
        !> Run one test, and return true when it passes.
        function test_fn() result(passed)
            implicit none
            logical :: passed
        end function test_fn
    end interface

    type :: test_type
        character(len=40) :: name
        procedure(test_fn), pointer, nopass :: run => null()
    end type test_type

contains

    !> Return true when want equals got. Otherwise print both to standard
    !> error, so the failure shows what the test got.
    function expect_equal(want, got) result(passed)
        integer(int32), intent(in) :: want
        integer(int32), intent(in) :: got
        logical :: passed

        passed = want == got
        if (.not. passed) then
            write (error_unit, "(a, i0, a, i0)") "want ", want, ", got ", got
        end if
    end function expect_equal

    !> Run the tests named on the command line, or every test when it names
    !> none. Return the exit status: 0 when all pass, 1 when one fails, and 2
    !> for a name it doesn't know. The argument --list prints the names.
    function run_tests(tests) result(status)
        type(test_type), intent(in) :: tests(:)
        integer :: status

        character(len=:), allocatable :: name
        integer :: i

        status = 0
        if (command_argument_count() == 1) then
            if (argument(1) == "--list") then
                print "(a)", (trim(tests(i)%name), i=1, size(tests))
                return
            end if
        end if
        do i = 1, command_argument_count()
            name = argument(i)
            if (find(tests, name) == 0) then
                write (error_unit, "(2a)") "unknown test: ", name
                status = 2
            end if
        end do
        if (status /= 0) return
        if (command_argument_count() == 0) then
            do i = 1, size(tests)
                call run_one(tests(i), status)
            end do
        end if
        do i = 1, command_argument_count()
            call run_one(tests(find(tests, argument(i))), status)
        end do
    end function run_tests

    function argument(n) result(text)
        integer, intent(in) :: n
        character(len=:), allocatable :: text

        integer :: length

        call get_command_argument(n, length=length)
        allocate (character(len=length) :: text)
        call get_command_argument(n, text)
    end function argument

    function find(tests, name) result(index)
        type(test_type), intent(in) :: tests(:)
        character(len=*), intent(in) :: name
        integer :: index

        do index = 1, size(tests)
            if (trim(tests(index)%name) == name) return
        end do
        index = 0
    end function find

    subroutine run_one(test, status)
        type(test_type), intent(in) :: test
        integer, intent(inout) :: status

        if (test%run()) then
            print "(2a)", "ok ", trim(test%name)
        else
            write (error_unit, "(2a)") "FAIL ", trim(test%name)
            status = 1
        end if
    end subroutine run_one

end module runner
```

`test/price_cases.f90` holds the tests of `shipping()` in
`src/price.f90`, which returns 500 for a weight over 5, and 200
otherwise:

```fortran
module price_cases
    use price, only: shipping
    use runner, only: expect_equal
    implicit none
    private

    public :: light_parcel, heavy_parcel, five_kilos_is_light

contains

    function light_parcel() result(passed)
        logical :: passed

        passed = expect_equal(200, shipping(1))
    end function light_parcel

    function heavy_parcel() result(passed)
        logical :: passed

        passed = expect_equal(500, shipping(9))
    end function heavy_parcel

    function five_kilos_is_light() result(passed)
        logical :: passed

        passed = expect_equal(200, shipping(5))
    end function five_kilos_is_light

end module price_cases
```

`test/price_tests.f90`:

```fortran
program price_tests
    use price_cases, only: five_kilos_is_light, heavy_parcel, light_parcel
    use runner, only: run_tests, test_type
    implicit none

    type(test_type) :: tests(3)
    integer :: status

    tests(1) = test_type("light_parcel", light_parcel)
    tests(2) = test_type("heavy_parcel", heavy_parcel)
    tests(3) = test_type("five_kilos_is_light", five_kilos_is_light)

    status = run_tests(tests)
    if (status /= 0) stop status, quiet=.true.
end program price_tests
```

The targets, in the `CMakeLists.txt` that holds the `app_core` library
from [Architecture](#architecture). Each program has its own module
directory, so its test modules don't mix with another program's:

```cmake
set(test_flags
    -std=f2018
    -Wall
    -Wextra
    -Wimplicit-interface
    -fimplicit-none
    -g
    -fcheck=all
    -fbacktrace
    -ffpe-trap=invalid,zero,overflow
    -finit-real=snan
)

add_library(test_runner STATIC test/runner.f90)
set_target_properties(
    test_runner
    PROPERTIES
        Fortran_MODULE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/mod/test_runner"
)
target_include_directories(
    test_runner
    PUBLIC "${CMAKE_CURRENT_BINARY_DIR}/mod/test_runner"
)
target_compile_options(test_runner PRIVATE ${test_flags})

foreach(module IN ITEMS price parse)
    add_executable(
        ${module}_tests
        test/${module}_tests.f90
        test/${module}_cases.f90
    )
    set_target_properties(
        ${module}_tests
        PROPERTIES
            Fortran_MODULE_DIRECTORY
                "${CMAKE_CURRENT_BINARY_DIR}/mod/${module}_tests"
    )
    target_link_libraries(${module}_tests PRIVATE app_core test_runner)
    target_compile_options(${module}_tests PRIVATE ${test_flags})
    add_test(NAME ${module}_tests COMMAND ${module}_tests)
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

# Checks every name against a program's listing, naming each it lacks.
check_names() {
  local listed=$1 name ok=0
  shift
  for name in "$@"; do
    if ! grep -qxF -- "${name}" <<<"${listed}"; then
      echo "unknown test: ${name}" >&2
      ok=1
    fi
  done
  return "${ok}"
}

# Runs the program, turning its exit 2, a gfortran runtime error, into 1.
run_checked() {
  local rc=0
  "$@" || rc=$?
  if ((rc == 2)); then
    rc=1
  fi
  return "${rc}"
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
  check_names "$("build/${program}" --list)" "${names[@]}" || return 2
  run_checked "build/${program}" "${names[@]}"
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

[fpm](https://fpm.fortran-lang.org/) runs the same programs: `test/` holds
`runner.f90`, the case modules and the programs, and `fpm.toml` names the
package. A project uses CMake or fpm for these programs. Checked with fpm
0.14.0 and gfortran 14.2.0, but not run as shown: `fpm build --tests`, the
`-- heavy_parcel` and `-- light_parcel heavy_parcel` forms, and the script's
`check_names` step.

```sh
fpm build --tests                     # build every test program
fpm test price_tests                  # run one test program
fpm test price_tests -- heavy_parcel  # run one test by name
fpm test price_tests -- light_parcel heavy_parcel  # run several, in order
fpm test --list                       # list the test programs
fpm test price_tests -- --list        # list one program's tests
```

- Everything after `--` goes to the program. fpm builds the whole package, and
  only what changed, in `build/`, so it has no command to build one program.
  Add the runtime checks of Compiler warnings with `--flag`, which adds them to
  fpm's own.
- For a test name that matches no test, the program's exit 2 shows through
  fpm's exit status, after
  `<ERROR> Execution for object " price_tests " returned exit code 2`. A
  failing test exits 1.
- For a program name that matches none, `fpm test nope_tests` prints
  `<INFO> No tests to run` and exits 0, so the script checks the program names
  itself, against `fpm test --list`.
- fpm reads and writes only `build/`, and with no dependencies needs no
  network. Its progress goes to standard output the first time, so the script
  builds first, with it on standard error, to keep the listing clean.

The fpm `scripts/test-one` is the script above with fpm in place of CMake: it
reads the programs from `fpm test --list`, builds with `fpm build --tests`,
exiting 3 when that fails, and runs `fpm test <program> -- <test>...`. It
hasn't been run, as the paragraph above says: before relying on it, run it
once on a test that passes, one that fails, an unknown name and a test that
doesn't build, and check it exits 0, 1, 2 and 3:

`scripts/test-one` for fpm:

```bash
#!/usr/bin/env bash
#
# Run only the tests given, while you work: `<program>` runs a whole test
# program, `<program>:<test>` one test. The gate runs every test before
# each commit.

set -euo pipefail

# The flags of Compiler warnings, which fpm adds to its own.
readonly FFLAGS=(
  -std=f2018 -Wall -Wextra -Wimplicit-interface -fimplicit-none
  -g -fcheck=all -fbacktrace '-ffpe-trap=invalid,zero,overflow'
  -finit-real=snan
)

# Every test program fpm finds in test/, as `fpm test --list` prints them.
programs() {
  fpm test --list 2>&1 | grep -A1 'Matched names' | tail -n 1 \
    | tr -s ' ' '\n' | grep .
}

# Builds what changed, with fpm's progress on standard error. Tests that
# don't build haven't run, so they aren't red: it says so and returns 3.
build() {
  if fpm build --tests --flag "${FFLAGS[*]}" >&2; then
    return 0
  fi
  echo "test-one: the tests didn't build, so this isn't red: finish the" \
    "stub they call" >&2
  return 3
}

# Runs fpm on one test program, with the test names after `--`.
fpm_test() {
  local program=$1
  shift
  fpm test --flag "${FFLAGS[*]}" "${program}" -- "$@"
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

# Checks every name against a program's listing, naming each it lacks.
check_names() {
  local listed=$1 name ok=0
  shift
  for name in "$@"; do
    if ! grep -qxF -- "${name}" <<<"${listed}"; then
      echo "unknown test: ${name}" >&2
      ok=1
    fi
  done
  return "${ok}"
}

# Runs the program, turning its exit 2, a gfortran runtime error, into 1.
run_checked() {
  local rc=0
  "$@" || rc=$?
  if ((rc == 2)); then
    rc=1
  fi
  return "${rc}"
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
  check_names "$(fpm_test "${program}" --list)" "${names[@]}" || return 2
  run_checked fpm_test "${program}" "${names[@]}"
}

main() {
  cd -- "$(git rev-parse --show-toplevel)"
  local arg program status=0 rc
  mapfile -t PROGRAMS < <(programs)
  for arg in "$@"; do
    if ! is_program "${arg%%:*}"; then
      echo "unknown test program: ${arg%%:*}" >&2
      return 2
    fi
  done
  build
  for program in "${PROGRAMS[@]}"; do
    if (($# == 0)); then
      fpm_test "${program}" --list | sed "s/^/${program}:/"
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
[architecture guide](../../../architecture/README.md#enforce-it) asks.
gfortran finds the module a `use` names by its `.mod` file, in the directory
`-J` writes to or one that `-I` names. Give each layer its own module
directory, and compile each layer with only the directories of the layers it
may use, so a `use` of any other layer's module fails to compile. fpm can't
do this: it writes every package's `.mod` files to one directory, where any
module finds any other. Build a project with layers with
[CMake](../../build/CMake/idioms.md) instead.

Make each layer its own library target, with its own
`Fortran_MODULE_DIRECTORY`, and add that directory as a `PUBLIC` include
directory, so the targets that link the layer find its modules. Never leave a
target without one: its `.mod` files then go to the build directory of its
source folder, where every target built from that folder finds them.

Each layer's `CMakeLists.txt` declares its target, its sources and the layers
it may use. The target names are examples: replace them with the layers in
the project's `design.md`. `adapters/CMakeLists.txt`:

```cmake
add_library(app_adapters STATIC src/console.f90)
set_target_properties(
    app_adapters
    PROPERTIES Fortran_MODULE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/mod"
)
target_include_directories(
    app_adapters
    PUBLIC "${CMAKE_CURRENT_BINARY_DIR}/mod"
)
target_link_libraries(app_adapters PUBLIC app_core)
```

The core's target links no other layer, so a core module that uses an edge's
module fails to compile with `Cannot open module file 'console.mod'`. CMake
allows a cycle between static libraries, so nothing stops the core linking
an edge and using its modules. Check for it at the end of the top-level
`CMakeLists.txt`, after the `add_subdirectory()` calls:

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

`scripts/check` runs the build, so a breach fails it. The check names the
edge the core links, and the compiler names the module it can't find:

```sh
cmake -S . -B build
cmake --build build
```

Fortran's own rules give each module a front door. Start each module with
`private`, and list its entry points in a `public` statement, as under
[Modules](idioms.md#modules). A `use` of anything else fails to compile,
with `Symbol 'bracket' referenced at (1) not found in module 'greeting'`. A
`use` can't name a submodule at all, so a module's implementation can go in
one.

A layer's modules also use each other, so a layer has modules only it may
use. Keep them under `src/internal`, in a target of their own with its own
module directory, and link that target `PRIVATE`: the layer's own modules
find them, and the targets that link the layer don't. Build the layer's tests
as a separate target that links the layer, so they see only the entry
points, as callers do. `core/CMakeLists.txt`:

```cmake
add_library(app_core_internal OBJECT src/internal/text_format.f90)
set_target_properties(
    app_core_internal
    PROPERTIES Fortran_MODULE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/internal"
)
target_include_directories(
    app_core_internal
    INTERFACE "${CMAKE_CURRENT_BINARY_DIR}/internal"
)

add_library(app_core STATIC src/greeting.f90)
set_target_properties(
    app_core
    PROPERTIES Fortran_MODULE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/mod"
)
target_include_directories(
    app_core
    PUBLIC "${CMAKE_CURRENT_BINARY_DIR}/mod"
)
target_link_libraries(app_core PRIVATE app_core_internal)

add_executable(app_core_tests tests/greeting_test.f90)
target_link_libraries(app_core_tests PRIVATE app_core)
add_test(NAME app_core_tests COMMAND app_core_tests)
```

The core's own modules `use text_format`. An edge or a core test that does
fails to compile with `Cannot open module file 'text_format.mod'`.

gfortran looks for an `include` file in the including file's own folder
first, so a test's `include "../src/internal/text_format.f90"` compiles its
own copy of the module, and gets around all of this. Fail `scripts/check` on
any include path that climbs with `..`. A breach prints the file, the line
and the include:

```sh
if grep -rniE '^[[:space:]]*#?[[:space:]]*include[^[:alnum:]_].*\.\./' \
    core adapters cli; then
  echo 'include files through the build, not a relative path' >&2
  exit 1
fi
```

The build hides modules, not procedures. A procedure outside any module,
which the [module rule](idioms.md#modules) forbids, links from anywhere.
`-Wimplicit-interface` reports a call to one, and CI's `-Werror` fails it,
but an `interface` block that declares the procedure silences the warning,
so review must catch that. When existing code needs an internal module, add
the layer's internal module directory to that one target's include
directories, with a comment naming the breach and how to fix it; the build
can't exempt a single `use`.

Keep a breach of each rule as `scripts/breaches/<rule>.patch`, as the
builder does. For the layers, add a new file to the core that uses an edge's
module, `core/src/breach.f90`, and add it to `app_core`'s sources:

```fortran
module core_breach
    use console, only: show
    implicit none
    private
end module core_breach
```

gfortran quotes a module's name with curly quotes in a UTF-8 locale and
straight ones otherwise, so the patch's second line names just the file:

```text
Rule: the core never uses an edge
Fails with: console.mod
```

For the front door, a new core test that uses `text_format`, added as a test
target, breaks it the same way.

## Sources

- [universalmutator](https://github.com/agroce/universalmutator)
- [universalmutator on PyPI](https://pypi.org/project/universalmutator/1.14.1/)
- [GNU Fortran: options for directory search](https://gcc.gnu.org/onlinedocs/gfortran/Directory-Options.html)
- [CMake: Fortran_MODULE_DIRECTORY](https://cmake.org/cmake/help/latest/prop_tgt/Fortran_MODULE_DIRECTORY.html)
- [CMake: building one target](https://cmake.org/cmake/help/latest/manual/cmake.1.html#build-a-project)
- [fpm: Fortran package manager](https://fpm.fortran-lang.org/)
