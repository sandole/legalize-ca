#!/usr/bin/env python3
"""Parse Justice Canada XML files and convert Acts/Regulations to Markdown.

Outputs files into ca/acts/{id}/act.md and ca/regulations/{id}/regulation.md.
Processes ALL Acts and Regulations found in data/xml/eng/.
"""

import re
import sys
import textwrap
from pathlib import Path
from typing import Optional

from lxml import etree

ROOT_DIR = Path(__file__).resolve().parent.parent
XML_DIR = ROOT_DIR / "data" / "xml"
OUT_DIR = ROOT_DIR / "ca"

LIMS_NS = "http://justice.gc.ca/lims"
NSMAP = {"lims": LIMS_NS}


def find_xml(act_id: str, lang: str = "eng") -> Optional[Path]:
    """Find the XML file for a given act ID."""
    subdir = "acts" if lang == "eng" else "lois"
    path = XML_DIR / lang / subdir / f"{act_id}.xml"
    if path.exists():
        return path
    return None


def get_attr(elem, attr: str) -> str:
    """Get a lims:-namespaced attribute."""
    return elem.get(f"{{{LIMS_NS}}}{attr}", "")


def extract_text(elem) -> str:
    """Extract all text content from an element, including tail text of children."""
    if elem is None:
        return ""
    parts = []
    if elem.text:
        parts.append(elem.text)
    for child in elem:
        tag = etree.QName(child.tag).localname if isinstance(child.tag, str) else ""
        # Skip historical notes and marginal notes inline
        if tag in ("HistoricalNote", "HistoricalNoteSubItem", "FootnoteRef",
                    "Footnote", "ImageGroup"):
            if child.tail:
                parts.append(child.tail)
            continue
        # Defined terms: bold them
        if tag in ("DefinedTermEn", "DefinedTermFr"):
            parts.append(f"**{extract_text(child)}**")
            if child.tail:
                parts.append(child.tail)
            continue
        # Cross references: just include the text
        if tag in ("XRefExternal", "XRefInternal"):
            parts.append(extract_text(child))
            if child.tail:
                parts.append(child.tail)
            continue
        # Line breaks
        if tag in ("LineBreak", "br"):
            parts.append("\n")
            if child.tail:
                parts.append(child.tail)
            continue
        # FormulaTerm, FormulaConnector, etc — just text
        parts.append(extract_text(child))
        if child.tail:
            parts.append(child.tail)
    return "".join(parts).strip()


def convert_section(section, depth: int = 4) -> list[str]:
    """Convert a <Section> element to markdown lines."""
    lines = []
    label = ""
    label_el = section.find("Label")
    if label_el is not None:
        label = extract_text(label_el)

    marginal = ""
    mn = section.find("MarginalNote")
    if mn is not None:
        marginal = extract_text(mn)

    # Section with subsections
    subsections = section.findall("Subsection")
    if subsections:
        hdr = f"{'#' * depth} {label}" if label else ""
        if marginal:
            hdr += f" — {marginal}" if hdr else f"{'#' * depth} {marginal}"
        if hdr:
            lines.append(hdr)
            lines.append("")
        for ss in subsections:
            lines.extend(convert_subsection(ss, label))
    else:
        # Simple section with direct text
        text_el = section.find("Text")
        text = extract_text(text_el) if text_el is not None else ""
        hdr = f"{'#' * depth} {label}" if label else ""
        if marginal:
            hdr += f" — {marginal}" if hdr else f"{'#' * depth} {marginal}"
        if hdr:
            lines.append(hdr)
            lines.append("")
        if text:
            lines.append(text)
            lines.append("")

    # Definitions within sections
    for defn in section.findall("Definition"):
        lines.extend(convert_definition(defn))

    # Paragraphs directly under Section (no subsection)
    for para in section.findall("Paragraph"):
        lines.extend(convert_paragraph(para, indent=0))

    return lines


def convert_subsection(ss, section_label: str = "") -> list[str]:
    """Convert a <Subsection> to markdown."""
    lines = []
    label_el = ss.find("Label")
    label = extract_text(label_el) if label_el is not None else ""
    display = f"**{section_label}{label}**" if section_label else f"**{label}**"

    text_el = ss.find("Text")
    text = extract_text(text_el) if text_el is not None else ""

    mn = ss.find("MarginalNote")
    marginal = extract_text(mn) if mn is not None else ""

    line = display
    if text:
        line += f" {text}"
    lines.append(line)
    lines.append("")

    # Paragraphs
    for para in ss.findall("Paragraph"):
        lines.extend(convert_paragraph(para, indent=0))

    # Definitions
    for defn in ss.findall("Definition"):
        lines.extend(convert_definition(defn))

    return lines


