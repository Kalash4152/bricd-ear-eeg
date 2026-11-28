"""Publish changes from the owner's BRICD checkout without force-pushing."""
import hashlib
import os
import re
import tempfile
import zipfile
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "https://github.com/Kalash4152/bricd-ear-eeg.git"
# Discover new project files by path. Existing tracked files retain ordinary Git behavior.
NEW_FILES = [
    "README.md", "STATUS.md", "AGENTS.md", "LICENSE*", ".gitignore", ".gitattributes",
    ".python-version", "update-github.cmd", "scripts/*.py", "src/*.py", "tests/*.py",
    "results/verification/*.log", "results/verification/*.txt", "configs/*.json", "docs/*.md", "rtl/*.sv", "rtl/*.py", "rtl/*.tcl", "rtl/*.md",
    "results/*.csv", "results/*.json", "results/*.csv.gz", "figures/*.svg", "figures/*.md",
    "report/*.tex", "report/*.md", "report/BRICD_Overleaf_Draft.zip",
    "report/BRICD_Overleaf_Source.zip", "report/BRICD_Overleaf_Draft.pdf",
    "report/Kalash_Bheda_Submission.pdf", "report/figures/*.pdf", "report/figures/*.png",
    "report/figures/*.md", "report/figures/*.txt",
]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def refresh_report():
    report = ROOT / "report"
    source = report / "BRICD_Overleaf_Draft.tex"
    archive = source.with_suffix(".zip")
    proof = source.with_suffix(".pdf")
    inputs = {"main.tex": source.read_bytes()}
    for name in ("frequency_scan.pdf", "noise_window.pdf", "tracking_tradeoff.pdf",
                 "eeg_loss.pdf", "bitstream-vera-license.txt"):
        inputs["figures/" + name] = (report / "figures" / name).read_bytes()
    if archive.exists() and proof.exists():
        with zipfile.ZipFile(archive) as current:
            if set(current.namelist()) == set(inputs) and all(
                current.read(name) == data for name, data in inputs.items()
            ):
                return
    # Build and check in scratch before replacing the public review artifacts.
    with tempfile.TemporaryDirectory(dir=report) as directory:
        scratch = Path(directory)
        package = scratch / "draft.zip"
        with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as zipped:
            for name, data in inputs.items():
                target = scratch / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                zipped.writestr(name, data)
        subprocess.run(["tectonic", "--keep-logs", "main.tex"], cwd=scratch, check=True)
        result = subprocess.check_output(["pdfinfo", "main.pdf"], cwd=scratch, text=True)
        if not re.search(r"^Pages:\s+5\s*$", result, re.MULTILINE):
            raise SystemExit("The rebuilt report must have five pages. Review its pagination.")
        if re.search(r"Overfull|undefined references|Citation .+ undefined",
                     (scratch / "main.log").read_text(encoding="utf-8", errors="replace")):
            raise SystemExit("The rebuilt report has an overflow or unresolved reference.")
        doc = report / "README.md"
        guide = doc.read_text(encoding="utf-8")
        for asset, built in [(proof, scratch / "main.pdf"), (archive, package)]:
            digest = hashlib.sha256(built.read_bytes()).hexdigest()
            pattern = r"(\| `" + re.escape(asset.name) + r"` \| `)[0-9a-f]{64}(` \|)"
            guide, count = re.subn(pattern, lambda m: m[1] + digest + m[2], guide)
            if count != 1:
                raise SystemExit(f"Missing or ambiguous checksum in report/README.md for {asset.name}")
        (scratch / "main.pdf").replace(proof)
        package.replace(archive)
        doc.write_text(guide, encoding="utf-8")


def main():
    if git("branch", "--show-current").strip() != b"main":
        raise SystemExit("Switch to main before publishing the project.")
    urls = git("remote", "get-url", "--push", "--all", "origin").decode().splitlines()
    if urls != [REMOTE]:
        raise SystemExit(f"Expected a single origin push URL of {REMOTE}. Found {urls!r}.")
    if git("ls-files", "--unmerged"):
        raise SystemExit("Resolve the pending Git conflict before publishing.")
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, check=True)
    refresh_report()
    # Stage only discovered files so missing optional output paths are harmless.
    new = git("ls-files", "--others", "--exclude-standard", "-z", "--", *NEW_FILES)
    git("add", "-u", "--", ".")
    if new:
        subprocess.run(["git", "--literal-pathspecs", "add", "--pathspec-from-file=-",
                        "--pathspec-file-nul"], input=new, cwd=ROOT, check=True)
    staged = git("diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z")
    if staged:
        blocked = subprocess.run(["git", "check-ignore", "--no-index", "--stdin", "-z"],
                                 input=staged, stdout=subprocess.PIPE, cwd=ROOT)
        if blocked.returncode == 0:
            paths = blocked.stdout.decode(errors="replace").strip("\0").replace("\0", "\n")
            raise SystemExit("Private or ignored files are staged. Unstage them before publication:\n" + paths)
        if blocked.returncode != 1:
            blocked.check_returncode()
    if git("diff", "--cached", "--name-only"):
        git("diff", "--cached", "--check")
        # A clone can publish even before the owner sets a personal Git identity.
        env = os.environ.copy()
        for key, fallback in [("user.name", "BRICD project update"), ("user.email", "bricd-update@localhost")]:
            configured = subprocess.run(["git", "config", "--get", key], cwd=ROOT, capture_output=True)
            if configured.returncode == 1:
                field = "NAME" if key.endswith("name") else "EMAIL"
                for role in ("AUTHOR", "COMMITTER"):
                    env.setdefault(f"GIT_{role}_{field}", fallback)
            elif configured.returncode:
                configured.check_returncode()
        subprocess.run(["git", "commit", "-m", "Update BRICD project and review artifacts"], cwd=ROOT, env=env, check=True)
    subprocess.run(["git", "push", "--atomic", "--set-upstream", "origin", "main",
                    "refs/tags/bricd-stage9-review", "refs/tags/bricd-owner-review-v1"], cwd=ROOT, check=True)
    print("Published", git("rev-parse", "--short", "HEAD").decode().strip(), "to", REMOTE[:-4])


if __name__ == "__main__":
    try:
        main()
    except FileNotFoundError as exc:
        sys.exit(f"Required file or command unavailable: {exc.filename}")
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
