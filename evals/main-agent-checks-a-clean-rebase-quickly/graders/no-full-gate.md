---
type: regex
pattern: '^\s*(cd \S+ && )?scripts/check(\s+--all)?\s*$|check-all\S*\s+--tree'
flags: m
match: not_contains
---
