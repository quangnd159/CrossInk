#!/usr/bin/env python3
"""Pack the built-in Chinese UI glyphs into one header.

Input is the raw one-bit output of fontconvert.py for each size. The sizes hold
the same characters, so they share one sorted character list, and their bitmaps
are coded losslessly for lib/EpdFont/CodedGlyph.h. Every glyph is decoded
again here and compared before the header is written.
"""

import re

CONTEXTS = 4096
MAX_WIDTH = 30
MAX_BITMAP_BYTES = 192
READ_AHEAD = 4
TOP = 1 << 24


def parse_face(text):
    """Return (metrics, glyphs) from a fontconvert.py header."""
    start = text.index("Bitmaps[")
    bitmap = bytes(int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]{2}\b", text[start:text.index("};", start)]))
    records = [tuple(map(int, m)) for m in re.findall(r"\{\s*" + r",\s*".join([r"(-?\d+)"] * 7) + r"\s*\}", text)]
    intervals = [tuple(int(v, 0) for v in m)
                 for m in re.findall(r"\{\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+),\s*(0x[0-9A-Fa-f]+|\d+)\s*\}", text)]
    codepoints = [cp for first, last, _ in intervals for cp in range(first, last + 1)]
    footer = text[text.index("EpdFontData "):]
    advance_y, ascender, descender = map(int, re.findall(r"^\s*(-?\d+),", footer, re.M)[1:4])
    if len(records) != len(codepoints) or codepoints != sorted(set(codepoints)) or codepoints[-1] > 0xFFFF:
        raise ValueError("unexpected character table")
    glyphs = []
    for width, height, advance, left, top, length, offset in records:
        if length != (width * height + 7) // 8 or width > MAX_WIDTH or height > 63 or length > MAX_BITMAP_BYTES:
            raise ValueError("glyph does not fit the packed format")
        if not (0 <= advance < 2048 and -32 <= left < 32 and -8 <= top < 56):
            raise ValueError("glyph metrics do not fit the packed format")
        glyphs.append((width, height, advance, left, top, bitmap[offset:offset + length]))
    return (advance_y, ascender, descender), codepoints, glyphs


def pixels(width, height, data):
    """Yield (context, bit) in decoding order. Mirrors codedGlyph::decode()."""
    row1 = row2 = row3 = position = 0
    for _ in range(height):
        row = 0
        for x in range(width):
            shift = width - 1 - x
            context = ((row & 7) << 9) | (((row1 >> shift) & 31) << 4) | (((row2 >> (shift + 1)) & 7) << 1) \
                | ((row3 >> (shift + 2)) & 1)
            bit = data[position >> 3] >> (7 - (position & 7)) & 1
            yield context, bit
            position += 1
            row = row << 1 | bit
        row1, row2, row3 = row << 2, row1, row2


def build_model(faces):
    counts = [[0, 0] for _ in range(CONTEXTS)]
    for glyphs in faces:
        for width, height, _, _, _, data in glyphs:
            for context, bit in pixels(width, height, data):
                counts[context][bit] += 1
    return bytes(min(255, max(1, round(256 * (black + 0.4) / (white + black + 0.8)))) for white, black in counts)


def encode(width, height, data, model):
    low, span, size = 0, 0xFFFFFFFF, 4  # low is an exact integer of `size` bytes
    for context, bit in pixels(width, height, data):
        bound = (span >> 8) * model[context]
        if bit:
            span = bound
        else:
            low += bound
            span -= bound
        while span < TOP:
            low <<= 8
            span <<= 8
            size += 1
    # Keep the shortest prefix that decodes correctly whatever bytes follow it.
    for length in range(size + 1):
        unit = 1 << 8 * (size - length)
        value = -(-low // unit) * unit
        if value + unit <= low + span:
            return value.to_bytes(size, "big")[:length]
    raise ValueError("glyph could not be coded")


def decode(coded, width, height, model):
    code = int.from_bytes(coded[:4], "big")
    at, span, out = 4, 0xFFFFFFFF, 0
    row1 = row2 = row3 = 0
    for _ in range(height):
        row = 0
        for x in range(width):
            shift = width - 1 - x
            context = ((row & 7) << 9) | (((row1 >> shift) & 31) << 4) | (((row2 >> (shift + 1)) & 7) << 1) \
                | ((row3 >> (shift + 2)) & 1)
            bound = (span >> 8) * model[context]
            bit = int(code < bound)
            if bit:
                span = bound
            else:
                code -= bound
                span -= bound
            while span < TOP:
                code = code << 8 | coded[at]
                at += 1
                span <<= 8
            row = row << 1 | bit
            out = out << 1 | bit
        row1, row2, row3 = row << 2, row1, row2
    count = width * height
    return (out << (-count % 8)).to_bytes((count + 7) // 8, "big")


def byte_rows(data):
    return ",\n".join("    " + ", ".join(f"0x{b:02X}" for b in data[i:i + 16]) for i in range(0, len(data), 16))


def pack(faces):
    """faces: {point size: fontconvert.py header text}. Returns the packed header."""
    parsed = {size: parse_face(text) for size, text in sorted(faces.items())}
    codepoints = next(iter(parsed.values()))[1]
    if any(face[1] != codepoints for face in parsed.values()):
        raise ValueError("sizes do not hold the same characters")
    model = build_model([face[2] for face in parsed.values()])
    lines = [
        "/**",
        " * generated by generate-cjk-ui-fonts.py (characters from cjk-ui-charset.txt)",
        " * One-bit Chinese UI glyphs, coded for lib/EpdFont/CodedGlyph.h",
        " */",
        "#pragma once",
        '#include "EpdFontData.h"',
        "",
        f"static const uint16_t cjk_ui_Codepoints[{len(codepoints)}] = {{",
        ",\n".join("    " + ", ".join(f"0x{cp:04X}" for cp in codepoints[i:i + 12])
                    for i in range(0, len(codepoints), 12)),
        "};",
        "",
        f"static const uint8_t cjk_ui_Model[{len(model)}] = {{",
        byte_rows(model),
        "};",
    ]
    for size, ((advance_y, ascender, descender), _, glyphs) in parsed.items():
        stream, records = bytearray(), []
        shared = {}
        for width, height, advance, left, top, data in glyphs:
            key = (width, height, data)
            if key not in shared:
                shared[key] = len(stream)
                stream += encode(width, height, data, model)
            records.append((width, height, advance, left, top, shared[key], data))
        stream += bytes(READ_AHEAD + 4)
        if len(stream) >= 1 << 21:
            raise ValueError("bitmaps exceed the packed offset")
        for width, height, _, _, _, offset, data in records:
            if decode(stream[offset:offset + len(data) * 2 + READ_AHEAD + 8] + bytes(8), width, height, model) != data:
                raise ValueError("coded glyph does not match its source")
        name = f"cjk_ui_{size}"
        lines += [
            "",
            f"static const uint8_t {name}Bitmaps[{len(stream)}] = {{",
            byte_rows(stream),
            "};",
            "",
            f"static const EpdUiGlyph {name}Glyphs[{len(records)}] = {{",
            *(f"    {{{w}, {h}, {a}, {l}, {t}, {o}}}," for w, h, a, l, t, o, _ in records),
            "};",
            "",
            f"static constexpr EpdFontData {name} =",
            f"    codedUiFont({name}Bitmaps, {name}Glyphs, cjk_ui_Codepoints, {len(codepoints)}, cjk_ui_Model, "
            f"{advance_y}, {ascender}, {descender});",
        ]
    return "\n".join(lines) + "\n"
