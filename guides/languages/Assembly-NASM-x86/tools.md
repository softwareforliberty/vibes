# x86 Assembly (NASM) Tools

The free/open source tools that lint, format and check x86 Assembly (NASM)
code, and how to run them. They enforce the rules in
[coding-style.md](coding-style.md) and [idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [NASM](https://www.nasm.us/) 2.15 or later | BSD-2-Clause | Linting | Assembling, and linting through its warning classes |
| [GCC](https://gcc.gnu.org/) | GPLv3 | Testing | Building the C test programs |
| [checksec](https://github.com/slimm609/checksec) | BSD-3-Clause | Auditing | Checking that ELF programs keep NX, PIE and RELRO |
| `readelf`, `objdump`, `ld`, `objcopy`, `nm` (GNU Binutils) | GPLv3 | Auditing, Code quality | Inspecting linked programs, reviewing disassembly, and enforcing the layers |
| `llvm-readobj` (LLVM) | Apache-2.0 WITH LLVM-exception | Auditing | Checking Windows images for DEP, ASLR and unwind data |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [kcov](https://github.com/SimonKagstrom/kcov) | GPL-2.0 | Code quality | Measuring line coverage of the tests on Linux |
| [DynamoRIO](https://dynamorio.org/) (drcov) | BSD-3-Clause | Code quality | Measuring line coverage of the tests on Linux and Windows |
| [universalmutator](https://github.com/agroce/universalmutator) | Apache-2.0 | Code quality | Mutation testing |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`universalmutator.rules`](universalmutator.rules) | universalmutator |

## Assembler warnings

Assembler warnings are the lint gate. Code must assemble with **no warnings**
using at least these flags:

```sh
# 64-bit ELF (Linux, BSD)
nasm -f elf64 -g -F dwarf -w+all -w-reloc -w+error -o buf.o buf.asm

# 32-bit ELF
nasm -f elf32 -g -F dwarf -w+all -w-reloc -w+error -o buf.o buf.asm

# 64-bit Windows
nasm -f win64 -g -F cv8 -w+all -w-reloc -w+error -o buf.obj buf.asm
```

- `-w+all` turns on every warning class, and `-w+error` turns warnings into
  errors, so a warning can't slip through a build.
- `-w-reloc` turns off the `reloc-*` classes, which are off by default. They
  report every relocation left for the linker, so they fire on every call to
  another file and every RIP-relative reference to data in another section,
  which is normal, correct code.
- NASM 2.16.02 added the `reloc-*` classes. NASM 2.15 and 2.16.01 don't have
  them, so `-w+all` can't turn them on there, and `-w-reloc` only prints
  `unknown warning name: reloc`. Leave it out for those versions. A script
  that must work with either can choose for itself:

  ```sh
  # -w-reloc where this NASM has the reloc classes: 2.16.02 and later.
  reloc='-w-reloc'
  if nasm -f elf64 -w+all -w-reloc -o /dev/null /dev/null 2>&1 |
    grep -q 'unknown warning'; then
    reloc=''
  fi
  nasm -f elf64 -g -F dwarf -w+all $reloc -w+error -o buf.o buf.asm
  ```

  `-w+all` is needed in the test: without it, NASM doesn't report an
  unknown warning name at all. Every other command in this guide that has
  `-w-reloc` takes `$reloc` the same way.
- `-g` with the format's debug format (`dwarf` or `cv8`) lets debuggers and
  profilers map addresses back to source lines.
- When a warning is a deliberate exception, turn it off for those lines only,
  with `[warning push]`, `[warning -<class>]` and `[warning pop]`, plus a
  comment explaining why. Apart from `reloc`, never turn a warning off for
  the whole build.
- When reviewing instruction encodings, generate a listing with
  `-l buf.lst`.

## Auditing

### Security analysis

No maintained FOSS static analyzer reads assembly source, so audit the linked
program instead. One assembly object can turn off a protection for the whole
program it's linked into.

On ELF, run checksec on every program or shared library that links the
assembly, and check that NX, PIE and full RELRO are all enabled. An object
without the non-executable stack marker makes the whole stack executable, so
also fail the build when the stack segment is executable:

```sh
checksec file build/app
if readelf -lW build/app | grep -q 'GNU_STACK.*RWE'; then
  echo 'build/app has an executable stack' >&2
  exit 1
fi
```

Bare-metal images have no PIE or RELRO, so check only that no segment is
both writable and executable, as described in the
[linker script tools](../../build/Linker-GNU-ld/tools.md#security-analysis).

On Windows, check that the linked image opts in to DEP and ASLR, and that
every routine that needs unwind data has it:

```sh
llvm-readobj --file-headers build/app.exe
llvm-readobj --unwind build/buf.obj
```

The file headers' DLL characteristics must include `NX_COMPAT`,
`DYNAMIC_BASE` and `HIGH_ENTROPY_VA`. The unwind listing must have an entry
for every routine that calls others or changes `rsp`, or exceptions and
debuggers can't walk the stack through it.

### Dependency vulnerabilities

Assembly has no package manager, so there are no third-party dependencies to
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

No maintained FOSS tool measures complexity in assembly, and lizard doesn't
read it. The closest check is the disassembly, which shows each routine's
length and every branch for review:

```sh
objdump -d --no-show-raw-insn build/buf.o
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format nasm --min-tokens 50 --exit-code 1 src
```

### Coverage

Compiler coverage (`gcov`, `llvm-cov`) only instruments C, so it can't see
inside an assembly routine. Measure the routines' coverage from the C test
harness (see [Testing](idioms.md#testing)) under a binary-instrumentation
tool instead. It maps each executed instruction back to its source line
through the debug information the assembler records.

On Linux, kcov runs the tests and writes HTML and Cobertura reports:

```sh
kcov --include-path=src build/coverage build/tests
```

On Linux and Windows, DynamoRIO's drcov records the executed code, and
drcov2lcov turns its logs into an lcov report:

```sh
drrun -t drcov -- build/tests
drcov2lcov -dir . -output build/coverage.info -src_filter src
```

### Mutation testing

universalmutator makes small changes to the code, such as turning `jge` into
`jg`, and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. No maintained mutation
testing tool is written for x86 assembly. universalmutator works on any
language, because it rewrites the source text with regular expressions, so it's
only as good as its rules.

[`universalmutator.rules`](universalmutator.rules) holds the rules for x86.
They move and flip the condition of each jump, `setcc` and `cmovcc`, swap `add`
and `sub` and `inc` and `dec`, change immediates by one, and delete
instructions. They leave comments, directives and labels alone, since changing
those only breaks the build or changes nothing. Pass it with `--only`: the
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
files=$(git diff --name-only --diff-filter=d origin/main... -- 'src/*.asm')
for f in $files; do
  d=.mutants/$f
  mkdir -p "$d"
  mutate "$f" --only universalmutator.rules --mutantDir "$d" \
    --cmd "nasm -f elf64 -w+all -w-reloc -w+error -o $d/check.o $f"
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

- Replace `make test` with the project's test command that builds and runs the
  C test harness. It must rebuild from source, since each mutant replaces the
  file on disk.
- `--cmd` drops the mutants that don't assemble, so a build failure isn't
  counted as a kill. It uses the flags from
  [Assembler warnings](#assembler-warnings), and writes the object into the
  mutant directory: NASM deletes its output file when assembly fails, and run
  as root it would delete `/dev/null`. Name the file in `--cmd`, not the
  `MUTANT` placeholder, which crashes version 1.14.1.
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
$ diff src/grade.asm .mutants/src/grade.asm/grade.mutant.4.asm
10c10
< 	jge	.grade_a
---
> 	jg	.grade_a
```

Read it as a missing test: here, the jump to the top grade follows
`cmp edi, 90`, and no test passes exactly 90, so the boundary isn't pinned
down. Write the test that fails on the mutant, not one that just runs the line.
A mutant that can't change behavior needs no test; the threshold allows for
it.

### Testing

The routines are tested through C, as [Testing](idioms.md#testing) says, so the
runner is the [C guide's](../C/tools.md#testing): a test program the project
builds, with no framework, linked to the routine. One program tests each
module, such as `price_tests` for `src/price.asm`. It holds a table of test
names and functions, and runs the tests named on its command line, or every
test when given none. Checked with NASM 2.16.03, GCC 14.2.0, GNU Make 4.4.1 and
Cppcheck 2.17.1 on x86-64 Linux, and its script with Bash 5.2.37, shfmt 3.8.0
and ShellCheck 0.10.0.

```sh
make build/price_tests                       # build only this program
build/price_tests                            # run one test program
build/price_tests heavy_parcel               # run one test by name
build/price_tests light_parcel heavy_parcel  # run several, in that order
build/price_tests --list                     # list its tests, one per line
```

- Assembly has no convention that pairs a source file with its tests: name the
  program after the module, as the makefile's pattern rule expects. `make`
  assembles and builds only what changed, in `build/`, with the Assembler
  warnings flags for the routine and the C guide's for the program.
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
- The programs read and write no files, and need no network. Run each under
  the Coverage commands above, with their output outside `build/`.

`scripts/test-one` takes `<program>` to run a whole test program, and
`<program>:<test>` to run one test, giving each name only to its own
program. It exits 2, naming it, for a program the project doesn't build,
and passes on the programs' exit status. With no argument it lists every
test as `<program>:<test>`, from each program's `--list`. The names are
the same for one program.

An example for two routines, `price_shipping()` in `src/price.asm` and
`parse_digit()` in `src/parse.asm`. `tests/runner.h` and `tests/runner.c`
are the runner of the [C guide's example](../C/tools.md#testing),
unchanged, and `src/price.h` declares `int price_shipping(int weight)`. The
first routine, its test program, the makefile and the script follow. The
other program has the same shape.

`src/price.asm`:

```nasm
; price.asm - price_shipping(): the shipping price of a parcel.

default rel

global	price_shipping

section .text

; int price_shipping(int weight): 500 for a weight over 5, else 200.
price_shipping:
	mov	eax, 200
	mov	edx, 500
	cmp	edi, 5
	cmovg	eax, edx		; weight > 5
	ret

section .note.GNU-stack noalloc noexec nowrite progbits
```

`tests/price_tests.c`:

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

The makefile rules, with the standard header from the
[Make guide](../../build/Make/idioms.md#the-standard-header) above them:

```make
BUILD_DIR ?= build

CC := gcc

all_asflags := -f elf64 -g -F dwarf -w+all -w-reloc -w+error
all_cflags := -Isrc -Itests -std=c99 -Wall -Wextra -Wvla -g

# The routines, assembled as the guide's warning flags say.
$(BUILD_DIR)/obj/%.o: src/%.asm
	mkdir -p $(@D)
	nasm $(all_asflags) -MD $(@:.o=.d) -MP -o $@ $<

# A test program links the runner and the routine it tests: price_tests
# tests src/price.asm, and includes src/price.h.
$(BUILD_DIR)/%_tests: tests/%_tests.c tests/runner.c tests/runner.h \
    src/%.h $(BUILD_DIR)/obj/%.o
	mkdir -p $(@D)
	$(CC) $(all_cflags) -o $@ tests/$*_tests.c tests/runner.c \
	    $(BUILD_DIR)/obj/$*.o

-include $(wildcard $(BUILD_DIR)/obj/*.d)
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
readonly PROGRAMS=(price_tests parse_tests)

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

The linker enforces the layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks, with
`ld`, `objcopy` and `nm` from GNU Binutils. Assembly has no modules: `global`
makes a symbol visible to every object in the program, and `extern` reaches
any of them. A layer's own files call each other through global symbols, so
`global` can't mark the layer's boundary. Nor can `hidden`
(`global name:function hidden`): it keeps a symbol out of a shared library's
exports, but every object linked into that library or program still sees it.

Instead, build each layer as one object that exports only its entry points.
Keep each layer's sources in its own directory under `src`, and list its
entry points in an `exports.txt` beside them, one symbol per line. `#` starts
a comment. The layer names are examples: replace them with the layers in the
project's `design.md`. `src/core/exports.txt`:

```text
# The core's entry points, declared in src/core/price.h.
price_parse
```

The build assembles each layer's files, joins them into one object with a
partial link (`ld -r`), and has `objcopy` make every other global symbol
local. It clears each layer's directory first, so an object left over from a
deleted file can't slip in:

```sh
for layer in core adapters cli; do
  rm -rf "build/$layer"
  mkdir -p "build/$layer"
  for f in "src/$layer"/*.asm; do
    nasm -f elf64 -g -F dwarf -w+all -w-reloc -w+error \
      -o "build/$layer/$(basename "$f" .asm).o" "$f"
  done
  ld -r -o "build/$layer.o" "build/$layer"/*.o
  objcopy --keep-global-symbols="src/$layer/exports.txt" "build/$layer.o"
done
```

Link the program from the layer objects. Link each layer's tests as their
own program, with that layer's object alone, so they see only its entry
points, as callers do:

```sh
gcc -o build/app build/cli.o build/adapters.o build/core.o
gcc -o build/core_tests tests/core/*.c build/core.o
```

The core's own files still share `digit_value`, because the partial link
joins them before `objcopy` hides it. An edge or a core test that uses it
fails to link, and the linker names the symbol and where it's used:
``undefined reference to `digit_value'``.

The core's tests link the core alone, so they also fail when the core uses
an edge. To fail with the rule's name, `scripts/check` also checks the layer
objects, after the loop above and before linking: no symbol the core leaves
undefined may be one an edge defines.

```sh
nm -u build/core/* | awk 'NF > 1 {print $NF}' | sort -u >build/core.uses
for edge in adapters cli; do
  nm -g --defined-only "build/$edge"/* | awk 'NF > 1 {print $NF}' |
    sort -u | comm -12 build/core.uses - >build/core.breach
  if [ -s build/core.breach ]; then
    sed "s/^/the core must not use $edge: /" build/core.breach >&2
    exit 1
  fi
done
```

A breach prints each symbol, such as
`the core must not use adapters: console_write`. To prove it bites, add a
core file that refers to an edge, and keep it as
`scripts/breaches/core-uses-edge.patch`:

```text
Rule: the core never uses an edge
Fails with: the core must not use adapters: console_write
diff --git a/src/core/leak.asm b/src/core/leak.asm
new file mode 100644
index 0000000..0f95c78
--- /dev/null
+++ b/src/core/leak.asm
@@ -0,0 +1,11 @@
+; leak.asm - Breach: the core refers to an edge.
+
+bits 64
+default rel
+
+extern	console_write
+
+section .data
+leak:	dq	console_write
+
+section .note.GNU-stack noalloc noexec nowrite progbits
```

Prove the entry points the same way, with a file such as
`src/adapters/peek.asm` that refers to `digit_value`. It fails with
``undefined reference to `digit_value'``.

On Windows, the partial link drops the CodeView debug information that
`-F cv8` writes, so don't use it there. Assemble with `-f win64` into
`build/<layer>` as above, compile the tests into `build/tests`, and link the
program from those objects. The layer check above works on them unchanged.
Check the entry points with `nm` too, after the layer check: it lists each
layer's internal symbols, its globals that aren't in `exports.txt`, and fails
when any object outside the layer, tests included, uses one:

```sh
: >build/breaches.txt
for layer in core adapters cli; do
  awk 'NF && $1 !~ /^#/ {print $1}' "src/$layer/exports.txt" | sort -u \
    >"build/$layer.exports"
  nm -g --defined-only "build/$layer"/* | awk 'NF > 1 {print $NF}' |
    sort -u | comm -23 - "build/$layer.exports" >"build/$layer.internal"
done
for obj in build/*/*; do
  owner=${obj#build/}
  owner=${owner%%/*}
  for layer in core adapters cli; do
    if [ "$layer" != "$owner" ]; then
      nm -u "$obj" | awk 'NF > 1 {print $NF}' | sort -u |
        comm -12 - "build/$layer.internal" |
        sed "s|.*|$obj uses &, internal to $layer|" >>build/breaches.txt
    fi
  done
done
if [ -s build/breaches.txt ]; then
  cat build/breaches.txt >&2
  exit 1
fi
```

A breach names the object and the symbol, such as
`build/adapters/peek.obj uses digit_value, internal to core`.

The linker checks names, not addresses. An entry point that hands out the
address of an internal routine or table, a file that reaches into another
layer's data at a fixed offset, and a file that includes another layer's
private `.inc` file for its constants and macros all pass, so review must
catch them. When existing code must use an internal symbol, add it to that
layer's `exports.txt`, with a comment naming the breach and how to fix it.
That opens it to every caller: neither check can exempt a single one. This
was checked with NASM 2.16.03 and GNU Binutils 2.44.

## Sources

- [universalmutator](https://github.com/agroce/universalmutator)
- [universalmutator on PyPI](https://pypi.org/project/universalmutator/1.14.1/)
- [GNU ld: command-line options](https://sourceware.org/binutils/docs/ld/Options.html),
  for partial linking with `-r`
- [GNU objcopy](https://sourceware.org/binutils/docs/binutils/objcopy.html)
- [GNU nm](https://sourceware.org/binutils/docs/binutils/nm.html)
- [GNU Make manual](https://www.gnu.org/software/make/manual/make.html)
