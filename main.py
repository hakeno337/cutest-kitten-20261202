"""Cutest Kitten Picture Showdown entry.

Writes the entry image (kitten.png, shipped in this repo) to entry.png in
the output directory: $MAKEFUN_OUTPUT_DIR when that env var is set,
otherwise /output. Before writing, the shipped image is validated as a
whole PNG or JPEG (signature/markers, 1024x1024 dimensions, size within
the cap), so a corrupted or swapped file fails loudly instead of
submitting the wrong picture.

Deterministic: the same bytes are written on every run. No network, no
randomness, no timestamps. The output directory is created if missing and
is never removed or cleared; only entry.png inside it is written.
"""

import os
import struct
import sys

DEFAULT_OUTPUT_DIR = "/output"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1_048_576
JPEG_SOI = b"\xff\xd8"
JPEG_EOI = b"\xff\xd9"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Start-of-Frame markers carry the image dimensions (DHT/JPG/DAC excluded).
SOF_MARKERS = frozenset(
    m for m in range(0xC0, 0xD0) if m not in (0xC4, 0xC8, 0xCC)
)
# Markers with no length field / payload.
STANDALONE_MARKERS = frozenset([0x01, 0xD8, 0xD9] + list(range(0xD0, 0xD8)))


def fail(message):
    raise SystemExit("error: kitten.png failed validation: %s" % message)


def jpeg_dimensions(data):
    """Return (width, height) parsed from the JPEG SOF segment."""
    pos = 2  # skip the SOI marker already checked by the caller
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            fail("expected a marker at offset %d" % pos)
        marker = data[pos + 1]
        if marker == 0xFF:  # padding byte before a marker
            pos += 1
            continue
        if marker == 0x00:  # escaped 0xFF inside scan data
            fail("reached scan data before any SOF segment")
        if marker in STANDALONE_MARKERS:
            pos += 2
            continue
        if marker == 0xDA:  # start of scan: SOF must have come before this
            break
        (segment_length,) = struct.unpack_from(">H", data, pos + 2)
        if segment_length < 2 or pos + 2 + segment_length > len(data):
            fail("truncated segment at offset %d" % pos)
        if marker in SOF_MARKERS:
            if segment_length < 7:
                fail("SOF segment too short at offset %d" % pos)
            height, width = struct.unpack_from(">HH", data, pos + 5)
            return width, height
        pos += 2 + segment_length
    fail("no SOF segment found")


def validate(data):
    if len(data) > MAX_BYTES:
        fail("size %d exceeds the %d-byte cap" % (len(data), MAX_BYTES))
    if data.startswith(PNG_SIGNATURE):
        # PNG: dimensions live in the IHDR chunk right after the signature.
        if len(data) < 24 + 4 or data[12:16] != b"IHDR":
            fail("PNG missing IHDR chunk")
        width, height = struct.unpack_from(">II", data, 16)
        if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
            fail(
                "dimensions are %dx%d, expected %dx%d"
                % (width, height, EXPECTED_WIDTH, EXPECTED_HEIGHT)
            )
        return
    if not data.startswith(JPEG_SOI):
        fail("missing JPEG SOI marker (\\xff\\xd8) or PNG signature")
    if not data.endswith(JPEG_EOI):
        fail("missing JPEG EOI marker (\\xff\\xd9)")
    width, height = jpeg_dimensions(data)
    if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
        fail(
            "dimensions are %dx%d, expected %dx%d"
            % (width, height, EXPECTED_WIDTH, EXPECTED_HEIGHT)
        )


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    source_path = os.path.join(here, "kitten.png")
    with open(source_path, "rb") as fh:
        data = fh.read()
    validate(data)
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or DEFAULT_OUTPUT_DIR
    output_path = os.path.join(output_dir, "entry.png")
    os.makedirs(output_dir, exist_ok=True)
    with open(output_path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%d bytes)" % (output_path, len(data)))


if __name__ == "__main__":
    sys.exit(main())