def convert_paragraph(para, indent: int = 0) -> list[str]:
    """Convert a <Paragraph> to markdown."""
    lines = []
    prefix = "  " * indent
    label_el = para.find("Label")
    label = extract_text(label_el) if label_el is not None else ""
    text_el = para.find("Text")
    text = extract_text(text_el) if text_el is not None else ""

    lines.append(f"{prefix}- {label} {text}".rstrip())

    # Subparagraphs
    for subpara in para.findall("Subparagraph"):
        lines.extend(convert_subparagraph(subpara, indent + 1))

    # Clauses
    for clause in para.findall("Clause"):
        lines.extend(convert_clause(clause, indent + 1))

    lines.append("")
    return lines


def convert_subparagraph(sp, indent: int = 1) -> list[str]:
    """Convert a <Subparagraph> to markdown."""
    lines = []
    prefix = "  " * indent
    label_el = sp.find("Label")
    label = extract_text(label_el) if label_el is not None else ""
    text_el = sp.find("Text")
    text = extract_text(text_el) if text_el is not None else ""
    lines.append(f"{prefix}- {label} {text}".rstrip())

    for clause in sp.findall("Clause"):
        lines.extend(convert_clause(clause, indent + 1))

    return lines


def convert_clause(cl, indent: int = 2) -> list[str]:
    """Convert a <Clause> to markdown."""
    prefix = "  " * indent
    label_el = cl.find("Label")
    label = extract_text(label_el) if label_el is not None else ""
    text_el = cl.find("Text")
    text = extract_text(text_el) if text_el is not None else ""
    return [f"{prefix}- {label} {text}".rstrip()]


def convert_definition(defn) -> list[str]:
    """Convert a <Definition> to markdown."""
    lines = []
    text_el = defn.find("Text")
    text = extract_text(text_el) if text_el is not None else ""
    if text:
        lines.append(f"> {text}")
        lines.append("")

    for para in defn.findall("Paragraph"):
        lines.extend(convert_paragraph(para, indent=0))

    return lines


def convert_heading(heading) -> list[str]:
    """Convert a <Heading> element to markdown heading."""
    lines = []
    level_attr = heading.get("level", "1")
    try:
        level = int(level_attr)
    except ValueError:
        level = 1

    # Map XML heading levels: 1 -> ##, 2 -> ###, etc.
    md_level = min(level + 1, 6)

    label_el = heading.find("Label")
    title_el = heading.find("TitleText")

    label = extract_text(label_el) if label_el is not None else ""
    title = extract_text(title_el) if title_el is not None else ""

    heading_text = f"{'#' * md_level}"
    if label and title:
        heading_text += f" {label} — {title}"
    elif label:
        heading_text += f" {label}"
    elif title:
        heading_text += f" {title}"

    lines.append(heading_text)
    lines.append("")
    return lines


def _eng_to_fra_regulation_filename(eng_stem: str) -> str:
    """Map English regulation XML filename to French equivalent.

    English: SOR-99-93, C.R.C.,_c._100
    French:  DORS-99-93, C.R.C.,_ch._100
    """
    if eng_stem.startswith("SOR-"):
        return "DORS-" + eng_stem[4:]
    # C.R.C.,_c._NNN -> C.R.C.,_ch._NNN
    if eng_stem.startswith("C.R.C.,_c._"):
        return "C.R.C.,_ch._" + eng_stem[len("C.R.C.,_c._"):]
    return eng_stem


def get_french_title(act_id: str, is_regulation: bool = False) -> str:
    """Try to get the French title from the corresponding French XML."""
    if is_regulation:
        fra_stem = _eng_to_fra_regulation_filename(act_id)
        fr_path = XML_DIR / "fra" / "reglements" / f"{fra_stem}.xml"
    else:
        fr_path = XML_DIR / "fra" / "lois" / f"{act_id}.xml"
    if not fr_path.exists():
        return ""
    try:
        tree = etree.parse(str(fr_path))
        root = tree.getroot()
        ident = root.find("Identification")
        if ident is not None:
            short = ident.find("ShortTitle")
            if short is not None:
                return extract_text(short)
            long_t = ident.find("LongTitle")
            if long_t is not None:
                return extract_text(long_t)
    except Exception:
        pass
    return ""


