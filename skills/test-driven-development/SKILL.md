---
name: test-driven-development
description: >-
  Writes code test-first using the red-green-refactor cycle. Use when adding a
  feature or new behavior, fixing a bug, or changing code that needs a safety
  net, in any language.
---

# Test-Driven Development

Write a failing test, make it pass with the simplest code that works, then
clean up. Repeat in small steps. Every piece of behavior is driven by a test
that was seen to fail first, so the tests prove what the code does and protect
it from regressions.

**Where the project keeps its scripts:** a project may name its own in
`.vibes-entry-points` at its root. `scripts/check`, `scripts/check-file`,
`scripts/test-one`, `scripts/audit` and `scripts/check-cleanup` here then
stand for the scripts it names, which take the same arguments.
`"${CLAUDE_PLUGIN_ROOT}/bin/entry-point" test-one`, run from the root,
prints the one for a job: `gate`, `file-check`, `test-one`, `audit` or
`cleanup`.

## When to use this skill

- **New behavior:** a feature, an endpoint, a function, a rule.
- **Bug fixes:** reproduce the bug with a failing test before touching the
  code.
- **Risky changes:** before refactoring code that has no tests, add tests that
  pin down its current behavior. Such a test passes at once, since the code
  already does what it checks, so it can't be seen to fail. Check that it
  can, as the Red step says for a test that passes straight away: by reading
  the code it covers, and where the project runs mutation testing, by the
  mutants it kills, never by breaking the code by hand.

Skip it only for throwaway spikes. When a spike turns into real code, rewrite
it test-first.

## Before you start

1. **Find how the project runs its tests.** Look for the test command in the
   README, the build file or CI config. For the standard test, coverage and
   lint tools of each language, see that language's `tools.md` in
   [`guides/`](../../guides/), for example the
   [Python tools](../../guides/languages/Python/tools.md).
2. **Start from green.** When the project has a commit gate, the last
   commit passed it, so the suite was green: there's nothing to run.
   Otherwise run the existing suite once and confirm it passes. If it
   doesn't, stop and report it: you can't tell your failures from existing
   ones.
3. **Write a test list.** Break the task into small behaviors, one line each,
   ordered from simplest to hardest. Edge cases and error cases are
   behaviors on the list too. Add to the list as you discover more; don't try to finish it up front.
   When the task has a spec, the list covers every requirement in it, and a
   behavior you discover goes into the spec before it goes on the list.
4. **Name the requirements each test covers.** When the task has a spec
   with requirement ids, each test says which it covers in a comment, with
   the spec's directory name, such as `# Covers: order-export R1, R4`. A
   project with the commit gate checks these with
   `scripts/check-requirements`, so every requirement gets a test and no
   test claims one that doesn't exist.

## The cycle

Work through the test list one behavior at a time. (The vibe workflow's
rebuild plan groups several behaviors into one entry, one piece of code and
its tests, which is still built one behavior at a time.) Each pass through the cycle
should take minutes, not hours.

Run tests with the runner's quiet option, such as `pytest -q` or
`cargo test -q`, so a passing run prints a line, not a page, and a failing
one still shows each failure in full. While you work, run the one test or
module you're changing; the gate runs the rest before each commit. When the
project has `scripts/test-one`, run it with that, such as
`scripts/test-one tests/test_parse.py::test_bad_status`, since it builds
and runs the test as the gate does; with no argument it lists what it can
run. Never run `scripts/check` to see one test.

### 1. Red: write one failing test

- Write a single test for the next behavior on the list, and nothing else:
  one aspect of it, isolated, so the test has one reason to fail. Write it
  the way callers will use the code, so it shows the interface you want.
- **Make it compile and run first.** Everything the test names must exist
  before it runs: the file, the header, the class, the function with its
  signature, and a body that does nothing but return, with an empty or
  default value where it returns one. Add that stub with the test, not
  after it. The code builds, the test runs, and only its assertion can
  fail. The stub builds without warnings too, since the gate treats them
  as errors: mark each parameter it doesn't use yet the language's way,
  such as `[[maybe_unused]]` in C++, `(void)weight;` in C, a leading `_`
  in Rust or Python, or `_ = weight` in Go and Zig, never by using it,
  which would be writing behavior before red.
- **Run it and watch it fail on its assertion.** Red is an assertion about
  the missing behavior failing, because the stub doesn't do it yet. A
  build that fails, a missing header, file or symbol, an import error, a
  typo or a broken fixture isn't red: it means the stub isn't done. Finish
  it, and run the test again. `scripts/test-one` tells them apart: it
  exits 1 only when a test ran and failed, and 3 when the tests didn't
  build, load or collect. A test you've never seen fail might not be
  able to fail at all. So run it before writing any of the behavior it
  tests, never after writing the two together.
