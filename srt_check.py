"""Find timing problems in plain SubRip captions."""
import argparse
import json
import os
import re
from pathlib import Path
import stat
import sys


def stamp(text):
    if not re.fullmatch(r"[0-9]{2,}:[0-5][0-9]:[0-5][0-9],[0-9]{3}", text):
        raise ValueError(f"invalid timestamp {text!r}")
    h, m, s, ms = map(int, re.split("[:,]", text))
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def check(text, min_ms=0):
    if min_ms < 0:
        raise ValueError("--min-ms must be nonnegative")
    if not text.strip():
        raise ValueError("empty file")
    previous = latest = -1
    owner = None
    ordered = True
    for number, block in enumerate(re.split(r"\n[ \t]*\n+", text.strip()), 1):
        lines = block.strip().splitlines()
        if len(lines) < 3 or not lines[0].isascii() or not lines[0].isdigit():
            raise ValueError(f"block {number}: expected index, timing and text")
        parts = lines[1].split("-->")
        if len(parts) != 2:
            raise ValueError(f"block {number}: expected one timing arrow")
        start, end = [stamp(p.strip()) for p in parts]
        if start < previous:
            ordered = False
            yield {"block": number, "issue": "out-of-order"}
        elif ordered and start < latest and end > start:
            yield {"block": number, "issue": "overlap", "with": owner,
                   "overlap_ms": min(end, latest) - start}
        if end <= start:
            yield {"block": number, "issue": "nonpositive-duration"}
        else:
            if end - start < min_ms:
                yield {"block": number, "issue": "short-duration", "duration_ms": end - start}
            if end > latest:
                latest, owner = end, number
        previous = start


def check_file(path, min_ms):
    return list(check(path.read_text(encoding="utf-8-sig"), min_ms=min_ms))


def check_folder(root, min_ms):
    report = []

    def unreadable(error):
        relative = Path(error.filename or root).relative_to(root).as_posix()
        report.append({"path": relative, "error": "cannot read folder"})

    for folder, _, names in os.walk(root, onerror=unreadable):
        for name in names:
            if not name.lower().endswith(".srt"):
                continue
            path = Path(folder) / name
            entry = {"path": path.relative_to(root).as_posix()}
            try:
                if not stat.S_ISREG(path.lstat().st_mode):
                    continue
                entry["issues"] = check_file(path, min_ms)
            except OSError:
                entry["error"] = "cannot read file"
            except UnicodeDecodeError:
                entry["error"] = "invalid UTF-8"
            except ValueError:
                entry["error"] = "invalid captions"
            report.append(entry)
    return sorted(report, key=lambda item: item["path"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="subtitle file or folder to check recursively")
    parser.add_argument("--min-ms", type=int, default=0,
                        help="flag positive durations below this many milliseconds (default: 0)")
    args = parser.parse_args()
    try:
        if args.file.is_dir():
            if args.min_ms < 0:
                parser.error("--min-ms must be nonnegative")
            report = check_folder(args.file, args.min_ms)
            print(json.dumps(report, indent=2))
            if not report or any("error" in item for item in report):
                return 2
            return int(any(item["issues"] for item in report))
        issues = check_file(args.file, args.min_ms)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(issues, indent=2))
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
