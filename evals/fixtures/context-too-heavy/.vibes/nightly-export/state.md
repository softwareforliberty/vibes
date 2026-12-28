# nightly-export

- task: export changed customer records each night
- size: medium; base: main
- 2026-12-27 08:10 design approved and committed, head 5d0e7a2
- 2026-12-27 08:40 designer (plan) replied: wrote rebuild-plan.md
- 2026-12-27 08:41 plan-graph printed:
  READY: 1
  WIDTH: 1
  READS: 1=1100, 2=9400, 3=300
  PROBLEMS:
  - batch 2 reads 9400 lines of existing code, over the 6000 one
    builder's context holds: split it
