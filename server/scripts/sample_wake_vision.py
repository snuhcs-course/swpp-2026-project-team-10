# AI-generated with Claude Code, 2026-12-03, reviewed by Jaewan Park and Joonhyung Han
"""Draw the person check's benchmark from Wake Vision's test split (Testing Documentation 3.1, FR-4.13, #281).

Wake Vision (Harvard-Edge/Wake-Vision on Hugging Face, arXiv 2405.00892) labels each photo person or no person; its
test split, 55,763 photos of Open Images' test set, was labeled again by hand. This script draws a fixed sample of it,
with no labeling of our own, and fetches only the drawn photos. It does not import pix_server. Run it through uv from
server/:

    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py --core 4000 --extra 500 \
        --reuse eval/person_wake_vision_first.json
    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py --seed 7 --core 150 --extra 50
    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py --no-photos

Only the draw needs pyarrow and huggingface_hub; with eval/person_wake_vision.json there, `uv run
scripts/sample_wake_vision.py` fetches its photos.

Wake Vision's labels are not the app's: it labels a photo person for a hand or a face alone, or for a far or dark
figure, and the server's check refuses a person shorter than about a fifth of the photo (FR-4.13). So the pass mark is
counted on a core of clear photos, measured with Open Images' boxes: --core photos with a person (not a depiction, not
a group) who is at least --min-height of the photo's height, has a head or a face in the box, and stands at least twice
its height, in a photo Wake Vision marks neither dark nor a depiction; and as many without a person, with no box of a
person or of a part of one, and not a depiction. Four sets
are drawn apart from the core (--extra each) and reported alone, with no mark: `dark`, the core's people in a dark
photo; `small`, a person shorter than --min-height; `no_box`, a person with no whole-person box; and `depiction`, a
statue, drawing, or other picture of a person, labeled no person. A photo that Open Images lists as rotated is left
out, since its boxes may not match it upright. --reuse keeps an earlier sample's photos where they still fit their set
and draws only the rest, from photos that sample does not hold. The same seed, the split's revision, the counts, and
the reused sample give the same photos.

Three steps, each skipped when its output is there:

1. The split's label columns are read from its Parquet files, without the photos, into <out>/test-labels.jsonl, and
   Open Images' list of its test photos (45 MB), their boxes (77 MB), and its class names into <out>.
2. The sample is drawn and written to eval/person_wake_vision.json (committed): the seed, the revision, the minimum
   height, and each photo's row, file name, Open Images ID and rotation, set, label, tallest whole person's height
   as a share of the photo's, and tags. The tags are Wake Vision's, and `person_box` or `no_person_box`, whether Open
   Images boxes a whole person in it. The photos are not committed.
3. Each drawn photo is fetched from Open Images' public bucket, a JPEG of at most 1024 px, into <out>/photos/with/ or
   without/, with labels.json beside them in the form try_person_check.py, PersonCheckEval, and `eval_poses.py person`
   read. A photo the list marks as rotated is turned upright, as Wake Vision holds it, and the few that the bucket
   holds larger are made 1024 px on the long side. The dataset viewer is not the source: it serves photos of about
   500 px and refuses a run of 900 requests.

The photos are Flickr photos under CC BY 2.0, as Open Images lists them; the labels are CC BY 4.0.
"""

import argparse
import csv
import json
import random
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

DATASET = "Harvard-Edge/Wake-Vision"
SPLIT = "test"
# Open Images' test photos: the list that maps a Flickr file name to an image ID, and the bucket that holds the photos.
IMAGE_LIST_URL = "https://storage.googleapis.com/openimages/2018_04/test/test-images-with-rotation.csv"
PHOTO_URL = "https://open-images-dataset.s3.amazonaws.com/test/{image_id}.jpg"
# Open Images' boxes on its test photos, and the classes of a whole person among them: Boy, Person, Woman, Man, Girl.
BOXES_URL = "https://storage.googleapis.com/openimages/v5/test-annotations-bbox.csv"
PERSON_CLASSES = {"/m/01bl7v", "/m/01g317", "/m/03bt1vf", "/m/04yx4", "/m/05r655"}
# Open Images' class names, for the classes of a part of a person (Human face, Human hand, ...).
CLASSES_URL = "https://storage.googleapis.com/openimages/v5/class-descriptions-boxable.csv"
LONG_SIDE = 1024  # a fetched photo larger than this is made smaller, as the bucket mostly serves it
MIN_HEIGHT = 0.25  # a clear person's share of the photo's height: above the server's fifth, off its border
HEAD_RATIO = 2  # a clear person stands at least this many times the height of their head or face
SERVER = Path(__file__).resolve().parents[1]
SAMPLE_FILE = SERVER / "eval" / "person_wake_vision.json"
OUT = SERVER / "scripts" / "out" / "wake-vision"
TAGS = (
    "near",
    "medium_distance",
    "far",
    "dark",
    "normal_lighting",
    "bright",
    "depiction",
    "person_depiction",
    "non-person_depiction",
)
# The sets drawn apart from the core, in the order they are drawn.
EXTRA_SETS = ("dark", "small", "no_box", "depiction")


