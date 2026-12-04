# AI-generated with Claude Code, 2026-12-02, reviewed by Jaewan Park, Dongje Park, and Joonhyung Han
# /// script
# requires-python = ">=3.11"
# dependencies = ["anthropic>=2.1,<3", "httpx2>=2.13.1", "pillow>=12.3.0"]
# ///
"""The AI module tests of pose generation, suggestions, tips, and the outline (Testing Documentation 3.1).

It does not import pix_server: `generate` sends the frozen cases of eval/pose_cases.json to a running Pix server the way
the app does, and `judge` has Claude check every candidate, set, and tip against eval/rubrics.toml. Run it from server/
with uv, which installs the Anthropic SDK for this script alone:

    uv run scripts/eval_poses.py generate --server http://127.0.0.1:8765 --run run1
    uv run scripts/eval_poses.py generate --run landmark --only s03 --situation landmark  # one situation's prompts
    uv run --env-file .env scripts/eval_poses.py judge run1             # Batch API, half price; waits for the results
    uv run --env-file .env scripts/eval_poses.py judge run1 --now       # direct calls, for a pilot
    uv run scripts/eval_poses.py report run1 run2 run3
    uv run scripts/eval_poses.py sample run1 --size 60                  # 60 candidates for two of us to label
    uv run scripts/eval_poses.py agree run1 --labels a.json b.json      # our labels against Claude's verdicts
    uv run --env-file .env scripts/eval_poses.py judge run1 --repeat 3  # the sample judged 3 times, for consistency
    uv run scripts/eval_poses.py person --phone phone.json --jev scripts/out/person/<run>/results.json

Iteration 5 makes one pass of seven runs, eval/instances.json's five and Landmark's 10 scenes twice more, and judges
the outlines the phone draws on them:

    uv run scripts/eval_poses.py generate --instance half_body         # its cases, with its situation
    uv run scripts/eval_poses.py generate --instance landmark --run landmark2   # the same cases with other seeds
    uv run --env-file .env scripts/eval_poses.py judge half_body       # rule 7 too; --route openrouter past the credit
    uv run scripts/eval_poses.py phone auto half_body full_body background landmark landmark2 landmark3
    uv run --env-file .env scripts/eval_poses.py judge auto --kinds outline           # after OutlineEval's pull
    uv run scripts/eval_poses.py report auto half_body full_body background landmark landmark2 landmark3 --instances
    uv run scripts/eval_poses.py sample auto half_body full_body background landmark landmark2 landmark3 --size 100
    uv run --env-file .env scripts/eval_poses.py controls auto half_body full_body background landmark --kind pose

`generate` follows the app's RemotePoseGenerator for each case twice, once with its description and once without (a
set of suggested poses): the scene prepared like the app's (upright, long side at most 1024 px, JPEG 85, no EXIF);
without a description, POST /pose-suggestions and then four POST /poses in parallel; with one, POST /poses with the
description at once and POST /pose-suggestions for three variations (10 s, the description again for any it does not
get), then the other three. Each request has the app's 60 s limit, `selfie` for a selfie, and the case's situation
(FR-4.8), or the one --situation gives every case; a selfie keeps its own. The time of a set runs
from its first request to its last candidate. Then one POST /pose-tips for one of the set's candidates, at a long side
of 768 px, in the case's language. Sets go one at a time by default, as one user's would, so the times are those of
one phone; --sets-at-once runs several, and the report says so. The server must allow the requests: start a local one
with raised limits (README, *Evaluate the AI modules*). Everything goes to scripts/out/eval/<run>/, one folder per set,
and a set that is there is never made again, so an interrupted run continues where it stopped. `retip` asks a run's
tips again for the same candidates, after a change to the tip's prompt or rules: the images stay, the tips before are
kept in each set's `tips_before`, and their judgments are set aside, those still on their way in a batch included.

`judge` sends Claude (claude-opus-5-5) one request per candidate with the scene and the candidate and one per suggested
set with its four poses, each with its rubric and a JSON schema; verdicts go to judgments.jsonl with the hash of the
texts it reads, and a request already judged is not sent again: a change to one rule's text judges again only the
candidates that read it. A Landmark candidate reads `[pose]`'s `same_background_landmark` in the place of
`same_background`. It reads ANTHROPIC_API_KEY; `--route openrouter` sends the same requests one at a time through
OpenRouter's Messages API to Anthropic alone, with OPENROUTER_API_KEY, for when the Anthropic credit runs out, and each
verdict records its route. A candidate of a situation's run is also judged on that situation's rule 7, and one of `auto`
that is not a selfie on the rule 7 of each situation whose run its scene is in, for the comparison. `--kinds outline`
judges the outline the phone drew on each candidate (OutlineEval's outlines.jsonl and layers/): the candidate, and the
candidate with the outline and its tint. `report` counts the rules each candidate breaks, the requests it follows, the
times, the suggested sets whose four poses all differ, and the tips that match their pose or hold a number or unit; with
several runs it gives each run and all together, with 95 % intervals. `sample`, `agree`, `controls`, and `judge
--repeat` check the judge (3.1, *Judge validation*); given several runs, `sample` and `agree` draw and count across
them, an equal share from each instance. The tips are checked by us, not by the judge: `sample --kind tip` writes
label-tips.html, where each of us answers every sentence of every tip, and `agree --kind tip` counts the tips that match
their pose from those answers into tip-check.json, which is where `report` takes the tips' metric from. The tips outside
our sample may be read a second way, through Claude Code (3.1), into tip-check-rest.json of the same shape, which
`report` gives on a line of its own. `judge --kinds tip` still has Claude read the tips, to try the rubric; its verdicts
are not reported. `person` puts the phone's person check (the app's PersonCheckEval on a device) and the server's
(try_person_check.py) together, as the app runs them. The photos go to the Pix server's models and to Anthropic."""

import argparse
import asyncio
import base64
import collections
import hashlib
import html
import io
import itertools
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from functools import partial
from pathlib import Path

import httpx2
from PIL import Image, ImageChops, ImageOps

# The server's own check of a tip's sentence, kept in step with poses/tips.py by that script.
from try_pose_tips import MEASURE

# The rules a tip is judged by (eval/rubrics.toml, [tip]); a tip matches its pose when it keeps them all. The names the
# judge reads the tip's lines under.
TIP_RULES = ("distance", "phone", "frame", "rest")


SERVER = Path(__file__).resolve().parents[1]
CASES = SERVER / "eval" / "pose_cases.json"
RUBRICS = SERVER / "eval" / "rubrics.toml"
INSTANCES = SERVER / "eval" / "instances.json"
PROMPTS = SERVER / "src" / "pix_server" / "poses" / "prompts.toml"
OUT = Path(__file__).parent / "out" / "eval"
# What goes to the phone (`phone`, then OutlineEval): candidates/ and screenshots/; and what OutlineEval's pull brings
# back: outlines.jsonl, layers/, and cuts.jsonl.
PHONE = OUT / "phone"
OUTLINE_EVAL = OUT / "outline-eval"

# The app's values (RemotePoseGenerator, RemotePoseTipper, PoseImageCodec).
POSE_COUNT = 4
REQUEST_SECONDS = 60
VARIATION_SECONDS = 10
TIP_SECONDS = 15
SCENE_LONG_SIDE = 1024
TIP_CANDIDATE_LONG_SIDE = 768
JPEG_QUALITY = 85
# The candidate's ratio, as the server's `ASPECT_RATIOS` in poses/generator.py: the app's frame closest to the scene's.
ASPECT_RATIOS = {"3:4": 3 / 4, "9:16": 9 / 16, "1:1": 1.0, "4:3": 4 / 3, "16:9": 16 / 9}
MODES = ("described", "suggested")
# The server's situations (`Situation` in poses/prompts.py).
SITUATIONS = ("default", "background", "half_body", "full_body", "landmark", "selfie")
# Rule 7, *Fits the situation* (3.1): the situations with a pose prompt of their own, by the rule each is judged on.
FITS = {
    "half_body": "fits_half_body",
    "full_body": "fits_full_body",
    "background": "fits_background",
    "landmark": "fits_landmark",
}
# The test instance a set belongs to, by its situation: `auto` runs every case its own, so its sets are Auto's or
# Selfie's, and each other run has its situation's.
INSTANCE_NAMES = {
    "default": "Auto",
    "selfie": "Selfie",
    "half_body": "Upper body",
    "full_body": "Full body",
    "background": "Scenery",
    "landmark": "Landmark",
}

# The judge (Testing Documentation 3.1). Opus 5.5 always thinks; effort sets how much.
JUDGE_MODEL = "claude-opus-5-5"
JUDGE_EFFORT = "medium"
JUDGE_MAX_TOKENS = 8000
JUDGE_CONCURRENCY = 8
# The judge's route when the Anthropic credit runs out (3.1): the same requests through OpenRouter's Messages API, with
# Anthropic as the only provider and every parameter required of it, or the request fails rather than go elsewhere.
OPENROUTER_MESSAGES = "https://openrouter.ai/api/v1/messages"
OPENROUTER_MODEL = "anthropic/claude-opus-5.5"
OPENROUTER_PROVIDER = {"only": ["anthropic"], "allow_fallbacks": False, "require_parameters": True}
# Requests per batch, so a batch stays well under the Batch API's 256 MB with two photos per request.
BATCH_SIZE = 100
# US dollars per million tokens in November 2026; the Batch API halves them.
PRICES = {"input": 4.0, "output": 20.0, "cache_read": 0.2, "cache_write": 5.0}

# The rules every candidate must keep (3.1); `selfie_stays_selfie` only for a selfie. `follows_request` and rule 7 are
# counted on their own, not as broken rules.
KEEP_RULES = ("same_person", "same_background", "whole_natural_body", "no_artifacts_or_text", "selfie_stays_selfie")
RULE_NAMES = {
    "same_person": "Same person",
    "same_background": "Same background",
    "whole_natural_body": "Whole, natural body",
    "no_artifacts_or_text": "No artifacts or text",
    "selfie_stays_selfie": "Selfie stays a selfie",
    "follows_request": "Follows the request",
    "fits_half_body": "Fits Upper body",
    "fits_full_body": "Fits Full body",
    "fits_background": "Fits Scenery",
    "fits_landmark": "Fits Landmark",
    "whole": "Whole",
    "nothing_else": "Nothing else",
    "follows_edge": "Follows the edge",
    "distance": "Distance",
    "phone": "Phone's height and tilt",
    "frame": "Side of the frame and room above the head",
    "rest": "A leaning line",
}
# The outline's rules (rubrics.toml, [outline]); an outline passes when it keeps all three.
OUTLINE_RULES = ("whole", "nothing_else", "follows_edge")
# How the judge sees an outline (3.1): the app's Pink (GuideColor.PINK) at full opacity over the camera's mint tint
# (R.color.camera_guide_fill), both photos at the candidate's size.
OUTLINE_PINK = (0xFF, 0x8F, 0xB1)
TINT = (0x5E, 0xEA, 0xD4)
OUTLINE_JPEG_QUALITY = 90
DIGIT = re.compile(r"[0-9０-９]")


# ---------------------------------------------------------------------------------------------------------------------
# Cases, photos, and files


@dataclass(frozen=True)
class Case:
    id: str
    scene: Path  # in scenes/ beside the cases file
    selfie: bool
    language: str
    description: str
    situation: str  # `default` when the case names none, `selfie` for a selfie


def load_cases(path: Path) -> list[Case]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    scenes = path.parent / "scenes"
    cases = [
        Case(
            c["id"],
            scenes / c["file"],
            bool(c["selfie"]),
            c["language"],
            c["description"],
            c.get("situation", "selfie" if c["selfie"] else "default"),
        )
        for c in raw
    ]
    ids = [case.id for case in cases]
    if len(set(ids)) != len(ids):
        sys.exit(f"{path}: duplicate case ids")
    for case in cases:
        if case.language not in ("en", "ko") or not 0 < len(case.description) <= 100:
            sys.exit(f"{path}: case {case.id} needs language en or ko and a description of 1-100 characters")
        if not case.scene.is_file():
            sys.exit(f"{path}: case {case.id}: no scene {case.scene}")
        if case.situation not in SITUATIONS or case.selfie != (case.situation == "selfie"):
            sys.exit(f"{path}: case {case.id}: situation must be one of {', '.join(SITUATIONS)}, selfie for a selfie")
    return cases


def jpeg(image: Image.Image, long_side: int) -> bytes:
    """As the app encodes a photo: RGB, the long side at most `long_side`, JPEG 85, no EXIF."""
    image = image.convert("RGB")
    scale = long_side / max(image.size)
    if scale < 1:
        image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=JPEG_QUALITY)
    return buffer.getvalue()


def prepared_scene(path: Path) -> bytes:
    with Image.open(path) as image:
        return jpeg(ImageOps.exif_transpose(image), SCENE_LONG_SIDE)


def aspect_ratio(size: tuple[int, int]) -> str:
    width, height = size
    return min(ASPECT_RATIOS, key=lambda name: abs(math.log(width / height / ASPECT_RATIOS[name])))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def run_dir(name: str) -> Path:
    """A run by its name, in scripts/out/eval/, or by a path to its folder."""
    return Path(name) if "/" in name else OUT / name


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("a", encoding="utf-8") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=SERVER, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def flatten(text: str) -> str:
    """rubrics.toml's wrapping: runs of spaces and line breaks are one space, but a line starting "- " starts a line."""
    lines = [" ".join(part.split()) for part in re.split(r"\n\s*(?=- )", text.strip())]
    return "\n".join(lines)


def load_rubrics() -> dict:
    with RUBRICS.open("rb") as file:
        raw = tomllib.load(file)
    return {
        key: flatten(value) if isinstance(value, str) else {k: flatten(v) for k, v in value.items()}
        for key, value in raw.items()
    }


# Rules whose text differs for one situation's candidates, in [pose] as `<rule>_<situation>` (3.1): the landmark prompt
# asks to frame in toward the landmark and to cut away what stands in front of the person.
VARIANTS = {"landmark": ("same_background",)}


