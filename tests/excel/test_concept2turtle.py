import pytest
import io
import sys
from openpyxl import Workbook
from excel.concept2turtle import (
    sanitize_local_name, make_term, escape_ttl_literal,
    read_quellen, read_konzepte, build_subject_blocks,
    serialize_turtle, parse_args, main, BUILTIN_PREFIXES
)

# --- Fixtures for in-memory Excel files ---

@pytest.fixture
def quellen_excel_bytesio():
    wb = Workbook()
    ws = wb.active
    ws.title = "Quellen"
    ws.append(["ID", "Link", "Zitation"])
    ws.append([1, "http://a", "Source A"])
    ws.append([2, "http://b", "Source B"])
    ws.append(["foo", "http://c", "Invalid"])  # Should be skipped
    ws.append([None, "http://d", "None"])      # Should be skipped
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    return bio

@pytest.fixture
def konzepte_excel_bytesio():
    wb = Workbook()
    ws = wb.active
    ws.title = "Konzepte"
    ws.append(["Subj", "Pred", "Obj", "Quelle", "Ref", "Comment"])
    ws.append(["S1", "P1", "O1", 1, "", "A comment"])
    ws.append(["S1", "P2", "", 1, "", None])  # Empty object, same source
    ws.append(["", "P3", "O3", 2, "", ""])    # Empty subject, skipped
    ws.append(["S2", "", "O4", 2, "", ""])    # Empty predicate, skipped
    ws.append(["S3", "P4", "O5", "foo", "", ""])  # Non-numeric source_id
    ws.append(["S4", "P5", "O6", None, "", None]) # None source_id
    ws.append(["S5", "P6", "O7", 2, "", None])    # Valid
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    return bio

# --- 1. sanitize_local_name ---

@pytest.mark.parametrize("raw,expected", [
    ("Example Name", "Example_Name"),
    ("foo/bar(baz)", "foo_bar_baz"),
    ("foo:bar", "foo_bar"),
    ('"""Umkehrung"""', "Umkehrung"),
    ("'SingleQuotes'", "SingleQuotes"),
    ("", "UnknownTerm"),
    ("___", "UnknownTerm"),
    ("  multiple   spaces  ", "multiple_spaces"),
    ("_leading_trailing_", "leading_trailing"),
])
def test_sanitize_local_name(raw, expected):
    assert sanitize_local_name(raw) == expected

# --- 2. make_term ---

@pytest.mark.parametrize("value,prefixes,expected", [
    ("owl:Class", BUILTIN_PREFIXES, "owl:Class"),
    ("rdfs:label", BUILTIN_PREFIXES, "rdfs:label"),
    ("foo:bar", BUILTIN_PREFIXES, "p2o:foo_bar"),
    ("LocalName", BUILTIN_PREFIXES, "p2o:LocalName"),
    ('"""Umkehrung"""', BUILTIN_PREFIXES, "p2o:Umkehrung"),
    ("", BUILTIN_PREFIXES, "p2o:UnknownTerm"),
])
def test_make_term(value, prefixes, expected):
    assert make_term(value, prefixes) == expected

# --- 3. escape_ttl_literal ---

@pytest.mark.parametrize("s,expected", [
    ("Back\\slash", "Back\\\\slash"),
    ('Quote"', 'Quote\\"'),
    ("Line\nBreak", "Line\\nBreak"),
    ("Carriage\rReturn", "Carriage\\rReturn"),
    ('Mix"\\\n\r', 'Mix\\"\\\\\\n\\r'),
    ("PlainASCII", "PlainASCII"),
])
def test_escape_ttl_literal(s, expected):
    assert escape_ttl_literal(s) == expected

# --- 4. read_quellen ---

def test_read_quellen_valid(tmp_path, quellen_excel_bytesio):
    xlsx = tmp_path / "q.xlsx"
    with open(xlsx, "wb") as f:
        f.write(quellen_excel_bytesio.read())
    result = read_quellen(str(xlsx), "Quellen")
    assert 1 in result and 2 in result
    assert result[1]["link"] == "http://a"
    assert result[2]["zitation"] == "Source B"
    assert "foo" not in result
    assert all(isinstance(k, int) for k in result)