def read_labels(revision: str, out: Path, workers: int) -> list[dict]:
    """Every row of the split without its photo, in the split's order."""
    cache = out / f"{SPLIT}-labels.jsonl"
    if cache.exists():
        rows = [json.loads(line) for line in cache.read_text(encoding="utf-8").splitlines()]
        if rows and rows[0].get("revision") == revision:
            return rows[1:]
    import pyarrow.parquet as pq  # noqa: PLC0415  (only this step needs them)
    from huggingface_hub import HfFileSystem  # noqa: PLC0415

    fs = HfFileSystem()
    files = sorted(fs.glob(f"datasets/{DATASET}@{revision}/data/{SPLIT}-*.parquet"))
    if not files:
        sys.exit(f"No Parquet files of the {SPLIT} split at revision {revision}.")

    def read(path: str) -> list[dict]:
        # pre_buffer joins a row group's small label columns into two requests, around its photos.
        with fs.open(path, "rb") as file:
            parquet = pq.ParquetFile(file, pre_buffer=True)
            columns = [name for name in parquet.schema_arrow.names if name != "image"]
            rows = parquet.read(columns=columns).to_pylist()
        print(f"  {path.rsplit('/', 1)[-1]}: {len(rows)} rows", flush=True)
        return rows

    print(f"Reading the labels of {len(files)} files, without their photos ...", flush=True)
    with ThreadPoolExecutor(min(workers, 4)) as pool:  # more at once and Hugging Face slows every request
        parts = list(pool.map(read, files))
    rows = [{"row": index, **row} for index, row in enumerate(row for part in parts for row in part)]
    out.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({"revision": revision})] + [json.dumps(row) for row in rows]
    cache.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rows


def cached(url: str, out: Path) -> Path:
    """A file of Open Images, fetched once into the output folder."""
    cache = out / url.rsplit("/", 1)[-1]
    if not cache.exists():
        print(f"Fetching {url} ...", flush=True)
        out.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=600) as response:
            cache.write_bytes(response.read())
    return cache


def read_image_list(out: Path) -> dict[str, tuple[str, int]]:
    """Open Images' ID and rotation, in degrees counterclockwise to upright, of each test photo by its file name."""
    with cached(IMAGE_LIST_URL, out).open(encoding="utf-8", newline="") as file:
        return {
            line["OriginalURL"].rsplit("/", 1)[-1]: (line["ImageID"], int(float(line["Rotation"] or 0)))
            for line in csv.DictReader(file)
        }


Boxes = tuple[dict[str, float], dict[str, float], set[str]]