def pose_texts(rubrics: dict, situation: str) -> dict[str, str]:
    """[pose]'s texts as a candidate of this situation reads them: its variants in their rules' places, and no other."""
    variants = {f"{rule}_{name}" for name, rules in VARIANTS.items() for rule in rules}
    texts = {key: text for key, text in rubrics["pose"].items() if key not in variants}
    for rule in VARIANTS.get(situation, ()):
        texts[rule] = rubrics["pose"][f"{rule}_{situation}"]
    return texts


def digest(*parts: object) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def pose_hash(rubrics: dict, situation: str, rules: list[str]) -> str:
    """A candidate's rubric: a hash of the texts it reads, the system text, the intro, and its rules (its situation's
    variants in their places), so a change to one rule's text judges again only the candidates that read it."""
    texts = pose_texts(rubrics, situation)
    return digest(rubrics["system"], texts["intro"], {rule: texts[rule] for rule in rules})


def rubric_hashes(rubrics: dict) -> dict[str, str]:
    """By kind, a hash of the texts that kind reads: the system text and its table, or [outline], which has a system
    text of its own. A verdict keeps its kind's, so a change to one kind's texts leaves the others' verdicts current.
    A pose has its own instead, from pose_hash."""
    return {
        "suggestions": digest(rubrics["system"], rubrics["suggestions"]),
        "tip": digest(rubrics["system"], rubrics["tip"]),
        "outline": digest(rubrics["outline"]),
    }


def load_instances() -> dict[str, list[str]]:
    """Iteration 5's runs and their cases (eval/instances.json); empty without the file."""
    if not INSTANCES.exists():
        return {}
    return json.loads(INSTANCES.read_text(encoding="utf-8"))["runs"]


def instance_of(record: dict) -> str:
    return INSTANCE_NAMES[record.get("situation", "default")]


def pose_rules(record: dict, instances: dict[str, list[str]], comparison: bool = True) -> list[str]:
    """The rules a candidate of this set is judged on (3.1): the first five, `selfie_stays_selfie` only for a selfie,
    then `follows_request`, then rule 7: its situation's in a situation's run, and for an Auto candidate, with
    `comparison`, the rule 7 of each situation whose run has its scene."""
    rules = [r for r in KEEP_RULES if r != "selfie_stays_selfie" or record["selfie"]] + ["follows_request"]
    situation = record.get("situation", "default")
    if situation in FITS:
        rules.append(FITS[situation])
    elif situation == "default" and comparison:
        rules += [rule for name, rule in FITS.items() if record["case"] in instances.get(name, ())]
    return rules


def phone_name(out: Path, folder: str, index: int) -> str:
    """A candidate's name on the phone (`phone`, OutlineEval) and in the made-up screenshots: run, set, candidate."""
    return f"{out.name}__{folder}__c{index}"


def outline_results(phone: Path) -> dict[str, dict]:
    """OutlineEval's answer for each candidate by its phone name, the last one when a name was run twice."""
    return {row["name"]: row for row in read_jsonl(phone / "outlines.jsonl")}


def full_size(image: Image.Image) -> bytes:
    """An outline's photo as the judge gets it: at the candidate's own size, so both photos are alike but the line."""
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, "JPEG", quality=OUTLINE_JPEG_QUALITY)
    return buffer.getvalue()


def plain(candidate: Path) -> bytes:
    with Image.open(candidate) as photo:
        return full_size(photo)


def outlined(candidate: Path, layer: Path) -> bytes:
    """The candidate with the phone's outline over it (OutlineEval's layer), at the candidate's size. The camera's line
    is white at half opacity, which a judge misses on a bright photo, so the same line is drawn in the app's Pink at
    full opacity (FR-3.10), over the camera's mint tint as it is. In the layer, the tint alone is mint at alpha 32; the
    line is white at alpha up to 128 outside the tint and blended with it inside, at alpha up to 144."""
    with Image.open(candidate) as photo, Image.open(layer) as drawn:
        base = photo.convert("RGBA")
        over = drawn.convert("RGBA")
    if over.size != base.size:
        over = over.resize(base.size, Image.Resampling.LANCZOS)
    red, _, _, alpha = over.split()
    outside = red.point(lambda v: 255 if v >= 254 else 0)  # pure white: the line where there is no tint under it
    line_out = alpha.point(lambda a: min(255, round(a * 255 / 128)))
    line_in = alpha.point(lambda a: 0 if a <= 34 else min(255, round((a - 32) * 255 / 112)))
    tint = ImageChops.darker(red.point(lambda v: 32 if v < 254 else 0), alpha.point(lambda a: 32 if a else 0))
    tinted = Image.new("RGBA", base.size, (*TINT, 0))
    tinted.putalpha(tint)
    pink = Image.new("RGBA", base.size, (*OUTLINE_PINK, 0))
    pink.putalpha(Image.composite(line_out, line_in, outside))
    return full_size(Image.alpha_composite(Image.alpha_composite(base, tinted), pink))


# ---------------------------------------------------------------------------------------------------------------------
# generate: the app's requests to a Pix server


def error_code(response: httpx2.Response) -> str:
    try:
        return response.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return f"HTTP {response.status_code}"


def situation_fields(case: Case) -> dict[str, str]:
    """The form fields that name the case's situation: `selfie`, as every app sends it for a selfie, and `situation`,
    left out for `default` as an app from before Iteration 4 leaves it out."""
    fields = {"selfie": "true"} if case.selfie else {}
    if case.situation != "default":
        fields["situation"] = case.situation
    return fields


async def suggestions(
    client: httpx2.AsyncClient, server: str, scene: bytes, case: Case, description: str | None, seconds: float
) -> tuple[list[str], dict]:
    data = {"description": description} if description is not None else {}
    data |= situation_fields(case)
    started = time.perf_counter()
    try:
        response = await client.post(
            f"{server}/api/v1/pose-suggestions",
            files={"image": ("scene.jpg", scene, "image/jpeg")},
            data=data,
            timeout=seconds,
        )
    except httpx2.TimeoutException:
        return [], {"status": None, "code": "TIMEOUT", "seconds": round(time.perf_counter() - started, 2)}
    except httpx2.HTTPError as exc:
        return [], {"status": None, "code": type(exc).__name__, "seconds": round(time.perf_counter() - started, 2)}
    record = {"status": response.status_code, "seconds": round(time.perf_counter() - started, 2)}
    if response.status_code != 200:
        return [], {**record, "code": error_code(response)}
    poses = [pose for pose in response.json().get("poses", []) if isinstance(pose, str) and pose.strip()]
    return poses, record


async def pose(
    client: httpx2.AsyncClient, server: str, scene: bytes, case: Case, text: str, seed: int, started: float
) -> tuple[bytes | None, dict]:
    data = {"description": text, "seed": str(seed)} | situation_fields(case)
    record: dict = {"pose": text, "seed": seed}
    try:
        response = await client.post(
            f"{server}/api/v1/poses",
            files={"image": ("scene.jpg", scene, "image/jpeg")},
            data=data,
            timeout=REQUEST_SECONDS,
        )
    except httpx2.TimeoutException:
        return None, {**record, "status": None, "code": "TIMEOUT", "at": round(time.perf_counter() - started, 2)}
    except httpx2.HTTPError as exc:
        return None, {
            **record,
            "status": None,
            "code": type(exc).__name__,
            "at": round(time.perf_counter() - started, 2),
        }
    record.update(status=response.status_code, at=round(time.perf_counter() - started, 2))
    if response.status_code != 200:
        return None, {**record, "code": error_code(response)}
    body = response.json()
    candidate = base64.b64decode(body["image"])
    record["server_ms"] = body.get("elapsedMs")
    return candidate, record


def check_candidate(candidate: bytes, scene_size: tuple[int, int]) -> dict:
    """The automatic checks: a JPEG the app can decode, in the ratio the server asks for."""
    try:
        with Image.open(io.BytesIO(candidate)) as image:
            image.load()
            size, image_format = image.size, image.format
    except OSError:
        return {"valid": False, "why": "not an image"}
    wanted, got = aspect_ratio(scene_size), size[0] / size[1]
    ratio_ok = abs(math.log(got / ASPECT_RATIOS[wanted])) < 0.03
    return {
        "valid": image_format == "JPEG" and ratio_ok,
        "format": image_format,
        "size": list(size),
        "ratio": wanted,
        "why": "" if image_format == "JPEG" and ratio_ok else f"{image_format} {size[0]}x{size[1]}, asked {wanted}",
    }


async def tip(
    client: httpx2.AsyncClient, server: str, scene: bytes, candidate: bytes, text: str, language: str
) -> dict:
    with Image.open(io.BytesIO(candidate)) as image:
        sent = jpeg(image, TIP_CANDIDATE_LONG_SIDE)
    started = time.perf_counter()
    try:
        response = await client.post(
            f"{server}/api/v1/pose-tips",
            files={"scene": ("scene.jpg", scene, "image/jpeg"), "candidate": ("candidate.jpg", sent, "image/jpeg")},
            data={"pose": text, "language": language},
            timeout=TIP_SECONDS,
        )
    except httpx2.HTTPError as exc:
        code = "TIMEOUT" if isinstance(exc, httpx2.TimeoutException) else type(exc).__name__
        return {"status": None, "code": code, "seconds": round(time.perf_counter() - started, 2)}
    record = {"status": response.status_code, "seconds": round(time.perf_counter() - started, 2), "language": language}
    if response.status_code != 200:
        return {**record, "code": error_code(response)}
    body = response.json()
    sentence = body.get("text", "")
    measured = bool(MEASURE.search(sentence) or DIGIT.search(sentence))
    fields = ("text", "framing", "hold", "height", "angle")
    return {**record, **{k: body.get(k) for k in fields}, "measure": measured}


def stable_int(*parts: object) -> int:
    return int.from_bytes(hashlib.sha256("/".join(map(str, parts)).encode()).digest()[:8], "big")


async def run_set(client: httpx2.AsyncClient, server: str, case: Case, mode: str, run: str, folder: Path) -> dict:
    scene = prepared_scene(case.scene)
    with Image.open(io.BytesIO(scene)) as image:
        scene_size = image.size
    # One seed for the set gives each pose a seed of its own, in the order of the poses, as the app does.
    seeds = random.Random(stable_int(run, case.id, mode))
    started = time.perf_counter()
    tasks: list[asyncio.Task] = []
    suggestion_record: dict
    if mode == "described":
        texts = [case.description]
        tasks.append(asyncio.create_task(pose(client, server, scene, case, texts[0], seeds.randrange(2**63), started)))
        variations, suggestion_record = await suggestions(
            client, server, scene, case, case.description, VARIATION_SECONDS
        )
        variations = variations[1:][: POSE_COUNT - 1]
        suggestion_record["usable"] = len(variations)
        texts += variations + [case.description] * (POSE_COUNT - 1 - len(variations))
    else:
        texts, suggestion_record = await suggestions(client, server, scene, case, None, REQUEST_SECONDS)
        texts = texts[:POSE_COUNT]
        suggestion_record["usable"] = len(texts)
    for text in texts[len(tasks) :]:
        tasks.append(asyncio.create_task(pose(client, server, scene, case, text, seeds.randrange(2**63), started)))
    results = await asyncio.gather(*tasks)

    candidates = []
    for index, (image, record) in enumerate(results, start=1):
        if image is not None:
            (folder / f"c{index}.jpg").write_bytes(image)
            record.update(check_candidate(image, scene_size))
        candidates.append({"index": index, **record, "ok": image is not None})
    ready = [c["at"] for c in candidates if c["ok"]]
    complete = len(ready) == POSE_COUNT and len(texts) == POSE_COUNT
    record = {
        "case": case.id,
        "mode": mode,
        "selfie": case.selfie,
        "situation": case.situation,
        "language": case.language,
        "description": case.description if mode == "described" else None,
        "poses": texts,
        "suggestions": suggestion_record,
        "candidates": candidates,
        "first_seconds": min(ready) if ready else None,
        "all_seconds": max(ready) if complete else None,
    }
    # The tip of one candidate, as the user would take one: which one is fixed by the run and the set.
    good = [c for c in candidates if c["ok"]]
    if good:
        chosen = good[stable_int(run, case.id, mode, "tip") % len(good)]
        candidate = (folder / f"c{chosen['index']}.jpg").read_bytes()
        record["tip"] = {
            "candidate": chosen["index"],
            **await tip(client, server, scene, candidate, chosen["pose"], case.language),
        }
    (folder / "scene.jpg").write_bytes(scene)
    return record


