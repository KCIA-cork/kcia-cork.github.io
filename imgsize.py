"""PNG·JPEG 파일의 가로·세로 크기를 읽는다."""
import struct


def size(path):
    b = path.read_bytes()
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:2] == b"\xff\xd8":
        i, turned = 2, False
        while i + 9 < len(b) and b[i] == 0xFF:
            mark, length = b[i + 1], struct.unpack(">H", b[i + 2:i + 4])[0]
            if mark == 0xE1 and b[i + 4:i + 10] == b"Exif\0\0":
                turned = _turned(b[i + 10:i + 2 + length])
            if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return (h, w) if turned else (w, h)
            i += 2 + length
    raise ValueError(f"사진 크기를 읽을 수 없습니다: {path}")


def _turned(tiff):
    """휴대폰 사진이 옆으로 돌려 보이도록 저장됐는지 확인한다."""
    end = "<" if tiff[:2] == b"II" else ">"
    try:
        at = struct.unpack(end + "I", tiff[4:8])[0]
        for n in range(struct.unpack(end + "H", tiff[at:at + 2])[0]):
            e = tiff[at + 2 + n * 12:at + 14 + n * 12]
            if struct.unpack(end + "H", e[:2])[0] == 0x0112:
                return struct.unpack(end + "H", e[8:10])[0] >= 5
    except struct.error:
        pass
    return False
