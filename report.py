"""
report.py - builds the PDF report for the audio steganography project.

Needs:  pip install reportlab numpy

It only formats numbers your own modules already produced. It never touches the
embedding or decoding code, and the secret key is never written to the report.

    snr_db(cover, stego)         -> float | None
    to_bits(values)              -> list[int]
    compare_bits(sent, got)      -> (sent_bits, got_bits, error_positions)
    write_pdf(report, path)      -> path

`report` is a plain dict (see gui.run_attack for how it is filled):
    created, stego_name, cover_name, message,
    snr_db, snr_target, ber_target,
    scenarios: [ {name, ber, errors, total, crc_ok, decoded_msg,
                  sent_bits, got_bits, error_positions} ]
"""
import datetime
import os

import numpy as np

COLS = 32          # bits per row in the bit-stream tables
GROUP = 8          # bits per visual group inside a row


# ----------------------------------------------------------------------------
# Small numeric helpers
# ----------------------------------------------------------------------------
def snr_db(cover, stego):
    """SNR in dB between the cover (signal) and stego - cover (noise).
    Returns None when it cannot be computed."""
    try:
        x = np.asarray(cover, dtype=np.float64)
        y = np.asarray(stego, dtype=np.float64)
        n = min(len(x), len(y))
        x, y = x[:n], y[:n]
        if x.shape != y.shape:                       # e.g. mono vs stereo
            x, y = x.reshape(n, -1), y.reshape(n, -1)
            m = min(x.shape[1], y.shape[1])
            x, y = x[:, :m], y[:, :m]
        noise = float(np.sum((y - x) ** 2))
        signal = float(np.sum(x ** 2))
        if noise <= 0.0:
            return float("inf")
        if signal <= 0.0:
            return None
        return 10.0 * np.log10(signal / noise)
    except Exception:
        return None


def to_bits(values):
    """Turn whatever the encoder/decoder returns into a flat list of 0/1."""
    if isinstance(values, (bytes, bytearray)):
        return [int(b) for b in "".join(f"{byte:08b}" for byte in values)]
    if isinstance(values, str):
        return [int(c) for c in values if c in "01"]
    arr = np.asarray(values).ravel()
    if arr.dtype.kind in "US":                       # array of '0' / '1' strings
        return [int(str(v)) for v in arr if str(v) in ("0", "1")]
    arr = arr.astype(np.float64)
    if np.all((arr == 0) | (arr == 1)):
        return [int(v) for v in arr]
    return [1 if v > 0 else 0 for v in arr]          # soft / bipolar values


def compare_bits(sent, got):
    """Returns (sent_bits, got_bits, positions of the wrong bits, 0-based).
    Bits that exist on only one side count as wrong."""
    s, g = to_bits(sent), to_bits(got)
    n = max(len(s), len(g))
    wrong = [i for i in range(n)
             if i >= len(s) or i >= len(g) or s[i] != g[i]]
    return s, g, wrong


# ----------------------------------------------------------------------------
# PDF
# ----------------------------------------------------------------------------
def _fmt_snr(value):
    if value is None:
        return "n/a"
    return "inf dB" if value == float("inf") else f"{value:.2f} dB"


def _group(bits, wrong, start, end):
    """One row of bits as '0101 ...' groups; wrong bits wrapped in red."""
    out = []
    for i in range(start, end):
        if i and (i - start) % GROUP == 0:
            out.append(" ")
        ch = str(bits[i]) if i < len(bits) else "-"
        out.append(f'<font color="#d11a2a"><b>{ch}</b></font>' if i in wrong else ch)
    return "".join(out)