async def generate(args: argparse.Namespace) -> None:
    cases = load_cases(Path(args.cases))
    if args.instance:
        # One of Iteration 5's runs: its cases, and its situation unless it is `auto`, which runs each case its own.
        runs = load_instances()
        if args.instance not in runs:
            sys.exit(f"{INSTANCES}: no run {args.instance!r}; there are {', '.join(runs)}")
        args.only = runs[args.instance]
        args.situation = args.situation or (None if args.instance == "auto" else args.instance)
        args.run = args.run or args.instance
    elif not args.run:
        sys.exit("give --run, or --instance for one of Iteration 5's runs")
    if args.only:
        cases = [case for case in cases if case.id in set(args.only)]
    if args.limit:
        cases = cases[: args.limit]
    if args.situation:
        # A selfie keeps the selfie situation: the others turn a selfie into a photo someone else took.
        cases = [case if case.selfie else replace(case, situation=args.situation) for case in cases]
    out = run_dir(args.run)
    out.mkdir(parents=True, exist_ok=True)
    server = args.server.rstrip("/")
    async with httpx2.AsyncClient() as client:
        try:
            health = await client.get(f"{server}/health", timeout=5)
        except httpx2.HTTPError as exc:
            sys.exit(f"{server}/health: {exc!r}; start the server first (README, Evaluate the AI modules)")
        if health.status_code != 200:
            sys.exit(f"{server}/health answered {health.status_code}")
        meta_path = out / "run.json"
        meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
        meta.setdefault("started", datetime.now().isoformat(timespec="seconds"))
        meta.update(
            server=server,
            commit=git("rev-parse", "--short", "HEAD"),
            changed=git("status", "--porcelain", "--", "src", "eval"),
            cases=f"{Path(args.cases).name} {sha(Path(args.cases))}",
            prompts=sha(PROMPTS),
            sets_at_once=args.sets_at_once,
            situation=args.situation,
            instance=args.instance,
            # What the server was started with, when it reads the same .env and environment as this script.
            settings={k: v for k, v in os.environ.items() if k.startswith("PIX_") and "SECRET" not in k},
        )
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

        todo = [
            (case, mode)
            for case in cases
            for mode in args.modes
            if not (out / "sets" / f"{case.id}-{mode}" / "set.json").exists()
        ]
        print(f"{len(todo)} sets to make in {out}")
        limit = asyncio.Semaphore(args.sets_at_once)

        async def one(case: Case, mode: str) -> None:
            async with limit:
                folder = out / "sets" / f"{case.id}-{mode}"
                folder.mkdir(parents=True, exist_ok=True)
                record = await run_set(client, server, case, mode, args.run, folder)
                (folder / "set.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
                made = sum(c["ok"] for c in record["candidates"])
                codes = sorted({c.get("code", "") for c in record["candidates"] if not c["ok"]})
                tip_text = (record.get("tip") or {}).get("text") or (record.get("tip") or {}).get("code", "-")
                all_s = record["all_seconds"]
                print(
                    f"{case.id}-{mode:<9} {made}/4 {'' if all_s is None else f'{all_s:5.1f} s'}"
                    f"{' ' + ','.join(codes) if codes else ''}  tip: {tip_text}"
                )

        await asyncio.gather(*(one(case, mode) for case, mode in todo))


async def retip(args: argparse.Namespace) -> None:
    """Asks the server for each set's tip again, for the candidate it had one for: after a change to the tip's prompt
    or rules the tips are new, while the images, which cost the most, stay. The tip it replaces is kept in the set's
    `tips_before`, and its judgments move to judgments.retipped.jsonl, so a tip is never reported with the verdicts
    of the one before it."""
    out = run_dir(args.run)
    server = args.server.rstrip("/")
    paths = sorted((out / "sets").glob("*/set.json"))
    limit = asyncio.Semaphore(args.at_once)
    replaced: set[str] = set()

    async def one(client: httpx2.AsyncClient, path: Path) -> None:
        record = json.loads(path.read_text(encoding="utf-8"))
        old = record.get("tip")
        if not old or (args.failed and old.get("text")):
            return
        folder = path.parent
        chosen = record["candidates"][old["candidate"] - 1]
        candidate = (folder / f"c{old['candidate']}.jpg").read_bytes()
        scene = (folder / "scene.jpg").read_bytes()
        async with limit:
            new = await tip(client, server, scene, candidate, chosen["pose"], record["language"])
        record.setdefault("tips_before", []).append(old)
        record["tip"] = {"candidate": old["candidate"], **new}
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        replaced.add(f"tip-{record['case']}-{record['mode'][0]}")
        print(f"{folder.name:<14} tip: {new.get('text') or new.get('code', '-')}")

    async with httpx2.AsyncClient() as client:
        try:
            health = await client.get(f"{server}/health", timeout=5)
        except httpx2.HTTPError as exc:
            sys.exit(f"{server}/health: {exc!r}; start the server first (README, Evaluate the AI modules)")
        if health.status_code != 200:
            sys.exit(f"{server}/health answered {health.status_code}")
        await asyncio.gather(*(one(client, path) for path in paths))

    judged = out / "judgments.jsonl"
    rows = read_jsonl(judged)
    stale = [row for row in rows if row.get("id") in replaced]
    if stale:
        append_jsonl(out / "judgments.retipped.jsonl", stale)
        kept = [row for row in rows if row.get("id") not in replaced]
        judged.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in kept), encoding="utf-8")
    pending = set_aside_pending(out / "batches.json", replaced)
    meta_path = out / "run.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    meta.setdefault("retipped", []).append(
        {
            "at": datetime.now().isoformat(timespec="seconds"),
            "commit": git("rev-parse", "--short", "HEAD"),
            "changed": git("status", "--porcelain", "--", "src", "eval"),
            "prompts": sha(PROMPTS),
            "tips": len(replaced),
            "judgments_set_aside": len(stale),
            "pending_set_aside": pending,
        }
    )
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"{len(replaced)} tips asked again in {out}; {len(stale)} judgments of the tips before set aside, "
        f"and {pending} still on their way"
    )


def set_aside_pending(batches_path: Path, replaced: set[str]) -> int:
    """Marks the requests of `replaced` items in the batches not collected yet as stale, and says how many: a batch
    sent with `judge --no-wait` before a retip still holds the tip before, and its verdict, collected under the same
    id and rubric, would be reported for the new tip. A stale request's verdict goes to judgments.retipped.jsonl when
    its batch is collected, and the item is sent again."""
    if not batches_path.exists():
        return 0
    batches = json.loads(batches_path.read_text(encoding="utf-8"))
    count = 0
    for entry in batches:
        if entry.get("collected"):
            continue
        known = set(entry.get("stale", ()))
        stale = [cid for cid in entry["ids"] if split_custom_id(cid)[0] in replaced and cid not in known]
        if stale:
            entry["stale"] = [*entry.get("stale", ()), *stale]
            count += len(stale)
    if count:
        batches_path.write_text(json.dumps(batches, indent=2), encoding="utf-8")
    return count


# ---------------------------------------------------------------------------------------------------------------------
# judge: Claude against the rubrics


def image_block(data: bytes) -> dict:
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(data).decode()},
    }


def verdict_schema(rules: list[str], seen: str | None) -> dict:
    rule = {
        "type": "object",
        "properties": {"reason": {"type": "string"}, "verdict": {"type": "string", "enum": ["pass", "fail"]}},
        "required": ["reason", "verdict"],
        "additionalProperties": False,
    }
    properties = ({seen: {"type": "string"}} if seen else {}) | {name: rule for name in rules}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


@dataclass
class Item:
    id: str  # the judgment's key: <kind>-<case>-<d|s>-<candidate>, the Batch API's custom_id without the repetition
    kind: str  # pose, suggestions, tip, outline
    make: Callable[[], list[dict]]  # the request's content, read from the files only when it is sent
    rules: list[str]
    seen: str | None
    rubric: str = ""  # a pose's hash, from pose_hash; the others take their kind's from rubric_hashes


def rubric_of(item: Item, hashes: dict[str, str]) -> str:
    return item.rubric or hashes[item.kind]


def pose_request(
    rubrics: dict,
    scene: Path,
    candidate: Path,
    asked: str,
    described: bool,
    selfie: bool,
    rules: list[str],
    situation: str = "default",
) -> list[dict]:
    texts = pose_texts(rubrics, situation)
    text = (
        f"The request{' (the user typed it, possibly in Korean)' if described else ''}:"
        f' "{asked}"\nPhoto 1 is {"a selfie" if selfie else "not a selfie"}.\n\nJudge each rule:\n'
        + "\n".join(f"- {name}: {texts[name]}" for name in rules)
    )
    return [
        {"type": "text", "text": texts["intro"] + "\n\nPhoto 1:"},
        image_block(scene.read_bytes()),
        {"type": "text", "text": "Photo 2:"},
        image_block(candidate.read_bytes()),
        {"type": "text", "text": text},
    ]


def outline_request(rubrics: dict, candidate: Path, layer: Path) -> list[dict]:
    text = "Judge each rule:\n" + "\n".join(f"- {name}: {rubrics['outline'][name]}" for name in OUTLINE_RULES)
    return [
        {"type": "text", "text": rubrics["outline"]["intro"] + "\n\nPhoto 1:"},
        image_block(plain(candidate)),
        {"type": "text", "text": "Photo 2:"},
        image_block(outlined(candidate, layer)),
        {"type": "text", "text": text},
    ]


def tip_request(rubrics: dict, scene: Path, candidate: Path, pose_text: str, said: str, language: str) -> list[dict]:
    with Image.open(candidate) as image:
        sent = jpeg(image, TIP_CANDIDATE_LONG_SIDE)
    text = (
        f'The pose: "{pose_text}"\nThe tip ({"Korean" if language == "ko" else "English"}):\n'
        f"{said}\n\nJudge each rule:\n" + "\n".join(f"- {name}: {rubrics['tip'][name]}" for name in TIP_RULES)
    )
    return [
        {"type": "text", "text": rubrics["tip"]["intro"] + "\n\nPhoto 1:"},
        image_block(scene.read_bytes()),
        {"type": "text", "text": "Photo 2:"},
        image_block(sent),
        {"type": "text", "text": text},
    ]


def items_of(out: Path, rubrics: dict, phone: Path | None = None) -> list[Item]:
    """Every item of the run that can be judged: each candidate, each set's four poses and its tip, and each outline
    the phone made (OutlineEval's results in `phone`), which fails unjudged when the phone found no person."""
    instances = load_instances()
    outlines = outline_results(phone) if phone else {}
    items = []
    for set_json in sorted((out / "sets").glob("*/set.json")):
        record = json.loads(set_json.read_text(encoding="utf-8"))
        folder = set_json.parent
        key = f"{record['case']}-{record['mode'][0]}"
        scene = folder / "scene.jpg"
        for candidate in record["candidates"]:
            index = candidate["index"]
            path = folder / f"c{index}.jpg"
            if not candidate["ok"] or not path.exists():
                continue
            described = record["mode"] == "described"
            asked = record["description"] if described else candidate["pose"]
            rules = pose_rules(record, instances)
            situation = record.get("situation", "default")
            make = partial(pose_request, rubrics, scene, path, asked, described, record["selfie"], rules, situation)
            rubric = pose_hash(rubrics, situation, rules)
            items.append(Item(f"pose-{key}-{index}", "pose", make, rules, "pose_seen", rubric))
            name = phone_name(out, folder.name, index)
            layer = phone / "layers" / f"{name}.png" if phone else None
            if (outlines.get(name) or {}).get("outcome") == "made" and layer and layer.exists():
                make = partial(outline_request, rubrics, path, layer)
                items.append(Item(f"outline-{key}-{index}", "outline", make, list(OUTLINE_RULES), "outline_seen"))
        # The four poses of the set: suggested ones, or the description and its three variations (the description
        # again for each the server did not give, which then counts as a pose that is not different).
        if len(record["poses"]) == POSE_COUNT:
            numbered = "\n".join(f"{i}. {p}" for i, p in enumerate(record["poses"], start=1))
            text = f"{rubrics['suggestions']['intro']}\n\n{numbered}\n\nJudge:\n- all_different: {rubrics['suggestions']['all_different']}"
            content = [{"type": "text", "text": text}]
            items.append(
                Item(f"suggestions-{key}", "suggestions", lambda content=content: content, ["all_different"], None)
            )
        tip_record = record.get("tip") or {}
        if tip_record.get("text"):
            path = folder / f"c{tip_record['candidate']}.jpg"
            pose_text = record["candidates"][tip_record["candidate"] - 1]["pose"]
            make = partial(tip_request, rubrics, scene, path, pose_text, tip_record["text"], tip_record["language"])
            items.append(Item(f"tip-{key}", "tip", make, list(TIP_RULES), "photos_seen"))
    return items


def request_params(item: Item, rubrics: dict) -> dict:
    system = rubrics["outline"]["system"] if item.kind == "outline" else rubrics["system"]
    return {
        "model": JUDGE_MODEL,
        "max_tokens": JUDGE_MAX_TOKENS,
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": item.make()}],
        "output_config": {
            "effort": JUDGE_EFFORT,
            "format": {"type": "json_schema", "schema": verdict_schema(item.rules, item.seen)},
        },
    }


def cost(usage: dict, route: str) -> float:
    """US dollars: what OpenRouter charged when it says, or else the tokens at Anthropic's prices, halved in a batch."""
    if route == "openrouter" and isinstance(usage.get("cost"), (int, float)):
        return float(usage["cost"])
    dollars = (
        usage.get("input_tokens", 0) * PRICES["input"]
        + usage.get("output_tokens", 0) * PRICES["output"]
        + (usage.get("cache_read_input_tokens") or 0) * PRICES["cache_read"]
        + (usage.get("cache_creation_input_tokens") or 0) * PRICES["cache_write"]
    ) / 1e6
    return dollars / 2 if route == "batch" else dollars


def judgment_row(item: Item, rep: int, message: dict, route: str, rubric: str) -> dict:
    """The verdict's row: `route` is batch or direct (Anthropic's API) or openrouter; `rubric` the kind's hash."""
    usage = {
        k: v for k, v in (message.get("usage") or {}).items() if isinstance(v, int | float) and not isinstance(v, bool)
    }
    row = {
        "id": item.id,
        "rep": rep,
        "kind": item.kind,
        "model": message.get("model"),
        "rubric": rubric,
        "route": route,
        "batch": route == "batch",
        "stop_reason": message.get("stop_reason"),
        "usage": usage,
        "cost": round(cost(usage, route), 5),
        "at": datetime.now().isoformat(timespec="seconds"),
    }
    if message.get("provider"):
        row["provider"] = message["provider"]
    text = next((block.get("text", "") for block in message.get("content") or [] if block.get("type") == "text"), "")
    try:
        answer = json.loads(text)
        verdicts = {rule: answer[rule]["verdict"] for rule in item.rules}
    except (ValueError, KeyError, TypeError):
        return {**row, "error": f"unusable answer ({message.get('stop_reason')})"}
    return {**row, "answer": answer, "verdicts": verdicts}


def custom_id(item_id: str, rep: int) -> str:
    return f"{item_id}-r{rep}"


def split_custom_id(value: str) -> tuple[str, int]:
    item_id, _, rep = value.rpartition("-r")
    return item_id, int(rep)


class RouteError(Exception):
    """An answer from OpenRouter that is not a judgment: an error, or a provider other than Anthropic."""