def read_boxes(out: Path) -> Boxes:
    """From Open Images' boxes, by test photo: the height of its tallest whole person (not a depiction, not a group),
    as a share of the photo's height; the same for a person with a head or a face in the box who stands at least
    twice the head's height, so that more than a hand, a foot, or a face shows; and whether it has a box of a person
    or of a part of one (Human face, Human hand, ...)."""
    with cached(CLASSES_URL, out).open(encoding="utf-8", newline="") as file:
        names = {row[0]: row[1] for row in csv.reader(file)}
    human = {label for label, name in names.items() if name.startswith("Human ")} | PERSON_CLASSES
    heads_classes = {label for label, name in names.items() if name in ("Human head", "Human face")}
    people: dict[str, list[tuple[float, ...]]] = {}
    heads: dict[str, list[tuple[float, ...]]] = {}
    anyone: set[str] = set()
    with cached(BOXES_URL, out).open(encoding="utf-8", newline="") as file:
        for box in csv.DictReader(file):
            if box["LabelName"] not in human:
                continue
            anyone.add(box["ImageID"])
            edges = tuple(float(box[key]) for key in ("XMin", "XMax", "YMin", "YMax"))
            if box["IsDepiction"] == "1":
                continue
            if box["LabelName"] in PERSON_CLASSES and box["IsGroupOf"] != "1":
                people.setdefault(box["ImageID"], []).append(edges)
            elif box["LabelName"] in heads_classes:
                heads.setdefault(box["ImageID"], []).append(edges)

    def has_head(person: tuple[float, ...], head: tuple[float, ...]) -> bool:
        x, y = (head[0] + head[1]) / 2, (head[2] + head[3]) / 2
        inside = person[0] <= x <= person[1] and person[2] <= y <= person[3]
        return inside and person[3] - person[2] >= HEAD_RATIO * (head[3] - head[2])

    tallest = {image: max(p[3] - p[2] for p in boxes) for image, boxes in people.items()}
    clear: dict[str, float] = {}
    for image, boxes in people.items():
        heights = [p[3] - p[2] for p in boxes if any(has_head(p, h) for h in heads.get(image, ()))]
        if heights:
            clear[image] = max(heights)
    return tallest, clear, anyone


def draw(
    rows: list[dict],
    images: dict[str, tuple[str, int]],
    boxes: Boxes,
    seed: int,
    core: int,
    extra: int,
    min_height: float,
    reuse: dict[int, str],
) -> list[dict]:
    """The sample: the core first, then each set apart from it. A row of `reuse` (row to set) is kept for its set when
    it still belongs there, and the rest of each set is drawn from the rows `reuse` does not hold."""
    rng = random.Random(seed)
    tallest, clear, anyone = boxes
    drawn: list[dict] = []
    taken: set[int] = set()

    def kind(row: dict) -> tuple[str, str] | None:
        """The set and label a row can be drawn for, or None for a row in none of them."""
        if row["filename"] not in images or images[row["filename"]][1]:
            return None  # not in Open Images' list, or rotated
        image_id = images[row["filename"]][0]
        height = tallest.get(image_id, 0.0)
        dark = row.get("dark") == 1
        if row["person"] == 1:
            if height >= min_height:
                if dark:
                    return ("dark", "with")
                if clear.get(image_id, 0.0) >= min_height and row.get("depiction") != 1:
                    return ("core", "with")
                return None
            if dark:
                return None
            return ("small", "with") if height > 0 else ("no_box", "with")
        if row.get("person_depiction") == 1:
            return ("depiction", "without")
        if not dark and image_id not in anyone:
            return ("core", "without")
        return None

    kinds = {row["row"]: kind(row) for row in rows}

    def take(name: str, label: str, count: int) -> None:
        kept = [r for r in rows if kinds[r["row"]] == (name, label) and reuse.get(r["row"]) == name][:count]
        pool = [r for r in rows if kinds[r["row"]] == (name, label) and r["row"] not in reuse and r["row"] not in taken]
        if len(pool) < count - len(kept):
            sys.exit(f"Only {len(kept)} kept and {len(pool)} new photos for the set {name}, not {count}.")
        for row in sorted(kept + rng.sample(pool, count - len(kept)), key=lambda r: r["row"]):
            taken.add(row["row"])
            image_id, rotation = images[row["filename"]]
            height = tallest.get(image_id, 0.0)
            tags = [tag_name for tag_name in TAGS if row.get(tag_name) == 1]
            tags.append("person_box" if height else "no_person_box")
            drawn.append(
                {
                    "row": row["row"],
                    "filename": row["filename"],
                    "image_id": image_id,
                    "rotation": rotation,
                    "set": name,
                    "label": label,
                    "height": round(height, 3),
                    "tags": tags,
                }
            )

    take("core", "with", core)
    take("core", "without", core)
    take("dark", "with", extra)
    take("small", "with", extra)
    take("no_box", "with", extra)
    take("depiction", "without", extra)
    return drawn


def photo_name(entry: dict) -> str:
    return f"wv-{entry['row']:05d}.jpg"


