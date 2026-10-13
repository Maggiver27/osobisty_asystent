"""Pliki asystenta na dysku tego komputera: PDF, dokument Word (.docx) i JPG z tekstu, oraz wgrane pliki."""

from __future__ import annotations

import math
import uuid
import zipfile
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import StoredFile, utcnow
from .reports import _pdf_escape

KINDS = {"pdf": "application/pdf", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "jpg": "image/jpeg"}
UPLOADS = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": KINDS["docx"],
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "txt": "text/plain",
}
MAX_BYTES = 8_000_000

# 5-bit rows, 7 rows. Brakujące znaki rysujemy jako „?”.
_FONT = {
    " ": [0, 0, 0, 0, 0, 0, 0],
    "?": [14, 17, 1, 2, 4, 0, 4],
    ".": [0, 0, 0, 0, 0, 12, 12],
    "-": [0, 0, 0, 31, 0, 0, 0],
    ":": [0, 12, 12, 0, 12, 12, 0],
    "/": [1, 2, 4, 8, 16, 0, 0],
    "0": [14, 17, 19, 21, 25, 17, 14],
    "1": [4, 12, 4, 4, 4, 4, 14],
    "2": [14, 17, 1, 2, 4, 8, 31],
    "3": [30, 1, 1, 14, 1, 1, 30],
    "4": [2, 6, 10, 18, 31, 2, 2],
    "5": [31, 16, 30, 1, 1, 17, 14],
    "6": [6, 8, 16, 30, 17, 17, 14],
    "7": [31, 1, 2, 4, 8, 8, 8],
    "8": [14, 17, 17, 14, 17, 17, 14],
    "9": [14, 17, 17, 15, 1, 2, 12],
    "A": [14, 17, 17, 31, 17, 17, 17],
    "B": [30, 17, 17, 30, 17, 17, 30],
    "C": [14, 17, 16, 16, 16, 17, 14],
    "D": [30, 17, 17, 17, 17, 17, 30],
    "E": [31, 16, 16, 30, 16, 16, 31],
    "F": [31, 16, 16, 30, 16, 16, 16],
    "G": [14, 17, 16, 23, 17, 17, 14],
    "H": [17, 17, 17, 31, 17, 17, 17],
    "I": [14, 4, 4, 4, 4, 4, 14],
    "J": [7, 2, 2, 2, 2, 18, 12],
    "K": [17, 18, 20, 24, 20, 18, 17],
    "L": [16, 16, 16, 16, 16, 16, 31],
    "M": [17, 27, 21, 21, 17, 17, 17],
    "N": [17, 25, 21, 19, 17, 17, 17],
    "O": [14, 17, 17, 17, 17, 17, 14],
    "P": [30, 17, 17, 30, 16, 16, 16],
    "Q": [14, 17, 17, 17, 21, 18, 13],
    "R": [30, 17, 17, 30, 20, 18, 17],
    "S": [14, 17, 16, 14, 1, 17, 14],
    "T": [31, 4, 4, 4, 4, 4, 4],
    "U": [17, 17, 17, 17, 17, 17, 14],
    "V": [17, 17, 17, 17, 17, 10, 4],
    "W": [17, 17, 17, 21, 21, 21, 10],
    "X": [17, 17, 10, 4, 10, 17, 17],
    "Y": [17, 17, 10, 4, 4, 4, 4],
    "Z": [31, 1, 2, 4, 8, 16, 31],
}


class FileError(ValueError):
    pass


def _ascii(text: str) -> str:
    table = str.maketrans({"ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n", "ó": "o", "ś": "s", "ź": "z", "ż": "z", "Ą": "A", "Ć": "C", "Ę": "E", "Ł": "L", "Ń": "N", "Ó": "O", "Ś": "S", "Ź": "Z", "Ż": "Z"})
    return text.translate(table)