async def openrouter_message(client: httpx2.AsyncClient, key: str, params: dict) -> dict:
    """One judgment through OpenRouter's Messages API: Anthropic's parameters as they are, for the same model at
    Anthropic alone. A rate limit or an overload is tried again, as the SDK does."""
    body = {**params, "model": OPENROUTER_MODEL, "provider": OPENROUTER_PROVIDER}
    for attempt in range(5):
        response = await client.post(OPENROUTER_MESSAGES, json=body, headers={"Authorization": f"Bearer {key}"})
        if response.status_code not in (408, 429, 500, 502, 503, 504, 529) or attempt == 4:
            break
        await asyncio.sleep(2 * 2**attempt)
    if response.status_code != 200:
        raise RouteError(f"HTTP {response.status_code}: {response.text[:300]}")
    message = response.json()
    provider = str(message.get("provider") or "")
    if provider and provider.lower() != "anthropic":
        raise RouteError(f"answered by {provider}, not Anthropic")
    return message


async def judge_now(
    todo: list[tuple[Item, int]], rubrics: dict, hashes: dict[str, str], path: Path, route: str
) -> None:
    """One request at a time per slot, at full price: to Anthropic directly, or through OpenRouter."""
    import anthropic

    limit = asyncio.Semaphore(JUDGE_CONCURRENCY)
    spent = 0.0
    sdk = anthropic.AsyncAnthropic(max_retries=4) if route == "anthropic" else None
    client = httpx2.AsyncClient(timeout=600) if route == "openrouter" else None
    key = os.environ.get("OPENROUTER_API_KEY", "")

    async def one(item: Item, rep: int) -> None:
        nonlocal spent
        async with limit:
            try:
                if sdk:
                    message = (await sdk.messages.create(**request_params(item, rubrics))).model_dump()
                else:
                    message = await openrouter_message(client, key, request_params(item, rubrics))
            except (anthropic.APIError, httpx2.HTTPError, RouteError) as exc:
                print(f"{custom_id(item.id, rep)}  failed: {type(exc).__name__}: {str(exc)[:160]}")
                return
        row = judgment_row(item, rep, message, "direct" if sdk else "openrouter", rubric_of(item, hashes))
        append_jsonl(path, [row])
        spent += row["cost"]
        print(f"{custom_id(item.id, rep):<28} {row.get('verdicts') or row.get('error')}  ${row['cost']:.3f}")

    try:
        await asyncio.gather(*(one(item, rep) for item, rep in todo))
    finally:
        if client:
            await client.aclose()
    print(f"spent about ${spent:.2f}")


def judge_batch(
    todo: list[tuple[Item, int]], items: list[Item], rubrics: dict, hashes: dict[str, str], out: Path, wait: bool
) -> None:
    import anthropic

    client = anthropic.Anthropic(max_retries=4)
    path, batches_path = out / "judgments.jsonl", out / "batches.json"
    batches = json.loads(batches_path.read_text(encoding="utf-8")) if batches_path.exists() else []
    # A request set aside by `retip` is of the tip before, so it does not stand for its item, which is sent again.
    pending = {cid for b in batches if not b.get("collected") for cid in b["ids"] if cid not in b.get("stale", ())}
    # Every item of the run, so a batch sent by an earlier call with other options is still collected.
    by_item = {item.id: item for item in items}
    fresh = [custom_id(item.id, rep) for item, rep in todo if custom_id(item.id, rep) not in pending]
    for start in range(0, len(fresh), BATCH_SIZE):
        chunk = fresh[start : start + BATCH_SIZE]
        batch = client.messages.batches.create(
            requests=[
                {"custom_id": cid, "params": request_params(by_item[split_custom_id(cid)[0]], rubrics)} for cid in chunk
            ]
        )
        rubric = {cid: rubric_of(by_item[split_custom_id(cid)[0]], hashes) for cid in chunk}
        batches.append(
            {"id": batch.id, "ids": chunk, "rubric": rubric, "created": datetime.now().isoformat(timespec="seconds")}
        )
        batches_path.write_text(json.dumps(batches, indent=2), encoding="utf-8")
        print(f"batch {batch.id}: {len(chunk)} requests")
    while True:
        open_batches = [b for b in batches if not b.get("collected")]
        if not open_batches:
            break
        for entry in open_batches:
            batch = client.messages.batches.retrieve(entry["id"])
            if batch.processing_status != "ended":
                continue
            rows, stale = [], []
            for result in client.messages.batches.results(entry["id"]):
                item_id, rep = split_custom_id(result.custom_id)
                item = by_item.get(item_id)
                if result.result.type == "succeeded" and item is not None:
                    # A batch has each request's hash; one from before, its kind's, or the file's for all of them.
                    then = entry.get("rubric")
                    rubric = then.get(result.custom_id) if isinstance(then, dict) else None
                    rubric = (
                        rubric or entry.get("rubrics", {}).get(item.kind) or (then if isinstance(then, str) else None)
                    )
                    row = judgment_row(item, rep, result.result.message.model_dump(), "batch", rubric)
                    (stale if result.custom_id in entry.get("stale", ()) else rows).append(row)
                else:
                    print(f"{result.custom_id}: {result.result.type}; it is sent again next time")
            append_jsonl(path, rows)
            if stale:
                append_jsonl(out / "judgments.retipped.jsonl", stale)
                print(f"batch {entry['id']}: {len(stale)} verdicts of tips asked again since, set aside")
            entry["collected"] = True
            batches_path.write_text(json.dumps(batches, indent=2), encoding="utf-8")
            print(f"batch {entry['id']}: {len(rows)} verdicts, about ${sum(r['cost'] for r in rows):.2f}")
        if not wait or all(b.get("collected") for b in batches):
            break
        counts = ", ".join(
            f"{b['id'][-8:]}: {client.messages.batches.retrieve(b['id']).request_counts.processing} left"
            for b in batches
            if not b.get("collected")
        )
        print(f"waiting ({counts})")
        time.sleep(30)


SAMPLE_FILES = {"pose": "sample.json", "outline": "outline-sample.json"}


def judge(args: argparse.Namespace) -> None:
    needed = "OPENROUTER_API_KEY" if args.route == "openrouter" else "ANTHROPIC_API_KEY"
    if not os.environ.get(needed):
        sys.exit(f"{needed} is not set; run through `uv run --env-file .env` with it in server/.env")
    out = run_dir(args.run)
    rubrics = load_rubrics()
    hashes = rubric_hashes(rubrics)
    every = items_of(out, rubrics, Path(args.phone))
    # The tips are checked by us (`agree --kind tip`), and the suggestions are not measured from Iteration 5, so Claude
    # reads them only when asked to.
    kinds = args.kinds or ("pose",)
    items = [item for item in every if item.kind in kinds]
    reps = [0]
    if args.repeat > 1 or args.sample:
        wanted = set()
        for kind, name in SAMPLE_FILES.items():
            if kind in kinds and (out / name).exists():
                wanted |= {entry["id"] for entry in json.loads((out / name).read_text(encoding="utf-8"))["items"]}
        items = [item for item in items if item.id in wanted]
        reps = list(range(args.repeat))
    path = out / "judgments.jsonl"
    current = {item.id: rubric_of(item, hashes) for item in every}
    done = {
        (row["id"], row["rep"])
        for row in read_jsonl(path)
        if "verdicts" in row and row.get("rubric") == current.get(row["id"])
    }
    todo = [(item, rep) for item in items for rep in reps if (item.id, rep) not in done]
    if args.limit:
        todo = todo[: args.limit]
    used = ", ".join(f"{kind} {len({rubric_of(i, hashes) for i in items if i.kind == kind})}" for kind in kinds)
    print(f"{len(todo)} judgments to make, of rubrics by kind {used} ({len(done)} already made), by {args.route}")
    if not todo:
        return
    if args.now or args.route == "openrouter":
        asyncio.run(judge_now(todo, rubrics, hashes, path, args.route))
    else:
        judge_batch(todo, every, rubrics, hashes, out, wait=not args.no_wait)


# ---------------------------------------------------------------------------------------------------------------------
# report: the metrics of 3.1


def wilson(hits: int, total: int) -> tuple[float, float]:
    if total == 0:
        return (math.nan, math.nan)
    z, p = 1.96, hits / total
    centre = (p + z * z / (2 * total)) / (1 + z * z / total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)
    return (max(0.0, centre - half), min(1.0, centre + half))


def share(hits: int, total: int) -> str:
    if total == 0:
        return "—"
    low, high = wilson(hits, total)
    return f"{100 * hits / total:5.1f} % ({hits}/{total}; 95 % {100 * low:.0f}–{100 * high:.0f} %)"


def latest_verdicts(
    out: Path, rep: int = 0, rubric: str | None = None, keys: dict[str, str] | None = None
) -> dict[str, dict]:
    """Each item's latest verdicts at `rep`, judged with its current rubric or the one whose hash is `rubric`: its
    kind's, or a pose's own, by `keys` (id to hash; by default each candidate's of the run's sets)."""
    rubrics = load_rubrics()
    current = rubric_hashes(rubrics)
    if keys is None:
        instances = load_instances()
        keys = {}
        for s in load_sets(out):
            own = pose_hash(rubrics, s.get("situation", "default"), pose_rules(s, instances))
            keys |= {f"pose-{s['case']}-{s['mode'][0]}-{c['index']}": own for c in s["candidates"]}
    verdicts = {}
    for row in read_jsonl(out / "judgments.jsonl"):
        wanted = rubric or keys.get(row.get("id")) or current.get(row.get("kind"))
        if row.get("rep") == rep and row.get("rubric") == wanted and "verdicts" in row:
            verdicts[row["id"]] = row
    return verdicts


def load_sets(out: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "sets").glob("*/set.json"))]


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))]


def tip_checks(out: Path, name: str = "tip-check.json") -> dict[str, dict]:
    """Our check of the run's tips, by tip id: the sentences that were checked and whether most of us found every
    one of them right (`agree --kind tip`). Empty before that. `tip-check-rest.json` holds, in the same shape, the
    reading of the tips outside our sample."""
    path = out / name
    if not path.exists():
        return {}
    return {entry["id"]: entry for entry in json.loads(path.read_text(encoding="utf-8"))["tips"]}


def tip_verdict(tip_record: dict, check: dict | None) -> str | None:
    """Our verdict on this tip, pass or fail, or None when we have not checked it: a check of other sentences is of
    the tip before a retip, and one we did not answer whole has no verdict."""
    if not check or check["lines"] != (tip_record.get("text") or "").split("\n"):
        return None
    return check.get("verdict")


def broke(verdicts: dict) -> bool:
    return any(verdicts.get(rule) == "fail" for rule in KEEP_RULES)


def outline_verdict(key: str, phone: dict[str, dict], verdicts: dict[str, dict]) -> str | None:
    """A candidate's outline: pass when it keeps all three rules, fail when it breaks one or the phone made none, and
    None when the phone has not run on it or the judge has not judged it."""
    result = phone.get(key)
    if result is None:
        return None
    if result["outcome"] != "made":
        return "fail"
    row = verdicts.get(f"outline-{key}")
    if row is None:
        return None
    return "pass" if all(row["verdicts"].get(rule) == "pass" for rule in OUTLINE_RULES) else "fail"


def outline_lines(made: list[tuple[dict, dict]], verdicts: dict[str, dict], phone: dict[str, dict]) -> list:
    keys = [f"{s['case']}-{s['mode'][0]}-{c['index']}" for s, c in made]
    results = [phone[key] for key in keys if key in phone]
    if not results:
        return []
    lines: list[tuple[str, str]] = [("Outline", "")]
    outcomes = collections.Counter(r["outcome"] for r in results)
    lines.append(("  candidates the phone ran on", f"{len(results)} of {len(keys)}"))
    lines.append(("  guides made", share(outcomes["made"], len(results))))
    for outcome in ("no_person", "failed"):
        if outcomes[outcome]:
            lines.append((f"    {outcome.replace('_', ' ')}", str(outcomes[outcome])))
    judged = [verdicts[f"outline-{key}"]["verdicts"] for key in keys if f"outline-{key}" in verdicts]
    lines.append(("  judged", f"{len(judged)} of {outcomes['made']}"))
    decided = [v for key in keys if (v := outline_verdict(key, phone, verdicts))]
    lines.append(("  pass all three rules (no guide fails)", share(decided.count("pass"), len(decided))))
    for rule in OUTLINE_RULES:
        lines.append((f"    {RULE_NAMES[rule]} broken", share(sum(v[rule] == "fail" for v in judged), len(judged))))
    times = [r["ms"] for r in results if r["outcome"] == "made" and r.get("ms") is not None]
    if times:
        lines.append(
            (
                "  the guide's time on the phone, ms",
                f"median {statistics.median(times):.0f} · p90 {percentile(times, 0.9):.0f} · max {max(times):.0f}",
            )
        )
    return lines


