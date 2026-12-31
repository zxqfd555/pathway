"""Generate the Drive files and folder hierarchy for the integration tests."""

import json

from backlot.synth import gdrive_file_id


def emit(
    name: str,
    content: str,
    parent: str | None = None,
    subtype: str = "txt",
    **extra: str,
) -> None:
    record = {
        "source_type": "google_drive",
        "folder": "dataset",
        "title": name,
        "doc_id": name,
        "content": content,
        "subtype": subtype,
        "created": 1700000000,
        "updated": 1700000001,
        "author_email": "author@example.com",
        **extra,
    }
    if parent:
        record["parents"] = [gdrive_file_id(parent)]
    print(json.dumps(record))


def main() -> None:
    for folder in ("single", "shortcuts", "types"):
        emit(folder, folder, subtype="folder")
    emit("large.txt", "x" * 1_550_383, "single")
    emit(
        "test-link",
        "first.txt",
        "shortcuts",
        mime_type="application/vnd.google-apps.shortcut",
    )
    for name in ("first.txt", "second.txt", "random.csv", "third.md"):
        emit(name, name + "\n", "types", "csv" if name.endswith(".csv") else "txt")

    # The smaller tree fits the traversal budget. The larger one needs a full scan.
    for size in (128, 2047):
        root = f"tree{size}"
        emit(root, root, subtype="folder")
        emit(f"create{size}.py", "pass", root)
        for i in range(size):
            child = f"child{size}-{i}"
            emit(child, child, root, "folder")
            emit(f"{child}.txt", child, child)


if __name__ == "__main__":
    main()