def text_pdf(lines: list[str]) -> bytes:
    page = [line[:110] for line in lines[:40]] or [" "]
    commands = ["BT", "/F1 11 Tf", "50 800 Td", "16 TL"]
    for index, line in enumerate(page):
        if index:
            commands.append("T*")
        commands.append(f"({_pdf_escape(line)}) Tj")
    commands.append("ET")
    stream = "\n".join(commands).encode("latin-1", "replace")
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"
    content = b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
    page_body = b"<< /Type /Page /Parent 3 0 R /MediaBox [0 0 595 842] /Contents 2 0 R /Resources << /Font << /F1 1 0 R >> >> >>"
    pages = b"<< /Type /Pages /Count 1 /Kids [4 0 R] >>"
    catalog = b"<< /Type /Catalog /Pages 3 0 R >>"
    objects = [font, content, pages, page_body, catalog]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{index} 0 obj\n".encode())
        out.extend(body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    out.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode())
    out.extend(f"trailer << /Size {len(objects) + 1} /Root 5 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(out)


def text_docx(lines: list[str]) -> bytes:
    paragraphs = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{escape(line)}</w:t></w:r></w:p>" for line in lines[:200]) or "<w:p/>"
    document = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<w:document xmlns:w=\"http://schemas.openxmlformats.org/wordprocessingml/2006/main\"><w:body>"
        f"{paragraphs}<w:sectPr/></w:body></w:document>"
    )
    content_types = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Types xmlns=\"http://schemas.openxmlformats.org/package/2006/content-types\">"
        "<Default Extension=\"rels\" ContentType=\"application/vnd.openxmlformats-package.relationships+xml\"/>"
        "<Default Extension=\"xml\" ContentType=\"application/xml\"/>"
        "<Override PartName=\"/word/document.xml\" ContentType=\"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml\"/>"
        "</Types>"
    )
    rels = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>"
        "<Relationships xmlns=\"http://schemas.openxmlformats.org/package/2006/relationships\">"
        "<Relationship Id=\"rId1\" Type=\"http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument\" Target=\"word/document.xml\"/>"
        "</Relationships>"
    )
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def _bits(width: int, height: int, text: str) -> bytearray:
    pixels = bytearray([255]) * (width * height * 3)
    y = 8
    for raw in text.splitlines() or [""]:
        x = 8
        for char in _ascii(raw)[:60]:
            glyph = _FONT.get(char.upper(), _FONT["?"])
            for row, bits in enumerate(glyph):
                for col in range(5):
                    if bits & (1 << (4 - col)):
                        px = (y + row) * width + (x + col)
                        pixels[px * 3 : px * 3 + 3] = b"\x14\x1c\x2e"
            x += 6
            if x > width - 16:
                break
        y += 10
        if y > height - 16:
            break
    return pixels


