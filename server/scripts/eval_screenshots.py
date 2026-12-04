# AI-generated with Claude Code, 2026-11-29, reviewed by Jaewan Park
# /// script
# requires-python = ">=3.11"
# dependencies = ["playwright>=1.65.2", "pillow>=12.3.0"]
# ///
"""The screenshot's cut test (Testing Documentation 3.1, FR-2.10): made-up phone screenshots of every candidate.

It does not import pix_server. `render` puts each generated pose candidate into one made-up phone screenshot, from the
HTML templates of eval/screenshots/, rendered in headless Brave through Playwright, and `check` compares the cuts the
phone made of them with the photo's known box. Run it from server/ with uv, which installs Playwright for this script
alone; it drives the installed Brave, so never run `playwright install`:

    uv run scripts/eval_screenshots.py render scripts/out/eval/auto scripts/out/eval/half_body  # one or more runs
    uv run scripts/eval_screenshots.py render scripts/out/eval/run1 --limit 20                   # a pilot
    uv run scripts/eval_screenshots.py check   # screenshots.json against the phone's cuts.jsonl

`render` takes every candidate RUN_DIR/sets/<set>/c<k>.jpg and names its screenshot <run>__<set>__c<k>, <run> being
the RUN_DIR's folder name. A hash of the seed and the name picks its template and format, so a screenshot never
depends on which runs are rendered with it or in what order. Five templates are to be cut (a feed post in light and
dark mode, a carousel post with a counter and dots, an image search's viewer, and a blog post) and two to be kept
whole (a profile grid and two photos side by side in a chat). Their other images are other candidates of the same run,
or plain colour blocks. About half of the screenshots are PNG at 1080 × 2400, as a phone saves one; the rest are
JPEG at 1080 × 2340, quality 80.
Each goes to DIR/<name>.png or .jpg (DIR is scripts/out/eval/phone/screenshots/ unless --out says otherwise, the
folder that goes to the phone), and DIR/screenshots.json lists them: the candidate's path relative to DIR, the
template, its kind (`cut` or `whole`), the format and size, and the photo's box in the file's pixels, which is null for
a template to keep whole; `appears` has every box where the candidate is seen. A screenshot that is there is never
made again, so an interrupted render continues where it stopped.

`check` reads the phone's cuts.jsonl (by default scripts/out/eval/outline-eval/cuts.jsonl), one line per screenshot,
of which the last line of a name wins, since a re-run appends: `cut` is null, or the cut's edges in decoded pixels with
`relative`, the same edges as fractions of the decoded size, which it scales to the screenshot's size. A screenshot of
a template to cut is cut right when each edge is within 0.5 % of the screenshot's width of the photo's edge, the top
and bottom too; one to keep whole is right when it is not cut. It reports each share with a Wilson 95 % interval, for
each template and format, and every miss with how far off each edge is, in cut-check.json beside screenshots.json. A
screenshot the phone has no line for is reported as missing, not as wrong; one whose file_width and file_height on
the phone differ from the rendered size is listed, and still checked by its fractions.
"""

import argparse
import hashlib
import io
import json
import math
import os
import random
import re
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

from PIL import Image
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

SERVER = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = SERVER / "eval" / "screenshots"
OUT = Path(__file__).parent / "out" / "eval"
# `phone/` is what goes to the phone, beside `eval_poses.py phone`'s `phone/candidates/`; the phone's results come
# back to `outline-eval/`.
SCREENSHOTS = OUT / "phone" / "screenshots"
CUTS = OUT / "outline-eval" / "cuts.jsonl"
BRAVE = "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"


@dataclass(frozen=True)
class Template:
    kind: str  # "cut": the photo is to be cut out; "whole": the screenshot is to be used whole
    others: int  # how many other images it may show


# Testing Documentation 3.1, *Templates*. The order is part of the seeded choice; append, never reorder.
TEMPLATES = {
    "feed-light": Template("cut", 1),
    "feed-dark": Template("cut", 1),
    "post-marks": Template("cut", 1),
    "google-images": Template("cut", 6),
    "blog-post": Template("cut", 0),
    "profile-grid": Template("whole", 21),
    "side-by-side": Template("whole", 1),
}


@dataclass(frozen=True)
class Format:
    suffix: str
    viewport: tuple[int, int]  # CSS px, rendered at SCALE
    size: tuple[int, int]  # the file's pixels


SCALE = 3
FORMATS = {
    # A phone's own screenshot.
    "png": Format(".png", (360, 800), (1080, 2400)),
    # A JPEG as wide as the phone's own screenshot.
    "jpeg": Format(".jpg", (360, 780), (1080, 2340)),
}
JPEG_QUALITY = 80
# The share of other images shown as plain colour blocks instead of other candidates.
BLOCK_SHARE = 0.2
SEED = 280

