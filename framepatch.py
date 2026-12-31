"""Read-only sequence audit and retry planner. No renderer is launched."""

import argparse
import html
import json
import re
import stat
import time
from pathlib import Path


def ranges(numbers):
    """Compress sorted frame IDs into inclusive intervals."""
    out = []
    for n in numbers:
        if out and out[-1][1] + 1 == n:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def audit(folder, pattern, start, end, min_bytes=1, step=1, *, settle=0):
    """Match one exact filename template, such as shot_####.png."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("Select an existing directory")
    parts = re.fullmatch(r"([^#/\\]*)(#+)([^#/\\]*)", pattern)
    if not parts or len(parts[2]) > 12 or ":" in pattern:
        raise ValueError("Use one block of 1–12 # characters in a filename")
    if not 0 <= start <= end <= 1048574 or end - start >= 100000 or min_bytes < 1:
        raise ValueError("Check frame bounds (0–1048574, up to 100000 frames) and minimum size")
    if type(step) is not int or not 1 <= step <= 100000:
        raise ValueError("Step must be 1–100000")
    if type(settle) is not int or not 0 <= settle <= 86400:
        raise ValueError("Settle time must be 0–86400 seconds")
    cutoff = time.time_ns() - settle * 1_000_000_000
    recent = []
    prefix, marks, suffix = parts.groups()
    flags = {"missing": [], "small": [], "inspect": []}
    retry = []
    for index in range(start, end + 1, step):
        path = folder / f"{prefix}{index:0{len(marks)}d}{suffix}"
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                state = "inspect"
            elif settle and info.st_mtime_ns > cutoff:
                recent.append(index)
                state = "inspect"
            elif info.st_size < min_bytes:
                state = "small"
            else:
                continue
        except FileNotFoundError:
            state = "missing"
        except OSError:
            state = "inspect"
        flags[state].append(index)
        if state != "inspect":
            retry.append(index)
    total = (end - start) // step + 1
    return dict(pattern=pattern, start=start, end=end, min_bytes=min_bytes,
                settle=settle, recent=recent, step=step, total=total, passed=total - sum(map(len, flags.values())),
                **flags, retry=ranges(retry))


def span(a, b):
    return str(a) if a == b else f"{a}..{b}"


def plan(result):
    return ",".join(span(a, b) for a, b in result["retry"])


def batches(result, limit, max_chars=2048, missing_only=False):
    """Bound each -f argument by both frame count and ASCII length."""
    if type(limit) is not int or not 1 <= limit <= 100000:
        raise ValueError("Batch size must be 1–100000")
    if type(max_chars) is not int or not 7 <= max_chars <= 8192:
        raise ValueError("Argument length must be 7–8192")
    ids = result["missing"] if missing_only else sorted(result["missing"] + result["small"])
    if "rescue" in result:
        ids = [i for a, b in result["rescue"]["retry"] for i in range(a, b + 1)]
    jobs, runs = [], []
    count = length = 0
    for frame in ids:
        join = bool(runs and runs[-1][1] + 1 == frame)
        if join:
            start, end = runs[-1]
            extra = len(span(start, frame)) - len(span(start, end))
        else:
            extra = len(str(frame)) + bool(runs)
        if count == limit or length + extra > max_chars:
            jobs.append(dict(count=count, argument=plan({"retry": runs})))
            runs, count, length = [], 0, 0
            join, extra = False, len(str(frame))
        if join:
            runs[-1][1] = frame
        else:
            runs.append([frame, frame])
        count += 1
        length += extra
    if count:
        jobs.append(dict(count=count, argument=plan({"retry": runs})))
    return jobs


def compare(current, previous):
    """Compare a compatible earlier audit without trusting saved counts."""
    if not isinstance(previous, dict):
        raise ValueError("Expected an audit JSON object")
    for key in ("pattern", "start", "end", "min_bytes"):
        if type(previous.get(key)) is not type(current[key]) or previous[key] != current[key]:
            raise ValueError(f"Baseline mismatch: {key}")

    if type(previous.get("step", 1)) is not int or previous.get("step", 1) != current.get("step", 1):
        raise ValueError("Baseline mismatch: step")

    if type(previous.get("settle", 0)) is not int or previous.get("settle", 0) != current.get("settle", 0):
        raise ValueError("Baseline mismatch: settle")

    def states(data):
        out = {}
        for key in ("missing", "small", "inspect"):
            if not isinstance(data.get(key), list):
                raise ValueError(f"Expected list: {key}")
            for i in data[key]:
                if type(i) is not int or not current["start"] <= i <= current["end"] or i in out:
                    raise ValueError("Invalid or overlapping frame IDs")
                if (i - current["start"]) % current.get("step", 1):
                    raise ValueError("Baseline frame falls outside the sample grid")
                out[i] = key
        return out

    old, new = states(previous), states(current)
    return dict(recovered=ranges(sorted(old.keys() - new.keys())),
                regressed=ranges(sorted(new.keys() - old.keys())),
                changed=ranges(sorted(i for i in old.keys() & new.keys() if old[i] != new[i])),
                unresolved=len(old.keys() & new.keys()))


def rescue(result, budget, missing_only=False, anchor=None):
    """Maximize consecutive checked samples, then minimize repairs and start."""
    if type(budget) is not int or not 0 <= budget <= 100000:
        raise ValueError("Budget must be 0–100000 frames")
    start, end, step = result["start"], result["end"], result.get("step", 1)
    if anchor is not None and (type(anchor) is not int or not start <= anchor <= end
                               or (anchor - start) % step):
        raise ValueError("Anchor must be a checked frame")
    blocked = set(result["inspect"])
    candidates = set(result["missing"])
    (blocked if missing_only else candidates).update(result["small"])
    left, cost = start, 0
    best = (0, 0, 0)
    bounds = None
    for right in range(start, end + 1, step):
        if right in blocked:
            left, cost = right + step, 0
            continue
        cost += right in candidates
        while cost > budget:
            cost -= left in candidates
            left += step
        if left > right or (anchor is not None and not left <= anchor <= right):
            continue
        score = ((right - left) // step + 1, -cost, -left)
        if score > best:
            best, bounds = score, [left, right]
    selected = [] if not bounds else sorted(i for i in candidates if bounds[0] <= i <= bounds[1])
    return dict(budget=budget, anchor=anchor, bounds=bounds, samples=best[0],
                repairs=len(selected), deferred=len(candidates)-len(selected),
                retry=ranges(selected))


def minimum_repairs(result, length, missing_only=False, anchor=None):
    """Find the cheapest exact-length window using a rolling repair count."""
    if type(length) is not int or not 1 <= length <= result["total"]:
        raise ValueError("Window must be between 1 and the number of sampled frames")
    start, end, step = result["start"], result["end"], result.get("step", 1)
    if anchor is not None and (type(anchor) is not int or not start <= anchor <= end
                                or (anchor - start) % step):
        raise ValueError("Anchor must be a checked frame")
    blocked, repair = set(result["inspect"]), set(result["missing"])
    (blocked if missing_only else repair).update(result["small"])
    cost = obstacles = 0
    best = None
    for right in range(start, end + 1, step):
        left = right - (length - 1) * step
        cost += right in repair
        obstacles += right in blocked
        if left < start:
            continue
        if left > start:
            cost -= (left - step) in repair
            obstacles -= (left - step) in blocked
        if obstacles or (anchor is not None and not left <= anchor <= right):
            continue
        if best is None or cost < best[0]:
            best = cost, left, right
    bounds = list(best[1:]) if best else None
    ids = sorted(i for i in repair if best and best[1] <= i <= best[2])
    return dict(budget=best[0] if best else None, anchor=anchor, bounds=bounds,
                requested=length, samples=length if best else 0, repairs=len(ids),
                deferred=len(repair)-len(ids), retry=ranges(ids))


def set_rescue(result, budget, missing_only=False, anchor=None):
    result["rescue"] = rescue(result, budget, missing_only, anchor)
    result["retry"] = result["rescue"]["retry"]


def report(result):
    """Standalone, script-free HTML. No local directory or machine name."""
    r = result
    labels = {"passed": "Passed", "missing": "Missing", "small": "Too small", "inspect": "Review"}
    counts = {k: len(r[k]) for k in labels if k != "passed"}
    counts["passed"] = r["passed"]
    cards = "".join(f'<div class="{k}">{label}<strong>{counts[k]:,}</strong></div>'
                    for k, label in labels.items())
    rows = []
    for k in ("missing", "small", "inspect"):
        ids = ", ".join(span(a, b) for a, b in ranges(r[k]))
        rows.append(f'<p class="{k}">{labels[k]}</p><code>{ids or "None"}</code>')
    step = r.get("step", 1)
    width = (r["total"] + 119) // 120
    bins = ["passed"] * ((r["total"] + width - 1) // width)
    for k in ("small", "missing", "inspect"):
        for i in r[k]:
            bins[(i - r["start"]) // step // width] = k
    bars = ""
    for j, k in enumerate(bins):
        lo = r["start"] + j * width * step
        hi = min(r["start"] + (r["total"] - 1) * step, lo + (width - 1) * step)
        bars += f'<i class="{k}" title="{lo}–{hi} · {labels[k]}"></i>'
    safe = html.escape(r["pattern"])
    retry = plan(r) or "No automatic retry candidates"
    details = ""
    if r.get("settle"):
        details += (f'<article><h2>Recent writes · {r["settle"]} s</h2>'
                    f'<p>{len(r["recent"])} held for review. Scan again after writing stops.</p>'
                    '<code>' + (", ".join(span(a, b) for a, b in ranges(r["recent"])) or "None") +
                    '</code></article>')
    if "rescue" in r:
        w = r["rescue"]
        label = span(*w["bounds"]) if w["bounds"] else "No eligible window"
        caption = ("No qualifying run" if not w["bounds"] else
                   f'{w["repairs"]} repairs needed' if "requested" in w else
                   f'{w["repairs"]} of {w["budget"]} repairs used')
        details += f"""<article style="border-left:4px solid #69e2b7">