def _jpeg(width: int, height: int, rgb: bytes) -> bytes:
    """Baseline JPEG, jeden kanał Y. Wystarcza, żeby telefon i komputer otworzyły plik z tekstem."""
    quant = [
        16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56, 14, 17, 22, 29, 51, 87, 80, 62,
        18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92, 49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99,
    ]
    dc_bits = [0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0]
    dc_val = list(range(12))
    ac_bits = [0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125]
    ac_val = [
        0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51, 0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xA1, 0x08,
        0x23, 0x42, 0xB1, 0xC1, 0x15, 0x52, 0xD1, 0xF0, 0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0A, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x25, 0x26, 0x27, 0x28,
        0x29, 0x2A, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4A, 0x53, 0x54, 0x55, 0x56, 0x57, 0x58, 0x59,
        0x5A, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
        0x8A, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9A, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6,
        0xB7, 0xB8, 0xB9, 0xBA, 0xC2, 0xC3, 0xC4, 0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0xD8, 0xD9, 0xDA, 0xE1, 0xE2,
        0xE3, 0xE4, 0xE5, 0xE6, 0xE7, 0xE8, 0xE9, 0xEA, 0xF1, 0xF2, 0xF3, 0xF4, 0xF5, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA,
    ]

    def codes(bits: list[int], values: list[int]) -> dict[int, tuple[int, int]]:
        table: dict[int, tuple[int, int]] = {}
        code = 0
        index = 0
        for length, count in enumerate(bits, start=1):
            for _ in range(count):
                table[values[index]] = (code, length)
                code += 1
                index += 1
            code <<= 1
        return table

    dc_code = codes(dc_bits, dc_val)
    ac_code = codes(ac_bits, ac_val)
    zig = [
        (0, 0), (0, 1), (1, 0), (2, 0), (1, 1), (0, 2), (0, 3), (1, 2), (2, 1), (3, 0), (4, 0), (3, 1), (2, 2), (1, 3), (0, 4), (0, 5),
        (1, 4), (2, 3), (3, 2), (4, 1), (5, 0), (6, 0), (5, 1), (4, 2), (3, 3), (2, 4), (1, 5), (0, 6), (0, 7), (1, 6), (2, 5), (3, 4),
        (4, 3), (5, 2), (6, 1), (7, 0), (7, 1), (6, 2), (5, 3), (4, 4), (3, 5), (2, 6), (1, 7), (2, 7), (3, 6), (4, 5), (5, 4), (6, 3),
        (7, 2), (7, 3), (6, 4), (5, 5), (4, 6), (3, 7), (4, 7), (5, 6), (6, 5), (7, 4), (7, 5), (6, 6), (5, 7), (6, 7), (7, 6), (7, 7),
    ]
    stream = BitWriter()
    previous = 0
    for by in range(0, height, 8):
        for bx in range(0, width, 8):
            block = [[0.0] * 8 for _ in range(8)]
            for y in range(8):
                for x in range(8):
                    i = ((by + y) * width + (bx + x)) * 3
                    y8 = (rgb[i] * 0.299 + rgb[i + 1] * 0.587 + rgb[i + 2] * 0.114) - 128
                    block[y][x] = y8
            coeffs = _dct(block)
            zz = [int(coeffs[y][x] / quant[n] + (0.5 if coeffs[y][x] >= 0 else -0.5)) for n, (y, x) in enumerate(zig)]
            diff = zz[0] - previous
            previous = zz[0]
            _write_coeff(stream, dc_code, diff)
            end = 63
            while end > 0 and zz[end] == 0:
                end -= 1
            run = 0
            for value in zz[1 : end + 1]:
                if value == 0:
                    run += 1
                    continue
                while run > 15:
                    stream.write(*ac_code[0xF0])
                    run -= 16
                stream.write(*ac_code[(run << 4) | _category(value)])
                stream.write(_magnitude(value), _category(value))
                run = 0
            if end < 63:
                stream.write(*ac_code[0x00])
    stream.pad()
    return _jpeg_container(width, height, quant, dc_bits, dc_val, ac_bits, ac_val, stream.data)


def text_jpg(text: str) -> bytes:
    width, height = 320, 160
    return _jpeg(width, height, bytes(_bits(width, height, text or " ")))


def render(kind: str, text: str) -> tuple[bytes, str]:
    if kind not in KINDS:
        raise FileError("rodzaj pliku: pdf, docx albo jpg")
    lines = [line.rstrip() for line in (text or "").splitlines()] or [""]
    if kind == "pdf":
        return text_pdf(lines), KINDS[kind]
    if kind == "docx":
        return text_docx(lines), KINDS[kind]
    return text_jpg("\n".join(lines)), KINDS[kind]


def as_dict(row: StoredFile) -> dict:
    return {"id": row.id, "name": row.name, "media": row.media, "size": row.size, "created_at": row.created_at.isoformat()}


def items(db: Session) -> list[dict]:
    rows = db.scalars(select(StoredFile).order_by(StoredFile.id.desc()))
    return [as_dict(row) for row in rows]


def create(db: Session, directory: Path, kind: str, name: str, text: str) -> dict:
    data, media = render(kind, text)
    safe = _name(name, kind)
    return _store(db, directory, safe, media, data)


