"""U8: Bibliothèque centrée disque, onglets et sections repliables."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIEW = ROOT / "frontend" / "src" / "views" / "LibraryView.vue"
LIBRARY = ROOT / "frontend" / "src" / "views" / "library"
CSS = ROOT / "frontend" / "src" / "styles.css"


def library_page_sources() -> str:
    chunks = [VIEW.read_text(encoding="utf-8")]
    for path in sorted(LIBRARY.rglob("*")):
        if path.suffix in {".vue", ".ts"}:
            chunks.append(path.read_text(encoding="utf-8"))
    return "\n".join(chunks)


def test_library_view_disk_tabs_and_sections():
    source = library_page_sources()
    assert "mediatracker.library.sections.v3" in source
    assert "library-tabs" in source
    assert "library-sticky-tabs" in source
    assert "library-block" in source
    assert 'data-library-a-ranger-list' in source
    assert 'data-library-tab-panel="etat"' in source
    assert 'query.onglet' in source or "onglet" in source
    assert "Fichiers sur le disque uniquement" in source
    assert "À ranger" in source
    assert "Dossiers non reconnus" in source
    assert "Derniers déplacements" in source
    assert "Annuler ce lot" in source
    assert "Réglages › Corbeille" in source
    assert "Scanner maintenant" in source
    assert "data-library-automations" in source
    assert "Films OK" in source
    assert "Séries OK" in source
    assert '"etat"' in source or "État" in source
    assert "Importer l'historique" not in source
    assert "library-calm-grid" not in source
    assert "PosterCard" not in source
    assert "DeleteFicheDialog" not in source
    assert 'data-library-rescan' in source
    assert "Actualiser les incomplets" in source
    assert 'data-align-step="align"' in source
    assert "Mettre les fiches à jour" in source
    assert "Renommer" in source and "fichiers" in source
    assert "Terminer l'alignement" not in source
    assert "library-jellyfin-step" in source
    assert "data-jellyfin-footer" in source
    assert "Relire tout Jellyfin" in source
    assert 'block-id="etat-content"' in source
    assert "data-library-content-list" in source
    assert "data-library-content-pagination" in source
    assert "Titre ou dossier" in source
    assert "lecture seule" in source


def test_library_section_styles_in_css():
    css = CSS.read_text(encoding="utf-8")
    assert ".library-section-toggle" in css
    assert '.library-section-toggle[aria-expanded="true"]' in css
    assert ".library-tabs" in css
