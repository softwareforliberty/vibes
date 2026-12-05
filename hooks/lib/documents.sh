# shellcheck shell=bash
#
# Which files are documents: files no test or build reads, so a change to
# only these needs only the static checks. The commit gate and
# bin/docs-only share this rule.

# A license or notice file in capitals, such as LICENSE, LICENSE-MPL,
# COPYING.LESSER or NOTICE.txt. A lower-case license.py is code.
readonly DOCUMENTS_LICENSE_RE='^(LICEN[CS]E|COPYING|NOTICE|AUTHORS|CONTRIBUTORS)([-.][A-Z0-9-]+)*(\.(txt|md))?$'

# Returns 0 when the path, from the repository root, is a document outside
# the tests. Test data, such as a fixture in Markdown, isn't a document.
documents::is_document() {
  local path="$1"
  case "/${path}" in
    */test/* | */tests/* | */testdata/* | */fixtures/* | */__tests__/*)
      return 1
      ;;
    *.md | *.markdown | *.mdx | *.rst | *.adoc | *.asciidoc | *.org) return 0 ;;
    # REUSE's license texts, and its notes for files that can't hold a
    # header, such as logo.png.license.
    /LICENSES/*.txt | *.license) return 0 ;;
    *) ;;
  esac
  [[ "${path##*/}" =~ ${DOCUMENTS_LICENSE_RE} ]]
}

# Returns 0 when every path on standard input, separated by NULs, is a
# document, and there's at least one. Otherwise prints the first that
# isn't, if any, and returns 1.
documents::all() {
  local path any=""
  while IFS= read -r -d '' path; do
    any=1
    if ! documents::is_document "${path}"; then
      printf '%s\n' "${path}"
      return 1
    fi
  done
  [[ -n "${any}" ]]
}
