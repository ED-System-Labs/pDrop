"""Build and smoke-test the Windows portable folder from the Conda environment."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from version import __version__


ROOT = Path(__file__).resolve().parent


def run(*args, **kwargs):
    return subprocess.run(list(args), check=True, cwd=ROOT, **kwargs)


def collect_notices(destination: Path):
    """Preserve installed Conda package licenses and recipe/provenance metadata."""
    notice_dir = destination / "third-party"
    notice_dir.mkdir()
    records = []
    for meta in sorted((Path(sys.prefix) / "conda-meta").glob("*.json")):
        record = json.loads(meta.read_text(encoding="utf-8"))
        package_dir = Path(record.get("link", {}).get("source", ""))
        info = package_dir / "info"
        target = notice_dir / meta.stem
        target.mkdir()
        shutil.copy2(meta, target / "package.json")
        for name in ("licenses", "recipe"):
            source = info / name
            if source.is_dir():
                shutil.copytree(source, target / name)
        about = info / "about.json"
        if about.is_file():
            shutil.copy2(about, target / "about.json")
        records.append({key: record.get(key) for key in ("name", "version", "build", "license", "url", "sha256")})
    if not records:
        raise RuntimeError("Build inside the Conda environment so third-party notices can be collected.")
    (notice_dir / "packages.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


def main():
    if sys.platform != "win32":
        raise SystemExit("Windows executables must be built on Windows (or use the manual GitHub workflow).")
    if not (Path(sys.prefix) / "conda-meta").is_dir():
        raise SystemExit("Activate the pdrop Conda environment before building.")
    executables = {}
    for name in ("ffmpeg", "ffprobe", "deno"):
        location = shutil.which(name)
        if not location:
            raise SystemExit(f"Missing {name}. Install environment.yml first.")
        path = Path(location).resolve()
        if not path.is_relative_to(Path(sys.prefix).resolve()):
            raise SystemExit(f"{name} must come from the active Conda environment, not {path}.")
        executables[name] = path

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", "pDrop",
        "--collect-submodules", "yt_dlp",
        "--collect-data", "yt_dlp",
        "--collect-submodules", "yt_dlp_ejs",
        "--collect-data", "yt_dlp_ejs",
        "--copy-metadata", "yt-dlp",
        "--copy-metadata", "yt-dlp-ejs",
    ]

    # Let PyInstaller analyze the tools' required DLL dependencies.
    # Place the tools together in the bundle's internal directory.
    for path in executables.values():
        command.extend(["--add-binary", f"{path}:."])

    command.append("app.py")
    run(*command)

    bundle = ROOT / "dist" / "pDrop"

    for filename in ("LICENSE", "README.md", "requirements.txt"):
        shutil.copy2(ROOT / filename, bundle / filename)
    collect_notices(bundle)

    # The EXE must work with no Conda tools on PATH. The app checks Tk, all
    # extractors, EJS imports, FFmpeg/ffprobe and Deno before we make the ZIP.
    clean_env = dict(os.environ)
    clean_env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    clean_env.pop("PYTHONPATH", None)
    clean_env.pop("PYTHONHOME", None)
    report = bundle / "build-check.json"
    run(str(bundle / "pDrop.exe"), "--self-test", str(report), env=clean_env, timeout=120)
    result = json.loads(report.read_text(encoding="utf-8"))
    if not result.get("ok"):
        raise RuntimeError(f"Packaged app check failed: {result}")
    commit = run("git", "rev-parse", "HEAD", capture_output=True, text=True).stdout.strip()
    manifest = {"version": __version__, "commit": commit, "python": sys.version}
    (bundle / "build-info.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    release = ROOT / "release"
    release.mkdir(exist_ok=True)
    archive = Path(shutil.make_archive(str(release / f"pDrop-{__version__}-windows-x64"),
                                       "zip", root_dir=bundle.parent, base_dir=bundle.name))
    with archive.open("rb") as handle:
        checksum = hashlib.file_digest(handle, "sha256").hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{checksum}  {archive.name}\n", encoding="utf-8")
    print(f"Created {archive}")


if __name__ == "__main__":
    main()
