"""Bounded file inventory, stable reads and exclusive publication for local packages."""

from contextlib import contextmanager
import ctypes
import errno
import os
from pathlib import Path
import stat
import tempfile
import unicodedata


class InvalidPackage(ValueError):
    """An observed input violates the package format."""


class Unavailable(RuntimeError):
    """A required capability or a stable input is unavailable."""


MAX_FILES = 10_000
MAX_MANIFEST = 16 << 20
CHUNK = 1 << 20


def validate_path(path):
    parts = path.split("/")
    if len(path.encode("utf-8")) > 1024:
        raise InvalidPackage("path_too_long")
    for part in parts:
        if (
            not part
            or part in {".", ".."}
            or part.endswith((" ", "."))
            or not unicodedata.is_normalized("NFC", part)
            or len(part.encode("utf-8")) > 255
            or any(c in '<>:"\\|?*' or ord(c) < 32 or 127 <= ord(c) <= 159 for c in part)
        ):
            raise InvalidPackage("unsafe_path")
        device = part.split(".", 1)[0].rstrip(" ").upper()
        if device in {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} or (
            device[:3] in {"COM", "LPT"} and len(device) == 4 and device[3] in "123456789¹²³"
        ):
            raise InvalidPackage("reserved_path")


def validate_paths(names):
    if unicodedata.unidata_version != "16.0.0":
        raise Unavailable("unicode_profile_unavailable")
    if not 1 <= len(names) <= MAX_FILES:
        raise InvalidPackage("file_count")
    siblings = {}
    leaves = set(names)
    if len(leaves) != len(names):
        raise InvalidPackage("duplicate_path")
    for path in names:
        validate_path(path)
        prefix = ""
        for part in path.split("/"):
            if prefix in leaves:
                raise InvalidPackage("file_directory_conflict")
            if len(siblings) >= MAX_FILES * 5 + 1:
                raise Unavailable("directory_budget")
            key = prefix, unicodedata.normalize("NFC", part.casefold())
            if siblings.setdefault(key, part) != part:
                raise InvalidPackage("ambiguous_path")
            prefix = f"{prefix}/{part}" if prefix else part


def version(st):
    return st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns


@contextmanager
def directory(path, *, parent=None):
    if os.open not in os.supports_dir_fd or not hasattr(os, "O_NOFOLLOW"):
        raise Unavailable("secure_directory_open_unavailable")
    path = Path(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parts = path.parts
    fd = os.dup(parent) if parent is not None else os.open(path.anchor or ".", flags)
    try:
        for part in parts[1:] if path.anchor else parts:
            try:
                child_fd = os.open(part, flags, dir_fd=fd)
            except OSError as exc:
                if exc.errno in (errno.ELOOP, errno.ENOTDIR):
                    raise InvalidPackage("unsafe_directory_component") from exc
                raise
            os.close(fd)
            fd = child_fd
        yield fd
    finally:
        os.close(fd)


@contextmanager
def regular(path, *, root=None):
    path = Path(path)
    with directory(path.parent, parent=root) as parent:
        before = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise InvalidPackage("single_link_regular_file_required")
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, "rb") as handle:
            if version(os.fstat(fd)) != version(before):
                raise Unavailable("file_changed")
            yield handle
            if version(os.fstat(fd)) != version(before) or version(
                os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            ) != version(before):
                raise Unavailable("file_changed")


def bounded(handle, limit=MAX_MANIFEST):
    data = handle.read(limit + 1)
    if len(data) > limit:
        raise InvalidPackage("document_too_large")
    return data


def inventory(root):
    """All paths and object identities, including otherwise invisible empty directories."""
    files, dirs = {}, {}

    def walk(fd, prefix):
        with os.scandir(fd) as entries:
            for entry in entries:
                path = prefix + entry.name
                if len(os.fsencode(path)) > 1040:
                    raise InvalidPackage("path_too_long")
                st = entry.stat(follow_symlinks=False)
                if stat.S_ISDIR(st.st_mode):
                    if len(dirs) >= MAX_FILES * 4:
                        raise Unavailable("directory_budget")
                    dirs[path] = version(st)
                    with directory(entry.name, parent=fd) as child:
                        if version(os.fstat(child)) != version(st):
                            raise Unavailable("directory_changed")
                        walk(child, path + "/")
                elif stat.S_ISREG(st.st_mode) and st.st_nlink == 1:
                    files[path] = version(st)
                    if len(files) > MAX_FILES + 1:
                        raise InvalidPackage("file_count")
                elif stat.S_ISLNK(st.st_mode):
                    raise InvalidPackage(f"package_symlink_not_allowed:{path}")
                else:
                    raise InvalidPackage(f"package_special_file_not_allowed:{path}")

    walk(root, "")
    return files, dirs


def expected_dirs(paths):
    parents = set()
    for name in paths:
        parent = Path(name).parent
        while parent != Path(".") and str(parent) not in parents:
            parents.add(str(parent))
            if len(parents) > MAX_FILES * 4:
                raise Unavailable("directory_budget")
            parent = parent.parent
    return parents


@contextmanager
def staging(target):
    """Keep temporary output and exclusive rename anchored to the same parent directory."""
    target = Path(target)
    if not target.name or target.name in {".", ".."}:
        raise InvalidPackage("invalid_destination")
    with directory(target.parent) as parent:
        base = Path("/proc/self/fd") / str(parent)
        if not base.is_dir():
            raise Unavailable("anchored_staging_unavailable")
        if os.path.lexists(base / target.name):
            raise FileExistsError("destination_exists")
        with tempfile.TemporaryDirectory(dir=base, prefix=".hc-") as tmp:
            yield Path(tmp) / "result", parent, target.name


def publish(staged, parent, name):
    libc = ctypes.CDLL(None, use_errno=True)
    rename = getattr(libc, "renameat2", None)
    if rename is None:
        raise Unavailable("exclusive_publish_unavailable")
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    if rename(-100, os.fsencode(staged), parent, os.fsencode(name), 1) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
