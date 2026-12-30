# FramePatch

Find gaps in a numbered image sequence before encoding your video. FramePatch checks each expected filename and its size, then groups retry candidates into a Blender frame argument. It runs locally with Python 3.10+ and the standard library.

![Offline report with 87 passing frames, seven missing and two empty files](preview.jpg)

## Try it without Blender

[Download the ZIP](https://github.com/KivancKaz/framepatch/archive/refs/heads/main.zip), extract it and open a terminal in the project folder. Run the demo once and open **demo.html** in your browser.

~~~sh
python demo.py
~~~

The demo creates 96 expected positions in a temporary image sequence. Seven frames are absent and two files are empty. The resulting plan selects just nine frames.

~~~text
-f 12..14,41..42,67,72..73,96
~~~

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
blender -b scene.blend -o "//retries/shot_####" -F PNG -f 12..14,41..42,67,72..73,96
~~~

Use a fresh output directory. Check the new frames before combining them with the original sequence. Very fragmented plans may need to be split across multiple commands.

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
