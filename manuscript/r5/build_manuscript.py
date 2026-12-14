"""Build Manuscript.docx (and optionally Manuscript.pdf) from Manuscript.md using portable paths."""
import argparse
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"

ET.register_namespace("w", W_NS)
ET.register_namespace("a", A_NS)
ET.register_namespace("wp", WP_NS)


def wtag(name: str) -> str:
    return f"{{{W_NS}}}{name}"


def p_text(p: ET.Element) -> str:
    return "".join(t.text or "" for t in p.findall(f".//{wtag('t')}"))


def ensure_ppr(p: ET.Element) -> ET.Element:
    ppr = p.find(wtag("pPr"))
    if ppr is None:
        ppr = ET.Element(wtag("pPr"))
        p.insert(0, ppr)
    return ppr


def set_pstyle(p: ET.Element, style_id: str, keep_next: bool | None = None, jc: str | None = None) -> None:
    ppr = ensure_ppr(p)
    ps = ppr.find(wtag("pStyle"))
    if ps is None:
        ps = ET.Element(wtag("pStyle"))
        ppr.insert(0, ps)
    ps.set(wtag("val"), style_id)
    if keep_next is not None:
        kn = ppr.find(wtag("keepNext"))
        if keep_next:
            if kn is None:
                ppr.append(ET.Element(wtag("keepNext")))
        else:
            if kn is not None:
                ppr.remove(kn)
    if jc is not None:
        j = ppr.find(wtag("jc"))
        if j is None:
            j = ET.Element(wtag("jc"))
            ppr.append(j)
        j.set(wtag("val"), jc)


def set_tc_prop(tc: ET.Element, width_dxa: int, fill_hex: str, grid_span: int = 1) -> None:
    tcpr = tc.find(wtag("tcPr"))
    if tcpr is None:
        tcpr = ET.Element(wtag("tcPr"))
        tc.insert(0, tcpr)
    for tag_name in ("tcW", "shd", "gridSpan", "vAlign", "tcBorders"):
        for old in tcpr.findall(wtag(tag_name)):
            tcpr.remove(old)

    tcw = ET.Element(wtag("tcW"))
    tcw.set(wtag("w"), str(width_dxa))
    tcw.set(wtag("type"), "dxa")
    tcpr.append(tcw)

    if grid_span > 1:
        gs = ET.Element(wtag("gridSpan"))
        gs.set(wtag("val"), str(grid_span))
        tcpr.append(gs)

    va = ET.Element(wtag("vAlign"))
    va.set(wtag("val"), "center")
    tcpr.append(va)

    shd = ET.Element(wtag("shd"))
    shd.set(wtag("val"), "clear")
    shd.set(wtag("color"), "auto")
    shd.set(wtag("fill"), fill_hex)
    tcpr.append(shd)


def add_cell_bottom_border(tc: ET.Element, color: str = "E1EAE6", sz: str = "4") -> None:
    tcpr = tc.find(wtag("tcPr"))
    borders = ET.Element(wtag("tcBorders"))
    bottom = ET.Element(wtag("bottom"))
    bottom.set(wtag("val"), "single")
    bottom.set(wtag("sz"), sz)
    bottom.set(wtag("space"), "0")
    bottom.set(wtag("color"), color)
    borders.append(bottom)
    tcpr.append(borders)