def upload(db: Session, directory: Path, name: str, data: bytes) -> dict:
    if len(data) > MAX_BYTES:
        raise FileError("plik jest większy niż 8 MB")
    if not data:
        raise FileError("pusty plik")
    suffix = Path(name).suffix.lower().lstrip(".")
    if suffix not in UPLOADS:
        raise FileError("dozwolone: pdf, doc, docx, jpg, jpeg, png, txt")
    return _store(db, directory, _name(name, suffix if suffix != "jpeg" else "jpg"), UPLOADS[suffix], data)


def path_for(db: Session, directory: Path, file_id: int) -> tuple[StoredFile, Path]:
    row = db.get(StoredFile, file_id)
    if row is None:
        raise FileError("nie ma takiego pliku")
    target = directory / row.stored_name
    if not target.is_file():
        raise FileError("brak pliku na dysku")
    return row, target


def _store(db: Session, directory: Path, name: str, media: str, data: bytes) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{Path(name).suffix.lower()}"
    (directory / stored).write_bytes(data)
    row = StoredFile(name=name, media=media, stored_name=stored, size=len(data), created_at=utcnow())
    db.add(row)
    db.commit()
    db.refresh(row)
    return as_dict(row)


def _name(name: str, suffix: str) -> str:
    stem = "".join(ch if ch.isalnum() or ch in " ._-()" else "-" for ch in (name or "plik").strip())[:80] or "plik"
    if not stem.lower().endswith(f".{suffix}"):
        stem = f"{stem}.{suffix}"
    return stem


def _dct(block: list[list[float]]) -> list[list[float]]:
    out = [[0.0] * 8 for _ in range(8)]
    for v in range(8):
        for u in range(8):
            total = 0.0
            for y in range(8):
                for x in range(8):
                    total += block[y][x] * math.cos((2 * x + 1) * u * math.pi / 16) * math.cos((2 * y + 1) * v * math.pi / 16)
            cu = 1 / math.sqrt(2) if u == 0 else 1
            cv = 1 / math.sqrt(2) if v == 0 else 1
            out[v][u] = 0.25 * cu * cv * total
    return out


def _category(value: int) -> int:
    value = abs(value)
    bits = 0
    while value:
        value >>= 1
        bits += 1
    return bits


def _magnitude(value: int) -> int:
    bits = _category(value)
    return value if value >= 0 else value + (1 << bits) - 1


def _write_coeff(stream: "BitWriter", table: dict[int, tuple[int, int]], value: int) -> None:
    cat = _category(value)
    stream.write(*table[cat])
    if cat:
        stream.write(_magnitude(value), cat)


def _jpeg_container(width: int, height: int, quant: list[int], dc_bits, dc_val, ac_bits, ac_val, scan: bytes) -> bytes:
    def chunk(marker: bytes, body: bytes = b"") -> bytes:
        return marker + (len(body) + 2).to_bytes(2, "big") + body if body else marker

    dqt = bytes([0]) + bytes(quant)
    sof = bytes([8, height >> 8, height & 255, width >> 8, width & 255, 1, 1, 0x11, 0])
    dht = b"\x00" + bytes(dc_bits) + bytes(dc_val) + b"\x10" + bytes(ac_bits) + bytes(ac_val)
    sos = bytes([1, 1, 0, 0, 63, 0])
    return b"\xff\xd8" + chunk(b"\xff\xdb", dqt) + chunk(b"\xff\xc0", sof) + chunk(b"\xff\xc4", dht) + chunk(b"\xff\xda", sos) + scan + b"\xff\xd9"


class BitWriter:
    def __init__(self) -> None:
        self.data = bytearray()
        self._acc = 0
        self._n = 0

    def write(self, value: int, length: int) -> None:
        for shift in range(length - 1, -1, -1):
            self._acc = (self._acc << 1) | ((value >> shift) & 1)
            self._n += 1
            if self._n == 8:
                self.data.append(self._acc)
                if self._acc == 0xFF:
                    self.data.append(0x00)
                self._acc = 0
                self._n = 0

    def pad(self) -> None:
        if self._n:
            self.write((1 << (8 - self._n)) - 1, 8 - self._n)
