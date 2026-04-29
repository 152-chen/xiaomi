import io
import json
import os
import shutil
import time
import urllib.error
import urllib.request
import zipfile

BASE_DIR = r"D:/新建文件夹/主从博弈的综合能源系统调度/external_repos/user_selected_repos"
OWNER = "152-chen"
REPOS = ["huawei_solar_hems", "sht-hems3", "hesm2", "hems1"]
MAX_RETRY = 4


def http_get(url: str, timeout: int = 180) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def get_default_branch(repo: str) -> str:
    url = f"https://api.github.com/repos/{OWNER}/{repo}"
    data = json.loads(http_get(url).decode("utf-8", errors="replace"))
    branch = data.get("default_branch")
    if isinstance(branch, str) and branch:
        return branch
    return "main"


def download_zip_with_retry(repo: str, branch: str) -> bytes:
    candidates = [branch]
    if branch != "main":
        candidates.append("main")
    if branch != "master":
        candidates.append("master")

    last_error = None
    for branch_name in candidates:
        zip_url = f"https://codeload.github.com/{OWNER}/{repo}/zip/refs/heads/{branch_name}"
        for attempt in range(1, MAX_RETRY + 1):
            try:
                print(f"[DOWNLOAD] {repo} branch={branch_name} attempt={attempt}", flush=True)
                payload = http_get(zip_url)
                with zipfile.ZipFile(io.BytesIO(payload)) as zf:
                    if zf.testzip() is not None:
                        raise zipfile.BadZipFile("CRC check failed")
                return payload
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                wait_s = min(5 * attempt, 15)
                print(f"[RETRY] {repo} branch={branch_name} err={exc} wait={wait_s}s", flush=True)
                time.sleep(wait_s)

    raise RuntimeError(f"Failed to download valid zip for {repo}: {last_error}")


def extract_repo(repo: str, payload: bytes) -> None:
    repo_dir = os.path.join(BASE_DIR, repo)
    tmp_dir = os.path.join(BASE_DIR, f"_tmp_{repo}")

    if os.path.exists(tmp_dir):
        shutil.rmtree(tmp_dir, ignore_errors=True)
    if os.path.exists(repo_dir):
        shutil.rmtree(repo_dir, ignore_errors=True)

    os.makedirs(tmp_dir, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        zf.extractall(tmp_dir)

    children = [d for d in os.listdir(tmp_dir) if os.path.isdir(os.path.join(tmp_dir, d))]
    if not children:
        raise RuntimeError(f"No extracted root folder found for {repo}")

    src = os.path.join(tmp_dir, children[0])
    shutil.move(src, repo_dir)
    shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> None:
    os.makedirs(BASE_DIR, exist_ok=True)
    for repo in REPOS:
        print(f"\n[START] {repo}", flush=True)
        branch = get_default_branch(repo)
        payload = download_zip_with_retry(repo, branch)
        extract_repo(repo, payload)
        top_entries = os.listdir(os.path.join(BASE_DIR, repo))[:8]
        print(f"[OK] {repo} top={top_entries}", flush=True)

    print("\nDONE", flush=True)


if __name__ == "__main__":
    main()