def test_read_quellen_header_only(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "Quellen"
    ws.append(["ID", "Link", "Zitation"])
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    xlsx = tmp_path / "q2.xlsx"
    with open(xlsx, "wb") as f:
        f.write(bio.read())
    result = read_quellen(str(xlsx), "Quellen")
    assert result == {}

def test_read_quellen_file_error(tmp_path):
    with pytest.raises(SystemExit):
        read_quellen(str(tmp_path / "nope.xlsx"), "Quellen")

# --- 5. read_konzepte ---

def test_read_konzepte_valid(tmp_path, konzepte_excel_bytesio):
    xlsx = tmp_path / "k.xlsx"
    with open(xlsx, "wb") as f:
        f.write(konzepte_excel_bytesio.read())
    rows = read_konzepte(str(xlsx), "Konzepte")
    # Only valid rows: S1/P1, S1/P2, S3/P4, S4/P5, S5/P6
    assert any(r["subject"] == "S1" and r["predicate"] == "P1" for r in rows)
    assert all(r["subject"] != "" and r["predicate"] != "" for r in rows)
    # Check comment extraction
    s1row = next(r for r in rows if r["subject"] == "S1" and r["predicate"] == "P1")
    assert s1row["comment"] == "A comment"
    # Non-numeric source_id
    s3row = next(r for r in rows if r["subject"] == "S3")
    assert s3row["source_id"] is None
    # None source_id
    s4row = next(r for r in rows if r["subject"] == "S4")
    assert s4row["source_id"] is None

def test_read_konzepte_file_error(tmp_path):
    with pytest.raises(SystemExit):
        read_konzepte(str(tmp_path / "nope.xlsx"), "Konzepte")

# --- 6. build_subject_blocks ---

def test_build_subject_blocks_dedup_sources():
    rows = [
        {"subject": "S1", "predicate": "P1", "object": "O1", "source_id": 1, "comment": "C1"},
        {"subject": "S1", "predicate": "P2", "object": "", "source_id": 1, "comment": None},
        {"subject": "S2", "predicate": "P3", "object": "O3", "source_id": None, "comment": "C2"},
    ]
    quellen = {1: {"link": "http://a", "zitation": "Source A"}}
    blocks = build_subject_blocks(rows, quellen, BUILTIN_PREFIXES)
    assert "p2o:S1" in blocks
    s1 = blocks["p2o:S1"]
    # Only one source annotation for source_id=1
    assert len(s1["sources"]) == 1
    # Both triples present
    assert len(s1["triples"]) == 2
    # Comment is escaped
    assert s1["comments"][0] == escape_ttl_literal("C1")
    # Empty object becomes p2o:Unknown
    assert any(obj == "p2o:Unknown" for _, obj in s1["triples"])
    # S2 has no sources
    assert blocks["p2o:S2"]["sources"] == []

# --- 7. serialize_turtle ---

def test_serialize_turtle_output():
    blocks = {
        "p2o:S1": {
            "comments": ["Comment1"],
            "definitions": [],
            "sources": [{"name": "SourceA", "url": "http://a"}],
            "seen_src_ids": set(),
            "triples": [("p2o:P1", "p2o:O1"), ("p2o:P2", "p2o:Unknown")]
        }
    }
    prefixes = {"p2o": "http://p2o/", "dc": "http://dc/", "rdfs": "http://rdfs/"}
    ttl = serialize_turtle(blocks, prefixes)
    # Prefix lines
    assert "@prefix p2o:" in ttl and "@prefix dc:" in ttl
    # Subject line
    assert "p2o:S1" in ttl
    # rdfs:comment
    assert 'rdfs:comment "Comment1"' in ttl
    # dc:source and rdfs:isDefinedBy
    assert 'dc:source "SourceA"' in ttl
    assert "rdfs:isDefinedBy <http://a>" in ttl
    # Semicolon and dot
    assert ttl.count(";") >= 1
    assert ttl.strip().endswith(".")

def test_serialize_turtle_skips_empty_blocks():
    blocks = {"p2o:Empty": {"comments": [], "definitions": [], "sources": [], "seen_src_ids": set(), "triples": []}}
    prefixes = {"p2o": "http://p2o/"}
    ttl = serialize_turtle(blocks, prefixes)
    # Only prefix lines, no subject block
    assert "p2o:Empty" not in ttl

# --- 8. parse_args (CLI) ---

def test_parse_args_basic(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["prog", "-i", "in.xlsx"])
    args = parse_args()
    assert args.input == "in.xlsx"
    assert args.konzepte_sheet == "Konzepte"
    assert args.quellen_sheet == "Quellen"

def test_parse_args_all_options(monkeypatch):
    monkeypatch.setattr(sys, "argv", [
        "prog", "-i", "in.xlsx", "-o", "out.ttl",
        "-p", "foo=http://foo/", "-p", "bar=http://bar/",
        "--p2o-base", "http://custom/", "--konzepte-sheet", "K", "--quellen-sheet", "Q"
    ])
    args = parse_args()
    assert args.output == "out.ttl"
    assert args.prefix == ["foo=http://foo/", "bar=http://bar/"]
    assert args.p2o_base == "http://custom/"
    assert args.konzepte_sheet == "K"
    assert args.quellen_sheet == "Q"

def test_parse_args_missing_input(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["prog"])
    with pytest.raises(SystemExit):
        parse_args()

# --- 9. main() integration ---

def test_main_stdout(tmp_path, quellen_excel_bytesio, konzepte_excel_bytesio, monkeypatch, capsys):
    # Write both Excel files to disk
    xlsx = tmp_path / "all.xlsx"
    wb = Workbook()
    wsq = wb.create_sheet("Quellen")
    wsq.append(["ID", "Link", "Zitation"])
    wsq.append([1, "http://a", "Source A"])
    wsk = wb.create_sheet("Konzepte")
    wsk.append(["Subj", "Pred", "Obj", "Quelle", "E", "Comment"])
    wsk.append(["S1", "P1", "O1", 1, "", "A comment"])
    wb.remove(wb["Sheet"])
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    with open(xlsx, "wb") as f:
        f.write(bio.read())
    monkeypatch.setattr(sys, "argv", ["prog", "-i", str(xlsx)])

    def mock_exit(code):
        print("it's mee")
        raise SystemExit(code)
    # monkeypatch.setattr(sys, "exit", lambda code=0: (_ for _ in ()).throw(SystemExit(code)))
    monkeypatch.setattr(sys, "exit", mock_exit)
    with pytest.raises(SystemExit) as e:
        main()
    out = capsys.readouterr().out
    assert "@prefix" in out
    assert "p2o:S1" in out

def test_main_output_file(tmp_path, quellen_excel_bytesio, konzepte_excel_bytesio, monkeypatch):
    # Write both Excel files to disk
    xlsx = tmp_path / "all2.xlsx"
    wb = Workbook()
    wsq = wb.create_sheet("Quellen")
    wsq.append(["ID", "Link", "Zitation"])
    wsq.append([1, "http://a", "Source A"])
    wsk = wb.create_sheet("Konzepte")
    wsk.append(["Subj", "Pred", "Obj", "Quelle", "E", "Comment"])
    wsk.append(["S1", "P1", "O1", 1, "", "A comment"])
    wb.remove(wb["Sheet"])
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    with open(xlsx, "wb") as f:
        f.write(bio.read())
    out_ttl = tmp_path / "out.ttl"
    monkeypatch.setattr(sys, "argv", ["prog", "-i", str(xlsx), "-o", str(out_ttl)])
    # Patch sys.exit to raise
    monkeypatch.setattr(sys, "exit", lambda code=0: (_ for _ in ()).throw(SystemExit(code)))
    with pytest.raises(SystemExit):
        main()
    assert out_ttl.read_text(encoding="utf-8").startswith("@prefix")

def test_main_read_error(monkeypatch):
    # Non-existent file
    monkeypatch.setattr(sys, "argv", ["prog", "-i", "nope.xlsx"])
    monkeypatch.setattr(sys, "exit", lambda code=0: (_ for _ in ()).throw(SystemExit(code)))
    with pytest.raises(SystemExit):
        main()
