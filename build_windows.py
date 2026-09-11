"""Build and smoke-test the single-file Windows pDrop executable."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from version import __version__


ROOT = Path(__file__).resolve().parent


def run(*args, **kwargs):
    return subprocess.run(list(args), check=True, cwd=ROOT, **kwargs)


def collect_notices(destination: Path):
    """Collect dependency license/provenance data for embedding in the EXE."""
    notice_dir = destination / "third-party"
    notice_dir.mkdir(parents=True)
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
        records.append({key: record.get(key) for key in
                        ("name", "version", "build", "license", "url", "sha256")})
    if not records:
        raise RuntimeError("Build inside the Conda environment so third-party notices can be collected.")
    (notice_dir / "packages.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    return notice_dir


def write_version_resource(path: Path) -> None:
    """Create Windows file metadata for the generated executable."""
    numbers = [int(part) for part in __version__.split(".")]
    while len(numbers) < 4:
        numbers.append(0)
    version_tuple = tuple(numbers[:4])
    dotted = ".".join(str(number) for number in version_tuple)
    path.write_text(
        f"""VSVersionInfo(\n"
        f"  ffi=FixedFileInfo(filevers={version_tuple}, prodvers={version_tuple}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),\n"
        f"  kids=[StringFileInfo([StringTable('040904B0', [\n"
        f"    StringStruct('CompanyName', 'ED-System-Labs'),\n"
        f"    StringStruct('FileDescription', 'pDrop video and audio downloader'),\n"
        f"    StringStruct('FileVersion', '{dotted}'),\n"
        f"    StringStruct('InternalName', 'pDrop'),\n"
        f"    StringStruct('OriginalFilename', 'pDrop.exe'),\n"
        f"    StringStruct('ProductName', 'pDrop'),\n"
        f"    StringStruct('ProductVersion', '{__version__}'),\n"
        f"  ])])], VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n""",
        encoding="utf-8",
    )


def main():
    if sys.platform != "win32":
        raise SystemExit("Windows executables must be built on Windows (or use the manual GitHub workflow).")
    if not (Path(sys.prefix) / "conda-meta").is_dir():
        raise SystemExit("Activate the pdrop Conda environment before building.")

    executables = {}
    for name in ("ffmpeg", "ffprobe", "deno"):
        location = shutil.which(name)
        if not location:
            raise SystemExit(f"Missing {name}. Install requirements/conda-requirements.yml first.")
        path = Path(location).resolve()
        if not path.is_relative_to(Path(sys.prefix).resolve()):
            raise SystemExit(f"{name} must come from the active Conda environment, not {path}.")
        executables[name] = path

    metadata = ROOT / "build" / "release-metadata"
    shutil.rmtree(metadata, ignore_errors=True)
    metadata.mkdir(parents=True)
    notices = collect_notices(metadata)
    version_resource = metadata / "windows-version.txt"
    write_version_resource(version_resource)

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "pDrop",
        "--version-file", str(version_resource),
        "--collect-submodules", "yt_dlp",
        "--collect-data", "yt_dlp",
        "--collect-submodules", "yt_dlp_ejs",
        "--collect-data", "yt_dlp_ejs",
        "--copy-metadata", "yt-dlp",
        "--copy-metadata", "yt-dlp-ejs",
        "--add-data", f"{ROOT / 'LICENSE'}:.",
        "--add-data", f"{ROOT / 'THIRD_PARTY_NOTICES.md'}:.",
        "--add-data", f"{notices}:third-party",
    ]

    # PyInstaller embeds these tools and their required DLLs inside pDrop.exe.
    # At runtime --onefile extracts them to its private temporary directory,
    # so users only download, move, and launch one visible executable.
    for path in executables.values():
        command.extend(["--add-binary", f"{path}:."])

    command.append("pDrop.py")
    run(*command)

    executable = ROOT / "dist" / "pDrop.exe"
    if not executable.is_file():
        raise RuntimeError("PyInstaller did not create dist/pDrop.exe.")

    clean_env = dict(os.environ)
    clean_env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
    clean_env.pop("PYTHONPATH", None)
    clean_env.pop("PYTHONHOME", None)
    with TemporaryDirectory() as temporary:
        report = Path(temporary) / "build-check.json"
        run(str(executable), "--self-test", str(report), env=clean_env, timeout=180)
        result = json.loads(report.read_text(encoding="utf-8"))
        if not result.get("ok"):
            raise RuntimeError(f"Packaged app check failed: {result}")

    commit = run("git", "rev-parse", "HEAD", capture_output=True, text=True).stdout.strip()
    print(f"Validated pDrop {__version__} from commit {commit}")

    release = ROOT / "release"
    shutil.rmtree(release, ignore_errors=True)
    release.mkdir()
    shutil.copy2(executable, release / "pDrop.exe")
    print(f"Created {release / 'pDrop.exe'}")


if __name__ == "__main__":
    main()
