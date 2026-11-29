"""Read Git's structured merge diagnostics without exposing its free-form messages."""

CONFLICT_KINDS = {
    b"CONFLICT (contents)": "content",
    b"CONFLICT (content)": "content",
    b"CONFLICT (binary)": "binary",
    b"CONFLICT (add/add)": "add_add",
    b"CONFLICT (modify/delete)": "modify_delete",
    b"CONFLICT (rename/delete)": "rename_delete",
    b"CONFLICT (rename/rename)": "rename_rename",
    b"CONFLICT (file/directory)": "file_directory",
    b"CONFLICT (directory rename suggested)": "directory_rename",
}
MAX_CONFLICTS = 32
MAX_PATHS_PER_CONFLICT = 8
MAX_PATH_BYTES = 512


def _visible_path(path: bytes) -> str | None:
    if len(path) > MAX_PATH_BYTES:
        return None
    try:
        return path.decode("utf-8")
    except UnicodeDecodeError:
        return None


def parse_conflicts(stdout: bytes) -> dict:
    # The empty NUL field ends Git's index-stage section. Logical conflicts
    # come from the structured messages section, including directory conflicts.
    unavailable = {"available": False, "total": None, "records": []}
    _, _, stage_and_messages = stdout.partition(b"\0")
    staged, separator, messages = (b"\0" + stage_and_messages).partition(b"\0\0")
    if not separator:
        return unavailable
    if not messages.endswith(b"\0"):
        # Git 2.38 emits free-form messages even with -z. Keep only stage paths.
        paths = {}
        for entry in staged.strip(b"\0").split(b"\0"):
            _, tab, raw_path = entry.partition(b"\t")
            if not tab:
                continue
            path = _visible_path(raw_path)
            if path:
                paths[path] = None
            if len(paths) == MAX_CONFLICTS:
                break
        return dict(unavailable, staged_paths=list(paths))

    fields = messages[:-1].split(b"\0")
    records = []
    total = cursor = 0
    while cursor < len(fields):
        count = fields[cursor]
        if not count.isdigit() or len(count) > 6:
            return unavailable
        size = int(count)
        end = cursor + size + 1
        if end + 1 >= len(fields):
            return unavailable
        kind = fields[end]
        if kind.startswith(b"CONFLICT"):
            total += 1
            if len(records) < MAX_CONFLICTS:
                paths = []
                for path in fields[cursor + 1: min(end, cursor + 1 + MAX_PATHS_PER_CONFLICT)]:
                    displayable = _visible_path(path)
                    if displayable is not None:
                        paths.append(displayable)
                records.append({
                    "kind": CONFLICT_KINDS.get(kind, "other"),
                    "paths": paths,
                    "omitted_paths": size - len(paths),
                })
        cursor = end + 2  # Skip the free-form message.

    if not total:
        return unavailable
    return {"available": True, "total": total, "records": records}
