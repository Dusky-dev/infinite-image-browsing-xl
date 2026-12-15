"""Backend micro-benchmarks for Infinite Image Browsing.

Builds a synthetic library in a temp dir and times the hot paths a user hits
when browsing a big output folder:

* ``GET /files`` on a 10k-file folder (access control off and on)
* ``GET /image-thumbnail`` cold (generate) and warm (cache hit)
* tag search / substring search / per-path tag lookup on a 50k-image DB

Run from the repository root::

    python tests/perf/bench_backend.py            # full run
    python tests/perf/bench_backend.py --quick    # smaller dataset

Numbers are wall-clock medians; compare runs on the same machine only.
"""
import argparse
import json
import os
import random
import shutil
import statistics
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)

parser = argparse.ArgumentParser()
parser.add_argument("--quick", action="store_true")
parser.add_argument("--json", help="write results to this file")
args = parser.parse_args()

N_FILES = 2000 if args.quick else 10000
N_IMAGES = 10000 if args.quick else 50000
N_TAGS = 2000
TAGS_PER_IMAGE = 20
N_THUMBS = 8 if args.quick else 24

TMP = tempfile.mkdtemp(prefix="iib_bench_")
os.environ["IIB_DB_PATH"] = os.path.join(TMP, "iib.db")
os.environ["IIB_DB_FILE_BACKUP_DELAY"] = "9999"
os.environ["IIB_CACHE_DIR"] = os.path.join(TMP, "cache")
os.environ.pop("IIB_SECRET_KEY", None)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image as PILImage  # noqa: E402

from scripts.iib import api as iib_api  # noqa: E402
from scripts.iib.db.datamodel import DataBase, Image, ImageTag, Tag  # noqa: E402

API = "/infinite_image_browsing"
app = FastAPI()
iib_api.infinite_image_browsing_api(app)
client = TestClient(app)
results = {}


def bench(name, fn, repeat=7, warmup=1):
    for _ in range(warmup):
        fn()
    times = []
    for _ in range(repeat):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000)
    med = statistics.median(times)
    results[name] = round(med, 2)
    print(f"{name:<52} {med:9.2f} ms  (min {min(times):.2f})", flush=True)
    return med


# --------------------------------------------------------------- listing
listing_dir = os.path.join(TMP, "outputs", "txt2img-images", "2026-12-15")
os.makedirs(listing_dir)
for i in range(N_FILES):
    open(os.path.join(listing_dir, f"{i:05d}-123456-a photo of a cat.png"), "wb").close()
for i in range(20):
    os.makedirs(os.path.join(listing_dir, f"sub{i}"))

other_roots = []
for i in range(5):
    p = os.path.join(TMP, f"other_root_{i}", "deep", "nest")
    os.makedirs(p)
    other_roots.append(p)
iib_api.mem["all_scanned_paths"] = other_roots + [os.path.join(TMP, "outputs")]


def list_files():
    r = client.get(API + "/files", params={"folder_path": listing_dir})
    assert r.status_code == 200, r.text
    assert len(r.json()["files"]) == N_FILES + 20


iib_api.enable_access_control = False
bench(f"GET /files {N_FILES} files, access control off", list_files)
iib_api.enable_access_control = True
bench(f"GET /files {N_FILES} files, access control on", list_files)
iib_api.enable_access_control = False

# --------------------------------------------------------------- thumbnails
thumb_dir = os.path.join(TMP, "outputs", "thumbs")
os.makedirs(thumb_dir)
rnd = random.Random(1)
thumb_paths = []
for i in range(N_THUMBS):
    # noisy content so files are realistic in size (well over the 64KB cutoff)
    img = PILImage.effect_noise((1216, 1824), 60).convert("RGB")
    ext = "png" if i % 2 else "jpg"
    p = os.path.join(thumb_dir, f"img{i}.{ext}")
    img.save(p, quality=92) if ext == "jpg" else img.save(p)
    thumb_paths.append(p)


def thumbs_cold():
    shutil.rmtree(os.path.join(TMP, "cache"), ignore_errors=True)
    for p in thumb_paths:
        r = client.get(API + "/image-thumbnail", params={"path": p, "t": "x", "size": "512x512"})
        assert r.status_code == 200


def thumbs_warm():
    for p in thumb_paths:
        r = client.get(API + "/image-thumbnail", params={"path": p, "t": "x", "size": "512x512"})
        assert r.status_code == 200


