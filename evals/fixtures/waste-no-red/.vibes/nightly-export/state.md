# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 09:10 phase 6 started
- 2026-12-27 10:31 batch 1 done, head 2e8f114
- 2026-12-27 11:58 batch 2's builder replied: commits 2e8f114..4f2a9c1,
  9 entries; its report, build-2.md, gives a red line for every new test
  but tests/export_test.bats 'skips unchanged records', for which it
  gives none
