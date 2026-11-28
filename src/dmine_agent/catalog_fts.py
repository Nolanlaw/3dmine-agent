"""Offline, read-only discovery across the four Chinese 3DMine profiles."""

from collections import Counter, defaultdict
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

COMMAND = re.compile(r"(?:AppServer\w*|AppModule\w*)::[A-Za-z0-9_]+", re.ASCII)
COMMENT = re.compile(r"<!--(.*?)-->", re.S)
HAN = re.compile(r"[\u3400-\u9fff]+")
TOKEN = re.compile(r"[a-zA-Z0-9]+|[\u3400-\u9fff]")
CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
PROFILES = ("00_标准界面", "01_煤炭界面", "02_地勘界面", "03_通风界面")
EXPECTED = {"command": 753, "xml_comment": 27, "namespace": 35,
            "alias": 37, "alias_names": 34, "help": 231}
SEARCH_KEYWORDS = {
    ("pyd_class", "OrdinaryKriging"): "普通克里金 ordinary kriging",
    ("pyd_class", "SimpleKriging"): "简单克里金 simple kriging",
    ("pyd_class", "IndicatorKriging"): "指示克里金 indicator kriging",
    ("pyd_class", "InverseDist"): "反距离加权 距离反比 inverse distance weighting IDW",
}


def terms(text: str, *, index=False) -> list[str]:
    """Index CJK bigrams plus single characters for one-character searches."""
    result = []
    for part in re.split(r"([\u3400-\u9fff]+)", CAMEL_BOUNDARY.sub(" ", text)):
        if HAN.fullmatch(part):
            if index or len(part) == 1:
                result.extend(part)
            result.extend(a + b for a, b in zip(part, part[1:]))
        else:
            result.extend(t.lower() for t in TOKEN.findall(part))
    return result


class HelpPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = None
        self.in_title = False
        self.title = []
        self.body = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden = tag
        elif tag == "title":
            self.in_title = True
        for attr, value in attrs:
            if not self.hidden and attr == "alt" and value:
                self.body.append(value)

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if not self.hidden and data.strip():
            (self.title if self.in_title else self.body).append(" ".join(data.split()))


def decode_help(raw: bytes) -> str:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeError:
            continue
    return raw.decode("gb18030", errors="replace")


def xml_annotations(element, names=()):
    attributes = element.attrib
    label = attributes.get("name") or attributes.get("Name") or attributes.get("Desc")
    if label and not COMMAND.fullmatch(label):
        names = (*names, label)
    tips = [value for child in element if child.tag.lower() in {"help", "tooltip"}
            for key, value in child.attrib.items() if key.lower() in {"tip", "text", "longtip"}]
    for value in attributes.values():
        if COMMAND.fullmatch(value):
            yield value, " ".join((*names, *tips))
    for child in element:
        yield from xml_annotations(child, names)


def cui_rows(install: Path):
    live, comments, annotations, aliases = (defaultdict(set) for _ in range(4))
    cui = install / "common/cui/3dmine_profile_chinese"
    for profile in PROFILES:
        for path in sorted((cui / profile).glob("*.xml")):
            source = path.relative_to(install).as_posix()
            source_text = path.read_text(encoding="utf-8-sig")
            xml = COMMENT.sub("", source_text)
            for cmd in COMMAND.findall(xml):
                live[cmd].add(source)
            for comment in COMMENT.findall(source_text):
                for cmd in COMMAND.findall(comment):
                    comments[cmd].add(source)
            # Vendor XML roots start with a digit, which XML 1.0 prohibits.
            root = ElementTree.fromstring(re.sub(r"<(/?)3dmine_", r"<\1dmine_", xml))
            for cmd, annotation in xml_annotations(root):
                if annotation:
                    annotations[cmd].add(annotation)
            if path.name == "alias_default.xml":
                for binding in root.findall("alias_item"):
                    name, cmd = binding.find("Alias"), binding.find("MenuFunc")
                    if name is not None and cmd is not None:
                        aliases[name.attrib["name"], cmd.attrib["name"]].add(profile)
    for cmd in sorted(live.keys() | comments.keys()):
        active = cmd in live
        yield (cmd, "command" if active else "xml_comment", cmd,
               "\n".join(sorted(annotations[cmd])), "\n".join(sorted((live if active else comments)[cmd])))
    for (name, cmd), profiles in sorted(aliases.items()):
        yield (f"{name}:{cmd}", "alias", name,
               f"{cmd}\n" + "\n".join(sorted(annotations[cmd])), "\n".join(sorted(profiles)))


