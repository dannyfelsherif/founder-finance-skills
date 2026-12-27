"""Copy shared/books.py into every skill. Run it after editing the shared file."""
import pathlib
import shutil

root = pathlib.Path(__file__).resolve().parent.parent
for folder in sorted((root / "skills").iterdir()):
    if (folder / "SKILL.md").exists():
        shutil.copyfile(root / "shared" / "books.py", folder / "scripts" / "books.py")
        print("copied to", folder.name)