EDGES = ("left", "top", "right", "bottom")
# A cut is right when each edge is within this share of the screenshot's width of the photo's edge (3.1).
TOLERANCE = 0.005
# Testing Documentation 3.1's threshold for both kinds.
THRESHOLD = 0.90


@dataclass(frozen=True)
class Candidate:
    name: str
    path: Path
    run: str


@dataclass(frozen=True)
class Plan:
    template: str
    format: str
    seed: int  # the template's own seed, for its texts and layout
    others: tuple  # Paths of other candidates, or "#rrggbb" colour blocks


def find_candidates(run_dirs: list[str]) -> list[Candidate]:
    found = {}
    for run_dir in map(Path, run_dirs):
        run = run_dir.resolve().name
        paths = sorted(p for p in run_dir.glob("sets/*/c*.jpg") if re.fullmatch(r"c\d+", p.stem))
        if not paths:
            sys.exit(f"no candidates in {run_dir}/sets/*/c*.jpg")
        for path in paths:
            name = f"{run}__{path.parent.name}__{path.stem}"
            if name in found:
                sys.exit(f"two runs give {name}: give runs of different folder names")
            found[name] = Candidate(name, path, run)
    return [found[name] for name in sorted(found)]


def block(rng: random.Random) -> str:
    return "#" + "".join(f"{rng.randint(90, 215):02x}" for _ in range(3))


def make_plan(seed: int, candidate: Candidate, pool: list[Path]) -> Plan:
    """The candidate's template, format, and other images, from a hash of the seed and its name alone."""
    rng = random.Random(hashlib.sha256(f"{seed}/{candidate.name}".encode()).digest())
    template = rng.choice(list(TEMPLATES))
    format_ = rng.choice(list(FORMATS))
    page_seed = rng.getrandbits(32)
    choices = [path for path in pool if path != candidate.path]
    picked = rng.sample(choices, min(TEMPLATES[template].others, len(choices)))
    # Two photos side by side are the candidate and another candidate (3.1), never a block.
    others = tuple(path if template == "side-by-side" or rng.random() >= BLOCK_SHARE else block(rng) for path in picked)
    return Plan(template, format_, page_seed, others)


def page_url(plan: Plan, candidate: Candidate) -> str:
    query = {"photo": candidate.path.resolve().as_uri(), "seed": plan.seed}
    if plan.others:
        query["others"] = "|".join(o if isinstance(o, str) else o.resolve().as_uri() for o in plan.others)
    return f"{(TEMPLATE_DIR / f'{plan.template}.html').as_uri()}?{urlencode(query)}"


def scaled(box: dict | None, factor: float) -> dict | None:
    return None if box is None else {edge: round(box[edge] * factor, 2) for edge in EDGES}


def launch(playwright):
    """Headless Brave, with one page per format: the viewport sets the size, so Brave's window has no minimum."""
    browser = playwright.chromium.launch(executable_path=BRAVE, headless=True, args=["--force-color-profile=srgb"])
    pages = {}
    for name, format_ in FORMATS.items():
        width, height = format_.viewport
        pages[name] = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=SCALE)
    return browser, pages


def shoot(page, plan: Plan, candidate: Candidate, out: Path, seed: int) -> dict:
    """Renders one screenshot into [out] and returns its entry of screenshots.json."""
    format_ = FORMATS[plan.format]
    kind = TEMPLATES[plan.template].kind
    page.goto(page_url(plan, candidate))
    page.wait_for_function("window.pixReady === true", timeout=20_000)
    boxes = page.evaluate("window.pixBoxes")
    if (kind == "cut" and boxes["photo"] is None) or not boxes["appears"]:
        raise RuntimeError(f"{plan.template} does not show the candidate")
    png = page.screenshot(type="png")
    image = Image.open(io.BytesIO(png))
    rendered = (format_.viewport[0] * SCALE, format_.viewport[1] * SCALE)
    if image.size != rendered:
        raise RuntimeError(f"{plan.template} rendered {image.size}, not {rendered}")
    file = out / f"{candidate.name}{format_.suffix}"
    if plan.format == "png":
        file.write_bytes(png)
    else:
        image.convert("RGB").resize(format_.size, Image.Resampling.LANCZOS).save(file, "JPEG", quality=JPEG_QUALITY)
    factor = SCALE * format_.size[0] / rendered[0]
    return {
        "name": candidate.name,
        "candidate": os.path.relpath(candidate.path, out),
        "template": plan.template,
        "kind": kind,
        "format": plan.format,
        "size": list(format_.size),
        "photo": scaled(boxes["photo"], factor) if kind == "cut" else None,
        "appears": [scaled(box, factor) for box in boxes["appears"]],
        "file": file.name,
        "seed": seed,
        "others": [o if isinstance(o, str) else os.path.relpath(o, out) for o in plan.others],
        "options": boxes["options"],
    }