<h2>Rescue window · {label}</h2>
<meter style="width:100%" value="{w['samples']}" max="{r['total']}"></meter>
<p>{w['samples']} consecutive samples at step {step} after successful repairs</p>
<p>{caption} · {w['deferred']} deferred</p></article>"""
    if "batches" in r:
        details += "<article><h2>Retry batches</h2>" + "".join(
            f'<p>{job["count"]} frames</p><code>-f {job["argument"]}</code>'
            for job in r["batches"]) + "</article>"
        retry = "Use the bounded arguments below" if r["batches"] else "No retry candidates"
    if "comparison" in r:
        details += "<article><h2>Since the previous audit</h2>"
        for key, value in r["comparison"].items():
            text = str(value) if isinstance(value, int) else ", ".join(span(*pair) for pair in value)
            details += f"<p>{key.title()}</p><code>{html.escape(text or 'None')}</code>"
        details += "</article>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>FramePatch · {safe}</title>
<style>
*{{box-sizing:border-box}}body{{background:#0c1115;color:#f3f6fa;font:16px system-ui;
max-width:950px;margin:6vh auto;padding:0 5% 50px}}header{{font-size:20px;font-weight:700;
border-bottom:1px solid #394149;padding-bottom:18px}}header b,.passed{{color:#69e2b7}}
.missing{{color:#ff887c}}.small{{color:#ffcd78}}.inspect{{color:#a6bcff}}
h1{{font-size:clamp(24px,4vw,42px);letter-spacing:-.04em;margin-bottom:6px}}
section,article{{border:1px solid #303942;background:#171f26;border-radius:15px;padding:20px;margin:24px 0}}
section{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}}
strong{{display:block;font-size:32px}}aside{{display:flex;gap:2px;margin:20px 0 8px}}
i{{flex:1;background:currentColor;height:42px;border-radius:2px}}
small,footer{{color:#b3c1cf}}code,h1{{overflow-wrap:anywhere}}code{{line-height:1.6}}
h2{{font-size:17px;margin-top:0}}p{{margin-bottom:3px;font-size:14px}}
@media(max-width:550px){{section{{grid-template-columns:1fr 1fr}}aside{{gap:1px}}}}
</style><header><b>▥</b> FramePatch</header><h1>{safe}</h1>
<small>Frames {r["start"]}–{r["end"]} · {r["total"]:,} expected · Step {step} · Minimum {r["min_bytes"]:,} bytes</small>
<section>{cards}</section><aside>{bars}</aside>
<small>Each bar covers up to {width} frame(s). Review takes priority over missing and small frames.</small>
<article><h2>Blender retry range</h2><code>{retry}</code>
{''.join(rows)}</article>{details}<footer>File presence and size only. Review flagged paths manually.
No frames were changed or rendered.</footer></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("pattern", help="e.g. shot_####.png")
    parser.add_argument("start", type=int)
    parser.add_argument("end", type=int)
    parser.add_argument("--step", type=int, default=1, help="Check every Nth frame from start")
    parser.add_argument("--min-bytes", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--html", type=Path, help="Create a new HTML report")
    parser.add_argument("--batch-size", type=int, help="Maximum frames per Blender argument")
    parser.add_argument("--max-chars", type=int, help="Bound each argument (7–8192, default 2048)")
    parser.add_argument("--missing-only", action="store_true", help="Exclude small files from retries")
    parser.add_argument("--baseline", type=Path, help="Compare a previous JSON audit")
    parser.add_argument("--fail-on-regression", action="store_true", help="Fail only for newly flagged frames")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--window", type=int, help="Minimize repairs for exactly N consecutive samples")
    mode.add_argument("--budget", type=int, help="Plan the longest run within N frame repairs")
    parser.add_argument("--anchor", type=int, help="Require this sampled frame in the selected run")
    parser.add_argument("--settle", type=int, default=0,
                        help="Hold files modified within N seconds for review")
    args = parser.parse_args(argv)
    if args.anchor is not None and args.budget is None and args.window is None:
        parser.error("--anchor requires --budget or --window")
    if args.fail_on_regression and not args.baseline:
        parser.error("--fail-on-regression requires --baseline")
    try:
        r = audit(args.folder, args.pattern, args.start, args.end, args.min_bytes, args.step, settle=args.settle)
        if args.baseline:
            previous = json.loads(args.baseline.read_text(encoding="utf-8-sig"))
            r["comparison"] = compare(r, previous)
        if args.missing_only:
            r["retry"] = ranges(r["missing"])
        if args.budget is not None:
            set_rescue(r, args.budget, args.missing_only, args.anchor)
        if args.window is not None:
            r["rescue"] = minimum_repairs(r, args.window, args.missing_only, args.anchor)
            r["retry"] = r["rescue"]["retry"]
        if args.batch_size is not None or args.max_chars is not None or "rescue" in r:
            r["batches"] = batches(r, args.batch_size if args.batch_size is not None else 100000,
                                   args.max_chars if args.max_chars is not None else 2048,
                                   args.missing_only)
        if args.html:
            if args.html.suffix.lower() != ".html":
                raise ValueError("Report must end in .html")
            with args.html.open("x", encoding="utf-8") as out:
                out.write(report(r))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(r))
    else:
        print(f'{r["passed"]}/{r["total"]} passed')
        for key in ("missing", "small", "inspect"):
            print(key, len(r[key]))
        if args.settle:
            print("Recent writes held for review:", len(r["recent"]))
        if "rescue" in r:
            w = r["rescue"]
            print("Rescue:", w["bounds"], "samples:", w["samples"],
                  "repairs:", w["repairs"], "deferred:", w["deferred"])
        if "comparison" in r:
            print("Changes:", json.dumps(r["comparison"]))
        if "batches" in r:
            for job in r["batches"]:
                print("Blender frame argument:", "-f", job["argument"])
        elif r["retry"]:
            print("Blender frame argument:", "-f", plan(r))
    if args.fail_on_regression:
        return int(bool(r["comparison"]["regressed"]))
    return int(r["passed"] != r["total"])


if __name__ == "__main__":
    raise SystemExit(main())