def style_table(
    tbl: ET.Element,
    col_widths: list[int],
    alignments: list[str],
    allow_group_rows: bool = False,
    vpad: int = 86,
) -> None:
    tblpr = tbl.find(wtag("tblPr"))
    if tblpr is None:
        tblpr = ET.Element(wtag("tblPr"))
        tbl.insert(0, tblpr)
    for child_name in ("tblW", "jc", "tblLayout", "tblCellMar", "tblBorders", "tblStyle"):
        for old in tblpr.findall(wtag(child_name)):
            tblpr.remove(old)

    tblw = ET.Element(wtag("tblW"))
    tblw.set(wtag("w"), "0")
    tblw.set(wtag("type"), "auto")
    tblpr.append(tblw)

    jc = ET.Element(wtag("jc"))
    jc.set(wtag("val"), "center")
    tblpr.append(jc)

    layout = ET.Element(wtag("tblLayout"))
    layout.set(wtag("type"), "fixed")
    tblpr.append(layout)

    borders = ET.Element(wtag("tblBorders"))
    for bname in ("top", "bottom"):
        b = ET.Element(wtag(bname))
        b.set(wtag("val"), "single")
        b.set(wtag("sz"), "8")
        b.set(wtag("space"), "0")
        b.set(wtag("color"), "155E59")
        borders.append(b)
    for bname in ("left", "right", "insideH", "insideV"):
        b = ET.Element(wtag(bname))
        b.set(wtag("val"), "none")
        borders.append(b)
    tblpr.append(borders)

    mar = ET.Element(wtag("tblCellMar"))
    for side, val in (("top", str(vpad)), ("bottom", str(vpad)), ("left", "72"), ("right", "72")):
        s = ET.Element(wtag(side))
        s.set(wtag("w"), val)
        s.set(wtag("type"), "dxa")
        mar.append(s)
    tblpr.append(mar)

    tblgrid = tbl.find(wtag("tblGrid"))
    if tblgrid is not None:
        tbl.remove(tblgrid)
    tblgrid = ET.Element(wtag("tblGrid"))
    for w in col_widths:
        gc = ET.Element(wtag("gridCol"))
        gc.set(wtag("w"), str(w))
        tblgrid.append(gc)
    tblpr_idx = list(tbl).index(tblpr)
    tbl.insert(tblpr_idx + 1, tblgrid)

    rows = tbl.findall(wtag("tr"))
    data_stripe = 0
    for r_idx, tr in enumerate(rows):
        trpr = tr.find(wtag("trPr"))
        if trpr is None:
            trpr = ET.Element(wtag("trPr"))
            tr.insert(0, trpr)
        for old_name in ("cantSplit", "tblHeader"):
            for old in trpr.findall(wtag(old_name)):
                trpr.remove(old)
        trpr.append(ET.Element(wtag("cantSplit")))

        tcs = tr.findall(wtag("tc"))
        if r_idx == 0:
            trpr.append(ET.Element(wtag("tblHeader")))
            for c_idx, tc in enumerate(tcs):
                set_tc_prop(tc, col_widths[c_idx], "155E59")
                for p in tc.findall(wtag("p")):
                    set_pstyle(p, "Columnlabel", jc=alignments[c_idx])
                    for r in p.findall(wtag("r")):
                        rpr = r.find(wtag("rPr"))
                        if rpr is None:
                            rpr = ET.Element(wtag("rPr"))
                            r.insert(0, rpr)
                        for clr in rpr.findall(wtag("color")):
                            rpr.remove(clr)
            continue

        cell_texts = ["".join(t.text or "" for t in tc.findall(f".//{wtag('t')}")).strip() for tc in tcs]
        is_group = allow_group_rows and len(tcs) > 1 and bool(cell_texts[0]) and all(x == "" for x in cell_texts[1:])
        if is_group:
            for extra_tc in tcs[1:]:
                tr.remove(extra_tc)
            set_tc_prop(tcs[0], sum(col_widths), "DAE9E2", grid_span=len(col_widths))
            for p in tcs[0].findall(wtag("p")):
                set_pstyle(p, "Grouprow", keep_next=True, jc="left")
            data_stripe = 0
        else:
            fill = "F5F8F6" if data_stripe % 2 == 0 else "FFFFFF"
            data_stripe += 1
            for c_idx, tc in enumerate(tcs):
                set_tc_prop(tc, col_widths[c_idx], fill)
                add_cell_bottom_border(tc, color="E1EAE6", sz="4")
                for p in tc.findall(wtag("p")):
                    set_pstyle(p, "Tablecell", jc=alignments[c_idx])