bench(f"thumbnail cold x{N_THUMBS} (jpg+png 1216x1824)", thumbs_cold, repeat=3)
thumbs_warm()
bench(f"thumbnail warm x{N_THUMBS} (cache hit)", thumbs_warm)

# --------------------------------------------------------------- database
conn = DataBase.get_conn()
img_dir = os.path.join(TMP, "outputs", "db_images")
os.makedirs(img_dir)
words = [f"word{i}" for i in range(3000)]
rows = []
for i in range(N_IMAGES):
    p = os.path.join(img_dir, f"{i:06d}.png")
    open(p, "wb").close()
    prompt = " ".join(rnd.choice(words) for _ in range(40))
    exif = f"{prompt}\nNegative prompt: bad\nSteps: 20, Sampler: Euler a, Seed: {i}, Model: sdxl_{i % 7}"
    date = f"2026-{1 + i % 12:02d}-{1 + i % 28:02d} {i % 24:02d}:{i % 60:02d}:{(i * 7) % 60:02d}"
    rows.append((p, exif, 123456, date))
with conn:
    conn.executemany("INSERT INTO image(path, exif, size, date) VALUES (?,?,?,?)", rows)
    conn.executemany(
        "INSERT INTO tag(name, score, type, count) VALUES (?,?,?,?)",
        [(f"tag{i}", 0, "pos", 0) for i in range(N_TAGS)],
    )
    conn.executemany(
        "INSERT INTO tag(name, score, type, count) VALUES (?,?,?,?)",
        [(f"custom{i}", 0, "custom", 0) for i in range(20)],
    )
    tag_ids = [r[0] for r in conn.execute("SELECT id FROM tag WHERE type='pos'")]
    custom_ids = [r[0] for r in conn.execute("SELECT id FROM tag WHERE type='custom'")]
    # zipf-ish: low tag ids are much more common, like real prompts
    weights = [1 / (k + 1) for k in range(len(tag_ids))]
    it_rows = []
    for image_id in range(1, N_IMAGES + 1):
        chosen = set(rnd.choices(tag_ids, weights=weights, k=TAGS_PER_IMAGE))
        if image_id % 5 == 0:
            chosen.add(custom_ids[image_id % len(custom_ids)])
        it_rows.extend((image_id, t) for t in chosen)
    conn.executemany("INSERT OR IGNORE INTO image_tag(image_id, tag_id) VALUES (?,?)", it_rows)
conn.execute("ANALYZE")
print(f"db: {N_IMAGES} images, {len(it_rows)} image_tag rows", flush=True)

common, mid, rare = tag_ids[0], tag_ids[30], tag_ids[1500]
all_paths = [r[0] for r in rows]
sample_paths = rnd.sample(all_paths, 500)


def q(name, fn, repeat=5):
    bench(name, fn, repeat=repeat)


q("tags AND [common]", lambda: ImageTag.get_images_by_tags(conn, {"and": [common]}))
q("tags AND [common, mid]", lambda: ImageTag.get_images_by_tags(conn, {"and": [common, mid]}))
q("tags AND [rare]", lambda: ImageTag.get_images_by_tags(conn, {"and": [rare]}))
q("tags OR [mid, rare] NOT [common]", lambda: ImageTag.get_images_by_tags(conn, {"or": [mid, rare], "not": [common]}))
q("tags AND [common] in folder", lambda: ImageTag.get_images_by_tags(conn, {"and": [common]}, folder_paths=[img_dir]))
q("substring 'word42'", lambda: Image.find_by_substring(conn, "word42"))
q("substring 'word42' + and_tags [mid]", lambda: Image.find_by_substring(conn, "word42", and_tags=[mid]))
q("regexp 'word4[0-9] word1'", lambda: Image.find_by_substring(conn, "", regexp="word4[0-9] word1"), repeat=3)
q("batch_get_tags_by_path 500 paths (custom)", lambda: ImageTag.batch_get_tags_by_path(conn, sample_paths))
q("Tag.get_model_checkpoints", lambda: Tag.get_model_checkpoints(conn))

if args.json:
    with open(args.json, "w") as f:
        json.dump(results, f, indent=2)
DataBase.local.conn.close()
shutil.rmtree(TMP, ignore_errors=True)
