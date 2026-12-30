"""PNG 파일의 가로·세로 크기를 읽는다."""
import struct


def size(path):
    b = path.read_bytes()[:24]
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"PNG 파일이 아닙니다: {path}")
    return struct.unpack(">II", b[16:24])
