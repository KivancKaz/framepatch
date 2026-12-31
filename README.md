# FramePatch

**0.5.0** · For active render folders try `--settle 30`. Files modified within 30 seconds of scan start appear in recent and inspect. They cannot pass, enter retry batches or be used in a rescue window. The default is 0 (disabled). Baselines must use the same setting. Modification time is a hint, not a file lock. Scan again after writing stops.

Find gaps in a numbered image sequence before encoding your video. FramePatch checks each expected filename and its size, then groups retry candidates into a Blender frame argument. It runs locally with Python 3.10+ and the standard library.

![Offline report with 87 passing frames, seven missing and two empty files](preview.jpg)

## Try it without Blender

[Download the ZIP](https://github.com/KivancKaz/framepatch/archive/refs/heads/main.zip), extract it and open a terminal in the project folder. Run the demo once and open **demo.html** in your browser.

~~~sh
python demo.py
~~~

The demo creates 96 expected positions in a temporary image sequence. Seven frames are absent and two files are empty. The demo protects frame 48 and budgets three repairs. Fixing 41, 42 and 67 would restore a 57-frame window from 15 through 71. Six candidates remain outside the plan.

~~~text
-f 41..42,67
~~~

## 0.4.0 · Find the cheapest preview

    python framepatch.py renders "shot_####.png" 1 240 --window 48 --anchor 120 --json

Choose --window for an exact sample count or --budget for a maximum repair count. For a two-second, 24 fps preview at step 1, the example selects the 48-frame window containing frame 120 that needs the fewest repairs. Ties go to the earlier window. A null rescue.bounds means every eligible window crosses a blocked frame. The scan status still describes the complete sequence.

## Rescue a shot on a frame budget

    python framepatch.py renders "shot_####.png" 1 240 --budget 5 --anchor 120 --html window.html

FramePatch uses a sliding window to find the longest run of sampled frames that could pass after at most five repairs. An optional anchor keeps your key moment inside that run. Ties prefer fewer repairs, then the earlier start. A budget of zero finds the longest existing run. Paths requiring inspection always break a run. With --missing-only, small files break it too.

JSON keeps all scan findings and restricts retry and batches to the chosen window. A null rescue.bounds means no window qualified. Exit codes still describe the audit. With --step above 1, unsampled frames have unknown status. The budget counts frames, not seconds. Always check the repaired sequence before encoding.

## Check a real sequence

For files named shot_0001.png through shot_0240.png inside a folder named renders, run:

~~~sh
python framepatch.py renders "shot_####.png" 1 240 --html check.html
~~~

Each # adds one digit of minimum padding. Use one group of hashes and quote the pattern. Both frame bounds are inclusive. A scan handles up to 100,000 positions in one directory. The report path must be new.

- **Missing** means the expected path was absent. Check the pattern if every frame is missing.
- **Too small** means the file is below the byte threshold. The default catches empty files. Use `--min-bytes 1024` to flag files under 1 KiB.
- **Review** covers symbolic links, nonregular paths and access errors. These stay out of the retry list.

Wait for active writes to finish before scanning. A passing file can still contain corrupted pixels or an invalid header. FramePatch does not decode images, launch Blender or edit existing files.

## Retry selected frames

Review the list and confirm your scene, camera and output settings first. For the demo range, the equivalent Blender command would be:

~~~sh
blender -b scene.blend -o "//retries/shot_####" -F PNG -f 41..42,67
~~~

Use a fresh output directory. Check the new frames before combining them with the original sequence. Very fragmented plans may need to be split across multiple commands.

## 0.2.0 · Compare scans and split retries

From the project folder, save an audit before a retry. Exit 1 means the audit found frames to review. Run the next command after the render has changed.

    python framepatch.py renders "shot_####.exr" 1 240 --json > before.json
    python framepatch.py renders "shot_####.exr" 1 240 --baseline before.json --missing-only --batch-size 12 --max-chars 80 --html after.html

- Use a fresh JSON filename. Shell redirection overwrites existing files.
- A baseline must cover the same pattern, bounds, step and minimum size. Folder paths are omitted for privacy, so choose the same shot yourself.
- The comparison lists recovered frames, newly flagged frames (regressed) and changes between flagged states. Unresolved counts frames flagged in both scans. With --fail-on-regression only newly flagged frames cause exit 1. A zero code in this mode can still include older problems.
- Use --step 4 on both scans to inspect 1, 5, 9 and so on. Unchecked frames never enter the plan. Omitted step in a legacy baseline means 1.
- --missing-only keeps small files in the audit but removes them from retries. Links and directories always require review.
- --batch-size limits the frame count. --max-chars limits the ASCII argument after -f, excluding the rest of the command. The default when batching is 2048 characters. JSON retains the full retry intervals and adds batches with count and argument. Run each argument separately if needed. No commands run automatically.

## Integrate with a queue

Use `--json` to send a machine-readable result to stdout. Exit codes are 0 for a complete sequence, 1 for findings and 2 for invalid input or a report creation error.

Install from a local checkout with `python -m pip install .` to use the `framepatch` command or import the library.

~~~python
from framepatch import audit, plan

result = audit("renders", "shot_####.exr", 1, 240)
if result["inspect"]:
    print("Review manually", result["inspect"])
elif result["retry"]:
    print("Selected frames", plan(result))
else:
    print("Ready for the next check")
~~~

## Contributing

Run `python -m unittest -v`. See [starter tasks](CONTRIBUTING.md) for ways to help. [MIT license](LICENSE).
