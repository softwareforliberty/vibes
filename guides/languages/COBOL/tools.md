# COBOL Tools

The free/open source tools that lint, format and check COBOL code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [GnuCOBOL](https://gnucobol.sourceforge.io/) | GPL-3.0-or-later (compiler), LGPL-3.0-or-later (runtime) | Linting, Auditing, Code quality, Testing | Compiling, linting through its warnings, runtime checks and coverage; building the test programs |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [gcovr](https://gcovr.com/) | BSD-3-Clause | Code quality | Summarizing gcov test coverage |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [universalmutator](https://github.com/agroce/universalmutator) | Apache-2.0 | Code quality | Mutation testing |

COBOL has few FOSS tools beyond the compiler. Where no maintained tool
exists, the section below says so and gives the closest check.

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`gcovr.cfg`](gcovr.cfg) | gcovr |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`universalmutator.rules`](universalmutator.rules) | universalmutator |

## Compiler warnings

Compiler warnings are the lint gate. Code must build with **no warnings**
using at least these flags:

```sh
cobc -x -std=cobol2014 -Wall -Wextra -Wpossible-truncate -Wunreachable \
    CUSTRPT.cob
```

- `-std=cobol2014` reports anything outside the
  [language baseline](coding-style.md#language-baseline).
- `-Wpossible-truncate` and `-Wunreachable` aren't turned on by `-Wall`.
  They report moves that may cut a value short, and statements that can
  never run.
- CI adds `-Werror`. Leave it out of the default build, so a newer compiler's
  new warnings don't break builds for users.

Build the tests with `-debug`, which turns on every runtime check: out-of-range
subscripts and reference modifications, and invalid numeric data stop the
program instead of continuing with bad values:

```sh
cobc -x -std=cobol2014 -debug -o test-custrpt CUSTRPT.cob
```

## Linting and formatting

No maintained FOSS linter or formatter covers COBOL. The compiler checks the
[reference format](coding-style.md#reference-format), including statements
that run past column 72. Review checks the rest of the style guide.

## Auditing

### Security analysis

No maintained FOSS tool does security analysis of COBOL, and Opengrep doesn't
support it. The closest checks are the `-debug` runtime checks in the test
build, and a review of every `CALL`, every embedded SQL statement and every
place input reaches a file name or command.

### Dependency vulnerabilities

COBOL has no package manager, so there are no third-party dependencies to
audit.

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

lizard doesn't support COBOL, and no other maintained FOSS tool measures
COBOL complexity. Review paragraphs by hand, and split any paragraph longer
than 60 lines or with deeply nested conditions.

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other. Move repeated data layouts into
copybooks, and repeated logic into a called program.

```sh
jscpd --format cobol --min-tokens 50 --exit-code 1 .
```

jscpd reads `.cob` programs and `.cpy` copybooks as its `cobol` format.

### Dead code

`-Wunreachable`, set in the [compiler warnings](#compiler-warnings), reports
statements that can never run. No FOSS tool finds paragraphs that nothing
`PERFORM`s, so check that every paragraph has a caller before keeping it.

### Coverage

Measure line coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

GnuCOBOL compiles COBOL to C. With `--coverage`, it instruments that C code
for gcov and maps it back to the COBOL source lines:

```sh
cobc -x -std=cobol2014 --coverage -o test-custrpt CUSTRPT.cob
./test-custrpt
gcovr --root .
```

gcovr reads the minimum from `gcovr.cfg` in the root directory:

```ini
# gcovr reads this file from the --root directory.
fail-under-line = 80
```

### Mutation testing

universalmutator makes small changes to the code, such as turning `>=` into
`>`, and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. No maintained mutation
testing tool is written for GnuCOBOL. universalmutator works on any language,
because it rewrites the source text with regular expressions, so it's only as
good as its rules.

[`universalmutator.rules`](universalmutator.rules) holds the rules for COBOL.
They move each comparison's boundary, flip `=`, `NOT =`, `AND` and `OR`, change
arithmetic and numbers by one, and delete statements by making them comment
lines. They leave comments, `PIC` clauses and scope terminators alone, since
changing those can't fail a test or can't compile. Pass it with `--only`: the
built-in rules are written for C-like languages, and add mutants that can't
compile or can't change anything.

A full run is slow, so `scripts/audit` mutates only the source files changed
since the base branch. For each file, `mutate` writes the mutants that still
compile, and `analyze_mutants` copies each one over the file in turn, runs the
tests, and puts the file back. The last line fails when the tests kill fewer
than 80% of the mutants:

```sh
rm -rf .mutants
mkdir .mutants
files=$(git diff --name-only --diff-filter=d origin/main... \
  -- '*.cob' ':!test/')
for f in $files; do
  d=.mutants/$f
  mkdir -p "$d"
  mutate "$f" --only universalmutator.rules --mutantDir "$d" \
    --cmd "cobc -std=cobol2014 -fsyntax-only $f"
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
- `':!test/'` leaves out the test programs, since mutating a test proves
  nothing. Change it to wherever the project keeps them.
- `--cmd` drops the mutants that don't compile, so a build failure isn't
  counted as a kill. Name the file in `--cmd`, not the `MUTANT` placeholder,
  which crashes version 1.14.1.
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
$ diff src/GRADE.cob .mutants/src/GRADE.cob/GRADE.mutant.5.cob
15c15
<                IF LS-SCORE >= 50 *> the pass mark, 50
---
>                IF LS-SCORE > 50 *> the pass mark, 50
```

Read it as a missing test: here, no test passes exactly 50, so the boundary
isn't pinned down. Write the test that fails on the mutant, not one that just
runs the line. A mutant that can't change behavior needs no test; the
threshold allows for it.

### Testing

The tests are test programs the project builds, with no framework: one for
each program under test, such as `PRICETST` for `src/PRICE.cob`. Each
holds a table of test names and the paragraphs that run them, and runs the
tests named on its command line, or every test when given none. Checked
with GnuCOBOL 3.2.0 and GNU Make 4.4.1, and its script with Bash 5.2.37,
shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
make build/PRICETST                        # build only this program
build/PRICETST                             # run one test program
build/PRICETST heavy_parcel                # run one test by name
build/PRICETST light_parcel heavy_parcel   # run several, in that order
build/PRICETST --list                      # list its tests, one per line
```

- COBOL has no convention that pairs a source file with its tests. Name
  the test program after its program and `TST`, as the makefile expects.
  `make` builds only what changed, in `build/`, with `-debug`.
- A program checks every name before it runs any. For one it doesn't
  know, it prints `unknown test: <name>` to standard error, runs nothing
  and exits 2. A failing test exits 1, and so does a runtime error in the
  code under test, which prints `libcob:`. A test whose number has no
  paragraph in `5000-RUN-TEST` fails, saying so, rather than passing with
  nothing run.
- A test program that doesn't build exits 3, never 1, and so does one
  that calls a program that doesn't exist yet, which libcob reports as
  `module '<name>' not found`: `scripts/test-one` shows the output and
  says the stub is missing. A test that couldn't call its code hasn't
  run, so it isn't red: add the stub, and run it again. The exit 3
  handling was checked with stand-in programs, not with GnuCOBOL.
- The output is quiet already: `ok <name>` for each pass, and for each
  failure `FAIL <name>`, with both values before it.
- The test program reads its arguments with `ARGUMENT-NUMBER` and sets
  `RETURN-CODE`, which `-std=cobol2014` doesn't have, so it builds with
  `-std=default`. The program under test still builds with cobol2014.
- COBOL has no formatter or linter, so the example's check is a build with
  no warnings. It reads and writes no files, and needs no network. As in
  Coverage above, build each program with `--coverage` in its own
  directory, such as `build-cov`, so these runs write no `.gcda` files.

`scripts/test-one` takes `<program>` to run a whole test program, and
`<program>:<test>` to run one test, giving each name only to its own
program. It exits 2, naming it, for a program the project doesn't build,
and passes on the programs' exit status. With no argument it lists every
test as `<program>:<test>`, from each program's `--list`. The names are
the same for one program.

An example for two programs, `PRICETST` and `PARSETST`: the runner that
every program copies, the first program, the makefile and the script. The
other program has the same shape.

`test/RUNNERW.cpy`:

```cobol
       01  WS-ARG-COUNT                PIC 9(4).
       01  WS-ARG-NO                   PIC 9(4).
       01  WS-ARG                      PIC X(40).
       01  WS-TEST-NO                  PIC 9(4).
       01  WS-STATUS                   PIC 9     VALUE ZERO.
       01  WS-FOUND-FLAG               PIC X     VALUE "N".
           88  WS-TEST-FOUND                     VALUE "Y".
       01  WS-RESULT-FLAG              PIC X     VALUE "Y".
           88  WS-TEST-PASSED                    VALUE "Y".
           88  WS-TEST-FAILED                    VALUE "N".
       01  WS-WANT                     PIC S9(9).
       01  WS-GOT                      PIC S9(9).
       01  WS-WANT-EDITED              PIC -(9)9.
       01  WS-GOT-EDITED               PIC -(9)9.
```

`test/RUNNER.cpy`:

```cobol
      * The shared runner. A program that copies it defines the table
      * WS-TEST-NAME, WS-TEST-COUNT and the paragraph 5000-RUN-TEST,
      * which runs test number WS-TEST-NO and sets WS-TEST-FAILED when
      * it fails. The exit status is 0 when all pass, 1 when one fails,
      * and 2 for a name it doesn't know. The argument --list prints the
      * names. WS-STATUS holds the status, since every CALL sets
      * RETURN-CODE.
       9000-RUN-TESTS.
           ACCEPT WS-ARG-COUNT FROM ARGUMENT-NUMBER
           END-ACCEPT
           IF WS-ARG-COUNT = 1
               MOVE 1 TO WS-ARG-NO
               PERFORM 9900-GET-ARGUMENT
               IF WS-ARG = "--list"
                   PERFORM 9100-LIST-TESTS
                   EXIT PARAGRAPH
               END-IF
           END-IF
           PERFORM 9200-CHECK-NAMES
           IF WS-STATUS = ZERO
               PERFORM 9300-RUN-NAMED-TESTS
           END-IF
           MOVE WS-STATUS TO RETURN-CODE.

       9100-LIST-TESTS.
           PERFORM VARYING WS-TEST-NO FROM 1 BY 1
               UNTIL WS-TEST-NO > WS-TEST-COUNT
               DISPLAY FUNCTION TRIM(WS-TEST-NAME(WS-TEST-NO))
               END-DISPLAY
           END-PERFORM.

       9200-CHECK-NAMES.
           PERFORM VARYING WS-ARG-NO FROM 1 BY 1
               UNTIL WS-ARG-NO > WS-ARG-COUNT
               PERFORM 9900-GET-ARGUMENT
               PERFORM 9210-FIND-TEST
               IF NOT WS-TEST-FOUND
                   DISPLAY "unknown test: " FUNCTION TRIM(WS-ARG)
                       UPON SYSERR
                   END-DISPLAY
                   MOVE 2 TO WS-STATUS
               END-IF
           END-PERFORM.

       9210-FIND-TEST.
           MOVE "N" TO WS-FOUND-FLAG
           PERFORM VARYING WS-TEST-NO FROM 1 BY 1
               UNTIL WS-TEST-NO > WS-TEST-COUNT OR WS-TEST-FOUND
               IF WS-TEST-NAME(WS-TEST-NO) = WS-ARG
                   SET WS-TEST-FOUND TO TRUE
               END-IF
           END-PERFORM
           SUBTRACT 1 FROM WS-TEST-NO
           END-SUBTRACT.

       9300-RUN-NAMED-TESTS.
           IF WS-ARG-COUNT = ZERO
               PERFORM VARYING WS-TEST-NO FROM 1 BY 1
                   UNTIL WS-TEST-NO > WS-TEST-COUNT
                   PERFORM 9400-RUN-ONE-TEST
               END-PERFORM
           ELSE
               PERFORM VARYING WS-ARG-NO FROM 1 BY 1
                   UNTIL WS-ARG-NO > WS-ARG-COUNT
                   PERFORM 9900-GET-ARGUMENT
                   PERFORM 9210-FIND-TEST
                   PERFORM 9400-RUN-ONE-TEST
               END-PERFORM
           END-IF.

       9400-RUN-ONE-TEST.
           SET WS-TEST-PASSED TO TRUE
           PERFORM 5000-RUN-TEST
           IF WS-TEST-PASSED
               DISPLAY "ok " FUNCTION TRIM(WS-TEST-NAME(WS-TEST-NO))
               END-DISPLAY
           ELSE
               DISPLAY "FAIL " FUNCTION TRIM(WS-TEST-NAME(WS-TEST-NO))
                   UPON SYSERR
               END-DISPLAY
               MOVE 1 TO WS-STATUS
           END-IF.

      * Fails the test, saying both values, unless WS-WANT = WS-GOT.
       9500-EXPECT-EQUAL.
           IF WS-WANT NOT = WS-GOT
               MOVE WS-WANT TO WS-WANT-EDITED
               MOVE WS-GOT TO WS-GOT-EDITED
               DISPLAY "want " FUNCTION TRIM(WS-WANT-EDITED)
                   ", got " FUNCTION TRIM(WS-GOT-EDITED) UPON SYSERR
               END-DISPLAY
               SET WS-TEST-FAILED TO TRUE
           END-IF.

       9900-GET-ARGUMENT.
           DISPLAY WS-ARG-NO UPON ARGUMENT-NUMBER
           END-DISPLAY
           ACCEPT WS-ARG FROM ARGUMENT-VALUE
           END-ACCEPT.
```

`test/PRICETST.cob` tests `PRICE`, which `src/PRICE.cob` defines: it sets
`LS-CENTS` to 500 for an `LS-WEIGHT` over 5, and to 200 otherwise.

```cobol
      * PRICETST: the tests of PRICE, run by name.
      * Input:  test names as arguments, or none to run every test.
      * Output: a line for each test; RETURN-CODE is 0, 1 or 2.
       IDENTIFICATION DIVISION.
       PROGRAM-ID. PRICETST.

       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-TEST-NAMES.
           05  FILLER                  PIC X(20) VALUE "light_parcel".
           05  FILLER                  PIC X(20) VALUE "heavy_parcel".
           05  FILLER                  PIC X(20)
                                       VALUE "five_kilos_is_light".
       01  WS-TEST-TABLE REDEFINES WS-TEST-NAMES.
           05  WS-TEST-NAME            PIC X(20) OCCURS 3 TIMES.
       01  WS-TEST-COUNT               PIC 9(4)  VALUE 3.
           COPY RUNNERW.
       01  WS-WEIGHT                   PIC 9(4).
       01  WS-CENTS                    PIC 9(4).

       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 9000-RUN-TESTS
           GOBACK.

      * Entry n of the table above is branch n here.
       5000-RUN-TEST.
           EVALUATE WS-TEST-NO
               WHEN 1
                   PERFORM 5100-LIGHT-PARCEL
               WHEN 2
                   PERFORM 5200-HEAVY-PARCEL
               WHEN 3
                   PERFORM 5300-FIVE-KILOS-IS-LIGHT
               WHEN OTHER
                   DISPLAY "no paragraph for test " WS-TEST-NO
                       UPON SYSERR
                   END-DISPLAY
                   SET WS-TEST-FAILED TO TRUE
           END-EVALUATE.

       5100-LIGHT-PARCEL.
           MOVE 1 TO WS-WEIGHT
           CALL "PRICE" USING WS-WEIGHT WS-CENTS
           END-CALL
           MOVE 200 TO WS-WANT
           MOVE WS-CENTS TO WS-GOT
           PERFORM 9500-EXPECT-EQUAL.

       5200-HEAVY-PARCEL.
           MOVE 9 TO WS-WEIGHT
           CALL "PRICE" USING WS-WEIGHT WS-CENTS
           END-CALL
           MOVE 500 TO WS-WANT
           MOVE WS-CENTS TO WS-GOT
           PERFORM 9500-EXPECT-EQUAL.

       5300-FIVE-KILOS-IS-LIGHT.
           MOVE 5 TO WS-WEIGHT
           CALL "PRICE" USING WS-WEIGHT WS-CENTS
           END-CALL
           MOVE 200 TO WS-WANT
           MOVE WS-CENTS TO WS-GOT
           PERFORM 9500-EXPECT-EQUAL.

           COPY RUNNER.
```

The makefile rules, with the standard header from the
[Make guide](../../build/Make/idioms.md#the-standard-header) above them:

```make
BUILD_DIR ?= build
COBFLAGS ?= -debug

all_cobflags := -Wall -Wextra -Wpossible-truncate -Wunreachable $(COBFLAGS)

# The code under test builds as the guide's baseline says.
$(BUILD_DIR)/obj/%.o: src/%.cob
	mkdir -p $(@D)
	cobc -c -std=cobol2014 $(all_cobflags) -o $@ $<

# A test program reads its arguments with ARGUMENT-NUMBER and sets
# RETURN-CODE, which COBOL 2014 doesn't have, so it builds with
# -std=default. PRICETST tests src/PRICE.cob.
$(BUILD_DIR)/%TST: test/%TST.cob test/RUNNER.cpy test/RUNNERW.cpy \
    $(BUILD_DIR)/obj/%.o
	mkdir -p $(@D)
	cobc -x -std=default $(all_cobflags) -I test -o $@ $< \
	    $(BUILD_DIR)/obj/$*.o
```

`scripts/test-one`:

```bash
#!/usr/bin/env bash
#
# Run only the tests given, while you work: `<program>` runs a whole test
# program, `<program>:<test>` one test. The gate runs every test before
# each commit.

set -euo pipefail

# Every test program the project builds, as its Make target.
readonly PROGRAMS=(PRICETST PARSETST)

# Builds one test program, incrementally. One that doesn't build hasn't
# run, so it isn't red: it shows the build's output, says so and returns
# 3.
build() {
  local output
  if output="$(make --no-print-directory "build/$1" 2>&1)"; then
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
  run_tests "build/${program}" "${names[@]}"
}

# Runs a test program, its errors after its output. A call to a program
# that doesn't exist yet hasn't tested anything, so it isn't red: it says
# so and returns 3.
run_tests() {
  local errors status=0
  {
    errors="$("$@" 2>&1 >&3)" || status=$?
  } 3>&1
  [[ -z ${errors} ]] || printf '%s\n' "${errors}" >&2
  if [[ ${errors} == *"libcob: "*"not found"* ]]; then
    echo "test-one: $1 calls a program that doesn't exist, so this isn't" \
      "red: add its stub" >&2
    return 3
  fi
  return "${status}"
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

COBOL has no modules, so the build enforces what it can of the layers, as
the [architecture guide](../../../architecture/README.md#enforce-it) asks,
and `scripts/check` checks the rest. Give each layer its own directory, with
its entry points at the top: the programs other layers may `CALL`, and, in
`copy`, the copybooks they may `COPY`, such as the records those programs
take. Everything else goes under `internal`. The names are examples: replace
them with the layers in the project's `design.md`.

```text
core/GREET.cob              an entry point
core/copy/GREETREC.cpy      the record GREET takes
core/internal/FMTNAME.cob   a program only the core calls
core/internal/FMTREC.cpy    a copybook only the core copies
core/tests/TGREET.cob       the core's tests
adapters/SHOW.cob           an edge, which calls GREET
adapters/copy/SHOWREC.cpy   the record SHOW takes
```

The build enforces the copybooks. `cobc -I` adds a directory to the ones a
`COPY` searches. Compile each layer with its own `copy` directory, its
`internal` one if it has one, and the `copy` directory of each layer it may
use. Compile its tests with only its own `copy`. `scripts/check` runs the
build, with the [compiler warnings](#compiler-warnings) flags too:

```sh
rm -rf build
mkdir -p build/core build/adapters build/tests
for f in core/*.cob core/internal/*.cob; do
  cobc -c -std=cobol2014 -I core/copy -I core/internal \
    -o "build/core/$(basename "$f" .cob).o" "$f"
done
for f in adapters/*.cob; do
  cobc -c -std=cobol2014 -I adapters/copy -I core/copy \
    -o "build/adapters/$(basename "$f" .cob).o" "$f"
done
for f in core/tests/*.cob; do
  cobc -x -std=cobol2014 -I core/copy \
    -o "build/tests/$(basename "$f" .cob)" "$f" build/core/*.o
done
```

A `COPY` of an edge's copybook in the core, or of an internal copybook in an
edge or a test, fails to compile with `SHOWREC: No such file or directory`.
cobc also searches the directory it runs in, so a `COPY` that names a path,
such as `COPY "core/internal/FMTREC.cpy"`, or a library, such as
`COPY FMTREC IN "core/internal"`, gets around the copy path. Fail
`scripts/check` on either. A breach prints the file, the line and the
`COPY`:

```sh
if grep -rniE -e "COPY[[:space:]]+[\"'][^\"']*/" \
    -e 'COPY[[:space:]]+[A-Z0-9-]+[[:space:]]+(IN|OF)[[:space:]]' \
    core adapters cli; then
  echo 'COPY a copybook by its name alone' >&2
  exit 1
fi
```

Nothing limits a `CALL`: a program can call any other by name, wherever it's
compiled. Only a nested program is hidden. Without `COMMON`, only the
program that contains it can call it, so a helper that one program calls can
be nested inside it. For the rest, `scripts/check` matches each literal
`CALL` against the programs its caller may not call. The
[file rules](coding-style.md#files) give each program its file's name, so
the check finds them by file. The core calls no edge. Only the core's own
programs call its internal ones, so its tests, like the edges, go through
its entry points. A breach prints the file, the line and the `CALL`:

```sh
# Prints a pattern that matches a literal CALL of each program in the
# given directories. Each program is named after its file.
call_patterns() {
  find "$@" -name '*.cob' |
    sed -E "s|.*/||; s|\.cob$||; s|.*|CALL[[:space:]]+[\"']&[\"']|"
}

if grep -rniE -f <(call_patterns adapters cli) core; then
  echo 'the core calls an edge program' >&2
  exit 1
fi
if grep -rniE -f <(call_patterns core/internal) adapters cli core/tests
then
  echo 'call the core through its entry points' >&2
  exit 1
fi
```

Repeat the second check for each layer with an `internal` directory.

A `CALL` of a data name, such as `CALL WS-PROGRAM`, picks its program at run
time, so no check can see where it goes. Review must catch any that can
reach an edge from the core, or an internal program from outside its layer.
When existing code breaks a rule, leave that one file out of the check with
`--exclude=OLDRPT.cob`, or give that one program the internal directory,
with a comment naming the breach and how to fix it.

Keep a breach of each rule as `scripts/breaches/<rule>.patch`, as the
builder does. The build compiles every program in a layer's directory, so a
breach needs only a new file. For the layers, `core/BREACH.cob`:

```cobol
       IDENTIFICATION DIVISION.
       PROGRAM-ID. BREACH.
      * Breaks a boundary rule on purpose: the core calls an edge.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-NAME                     PIC X(20) VALUE "Ada".
       PROCEDURE DIVISION.
       0000-MAIN.
           CALL "SHOW" USING WS-NAME
           END-CALL
           GOBACK.
```

Its patch starts with:

```text
Rule: the core never calls an edge
Fails with: the core calls an edge program
```

## Sources

- [universalmutator](https://github.com/agroce/universalmutator)
- [universalmutator on PyPI](https://pypi.org/project/universalmutator/1.14.1/)
- [GnuCOBOL manual: compiler options](https://gnucobol.sourceforge.io/doc/gnucobol.html)
- [GnuCOBOL Programmer's Guide: nested programs and COMMON](https://gnucobol.sourceforge.io/HTML/gnucobpg.html)
- [GNU Make manual](https://www.gnu.org/software/make/manual/make.html)