def save_index(index: Path, entries: dict) -> None:
    temporary = index.with_suffix(".json.tmp")
    temporary.write_text(json.dumps([entries[name] for name in sorted(entries)], ensure_ascii=False, indent=1))
    temporary.replace(index)


def render(args: argparse.Namespace) -> None:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    index = out / "screenshots.json"
    entries = {entry["name"]: entry for entry in json.loads(index.read_text())} if index.exists() else {}
    seeds = {entry["seed"] for entry in entries.values()} - {args.seed}
    if seeds:
        sys.exit(f"{index} holds screenshots of seed {sorted(seeds)}; render seed {args.seed} into another folder")
    found = find_candidates(args.runs)
    pools: dict[str, list[Path]] = {}
    for candidate in found:
        pools.setdefault(candidate.run, []).append(candidate.path)
    if args.limit:
        found = found[: args.limit]
    todo = [c for c in found if not (c.name in entries and (out / entries[c.name]["file"]).is_file())]
    print(f"{len(found) - len(todo)} of {len(found)} screenshots already in {out}; {len(todo)} to render")
    if not todo:
        return
    failed = []
    started = time.monotonic()
    with sync_playwright() as playwright:
        browser, pages = launch(playwright)
        try:
            for done, candidate in enumerate(todo, 1):
                plan = make_plan(args.seed, candidate, pools[candidate.run])
                try:
                    entries[candidate.name] = shoot(pages[plan.format], plan, candidate, out, args.seed)
                except (PlaywrightError, RuntimeError) as error:
                    failed.append(candidate.name)
                    print(f"  {candidate.name} ({plan.template}): {str(error).splitlines()[0]}", file=sys.stderr)
                if done % 25 == 0 or done == len(todo):
                    save_index(index, entries)
                    seconds = time.monotonic() - started
                    left = (len(todo) - done) * seconds / done
                    print(f"  {done}/{len(todo)}, {seconds / done:.2f} s each, about {left / 60:.0f} min left")
        finally:
            save_index(index, entries)
            browser.close()
    kinds = {kind: sum(1 for e in entries.values() if e["kind"] == kind) for kind in ("cut", "whole")}
    formats = {name: sum(1 for e in entries.values() if e["format"] == name) for name in FORMATS}
    print(f"{len(entries)} screenshots in {index}: {kinds['cut']} to cut, {kinds['whole']} to keep whole; {formats}")
    if failed:
        sys.exit(f"{len(failed)} failed; run again to retry them")


# The same helper as eval_poses.py's, copied so that each script stands alone.
def wilson(hits: int, total: int) -> tuple[float, float]:
    if total == 0:
        return (math.nan, math.nan)
    z, p = 1.96, hits / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return (max(0.0, centre - half), min(1.0, centre + half))


def tally(results: list[dict]) -> dict:
    right = sum(1 for r in results if r["right"])
    total = len(results)
    low, high = wilson(right, total)
    return {
        "right": right,
        "total": total,
        "share": right / total if total else None,
        "wilson95": [low, high] if total else None,
    }


def share(counts: dict) -> str:
    if not counts["total"]:
        return "—"
    low, high = counts["wilson95"]
    return (
        f"{100 * counts['share']:5.1f} % ({counts['right']}/{counts['total']}; 95 % {100 * low:.0f}–{100 * high:.0f} %)"
    )


def phone_cut(record: dict, size: tuple[int, int]) -> dict | None:
    """The phone's cut in the screenshot's pixels: its fractions scaled to the size, else its decoded pixels."""
    cut = record.get("cut")
    if cut is None:
        return None
    width, height = size
    across = {"left": width, "right": width, "top": height, "bottom": height}
    relative = cut.get("relative")
    if relative is not None:
        return {edge: relative[edge] * across[edge] for edge in EDGES}
    down = {"left": record["decoded_width"], "right": record["decoded_width"]}
    down |= {"top": record["decoded_height"], "bottom": record["decoded_height"]}
    return {edge: cut[edge] * across[edge] / down[edge] for edge in EDGES}


