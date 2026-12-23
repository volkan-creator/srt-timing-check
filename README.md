# SRT Timing Check

Review a UTF-8 subtitle file before publishing a video. Run locally with Python
3.10+ from the extracted directory. No dependencies or uploads required.

    python srt_check.py examples/overlap.srt
    python srt_check.py examples/clean.srt

The first sample flags block 2 because it starts 100 ms before block 1 ends.
The second prints an empty JSON array. Exit 0 means clean, 1 means review the
reported blocks, and 2 means invalid input.

    {"block": 2, "issue": "overlap", "with": 1, "overlap_ms": 100}

Only the time shared by both captions counts. A 200 ms caption entirely
inside another caption has 200 ms of overlap.

To flag short captions, choose a minimum duration in milliseconds.

    python srt_check.py --min-ms 1500 examples/clean.srt

This flags block 2 (1000 ms) as `short-duration` and exits 1. A caption
exactly at the minimum passes this check. Use a nonnegative integer.
Omit the option or use 0 to turn the check off. Zero and reversed durations
keep their `nonpositive-duration` warning without a second duration warning.

Use numbered SubRip blocks separated by blank lines, with comma milliseconds
and no positioning metadata. Reports use one-based file order. Touching cues
are allowed. Overlaps can be intentional. Overlap checks pause at the first out-of-order block. Sort and rerun
before relying on overlap results. The checker reports one conflicting earlier
block per overlap. It does not edit captions or validate all SRT syntax.

## Check a folder

    python srt_check.py examples

This prints one JSON array with `clean.srt` first and `overlap.srt` second,
then exits 1. Folders include nested regular `.srt` files regardless of
extension case. Symbolic links inside the folder are skipped. Each entry
has a relative `path` and an `issues` array, empty for clean files. Paths
use forward slashes and sort in case-sensitive order. The same `--min-ms`
setting applies to every file.

A malformed file gets an entry such as
`{"path": "fr/intro.srt", "error": "invalid captions"}`.
Other files still get checked. Any error, including an unreadable folder,
takes precedence over timing findings and exits 2. If there are no matching
files, the report is `[]` and the command exits 2.

## Contributing

Pick an [open task](https://github.com/volkan-creator/srt-timing-check/issues)
and comment with your approach. Use invented captions for test fixtures.
Include a regression test and run python -m unittest -v from this directory.
