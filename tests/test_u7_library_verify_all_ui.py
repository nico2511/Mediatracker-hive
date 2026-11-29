"""U7: Bibliothèque exposes verify-all controls wired to the R2 API."""

from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views" / "library"
VIEW = Path(__file__).resolve().parents[1] / "frontend" / "src" / "views" / "LibraryView.vue"


def library_page_sources() -> str:
    chunks = [VIEW.read_text(encoding="utf-8")]
    for path in sorted(LIBRARY.rglob("*")):
        if path.suffix in {".vue", ".ts"}:
            chunks.append(path.read_text(encoding="utf-8"))
    return "\n".join(chunks)


def test_library_view_wires_verify_all_endpoint():
    source = library_page_sources()
    assert 'data-verify-all-start' in source
    verify_all = (
        Path(__file__).resolve().parents[1] / "frontend" / "src" / "composables" / "useLibraryVerifyAll.ts"
    ).read_text(encoding="utf-8")
    assert "Réparer toutes les fiches" in verify_all
    assert "/api/v1/library/verify-all" in verify_all
    assert "useLibraryVerifyAll" in source
    assert "data-library-rescan" in source
