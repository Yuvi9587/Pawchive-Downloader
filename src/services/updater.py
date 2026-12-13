import os
import re
import shutil
import sys
import zipfile
import requests
from packaging.version import parse as parse_version
from PySide6.QtCore import QThread, Signal
from ..config.remote_config import remote_config

GITHUB_REPO_URL = remote_config.get(
    "app_resources.github_releases_api_url",
    "https://api.github.com/repos/Yuvi9587/Pawchive-Downloader/releases/latest",
)
EXE_NAME = remote_config.get("app_resources.exe_name", "Pawchive.Downloader.exe")


def _extract_version_str(raw_version: str) -> str:
    """
    Normalizes release tags like 'v2.1.0', 'pawchive-v2.0.0', or '2.1.0-beta1'
    into a PEP 440 parseable version string.
    """
    text = str(raw_version or "").strip()
    m = re.search(r"(\d+(?:\.\d+)+(?:[a-zA-Z0-9._-]*)?)", text)
    if m:
        return m.group(1)
    return text.lstrip("vV")


def _select_release_asset(assets: list, preferred_exe_name: str):
    """
    Picks the direct .exe asset from GitHub release assets (preferring preferred_exe_name),
    falling back to a .zip asset only if no .exe asset is present.
    """
    if not isinstance(assets, list):
        return None

    preferred_norm = re.sub(r"[\s._-]+", "", (preferred_exe_name or "").lower())
    exe_candidates = []
    zip_candidates = []

    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = (asset.get("name") or "").strip()
        url = (asset.get("browser_download_url") or "").strip()
        if not name or not url:
            continue
        low = name.lower()
        if low.endswith(".exe"):
            if low in ("yt-dlp.exe", "ffmpeg.exe"):
                continue
            if preferred_norm and re.sub(r"[\s._-]+", "", low) == preferred_norm:
                return url
            exe_candidates.append(url)
        elif low.endswith(".zip"):
            zip_candidates.append(url)

    if exe_candidates:
        return exe_candidates[0]
    if zip_candidates:
        return zip_candidates[0]
    return None


def _launch_exe_replace_script(new_exe_path: str, app_path: str, title: str = "Update Complete!"):
    """Writes and launches a self-deleting Windows batch script to swap sys.executable."""
    app_dir = os.path.dirname(app_path)
    updater_script_path = os.path.join(app_dir, "updater.bat")
    pid_file_path = os.path.join(app_dir, "updater.pid")

    with open(pid_file_path, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))

    script_content = rf"""@echo off
SETLOCAL EnableDelayedExpansion

echo.
echo Reading process information...
set /p PID=<"{pid_file_path}"

echo Closing the old application (PID: %PID%)...
taskkill /F /PID %PID% >nul 2>&1

echo Waiting for executable to unlock...
timeout /t 2 /nobreak > nul

echo Replacing application executable...
set /a RETRIES=0
:retry_move
move /Y "{new_exe_path}" "{app_path}" >nul 2>&1
if errorlevel 1 (
    set /a RETRIES+=1
    if !RETRIES! LEQ 5 (
        timeout /t 1 /nobreak > nul
        goto retry_move
    )
    echo Failed to replace "{app_path}". Please close the app manually and try again.
    pause
    goto cleanup
)

echo.
echo ============================================================
echo      {title}
echo ============================================================
echo.
timeout /t 2 > nul

echo Starting updated application...
start "" "{app_path}"

:cleanup
if exist "{pid_file_path}" del /F /Q "{pid_file_path}"
del "%~f0"
ENDLOCAL
"""
    with open(updater_script_path, "w", encoding="utf-8") as f:
        f.write(script_content)

    os.startfile(updater_script_path)


