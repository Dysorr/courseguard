"""Build an allowlisted source-only export; never traverse runtime directories."""
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
FILES = [
    "README.md", "PROJECT_SPEC.md", "EXPORT_CHECKLIST.md", "THIRD_PARTY_NOTICES.md",
    ".env.example", ".gitignore", "pyproject.toml", "uv.lock", "requirements.txt",
    ".github/workflows/tests.yml",
    # Historical registration kept solely for the existing preview regression.
    "artifacts/courseguard-web/.replit-artifact/artifact.toml",
]


def main():
    paths = [ROOT / name for name in FILES]
    for directory in ("app", "tests", "docs"):
        paths.extend(p for p in (ROOT / directory).rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts
                     and p.suffix not in {".pyc", ".db", ".log"})
    paths.extend((ROOT / "scripts").glob("*.py"))
    paths.extend(ROOT.glob("LICENSE*"))
    output = ROOT / "generated-artifacts/courseguard-export.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(set(paths)):
            archive.write(path, "courseguard/" + path.relative_to(ROOT).as_posix())
    print(f"{output.relative_to(ROOT)}: {len(set(paths))} files")


if __name__ == "__main__":
    main()
