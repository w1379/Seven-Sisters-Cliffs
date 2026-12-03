"""Fetch the edition's prepared geographic, material and audio inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads(Path(__file__).with_name("inputs.json").read_text(encoding="utf8"))
URL = "https://github.com/w1379/Seven-Sisters-Cliffs/releases/download/v1.0.0/" + MANIFEST["bundle"]

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def missing():
    return [name for name, expected in MANIFEST["files"].items()
            if not (ROOT / name).is_file() or sha(ROOT / name) != expected]

def prepare(archive=None):
    needed = missing()
    if not needed:
        print("All 28 production inputs verified.")
        return
    with TemporaryDirectory(dir=ROOT) as directory:
        scratch = Path(directory)
        if archive is None:
            archive = scratch / MANIFEST["bundle"]
            print("Downloading the 144 MiB input package ...", flush=True)
            with urlopen(Request(URL, headers={"User-Agent": "SevenSisters-build/1"}), timeout=120) as response:
                with archive.open("wb") as stream:
                    shutil.copyfileobj(response, stream)
        if sha(archive) != MANIFEST["sha256"]:
            raise ValueError("The input ZIP does not match tools/inputs.json")
        with ZipFile(archive) as z:
            if set(z.namelist()) != set(MANIFEST["files"]) | {"THIRD_PARTY.md"}:
                raise ValueError("Unexpected archive contents")
            for name in needed:
                dest = ROOT / name
                temp = scratch / "input"
                with z.open(name) as src, temp.open("wb") as stream:
                    shutil.copyfileobj(src, stream)
                if sha(temp) != MANIFEST["files"][name]:
                    raise ValueError(f"Invalid input: {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(temp, dest)
    print("Verified and installed", len(needed), "files.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use a previously downloaded input ZIP")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        bad = missing()
        if bad:
            raise SystemExit("Missing or modified inputs:\n" + "\n".join(bad))
        print("All production inputs match.")
    else:
        prepare(args.archive)