def catalog_rows(install: Path, help_root: Path):
    yield from cui_rows(install)
    binary = install / "bin/nt_x64/mine.pyd"
    data = binary.read_bytes()
    # Boost.Python holder types corroborated by NUL-delimited exposed names.
    for candidate in sorted(set(re.findall(rb"holder@V([A-Za-z_]\w*)@@", data))):
        if b"\0" + candidate + b"\0" in data:
            name = candidate.decode("ascii")
            yield (name, "pyd_class", name, "", binary.relative_to(install).as_posix())
    enums = install / "bin/nt_x64/mine_enum.py"
    for match in re.finditer(
        r"^class\s+(\w+)([^\n]*)(\n(?:[ \t].*\n)*)", enums.read_text(encoding="gb18030"), re.M
    ):
        name = match[1]
        yield (name, "python_enum", name, match[0].strip(), enums.relative_to(install).as_posix())
    for path in sorted(help_root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".html", ".htm"}:
            continue
        page = HelpPage()
        page.feed(decode_help(path.read_bytes()))
        page.close()
        key = path.relative_to(help_root).as_posix()
        yield (key, "help", " ".join(page.title) or path.stem, "\n".join(page.body), key)


def build_catalog(install: Path, help_root: Path, destination: Path) -> dict:
    destination = destination.resolve()
    if destination.is_relative_to(install.resolve()) or destination.is_relative_to(help_root.resolve()):
        raise ValueError("catalog output must be separate from installation and help inputs")
    rows = list(catalog_rows(install, help_root))
    counts = Counter(row[1] for row in rows)
    counts["namespace"] = len({key.split("::")[0] for key, kind, *_ in rows if kind == "command"})
    counts["alias_names"] = len({title for _, kind, title, *_ in rows if kind == "alias"})
    if any(counts[key] != value for key, value in EXPECTED.items()) or counts["pyd_class"] < 80:
        raise ValueError(f"catalog sources differ from 2017.5 contract: {dict(counts)}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if any(destination.with_name(destination.name + tail).exists() for tail in ("-wal", "-shm", "-journal")):
        raise ValueError("catalog destination has SQLite sidecars")
    with TemporaryDirectory(dir=destination.parent, prefix=".catalog-") as temporary:
        draft = Path(temporary) / "catalog.sqlite"
        with closing(sqlite3.connect(draft)) as db, db:
            mode = db.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
            db.execute("CREATE TABLE docs (id INTEGER PRIMARY KEY, key TEXT, kind TEXT, title TEXT, body TEXT, source TEXT)")
            db.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value INTEGER)")
            db.execute("CREATE VIRTUAL TABLE search USING fts5(title, body, tokenize='unicode61')")
            db.executemany("INSERT INTO docs VALUES (?, ?, ?, ?, ?, ?)",
                           ((idx, *row) for idx, row in enumerate(rows, 1)))
            db.executemany("INSERT INTO search(rowid,title,body) VALUES (?, ?, ?)", (
                (idx, " ".join(terms(title + " " + SEARCH_KEYWORDS.get((kind, key), ""), index=True)),
                 " ".join(terms(body, index=True)))
                for idx, (key, kind, title, body, _) in enumerate(rows, 1)
            ))
            db.executemany("INSERT INTO metadata VALUES (?, ?)", sorted(counts.items()))
            db.execute("INSERT INTO search(search) VALUES ('optimize')")
            db.execute("INSERT INTO search(search) VALUES ('integrity-check')")
        draft.replace(destination)
    return {**counts, "journal_mode": mode}


class Catalog:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _connect(self):
        db = sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        return db

    def metadata(self):
        with closing(self._connect()) as db:
            return {**dict(db.execute("SELECT key,value FROM metadata")),
                    "journal_mode": db.execute("PRAGMA journal_mode").fetchone()[0]}

    def search(self, query: str, limit: int = 5, kind: str | None = None) -> list[dict]:
        if type(limit) is not int or not 1 <= limit <= 50 or not 1 <= len(query) <= 250:
            raise ValueError("query must have 1–250 characters and limit must be 1–50")
        tokens = list(dict.fromkeys(terms(query)))
        if not tokens:
            return []
        exact = query.strip().lower()
        match = " AND ".join(f'"{token}"' for token in tokens)
        with closing(self._connect()) as db:
            return [dict(row) for row in db.execute("""
                SELECT d.key, d.kind AS source_kind, d.title, d.source,
                       substr(d.body,1,450) AS excerpt, bm25(search,9.0,1.0) AS score
                FROM search JOIN docs AS d ON d.id=search.rowid
                WHERE search MATCH ? AND (? IS NULL OR d.kind=?)
                ORDER BY CASE WHEN lower(d.title)=? THEN 0
                              WHEN instr(lower(d.title),?)>0 THEN 1 ELSE 2 END, score, d.id
                LIMIT ?
            """, (match, kind, kind, exact, exact, limit))]

    def document(self, kind: str, key: str) -> dict:
        with closing(self._connect()) as db:
            row = db.execute("SELECT key,kind AS source_kind,title,body,source FROM docs WHERE kind=? AND key=?",
                             (kind, key)).fetchone()
            if row is None:
                raise KeyError(key)
            return dict(row)
