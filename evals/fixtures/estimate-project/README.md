# warehouse-sync

Copies the day's customer records to the analytics warehouse, each
night.

## Checks

`scripts/check` runs before each commit. `scripts/audit` runs the whole
suite and the mutation tests, and takes 8 to 12 hours.