- If it passes straight away, the behavior already exists or the test is
  wrong. Find out which by reading the code that makes it pass, not by
  breaking that code on purpose: if the code really does it, keep the test
  with the work it belongs to, not as a step of its own. Where the project
  runs mutation testing, it finds tests that can't fail far more cheaply
  than breaking the code by hand.

### 2. Green: make it pass

- Write the **simplest code that makes the test pass**, even if it's naive:
  the one aspect the test pins, in the stub's body. The next test pins the
  next aspect, fails on it, and makes you write that one.
  Hard-coding a value is fine when only one test needs it; the next test will
  force the general version.
- Don't add behavior no test asks for. If you think of something else the
  code should do, add it to the test list instead.
- Run the test, then the other tests your change could break, by name, with
  `scripts/test-one` where the project has it. Everything you run must pass
  before you move on. The gate runs the whole fast suite when you commit,
  so don't run it yourself first.

### 3. Refactor: clean up while green

- Improve names, remove duplication and simplify, in both the code and the
  tests. Follow the language's `coding-style.md` and `idioms.md` in `guides/`.
- Change structure only, never behavior. Run the tests after each small
  step, so a failure points at the step that caused it.
- Stop refactoring when the code is clear. Then pick the next test from the
  list.

### 4. Commit at green

Commit at green, once a piece of behavior is complete: its tests and the
code that makes them pass, refactored, in one commit. In the vibe workflow
that's one entry of the rebuild plan. A refactor of code that's already
committed, with behavior unchanged, gets a commit of its own. Never commit
with failing tests. See the
[atomic commits](../atomic-commits/SKILL.md) skill for how to shape each
commit. If the project has a [commit gate](../commit-gate/SKILL.md), it runs
the linters and the fast tests on every commit and blocks any commit that
fails; `scripts/check --all` runs the slow tests too.

## Fixing a bug

1. Write a test that reproduces the bug and fails. Name it after the correct
   behavior, not the bug: `test_total_includes_shipping`, not
   `test_bug_123`.
2. Confirm it fails the way the bug report describes.
3. Fix the code until the test passes, then run the other tests the fix
   could break, by name. The gate runs the rest when you commit.
4. Commit the test and the fix together, so the history shows both.

## Writing good tests

- **One behavior per test.** A test should have one reason to fail. Several
  assertions are fine when they check the same behavior.
- **Name the behavior.** The name says what the code does in which
  situation: `returns_empty_list_when_no_orders_match`. A failing test's name
  should explain the failure.
- **Arrange, act, assert.** Set up the inputs, run the one thing under test,
  then check the result, in that order and with no logic in between.
- **Test through the public interface.** Test what callers see, not private
  functions or internal state. Tests tied to the implementation break on
  every refactor and stop being a safety net.
- **Keep tests fast and deterministic.** No real network, no sleeping, no
  dependence on the clock, the order tests run in, or shared state. Inject
  the clock, random source and other collaborators so tests can control them.
- **Fake only at the boundaries.** Replace slow or external things such as the
  network, the file system or a payment service. Don't mock code you own just
  to isolate a function: test the real collaborators together.
- **Keep test code clean.** Tests follow the same style guide as production
  code. Extract helpers for repeated setup, but keep each test readable on
  its own.

## When a test is hard to write

Difficulty writing a test is feedback about the design, not a reason to skip
the test.

- **Too much setup** means the code has too many dependencies. Split it, or
  pass the dependencies in.
- **Can't observe the result** means the code hides its effect. Return a
  value, or expose the effect through a collaborator you can replace in the
  test.
- **Needs a private function** means that function is its own unit. Move it
  somewhere it can be tested publicly.

## Anti-patterns

- **Writing tests after the code.** They tend to confirm what the code does,
  not what it should do, and are never seen to fail.
- **Changing a test to make it pass.** Only change a test when the requirement
  changed. Otherwise fix the code.
- **Big steps.** A test that needs an hour of code before it passes was too
  big. Back out, and write a smaller test.
- **Skipping the refactor step.** The code works but gets harder to change
  with every cycle.
- **Chasing coverage.** Coverage shows what isn't tested; it doesn't prove
  what is. Write tests for behavior, and let coverage follow. The `guides/`
  tools set an 80% branch-coverage minimum as a floor, not a goal.

## Checklist

Before saying the work is done:

- [ ] Every behavior on the test list has a test, and each was seen to fail
      on its assertion before it passed, except a test that pins down
      existing behavior before a refactor, checked as Red says.
- [ ] The full test suite passes, not just the new tests.
- [ ] The language's linters and coverage check pass (see its `tools.md`).
- [ ] No test was weakened or deleted to get to green.
- [ ] Each commit pairs tests with the code they cover, and every commit is
      green.
