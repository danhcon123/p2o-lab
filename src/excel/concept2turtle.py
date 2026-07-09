"""
concept2turtle.py

Copyright (c) 2026- Dresden University of Technology, Process-to-Order Group
Licensed under the MIT License. See LICENSE file in the project root for full license information.

This module converts the 'Konzepte' sheet of an Excel workbook to a Turtle (RDF) file.
Source references from the 'Quellen' sheet are added as dc:description annotations.

Usage example:
    python konzepte_to_turtle.py \
        -i 2026_04_30_Modelldefinition.xlsx \
        -o output.ttl \
        -p myns=http://myns.org/ \
        --p2o-base http://myvocab.org/p2o#

Contributors: Leon Urbas
"""
import re
import sys
import argparse
from collections import OrderedDict

import pandas as pd

# ---------------------------------------------------------------------------
# Built-in well-known prefix → URI mappings
# ---------------------------------------------------------------------------
BUILTIN_PREFIXES: dict[str, str] = {
    "rdf":     "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs":    "http://www.w3.org/2000/01/rdf-schema#",
    "owl":     "http://www.w3.org/2002/07/owl#",
    "xsd":     "http://www.w3.org/2001/XMLSchema#",
    "dc":      "http://purl.org/dc/elements/1.1/",
    "dcterms": "http://purl.org/dc/terms/",
    "skos":    "http://www.w3.org/2004/02/skos/core#",
    "p2o":     "http://p2o.tu-dresden.de/ontology#",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sanitize_local_name(raw: str) -> str:
    """Turn a free-text label into a safe Turtle local name. Prefix checking needs to done beforehand as
    this routine simply replaces : by _ """
    # Strip surrounding triple-quotes or single/double quotes
    raw = raw.strip()
    raw = re.sub(r'^"+|"+$', "", raw)   # strip leading/trailing " characters
    raw = re.sub(r"^'+|'+$", "", raw)   # strip leading/trailing ' characters
    raw = raw.strip()
    # Replace spaces and most punctuation with underscores. 
    local = re.sub(r"[\s/()\[\]{}<>,;:!?@#$%^&*+=|\~`]+", "_", raw)
    # Collapse multiple underscores
    local = re.sub(r"_+", "_", local)
    # Strip leading/trailing underscores
    local = local.strip("_")
    return local or "UnknownTerm"

def make_term(value: str, all_prefixes: dict[str, str]) -> str:
    """
    Resolve a cell value to a Turtle prefixed name or p2o:LocalName.
    - If value contains ':' and the prefix is a known key → return as-is.
    - Otherwise sanitize and prepend 'p2o:'.
    """
    value = value.strip()
    # Strip surrounding triple-quotes used in the source data (e.g. """Umkehrung""")
    value = re.sub(r'^"+|"+$', "", value).strip()

    if ":" in value:
        prefix_part = value.split(":")[0]
        if prefix_part in all_prefixes:
            # already a valid prefixed name like owl:Class, but RHS might need sanitizing
            return f"{prefix_part}:{sanitize_local_name(value.split(":")[1])}"

    # Not a known prefixed name → sanitize and attach p2o:
    local = sanitize_local_name(value)
    return f"p2o:{local}"

def escape_ttl_literal(s: str) -> str:
    """Escape a string for use in a Turtle double-quoted literal."""
    s = s.replace("\\", "\\\\")
    s = s.replace('"', '\\"')
    s = s.replace("\n", "\\n")
    s = s.replace("\r", "\\r")
    return s

# ---------------------------------------------------------------------------
# Reading helpers
# ---------------------------------------------------------------------------

def read_quellen(path: str, sheet: str) -> dict[int, dict]:
    """Read the Quellen sheet and return a dict keyed by int ID."""
    try:
        df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    except Exception as exc:
        print(f"[ERROR] Could not read sheet '{sheet}': {exc}", file=sys.stderr)
        sys.exit(1)

    quellen: dict[int, dict] = {}
    for _, row in df.iterrows():
        try:
            qid = int(float(str(row.iloc[0]).strip()))
        except (ValueError, TypeError):
            continue
        link     = str(row.iloc[1]).strip() if len(row) > 1 else ""
        zitation = str(row.iloc[2]).strip() if len(row) > 2 else ""
        quellen[qid] = {"link": link, "zitation": zitation}
    return quellen

def read_konzepte(path: str, sheet: str) -> list[dict]:
    """Read the Konzepte sheet and return a list of row dicts."""
    try:
        df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    except Exception as exc:
        print(f"[ERROR] Could not read sheet '{sheet}': {exc}", file=sys.stderr)
        sys.exit(1)

    rows = []
    for _, row in df.iterrows():
        # Columns: Konzept/S (A), Relation/P (B), Objekt (C), Quelle (D)
        subj = row.iloc[0] if len(row) > 0 else None
        pred = row.iloc[1] if len(row) > 1 else None
        obj  = row.iloc[2] if len(row) > 2 else None
        src  = row.iloc[3] if len(row) > 3 else None
        comment = row.iloc[5] if len(row) > 5 else None  # Column F for comments

        # Skip rows with empty subject or predicate
        if pd.isna(subj) or pd.isna(pred):
            continue
        if str(subj).strip() == "" or str(pred).strip() == "":
            continue

        try:
            src_id = int(float(str(src).strip())) if src is not None and not pd.isna(src) else None
        except (ValueError, TypeError):
            src_id = None

        rows.append({
            "subject": str(subj).strip(),
            "predicate": str(pred).strip(),
            "object": str(obj).strip() if obj is not None and not pd.isna(obj) else "",
            "source_id": src_id,
            "comment": str(comment).strip() if comment is not None and not pd.isna(comment) else None,

        })
    return rows

# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build_subject_blocks(konzepte_rows: list[dict],
                         quellen: dict[int, dict],
                         all_prefixes: dict[str, str]) -> OrderedDict:
    """
    Build an ordered dict:  subject_term → {
        'descriptions': [str, ...],   # dc:description literals (deduplicated)
        'triples':      [(pred_term, obj_term), ...]
    }
    """
    blocks: OrderedDict = OrderedDict()

    for row in konzepte_rows:
        subj_term = make_term(row["subject"],    all_prefixes)
        pred_term = make_term(row["predicate"],  all_prefixes)
        obj_term  = make_term(row["object"],     all_prefixes) if row["object"] else "p2o:Unknown"

        if subj_term not in blocks:
             blocks[subj_term] = {
                "seen_src_ids": set(),
                "comments": [],
                "definitions": [],
                "sources": [],
                "triples": []
            }
        if row["comment"]:
            blocks[subj_term]["comments"].append(escape_ttl_literal(row["comment"]))

        # Attach dc:description from Quellen (deduplicated per source id)
        src_id = row["source_id"]
        if src_id is not None and src_id in quellen and src_id not in blocks[subj_term]["seen_src_ids"]:
            src = quellen[src_id]
            blocks[subj_term]["sources"].append({
                "name": escape_ttl_literal(src["zitation"]),
                "url": src["link"]
            })            
            blocks[subj_term]["seen_src_ids"].add(src_id)

        blocks[subj_term]["triples"].append((pred_term, obj_term))

    return blocks