class UpdateChecker(QThread):
    """Checks for a new version on GitHub in a background thread."""
    update_available = Signal(str, str)
    up_to_date = Signal(str)
    update_error = Signal(str)

    def __init__(self, current_version):
        super().__init__()
        self.current_version_str = _extract_version_str(current_version)

    def run(self):
        try:
            github_url = remote_config.get("app_resources.github_releases_api_url", GITHUB_REPO_URL)
            response = requests.get(github_url, timeout=15)
            response.raise_for_status()
            data = response.json()

            latest_version_str = _extract_version_str(data.get('tag_name', ''))
            current_version = parse_version(self.current_version_str)
            latest_version = parse_version(latest_version_str)

            if latest_version > current_version:
                preferred_exe = remote_config.get("app_resources.exe_name", EXE_NAME)
                asset_url = _select_release_asset(data.get('assets', []), preferred_exe)
                if asset_url:
                    self.update_available.emit(latest_version_str, asset_url)
                    return
                self.update_error.emit("Update found, but no '.exe' release asset was found.")
            else:
                self.up_to_date.emit("You are on the latest version.")

        except requests.exceptions.RequestException as e:
            self.update_error.emit(f"Network error: {e}")
        except Exception as e:
            self.update_error.emit(f"An error occurred: {e}")


class UpdateDownloader(QThread):
    """
    Downloads the new executable (or zip fallback), verifies it, and runs an updater
    script that closes the old process, replaces the .exe, and relaunches it.
    """
    download_finished = Signal()
    download_error = Signal(str)

    def __init__(self, download_url, parent_app):
        super().__init__()
        self.download_url = download_url
        self.parent_app = parent_app

    def _download_and_replace_exe(self, app_path: str, app_dir: str):
        new_exe_path = os.path.join(app_dir, "update_new.exe")
        part_exe_path = new_exe_path + ".part"

        with requests.get(self.download_url, stream=True, timeout=300, allow_redirects=True) as r:
            r.raise_for_status()
            with open(part_exe_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)

        if not os.path.exists(part_exe_path) or os.path.getsize(part_exe_path) < 2:
            raise RuntimeError("Downloaded executable is empty.")

        with open(part_exe_path, 'rb') as f:
            magic = f.read(2)
        if magic != b'MZ':
            try:
                os.remove(part_exe_path)
            except OSError:
                pass
            raise RuntimeError("Downloaded file is not a valid Windows executable (.exe).")

        os.replace(part_exe_path, new_exe_path)
        _launch_exe_replace_script(new_exe_path, app_path, title="Update Complete!")

    def _download_and_extract_zip(self, app_path: str, app_dir: str):
        zip_path = os.path.join(app_dir, "update.zip")
        extract_dir = os.path.join(app_dir, "update_extracted")
        updater_script_path = os.path.join(app_dir, "updater.bat")
        pid_file_path = os.path.join(app_dir, "updater.pid")

        with requests.get(self.download_url, stream=True, timeout=300, allow_redirects=True) as r:
            r.raise_for_status()
            with open(zip_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)

        if os.path.exists(extract_dir):
            shutil.rmtree(extract_dir)
        os.makedirs(extract_dir, exist_ok=True)

        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)

        update_source_dir = extract_dir
        for root, dirs, files in os.walk(extract_dir):
            if '_internal' in dirs:
                update_source_dir = root
                break

        with open(pid_file_path, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))

        script_content = rf"""@echo off
SETLOCAL EnableDelayedExpansion

echo.
echo Reading process information...
set /p PID=<"{pid_file_path}"

echo Closing the old application (PID: %PID%)...
taskkill /F /PID %PID% >nul 2>&1

echo Waiting for files to unlock...
timeout /t 2 /nobreak > nul

echo Replacing application files...
if exist "{app_dir}\_internal" rmdir /S /Q "{app_dir}\_internal"
del /F /Q "{app_dir}\*.exe"
xcopy /E /Y /I "{update_source_dir}\*" "{app_dir}\"

set "NEW_EXE="
for %%F in ("{app_dir}\*.exe") do (
    if /I not "%%~nxF"=="yt-dlp.exe" if /I not "%%~nxF"=="ffmpeg.exe" (
        set "NEW_EXE=%%~nxF"
    )
)

echo.
echo ============================================================
echo      Update Complete!
echo ============================================================
echo.
timeout /t 2 > nul

echo Cleaning up helper files...
rmdir /S /Q "{extract_dir}"
del /F /Q "{zip_path}"
del /F /Q "{pid_file_path}"

if defined NEW_EXE (
    echo Starting !NEW_EXE!...
    start "" "{app_dir}\!NEW_EXE!"
) else (
    echo Could not find the new executable to start automatically.
    pause
)

del "%~f0"
ENDLOCAL
"""
        with open(updater_script_path, "w", encoding="utf-8") as f:
            f.write(script_content)

        os.startfile(updater_script_path)

    def run(self):
        try:
            if not getattr(sys, 'frozen', False):
                self.download_error.emit("Self-update only works in the packaged (.exe) build.")
                return

            app_path = sys.executable
            app_dir = os.path.dirname(app_path)
            url_path = (self.download_url or "").split("?")[0].lower()

            if url_path.endswith(".zip"):
                self._download_and_extract_zip(app_path, app_dir)
            else:
                self._download_and_replace_exe(app_path, app_dir)

            self.download_finished.emit()

        except Exception as e:
            self.download_error.emit(f"Failed to download or run updater: {e}")


