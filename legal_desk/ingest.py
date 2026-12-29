"""Turn the Markdown documents into passages and write the search index.

Run once after the documents change:  python -m legal_desk.ingest
Meetings are never read here: they come from the MCP tool when a question is asked.
"""

import json
import re
from pathlib import Path

from .paths import DATA, INDEX

CASE_FIELDS = ["case_id", "document_id", "name", "type", "version", "signature"]
PUBLIC_FIELDS = ["source_id", "name", "publisher", "url", "accessed"]
MARKER = re.compile(r"<!--(.*?)-->", re.S)
# The whole sentence must say it, so a negated or conditional sentence does not count.
PRECEDENCE = re.compile(r"(?:^|[.;]\s*)(?:במקרה של סתירה,?\s+)?הוראה זו גוברת\s*(?:[.;]|$)")
MONTHS = re.compile(r"(\d+)-(\d*)")


class IngestError(ValueError):
    pass


def _read(path: Path, required: list[str]) -> tuple[dict, str]:
    """Split a document into its header fields and its body."""
    match = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(encoding="utf-8"), re.S)
    if not match:
        raise IngestError(f"{path.name}: missing header")
    header = {}
    for line in match[1].splitlines():
        key, _, value = line.partition(":")
        header[key.strip()] = value.strip()
    missing = [field for field in required if not header.get(field)]
    if missing:
        raise IngestError(f"{path.name}: missing {', '.join(missing)}")
    return header, match[2]


def _blocks(body: str):
    """Yield (marker fields, text after the marker) for every marker."""
    pieces = MARKER.split(body)
    for marker, text in zip(pieces[1::2], pieces[2::2]):
        fields = {}
        for item in marker.split("|"):
            key, _, value = item.partition(":")
            fields[key.strip()] = value.strip()
        yield fields, " ".join(text.split())


def _check_amendment(path: Path, fields: dict, text: str) -> None:
    """The metadata may not claim more than the clause itself says."""
    target = fields.get("amends")
    if target:
        clause = target.partition("#")[2]
        if not re.search(rf"(?:^|[.;]\s*)תיקון לסעיף {re.escape(clause)}(?!\d)", text):
            raise IngestError(f"{path.name}: the text does not amend clause {clause}")
    if fields.get("prevails") == "true" and not (target and PRECEDENCE.search(text)):
        raise IngestError(f"{path.name}: the text does not state that it prevails")


def read_case_document(path: Path) -> list[dict]:
    header, body = _read(path, CASE_FIELDS)
    if header["case_id"] != path.parent.name:
        raise IngestError(f"{path.name}: case {header['case_id']} is in folder {path.parent.name}")
    if header["signature"] not in ("signed", "unsigned"):
        raise IngestError(f"{path.name}: signature must be signed or unsigned")

    passages, page = [], None
    for fields, text in _blocks(body):
        if "page" in fields:
            page = int(fields["page"])
            continue
        clause = fields.get("clause")
        if not (clause and page and text):
            raise IngestError(f"{path.name}: every clause needs a number, a page and text")
        _check_amendment(path, fields, text)
        own_id = f"{header['document_id']}#{clause}"
        # "subject" groups clauses that deal with the same thing across versions.
        if fields.get("amends"):
            subject = fields["amends"]
        elif header.get("draft_of"):
            subject = f"{header['draft_of']}#{clause}"
        else:
            subject = own_id
        passages.append(
            {
                "id": own_id,
                **{field: header[field] for field in CASE_FIELDS},
                "page": page,
                "clause": clause,
                "subject": subject,
                "amends": fields.get("amends"),
                "prevails": fields.get("prevails") == "true",
                "text": text,
            }
        )
    return passages


def read_public_document(path: Path) -> list[dict]:
    header, body = _read(path, PUBLIC_FIELDS)
    passages = []
    for number, (fields, text) in enumerate(_blocks(body), start=1):
        if not (fields.get("section") and text):
            raise IngestError(f"{path.name}: every excerpt needs a section and text")
        pdf_page = fields.get("pdf_page")
        months = MONTHS.fullmatch(fields.get("months", "")) if "months" in fields else None
        if "months" in fields and not months:
            raise IngestError(f"{path.name}: months must look like 1-6 or 13-")
        passages.append(
            {
                "id": f"{header['source_id']}#{number}",
                **{field: header[field] for field in PUBLIC_FIELDS},
                "note": header.get("note", ""),
                "section": fields["section"],
                "page": fields.get("page"),
                "heading": fields.get("heading", ""),
                # The months of employment that the excerpt is about, if it is limited to some.
                "months": [int(months[1]), int(months[2]) if months[2] else None] if months else None,
                "url": header["url"] + (f"#page={pdf_page}" if pdf_page else ""),
                "text": text,
            }
        )
    return passages


def build(data: Path = DATA) -> dict:
    cases = [p for path in sorted(data.glob("cases/*/*.md")) for p in read_case_document(path)]
    public = [p for path in sorted(data.glob("public/*.md")) for p in read_public_document(path)]
    by_id = {p["id"]: p for p in cases}
    if len(by_id) != len(cases):
        raise IngestError("two clauses have the same ID")
    for passage in cases:
        target = passage["amends"]
        if target and by_id.get(target, {}).get("case_id") != passage["case_id"]:
            raise IngestError(f"{passage['id']}: {target} is not a clause in the same case")
    return {"cases": cases, "public": public}


def main() -> None:
    index = build()
    INDEX.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"Index written: {len(index['cases'])} case passages, {len(index['public'])} public passages")


if __name__ == "__main__":
    main()