# ---------------------------------------------------------------------------
# Turtle serialization
# ---------------------------------------------------------------------------

def serialize_turtle(blocks: OrderedDict, all_prefixes: dict[str, str]) -> str:
    """Produce the full Turtle document as a string."""
    lines: list[str] = []

    # @prefix declarations
    for pfx, uri in all_prefixes.items():
        lines.append(f"@prefix {pfx}: <{uri}> .")
    lines.append("")

    # One block per subject
    for subj_term, data in blocks.items():
        all_po: list[str] = []

        # dc:description triples first (Protégé-style annotation)
        for desc in data["comments"]:
            all_po.append(f'    rdfs:comment "{desc}"')

        # skos:definition triples
        for definition in data["definitions"]:
            all_po.append(f'    skos:definition "{definition}"')

        # Source annotations (dc:source and rdfs:isDefinedBy)
        for source in data["sources"]:
            if source["name"]:
                all_po.append(f'    dc:source "{source["name"]}"')
            if source["url"]:
                all_po.append(f'    rdfs:isDefinedBy <{source["url"]}>')

        # Regular predicate-object pairs
        for pred_term, obj_term in data["triples"]:
            all_po.append(f"    {pred_term} {obj_term}")

        if not all_po:
            continue

        lines.append(subj_term)
        for i, po_line in enumerate(all_po):
            sep = " ;" if i < len(all_po) - 1 else " ."
            lines.append(po_line + sep)
        lines.append("")

    return "\n".join(lines)

# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert the Konzepte sheet of an Excel file to a Turtle RDF file.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("-i", "--input",  required=True,
                        help="Path to the input Excel file (.xlsx)")
    parser.add_argument("-o", "--output", required=False,
                        help="Path to the output Turtle file (.ttl)")
    parser.add_argument("-p", "--prefix", action="append", default=[],
                        metavar="PREFIX=URI",
                        help="Additional prefix declaration, e.g. -p myns=http://myns.org/  (repeatable)")
    parser.add_argument("--p2o-base", default=BUILTIN_PREFIXES["p2o"],
                        metavar="URI",
                        help=f"Base URI for the p2o prefix (default: {BUILTIN_PREFIXES["p2o"]})")
    parser.add_argument("--konzepte-sheet", default="Konzepte",
                        help="Sheet name for concepts (default: Konzepte)")
    parser.add_argument("--quellen-sheet",  default="Quellen",
                        help="Sheet name for sources (default: Quellen)")
    return parser.parse_args()

def printlg(msg):
    print(msg,file=sys.stderr)

def main() -> None:
    args = parse_args()

    # Build merged prefix dict
    all_prefixes: dict[str, str] = dict(BUILTIN_PREFIXES)
    all_prefixes["p2o"] = args.p2o_base   # honour --p2o-base override

    for pair in args.prefix:
        if "=" not in pair:
            printlg(f"[WARN] Ignoring malformed prefix argument '{pair}' (expected PREFIX=URI)")
            continue
        pfx, uri = pair.split("=", 1)
        all_prefixes[pfx.strip()] = uri.strip()

    # Read data
    printlg(f"[INFO] Reading Quellen from sheet '{args.quellen_sheet}' …")
    quellen = read_quellen(args.input, args.quellen_sheet)
    printlg(f"       {len(quellen)} source(s) loaded.")

    printlg(f"[INFO] Reading Konzepte from sheet '{args.konzepte_sheet}' …")
    konzepte_rows = read_konzepte(args.input, args.konzepte_sheet)
    printlg(f"       {len(konzepte_rows)} triple(s) loaded.")

    # Build graph
    blocks = build_subject_blocks(konzepte_rows, quellen, all_prefixes)
    printlg(f"[INFO] {len(blocks)} subject(s) found.")

    # Serialize
    turtle_doc = serialize_turtle(blocks, all_prefixes)

    # Write output
    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(turtle_doc)
            printlg(f"[OK]  Turtle file written to '{args.output}'.")
        except OSError as exc:
            printlg(f"[ERROR] Cannot write output file: {exc}")
            sys.exit(1)
    else:
        print(turtle_doc)
    sys.exit(0)

if __name__ == "__main__":
    main()