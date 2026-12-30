"""설치 파일을 만든다: python build.py  (requirements-build.lock과 Inno Setup 필요)"""

import os
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# 긴 프로젝트 경로에서는 Windows 경로 길이 제한에 걸려 짧은 곳에서 빌드한다.
BUILD = Path(os.environ.get("GAMETRANS_BUILD") or Path.home() / ".game-translation" / "build")
APP_NAME = "GameTranslation"
UNUSED_BINARIES = ("cudnn*.dll", "opencv_videoio_ffmpeg*.dll", "Qt6Network.dll", "qopensslbackend.dll",
                   "qschannelbackend.dll", "qcertonlybackend.dll")


def clean_environment():
    """빌드 PC의 PATH에 있는 다른 프로그램(JDK, Git 등)의 DLL이 섞이지 않게 한다."""
    windows = os.environ["SystemRoot"]
    paths = [Path(sys.executable).parent, Path(sys.base_prefix), Path(windows) / "System32", windows]
    return {**os.environ, "PATH": os.pathsep.join(map(str, paths))}


def find_iscc():
    candidates = [
        os.environ.get("ISCC"),
        Path.home() / ".game-translation" / "inno" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 7" / "ISCC.exe",
        Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    sys.exit("Inno Setup(ISCC.exe)을 찾지 못했습니다.")


def collect_licenses(target):
    """설치본에 들어가는 라이브러리의 라이선스 원문을 모은다."""
    names = [line.split("==")[0] for line in (ROOT / "requirements.lock").read_text("utf-8").splitlines()
             if "==" in line]
    summary = [(ROOT / "packaging" / "NOTICES.txt").read_text("utf-8"), "\n라이브러리 목록\n"]
    for name in names:
        if name == "av":
            continue
        distribution = metadata.distribution(name)
        info = distribution.metadata
        license_name = info.get("License-Expression") or (info.get("License") or "").split("\n")[0]
        summary.append(f"- {name} {distribution.version} {license_name}".rstrip())
        for entry in distribution.files or []:
            if entry.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "THIRDPARTY")):
                source = Path(distribution.locate_file(entry))
                if source.is_file():
                    # 이름이 같은 하위 라이선스가 본문을 덮지 않게 상대 경로를 유지한다.
                    destination = target / "licenses" / name / Path(*[part for part in entry.parts if part != ".."])
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, destination)
    shutil.copytree(ROOT / "packaging" / "licenses", target / "licenses", dirs_exist_ok=True)
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", target / "licenses" / "Python-and-bundled.txt")
    shutil.copyfile(ROOT / "packaging" / "EULA.txt", target / "EULA.txt")
    (target / "THIRD_PARTY_NOTICES.txt").write_text("\n".join(summary) + "\n", encoding="utf-8-sig")


def main():
    # 지정한 폴더를 통째로 지우지 않고 이 스크립트가 만든 하위 폴더만 지운다.
    for folder in ("dist", "work", "installer"):
        shutil.rmtree(BUILD / folder, ignore_errors=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--windowed", "--name", APP_NAME,
            "--distpath", str(BUILD / "dist"), "--workpath", str(BUILD / "work"),
            "--specpath", str(BUILD), "--paths", str(ROOT),
            "--collect-data", "rapidocr", "--collect-submodules", "rapidocr",
            "--collect-data", "faster_whisper",
            "--exclude-module", "av", "--exclude-module", "tkinter",
            "--exclude-module", "PySide6.QtNetwork",
            "--runtime-hook", str(ROOT / "packaging" / "hook_no_av.py"),
            str(ROOT / "launcher.py"),
        ],
        check=True,
        env=clean_environment(),
    )
    app_dir = BUILD / "dist" / APP_NAME
    for pattern in UNUSED_BINARIES:
        for binary in app_dir.rglob(pattern):
            binary.unlink()
    collect_licenses(app_dir)
    subprocess.run(
        [find_iscc(), f"/DAppDir={app_dir}", f"/DOutputDir={BUILD / 'installer'}",
         str(ROOT / "packaging" / "installer.iss")],
        check=True,
    )
    print("설치 파일:", BUILD / "installer")


if __name__ == "__main__":
    main()
