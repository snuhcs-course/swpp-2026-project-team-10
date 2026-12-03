# AI-generated with Claude Code, 2026-12-02, reviewed by Joonhyung Han
"""Collect candidate photos for the person check's hand-labeled set, the page on which we label them, and the set
that the labels make (FR-4.13, Testing Documentation 3.1, #281).

The candidates come from Wikimedia Commons, as the photos of eval/person/ do. A photo free of copyright is taken first:
one that Commons states as CC0, then one in the public domain, and a CC BY or CC BY-SA photo only when a category is
still short. It does not import pix_server. Run it through uv from server/:

    uv run scripts/collect_person_photos.py collect             # search and fetch, about 10 minutes
    uv run scripts/collect_person_photos.py collect --only far  # one category again
    uv run scripts/collect_person_photos.py page                # label.html from the photos that are there
    uv run scripts/collect_person_photos.py build eval/labels/person-joonhyung-jaewan.json \
        --kinds eval/labels/person-kinds.json                   # eval/person/ from the labels

`collect` searches each category's queries (CATEGORIES), leaves out the photos of eval/person/ and a photo taken
before, and fetches each photo as Commons serves it at 1,600 px wide. Each is turned upright, cut at its center to the
nearest frame the app sends (3:4, 9:16, 1:1, 4:3, 16:9), made 1,024 px on its long side, and saved as JPEG 90 with no
metadata, into <out>/photos/, with its source, author, and licence in <out>/candidates.json.

A category is only where a photo was looked for, not its label: a search for a hiker also finds a hiker close by, and
one for an empty street a street with people. Delete a photo that is no use from <out>/photos/, then run `page`.
label.html holds the photos that are left, in a mixed order and without their category. Each of us opens it, answers
every photo (person, far person, no person, or drop), and downloads the labels. A far person counts as no person: the
check should refuse a scene whose people are too small to pose.

`build` makes the set of eval/person/ from the label files, which are kept in eval/labels/. It replaces what is there:
the photos of with/ and without/, labels.json, and SOURCES.md. A photo is kept when every label file gives it the
same answer and that answer is not drop. A person goes to with/, in the category `behind` when a note says so (BEHIND)
and `person` otherwise; a far person goes to without/ as `far`; a photo with no person goes to without/, in the
category that the file of --kinds gives it (what the photo shows: empty, animal, statue, mannequin, drawn, toy), or
`none` without that file. A photo is named after its category, and labels.json keeps the candidate's name.
"""

import argparse
import base64
import html
import io
import json
import random
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "person-check-benchmark/1.0 (a script that collects freely licensed photos)"
SERVER = Path(__file__).resolve().parents[1]
OUT = SERVER / "scripts" / "out" / "person-candidates"
SET = SERVER / "eval" / "person"
HELD_OUT = SET / "labels.json"
BEHIND = "뒷모습"  # the note we gave a person seen from behind
# What a search is limited to, in the order tried: a statement of CC0, a statement of the public domain, then any
# file, of which only the licences of ATTRIBUTION are taken.
FREE = ("haswbstatement:P275=Q6938433", "haswbstatement:P6216=Q19652")
ATTRIBUTION = re.compile(r"^CC BY(-SA)? \d")
APP_RATIOS = (3 / 4, 9 / 16, 1.0, 4 / 3, 16 / 9)
LONG_SIDE = 1024
MIN_SIDE = 1000  # of the original, so that the served photo is not enlarged
PAGE_SIDE = 768  # of a photo on the label page: enough to tell a far person

