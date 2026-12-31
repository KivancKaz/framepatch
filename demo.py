"""Make a disposable sequence of small PPM images with deliberate gaps."""
from pathlib import Path
from tempfile import TemporaryDirectory

from framepatch import audit, report, set_rescue

if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        for i in range(1, 97):
            if i in (12, 13, 14, 41, 72, 73, 96):
                continue
            path = Path(tmp) / f"orbit_{i:04}.ppm"
            if i in (42, 67):
                path.touch()
            else:
                path.write_bytes(b"P6\n4 4\n255\n" + bytes([i, 150, 215]) * 16)
        result = audit(tmp, "orbit_####.ppm", 1, 96)
        set_rescue(result, 3, anchor=48)
        with open("demo.html", "x", encoding="utf-8") as out:
            out.write(report(result))
        print("Open demo.html in your browser.")
