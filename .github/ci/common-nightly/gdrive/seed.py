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


def sample_pdf() -> str:
    """Backlot stores UTF-8 text. Use an ASCII PDF with uncompressed streams."""
    pages = " ".join(f"{i} 0 R" for i in range(4, 24, 2))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{pages}] /Count 10 >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for page in range(1, 11):
        stream = (
            "BT /F1 11 Tf 16 104 Td 18 TL\n"
            f"(Example document for processing page {page}.) Tj T*\n"
            "(The source code is first decomposed with a parse tree and converted) Tj T*\n"
            "(before the output becomes available to users.) Tj T*\n"
            "(Each page contains a paragraph for the reader.) Tj ET\n"
        )
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 390 135] "
            "/Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {len(objects) + 2} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}endstream")

    # Byte offsets equal character offsets for this ASCII-only document.
    pdf = "%PDF-1.4\n"
    size = len(objects) + 1
    xref = f"xref\n0 {size}\n0000000000 65535 f \n"
    for number, body in enumerate(objects, 1):
        xref += f"{len(pdf):010} 00000 n \n"
        pdf += f"{number} 0 obj\n{body}\nendobj\n"
    return (
        pdf
        + xref
        + f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{len(pdf)}\n%%EOF\n"
    )


def main() -> None:
    for folder in ("single", "shortcuts", "types", "pdf"):
        emit(folder, folder, subtype="folder")
    emit("sample.pdf", sample_pdf(), "pdf", "pdf", mime_type="application/pdf")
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