# Each category: its name, how many photos to take, whether its queries are limited to the photos Unsplash gave to
# the public domain (photographs of today, most of them CC0 on Commons), and the queries.
CATEGORIES = (
    ("near", 14, True, ("portrait woman", "portrait man", "face smile", "portrait girl", "portrait boy")),
    ("full", 26, True, ("woman standing", "man standing", "fashion street", "woman walking", "man walking", "model")),
    ("mid", 18, True, ("traveler", "tourist", "woman field", "man beach", "girl park", "woman bridge")),
    ("behind", 16, True, ("from behind", "back view", "facing away", "looking at view", "looking out")),
    ("sitting", 16, True, ("sitting bench", "sitting steps", "woman sitting", "man sitting", "sitting grass")),
    ("selfie", 10, False, ("selfie", "mirror selfie", "taking a selfie")),
    ("partial", 10, True, ("hiding face", "behind leaves", "covering face", "peeking", "hands holding")),
    ("lowlight", 16, True, ("night portrait", "silhouette person", "neon", "dark portrait", "concert crowd")),
    ("group", 16, True, ("friends", "group of people", "couple", "crowd street", "family")),
    (
        "far",
        80,
        True,
        (
            "hiker mountain",
            "alone beach",
            "person landscape",
            "lone figure",
            "person desert",
            "person cliff",
            "surfer ocean",
            "skier",
            "person lake",
            "person fog",
            "person field",
            "person dunes",
            "person waterfall",
            "walking snow",
            "tiny person",
            "person distance",
            "lone hiker",
            "standing on rock",
            "mountain top person",
            "walking alone road",
            "person horizon",
            "kayak lake",
            "climber",
            "people beach aerial",
            "person canyon",
        ),
    ),
    (
        "empty",
        30,
        True,
        (
            "empty street",
            "empty room",
            "interior",
            "forest path",
            "alley",
            "living room",
            "cafe interior",
            "staircase",
            "landmark",
            "beach waves",
            "building",
            "kitchen",
        ),
    ),
    ("statue", 16, False, ("statue", "sculpture figure", "bust portrait sculpture", "monument statue")),
    ("mannequin", 10, False, ("mannequin", "mannequin shop window", "dress form")),
    ("animal", 12, True, ("dog", "cat", "monkey", "horse", "bird")),
    ("drawn", 12, False, ("mural face", "street art portrait", "graffiti face", "poster portrait", "billboard")),
    ("toy", 10, False, ("doll", "minifigure", "action figure", "toy figure", "puppet")),
)

ANSWERS = (
    ("with", "Person", "a real person the app could give a pose: any part of the body, from any side"),
    ("far", "Far person", "the only people are too small to pose: each shorter than about a fifth of the photo"),
    ("without", "No person", "no real person: an empty place, an animal, a statue, a mannequin, a picture, a toy"),
    ("drop", "Drop", "not a photo a phone would take of a scene, or impossible to tell"),
)


def ask(params: dict[str, str], tries: int = 5) -> dict:
    url = API_URL + "?" + urllib.parse.urlencode({"action": "query", "format": "json", **params})
    return json.loads(fetch(url, tries))


def fetch(url: str, tries: int = 5) -> bytes:
    """A file of Commons; a refusal for too many requests is waited out."""
    problem: Exception | None = None
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            problem = error
            time.sleep(5 * 2**attempt if getattr(error, "code", None) == 429 else 2**attempt)
    raise RuntimeError(f"{url}: {problem}")


def search(query: str, limit: int) -> list[dict]:
    """The files a search finds, in its order, each with its size, licence, author, and the photo to fetch."""
    answer = ask(
        {
            "generator": "search",
            "gsrnamespace": "6",
            "gsrlimit": str(limit),
            "gsrsearch": f"filetype:bitmap fileres:>{MIN_SIDE} {query}",
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": "1600",
            "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist",
        }
    )
    found = []
    for page in sorted(answer.get("query", {}).get("pages", {}).values(), key=lambda page: page["index"]):
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        if info.get("mime") != "image/jpeg" or min(info.get("width", 0), info.get("height", 0)) < MIN_SIDE:
            continue
        if not 9 / 16 - 0.02 <= info["width"] / info["height"] <= 16 / 9 + 0.02:
            continue  # a panorama, which the app's frames would cut to a part
        found.append(
            {
                "title": page["title"],
                "page": info["descriptionurl"],
                "photo": info.get("thumburl") or info["url"],
                "author": " ".join(
                    re.sub(r"<[^>]+>", " ", html.unescape(meta.get("Artist", {}).get("value", ""))).split()
                ),
                "licence": meta.get("LicenseShortName", {}).get("value", ""),
                "licence_url": meta.get("LicenseUrl", {}).get("value", ""),
            }
        )
    return found