def get_regulation_enabling_authority(root) -> str:
    """Extract the enabling authority for a regulation."""
    ident = root.find("Identification")
    if ident is None:
        return ""
    ea = ident.find("EnablingAuthority")
    if ea is not None:
        return extract_text(ea)
    return ""


def parse_act(xml_path: Path) -> Optional[dict]:
    """Parse an Act XML file and return metadata + markdown body."""
    try:
        tree = etree.parse(str(xml_path))
    except etree.XMLSyntaxError as e:
        print(f"  XML parse error in {xml_path}: {e}", file=sys.stderr)
        return None

    root = tree.getroot()
    tag = etree.QName(root.tag).localname if isinstance(root.tag, str) else root.tag
    is_regulation = (tag == "Regulation")
    doc_type = "Regulation" if is_regulation else "Act"

    # Metadata from root attributes
    last_amended = get_attr(root, "lastAmendedDate") or ""
    current_to = get_attr(root, "current-date") or ""
    in_force = root.get("in-force", "yes")

    # Identification
    ident = root.find("Identification")
    if ident is None:
        print(f"  No Identification in {xml_path}", file=sys.stderr)
        return None

    short_title_el = ident.find("ShortTitle")
    long_title_el = ident.find("LongTitle")
    title = extract_text(short_title_el) if short_title_el is not None else ""
    if not title:
        title = extract_text(long_title_el) if long_title_el is not None else ""
    long_title = extract_text(long_title_el) if long_title_el is not None else ""

    # Act ID
    act_id = xml_path.stem  # filename without extension
    chapter = ident.find("Chapter")
    if chapter is not None:
        cn = chapter.find("ConsolidatedNumber")
        if cn is not None:
            act_id = extract_text(cn) or act_id

    # For regulations, use InstrumentNumber
    if is_regulation:
        instr = ident.find("InstrumentNumber")
        if instr is not None:
            act_id = extract_text(instr) or act_id

    # Citation
    citation = ""
    if chapter is not None:
        cn = chapter.find("ConsolidatedNumber")
        if cn is not None:
            official = cn.get("official", "")
            num = extract_text(cn)
            if official == "yes":
                # Try to build RSC citation
                citation = f"R.S.C., 1985, c. {num}"
        # Check for AnnualStatuteId
        annual = chapter.find("AnnualStatuteId")
        if annual is not None:
            year_el = annual.find("YYYY")
            num_el = annual.find("AnnualStatuteNumber")
            if year_el is not None and num_el is not None:
                citation = f"S.C. {extract_text(year_el)}, c. {extract_text(num_el)}"

    # French title (look up from fra/ for both acts and regulations)
    french_title = get_french_title(xml_path.stem, is_regulation)

    # Build markdown body
    body_lines = []
    body_lines.append(f"# {title}")
    body_lines.append("")
    if long_title and long_title != title:
        body_lines.append(f"*{long_title}*")
        body_lines.append("")
    if citation:
        body_lines.append(f"**{citation}**")
        body_lines.append("")

    # Process Body
    body_el = root.find("Body")
    if body_el is not None:
        for child in body_el:
            child_tag = etree.QName(child.tag).localname if isinstance(child.tag, str) else ""
            if child_tag == "Heading":
                body_lines.extend(convert_heading(child))
            elif child_tag == "Section":
                body_lines.extend(convert_section(child))
            elif child_tag == "Definition":
                body_lines.extend(convert_definition(child))
            # Skip other elements (tables, formulas, etc.) for now

    # Process Schedules (brief)
    for schedule in root.findall("Schedule"):
        label_el = schedule.find(".//Label")
        title_el = schedule.find(".//TitleText")
        s_label = extract_text(label_el) if label_el is not None else "Schedule"
        s_title = extract_text(title_el) if title_el is not None else ""
        body_lines.append(f"## {s_label}")
        if s_title:
            body_lines.append(f"### {s_title}")
        body_lines.append("")
        # Include any direct text in schedule
        for form_group in schedule.findall(".//FormGroup"):
            for text_el in form_group.findall(".//Text"):
                t = extract_text(text_el)
                if t:
                    body_lines.append(t)
                    body_lines.append("")

    md_body = "\n".join(body_lines)

    # Build frontmatter
    source_url = f"https://laws-lois.justice.gc.ca/eng/acts/{act_id}/"
    if is_regulation:
        source_url = f"https://laws-lois.justice.gc.ca/eng/regulations/{act_id}/"

    meta = {
        "title": title,
        "title_fr": french_title,
        "id": act_id,
        "type": doc_type,
        "citation": citation,
        "current_to_date": current_to,
        "last_amended_date": last_amended,
        "status": "in force" if in_force == "yes" else "repealed",
        "source_url": source_url,
    }
    if is_regulation:
        meta["enabling_authority"] = get_regulation_enabling_authority(root)

    return {"meta": meta, "body": md_body, "id": act_id, "type": doc_type}