def write_pdf(report, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (KeepTogether, PageBreak, Paragraph,
                                    SimpleDocTemplate, Spacer, Table, TableStyle)

    red, green, ink = colors.HexColor("#d11a2a"), colors.HexColor("#1f8a4c"), colors.HexColor("#1b1b1b")
    grey, line = colors.HexColor("#6b6b6b"), colors.HexColor("#cfcfcf")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=22, textColor=ink, spaceAfter=2)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=14, textColor=ink,
                        spaceBefore=14, spaceAfter=6)
    h3 = ParagraphStyle("h3", parent=ss["Heading3"], fontSize=11, textColor=ink,
                        spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=grey)
    cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=11)
    mono = ParagraphStyle("mono", parent=cell, fontName="Courier", fontSize=7.6, leading=9.5)

    def status(ok):
        return Paragraph(f'<font color="{"#1f8a4c" if ok else "#d11a2a"}"><b>'
                         f'{"PASS" if ok else "FAIL"}</b></font>', cell)

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title="Audio Steganography Report")
    story = [Paragraph("Audio Steganography Report", h1),
             Paragraph(f"Generated {report.get('created', '')}", small), Spacer(1, 6)]

    info = [["Stego file", report.get("stego_name") or "-"],
            ["Cover song", report.get("cover_name") or "not provided"],
            ["Original message", report.get("message") or "not provided"]]
    t = Table([[Paragraph(f"<b>{a}</b>", cell), Paragraph(str(b), cell)] for a, b in info],
              colWidths=[3.6 * cm, 13.8 * cm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), .4, line),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [t]

    # ---- 3. Audio quality ----------------------------------------------------
    snr, snr_target = report.get("snr_db"), report.get("snr_target", 35)
    story.append(Paragraph("1. Audio Quality Report", h2))
    story.append(Paragraph("Signal-to-Noise Ratio between the original (cover) audio and "
                           "the modified (stego) audio. Higher means the hidden message "
                           "is less audible.", body))
    story.append(Spacer(1, 6))
    ok = snr is not None and snr > snr_target
    rows = [[Paragraph("<b>Metric</b>", cell), Paragraph("<b>Measured</b>", cell),
             Paragraph("<b>Target</b>", cell), Paragraph("<b>Result</b>", cell)],
            [Paragraph("SNR (cover vs stego)", cell), Paragraph(_fmt_snr(snr), cell),
             Paragraph(f"&gt; {snr_target} dB", cell),
             status(ok) if snr is not None else Paragraph("n/a", cell)]]
    t = Table(rows, colWidths=[6 * cm, 4 * cm, 4 * cm, 3.4 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                           ("GRID", (0, 0), (-1, -1), .4, line),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(t)
    if snr is None:
        story.append(Paragraph("No cover song was supplied, so the SNR could not be "
                               "measured.", small))

    # ---- 4. Robustness ---------------------------------------------------------
    scenarios = report.get("scenarios", [])
    ber_target = report.get("ber_target", 0.01)
    story.append(Paragraph("2. Robustness Report", h2))
    story.append(Paragraph("Bit Error Rate measured after the stego audio was attacked "
                           "(low-pass filter at 15 kHz and MP3 compression at 128 kbps). "
                           "BER = wrong bits / total bits.", body))
    story.append(Spacer(1, 6))
    head = ["Attack", "BER", "Wrong bits", "CRC", "Result"]
    rows = [[Paragraph(f"<b>{h}</b>", cell) for h in head]]
    for sc in scenarios:
        ber = sc.get("ber")
        rows.append([
            Paragraph(sc["name"], cell),
            Paragraph("n/a" if ber is None else f"{ber * 100:.3f} %", cell),
            Paragraph("n/a" if ber is None else f"{sc['errors']} / {sc['total']}", cell),
            Paragraph("OK" if sc.get("crc_ok") else "FAIL", cell),
            status(ber < ber_target) if ber is not None else Paragraph("n/a", cell)])
    t = Table(rows, colWidths=[5.6 * cm, 3 * cm, 3.6 * cm, 2.4 * cm, 2.8 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                           ("GRID", (0, 0), (-1, -1), .4, line),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(t)
    story.append(Paragraph(f"Pass mark: BER below {ber_target * 100:g} %. "
                           "CRC says whether the decoded message passed its checksum.", small))
    for sc in scenarios:
        if sc.get("crc_ok"):
            story.append(Paragraph(f"{sc['name']}: decoded message "
                                   f"&quot;{_esc(sc.get('decoded_msg', ''))}&quot;", small))

    # ---- bit streams ------------------------------------------------------------
    with_bits = [sc for sc in scenarios if sc.get("sent_bits") is not None]
    story.append(PageBreak())
    story.append(Paragraph("3. Bit streams: original vs decoded", h2))
    if not with_bits:
        story.append(Paragraph("The original message was not provided, so the bit streams "
                               "could not be compared.", body))
    else:
        story.append(Paragraph(
            f"Each row holds {COLS} bits, in groups of {GROUP}. Wrong decoded bits are shown "
            "in <font color='#d11a2a'><b>red</b></font>; rows with errors are shaded. "
            "The first column is the index of the row's first bit (counting from 0).", body))
    for sc in with_bits:
        sent, got = sc["sent_bits"], sc["got_bits"]
        wrong = set(sc.get("error_positions", []))
        n = max(len(sent), len(got))
        block = [Paragraph(sc["name"], h3)]
        first = f"first error at bit {min(wrong)}" if wrong else "no wrong bits"
        block.append(Paragraph(f"{len(wrong)} wrong bit(s) out of {n}; {first}.", small))
        if len(sent) != len(got):
            block.append(Paragraph(f"Length differs: original {len(sent)} bits, decoded "
                                   f"{len(got)} bits. Missing bits are shown as '-'.", small))
        if wrong:
            shown = sorted(wrong)
            text = ", ".join(map(str, shown[:80])) + (" ..." if len(shown) > 80 else "")
            block.append(Paragraph(f"Wrong bit positions: {text}", small))
        story.append(KeepTogether(block))
        head = [Paragraph(f"<b>{h}</b>", cell) for h in ("Bit #", "Original", "Decoded", "Errors")]
        rows, shade = [head], []
        for r, start in enumerate(range(0, n, COLS), start=1):
            end = min(start + COLS, n)
            bad = sorted(i for i in wrong if start <= i < end)
            rows.append([Paragraph(str(start), mono),
                         Paragraph(_group(sent, set(), start, end), mono),
                         Paragraph(_group(got, wrong, start, end), mono),
                         Paragraph(", ".join(map(str, bad)) if bad else "-", mono)])
            if bad:
                shade.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#fde7e9")))
        t = Table(rows, colWidths=[1.6 * cm, 6.1 * cm, 6.1 * cm, 3.6 * cm], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
                               ("GRID", (0, 0), (-1, -1), .3, line),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                               ("TOPPADDING", (0, 0), (-1, -1), 2),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 2)] + shade))
        story += [t, Spacer(1, 8)]

    doc.build(story)
    return path


def _esc(text):
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def now_text():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")