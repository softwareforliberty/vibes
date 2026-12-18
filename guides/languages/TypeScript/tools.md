# TypeScript Tools

The free/open source tools that lint, format and check TypeScript code, and
how to run them. They enforce the rules in [coding-style.md](coding-style.md)
and [idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [Prettier](https://prettier.io/) | MIT | Formatting | Formatting (shared with JavaScript, HTML and CSS) |
| [TypeScript](https://www.typescriptlang.org/) compiler (`tsc`) | Apache-2.0 | Linting | Type checking |
| [ESLint](https://eslint.org/) with [typescript-eslint](https://typescript-eslint.io/) | MIT | Linting, Auditing | Linting for bugs, unsafe types and unsafe patterns |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [npm](https://github.com/npm/cli) (`npm audit`) | Artistic-2.0 | Auditing | Checking packages against the npm advisory database |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [Knip](https://knip.dev/) | ISC | Code quality | Finding unused files, exports, types and dependencies |
| [Node.js test runner](https://nodejs.org/docs/latest/api/test.html) (`node --test`) | MIT | Testing | Running the tests, with their types stripped |
| [c8](https://github.com/bcoe/c8) | ISC | Code quality | Measuring test coverage |
| [StrykerJS](https://stryker-mutator.io/docs/stryker-js/introduction/) | Apache-2.0 | Code quality | Mutation testing |
| [dependency-cruiser](https://github.com/sverweij/dependency-cruiser) | MIT | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, through EditorConfig |
| [`.prettierrc.json`](.prettierrc.json) | Prettier |
| [`tsconfig.json`](tsconfig.json) | `tsc` and typescript-eslint |
| [`eslint.config.js`](eslint.config.js) | ESLint |
| [`.npmrc`](.npmrc) | npm (`npm audit`) |
| [`knip.json`](knip.json) | Knip |
| [`.c8rc.json`](.c8rc.json) | c8 |
| [`stryker.config.json`](stryker.config.json) | StrykerJS |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`.opengrep/typescript.yaml`](.opengrep/typescript.yaml) | Opengrep |

## Configuration

Code must pass all three checks with **no errors or warnings**:

```sh
npx prettier --check .
npx tsc --noEmit
npx eslint .
```

Prettier uses the same `.prettierrc.json` as the
[JavaScript tools](../JavaScript/tools.md#configuration), so TypeScript and
JavaScript are formatted identically.

`tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "es2022",
    "module": "nodenext",
    "types": ["node"],
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "exactOptionalPropertyTypes": true,
    "noImplicitOverride": true,
    "noImplicitReturns": true,
    "noFallthroughCasesInSwitch": true,
    "verbatimModuleSyntax": true,
    "erasableSyntaxOnly": true,
    "rewriteRelativeImportExtensions": true,
    "isolatedModules": true,
    "skipLibCheck": true,
    "rootDir": "src",
    "outDir": "dist"
  },
  "include": ["src"]
}
```

- `strict` turns on every strict check, including `noImplicitAny` and
  `strictNullChecks`. The options after it add checks `strict` leaves out,
  such as treating `items[i]` as possibly `undefined`.
- `types` loads the Node.js types from `@types/node`, which the tests need.
  TypeScript 6 and later load no `@types` package unless it's listed here.
- `verbatimModuleSyntax` makes [`import type`](coding-style.md#imports-and-exports)
  required for type-only imports.
- `erasableSyntaxOnly` rejects `enum`, `namespace` and parameter properties,
  as the [style guide](coding-style.md#forbidden-constructs) requires, so
  Node.js can run the source by stripping the types.
- `rewriteRelativeImportExtensions` turns the `.ts` extension in relative
  imports into `.js` in the compiled output.
- `rootDir` and `outDir` compile `src/` into `dist/` with the same layout.
  TypeScript 6 and later stop with an error if `rootDir` is missing when the
  sources aren't next to `tsconfig.json`.
- For browser code, add `"lib": ["es2022", "dom", "dom.iterable"]` and set
  `"module": "es2022"` with `"moduleResolution": "bundler"` if a bundler
  resolves imports.

`eslint.config.js`:

```js
import js from '@eslint/js';
import tseslint from 'typescript-eslint';

export default [
  js.configs.recommended,
  ...tseslint.configs.strictTypeChecked,
  ...tseslint.configs.stylisticTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      curly: ['error', 'all'],
      eqeqeq: ['error', 'always'],
      'func-style': ['error', 'declaration', { allowArrowFunctions: true }],
      'no-eval': 'error',
      'no-new-func': 'error',
      'no-param-reassign': 'error',
      'no-shadow': 'off',
      'no-var': 'error',
      'object-shorthand': 'error',
      'prefer-arrow-callback': 'error',
      'prefer-const': 'error',
      'prefer-object-has-own': 'error',
      'prefer-template': 'error',
      '@typescript-eslint/consistent-type-imports': 'error',
      '@typescript-eslint/explicit-module-boundary-types': 'error',
      '@typescript-eslint/no-floating-promises': [
        'error',
        {
          allowForKnownSafeCalls: [
            {
              from: 'package',
              name: ['describe', 'it', 'suite', 'test'],
              package: 'node:test',
            },
          ],
        },
      ],
      '@typescript-eslint/no-shadow': 'error',
      '@typescript-eslint/switch-exhaustiveness-check': 'error',
    },
  },
  {
    ...tseslint.configs.disableTypeChecked,
    files: ['**/*.js'],
  },
];
```

- The rules repeat the [JavaScript ESLint rules](../JavaScript/tools.md#configuration),
  except where typescript-eslint replaces a core rule with a type-aware
  version: `no-shadow`, `no-implied-eval`, `no-throw-literal` and
  `prefer-promise-reject-errors`. The `strictTypeChecked` set includes the
  type-aware versions of the last three.
- `strictTypeChecked` also bans `any`, non-null assertions and floating
  promises, as the [style guide](coding-style.md#forbidden-constructs) and
  [JavaScript idioms](../JavaScript/idioms.md#async-code) require.
- The `no-floating-promises` option allows the `test()` and `describe()`
  calls from `node:test`: they return promises the test runner awaits.
- The last block turns off type-aware rules for JavaScript files, such as
  `eslint.config.js` itself, which `tsconfig.json` doesn't include.
- `eslint.config.js` is an ES module, like all code in this guide, so the
  project's `package.json` sets `"type": "module"`.
- Prettier owns layout, and ESLint checks only for bugs and unsafe patterns,
  so the two never conflict.
- typescript-eslint supports each new TypeScript release some time after
  it ships. Pin `typescript` to a version in the range typescript-eslint's
  peer dependency allows, or `npm install` fails.

## Auditing

### Security analysis

The ESLint [configuration](#configuration) rejects `eval()`, implied `eval()`
and `new Function()`, and typescript-eslint's `no-unsafe-*` rules stop
`any`-typed outside data from flowing into calls and assignments unchecked.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

The starter rules in
[`.opengrep/typescript.yaml`](.opengrep/typescript.yaml) reject markup
assigned to `innerHTML` or `outerHTML`, markup passed to
`insertAdjacentHTML()`, and shell commands run with `exec()`, as the
[JavaScript idioms](../JavaScript/idioms.md#the-dom) forbid. Add a rule for
each new unsafe pattern you find.

### Dependency vulnerabilities

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads `package-lock.json`, `yarn.lock` and
`pnpm-lock.yaml` and checks every pinned version against the OSV database.

```sh
osv-scanner scan source -r .
```

`npm audit` checks the same lockfile against the npm advisory database, and
comes with npm. [`.npmrc`](.npmrc) sets `audit-level=low`, so it fails on any
vulnerability rated low or above:

```sh
npm audit
```

```ini
audit-level=low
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
lizard -l typescript -C 10 -L 60 -w src
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format typescript --min-tokens 50 --exit-code 1 src
```

### Dead code

Knip follows the imports from each entry point and reports files nothing
imports, exports and types nothing uses, and dependencies in `package.json`
that no file needs. The compiler's `noUnusedLocals` and
`noUnusedParameters` options are left off, because ESLint's
`@typescript-eslint/no-unused-vars` (in `strictTypeChecked`) reports the
same problems without blocking a build mid-edit.

```sh
npx knip
```

Knip finds the test files, and the tools a project uses, from the
`package.json` scripts that run them. Run the checks on this page from
scripts, such as `"test": "c8 node --test 'src/**/*.test.ts'"`, or Knip
reports them as unused.

For browser code, list each page's entry module in `knip.json`:

```json
{
  "entry": ["src/main.ts"],
  "project": ["src/**/*.ts"]
}
```

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

Node.js 22.18 and later run the `.ts` tests directly by stripping the types,
which keeps line and column positions intact. c8 reads the coverage V8
collects, so it maps straight back to the source. It reads the minimums
from [`.c8rc.json`](.c8rc.json):

```sh
npx c8 node --test 'src/**/*.test.ts'
```

```json
{
  "check-coverage": true,
  "branches": 80,
  "lines": 80
}
```

### Mutation testing

StrykerJS makes small changes to the code, such as turning `>=` into `>`,
and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
`scripts/audit` mutates only the source files changed since the base
branch, and skips the run when there are none:

```sh
files=$(git diff --name-only --diff-filter=d origin/main... \
  -- 'src/*.ts' ':!*.test.ts' | paste -sd, -)
[ -z "$files" ] || npx stryker run --mutate "$files"
```

Install it as development dependencies. This guide was checked with
StrykerJS 10.1.1:

```sh
npm install --save-dev @stryker-mutator/core@10.1.1 \
  @stryker-mutator/tap-runner@10.1.1
```

The TAP runner runs each test file under Node.js, which strips the types
as it does for `node --test`, so no build step or test framework is
needed. It records which test files reach each mutant, and runs only
those. The settings are in [`stryker.config.json`](stryker.config.json):

```json
{
  "$schema": "./node_modules/@stryker-mutator/core/schema/stryker-schema.json",
  "testRunner": "tap",
  "tap": {
    "testFiles": ["src/**/*.test.ts"]
  },
  "reporters": ["clear-text", "progress"],
  "thresholds": { "high": 90, "low": 80, "break": 80 }
}
```

`break` makes the run exit non-zero when the mutation score, the share of
mutants the tests kill, is under 80%. That's the same bar as coverage.
Some mutants can't be killed, because they don't change what the code
does, so 100% is rarely reachable; 80% leaves room for them and still
fails a change whose tests check little.

The report prints each survivor with its file, line and a diff:

```text
[Survived] EqualityOperator
src/price.ts:3:7
-     if (total >= 100) {
+     if (total > 100) {
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. `NoCoverage` means no test reaches the line at
all. If a mutant can't change behavior, disable it on that line with a
`// Stryker disable next-line` comment naming the mutator and the reason,
rather than writing a test that contorts the code.

### Testing

[Node.js's test runner](https://nodejs.org/docs/latest/api/test.html) runs
the tests, in `src/<module>.test.ts` beside each `src/<module>.ts`, by
stripping their types. Checked with Node.js 24.22.3, and the script with
Bash 5.2.37, shfmt 3.8.0 and ShellCheck 0.10.0.

```sh
node --test --test-reporter=spec src/price.test.ts            # one file
node --test --test-reporter=spec --test-name-pattern='heavy parcel' \
  'src/**/*.test.ts'                                          # one test
node --test --test-reporter=spec 'src/core/**/*.test.ts'      # a folder
```

- A source file stands for its test file: `src/price.ts` runs
  `src/price.test.ts`. Nothing is built, and node has no flag to list the
  tests, so the script lists the titles in the `describe`, `it` and `test`
  calls.
- Quote the globs, so node expands them, not the shell. A folder takes a
  glob, not its name. `--test-name-pattern` is a regular expression matched
  against a title, and against the suite titles before it. The script
  escapes each name, so a `(` or `.` in it matches only itself and the
  name it checks is the name it runs. The pattern isn't anchored: a name
  also runs every test whose title contains it, such as `heavy parcel`
  running `heavy parcels`, so name a test by enough of its title to be the
  only one:
  ```bash
  pattern=$(sed 's/[][\.*^$?+(){}|/]/\\&/g' <<<"${name}")
  args+=(--test-name-pattern="${pattern}")
  ```
- A pattern that matches no test is not an error: the runner reports the
  file as one passing test and exits 0. A failing test exits 1. The script
  checks each name against the titles in the files it was given, and exits
  2 for one that matches none, naming it, before it runs anything:
  ```bash
  titles=$(grep -rhoE "\b(describe|it|test)\((\"[^\"]*\"|'[^']*'|\`[^\`]*\`)" \
    --include='*.test.ts' "${roots[@]:-src}" \
    | sed -E 's/^[a-z]+\(.//; s/.$//' || true)
  grep -qF -- "${name}" <<<"${titles}" || {
    echo "unknown test: ${name}" >&2
    status=2
  }
  ```
- `--test-reporter=spec` prints a line for each pass and failure, and a
  failure's assertion in full. Node.js 22 prints TAP by default.
- Node.js doesn't check types, so a type error, such as a call to a
  function with no stub yet, would run, and could even pass. The script
  type-checks first and exits 3 when that fails: the code doesn't
  compile, so the test hasn't run and isn't red. `tsc` stays in the gate
  too. The runner uses no network and writes nothing unless given
  `--experimental-test-coverage`, so leave coverage to `c8`. The type
  check and the escaping haven't been run with Node.js:
  ```bash
  if ! npx --no-install tsc --noEmit; then
    echo "test-one: the code doesn't type-check, so this isn't red:" \
      "finish the stub the test calls" >&2
    exit 3
  fi
  ```

### Architecture

dependency-cruiser follows the imports between the project's own modules
and checks them against rules, so the core can't come to depend on its edges.
It's how TypeScript projects
[enforce their layers](../../../architecture/README.md#enforce-it).

Install it as a development dependency
(`npm install --save-dev dependency-cruiser`). It exits non-zero when any
rule with `error` severity is broken:

```sh
npx depcruise src
```

It parses TypeScript with the project's own `typescript` package, and
supports versions before 7. With TypeScript 7 or later installed, it prints a
`missing-tsc-transpiler` warning, finds no `.ts` files and passes, so pin
`typescript` to 6.x until dependency-cruiser supports 7.

It reads its rules from `.dependency-cruiser.js` in the repository root. They
depend on each project's layers, so there's no template for them here. The
directory names are examples: replace them with the layers in the project's
`design.md`.

```js
export default {
  forbidden: [
    {
      name: 'core-not-to-edges',
      comment: "The core doesn't depend on the edges.",
      severity: 'error',
      from: { path: '^src/core/' },
      to: { path: '^src/(adapters|cli)/' },
    },
    {
      name: 'entry-points-only',
      comment: 'Outside a component, import only its index.ts.',
      severity: 'error',
      from: { path: '^src/([^/]+)', pathNot: '\\.test\\.ts$' },
      to: {
        path: '^src/[^/]+/',
        pathNot: ['^src/$1/', '^src/[^/]+/index\\.ts$'],
      },
    },
    {
      name: 'tests-use-entry-points',
      comment: 'Tests import only index.ts files, as callers do.',
      severity: 'error',
      from: { path: '\\.test\\.ts$' },
      to: { path: '^src/[^/]+/', pathNot: '^src/[^/]+/index\\.ts$' },
    },
    {
      name: 'no-circular',
      comment: 'Modules form no import cycles.',
      severity: 'error',
      from: {},
      to: { circular: true },
    },
  ],
  options: {
    // Type-only imports are dependencies too, so check them as well.
    tsPreCompilationDeps: true,
    tsConfig: { fileName: 'tsconfig.json' },
  },
};
```

The edges may import the core, and the report names each broken rule with
the import that breaks it.

`tsPreCompilationDeps` keeps `import type` lines, which the compiler
removes, in the graph. `tsConfig` lets it resolve any `paths` aliases.

Each component's entry point is the `index.ts` in its directory, such as
`src/core/index.ts`. It can re-export what's kept in the folders behind it,
such as `src/core/internal/`. `entry-points-only` lets code outside a
component import only its `index.ts`, and lets the component's own files
import each other: `$1` stands for the component the importing file is in,
the directory that `from.path` captures. `tests-use-entry-points` holds the
tests to the `index.ts` files too, even in their own component. Name them
`*.test.ts` and keep them in `src/`, so the check finds them. To give a
component more entry points, add their paths to both `pathNot` lists. An
import past the entry point prints:

```text
error entry-points-only: src/adapters/store.ts → src/core/internal/line.ts
```

## Sources

- [Node.js: test runner](https://nodejs.org/docs/latest/api/test.html)
- [Node.js: running tests from the command line](https://nodejs.org/docs/latest/api/test.html#running-tests-from-the-command-line)
- [Node.js: running TypeScript natively](https://nodejs.org/docs/latest/api/typescript.html)
- [StrykerJS documentation](https://stryker-mutator.io/docs/stryker-js/introduction/)
