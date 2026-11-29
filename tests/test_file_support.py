
from mediatracker.library.file_support import companion_files


def test_companion_files_follows_sidecar_rules(tmp_path):
    folder = tmp_path / "clip"
    folder.mkdir()
    video = folder / "Demo (2026).mkv"
    video.write_bytes(b"v")
    (folder / "Demo (2026).fr.srt").write_text("sub", encoding="utf-8")
    (folder / "Demo (2026).jpg").write_bytes(b"img")
    (folder / "other.txt").write_text("no", encoding="utf-8")
    names = {path.name for path in companion_files(video)}
    assert names == {"Demo (2026).fr.srt", "Demo (2026).jpg"}