def find(name: str, count: int, unsplash: bool, queries: tuple[str, ...], taken: set[str]) -> list[dict]:
    """Up to `count` files of a category, the free ones first, taken in turn from its queries."""
    chosen: list[dict] = []
    for limit in (*FREE, ""):
        results = []
        for query in queries:
            text = " ".join(part for part in (limit, "intitle:Unsplash" if unsplash else "", query) if part)
            results.append([{**file, "query": query} for file in search(text, 50)])
            time.sleep(0.5)
        for turn in range(max((len(result) for result in results), default=0)):
            for result in results:
                if turn >= len(result) or len(chosen) >= count:
                    continue
                file = result[turn]
                free = file["licence"] == "CC0" or file["licence"].lower().startswith("public domain")
                if file["title"] in taken or not (free or (not limit and ATTRIBUTION.match(file["licence"]))):
                    continue
                taken.add(file["title"])
                chosen.append({**file, "category": name})
        if len(chosen) >= count:
            break
    return chosen


def prepare(data: bytes) -> tuple[Image.Image, str]:
    """The photo as the set holds it, and what was cut, in the served photo's pixels."""
    with Image.open(io.BytesIO(data)) as image:
        photo = ImageOps.exif_transpose(image).convert("RGB")
    width, height = photo.size
    ratio = min(APP_RATIOS, key=lambda ratio: abs(ratio - width / height))
    cut_width, cut_height = min(width, round(height * ratio)), min(height, round(width / ratio))
    left, top = (width - cut_width) // 2, (height - cut_height) // 2
    photo = photo.crop((left, top, left + cut_width, top + cut_height))
    photo.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)
    cut = (
        f"x {left}-{left + cut_width}, y {top}-{top + cut_height} of {width}x{height}, to {photo.width}x{photo.height}"
    )
    return photo, cut