def write_frontmatter(meta: dict) -> str:
    """Render YAML frontmatter."""
    lines = ["---"]
    for key, value in meta.items():
        # Quote strings that contain colons or special chars
        if isinstance(value, str) and (":" in value or '"' in value or "\n" in value):
            escaped = value.replace('"', '\\"')
            lines.append(f'{key}: "{escaped}"')
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines)


def write_act(result: dict):
    """Write a parsed act/regulation to its markdown file."""
    act_id = result["id"]
    doc_type = result["type"]

    if doc_type == "Regulation":
        # Sanitize regulation ID for filesystem (replace / with -)
        safe_id = act_id.replace("/", "-").replace(" ", "-")
        out_dir = OUT_DIR / "regulations" / safe_id
        out_file = out_dir / "regulation.md"
    else:
        out_dir = OUT_DIR / "acts" / act_id
        out_file = out_dir / "act.md"

    out_dir.mkdir(parents=True, exist_ok=True)

    frontmatter = write_frontmatter(result["meta"])
    content = frontmatter + "\n\n" + result["body"] + "\n"

    out_file.write_text(content, encoding="utf-8")
    print(f"  Wrote {out_file} ({len(content)} bytes)")


def main():
    eng_acts_dir = XML_DIR / "eng" / "acts"
    eng_regs_dir = XML_DIR / "eng" / "regulations"

    if not eng_acts_dir.exists():
        print(f"ERROR: {eng_acts_dir} not found. Run scripts/fetch_xml.py first.",
              file=sys.stderr)
        sys.exit(1)

    acts_converted = 0
    acts_skipped = 0
    regs_converted = 0
    regs_skipped = 0

    # --- Convert ALL Acts ---
    act_xmls = sorted(eng_acts_dir.glob("*.xml"))
    print(f"Converting {len(act_xmls)} Acts from {eng_acts_dir} ...")

    for xml_path in act_xmls:
        act_id = xml_path.stem
        try:
            result = parse_act(xml_path)
        except Exception as e:
            print(f"  WARNING: Failed to parse act {act_id}: {e}", file=sys.stderr)
            acts_skipped += 1
            continue
        if result is None:
            acts_skipped += 1
            continue
        write_act(result)
        acts_converted += 1

    print(f"  Acts: {acts_converted} converted, {acts_skipped} skipped")

    # --- Convert ALL Regulations ---
    if eng_regs_dir.exists():
        reg_xmls = sorted(eng_regs_dir.glob("*.xml"))
        print(f"Converting {len(reg_xmls)} Regulations from {eng_regs_dir} ...")

        for xml_path in reg_xmls:
            reg_id = xml_path.stem
            try:
                result = parse_act(xml_path)
            except Exception as e:
                print(f"  WARNING: Failed to parse regulation {reg_id}: {e}",
                      file=sys.stderr)
                regs_skipped += 1
                continue
            if result is None:
                regs_skipped += 1
                continue
            write_act(result)
            regs_converted += 1

        print(f"  Regulations: {regs_converted} converted, {regs_skipped} skipped")
    else:
        print(f"  No regulations directory found at {eng_regs_dir}")

    total = acts_converted + regs_converted
    print(f"\nTotal: {total} documents converted "
          f"({acts_converted} Acts, {regs_converted} Regulations).")


if __name__ == "__main__":
    main()