def check(args: argparse.Namespace) -> None:
    shots_path = Path(args.screenshots)
    shots = json.loads(shots_path.read_text())
    records = {}
    for line in Path(args.cuts).read_text().splitlines():
        if line.strip():
            record = json.loads(line)
            records[record["name"]] = record  # a re-run appends, so the last line wins
    known = {shot["name"] for shot in shots}
    results, misses, missing, mismatched, times = [], [], [], [], []
    for shot in shots:
        record = records.get(shot["name"])
        if record is None:
            missing.append(shot["name"])
            continue
        size = tuple(shot["size"])
        if (record.get("file_width"), record.get("file_height")) != size or record.get("format", shot["format"]) != (
            shot["format"]
        ):
            # The phone read another file than the one rendered; the fractions still compare.
            mismatched.append(shot["name"])
        if record.get("ms") is not None:
            times.append(record["ms"])
        cut = phone_cut(record, size)
        width = size[0]
        if shot["kind"] == "whole":
            right = cut is None
            off = None
        elif cut is None:
            right, off = False, None
        else:
            off = {edge: cut[edge] - shot["photo"][edge] for edge in EDGES}
            right = all(abs(off[edge]) <= TOLERANCE * width for edge in EDGES)
        result = {"name": shot["name"], "template": shot["template"], "format": shot["format"]}
        result |= {"kind": shot["kind"], "right": right}
        results.append(result)
        if not right:
            miss = result | {
                "reason": "cut" if shot["kind"] == "whole" else "not cut" if cut is None else "edges",
                "photo": shot["photo"],
                "appears": shot["appears"],
                "cut": None if cut is None else {edge: round(cut[edge], 1) for edge in EDGES},
            }
            if off is not None:
                miss["off_px"] = {edge: round(off[edge], 1) for edge in EDGES}
                miss["off_width_percent"] = {edge: round(100 * off[edge] / width, 2) for edge in EDGES}
            misses.append(miss)

    def of(**match) -> list[dict]:
        return [r for r in results if all(r[key] == value for key, value in match.items())]

    report = {
        "screenshots": str(shots_path),
        "cuts": str(args.cuts),
        "tolerance_width": TOLERANCE,
        "threshold": THRESHOLD,
        "screenshots_total": len(shots),
        "checked": len(results),
        "cut": tally(of(kind="cut")),
        "whole": tally(of(kind="whole")),
        "templates": {name: tally(of(template=name)) for name in TEMPLATES},
        "formats": {name: {kind: tally(of(format=name, kind=kind)) for kind in ("cut", "whole")} for name in FORMATS},
        "phone_ms": ({"median": statistics.median(times), "max": max(times), "count": len(times)} if times else None),
        "missing": missing,
        "unknown": sorted(set(records) - known),
        "size_mismatch": mismatched,
        "misses": misses,
    }
    out = Path(args.out) if args.out else shots_path.parent / "cut-check.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1))

    print(f"{len(results)} of {len(shots)} screenshots checked; {len(missing)} missing from {args.cuts}")
    print(f"  to cut, cut right:          {share(report['cut'])}   threshold ≥ {100 * THRESHOLD:.0f} %")
    print(f"  to keep whole, kept whole:  {share(report['whole'])}   threshold ≥ {100 * THRESHOLD:.0f} %")
    for name, counts in report["templates"].items():
        print(f"    {name:<14} {TEMPLATES[name].kind:<6} {share(counts)}")
    for name, kinds in report["formats"].items():
        print(f"    {name:<5} cut {share(kinds['cut'])}; whole {share(kinds['whole'])}")
    if report["phone_ms"]:
        print(
            f"  the phone's cut: median {report['phone_ms']['median']:.0f} ms, max {report['phone_ms']['max']:.0f} ms"
        )
    if report["unknown"]:
        print(f"  {len(report['unknown'])} lines name no screenshot of {shots_path.name}")
    if mismatched:
        print(f"  {len(mismatched)} screenshots had another size or format on the phone")
    for miss in misses[:10]:
        detail = miss.get("off_width_percent") or miss["reason"]
        print(f"  miss {miss['name']} ({miss['template']}, {miss['format']}): {detail}")
    if len(misses) > 10:
        print(f"  … {len(misses) - 10} more misses")
    print(f"Written to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    r = commands.add_parser("render", help="make a screenshot of every candidate")
    r.add_argument("runs", nargs="+", metavar="RUN_DIR", help="an evaluation run's folder, with sets/<set>/c<k>.jpg")
    r.add_argument("--out", default=str(SCREENSHOTS), help="default: scripts/out/eval/phone/screenshots")
    r.add_argument("--seed", type=int, default=SEED)
    r.add_argument("--limit", type=int, help="only the first N candidates by name, for a pilot")

    c = commands.add_parser("check", help="the phone's cuts against the photos' boxes")
    c.add_argument("screenshots", nargs="?", default=str(SCREENSHOTS / "screenshots.json"), metavar="SCREENSHOTS_JSON")
    c.add_argument("cuts", nargs="?", default=str(CUTS), metavar="CUTS_JSONL")
    c.add_argument("--out", help="default: cut-check.json beside SCREENSHOTS_JSON")

    args = parser.parse_args()
    if args.command == "render":
        render(args)
    else:
        check(args)


if __name__ == "__main__":
    main()
