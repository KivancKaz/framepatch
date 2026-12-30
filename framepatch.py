"""Read-only sequence audit and retry planner. No renderer is launched."""

import argparse
import html
import json
import re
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


def audit(folder, pattern, start, end, min_bytes=1):
    """Match one exact filename template, such as shot_####.png."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("Select an existing directory")
    parts = re.fullmatch(r"([^#/\\]*)(#+)([^#/\\]*)", pattern)
    if not parts or len(parts[2]) > 12 or ":" in pattern:
        raise ValueError("Use one block of 1–12 # characters in a filename")
    if not 0 <= start <= end <= 1048574 or end - start >= 100000 or min_bytes < 1:
        raise ValueError("Check frame bounds (0–1048574, up to 100000 frames) and minimum size")
    prefix, marks, suffix = parts.groups()
    flags = {"missing": [], "small": [], "inspect": []}
    retry = []
    for index in range(start, end + 1):
        path = folder / f"{prefix}{index:0{len(marks)}d}{suffix}"
        try:
            if path.is_symlink():
                state = "inspect"
            else:
                size = path.stat().st_size
                if not path.is_file():
                    state = "inspect"
                elif size < min_bytes:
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
    total = end - start + 1
    return dict(pattern=pattern, start=start, end=end, min_bytes=min_bytes,
                total=total, passed=total - sum(map(len, flags.values())),
                **flags, retry=ranges(retry))


def span(a, b):
    return str(a) if a == b else f"{a}..{b}"


def plan(result):
    return ",".join(span(a, b) for a, b in result["retry"])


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
    width = (r["total"] + 119) // 120
    bins = ["passed"] * ((r["total"] + width - 1) // width)
    for k in ("small", "missing", "inspect"):
        for i in r[k]:
            bins[(i - r["start"]) // width] = k
    bars = ""
    for j, k in enumerate(bins):
        lo = r["start"] + j * width
        hi = min(r["end"], lo + width - 1)
        bars += f'<i class="{k}" title="{lo}–{hi} · {labels[k]}"></i>'
    safe = html.escape(r["pattern"])
    retry = plan(r) or "No automatic retry candidates"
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
<small>Frames {r["start"]}–{r["end"]} · {r["total"]:,} expected · Minimum {r["min_bytes"]:,} bytes</small>
<section>{cards}</section><aside>{bars}</aside>
<small>Each bar covers up to {width} frame(s). Review takes priority over missing and small frames.</small>
<article><h2>Blender retry range</h2><code>{retry}</code>
{''.join(rows)}</article><footer>File presence and size only. Review flagged paths manually.
No frames were changed or rendered.</footer></html>"""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("pattern", help="e.g. shot_####.png")
    parser.add_argument("start", type=int)
    parser.add_argument("end", type=int)
    parser.add_argument("--min-bytes", type=int, default=1)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--html", type=Path, help="Create a new HTML report")
    args = parser.parse_args(argv)
    try:
        r = audit(args.folder, args.pattern, args.start, args.end, args.min_bytes)
        if args.html:
            if args.html.suffix.lower() != ".html":
                raise ValueError("Report must end in .html")
            with args.html.open("x", encoding="utf-8") as out:
                out.write(report(r))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(r))
    else:
        print(f'{r["passed"]}/{r["total"]} passed')
        for key in ("missing", "small", "inspect"):
            print(key, len(r[key]))
        if r["retry"]:
            print("Blender frame argument:", "-f", plan(r))
    return int(r["passed"] != r["total"])


if __name__ == "__main__":
    raise SystemExit(main())