ALT_TEXTS = [
    "Two-panel time-series chart from 1970 to 2026. Panel A shows realized person-years at ages 18 to 99 rising from 12,828 in 1970 to 28,081 in 2016 and easing to 26,454 in 2026. Panel B shows recorded deaths rising alongside one-year-holdout WHO July expected counts and 95 percent prediction intervals, with 298 observed versus 301.3 expected in 2026.",
    "Two-panel standardized mortality ratio chart from 2000 to 2026. Panel A compares annual unweighted SMRs for ages 18 to 64 and ages 65 to 99, with 2026 confidence intervals spanning 1.0. Panel B shows the separate raw-sitelink weighted SMR with its dispersion-calibrated 95 percent prediction band and 2026 ratio 0.979.",
    "Horizontal interval chart comparing recorded and expected deaths from 1 January to 10 December at ages 18 to 99 in 2016 (250 recorded versus 245 expected, 95 percent prediction interval 198 to 291) and 2026 (298 recorded versus 301 expected, interval 260 to 343).",
    "Two-panel sensitivity chart. Panel A plots the 2000 to 2026 annual WHO July SMR series with the 2020 COVID-19 positive control at 1.180 and 2026 at 0.989. Panel B shows 2026 SMRs and 95 percent prediction intervals across ten selected reference windows and smoothers, all enclosing 1.0.",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", action="store_true", help="Also export Manuscript.pdf using LibreOffice soffice.")
    args = parser.parse_args()

    workdir = Path(__file__).resolve().parent
    ref_docx = workdir / "ref_manuscript_template.docx"
    out_docx = workdir / "Manuscript.docx"

    with tempfile.TemporaryDirectory() as tmpdir:
        raw_docx = Path(tmpdir) / "pandoc_raw_manuscript.docx"
        subprocess.run(
            [
                "pandoc",
                "Manuscript.md",
                "--from",
                "markdown+tex_math_dollars-implicit_figures",
                "--to",
                "docx",
                f"--reference-doc={ref_docx}",
                "-o",
                str(raw_docx),
            ],
            cwd=workdir,
            check=True,
        )

        with zipfile.ZipFile(raw_docx, "r") as zin:
            files = {name: zin.read(name) for name in zin.namelist()}

    doc_root = ET.fromstring(files["word/document.xml"])
    body = doc_root.find(wtag("body"))

    in_abstract = False
    in_refs = False
    tbl_idx = 0
    fig_idx = 0
    table_specs = [
        ([2080, 1150, 1070, 800, 1500, 1950, 850], ["left", "right", "right", "right", "right", "right", "right"], False, 86),
        ([1850, 1500, 1550, 4500], ["left", "left", "left", "left"], False, 82),
        ([5000, 1100, 1100, 1100, 1100], ["left", "right", "right", "right", "right"], True, 44),
    ]

    for el in list(body):
        tag = el.tag.split("}")[-1]
        if tag == "p":
            txt = p_text(el).strip()
            ppr = el.find(wtag("pPr"))
            cur_style = ""
            if ppr is not None:
                ps = ppr.find(wtag("pStyle"))
                if ps is not None:
                    cur_style = ps.get(wtag("val"), "")

            if cur_style == "Title":
                continue

            if txt.startswith("David Seymour") or txt.startswith("OPL Advisory Ltd") or txt.startswith("Submission-ready manuscript"):
                set_pstyle(el, "Authorline", keep_next=txt.startswith("David") or txt.startswith("OPL"))
                continue

            if cur_style in ("Heading1", "Heading2", "Heading3"):
                set_pstyle(el, cur_style, keep_next=True)
                in_abstract = (txt == "Abstract")
                in_refs = (txt == "References")
                continue

            if in_abstract:
                if txt.startswith("Keywords."):
                    set_pstyle(el, "Keywordsline", keep_next=False)
                    in_abstract = False
                else:
                    set_pstyle(el, "Abstracttext", keep_next=False)
                continue

            if txt.startswith("Table 1.") or txt.startswith("Table 2.") or txt.startswith("Table S1."):
                set_pstyle(el, "Tableheading", keep_next=True)
                continue

            if txt.startswith("Table note.") or re.match(r"^Figure \d+\.", txt):
                set_pstyle(el, "Figureandtablenote", keep_next=False)
                continue

            if txt == "59f5fca027723561536cac474c2c8f82948776da17dad177cd215c04360e6aff":
                set_pstyle(el, "Digest", keep_next=False)
                continue

            if el.find(f".//{wtag('drawing')}") is not None:
                set_pstyle(el, "Figureimage", keep_next=True, jc="center")
                for docpr in el.findall(f".//{{{WP_NS}}}docPr"):
                    if fig_idx < len(ALT_TEXTS):
                        docpr.set("descr", ALT_TEXTS[fig_idx])
                        docpr.set("title", f"Figure {fig_idx + 1}")
                        fig_idx += 1
                for ext_tag in (f"{{{WP_NS}}}extent", f"{{{A_NS}}}ext"):
                    for ext in el.findall(f".//{ext_tag}"):
                        cx = int(ext.get("cx", "0"))
                        cy = int(ext.get("cy", "0"))
                        max_cx = 5669280
                        if cx > max_cx and cx > 0:
                            scale = max_cx / cx
                            ext.set("cx", str(max_cx))
                            ext.set("cy", str(int(round(cy * scale))))
                continue

            if in_refs and txt:
                set_pstyle(el, "Bibliography", keep_next=False)
                continue

            if cur_style == "FirstParagraph":
                set_pstyle(el, "BodyText")
                continue

        elif tag == "tbl":
            widths, aligns, allow_grp, vpad = table_specs[tbl_idx]
            style_table(el, widths, aligns, allow_group_rows=allow_grp, vpad=vpad)
            tbl_idx += 1

    files["word/document.xml"] = ET.tostring(doc_root, encoding="utf-8", xml_declaration=True)
    with zipfile.ZipFile(out_docx, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in files.items():
            zout.writestr(name, data)

    print(f"Rebuilt {out_docx} cleanly (styled {tbl_idx} tables, alt-tagged {fig_idx} figures).")

    if args.pdf:
        soffice = shutil.which("soffice") or "/Applications/LibreOffice.app/Contents/MacOS/soffice"
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(workdir), str(out_docx)],
            check=True,
        )
        print(f"Exported {workdir / 'Manuscript.pdf'}.")


if __name__ == "__main__":
    main()
