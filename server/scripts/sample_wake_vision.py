# AI-generated with Claude Code, 2026-11-28, reviewed by Joonhyung Han
"""Draw the person check's benchmark from Wake Vision's test split (Testing Documentation 3.1, FR-4.13, #281).

Wake Vision (Harvard-Edge/Wake-Vision on Hugging Face, arXiv 2405.00892) labels each photo person or no person; its
test split, 55,763 photos of Open Images' test set, was labeled again by hand. This script draws a fixed sample of it,
with no labeling of our own, and fetches only the drawn photos. It does not import pix_server. Run it through uv from
server/:

    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py
    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py --seed 7 --core 150 --extra 50
    uv run --with pyarrow --with huggingface_hub scripts/sample_wake_vision.py --no-photos

Only the draw needs pyarrow and huggingface_hub; with eval/person_wake_vision.json there, `uv run
scripts/sample_wake_vision.py` fetches its photos.

The sample has a core, drawn evenly from the whole split (--core photos with a person and as many without), and three
sets of hard photos drawn apart from it (--extra each): `far`, a person whose box is under 10 % of the photo; `dark`,
a person in a photo whose mean grey level is under 85; and `depiction`, a statue, drawing, or other picture of a
person, labeled no person. The same seed, the split's revision, and the counts give the same photos.

Three steps, each skipped when its output is there:

1. The split's label columns are read from its Parquet files, without the photos, into <out>/test-labels.jsonl, and
   Open Images' list of its test photos (45 MB) and their boxes (77 MB) into <out>.
2. The sample is drawn and written to eval/person_wake_vision.json (committed): the seed, the revision, and each
   photo's row, file name, Open Images ID and rotation, set, label, and tags. The tags are Wake Vision's, and
   `person_box` or `no_person_box`: Wake Vision also labels a photo person for a hand or a face alone, so a photo in
   which Open Images boxes a whole person is told apart. The photos are not committed.
3. Each drawn photo is fetched from Open Images' public bucket, a JPEG of at most 1024 px, into <out>/photos/with/ or
   without/, with labels.json beside them in the form try_person_check.py, PersonCheckEval, and `eval_poses.py person`
   read. A photo the list marks as rotated is turned upright, as Wake Vision holds it, which needs Pillow. The dataset
   viewer is not the source: it serves photos of about 500 px and refuses a run of 900 requests.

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

DATASET = "Harvard-Edge/Wake-Vision"
SPLIT = "test"
# Open Images' test photos: the list that maps a Flickr file name to an image ID, and the bucket that holds the photos.
IMAGE_LIST_URL = "https://storage.googleapis.com/openimages/2018_04/test/test-images-with-rotation.csv"
PHOTO_URL = "https://open-images-dataset.s3.amazonaws.com/test/{image_id}.jpg"
# Open Images' boxes on its test photos, and the classes of a whole person among them: Boy, Person, Woman, Man, Girl.
BOXES_URL = "https://storage.googleapis.com/openimages/v5/test-annotations-bbox.csv"
PERSON_CLASSES = {"/m/01bl7v", "/m/01g317", "/m/03bt1vf", "/m/04yx4", "/m/05r655"}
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
# The hard sets, in the order they are drawn: name, the label, and the tag a photo must carry.
EXTRA_SETS = (("far", 1, "far"), ("dark", 1, "dark"), ("depiction", 0, "person_depiction"))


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


def draw(rows: list[dict], images: dict[str, tuple[str, int]], seed: int, core: int, extra: int) -> list[dict]:
    """The sample: the core first, then each hard set from the rows not yet drawn."""
    rng = random.Random(seed)
    drawn: list[dict] = []
    taken: set[int] = set()

    def take(name: str, label: int, tag: str | None, count: int) -> None:
        pool = [
            r
            for r in rows
            if r["person"] == label
            and r["row"] not in taken
            and r["filename"] in images
            and (tag is None or r[tag] == 1)
        ]
        if len(pool) < count:
            sys.exit(f"Only {len(pool)} photos for the set {name}, not {count}.")
        for row in sorted(rng.sample(pool, count), key=lambda r: r["row"]):
            taken.add(row["row"])
            drawn.append(
                {
                    "row": row["row"],
                    "filename": row["filename"],
                    "image_id": images[row["filename"]][0],
                    "rotation": images[row["filename"]][1],
                    "set": name,
                    "label": "with" if label == 1 else "without",
                    "tags": [tag_name for tag_name in TAGS if row.get(tag_name) == 1],
                }
            )

    take("core", 1, None, core)
    take("core", 0, None, core)
    for name, label, tag in EXTRA_SETS:
        take(name, label, tag, extra)
    return drawn


def tag_person_boxes(drawn: list[dict], out: Path) -> None:
    """Tag each drawn photo that Open Images boxes a whole person in, not a depiction: `person_box`.

    Wake Vision also labels a photo person for a hand, a face, or another part alone, which Pix's check need not pass
    (FR-4.13). A photo with a person and no such box gets `no_person_box`, so the report counts the two apart.
    """
    wanted = {entry["image_id"] for entry in drawn}
    boxed: set[str] = set()
    with cached(BOXES_URL, out).open(encoding="utf-8", newline="") as file:
        for box in csv.DictReader(file):
            if box["ImageID"] in wanted and box["LabelName"] in PERSON_CLASSES and box["IsDepiction"] != "1":
                boxed.add(box["ImageID"])
    for entry in drawn:
        if entry["image_id"] in boxed:
            entry["tags"].append("person_box")
        elif entry["label"] == "with":
            entry["tags"].append("no_person_box")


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
            if entry["rotation"]:
                from PIL import Image  # noqa: PLC0415  (only a rotated photo needs it)

                with Image.open(target) as image:
                    upright = image.rotate(entry["rotation"], expand=True)  # counterclockwise, as the list counts
                upright.save(target, quality=95)
            return None
        except (urllib.error.URLError, TimeoutError, OSError) as problem:
            error = f"{type(problem).__name__}: {problem}"
            time.sleep(2**attempt)
    return f"row {entry['row']}: {error}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seed", type=int, default=281)
    parser.add_argument("--core", type=int, default=300, help="photos with a person in the core, and as many without")
    parser.add_argument("--extra", type=int, default=100, help="photos in each hard set")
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
        drawn = draw(rows, read_image_list(out), args.seed, args.core, args.extra)
        tag_person_boxes(drawn, out)
        sample = {
            "dataset": DATASET,
            "split": SPLIT,
            "revision": revision,
            "seed": args.seed,
            "core": args.core,
            "extra": args.extra,
            "rows": len(rows),
            "photos": drawn,
        }
        sample_file.write_text(json.dumps(sample, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Drew {len(sample['photos'])} of {len(rows)} photos at {revision[:12]} into {sample_file}.")
    for name in ("core", *(extra_set[0] for extra_set in EXTRA_SETS)):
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
