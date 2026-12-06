"""Strict STORE-only transport. Verify the complete archive layout before reading entries."""

from contextlib import contextmanager
import os
import stat
from struct import Struct
from zipfile import BadZipFile, ZipFile
from zlib import crc32

from .package_io import CHUNK, MAX_FILES, InvalidPackage

LOCAL = Struct("<4s5H3I2H")
CENTRAL = Struct("<4s6H3I5H2I")
END = Struct("<4s4H2IH")
LIMIT = 1 << 32
UTF8 = 0x800


def _reject():
    raise InvalidPackage("invalid_portable_container")


@contextmanager
def archive_reader(stream):
    length = stream.seek(0, os.SEEK_END)
    if not END.size <= length < LIMIT:
        _reject()
    stream.seek(-END.size, os.SEEK_END)
    trailer = stream.read(END.size)
    if len(trailer) != END.size:
        _reject()
    sig, disk, start_disk, disk_count, count, size, start, comment = END.unpack(trailer)
    if (
        sig != b"PK\x05\x06"
        or disk
        or start_disk
        or comment
        or disk_count != count
        or not 2 <= count <= MAX_FILES + 1
        or start + size + END.size != length
        or size > count * (CENTRAL.size + 1032)
    ):
        _reject()
    # Prevent zipfile from interpreting a ZIP64 locator before it allocates the directory.
    if length >= END.size + 20:
        stream.seek(-END.size - 20, os.SEEK_END)
        if stream.read(4) == b"PK\x06\x07":
            _reject()
    try:
        with ZipFile(stream) as archive:
            infos = archive.infolist()
            if (
                len(infos) != count
                or archive.start_dir != start
                or len(archive.NameToInfo) != count
            ):
                _reject()
            cursor = 0
            directory_size = 0
            for info in sorted(infos, key=lambda item: item.header_offset):
                name = info.orig_filename
                raw = name.encode("utf-8")
                mode = info.external_attr >> 16
                if (
                    info.header_offset != cursor
                    or len(raw) > 1032
                    or name != info.filename
                    or (not name.isascii() and not info.flag_bits & UTF8)
                    or info.flag_bits & ~UTF8
                    or info.compress_type
                    or info.extra
                    or info.comment
                    or info.volume
                    or info.compress_size != info.file_size
                    or info.create_system != 3
                    or not stat.S_ISREG(mode)
                    or info.external_attr & (0x400 | 0x10)
                    or info.extract_version >= 45
                ):
                    _reject()
                stream.seek(cursor)
                header = stream.read(LOCAL.size)
                if len(header) != LOCAL.size:
                    _reject()
                ident, required, flags, method, _, _, crc, packed, plain, namesize, extra = (
                    LOCAL.unpack(header)
                )
                if (
                    ident != b"PK\x03\x04"
                    or required != info.extract_version
                    or flags != info.flag_bits
                    or method
                    or crc != info.CRC
                    or extra
                    or packed != info.file_size
                    or plain != packed
                    or namesize != len(raw)
                    or stream.read(namesize) != raw
                ):
                    _reject()
                cursor += LOCAL.size + namesize + plain
                directory_size += CENTRAL.size + namesize
            if cursor != start or directory_size != size:
                _reject()
            yield archive
    except (BadZipFile, UnicodeError, NotImplementedError) as exc:
        raise InvalidPackage("invalid_portable_container") from exc


def write_archive(target, folder, names):
    """Write classic 32-bit STORE records, including files above zipfile's 2 GiB threshold."""
    central = []
    fd = os.open(target, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
    with os.fdopen(fd, "wb") as output:
        for name in names:
            raw = name.encode("utf-8")
            source = folder / name
            size = source.stat().st_size
            offset = output.tell()
            if offset + LOCAL.size + len(raw) + size >= LIMIT:
                raise InvalidPackage("portable_size_limit")
            output.write(bytes(LOCAL.size) + raw)
            crc = 0
            with source.open("rb") as handle:
                while chunk := handle.read(CHUNK):
                    crc = crc32(chunk, crc)
                    output.write(chunk)
            end = output.tell()
            fields = (20, UTF8, 0, 0, 33, crc, size, size, len(raw), 0)
            output.seek(offset)
            output.write(LOCAL.pack(b"PK\x03\x04", *fields))
            output.seek(end)
            mode = (stat.S_IFREG | 0o600) << 16
            central.append(
                CENTRAL.pack(b"PK\x01\x02", (3 << 8) | 20, *fields, 0, 0, 0, mode, offset) + raw
            )
        start = output.tell()
        size = sum(map(len, central))
        if start + size + END.size >= LIMIT:
            raise InvalidPackage("portable_size_limit")
        output.writelines(central)
        output.write(END.pack(b"PK\x05\x06", 0, 0, len(central), len(central), size, start, 0))