# --- Patch Updater System ---
PATCH_JSON_URL = remote_config.get(
    "app_resources.patch_json_url",
    "https://huggingface.co/Yuvi9587/Kemono-Downloader-Patches/raw/main/patch.json",
)


class PatchUpdateChecker(QThread):
    """Checks for a lightweight EXE patch update on Hugging Face."""
    patch_available = Signal(str, str)
    up_to_date = Signal()

    def __init__(self, current_version):
        super().__init__()
        self.current_version_str = _extract_version_str(current_version)

    def run(self):
        try:
            patch_url = remote_config.get("app_resources.patch_json_url", PATCH_JSON_URL)
            response = requests.get(patch_url, timeout=10)
            response.raise_for_status()
            data = response.json()

            patch_version_str = _extract_version_str(data.get('version', ''))
            download_url = data.get('download_url', '')

            if not patch_version_str or not download_url:
                return

            current_v = parse_version(self.current_version_str)
            patch_v = parse_version(patch_version_str)

            if patch_v > current_v:
                self.patch_available.emit(patch_version_str, download_url)
            else:
                self.up_to_date.emit()
        except Exception:
            pass  # Silent failure for background check


class PatchDownloader(QThread):
    """Downloads a raw .exe patch and swaps it with the current one."""
    download_finished = Signal()
    download_error = Signal(str)

    def __init__(self, download_url):
        super().__init__()
        self.download_url = download_url

    def run(self):
        try:
            if not getattr(sys, 'frozen', False):
                self.download_error.emit("Patch self-update only works in the packaged (.exe) build.")
                return

            app_path = sys.executable
            app_dir = os.path.dirname(app_path)
            new_exe_path = os.path.join(app_dir, "update_patch.exe")

            with requests.get(self.download_url, stream=True, timeout=300, allow_redirects=True) as r:
                r.raise_for_status()
                with open(new_exe_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=65536):
                        if chunk:
                            f.write(chunk)

            with open(new_exe_path, 'rb') as f:
                if f.read(2) != b'MZ':
                    try:
                        os.remove(new_exe_path)
                    except OSError:
                        pass
                    raise RuntimeError("Downloaded patch is not a valid Windows executable (.exe).")

            _launch_exe_replace_script(new_exe_path, app_path, title="Patch Update Complete!")
            self.download_finished.emit()

        except Exception as e:
            self.download_error.emit(f"Failed to download or run patch updater: {e}")
