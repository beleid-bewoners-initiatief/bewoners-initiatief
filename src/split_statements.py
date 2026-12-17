"""Split downloaded CVDR regulations into one row per statement.

A list item inherits the sentence that introduces the list. That inherited
text is marked inferred. Notes, annexes, and the preamble stay in the table
as background. Labels are a first sort only; step 3 checks them by hand.
"""

import csv
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "data" / "raw"
OUT_PATH = ROOT / "data" / "statements" / "statements.csv"

FIELDS = [
    "stmt_id",
    "doc_id",
    "municipality",
    "title",
    "issued",
    "section",
    "article",
    "paragraph",
    "item",
    "location",
    "stem",
    "original",
    "cleaned",
    "inferred",
    "stmt_type",
]

CONTINUATION = ("indien", "wanneer", "zodra", "dan", "mits", "tenzij")


def local(tag: str) -> str:
    return tag.split("}")[-1]


def plain(el: ET.Element) -> str:
    return " ".join("".join(el.itertext()).split())


def meta_text(root: ET.Element, name: str) -> str:
    for el in root.iter():
        if local(el.tag) == name and el.text and el.text.strip():
            return el.text.strip()
    return ""


def sentences(text: str) -> list[str]:
    """Split on sentence ends. Leave amounts such as 2.500 in one piece."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", text.strip())
    return [part.strip() for part in parts if part.strip()]


def looks_like_stem(text: str) -> bool:
    return text.rstrip().endswith(":")


def is_fragment(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    if stripped[0].islower():
        return True
    first = stripped.split(None, 1)[0].lower().strip(".,:;")
    return first in CONTINUATION


# Words that already connect the list item to the introducing sentence.
GLUE_TAILS = {
    "dat", "indien", "wanneer", "zodra", "om", "door", "te", "voor", "van",
    "met", "tot", "als", "dan", "mits", "tenzij", "onder",
}


def join_stem(stem: str, leaf: str) -> tuple[str, bool]:
    leaf = leaf.strip().rstrip(";").strip()
    stem = stem.strip()
    if not stem or not is_fragment(leaf):
        return leaf, False
    tail = stem.rstrip(":").split()[-1].lower().strip(".,;")
    body = stem[:-1].rstrip() if stem.endswith(":") else stem
    if tail in GLUE_TAILS:
        if leaf and leaf[0].isupper() and leaf.split()[0].lower().strip(".,:;") in CONTINUATION:
            leaf = leaf[0].lower() + leaf[1:]
        return f"{body} {leaf}", True
    # The item does not continue the sentence. Keep the colon so the two
    # parts stay visible, as in "geen subsidie wordt verleend: het initiatief ...".
    return f"{body}: {leaf}", True


def classify(section: str, article_title: str, stem: str, cleaned: str) -> str:
    if section != "operative":
        return "background"
    context = f"{article_title} {stem}".lower()
    if "begrip" in context or "wordt verstaan onder" in context:
        return "constitutive"
    lowered = cleaned.lower()
    if lowered.startswith("het doel") or "wordt aangehaald als" in lowered:
        return "constitutive"
    return "regulative"


def heading(kop: ET.Element) -> tuple[str, str]:
    number = ""
    title = ""
    for child in kop:
        name = local(child.tag)
        if name == "nr":
            number = plain(child).strip(" .:")
        elif name == "titel":
            title = plain(child)
    match = re.match(r"artikel\s+(\d+[a-z]?)\b\s*(.*)", title, flags=re.IGNORECASE)
    if not number and match:
        number = match.group(1)
        title = match.group(2).strip(" .:-")
    elif match and match.group(2):
        title = match.group(2).strip(" .:-")
    return number, title


def location(article: str, paragraph: str, item: str, sentence: int, sentence_count: int) -> str:
    parts = []
    if article:
        parts.append(f"artikel {article}")
    if paragraph:
        parts.append(f"lid {paragraph}")
    if item:
        parts.append(f"onder {item.strip(' .')}")
    if sentence_count > 1:
        parts.append(f"zin {sentence}")
    return ", ".join(parts)


class Splitter:
    def __init__(self, doc: dict[str, str]) -> None:
        self.doc = doc
        self.rows: list[dict[str, str]] = []

    def add(
        self,
        section: str,
        article: str,
        article_title: str,
        paragraph: str,
        item: str,
        stem: str,
        leaf: str,
    ) -> None:
        pieces = sentences(leaf.strip().rstrip(";").strip()) or [leaf.strip()]
        for index, piece in enumerate(pieces, start=1):
            cleaned, inferred = join_stem(stem, piece)
            if not cleaned:
                continue
            self.rows.append(
                {
                    "doc_id": self.doc["doc_id"],
                    "municipality": self.doc["municipality"],
                    "title": self.doc["title"],
                    "issued": self.doc["issued"],
                    "section": section,
                    "article": article,
                    "paragraph": paragraph,
                    "item": item.strip(" ."),
                    "location": location(article, paragraph, item, index, len(pieces)),
                    "stem": stem if inferred else "",
                    "original": piece.strip().rstrip(";").strip(),
                    "cleaned": cleaned,
                    "inferred": "true" if inferred else "false",
                    "stmt_type": classify(section, article_title, stem, cleaned),
                }
            )

    def walk(self, elements: list[ET.Element], ctx: dict[str, str]) -> None:
        index = 0
        while index < len(elements):
            element = elements[index]
            name = local(element.tag)
            nxt = elements[index + 1] if index + 1 < len(elements) else None
            if name == "al" and nxt is not None and local(nxt.tag) == "lijst" and looks_like_stem(plain(element)):
                self.walk_list(nxt, ctx, plain(element))
                index += 2
                continue
            if name == "al":
                self.add(ctx["section"], ctx["article"], ctx["article_title"], ctx["paragraph"], ctx["item"], "", plain(element))
            elif name == "lijst":
                self.walk_list(element, ctx, "")
            elif name == "lid":
                self.walk_lid(element, ctx)
            elif name == "artikel":
                self.walk_article(element, ctx)
            elif name == "table":
                self.add(ctx["section"], ctx["article"], ctx["article_title"], "", "", "", plain(element))
            elif name not in {"kop", "label", "nr", "titel", "lidnr", "intitule"}:
                self.walk(list(element), ctx)
            index += 1

    def walk_list(self, lst: ET.Element, ctx: dict[str, str], stem: str) -> None:
        for item in lst:
            if local(item.tag) != "li":
                continue
            number = item.attrib.get("nr", "")
            blocks = [child for child in item if local(child.tag) != "li"]
            intro = ""
            rest_start = 0
            if blocks and local(blocks[0].tag) == "al" and any(local(child.tag) == "lijst" for child in blocks[1:]):
                if looks_like_stem(plain(blocks[0])):
                    intro = plain(blocks[0])
                    rest_start = 1
            item_ctx = {**ctx, "item": number}
            if intro:
                self.walk_list_children(blocks[rest_start:], item_ctx, intro)
            elif len(blocks) == 1 and local(blocks[0].tag) == "al":
                self.add(ctx["section"], ctx["article"], ctx["article_title"], ctx["paragraph"], number, stem, plain(blocks[0]))
            else:
                self.walk(blocks, item_ctx)

    def walk_list_children(self, blocks: list[ET.Element], ctx: dict[str, str], stem: str) -> None:
        index = 0
        while index < len(blocks):
            element = blocks[index]
            if local(element.tag) == "lijst":
                self.walk_list(element, ctx, stem)
            index += 1

    def walk_lid(self, lid: ET.Element, ctx: dict[str, str]) -> None:
        number = ""
        for child in lid:
            if local(child.tag) == "lidnr":
                number = plain(child).strip(" .")
        lid_ctx = {**ctx, "paragraph": number, "item": ""}
        self.walk([child for child in lid if local(child.tag) != "lidnr"], lid_ctx)

    def walk_article(self, article: ET.Element, ctx: dict[str, str]) -> None:
        number, title = "", ""
        for child in article:
            if local(child.tag) == "kop":
                number, title = heading(child)
        article_ctx = {
            **ctx,
            "article": number,
            "article_title": title,
            "paragraph": "",
            "item": "",
        }
        self.walk([child for child in article if local(child.tag) != "kop"], article_ctx)


def section_of(name: str) -> str:
    return {
        "aanhef": "preamble",
        "regeling-sluiting": "closing",
        "nota-toelichting": "note",
        "bijlage": "annex",
        "regeling-tekst": "operative",
    }.get(name, "")


def document_meta(path: Path, root: ET.Element) -> dict[str, str]:
    return {
        "doc_id": path.stem,
        "municipality": meta_text(root, "creator"),
        "title": meta_text(root, "title"),
        "issued": meta_text(root, "issued"),
    }


def split_file(path: Path) -> list[dict[str, str]]:
    root = ET.parse(path).getroot()
    splitter = Splitter(document_meta(path, root))
    for element in root.iter():
        section = section_of(local(element.tag))
        if not section:
            continue
        splitter.walk(
            list(element),
            {
                "section": section,
                "article": "",
                "article_title": "",
                "paragraph": "",
                "item": "",
            },
        )
    return splitter.rows


def main() -> None:
    rows = []
    for path in sorted(IN_DIR.glob("*.xml")):
        found = split_file(path)
        rows.extend(found)
        print(f"{path.name}: {len(found)} statements")
    for number, row in enumerate(rows, start=1):
        row["stmt_id"] = f"S{number:04d}"
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["stmt_type"]] = counts.get(row["stmt_type"], 0) + 1
    inferred = sum(1 for row in rows if row["inferred"] == "true")
    print(f"\n{len(rows)} rows in {OUT_PATH}")
    print("types:", ", ".join(f"{name} {count}" for name, count in sorted(counts.items())))
    print(f"rows with an inherited stem: {inferred}")


if __name__ == "__main__":
    main()