def metrics(
    sets: list[dict],
    verdicts: dict[str, dict],
    checks: dict[str, dict],
    rest: dict[str, dict],
    phone: dict[str, dict] | None = None,
) -> list[tuple[str, str]]:
    lines: list[tuple[str, str]] = []
    candidates = [(s, c) for s in sets for c in s["candidates"]]
    made = [(s, c) for s, c in candidates if c["ok"]]
    judged = [
        (s, c, verdicts[f"pose-{s['case']}-{s['mode'][0]}-{c['index']}"]["verdicts"])
        for s, c in made
        if f"pose-{s['case']}-{s['mode'][0]}-{c['index']}" in verdicts
    ]

    lines.append(("Pose generation", ""))
    lines.append(("  candidates made", share(len(made), len(candidates))))
    failures: dict[str, int] = {}
    for _, c in candidates:
        if not c["ok"]:
            failures[c.get("code", "?")] = failures.get(c.get("code", "?"), 0) + 1
    if failures:
        lines.append(("  failed requests", ", ".join(f"{code} {n}" for code, n in sorted(failures.items()))))
    lines.append(("  valid JPEG in the scene's ratio", share(sum(bool(c.get("valid")) for _, c in made), len(made))))
    lines.append(("  judged", f"{len(judged)} of {len(made)}"))
    for group, keep in (
        ("all", lambda s: True),
        ("described", lambda s: s["mode"] == "described"),
        ("suggested", lambda s: s["mode"] == "suggested"),
        ("selfies", lambda s: s["selfie"]),
    ):
        rows = [v for s, _, v in judged if keep(s)]
        if rows or group == "all":
            lines.append((f"  break any rule · {group}", share(sum(broke(v) for v in rows), len(rows))))
    for rule in KEEP_RULES:
        rows = [v for _, _, v in judged if rule in v]
        if rows:
            lines.append((f"    {RULE_NAMES[rule]}", share(sum(v[rule] == "fail" for v in rows), len(rows))))
    for group, mode in (("the user's description", "described"), ("the suggested pose", "suggested")):
        rows = [v for s, _, v in judged if s["mode"] == mode]
        lines.append((f"  follow {group}", share(sum(v["follows_request"] == "pass" for v in rows), len(rows))))
    # Rule 7: a situation's candidates on its own rule, and Auto's on each situation's, for the comparison (3.1).
    fits = [v[FITS[s["situation"]]] for s, _, v in judged if FITS.get(s.get("situation")) in v]
    if fits:
        lines.append(("  fit the situation (rule 7)", share(fits.count("pass"), len(fits))))
    # Only on the scenes the situation's run has now: a verdict keeps a rule 7 judged for a scene since taken out.
    instances = load_instances()
    for name, rule in FITS.items():
        rows = [
            v[rule]
            for s, _, v in judged
            if s.get("situation", "default") == "default"
            and rule in v
            and s["case"].split(".", 1)[-1] in instances.get(name, ())
        ]
        if rows:
            lines.append((f"    Auto's that fit {INSTANCE_NAMES[name]}", share(rows.count("pass"), len(rows))))
    complete = [s["all_seconds"] for s in sets if s["all_seconds"] is not None]
    firsts = [s["first_seconds"] for s in sets if s["first_seconds"] is not None]
    if complete:
        lines.append(
            (
                "  all four ready, s",
                f"median {statistics.median(complete):.1f} · p90 {percentile(complete, 0.9):.1f} · max {max(complete):.1f} ({len(complete)} complete sets of {len(sets)})",
            )
        )
        lines.append(("  all four within 30 s (NFR-4)", share(sum(t <= 30 for t in complete), len(sets))))
    if firsts:
        lines.append(("  first within 20 s (NFR-4)", share(sum(t <= 20 for t in firsts), len(sets))))

    lines.extend(outline_lines(made, verdicts, phone or {}))

    # Not measured from Iteration 5 (3.1): shown only for a run whose suggestions were judged.
    if any(key.startswith("suggestions-") for key in verdicts):
        lines.append(("Pose suggestions", ""))
        for group, mode in (
            ("suggested sets, all four different", "suggested"),
            ("described sets with variations, all four different", "described"),
        ):
            rows = [
                verdicts[f"suggestions-{s['case']}-{mode[0]}"]["verdicts"]
                for s in sets
                if s["mode"] == mode and f"suggestions-{s['case']}-{mode[0]}" in verdicts
            ]
            lines.append((f"  {group}", share(sum(v["all_different"] == "pass" for v in rows), len(rows))))
        defaults = [s for s in sets if s["mode"] == "suggested" and s["suggestions"].get("status") != 200]
        lines.append(
            ("  suggestion requests that failed", share(len(defaults), sum(s["mode"] == "suggested" for s in sets)))
        )

    lines.append(("Pose tips", ""))
    tips = [s["tip"] for s in sets if s.get("tip")]
    answered = [t for t in tips if t.get("text")]
    lines.append(("  tips answered", share(len(answered), len(tips))))
    # Ours, not the judge's (3.1): the tips most of us found right in every sentence; not checked from Iteration 5.
    if checks or rest:
        ours = [
            verdict
            for s in sets
            if s.get("tip") and (verdict := tip_verdict(s["tip"], checks.get(f"tip-{s['case']}-{s['mode'][0]}")))
        ]
        lines.append(("  checked by us", f"{len(ours)} of {len(answered)}"))
        lines.append(
            (
                "  match their pose, by most of us",
                share(ours.count("pass"), len(ours)) if ours else "not checked yet (sample and agree with --kind tip)",
            )
        )
        # The tips outside our sample, when they were read through Claude Code: beside ours, never among them.
        others = [
            verdict
            for s in sets
            if s.get("tip") and (verdict := tip_verdict(s["tip"], rest.get(f"tip-{s['case']}-{s['mode'][0]}")))
        ]
        if others:
            lines.append(("  the rest, read through Claude Code", share(others.count("pass"), len(others))))
    lines.append(
        ("  with numbers or units (should be 0)", share(sum(bool(t.get("measure")) for t in answered), len(answered)))
    )
    return lines


def pooled(runs: list[Path], phone: Path | None) -> tuple[list[dict], dict, dict, dict, dict]:
    """Every run's sets, verdicts, tip checks, and outlines together, each case named after its run (`auto.s01`) so
    the keys stay apart."""
    results = outline_results(phone) if phone else {}
    sets, verdicts, checks, rest, outlines = [], {}, {}, {}, {}
    for out in runs:
        for s in load_sets(out):
            case = f"{out.name}.{s['case']}"
            sets.append({**s, "case": case})
            for c in s["candidates"]:
                result = results.get(phone_name(out, f"{s['case']}-{s['mode']}", c["index"]))
                if result:
                    outlines[f"{case}-{s['mode'][0]}-{c['index']}"] = result
        for key, row in latest_verdicts(out).items():
            kind, case, tail = key.split("-", 2)
            verdicts[f"{kind}-{out.name}.{case}-{tail}"] = row
        for mine, name in ((checks, "tip-check.json"), (rest, "tip-check-rest.json")):
            for key, check in tip_checks(out, name).items():
                kind, case, tail = key.split("-", 2)
                mine[f"{kind}-{out.name}.{case}-{tail}"] = check
    return sets, verdicts, checks, rest, outlines


def pooled_metrics(runs: list[Path], phone: Path | None = None) -> list[tuple[str, str]]:
    return metrics(*pooled(runs, phone))


def against_auto(sets: list[dict], verdicts: dict[str, dict]) -> list[tuple[str, str]]:
    """Each situation against Auto on the same scenes (3.1): how often their candidates break a rule, and how often
    they fit the situation, the threshold being at most 5 points more broken rules for the situation."""

    def candidates_of(group: list[dict]) -> list[dict]:
        return [
            verdicts[key]["verdicts"]
            for s in group
            for c in s["candidates"]
            if c["ok"] and (key := f"pose-{s['case']}-{s['mode'][0]}-{c['index']}") in verdicts
        ]

    base = lambda s: s["case"].split(".", 1)[-1]  # noqa: E731
    auto = [s for s in sets if instance_of(s) == "Auto"]
    lines: list[tuple[str, str]] = []
    for name, rule in FITS.items():
        own = [s for s in sets if s.get("situation") == name]
        if not own or not auto:
            continue
        scenes = {base(s) for s in own}
        theirs, ours = candidates_of(own), candidates_of([s for s in auto if base(s) in scenes])
        if not theirs or not ours:
            continue
        a, b = sum(map(broke, theirs)) / len(theirs), sum(map(broke, ours)) / len(ours)
        lines.append((INSTANCE_NAMES[name], f"{len(scenes)} scenes"))
        lines.append(
            ("  break any rule", f"{100 * a:.1f} % against Auto's {100 * b:.1f} %: {100 * (a - b):+.1f} points")
        )
        fit = [v[rule] for v in theirs if rule in v]
        auto_fit = [v[rule] for v in ours if rule in v]
        lines.append(
            (
                "  fit the situation",
                f"{share(fit.count('pass'), len(fit))} · Auto's {share(auto_fit.count('pass'), len(auto_fit))}",
            )
        )
    return lines


def outline_by_shot(sets: list[dict], verdicts: dict[str, dict], phone: dict[str, dict]) -> list[tuple[str, str]]:
    shots = {c["id"]: c["shot"] for c in json.loads(CASES.read_text(encoding="utf-8"))}
    by_shot: dict[str, list[str]] = {}
    for s in sets:
        for c in s["candidates"]:
            key = f"{s['case']}-{s['mode'][0]}-{c['index']}"
            if c["ok"] and (verdict := outline_verdict(key, phone, verdicts)):
                by_shot.setdefault(shots.get(s["case"].split(".", 1)[-1], "?"), []).append(verdict)
    return [(f"  {shot}", share(v.count("pass"), len(v))) for shot, v in sorted(by_shot.items())]