def collect(args: argparse.Namespace) -> None:
    out = Path(args.out)
    photos = out / "photos"
    photos.mkdir(parents=True, exist_ok=True)
    record = out / "candidates.json"
    candidates: list[dict] = json.loads(record.read_text(encoding="utf-8")) if record.exists() else []
    if args.only:
        candidates = [candidate for candidate in candidates if candidate["category"] not in args.only]
    held_out = {entry["source"] for entry in json.loads(HELD_OUT.read_text(encoding="utf-8"))}
    taken = held_out | {candidate["title"] for candidate in candidates}
    for name, count, unsplash, queries in CATEGORIES:
        if (args.only and name not in args.only) or any(candidate["category"] == name for candidate in candidates):
            continue
        files = find(name, count, unsplash, queries, taken)
        number = 0
        for file in files:
            try:
                photo, cut = prepare(fetch(file["photo"]))
            except (RuntimeError, OSError) as error:
                print(f"  {file['title']}: {error}", flush=True)
                continue
            number += 1
            file["file"] = f"{name}-{number:02d}.jpg"
            file["cut"] = cut
            photo.save(photos / file["file"], "JPEG", quality=90)
            candidates.append(file)
            time.sleep(0.3)
        free = sum(file["licence"] == "CC0" or file["licence"].lower().startswith("public") for file in files)
        print(f"{name:<10} {number} of {count} photos, {free} free of copyright", flush=True)
        record.write_text(json.dumps(candidates, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(candidates)} candidates in {photos}; delete what is no use, then run `page`.")


def page(args: argparse.Namespace) -> None:
    out = Path(args.out)
    candidates = json.loads((out / "candidates.json").read_text(encoding="utf-8"))
    there = [candidate for candidate in candidates if (out / "photos" / candidate["file"]).exists()]
    if not there:
        sys.exit(f"No photos in {out / 'photos'}; run `collect` first.")
    random.Random(args.seed).shuffle(there)  # mixed, so that a photo's neighbours do not give its category away
    items = []
    for candidate in there:
        with Image.open(out / "photos" / candidate["file"]) as image:
            small = image.convert("RGB")
        small.thumbnail((PAGE_SIDE, PAGE_SIDE), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        small.save(buffer, "JPEG", quality=80)
        items.append(
            {"id": candidate["file"], "photo": "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()}
        )
    answers = "".join(f"<dt>{html.escape(name)}</dt><dd>{html.escape(meaning)}</dd>" for _, name, meaning in ANSWERS)
    text = (
        LABEL_PAGE.replace("{{ITEMS}}", json.dumps(items))
        .replace("{{ANSWERS}}", json.dumps([[key, name] for key, name, _ in ANSWERS]))
        .replace("{{MEANINGS}}", answers)
        .replace("{{SAMPLE}}", f"{args.seed}-{len(items)}")
    )
    (out / "label.html").write_text(text, encoding="utf-8")
    print(
        f"{len(items)} photos in {out / 'label.html'}; each of us opens it, answers every photo, and downloads the labels"
    )


def build(args: argparse.Namespace) -> None:
    out, target = Path(args.out), Path(args.set)
    candidates = json.loads((out / "candidates.json").read_text(encoding="utf-8"))
    there = sorted(
        (candidate for candidate in candidates if (out / "photos" / candidate["file"]).exists()),
        key=lambda candidate: candidate["file"],
    )
    files = [json.loads(Path(path).read_text(encoding="utf-8")) for path in args.labels]
    for path, file in zip(args.labels, files, strict=True):
        if file.get("kind") != "person":
            sys.exit(f"{path} does not hold person labels")
    kinds = json.loads(Path(args.kinds).read_text(encoding="utf-8"))["labels"] if args.kinds else {}

    kept: list[dict] = []
    left_out = {"unanswered": 0, "answered differently": 0, "dropped": 0}
    numbers: dict[str, int] = {}
    for candidate in there:
        answers = [file["labels"].get(candidate["file"], {}) for file in files]
        given = {answer.get("answer") for answer in answers}
        if None in given:
            left_out["unanswered"] += 1
        elif len(given) > 1:
            left_out["answered differently"] += 1
        elif given == {"drop"}:
            left_out["dropped"] += 1
        else:
            notes = " / ".join(dict.fromkeys(note for answer in answers if (note := answer.get("note", "").strip())))
            if given == {"with"}:
                label, category = "with", "behind" if BEHIND in notes else "person"
            elif given == {"far"}:
                label, category = "without", "far"
            else:
                label, category = "without", kinds.get(candidate["file"], "none")
            numbers[category] = numbers.get(category, 0) + 1
            kept.append(
                {
                    "file": f"{label}/{category}-{numbers[category]:02d}.jpg",
                    "label": label,
                    "category": category,
                    "source": candidate["title"],
                    "notes": notes,
                    "candidate": candidate["file"],
                }
            )
    if not kept:
        sys.exit("The labels keep no photo.")

    for folder in ("with", "without"):
        (target / folder).mkdir(parents=True, exist_ok=True)
        for old in (target / folder).iterdir():
            old.unlink()
    kept.sort(key=lambda entry: entry["file"])
    of = {candidate["file"]: candidate for candidate in there}
    rows = []
    for entry in kept:
        candidate = of[entry["candidate"]]
        shutil.copyfile(out / "photos" / entry["candidate"], target / entry["file"])
        title, author = (" ".join(candidate[key].replace("|", "/").split()) for key in ("title", "author"))
        rows.append(
            f"| `{entry['file']}` | [{title}]({candidate['page']}) | {author} "
            f"| [{candidate['licence']}]({candidate['licence_url']}) | {candidate['cut']} |"
        )
    (target / "labels.json").write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    licences: dict[str, int] = {}
    for entry in kept:
        licence = of[entry["candidate"]]["licence"]
        licences[licence] = licences.get(licence, 0) + 1
    counted = ", ".join(f"{count} {licence}" for licence, count in sorted(licences.items(), key=lambda item: -item[1]))
    credit = (
        " A CC BY or CC BY-SA photo requires crediting its author and licence as below, and CC BY-SA also requires "
        "sharing an adaptation, such as these cuts, under the same licence."
        if any(ATTRIBUTION.match(licence) for licence in licences)
        else " None of them needs attribution."
    )
    labelers = ", ".join(file.get("labeler") or "unnamed" for file in files)
    (target / "SOURCES.md").write_text(
        SOURCES.format(count=len(kept), labelers=labelers, licences=counted, credit=credit, rows="\n".join(rows)),
        encoding="utf-8",
    )
    people = sum(entry["label"] == "with" for entry in kept)
    by_category = ", ".join(f"{category} {count}" for category, count in sorted(numbers.items()))
    print(f"{len(kept)} photos in {target}: {people} with a person, {len(kept) - people} without ({by_category})")
    print("left out: " + ", ".join(f"{count} {reason}" for reason, count in left_out.items()))


SOURCES = """# Person-check test set: sources

The {count} photos are from Wikimedia Commons, collected and made into this set by `scripts/collect_person_photos.py` \
and labeled by hand ({labelers}). Each was fetched as Commons serves it for a width of 1,600 px, turned upright by its \
EXIF orientation, converted to RGB, cut at its center to the nearest frame the app sends (3:4, 9:16, 1:1, 4:3, 16:9), \
made 1,024 px on its long side, and saved as JPEG at quality 90 with no metadata. The cut is given in the served \
photo's pixels. `labels.json` holds each photo's label, its category, and the name it had as a candidate.

Licences: {licences}.{credit}

| File | Commons title | Author | Licence | Cut |
|---|---|---|---|---|
{rows}
"""


LABEL_PAGE = """<!doctype html><meta charset=utf-8><title>Label person photos</title><style>
body{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:24px auto;max-width:900px;padding:0 16px;color:#16171a;background:#fff}
#bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #ddd;display:flex;gap:12px;align-items:center;flex-wrap:wrap;z-index:1}
button{font:inherit;padding:6px 16px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
button.on{background:#2f5d8a;color:#fff;border-color:#2f5d8a}button.on.with{background:#3a7d44;border-color:#3a7d44}
button.on.far{background:#b7791f;border-color:#b7791f}button.on.without{background:#c2463f;border-color:#c2463f}button.on.drop{background:#666;border-color:#666}
#photo{display:block;max-width:100%;max-height:70vh;margin:14px auto;border-radius:6px}#answers{display:flex;gap:10px;justify-content:center;flex-wrap:wrap}
#note{font:inherit;width:100%;box-sizing:border-box;margin-top:12px;padding:6px 10px;border:1px solid #bbb;border-radius:6px}
#dots{display:flex;flex-wrap:wrap;gap:3px;margin-top:16px}#dots i{width:12px;height:12px;border-radius:3px;background:#ddd;cursor:pointer}
#dots i.with{background:#3a7d44}#dots i.far{background:#b7791f}#dots i.without{background:#c2463f}#dots i.drop{background:#666}#dots i.here{outline:2px solid #16171a}
dt{font-weight:700;margin-top:8px}dd{margin:2px 0 0 0;color:#444}kbd{border:1px solid #bbb;border-radius:4px;padding:0 5px;font:inherit}</style>
<h1>Label person photos</h1>
<p>For each photo, answer on your own, without looking at anyone's answers: would the app have a person to give a pose?
Keys: <kbd>1</kbd> to <kbd>4</kbd> answer and go on, <kbd>←</kbd> <kbd>→</kbd> move.</p>
<details open><summary>The answers</summary><dl>{{MEANINGS}}</dl></details>
<div id=bar><label>Your name <input id=who size=12></label><span id=count></span><button id=prev>←</button><button id=next>→</button>
<button id=todo>Next unanswered</button><button id=save>Download labels</button></div>
<img id=photo><div id=answers></div><input id=note placeholder="Anything about this photo (optional)"><div id=dots></div>
<script>
const ITEMS={{ITEMS}}, ANSWERS={{ANSWERS}}, KEY="pix-labels-person-{{SAMPLE}}";
let labels={}; try{labels=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const $=id=>document.getElementById(id), who=$("who"); try{who.value=localStorage.getItem(KEY+"-who")||""}catch(e){}
who.oninput=()=>{try{localStorage.setItem(KEY+"-who",who.value)}catch(e){}};
const keep=()=>{try{localStorage.setItem(KEY,JSON.stringify(labels))}catch(e){}};
let at=Math.max(0,ITEMS.findIndex(it=>!(labels[it.id]||{}).answer));
const dots=ITEMS.map((it,i)=>{const d=document.createElement("i");d.onclick=()=>show(i);$("dots").appendChild(d);return d});
const buttons=ANSWERS.map(([key,name],n)=>{const b=document.createElement("button");b.textContent=(n+1)+" · "+name;
b.onclick=()=>answer(key);$("answers").appendChild(b);return b});
function show(i){at=Math.min(ITEMS.length-1,Math.max(0,i));const it=ITEMS[at],mine=labels[it.id]||{};$("photo").src=it.photo;
$("note").value=mine.note||"";buttons.forEach((b,n)=>b.className=mine.answer===ANSWERS[n][0]?"on "+ANSWERS[n][0]:"");
dots.forEach((d,n)=>d.className=((labels[ITEMS[n].id]||{}).answer||"")+(n===at?" here":""));
const done=ITEMS.filter(x=>(labels[x.id]||{}).answer).length;$("count").textContent=`photo ${at+1} of ${ITEMS.length} · ${done} answered`}
function answer(key){const id=ITEMS[at].id;labels[id]=labels[id]||{};labels[id].answer=key;keep();show(at+1<ITEMS.length?at+1:at)}
$("note").oninput=()=>{const id=ITEMS[at].id;labels[id]=labels[id]||{};labels[id].note=$("note").value;keep()};
$("prev").onclick=()=>show(at-1);$("next").onclick=()=>show(at+1);
$("todo").onclick=()=>{const i=ITEMS.findIndex(it=>!(labels[it.id]||{}).answer);if(i>=0)show(i)};
document.onkeydown=e=>{if(e.target.tagName==="INPUT")return;const n="1234".indexOf(e.key);
if(n>=0)answer(ANSWERS[n][0]);else if(e.key==="ArrowLeft")show(at-1);else if(e.key==="ArrowRight")show(at+1)};
$("save").onclick=()=>{const blob=new Blob([JSON.stringify({labeler:who.value,kind:"person",sample:"{{SAMPLE}}",labels},null,2)],{type:"application/json"});
const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="labels-person-"+(who.value||"me")+".json";a.click()};
show(at);
</script>"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    c = commands.add_parser("collect", help="search Commons and fetch the candidates")
    c.add_argument("--only", nargs="+", metavar="CATEGORY", help="collect these categories again")
    c.set_defaults(run=collect)
    p = commands.add_parser("page", help="label.html from the photos that are there")
    p.add_argument("--seed", type=int, default=281, help="the order of the photos on the page")
    p.set_defaults(run=page)
    b = commands.add_parser("build", help="the set of eval/person/ from our labels")
    b.add_argument("labels", nargs="+", help="the label files that label.html gave, one for each labeler")
    b.add_argument("--kinds", help="a label file that says what each photo without a person shows")
    b.add_argument("--set", default=str(SET), help="the set's folder, whose photos and records are replaced")
    b.set_defaults(run=build)
    for command in (c, p, b):
        command.add_argument("--out", default=str(OUT), help="the folder for the photos, their record, and the page")
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
