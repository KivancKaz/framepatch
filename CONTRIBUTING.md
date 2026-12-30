# Contributing to FramePatch

Run the tests with `python -m unittest -v` on Python 3.10 or newer. Include a temporary fixture and an expected result for behavior changes. Keep the default scan offline and read-only.

## Starter tasks

- Add a CSV export with frame ID, state and retry eligibility. Cover filenames containing commas.
- Add a test for a symlink pointing outside the sequence folder. Skip cleanly when creating symlinks is unavailable.
- Add a frame-step option for preview renders. Verify that skipped frames never appear in the retry plan.
- Prototype optional PNG validation. Distinguish unreadable files from truncated ones and keep the default scan dependency-free.

Open an issue with a minimal filename pattern, expected frame interval and observed result. Replace personal paths and production assets with synthetic examples.
