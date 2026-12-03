"""Build, photograph and render the Birling Sunset Cut from a checkout."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from inputs import ROOT, missing

MASTER = ROOT / "Seven Sisters.blend"
EDIT = ROOT / "film/The Chalk Coast - Extended.blend"
VIEWS = {
    "01": "Channel daylight",
    "10": "last light",
    "14": "passing shower",
    "12": "last light",
}

def blender(project, script, *args, env=None):
    binary = os.environ.get("BLENDER") or shutil.which("blender")
    if not binary and os.name == "nt":
        binary = str(Path(os.environ["ProgramFiles"]) / "Blender Foundation/Blender 5.2/blender.exe")
    if not binary:
        raise SystemExit("Set BLENDER to the Blender 5.2 executable.")
    command = [binary, "-b", "--factory-startup"]
    if project:
        if not project.is_file():
            raise SystemExit(f"Build the project first: {project.name}")
        command.append(str(project))
    command.extend(["--python-exit-code", "20", "-P", str(ROOT / script)])
    if args:
        command.extend(["--", *args])
    subprocess.run(command, cwd=ROOT, env=env, check=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("build", help="Build both editable .blend files from source")
    sub.add_parser("edit", help="Rebuild the film timeline from the existing master")
    for action in ("preview", "stills"):
        photo = sub.add_parser(action)
        photo.add_argument("cameras", nargs="*", metavar="ID")
    film = sub.add_parser("frames", help="Render one shot or the whole timeline as RGB16 frames")
    film.add_argument("--shot", choices=("09","11","10","14","06","12"))
    film.add_argument("--frame", type=int, help="One shot-local frame, starting at 1")
    args = parser.parse_args()
    if args.action == "build":
        bad = missing()
        if bad:
            raise SystemExit("Run python tools/inputs.py to install or repair the input package.")
        blender(None, "make_scene.py", env={k:v for k,v in os.environ.items() if k not in ("SS_SCOUT","SS_OUTPUT")})
    if args.action in ("edit", "build"):
        blender(MASTER, "work/extended/build_project.py")
    elif args.action in ("preview", "stills"):
        full = args.action == "stills"
        cameras = args.cameras or (list(VIEWS) if full else ["01"])
        unknown = set(cameras) - VIEWS.keys()
        if unknown:
            parser.error("Choose cameras 01, 10, 14 or 12")
        for camera in cameras:
            settings = {k:v for k,v in os.environ.items() if not k.startswith("SS_") or k == "SS_DEVICE"}
            settings.update(SS_WIDTH="3840" if full else "640", SS_SAMPLES="108" if full else "6",
                            SS_THRESHOLD=".019" if full else ".09", SS_FORMAT="PNG", SS_DEPTH="16",
                            SS_SCENE="Seven Sisters | " + VIEWS[camera], SS_CAMERAS=camera,
                            SS_OUTDIR=str(ROOT / ("renders" if full else "outputs/preview")))
            blender(MASTER, "work/shoot.py", env=settings)
    elif args.action == "frames":
        if args.frame is not None and not args.shot:
            parser.error("--frame requires --shot")
        shots = [args.shot] if args.shot else ["09","11","10","14","06","12"]
        for shot in shots:
            extra = [] if args.frame is None else [str(args.frame)]
            blender(EDIT, "tools/shot.py", shot, *extra)

if __name__ == "__main__":
    main()
