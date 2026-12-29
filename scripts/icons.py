"""Find the icon of a product in the icon repositories of the owner, and copy an official one to docs/images/brands/.

It reads the repositories cloned next to this one and changes nothing in them:
sap_pptx_template and gcp-pptx-template hold the official files of SAP and Google Cloud, and iconatlas catalogs every other library.

Usage: python scripts/icons.py find "hana cloud"
       python scripts/icons.py add sap-hana-cloud
"""
import argparse
import hashlib
import json
import subprocess
import sys
import unicodedata
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs" / "images"
# Folder of each template and the source of brands.yml its official icons belong to. Its community and legacy icons stay out.
TEMPLATES = {"sap_pptx_template": "sap", "gcp-pptx-template": "google-cloud"}
OFFICIAL = ("core_icons", "category_icons")


class IconError(ValueError):
    """An icon that cannot be found or copied."""


def plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower().replace("-", " "))
    return "".join(c for c in text if not unicodedata.combining(c))


def matches(words: str, *texts: str) -> bool:
    where = plain(" ".join(texts))
    return all(word in where for word in plain(words).split())


def templates(home: Path) -> dict[str, dict]:
    """The official icons of the two templates, by id."""
    found = {}
    for folder, source in TEMPLATES.items():
        catalog = home / folder / "assets" / "icons" / "catalog.json"
        if not catalog.is_file():
            continue
        data = json.loads(catalog.read_text(encoding="utf-8"))
        for icon in (icon for group in OFFICIAL for icon in data.get(group, [])):
            found[icon["id"]] = {**icon, "folder": folder, "source": source}
    return found


def atlas(home: Path, words: str) -> list[dict]:
    """The icons of iconatlas that match, once per library."""
    catalog = home / "iconatlas" / "public" / "catalog" / "icons.json"
    if not catalog.is_file():
        return []
    data = json.loads(catalog.read_text(encoding="utf-8"))
    found, seen = [], set()
    for row in data["icons"]:
        icon = dict(zip(data["fields"], row))
        name, title = str(icon["name"]), str(icon["title"] or icon["name"])
        library = data["collections"][icon["collection"]]
        if matches(words, name, title) and (title, library) not in seen:
            seen.add((title, library))
            found.append({"title": title, "library": library})
    return found


def missing(home: Path) -> list[str]:
    return [name for name, path in {**{t: "assets/icons/catalog.json" for t in TEMPLATES}, "iconatlas": "public/catalog/icons.json"}.items()
            if not (home / name / path).is_file()]


def find(home: Path, words: str) -> list[str]:
    out = [f"{key}: {icon['name']}. Official, from {icon['folder']}. Copy it: python scripts/icons.py add {key}"
           for key, icon in templates(home).items() if matches(words, key, icon["name"], *icon.get("aliases", []))]
    seen = atlas(home, words)
    out += [f"{icon['title']}: in iconatlas, library {icon['library']}" for icon in seen[:10]]
    if len(seen) > 10:
        out.append(f"{len(seen) - 10} more in iconatlas. Use more words")
    if seen:
        out.append("For a brand, iconatlas shows what it looks like. Take the file from the page of its owner and read its terms (docs/018-image-style.md)")
    out += [f"{name} is not next to this repository or has no catalog, so it was not searched" for name in missing(home)]
    return out


def add(home: Path, images: Path, key: str) -> str:
    """Copy the committed file of an official icon, byte by byte, and write its origin in brands.yml."""
    icon = templates(home).get(key)
    if not icon:
        raise IconError(f"No official icon is called '{key}'. Look for its id: python scripts/icons.py find \"{key}\"")
    registry = images / "brands.yml"
    lines = registry.read_text(encoding="utf-8").splitlines()
    known = yaml.safe_load("\n".join(lines))
    names = [brand["name"] for brand in known["icons"].values()]
    if key in known["icons"] or icon["name"] in names:
        raise IconError(f"'{icon['name']}' is already in brands.yml")
    blob = subprocess.run(["git", "-C", str(home / icon["folder"]), "show", f"HEAD:{icon['svg']}"], capture_output=True)
    if blob.returncode or b"<svg" not in blob.stdout:
        raise IconError(f"{icon['folder']} has no committed file {icon['svg']}")
    row = f'  {key}: {{name: "{icon["name"]}", source: {icon["source"]}, sha256: {hashlib.sha256(blob.stdout).hexdigest()}}}'
    same = [i for i, line in enumerate(lines) if f"source: {icon['source']}," in line]
    lines.insert(same[-1] + 1 if same else len(lines), row)
    (images / "brands").mkdir(exist_ok=True)
    (images / "brands" / f"{key}.svg").write_bytes(blob.stdout)
    registry.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return f"{icon['name']} added. Add it to the table of docs/018-image-style.md and its Spanish version, then run: python scripts/diagrams.py build"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("find", "add"))
    parser.add_argument("name", help="words to look for, or the id of the icon to add")
    parser.add_argument("--home", type=Path, default=ROOT.parent, help="folder with the icon repositories")
    args = parser.parse_args()
    try:
        print("\n".join(find(args.home, args.name)) or "Nothing found" if args.command == "find" else add(args.home, IMAGES, args.name))
    except IconError as error:
        print(error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