def report(args: argparse.Namespace) -> None:
    runs = [run_dir(name) for name in args.runs]
    phone = Path(args.phone)
    sections = []
    if args.instances:
        # Iteration 5: each instance on its own, whichever run holds it, then all together (3.1).
        sets, verdicts, checks, rest, outlines = pooled(runs, phone)
        for name in INSTANCE_NAMES.values():
            group = [s for s in sets if instance_of(s) == name]
            if group:
                sections.append((name, metrics(group, verdicts, checks, rest, outlines)))
        sections.append(("all instances", metrics(sets, verdicts, checks, rest, outlines)))
        sections.append(("situations against Auto on the same scenes", against_auto(sets, verdicts)))
        if outlines:
            sections.append(("outlines that pass, by the scene's shot", outline_by_shot(sets, verdicts, outlines)))
    else:
        for out in runs:
            sections.append((out.name, metrics(*pooled([out], phone))))
        if len(runs) > 1:
            sections.append(("all runs", pooled_metrics(runs, phone)))
    text = []
    for name, lines in sections:
        text.append(f"== {name}")
        text.extend(f"{label:<52} {value}" for label, value in lines)
        text.append("")
    summary = "\n".join(text)
    print(summary)
    target = runs[0] if len(runs) == 1 else OUT / f"report-{'-'.join(r.name for r in runs)}"
    target.mkdir(parents=True, exist_ok=True)
    (target / "summary.txt").write_text(summary, encoding="utf-8")
    meta = [json.loads((r / "run.json").read_text(encoding="utf-8")) for r in runs if (r / "run.json").exists()]
    (target / "summary.json").write_text(
        json.dumps({"runs": [r.name for r in runs], "meta": meta, "sections": sections}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    write_report_html(target, runs)
    print(f"report: {target / 'report.html'}")


def thumbnail(source: Path | bytes, long_side: int = 360) -> str:
    with Image.open(source if isinstance(source, Path) else io.BytesIO(source)) as image:
        return "data:image/jpeg;base64," + base64.b64encode(jpeg(image, long_side)).decode()


def write_report_html(target: Path, runs: list[Path]) -> None:
    """Every candidate with its verdicts, the failures first, to read what the judge saw; each tip with ours."""
    rows = []
    for out in runs:
        verdicts = latest_verdicts(out)
        checks = tip_checks(out) | tip_checks(out, "tip-check-rest.json")
        for s in load_sets(out):
            folder = out / "sets" / f"{s['case']}-{s['mode']}"
            key = f"{s['case']}-{s['mode'][0]}"
            cells = []
            for c in s["candidates"]:
                row = verdicts.get(f"pose-{key}-{c['index']}")
                asked = html.escape(c["pose"])
                if not c["ok"]:
                    code = html.escape(c.get("code", "?"))
                    cells.append(f"<div class=c><div class=fail>{code}</div><p>{asked}</p></div>")
                    continue
                notes = ""
                if row:
                    for rule, verdict in row["verdicts"].items():
                        reason = html.escape(row["answer"][rule]["reason"])
                        notes += f"<li class={verdict}><b>{RULE_NAMES[rule]}</b>: {reason}</li>"
                outline = verdicts.get(f"outline-{key}-{c['index']}")
                if outline:
                    for rule, verdict in outline["verdicts"].items():
                        reason = html.escape(outline["answer"][rule]["reason"])
                        notes += f"<li class={verdict}><b>Outline · {RULE_NAMES[rule]}</b>: {reason}</li>"
                bad = bool(row) and any(v == "fail" for r, v in row["verdicts"].items() if r in KEEP_RULES)
                image = thumbnail(folder / f"c{c['index']}.jpg")
                frame = "c bad" if bad else "c"
                at = c["at"]
                cells.append(
                    f"<div class='{frame}'><img src='{image}'><p>{asked} · {at:.1f} s</p><ul>{notes}</ul></div>"
                )
            extra = ""
            sug = verdicts.get(f"suggestions-{key}")
            if sug:
                extra += f"<p class={sug['verdicts']['all_different']}>All four different: {html.escape(sug['answer']['all_different']['reason'])}</p>"
            tip_record = s.get("tip") or {}
            if tip_record:
                said = tip_record.get("text") or tip_record.get("code", "")
                cls = tip_verdict(tip_record, checks.get(f"tip-{key}")) or ""
                extra += f"<p class={cls}>Tip for {tip_record.get('candidate')}: {html.escape(said)}</p>"
            bad_set = any("c bad" in cell for cell in cells)
            title = [out.name, INSTANCE_NAMES[s.get("situation", "default")], s["case"], s["mode"]]
            if s["selfie"]:
                title.append("selfie")
            if s["description"]:
                title.append(html.escape(s["description"]))
            if s["all_seconds"] is not None:
                title.append(f"all four {s['all_seconds']:.1f} s")
            scene = thumbnail(folder / "scene.jpg")
            section = (
                f"<section><h2>{' · '.join(title)}</h2><div class=row><div class=c><img src='{scene}'><p>scene</p></div>"
                f"{''.join(cells)}</div>{extra}</section>"
            )
            rows.append((not bad_set, f"{out.name}/{key}", section))
    rows.sort()
    page = (
        "<!doctype html><meta charset=utf-8><title>Pix AI module tests</title><style>"
        "body{font:14px/1.4 -apple-system,system-ui,sans-serif;margin:24px;background:#fff;color:#16171a}"
        "h2{font-size:15px;margin:28px 0 8px}.row{display:flex;gap:10px;align-items:flex-start}"
        ".c{width:200px}.c img{width:200px;border-radius:6px;border:3px solid transparent}.c.bad img{border-color:#e5383b}"
        ".c p{margin:4px 0;font-size:12px;color:#5f626a}ul{padding-left:14px;margin:4px 0;font-size:11px}"
        "li.fail,p.fail{color:#c2463f}li.pass{color:#3a7d44}.fail{font-weight:700}</style>"
        f"<h1>Pix AI module tests · {', '.join(r.name for r in runs)}</h1><p>Sets with a broken rule first; a red frame marks a candidate that breaks one.</p>"
        + "".join(section for _, _, section in rows)
    )
    (target / "report.html").write_text(page, encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# sample, agree, and the consistency check: how far to trust the judge


def sample_stamp(answered: list[dict]) -> str:
    """A short hash of what a label page asks: its items with their sentences or rules. The page keeps a labeler's
    answers under it and writes it into the download, so answers given to one sample are never shown on, counted
    for, or read as another: after a retip the same tip id has other sentences."""
    return hashlib.sha256(json.dumps(answered, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def check_labels(path: str, person: dict, run: str, kind: str, stamp: str | None) -> None:
    """Stops on a label file that is not of this run's page: another run, the other kind of page, or another sample
    of the run, as after a retip. An older file without these fields is taken as it is when `stamp` is None."""
    for field, expected in (("run", run), ("kind", kind), ("sample", stamp)):
        got = person.get(field)
        if expected is not None and got != expected and (got is not None or stamp is not None):
            sys.exit(
                f"{path}: its {field} is {got!r}, not {expected!r}; the labels must come from this run's current "
                f"page (sample again and download them from it)"
            )


def sample_tips(args: argparse.Namespace) -> None:
    """The run's tips for us to check, in label-tips.html: each with the scene, the candidate, and the tip's
    sentences as the app shows them, to answer one sentence at a time, and then whether the tip leaves out something
    important. People check the tips (3.1): a tip matches its pose when every sentence of it is right, which
    `agree --kind tip` counts from the labels."""
    out = run_dir(args.run)
    tips = [(f"tip-{s['case']}-{s['mode'][0]}", s) for s in load_sets(out) if (s.get("tip") or {}).get("text")]
    rng = random.Random(args.seed)
    rng.shuffle(tips)
    rubrics = load_rubrics()
    entries = []
    for item_id, s in tips[: args.size]:
        folder = out / "sets" / f"{s['case']}-{s['mode']}"
        tip_record = s["tip"]
        pose_text = s["candidates"][tip_record["candidate"] - 1]["pose"]
        entries.append(
            {
                "id": item_id,
                "heading": f"The pose: “{pose_text}”",
                "lines": tip_record["text"].split("\n"),
                "captions": ["1 · The scene as it was taken", "2 · The photo to take"],
                "scene": thumbnail(folder / "scene.jpg", 520),
                "candidate": thumbnail(folder / f"c{tip_record['candidate']}.jpg", 520),
            }
        )
    answered = [{"id": e["id"], "lines": e["lines"]} for e in entries]
    stamp = sample_stamp(answered)
    (out / "tip-sample.json").write_text(
        json.dumps({"seed": args.seed, "sample": stamp, "items": answered}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    rules_html = f"<dt>What a tip is</dt><dd>{html.escape(rubrics['tip']['intro'])}</dd>" + "".join(
        f"<dt>{RULE_NAMES[r]}</dt><dd>{html.escape(rubrics['tip'][r])}</dd>" for r in TIP_RULES
    )
    intro = (
        "Photo 1 is the scene as the photographer took it, photo 2 the photo they want to take. Under the photos is "
        "the tip Pix showed them, a sentence on each line. For each sentence, answer pass when it is right for "
        "getting from photo 1 to photo 2, and fail when it is wrong. The last row is about the tip as a whole: pass "
        "when it leaves out nothing the photographer needs for photo 2, fail when something important is missing, "
        "and say what in the note under it. Answer on your own, without looking at anyone's answers."
    )
    page = (
        LABEL_PAGE.replace("{{ITEMS}}", json.dumps(entries).replace("</", "<\\/"))
        .replace("{{NAMES}}", json.dumps(RULE_NAMES))
        .replace("{{RULES}}", rules_html)
        .replace("{{RUN}}", html.escape(out.name))
        .replace("{{TITLE}}", "Check tips")
        .replace("{{INTRO}}", intro)
        .replace("{{KIND}}", "tips")
        .replace("{{SAMPLE}}", stamp)
        .replace("{{RULES_TITLE}}", "When a sentence is right, in full")
    )
    (out / "label-tips.html").write_text(page, encoding="utf-8")
    print(
        f"{len(entries)} tips in {out / 'label-tips.html'}; each of us opens it, answers every sentence, and downloads the labels"
    )


def sample_folder(runs: list[Path]) -> Path:
    """Where a sample and its labels live: the run's folder, or for several runs a folder of their own."""
    return runs[0] if len(runs) == 1 else OUT / f"sample-{'-'.join(r.name for r in runs)}"


def labeled_items(runs: list[Path], kind: str, phone: Path, by_rubric: str | None) -> list[dict]:
    """Every candidate, or every outline the phone made, that we can label, with the rules we label and whether the
    judge failed it (None when it has not judged it). With several runs an id starts with its run (`auto/pose-…`).
    An Auto candidate's rule 7s are for the comparison only, so we do not label them."""
    instances = load_instances()
    results = outline_results(phone) if kind == "outline" else {}
    many = len(runs) > 1
    pool = []
    for out in runs:
        verdicts = latest_verdicts(out, rubric=by_rubric)
        for s in load_sets(out):
            folder = out / "sets" / f"{s['case']}-{s['mode']}"
            for c in s["candidates"]:
                if not c["ok"]:
                    continue
                key = f"{s['case']}-{s['mode'][0]}-{c['index']}"
                name = phone_name(out, folder.name, c["index"])
                if kind == "outline" and (results.get(name) or {}).get("outcome") != "made":
                    continue
                item = f"{kind}-{key}"
                rules = list(OUTLINE_RULES) if kind == "outline" else pose_rules(s, instances, comparison=False)
                row = verdicts.get(item)
                failed = None
                if row is not None:
                    failed = any(row["verdicts"].get(r) == "fail" for r in rules if r != "follows_request")
                pool.append(
                    {
                        "id": f"{out.name}/{item}" if many else item,
                        "set": s,
                        "folder": folder,
                        "candidate": c,
                        "layer": phone / "layers" / f"{name}.png",
                        "instance": instance_of(s),
                        "rules": rules,
                        "failed": failed,
                    }
                )
    return pool


def sample(args: argparse.Namespace) -> None:
    """Candidates or outlines for us to label alone, in label.html or label-outlines.html: half of them ones the judge
    failed where there are enough, so that our labels test both of its answers and not mostly easy passes. Given
    several runs, an equal share of each instance (3.1), the last ones taking what does not divide."""
    if args.kind == "tip":
        args.run = args.runs[0]
        return sample_tips(args)
    runs = [run_dir(name) for name in args.runs]
    folder = sample_folder(runs)
    folder.mkdir(parents=True, exist_ok=True)
    pool = labeled_items(runs, args.kind, Path(args.phone), args.by_rubric)
    # A rule that was reworded is checked on items that did not tune it.
    used = {e["id"] for p in args.exclude for e in json.loads(Path(p).read_text(encoding="utf-8"))["items"]}
    pool = [entry for entry in pool if entry["id"] not in used]
    rng = random.Random(args.seed)
    rng.shuffle(pool)
    groups: dict[str, list[dict]] = {}
    for entry in pool:
        groups.setdefault(entry["instance"] if len(runs) > 1 else "all", []).append(entry)
    names = [name for name in (*INSTANCE_NAMES.values(), "all") if name in groups]
    quotas = {name: args.size // len(names) for name in names}
    for name in names[len(names) - args.size % len(names) :]:
        quotas[name] += 1
    chosen = []
    for name in names:
        group, want = groups[name], quotas[name]
        judged = [entry for entry in group if entry["failed"] is not None]
        if judged:
            failed = [entry for entry in judged if entry["failed"]]
            passed = [entry for entry in judged if not entry["failed"]]
            half = min(len(failed), want // 2)
            picks = failed[:half] + passed[: want - half]
            # Too few passed: the rest of the group, failed or not judged, fills the share.
            picks += [entry for entry in group if entry not in picks][: want - len(picks)]
            chosen += picks
        else:
            chosen += group[:want]
    rng.shuffle(chosen)
    rubrics = load_rubrics()
    entries = []
    for entry in chosen:
        s, c, path = entry["set"], entry["candidate"], entry["folder"] / f"c{entry['candidate']['index']}.jpg"
        if args.kind == "outline":
            entries.append(
                {
                    "id": entry["id"],
                    "heading": "The outline",
                    "captions": ["1 · The photo", "2 · Pix's outline"],
                    "rules": entry["rules"],
                    "scene": thumbnail(path, 640),
                    "candidate": thumbnail(outlined(path, entry["layer"]), 640),
                }
            )
        else:
            entries.append(
                {
                    "id": entry["id"],
                    "request": s["description"] if s["mode"] == "described" else c["pose"],
                    "selfie": s["selfie"],
                    "rules": entry["rules"],
                    "scene": thumbnail(entry["folder"] / "scene.jpg", 640),
                    "candidate": thumbnail(path, 640),
                }
            )
    stamp = sample_stamp([{"id": e["id"], "rules": e["rules"]} for e in entries])
    items = [
        {"id": e["id"], "rules": e["rules"], "instance": c["instance"]} for e, c in zip(entries, chosen, strict=True)
    ]
    file = SAMPLE_FILES[args.kind]
    (folder / file).write_text(
        json.dumps({"seed": args.seed, "sample": stamp, "runs": args.runs, "items": items}, indent=2), encoding="utf-8"
    )
    if len(runs) > 1:
        # Each run's own share too, which `judge <run> --repeat 3` reads for the consistency check.
        for out in runs:
            mine = [{**i, "id": i["id"].split("/", 1)[1]} for i in items if i["id"].startswith(f"{out.name}/")]
            (out / file).write_text(
                json.dumps({"seed": args.seed, "sample": stamp, "of": folder.name, "items": mine}, indent=2),
                encoding="utf-8",
            )
    if args.kind == "outline":
        shown = (("What the photos are", rubrics["outline"]["intro"]),) + tuple(
            (RULE_NAMES[r], rubrics["outline"][r]) for r in OUTLINE_RULES
        )
        title, kind, page = "Label outlines", "outlines", "label-outlines.html"
        intro = (
            "For each photo, answer every rule pass or fail on your own, without looking at anyone's answers. Photo 1 "
            "is the photo, photo 2 the same photo with Pix's outline drawn over it. The rules:"
        )
    else:
        names_shown = (*KEEP_RULES, "follows_request", *FITS.values())
        shown = tuple((RULE_NAMES[r], rubrics["pose"][r]) for r in names_shown) + tuple(
            (f"{RULE_NAMES[rule]}, for {INSTANCE_NAMES[situation]}", rubrics["pose"][f"{rule}_{situation}"])
            for situation, rules in VARIANTS.items()
            for rule in rules
        )
        title, kind, page = "Label poses", "poses", "label.html"
        intro = (
            "For each edit, answer every rule pass or fail on your own, without looking at anyone's answers. Photo 1 "
            "is the original, photo 2 the AI's edit. The rules:"
        )
    rules_html = "".join(f"<dt>{html.escape(name)}</dt><dd>{html.escape(text)}</dd>" for name, text in shown)
    text = (
        LABEL_PAGE.replace("{{ITEMS}}", json.dumps(entries).replace("</", "<\\/"))
        .replace("{{NAMES}}", json.dumps(RULE_NAMES))
        .replace("{{RULES}}", rules_html)
        .replace("{{RUN}}", html.escape(folder.name))
        .replace("{{TITLE}}", title)
        .replace("{{INTRO}}", intro)
        .replace("{{KIND}}", kind)
        .replace("{{SAMPLE}}", stamp)
        .replace("{{RULES_TITLE}}", "The rules in full (the same text the judge reads)")
    )
    (folder / page).write_text(text, encoding="utf-8")
    counts = collections.Counter(c["instance"] for c in chosen)
    print(f"{len(entries)} in {folder / page} ({', '.join(f'{n} {k}' for n, k in counts.items())}); each labeler")
    print("opens it, labels every rule, and downloads the labels")


LABEL_PAGE = """<!doctype html><meta charset=utf-8><title>{{TITLE}}</title><style>
body{font:15px/1.45 -apple-system,system-ui,sans-serif;margin:24px auto;max-width:1100px;padding:0 16px;color:#16171a;background:#fff}
.item{border-top:1px solid #ddd;padding:18px 0}.photos{display:flex;gap:12px}.photos img{width:48%;max-width:420px;border-radius:6px}
.photos figure{margin:0;width:48%;max-width:420px}.photos figure img{width:100%;max-width:none;display:block}
figcaption{margin-top:4px;color:#666;font-size:13px}textarea{font:inherit;width:100%;max-width:852px;box-sizing:border-box;margin-top:4px;padding:6px 10px;border:1px solid #bbb;border-radius:6px}
.rule{display:flex;gap:10px;align-items:center;margin:6px 0}.rule span{width:190px}
.rule.line{margin:8px 0;padding:8px 12px;border-radius:8px;background:#f3f1ea}.rule.line span{flex:1;width:auto;font-weight:600}
.rule.whole{margin:8px 0;padding:0 12px}.rule.whole span{flex:1;width:auto;color:#444}
button{font:inherit;padding:4px 14px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
button.on.pass{background:#3a7d44;color:#fff;border-color:#3a7d44}button.on.fail{background:#c2463f;color:#fff;border-color:#c2463f}
#bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #ddd;display:flex;gap:12px;align-items:center;z-index:1}
dt{font-weight:700;margin-top:8px}dd{margin:2px 0 0 0;color:#444}</style>
<h1>{{TITLE}} · {{RUN}}</h1>
<p>{{INTRO}}</p>
<details><summary>{{RULES_TITLE}}</summary><dl>{{RULES}}</dl></details>
<div id=bar><label>Your name <input id=who size=12></label><span id=count></span><button id=save>Download labels</button></div>
<div id=items></div>
<script>
const ITEMS={{ITEMS}}, NAMES={{NAMES}}, KEY="pix-labels-{{KIND}}-{{RUN}}-{{SAMPLE}}";
const esc=t=>t.replace(/&/g,"&amp;").replace(/</g,"&lt;");
let labels={}; try{labels=JSON.parse(localStorage.getItem(KEY)||"{}")}catch(e){}
const who=document.getElementById("who"); try{who.value=localStorage.getItem(KEY+"-who")||""}catch(e){}
who.oninput=()=>{try{localStorage.setItem(KEY+"-who",who.value)}catch(e){}};
// What is answered for an item: each rule of a candidate; or each sentence of a tip, by its number, and the tip as a whole.
const rowsOf=it=>it.lines?[...it.lines.map((l,i)=>[String(i+1),l,"rule line"]),["whole","The tip as a whole: nothing important is missing","rule whole"]]:it.rules.map(r=>[r,NAMES[r],"rule"]);
function count(){let need=0,done=0;for(const it of ITEMS)for(const [r] of rowsOf(it)){need++;if(labels[it.id]&&labels[it.id][r])done++}
document.getElementById("count").textContent=done+" / "+need+" answered"}
const box=document.getElementById("items");
ITEMS.forEach((it,i)=>{const d=document.createElement("div");d.className="item";
const head=it.heading?esc(it.heading):`${it.selfie?"Selfie · ":""}Request: “${esc(it.request)}”`;
const shot=(src,n)=>it.captions?`<figure><img src="${src}"><figcaption>${esc(it.captions[n])}</figcaption></figure>`:`<img src="${src}">`;
d.innerHTML=`<h3>${i+1}. ${head}</h3><div class=photos>${shot(it.scene,0)}${shot(it.candidate,1)}</div>`;
for(const [r,name,cls] of rowsOf(it)){const row=document.createElement("div");row.className=cls;row.innerHTML=`<span>${esc(name)}</span>`;
for(const v of ["pass","fail"]){const b=document.createElement("button");b.textContent=v;b.className=v+((labels[it.id]||{})[r]===v?" on":"");
b.onclick=()=>{labels[it.id]=labels[it.id]||{};labels[it.id][r]=v;row.querySelectorAll("button").forEach(x=>x.classList.toggle("on",x===b));
try{localStorage.setItem(KEY,JSON.stringify(labels))}catch(e){}count()};row.appendChild(b)}d.appendChild(row)}
if(it.lines){const note=document.createElement("textarea");note.rows=1;note.placeholder="Anything else about this tip (optional): what it should also say, what reads oddly";
note.value=(labels[it.id]||{}).note||"";note.oninput=()=>{labels[it.id]=labels[it.id]||{};labels[it.id].note=note.value;
try{localStorage.setItem(KEY,JSON.stringify(labels))}catch(e){}};d.appendChild(note)}box.appendChild(d)});
count();
document.getElementById("save").onclick=()=>{const blob=new Blob([JSON.stringify({labeler:who.value,run:"{{RUN}}",kind:"{{KIND}}",sample:"{{SAMPLE}}",labels},null,2)],{type:"application/json"});
const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="labels-{{KIND}}-"+(who.value||"me")+".json";a.click()};
</script>"""


def tip_check(args: argparse.Namespace) -> None:
    """The tips as we checked them (label-tips.html): a tip matches its pose when every sentence of it is right. For
    each of us, and by the most of us, a sentence without a majority counting as not right and one that any of us
    left out having no verdict; then how often two of us agree on a sentence, the sentences most of us found wrong,
    the tips most of us found something missing from, and the notes we left. The labels must be of this run's
    current page."""
    out = run_dir(args.run)
    sample = json.loads((out / "tip-sample.json").read_text(encoding="utf-8"))
    items = sample["items"]
    stamp = sample.get("sample") or sample_stamp(items)
    people = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.labels]
    for path, person in zip(args.labels, people, strict=True):
        check_labels(path, person, out.name, "tips", stamp)
    names = [p.get("labeler") or "?" for p in people]
    sentences = [(item["id"], str(n), line) for item in items for n, line in enumerate(item["lines"], start=1)]
    lines = [f"{len(items)} tips, {len(sentences)} sentences; checked by: {', '.join(names)}"]

    def answer(person: dict, item_id: str, key: str) -> str | None:
        return person["labels"].get(item_id, {}).get(key)

    def by_most(item_id: str, key: str) -> str | None:
        """What most of us answered, a tie counting as fail; None unless every one of us answered, so that one
        answer never stands for all."""
        answers = [answer(p, item_id, key) for p in people]
        if not all(answers):
            return None
        return "pass" if answers.count("pass") * 2 > len(answers) else "fail"

    def matching(verdict) -> tuple[int, int]:
        """The tips every sentence of which `verdict` passes, among those it answered whole."""
        hits = total = 0
        for item in items:
            answers = [verdict(item["id"], str(n)) for n in range(1, len(item["lines"]) + 1)]
            if all(answers):
                total += 1
                hits += all(a == "pass" for a in answers)
        return hits, total

    lines.append(f"{'tips that match their pose, by most of us':<44} {share(*matching(by_most))}")

    def verdict_of(item: dict) -> str | None:
        answers = [by_most(item["id"], str(n)) for n in range(1, len(item["lines"]) + 1)]
        return None if not all(answers) else "pass" if all(a == "pass" for a in answers) else "fail"

    checked = [{"id": item["id"], "lines": item["lines"], "verdict": verdict_of(item)} for item in items]
    (out / "tip-check.json").write_text(
        json.dumps({"labelers": names, "tips": checked}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    for name, person in zip(names, people, strict=True):
        hits, total = matching(lambda item_id, key, person=person: answer(person, item_id, key))
        lines.append(f"{'    by ' + name:<44} {share(hits, total)}")
    right = [by_most(item_id, key) for item_id, key, _ in sentences]
    answered = [a for a in right if a]
    if len(answered) < len(right):
        lines.append(f"sentences not answered by every one of us, without a verdict: {len(right) - len(answered)}")
    lines.append(f"{'sentences that are right, by most of us':<44} {share(answered.count('pass'), len(answered))}")
    for (first, a), (second, b) in itertools.combinations(zip(names, people, strict=True), 2):
        both = [(x, y) for i, k, _ in sentences if (x := answer(a, i, k)) and (y := answer(b, i, k))]
        lines.append(
            f"{'    ' + first + ' and ' + second + ' agree':<44} {share(sum(x == y for x, y in both), len(both))}"
        )
    wrong = [
        (item_id, text) for (item_id, key, text), verdict in zip(sentences, right, strict=True) if verdict == "fail"
    ]
    lines.append(f"sentences most of us found wrong: {len(wrong)}")
    for text, count in collections.Counter(text for _, text in wrong).most_common():
        said = sum(text == other for _, _, other in sentences)
        where = " ".join(item_id for item_id, other in wrong if other == text)
        lines.append(f"    {count} of {said}  {text}  ({where})")

    def complete(verdict) -> tuple[int, int]:
        answers = [a for item in items if (a := verdict(item["id"], "whole"))]
        return answers.count("pass"), len(answers)

    lines.append(f"{'tips with nothing important missing, by most':<44} {share(*complete(by_most))}")
    for name, person in zip(names, people, strict=True):
        hits, total = complete(lambda item_id, key, person=person: answer(person, item_id, key))
        lines.append(f"{'    by ' + name:<44} {share(hits, total)}")
    lacking = [item["id"] for item in items if by_most(item["id"], "whole") == "fail"]
    lines.append(f"tips most of us found something missing from: {len(lacking)}  {' '.join(lacking)}")
    notes = [
        (item["id"], name, note.strip())
        for item in items
        for name, person in zip(names, people, strict=True)
        if (note := person["labels"].get(item["id"], {}).get("note") or "").strip()
    ]
    lines.append(f"notes: {len(notes)}")
    lines.extend(f"    {item_id}  {name}: {note}" for item_id, name, note in notes)
    text = "\n".join(lines)
    print(text)
    (out / "tip-check.txt").write_text(text + "\n", encoding="utf-8")


def agree(args: argparse.Namespace) -> None:
    """Our labels against the judge's verdicts (3.1, *Judge validation*): each pair of us, then Claude against what
    all of us answered alike (the ≥ 85 % check), by rule and, with several runs, by instance; whether a candidate
    breaks a rule, or an outline fails; and how often the verdicts changed across `judge --repeat`."""
    if args.kind == "tip":
        args.run = args.runs[0]
        return tip_check(args)
    runs = [run_dir(name) for name in args.runs]
    folder = sample_folder(runs)
    many = len(runs) > 1
    outline = args.kind == "outline"
    sample = json.loads((folder / SAMPLE_FILES[args.kind]).read_text(encoding="utf-8"))
    entries = sample["items"]
    ids = [entry["id"] for entry in entries]
    people = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.labels]
    for path, person in zip(args.labels, people, strict=True):
        check_labels(path, person, folder.name, "outlines" if outline else "poses", sample.get("sample"))

    def verdicts_at(rep: int) -> dict[str, dict]:
        rows = {}
        for out in runs:
            for item_id, row in latest_verdicts(out, rep).items():
                rows[f"{out.name}/{item_id}" if many else item_id] = row
        return rows

    claude = verdicts_at(0)
    rules = OUTLINE_RULES if outline else (*KEEP_RULES, "follows_request", *FITS.values())
    failing = OUTLINE_RULES if outline else KEEP_RULES
    lines = [
        f"{len(ids)} {'outlines' if outline else 'candidates'}; labelers: {', '.join(p.get('labeler') or '?' for p in people)}"
    ]

    def pairs(a, b, among: list[str] = ids) -> dict[str, list[int]]:
        counts = {rule: [0, 0] for rule in rules}
        for item_id in among:
            for rule in rules:
                x, y = a(item_id, rule), b(item_id, rule)
                if x and y:
                    counts[rule][0] += x == y
                    counts[rule][1] += 1
        return counts

    def person(index: int):
        return lambda item_id, rule: people[index]["labels"].get(item_id, {}).get(rule)

    def judge_of(item_id: str, rule: str):
        return (claude.get(item_id) or {}).get("verdicts", {}).get(rule)

    def consensus(item_id: str, rule: str):
        answers = {p["labels"].get(item_id, {}).get(rule) for p in people}
        return answers.pop() if len(answers) == 1 and None not in answers else None

    def majority(item_id: str, rule: str):
        answers = [p["labels"].get(item_id, {}).get(rule) for p in people]
        for answer in ("pass", "fail"):
            if answers.count(answer) * 2 > len(people):
                return answer
        return None

    def show(title: str, counts: dict[str, list[int]], by_rule: bool = True) -> None:
        hits, total = sum(c[0] for c in counts.values()), sum(c[1] for c in counts.values())
        lines.append(f"{title:<44} {share(hits, total)}")
        for rule in rules if by_rule else ():
            if counts[rule][1]:
                lines.append(f"    {RULE_NAMES[rule]:<40} {share(*counts[rule])}")

    for first, second in itertools.combinations(range(len(people)), 2):
        show(f"person {first + 1} vs person {second + 1}", pairs(person(first), person(second)))
    show("Claude vs our consensus (target ≥ 85 %)", pairs(judge_of, consensus))
    if many:
        instance = {entry["id"]: entry.get("instance") for entry in entries}
        for name in INSTANCE_NAMES.values():
            among = [item_id for item_id in ids if instance.get(item_id) == name]
            if among:
                show(f"  {name}", pairs(judge_of, consensus, among), by_rule=False)
    if len(people) > 2:
        show("Claude vs our majority", pairs(judge_of, majority))
    for index in range(len(people)):
        show(f"Claude vs person {index + 1}", pairs(judge_of, person(index)))
    # The overall answer each item gets: does the candidate break a rule, or does the outline fail?
    broken = lambda verdict: None if verdict is None else any(verdict.get(r) == "fail" for r in failing)  # noqa: E731
    hits = total = 0
    for item_id in ids:
        ours = {broken(p["labels"].get(item_id)) for p in people}
        theirs = broken((claude.get(item_id) or {}).get("verdicts"))
        if len(ours) == 1 and None not in ours and theirs is not None:
            hits += ours.pop() == theirs
            total += 1
    what = "fails" if outline else "breaks any rule"
    lines.append(f"{what + ': Claude vs consensus':<44} {share(hits, total)}")
    # Consistency: the same items judged again (judge --repeat).
    reps = [verdicts_at(rep) for rep in range(args.repeat)]
    if args.repeat > 1 and all(reps):
        changed = total = flips = 0
        for entry in entries:
            seen = [r[entry["id"]]["verdicts"] for r in reps if entry["id"] in r]
            if len(seen) < args.repeat:
                continue
            # The rules we label, where the sample lists them, and only those every judgment answered: a row can hold
            # a rule that the item is no longer asked, which is no changed verdict.
            for rule in entry.get("rules") or seen[0]:
                if all(rule in v for v in seen):
                    total += 1
                    changed += len({v[rule] for v in seen}) > 1
            flips += len({broken(v) for v in seen}) > 1
        lines.append(f"{'verdicts that changed across ' + str(args.repeat) + ' judgments':<44} {share(changed, total)}")
        lines.append(f"{'items whose ' + what + ' flipped':<44} {share(flips, len(ids))}")
    text = "\n".join(lines)
    print(text)
    (folder / ("outline-agreement.txt" if outline else "agreement.txt")).write_text(text + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# person: the person check of the phone and the server together


def person(args: argparse.Namespace) -> None:
    """The app's person check on labeled photos: the phone's (PersonCheckEval's phone.json) and the server's (Jev's
    results.json from try_person_check.py), alone and as the app runs them, where a photo goes on only when both find
    a person and the server's check lets a photo through when it gives no answer. A person is the positive answer:
    recall is the photos with a person that a check lets through, precision the photos it lets through that hold
    one. Each category of the labels is counted alone as well, and so is each tag where the labels carry tags (the
    Wake Vision sample's distance, light, and depictions), since a hard set drawn on purpose would skew the whole."""
    labels = {Path(entry["file"]).name: entry for entry in json.loads(Path(args.labels).read_text(encoding="utf-8"))}
    phone = {r["scene"]: r["found"] for r in json.loads(Path(args.phone).read_text(encoding="utf-8"))["results"]}
    jev: dict[str, bool] = {}
    unanswered = []
    for result in json.loads(Path(args.jev).read_text(encoding="utf-8"))["results"]:
        probability = result.get("probability")
        jev[result["scene"]] = probability is None or probability >= args.cutoff
        if probability is None:
            unanswered.append(result["scene"])
    missing = sorted(name for name in labels if name not in phone or name not in jev)
    if missing:
        sys.exit(f"no answer from the phone or the server for {', '.join(missing)}")
    checks = {
        "phone (ML Kit)": phone,
        "server (Jev)": jev,
        "both, as the app": {name: phone[name] and jev[name] for name in labels},
    }

    def counts(found: dict[str, bool], names: list[str]) -> tuple[list[str], list[str], int, int]:
        """The people refused, the photos without one let through, and how many photos of each kind."""
        people = [name for name in names if labels[name]["label"] == "with"]
        empty = [name for name in names if labels[name]["label"] == "without"]
        return [n for n in people if not found[n]], [n for n in empty if found[n]], len(people), len(empty)

    def some(names: list[str]) -> str:
        return " ".join(names) if len(names) <= args.names else f"{' '.join(names[: args.names])} …"

    def row(found: dict[str, bool], names: list[str]) -> str:
        refused, passed, people, empty = counts(found, names)
        found_people = f"{people - len(refused)}/{people}" if people else "—"
        refused_empty = f"{empty - len(passed)}/{empty}" if empty else "—"
        return f"people found {found_people:>9}   without a person refused {refused_empty:>9}"

    categories = sorted({entry["category"] for entry in labels.values()})
    whole = [name for name in labels if labels[name]["category"] in args.whole] if args.whole else list(labels)
    scope = f"the categories {', '.join(args.whole)}" if args.whole else "all photos"
    if args.leave_out:
        whole = [name for name in whole if labels[name]["category"] not in args.leave_out]
        scope += f" but the categories {', '.join(args.leave_out)}"
    lines = [f"{len(labels)} photos; server cutoff {args.cutoff}; the first three blocks count {scope}: {len(whole)}"]
    if unanswered:
        lines.append(f"the server gave no answer for {len(unanswered)}, let through: {some(sorted(unanswered))}")
    for title, found in checks.items():
        refused, passed, people, empty = counts(found, whole)
        through = people - len(refused) + len(passed)
        lines.append(f"{title}")
        lines.append(f"  with a person, rejected     {share(len(refused), people)}  {some(refused)}")
        lines.append(f"  without a person, passed    {share(len(passed), empty)}  {some(passed)}")
        lines.append(f"  recall                      {share(people - len(refused), people)}")
        lines.append(f"  precision                   {share(people - len(refused), through)}")
    for title, found in checks.items():
        lines.append(f"by category, {title}")
        for category in categories:
            names = [name for name in labels if labels[name]["category"] == category]
            lines.append(f"  {category:<16} {row(found, names)}")
    tags = sorted({tag for entry in labels.values() for tag in entry.get("tags", [])})
    if tags:
        for title, found in checks.items():
            lines.append(f"by tag, {title}, in {scope}")
            for tag in tags:
                names = [name for name in whole if tag in labels[name].get("tags", [])]
                lines.append(f"  {tag:<22} {row(found, names)}")
    text = "\n".join(lines)
    print(text)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# controls and phone: the negative control, and the candidates for the phone


def controls(args: argparse.Namespace) -> None:
    """The negative control (3.1), made and judged like the other items, in a folder of its own. For poses, a
    candidate (the described set's first, one per scene) beside the scene of the next one drawn, which must fail
    `same_person` and `same_background`; for outlines, a photo with the next one's outline, which must fail."""
    needed = "OPENROUTER_API_KEY" if args.route == "openrouter" else "ANTHROPIC_API_KEY"
    if not os.environ.get(needed):
        sys.exit(f"{needed} is not set; run through `uv run --env-file .env` with it in server/.env")
    runs = [run_dir(name) for name in args.runs]
    folder = OUT / f"controls-{args.kind}-{'-'.join(r.name for r in runs)}"
    folder.mkdir(parents=True, exist_ok=True)
    rubrics = load_rubrics()
    hashes = rubric_hashes(rubrics)
    instances = load_instances()
    phone = Path(args.phone)
    results = outline_results(phone)
    pool = []
    for out in runs:
        for s in load_sets(out):
            sets_folder = out / "sets" / f"{s['case']}-{s['mode']}"
            for c in s["candidates"]:
                path = sets_folder / f"c{c['index']}.jpg"
                if not c["ok"] or not path.exists():
                    continue
                layer = phone / "layers" / f"{phone_name(out, sets_folder.name, c['index'])}.png"
                if args.kind == "pose" and s["mode"] == "described" and c["index"] == 1:
                    pool.append({"case": s["case"], "set": s, "photo": path, "scene": sets_folder / "scene.jpg"})
                elif args.kind == "outline" and (results.get(layer.stem) or {}).get("outcome") == "made":
                    pool.append({"case": s["case"], "set": s, "photo": path, "layer": layer})
    random.Random(args.seed).shuffle(pool)
    chosen, scenes = [], set()
    for entry in pool:
        if entry["case"] not in scenes:
            scenes.add(entry["case"])
            chosen.append(entry)
    chosen = chosen[: args.size]
    if len(chosen) < 2:
        sys.exit("not enough candidates for a control")
    items, pairs = [], []
    for number, entry in enumerate(chosen, start=1):
        other = chosen[number % len(chosen)]
        if args.kind == "pose":
            s = entry["set"]
            rules = pose_rules(s, instances, comparison=False)
            situation = s.get("situation", "default")
            make = partial(
                pose_request,
                rubrics,
                other["scene"],
                entry["photo"],
                s["description"],
                True,
                s["selfie"],
                rules,
                situation,
            )
            rubric = pose_hash(rubrics, situation, rules)
            items.append(Item(f"pose-ctl{number:02d}", "pose", make, rules, "pose_seen", rubric))
            pairs.append(
                {"id": f"pose-ctl{number:02d}", "candidate": str(entry["photo"]), "scene": str(other["scene"])}
            )
        else:
            make = partial(outline_request, rubrics, entry["photo"], other["layer"])
            items.append(Item(f"outline-ctl{number:02d}", "outline", make, list(OUTLINE_RULES), "outline_seen"))
            pairs.append(
                {"id": f"outline-ctl{number:02d}", "photo": str(entry["photo"]), "outline": str(other["layer"])}
            )
    (folder / "controls.json").write_text(json.dumps({"seed": args.seed, "pairs": pairs}, indent=2), encoding="utf-8")
    path = folder / "judgments.jsonl"
    keys = {item.id: rubric_of(item, hashes) for item in items}
    done = {row["id"] for row in read_jsonl(path) if "verdicts" in row and row.get("rubric") == keys.get(row["id"])}
    todo = [(item, 0) for item in items if item.id not in done]
    print(f"{len(todo)} controls to judge in {folder} ({len(done)} already judged), by {args.route}")
    if todo and (args.now or args.route == "openrouter"):
        asyncio.run(judge_now(todo, rubrics, hashes, path, args.route))
    elif todo:
        judge_batch(todo, items, rubrics, hashes, folder, wait=True)
    verdicts = latest_verdicts(folder, keys=keys)
    judged = [verdicts[item.id]["verdicts"] for item in items if item.id in verdicts]
    if args.kind == "pose":
        caught = sum(v["same_person"] == "fail" and v["same_background"] == "fail" for v in judged)
        print(f"failed both same person and same background: {caught} of {len(judged)} (all must)")
    else:
        caught = sum(any(v[r] == "fail" for r in OUTLINE_RULES) for v in judged)
        print(f"outlines failed: {caught} of {len(judged)} (all must)")


def phone(args: argparse.Namespace) -> None:
    """Every candidate of the runs under its phone name in <out>/candidates/, for OutlineEval and the made-up
    screenshots (`adb push`; the commands are in OutlineEval's header)."""
    target = Path(args.out) / "candidates"
    target.mkdir(parents=True, exist_ok=True)
    count = 0
    for name in args.runs:
        out = run_dir(name)
        for s in load_sets(out):
            folder = out / "sets" / f"{s['case']}-{s['mode']}"
            for c in s["candidates"]:
                path = folder / f"c{c['index']}.jpg"
                if c["ok"] and path.exists():
                    copy = target / f"{phone_name(out, folder.name, c['index'])}.jpg"
                    if not copy.exists():
                        shutil.copyfile(path, copy)
                    count += 1
    print(f"{count} candidates in {target}")


# ---------------------------------------------------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    g = commands.add_parser("generate", help="make the sets through a Pix server")
    g.add_argument("--server", default="http://127.0.0.1:8765")
    g.add_argument("--run", help="the run's name; its folder is scripts/out/eval/<run>/ (default: --instance)")
    g.add_argument("--instance", help="one of Iteration 5's runs in eval/instances.json: its cases and situation")
    g.add_argument("--cases", default=str(CASES))
    g.add_argument("--modes", nargs="+", choices=MODES, default=list(MODES))
    g.add_argument("--only", nargs="+", help="case ids")
    g.add_argument("--limit", type=int, help="only the first N cases, for a pilot")
    g.add_argument("--sets-at-once", type=int, default=1)
    g.add_argument(
        "--situation",
        choices=[name for name in SITUATIONS if name != "selfie"],
        help="send every case but the selfies with this situation instead of its own",
    )

    t = commands.add_parser("retip", help="ask for a run's tips again, for the same candidates")
    t.add_argument("run")
    t.add_argument("--server", default="http://127.0.0.1:8765")
    t.add_argument("--at-once", type=int, default=4)
    t.add_argument("--failed", action="store_true", help="only the sets whose tip request failed")

    j = commands.add_parser("judge", help="have Claude judge a run")
    j.add_argument("run")
    j.add_argument("--now", action="store_true", help="direct calls at full price instead of the Batch API")
    j.add_argument("--no-wait", action="store_true", help="send the batches and stop; run again to collect")
    j.add_argument(
        "--kinds",
        nargs="+",
        choices=("pose", "suggestions", "tip", "outline"),
        help="default: pose; the suggestions are not measured from Iteration 5, and the tips are checked by us",
    )
    j.add_argument(
        "--route",
        choices=("anthropic", "openrouter"),
        default="anthropic",
        help="openrouter: the same requests to Anthropic through OpenRouter, one at a time, when the credit runs out",
    )
    j.add_argument("--phone", default=str(OUTLINE_EVAL), help="OutlineEval's pulled results")
    j.add_argument("--repeat", type=int, default=1, help="judge the sample of `sample` this many times in all")
    j.add_argument("--sample", action="store_true", help="only the sample of `sample`, to try a changed rubric on it")
    j.add_argument("--limit", type=int, help="at most N judgments, for a pilot")

    r = commands.add_parser("report", help="the metrics of one or more runs")
    r.add_argument("runs", nargs="+")
    r.add_argument("--instances", action="store_true", help="Iteration 5: each instance, all together, and vs Auto")
    r.add_argument("--phone", default=str(OUTLINE_EVAL), help="OutlineEval's pulled results")

    s = commands.add_parser("sample", help="candidates or outlines for us to label, in label.html")
    s.add_argument("runs", nargs="+", help="several: an equal share of each instance, in a folder of their own")
    s.add_argument("--size", type=int, default=60)
    s.add_argument("--seed", type=int, default=3)
    s.add_argument("--by-rubric", metavar="HASH", help="split failed and passed by an earlier rubric's verdicts")
    s.add_argument("--exclude", nargs="+", default=[], metavar="SAMPLE", help="earlier sample files to leave out")
    s.add_argument(
        "--kind",
        choices=("pose", "outline", "tip"),
        default="pose",
        help="outline: label-outlines.html; tip: one run's tips, in label-tips.html",
    )
    s.add_argument("--phone", default=str(OUTLINE_EVAL), help="OutlineEval's pulled results")

    a = commands.add_parser("agree", help="our labels against Claude's verdicts")
    a.add_argument("runs", nargs="+", help="the runs the sample was drawn from")
    a.add_argument("--labels", nargs="+", required=True)
    a.add_argument(
        "--kind", choices=("pose", "outline", "tip"), default="pose", help="tip: what we answered in label-tips.html"
    )
    a.add_argument("--repeat", type=int, default=3, help="also count changes across this many judgments")

    p = commands.add_parser("person", help="the phone's and the server's person checks on labeled photos")
    p.add_argument("--labels", default=str(SERVER / "eval" / "person" / "labels.json"))
    p.add_argument("--phone", required=True, help="phone.json from PersonCheckEval")
    p.add_argument("--jev", required=True, help="results.json from try_person_check.py")
    p.add_argument("--cutoff", type=float, default=0.5, help="the server's PIX_PERSON_CUTOFF")
    p.add_argument("--whole", nargs="+", help="count only these categories in the totals, as a sample's core")
    p.add_argument(
        "--leave-out", nargs="+", help="leave these categories out of the totals; each is still counted alone"
    )
    p.add_argument("--names", type=int, default=30, help="list at most this many photos on a line")
    p.add_argument("--out", help="also write the summary here")

    c = commands.add_parser("controls", help="the negative control: items that must fail, judged")
    c.add_argument("runs", nargs="+")
    c.add_argument("--kind", choices=("pose", "outline"), default="pose")
    c.add_argument("--size", type=int, default=20)
    c.add_argument("--seed", type=int, default=5)
    c.add_argument("--now", action="store_true", help="direct calls at full price instead of the Batch API")
    c.add_argument("--route", choices=("anthropic", "openrouter"), default="anthropic")
    c.add_argument("--phone", default=str(OUTLINE_EVAL), help="OutlineEval's pulled results")

    f = commands.add_parser("phone", help="the runs' candidates, named for the phone, for OutlineEval")
    f.add_argument("runs", nargs="+")
    f.add_argument("--out", default=str(PHONE))

    args = parser.parse_args()
    if args.command == "generate":
        asyncio.run(generate(args))
    elif args.command == "retip":
        asyncio.run(retip(args))
    elif args.command == "judge":
        judge(args)
    elif args.command == "report":
        report(args)
    elif args.command == "sample":
        sample(args)
    elif args.command == "person":
        person(args)
    elif args.command == "controls":
        controls(args)
    elif args.command == "phone":
        phone(args)
    else:
        agree(args)


if __name__ == "__main__":
    main()
