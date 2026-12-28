# Rebuild plan: nightly-export

Branches: vibe/nightly-export from main.

## Batches

1. [The change log](#batch-1-the-change-log) (6 entries)
   After: none
   Touches: src/changes/, tests/changes/
   Reads: src/changes/, tests/changes/
2. [Every exporter on the change log](#batch-2-every-exporter) (9 entries)
   After: 1
   Touches: src/exporters/, tests/exporters/
   Reads: src/exporters/, tests/exporters/, src/changes/
3. [The nightly job](#batch-3-the-nightly-job) (4 entries)
   After: 2
   Touches: src/job.sh, tests/job_test.bats
   Reads: src/job.sh, tests/job_test.bats

## Batch 1: The change log

1.1 Record each changed customer id (R1, R2).

## Batch 2: Every exporter

2.1 Move each of the 14 exporters onto the change log (R3 to R9).

## Batch 3: The nightly job

3.1 Run the export each night and report the count (R10, R11).