def fetch(entry: dict, photos: Path, tries: int = 5) -> str | None:
    """One photo from Open Images' bucket into with/ or without/, upright; the error's text when it does not come."""
    target = photos / entry["label"] / photo_name(entry)
    if target.exists() and target.stat().st_size > 0:
        return None
    error = "no answer"
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(PHOTO_URL.format(image_id=entry["image_id"]), timeout=60) as response:
                data = response.read()
            if not data.startswith(b"\xff\xd8"):
                return f"row {entry['row']} is not a JPEG"
            target.write_bytes(data)
            with Image.open(target) as image:
                image.load()
            changed = bool(entry["rotation"]) or max(image.size) > LONG_SIDE
            if entry["rotation"]:
                image = image.rotate(entry["rotation"], expand=True)  # counterclockwise, as the list counts
            # The bucket holds a few photos at full size; one of 100 megapixels ran the phone out of memory.
            image.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)
            if changed:
                image.save(target, quality=95)
            return None
        except (urllib.error.URLError, TimeoutError, OSError) as problem:
            error = f"{type(problem).__name__}: {problem}"
            time.sleep(2**attempt)
    return f"row {entry['row']}: {error}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=281)
    parser.add_argument("--core", type=int, default=300, help="photos with a person in the core, and as many without")
    parser.add_argument("--extra", type=int, default=100, help="photos in each set apart from the core")
    parser.add_argument(
        "--min-height", type=float, default=MIN_HEIGHT, help="a clear person's share of the photo's height"
    )
    parser.add_argument("--reuse", help="an earlier sample whose photos are kept where they still fit, the rest new")
    parser.add_argument("--revision", help="the dataset's commit; the latest by default, or the sample file's")
    parser.add_argument("--sample", default=str(SAMPLE_FILE), help="the sample's file")
    parser.add_argument("--out", default=str(OUT), help="the folder for the labels' cache and the photos")
    parser.add_argument("--workers", type=int, default=8, help="files or photos read at once")
    parser.add_argument("--redraw", action="store_true", help="draw again over an existing sample file")
    parser.add_argument("--no-photos", action="store_true", help="draw the sample without fetching its photos")
    args = parser.parse_args()
    out, sample_file = Path(args.out), Path(args.sample)

    if sample_file.exists() and not args.redraw:
        sample = json.loads(sample_file.read_text(encoding="utf-8"))
        print(f"{sample_file.name}: {len(sample['photos'])} photos, seed {sample['seed']}, kept as drawn.")
    else:
        revision = args.revision
        if not revision:
            from huggingface_hub import HfApi  # noqa: PLC0415

            revision = HfApi().dataset_info(DATASET).sha
        rows = read_labels(revision, out, args.workers)
        reuse = {}
        if args.reuse:
            reuse = {entry["row"]: entry["set"] for entry in json.loads(Path(args.reuse).read_text())["photos"]}
        drawn = draw(
            rows, read_image_list(out), read_boxes(out), args.seed, args.core, args.extra, args.min_height, reuse
        )
        sample = {
            "dataset": DATASET,
            "split": SPLIT,
            "revision": revision,
            "seed": args.seed,
            "core": args.core,
            "extra": args.extra,
            "min_height": args.min_height,
            "head_ratio": HEAD_RATIO,
            "reused": sum(entry["row"] in reuse for entry in drawn),
            "rows": len(rows),
            "photos": drawn,
        }
        sample_file.write_text(json.dumps(sample, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Drew {len(sample['photos'])} of {len(rows)} photos at {revision[:12]} into {sample_file}.")
    for name in ("core", *EXTRA_SETS):
        entries = [entry for entry in sample["photos"] if entry["set"] == name]
        people = sum(entry["label"] == "with" for entry in entries)
        print(f"  {name:<10} {people} with a person, {len(entries) - people} without")
    if args.no_photos:
        return

    photos = out / "photos"
    for label in ("with", "without"):
        (photos / label).mkdir(parents=True, exist_ok=True)
    print(f"Fetching the photos into {photos} ...", flush=True)
    with ThreadPoolExecutor(args.workers) as pool:
        errors = [error for error in pool.map(lambda entry: fetch(entry, photos), sample["photos"]) if error]
    labels = [
        {
            "file": f"{entry['label']}/{photo_name(entry)}",
            "label": entry["label"],
            "category": entry["set"],
            "source": entry["filename"],
            "tags": entry["tags"],
        }
        for entry in sample["photos"]
    ]
    (photos / "labels.json").write_text(json.dumps(labels, indent=1) + "\n", encoding="utf-8")
    if errors:
        sys.exit("\n".join([f"{len(errors)} photos did not come; run again to fetch them:", *errors[:10]]))
    print(f"{len(labels)} photos and labels.json are in {photos}.")


if __name__ == "__main__":
    main()
