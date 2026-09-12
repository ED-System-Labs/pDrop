"""Build and smoke-test the lightweight single-file Windows pDrop executable."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import zipfile

from version import __version__

ROOT = Path(__file__).resolve().parent
QUICKJS_VERSION = "2026-06-04"
QUICKJS_URL = (
    "https://bellard.org/quickjs/binary_releases/"
    f"quickjs-win-x86_64-{QUICKJS_VERSION}.zip"
)


def run(*args, **kwargs):
    return subprocess.run(list(args), check=True, cwd=ROOT, **kwargs)


def write_version_resource(path: Path) -> None:
    """Create Windows file metadata for the generated executable."""
    numbers = [int(part) for part in __version__.split(".")]
    while len(numbers) < 4:
        numbers.append(0)
    version_tuple = tuple(numbers[:4])
    dotted = ".".join(str(number) for number in version_tuple)
    path.write_text(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={version_tuple}, prodvers={version_tuple}, mask=0x3f,
    flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'ED-System-Labs'),
    StringStruct('FileDescription', 'pDrop video and audio downloader'),
    StringStruct('FileVersion', '{dotted}'),
    StringStruct('InternalName', 'pDrop'),
    StringStruct('OriginalFilename', 'pDrop.exe'),
    StringStruct('ProductName', 'pDrop'),
    StringStruct('ProductVersion', '{__version__}')
  ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])]
)
""", encoding="utf-8")


def get_quickjs(destination: Path) -> Path:
    """Fetch the pinned tiny QuickJS runtime used only by the packaged EXE."""
    destination.mkdir(parents=True, exist_ok=True)
    executable = destination / "qjs.exe"
    if executable.is_file():
        return executable

    archive = destination / "quickjs.zip"
    request = Request(QUICKJS_URL, headers={"User-Agent": "pDrop-build"})
    with urlopen(request, timeout=60) as response, archive.open("wb") as output:
        shutil.copyfileobj(response, output)
    with zipfile.ZipFile(archive) as bundle:
        member = next((name for name in bundle.namelist()
                       if Path(name).name.lower() == "qjs.exe"), None)
        if not member:
            raise RuntimeError("QuickJS archive did not contain qjs.exe.")
        with bundle.open(member) as source, executable.open("wb") as output:
            shutil.copyfileobj(source, output)
    archive.unlink(missing_ok=True)

    # qjs -h prints help but can return exit status 1. Execute a harmless
    # JavaScript expression instead so validation tests actual interpreter use.
    run(str(executable), "-e", "1 + 1", capture_output=True, text=True, timeout=30)
    return executable


def main():
    if sys.platform != "win32":
        raise SystemExit("Windows executables must be built on Windows (or use GitHub Actions).")
    if not (Path(sys.prefix) / "conda-meta").is_dir():
        raise SystemExit("Activate the pdrop Conda environment before building.")

    tools = {}
    for name in ("ffmpeg", "ffprobe"):
        location = shutil.which(name)
        if not location:
            raise SystemExit(
                f"Missing {name}. Install requirements/conda-requirements.yml first."
            )
        path = Path(location).resolve()
        if not path.is_relative_to(Path(sys.prefix).resolve()):
            raise SystemExit(f"{name} must come from the active Conda environment, not {path}.")
        tools[name] = path

    icon = ROOT / "assets" / "pDrop.ico"
    if not icon.is_file():
        raise SystemExit(f"Missing application icon: {icon}")

    metadata = ROOT / "build" / "release-metadata"
    shutil.rmtree(metadata, ignore_errors=True)
    metadata.mkdir(parents=True)
    version_resource = metadata / "windows-version.txt"
    write_version_resource(version_resource)
    tools["qjs"] = get_quickjs(ROOT / "build" / "vendor" / "quickjs")

    command = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--optimize", "2",
        "--name", "pDrop",
        "--icon", str(icon),
        "--version-file", str(version_resource),
        "--collect-submodules", "yt_dlp",
        "--collect-data", "yt_dlp",
        "--collect-submodules", "yt_dlp_ejs",
        "--collect-data", "yt_dlp_ejs",
        "--copy-metadata", "yt-dlp",
        "--copy-metadata", "yt-dlp-ejs",
        "--exclude-module", "unittest",
        "--exclude-module", "doctest",
        "--exclude-module", "pydoc",
        "--exclude-module", "tkinter.test",
        "--add-data", f"{ROOT / 'LICENSE'}:.",
        "--add-data", f"{icon}:assets",
    ]

    third_party_notices = ROOT / "THIRD_PARTY_NOTICES.md"
    if third_party_notices.is_file():
        command.extend(["--add-data", f"{third_party_notices}:."])

    for path in tools.values():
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

    release = ROOT / "release"
    shutil.rmtree(release, ignore_errors=True)
    release.mkdir()
    shutil.copy2(executable, release / "pDrop.exe")
    size_mb = executable.stat().st_size / (1024 * 1024)
    commit = run("git", "rev-parse", "HEAD", capture_output=True, text=True).stdout.strip()
    print(f"Validated pDrop {__version__} from {commit}")
    print(f"Created {release / 'pDrop.exe'} ({size_mb:.1f} MiB)")


if __name__ == "__main__":
    main()
