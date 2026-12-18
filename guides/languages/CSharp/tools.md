# C# Tools

The free/open source tools that lint, format and check C# code, and how to
run them. They enforce the rules in [coding-style.md](coding-style.md) and
[idioms.md](idioms.md).

| Tool | License | Category | Used for |
| --- | --- | --- | --- |
| [.NET SDK](https://github.com/dotnet/sdk) (C# compiler and .NET code analyzers) | MIT | Linting, Auditing, Code quality | Compiling, nullable checks, and code-style, quality and security analysis |
| [dotnet format](https://github.com/dotnet/format) (in the .NET SDK) | MIT | Formatting | Applying the `.editorconfig` formatting and code-style fixes |
| [NuGet Audit](https://learn.microsoft.com/nuget/concepts/auditing-packages) (in the .NET SDK) | Apache-2.0 | Auditing | Checking restored packages against known vulnerabilities |
| [gitleaks](https://github.com/gitleaks/gitleaks) | MIT | Auditing | Finding secrets committed to the repository |
| [Opengrep](https://github.com/opengrep/opengrep) | LGPL-2.1 | Auditing | Security analysis with pattern and taint rules |
| [OSV-Scanner](https://github.com/google/osv-scanner) | Apache-2.0 | Auditing | Checking dependencies against known vulnerabilities |
| [lizard](https://github.com/terryyin/lizard) | MIT | Code quality | Measuring function complexity and length |
| [jscpd](https://github.com/kucherenko/jscpd) | MIT | Code quality | Finding duplicated code |
| [coverlet](https://github.com/coverlet-coverage/coverlet) (coverlet.MTP) | MIT | Code quality | Measuring test coverage, and failing the build below a minimum |
| [dotnet test](https://learn.microsoft.com/dotnet/core/testing/unit-testing-with-dotnet-test) (in the .NET SDK) | MIT | Code quality, Testing | Running the tests, or only the ones named |
| [Stryker.NET](https://stryker-mutator.io/docs/stryker-net/introduction/) | Apache-2.0 | Code quality | Mutation testing |
| [ArchUnitNET](https://github.com/TNG/ArchUnitNET) | Apache-2.0 | Code quality | Enforcing the dependency rules between the project's layers |

## Config files

Copy these files into the repository root. Each one matches the
settings on this page.

| File | Read by |
| --- | --- |
| [`.editorconfig`](.editorconfig) | Editors and IDEs, `dotnet format` and the .NET analyzers |
| [`Directory.Build.props`](Directory.Build.props) | MSBuild, for every project in the repository |
| [`global.json`](global.json) | `dotnet test`, which it runs on Microsoft.Testing.Platform |
| [`.opengrep/csharp.yaml`](.opengrep/csharp.yaml) | Opengrep: starter rules for the [security idioms](idioms.md#security) |
| [`.jscpd.json`](.jscpd.json) | jscpd |
| [`stryker-config.json`](stryker-config.json) | Stryker.NET |

## Configuration

Code must build with **no warnings**, and the formatter must have nothing to
change:

```sh
dotnet format --verify-no-changes
dotnet build
```

Put the shared build settings in `Directory.Build.props` at the repository
root, so every project gets them:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Project>
  <PropertyGroup>
    <Nullable>enable</Nullable>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
    <AnalysisLevel>latest-recommended</AnalysisLevel>
    <EnforceCodeStyleInBuild>true</EnforceCodeStyleInBuild>
    <GenerateDocumentationFile>true</GenerateDocumentationFile>
    <RestorePackagesWithLockFile>true</RestorePackagesWithLockFile>
    <NuGetAudit>true</NuGetAudit>
    <NuGetAuditMode>all</NuGetAuditMode>
    <NuGetAuditLevel>low</NuGetAuditLevel>
  </PropertyGroup>

  <!-- Coverage minimum, for test projects that pass it to coverlet.MTP -->
  <PropertyGroup>
    <CoverletArguments>--coverlet --coverlet-threshold 80 --coverlet-threshold-type branch --coverlet-threshold-stat total</CoverletArguments>
  </PropertyGroup>
</Project>
```

- `TreatWarningsAsErrors` turns every compiler, nullable, analyzer and NuGet
  Audit warning into a build failure.
- `AnalysisLevel` turns on the recommended set of .NET code-quality rules
  (`CAxxxx`).
- `EnforceCodeStyleInBuild` makes the code-style rules (`IDExxxx`) run during
  the build, not just in the editor.
- `GenerateDocumentationFile` makes the compiler report public members with
  no XML documentation, and lets `IDE0005` find unused `using` directives.
- The second group holds coverlet's coverage minimum, which each test
  project that measures coverage passes on (see [Coverage](#coverage)).

Put the formatting and code-style rules in `.editorconfig`, which both
`dotnet format` and the build read:

```ini
# EditorConfig: https://editorconfig.org
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
trim_trailing_whitespace = true

[*.cs]
indent_style = space
indent_size = 4
max_line_length = 120

# .NET code style and analyzers: read by dotnet format, the build
# (EnforceCodeStyleInBuild), Visual Studio and VS Code with C# Dev Kit.
# Each enforced rule sets both the option's severity and the matching
# dotnet_diagnostic severity, so the IDE and the build agree.

# Usings
dotnet_sort_system_directives_first = true
dotnet_separate_import_directive_groups = false
csharp_using_directive_placement = outside_namespace:warning
dotnet_diagnostic.IDE0065.severity = warning
dotnet_diagnostic.IDE0005.severity = warning

# Layout and braces
csharp_new_line_before_open_brace = all
csharp_new_line_before_else = true
csharp_new_line_before_catch = true
csharp_new_line_before_finally = true
csharp_indent_case_contents = true
csharp_indent_switch_labels = true
csharp_preserve_single_line_statements = false
csharp_preserve_single_line_blocks = true
csharp_prefer_braces = true:warning
dotnet_diagnostic.IDE0011.severity = warning
csharp_style_namespace_declarations = file_scoped:warning
dotnet_diagnostic.IDE0161.severity = warning

# Spacing
csharp_space_after_keywords_in_control_flow_statements = true
csharp_space_between_method_call_name_and_opening_parenthesis = false
csharp_space_between_method_declaration_name_and_open_parenthesis = false
csharp_space_between_parentheses = false
csharp_space_around_binary_operators = before_and_after
csharp_space_after_comma = true
csharp_space_before_comma = false
csharp_space_after_semicolon_in_for_statement = true
csharp_space_before_semicolon_in_for_statement = false
csharp_space_after_cast = false

# Declarations (IDE0036 checks the default modifier order: public static, not
# static public)
dotnet_style_require_accessibility_modifiers = always:warning
dotnet_diagnostic.IDE0040.severity = warning
dotnet_diagnostic.IDE0036.severity = warning
csharp_style_var_for_built_in_types = false:warning
csharp_style_var_when_type_is_apparent = true:warning
csharp_style_var_elsewhere = false:warning
dotnet_diagnostic.IDE0007.severity = warning
dotnet_diagnostic.IDE0008.severity = warning
csharp_style_implicit_object_creation_when_type_is_apparent = true:warning
dotnet_diagnostic.IDE0090.severity = warning
dotnet_style_predefined_type_for_locals_parameters_members = true:warning
dotnet_style_predefined_type_for_member_access = true:warning
dotnet_diagnostic.IDE0049.severity = warning
dotnet_style_qualification_for_field = false:warning
dotnet_style_qualification_for_property = false:warning
dotnet_style_qualification_for_method = false:warning
dotnet_style_qualification_for_event = false:warning
dotnet_diagnostic.IDE0003.severity = warning
dotnet_style_readonly_field = true:warning
dotnet_diagnostic.IDE0044.severity = warning
csharp_style_prefer_primary_constructors = true:suggestion
csharp_style_expression_bodied_methods = when_on_single_line:silent
csharp_style_expression_bodied_properties = true:silent
csharp_style_expression_bodied_accessors = true:silent
csharp_style_expression_bodied_constructors = false:silent

# Expressions
dotnet_style_prefer_is_null_check_over_reference_equality_method = true:warning
dotnet_diagnostic.IDE0041.severity = warning
csharp_style_prefer_not_pattern = true:warning
dotnet_diagnostic.IDE0083.severity = warning
dotnet_style_coalesce_expression = true:warning
dotnet_diagnostic.IDE0029.severity = warning
dotnet_diagnostic.IDE0030.severity = warning
dotnet_style_null_propagation = true:warning
dotnet_diagnostic.IDE0031.severity = warning
csharp_style_prefer_switch_expression = true:suggestion

# Naming: PascalCase constants, I-prefixed interfaces, s_camelCase static
# fields, _camelCase instance fields. The build reports a naming rule's
# severity only when IDE1006 has one too.
dotnet_diagnostic.IDE1006.severity = warning

dotnet_naming_rule.constants.symbols = constants
dotnet_naming_rule.constants.style = pascal_case
dotnet_naming_rule.constants.severity = warning
dotnet_naming_symbols.constants.applicable_kinds = field, local
dotnet_naming_symbols.constants.required_modifiers = const
dotnet_naming_style.pascal_case.capitalization = pascal_case

dotnet_naming_rule.interfaces.symbols = interfaces
dotnet_naming_rule.interfaces.style = i_pascal_case
dotnet_naming_rule.interfaces.severity = warning
dotnet_naming_symbols.interfaces.applicable_kinds = interface
dotnet_naming_style.i_pascal_case.required_prefix = I
dotnet_naming_style.i_pascal_case.capitalization = pascal_case

dotnet_naming_rule.static_fields.symbols = static_fields
dotnet_naming_rule.static_fields.style = s_camel_case
dotnet_naming_rule.static_fields.severity = warning
dotnet_naming_symbols.static_fields.applicable_kinds = field
dotnet_naming_symbols.static_fields.applicable_accessibilities = private, internal
dotnet_naming_symbols.static_fields.required_modifiers = static
dotnet_naming_style.s_camel_case.required_prefix = s_
dotnet_naming_style.s_camel_case.capitalization = camel_case

dotnet_naming_rule.instance_fields.symbols = instance_fields
dotnet_naming_rule.instance_fields.style = underscore_camel_case
dotnet_naming_rule.instance_fields.severity = warning
dotnet_naming_symbols.instance_fields.applicable_kinds = field
dotnet_naming_symbols.instance_fields.applicable_accessibilities = private, internal
dotnet_naming_style.underscore_camel_case.required_prefix = _
dotnet_naming_style.underscore_camel_case.capitalization = camel_case

# Unused code: private member never used (IDE0051), never read (IDE0052),
# unused parameter (IDE0060)
dotnet_diagnostic.IDE0051.severity = warning
dotnet_diagnostic.IDE0052.severity = warning
dotnet_diagnostic.IDE0060.severity = warning

# Security rules as build failures
dotnet_analyzer_diagnostic.category-Security.severity = warning

# JetBrains Rider reads the standard, dotnet_* and csharp_* properties above,
# so it needs no resharper_* keys.

# Test method names may use underscores between scenario parts, so CA1707 is
# off in test classes, which are named *Tests.
[*Tests.cs]
dotnet_diagnostic.CA1707.severity = none

[*.json]
indent_style = space
indent_size = 2
max_line_length = 80

[*.{yaml,yml}]
indent_style = space
indent_size = 2
max_line_length = 80
# JetBrains IDEs
ij_yaml_align_values_properties = do_not_align
ij_yaml_autoinsert_sequence_marker = true
ij_yaml_block_mapping_on_new_line = false
ij_yaml_indent_sequence_value = true
ij_yaml_keep_indents_on_empty_lines = false
ij_yaml_keep_line_breaks = true
ij_yaml_sequence_on_new_line = false
ij_yaml_space_before_colon = false
ij_yaml_spaces_within_braces = false
ij_yaml_spaces_within_brackets = false
```

- Each enforced rule sets both the option's severity (read by the editor)
  and the matching `dotnet_diagnostic` severity (read by the build), so the
  two always agree.
- The constants rule comes first, so `const` fields get `PascalCase` rather
  than a field prefix.
- The build doesn't run every rule: `this.` qualification (`IDE0003`), BCL
  type names (`IDE0049`) and whitespace are reported only by
  `dotnet format --verify-no-changes`, so run both commands.
- The `[*Tests.cs]` section turns off `CA1707`, so test method names can use
  underscores, as [coding-style.md](coding-style.md#naming) allows.
- Never hand-format code the formatter will rewrite. Run
  `dotnet format` before every commit.

## Auditing

### Security analysis

The .NET SDK ships security analyzers (`CA2100`, `CA3xxx`, `CA5xxx`) that
find SQL injection, insecure deserialisation, weak cryptography and similar
bugs. The `.editorconfig` above raises the whole Security category to
warnings, so `TreatWarningsAsErrors` fails the build on any finding.

Opengrep is the open-source fork of Semgrep. Run it with rules you write, or
with rule sets under a FOSS license. The Semgrep Registry rules are under the
Semgrep Rules License, which isn't a free/open source license, so don't use
them.

```sh
opengrep scan --config .opengrep/ --error
```

### Dependency vulnerabilities

NuGet Audit checks every restored package, including transitive ones, on
each restore. With the settings above, any known vulnerability fails the
build. To list the findings without building:

```sh
# .NET 10 SDK and later
dotnet package list --vulnerable --include-transitive

# .NET 9 SDK and earlier
dotnet list package --vulnerable --include-transitive
```

Commit the lockfile, and fail the build when any dependency has a known
vulnerability. OSV-Scanner reads NuGet's `packages.lock.json` and checks
every pinned version against the OSV database.

```sh
osv-scanner scan source -r .
```

- `RestorePackagesWithLockFile` writes a `packages.lock.json` for each
  project. In CI, restore with `dotnet restore --locked-mode`, so a build
  fails instead of silently changing a pinned version.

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
lizard -l csharp -C 10 -L 60 -w src/
```

### Duplication

Flag any block of 50 or more tokens that appears twice. Duplicated code gets
fixed in one place and not the other.

```sh
jscpd --format csharp --min-tokens 50 --exit-code 1 src/
```

`.jscpd.json` holds the same settings, so `jscpd src/` alone runs the same
check.

### Dead code

The `.editorconfig` above raises the code-style rules for unused code to
warnings, so `EnforceCodeStyleInBuild` and `TreatWarningsAsErrors` fail the
build on them: an unused private member (`IDE0051`), a private member that's
never read (`IDE0052`) and an unused parameter (`IDE0060`).

The compiler already warns about unused local variables (`CS0168`,
`CS0219`), and `IDE0005` above catches unused `using` directives. No FOSS
tool finds unused `public` members across a whole solution, because outside
code may call them.

### Coverage

Measure branch coverage on every test run, and fail the build when it falls
below 80%. Raise the minimum as coverage grows; never lower it to make a
build pass.

The tests run on Microsoft.Testing.Platform (MTP), not VSTest: Stryker.NET
needs it (see [Mutation testing](#mutation-testing)), and xUnit v3 is built
for it. [`global.json`](global.json) opts `dotnet test` into MTP:

```json
{
  "test": {
    "runner": "Microsoft.Testing.Platform"
  }
}
```

Each test project is an executable that references `xunit.v3`, and
`coverlet.MTP` for coverage. It needs no `Microsoft.NET.Test.Sdk` or
`xunit.runner.visualstudio`, which only VSTest uses.
`TestingPlatformCommandLineArguments` makes `dotnet test` pass the
coverage minimum from `Directory.Build.props` to the project:

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <OutputType>Exe</OutputType>
    <TestingPlatformCommandLineArguments>$(CoverletArguments)</TestingPlatformCommandLineArguments>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="xunit.v3" Version="4.0.2" />
    <PackageReference Include="coverlet.MTP" Version="10.1.0" />
  </ItemGroup>
  <ItemGroup>
    <ProjectReference Include="../../src/Example/Example.csproj" />
  </ItemGroup>
</Project>
```

So the test run checks coverage too, and exits non-zero below the
minimum:

```sh
dotnet test
```

- `total` checks the branch coverage of all the code each test project
  covers, taken together. Each project writes its report, as JSON and
  Cobertura XML, to `TestResults/`.
- Leave `coverlet.MTP` and the property out of a test project that runs
  no product code, such as the [architecture](#architecture) tests, or
  it fails the minimum. Don't pass the `--coverlet` options to
  `dotnet test` itself either, since a test project without coverlet.MTP
  rejects them.

### Mutation testing

Stryker.NET makes small changes to the code, such as turning `>=` into
`>`, and runs the tests against each one. A change the tests still pass, a
surviving mutant, is behavior no test pins down. A full run is slow, so
`scripts/audit` tests only the mutants in code changed since the base
branch, and skips the run when no C# file changed:

```sh
dotnet tool restore
git diff --quiet origin/main... -- '*.cs' || dotnet stryker
```

Install it as a local tool, and commit the tool manifest. This guide was
checked with Stryker.NET 5.0.0:

```sh
dotnet new tool-manifest
dotnet tool install dotnet-stryker --version 5.0.0
```

Run it from the directory that holds the solution file: Stryker builds
the solution and finds the test projects in it. It reads
[`stryker-config.json`](stryker-config.json) from the same directory:

```json
{
  "stryker-config": {
    "test-runner": "mtp",
    "since": {
      "target": "origin/main"
    },
    "thresholds": {
      "high": 90,
      "low": 80,
      "break": 80
    },
    "reporters": ["cleartexttree", "html"]
  }
}
```

- `since` tests only the mutants in files changed since `origin/main`,
  and those that changed tests cover. A change to any other file in a test
  project, such as its `.csproj` or `packages.lock.json`, makes it test
  every mutant.
- `break` makes the run exit non-zero when the mutation score, the share
  of mutants the tests kill, is under 80%. That's the same bar as
  coverage. Some mutants can't be killed, because they don't change what
  the code does, so 100% is rarely reachable; 80% leaves room for them
  and still fails a change whose tests check little.

Stryker.NET's default VSTest runner doesn't work with xUnit v3: it
reports every mutant as surviving. Its MTP runner, still in preview, works
with the test projects set up as in [Coverage](#coverage), so the config
selects it.

The `cleartexttree` reporter prints every mutant under its file, with the
change:

```text
├── Pricing.cs [3/6 (75.00 %)]
│   ├── [Survived] Equality mutation on line 11
│   │   ├── [-] total >= 100
│   │   └── [+] total > 100
```

Read it as a missing test: here, no test passes exactly 100, so the
boundary isn't pinned down. Write the test that fails on the mutant, not
one that just runs the line. `NoCoverage` means no test reaches the code
at all. If a mutant can't change behavior, put a
`// Stryker disable once <Mutator> : <reason>` comment on the line above,
rather than writing a test that contorts the code.

### Testing

[`dotnet test`](https://learn.microsoft.com/dotnet/core/testing/unit-testing-with-dotnet-test)
runs the xUnit v3 tests in `tests/Example.Tests`, a `FooTests` class for
each `Foo.cs`. Checked with .NET SDK 10.0.404, xunit.v3 4.0.2, Bash 5.2.21,
shfmt 3.14.1 and ShellCheck 0.11.0. After one `dotnet restore`:

```bash
run=(dotnet test --no-restore -p:TestingPlatformCommandLineArguments=
  --ignore-exit-code 8 --output Detailed)
"${run[@]}" --filter-class Example.Tests.PriceTests # one class
"${run[@]}" --filter-method Example.Tests.PriceTests.Cost_HeavyParcel_IsHigher
"${run[@]}" --filter-namespace Example.Tests  # a namespace
"${run[@]}" --project tests/Example.Tests     # a project
dotnet build tests/Example.Tests --no-restore # build only
"${run[@]}" --list-tests                      # list tests
```

- A file stands for its class: `Price.cs` for `PriceTests`. Filters of
  different kinds can't be mixed, so the script uses only `--filter-method`.
- `--no-restore` stops any download. The Coverage arguments would fail a
  one-test run on the 80% minimum, exit 14, and write `TestResults/`, so
  `-p:TestingPlatformCommandLineArguments=` empties them. A project with
  none of the named tests exits 8, which `--ignore-exit-code 8` ignores.
  `--output Detailed` prints a line per pass, and each failure in full.
  `dotnet build` builds that project and its references only.
- A name matching no test runs nothing and exits 0, a failing test exits 2.
  The script lists the tests first (`resolve` prints those a name or `.cs`
  file stands for), exits 2 for an unknown name and 1 for a failure:
  ```bash
  for name in "$@"; do
    mapfile -t found < <(resolve "${name}")
    if ((${#found[@]} == 0)); then
      echo "unknown test: ${name}" >&2
      exit 2
    fi
    found=("${found[@]%%(*}")
    filters+=("${found[@]/#/--filter-method=}")
  done
  ```
- `--list-tests` prints display names, and `--filter-method` matches the
  method's name. A theory's case resolves to its method, by dropping the
  `(...)` after the name. A test with a custom display name can still resolve
  to a name that matches no method: its project then runs nothing, and exits
  8, which `--ignore-exit-code 8` hides. So the script reads the run's
  summary, and exits 2 when no project ran a test. A test project that doesn't
  build, such as one calling a method with no stub yet, prints `error
  CS<number>` and exits 1, as a failing test does. It hasn't run, so it isn't
  red: the script exits 3 for it, saying the stub isn't finished. This
  handling hasn't been run with .NET:
  ```bash
  status=0
  "${run[@]}" "${filters[@]}" 2>&1 | tee -- "${log}" || status=$?
  if grep -qE ': error CS[0-9]+' -- "${log}"; then
    echo "test-one: the tests didn't build, so this isn't red: finish" \
      "the stub they call" >&2
    exit 3
  fi
  if ! grep -qE '^[[:space:]]*total: [1-9]' -- "${log}"; then
    echo "test-one: no test ran: a test with a custom display name runs" \
      "only by its class" >&2
    exit 2
  fi
  ((status == 0)) || exit 1
  ```

### Architecture

Make the build and ArchUnitNET enforce the layers, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks. Put each
layer that can stand alone in its own project, with project references only
to the layers it may use, so a forbidden `using` fails to compile.
ArchUnitNET checks the rules the build can't, such as those between the
namespaces inside one project, as tests that read the compiled assemblies.

Add its xUnit package to a test project (it has NUnit and MSTest packages
too):

```sh
dotnet package add TngTech.ArchUnitNET.xUnitV3 --project tests/Example.ArchitectureTests
```

`scripts/check` runs the tests. Any breach fails a test, so `dotnet test`
exits non-zero and names each type that broke the rule:

```sh
dotnet test tests/Example.ArchitectureTests
```

An example test class for a core with two edges. The namespaces are
examples: replace them with the layers in the project's `design.md`.

```csharp
using ArchUnitNET.Domain;
using ArchUnitNET.Loader;
using ArchUnitNET.xUnitV3;
using Example.Core;
using Xunit;
using static ArchUnitNET.Fluent.ArchRuleDefinition;
using static ArchUnitNET.Fluent.Slices.SliceRuleDefinition;

namespace Example.ArchitectureTests;

/// <summary>Checks the dependency rules between the layers.</summary>
public sealed class ArchitectureTests
{
    private static readonly Architecture s_architecture =
        new ArchLoader().LoadAssemblies(typeof(Order).Assembly).Build();

    private static readonly IObjectProvider<IType> s_core = Types()
        .That()
        .ResideInNamespaceOrBelow("Example.Core")
        .As("Core");

    private static readonly IObjectProvider<IType> s_edges = Types()
        .That()
        .ResideInNamespaceOrBelow("Example.Adapters")
        .Or()
        .ResideInNamespaceOrBelow("Example.Cli")
        .As("Edges");

    /// <summary>The core doesn't depend on the adapters or the CLI.</summary>
    [Fact]
    public void Core_DoesNotDependOnEdges() =>
        Types()
            .That()
            .Are(s_core)
            .Should()
            .NotDependOnAny(s_edges)
            .Check(s_architecture);

    /// <summary>The namespaces under Example have no dependency cycles.</summary>
    [Fact]
    public void Namespaces_HaveNoCycles() =>
        Slices()
            .Matching("Example.(*)")
            .Should()
            .BeFreeOfCycles()
            .Check(s_architecture);
}
```

- `ResideInNamespaceOrBelow` takes in the namespaces under a layer's own,
  so `Example.Core.Billing` is part of the core.
- The first test fails if any core type uses an adapter or CLI type. Each
  edge may use the core.
- `Slices().Matching("Example.(*)")` makes one slice for each namespace
  directly under `Example`. The second test fails if any slices depend on
  each other in a loop, directly or through others.
- Run the tests in the Debug configuration, `dotnet test`'s default. A
  Release build can optimize away some dependencies, such as `typeof()`
  uses, so the tests would miss them.
- Set the test project up for MTP, as in [Coverage](#coverage), but
  without coverlet.MTP or `TestingPlatformCommandLineArguments`: these
  tests run no product code. `TngTech.ArchUnitNET.xUnitV3` depends only on
  xUnit's assertions, so it works under MTP.

Give each layer a front door, as the
[architecture guide](../../../architecture/README.md#enforce-it) asks. Its
`public` types are its entry points; make the rest `internal`, such as the
types in `Core/Internal/`. The core's own files can still use them.

- Where a layer is its own project, the compiler stops other projects
  using its internal types: `error CS0122: 'Pricing' is inaccessible due
  to its protection level`.
- Where layers share a project, `internal` can't keep them apart, so the
  first test below does, with one `InlineData` line for each layer.
- Keep the tests in their own test projects, and never give one
  `InternalsVisibleTo`: it would let the tests use the private parts. A
  core test that uses `Pricing` then fails to build with the same CS0122.
  The second test fails if any assembly grants `InternalsVisibleTo`.

Add these tests to the class above, with `using System.Linq;` and
`using System.Runtime.CompilerServices;`. Load each layer's assembly into
`s_architecture`, so the tests check them all.

```csharp
/// <summary>Other layers use only a layer's public types.</summary>
/// <param name="layer">The layer's namespace.</param>
[Theory]
[InlineData("Example.Core")]
[InlineData("Example.Adapters")]
[InlineData("Example.Cli")]
public void Layers_UseOnlyEachOthersEntryPoints(string layer) =>
    Types()
        .That()
        .DoNotResideInNamespaceOrBelow(layer)
        .Should()
        .NotDependOnAny(
            Types()
                .That()
                .ResideInNamespaceOrBelow(layer)
                .And()
                .AreNotPublic()
                .As($"non-public types in {layer}"))
        .Check(s_architecture);

/// <summary>No assembly shows its internal types to another.</summary>
[Fact]
public void Assemblies_ShareNoInternals() =>
    Assert.Empty(
        s_architecture
            .Assemblies.Where(assembly =>
                assembly.AttributeInstances.Any(attribute =>
                    attribute.Type.FullName == typeof(InternalsVisibleToAttribute).FullName))
            .Select(assembly => assembly.Name));
```

A breach names both types, such as `Example.Adapters.OrderStore does
depend on "Example.Core.Internal.Pricing"`, or the assembly that grants
`InternalsVisibleTo`. To let one type through while it's fixed, add
`.And().AreNot(typeof(OrderStore))` after
`DoNotResideInNamespaceOrBelow(layer)`, with a comment naming the breach
and the fix.

## Sources

- [Stryker.NET getting started](https://stryker-mutator.io/docs/stryker-net/getting-started/)
- [Stryker.NET configuration](https://stryker-mutator.io/docs/stryker-net/configuration/)
- [Stryker.NET: ignoring mutations](https://stryker-mutator.io/docs/stryker-net/ignore-mutations/)
- [Stryker.NET and xUnit v3](https://github.com/stryker-mutator/stryker-net/issues/3117)
- [Testing with dotnet test](https://learn.microsoft.com/dotnet/core/testing/unit-testing-with-dotnet-test)
- [Microsoft.Testing.Platform exit codes](https://learn.microsoft.com/dotnet/core/testing/microsoft-testing-platform-troubleshooting#exit-codes)
- [Microsoft.Testing.Platform overview](https://learn.microsoft.com/dotnet/core/testing/microsoft-testing-platform-intro)
- [xUnit.net v3 and Microsoft.Testing.Platform](https://xunit.net/docs/getting-started/v3/microsoft-testing-platform)
- [coverlet with Microsoft.Testing.Platform](https://github.com/coverlet-coverage/coverlet/blob/master/Documentation/Coverlet.MTP.Integration.md)
