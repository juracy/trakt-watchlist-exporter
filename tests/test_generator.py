from pathlib import Path
from generate_watchlist import generate_html


class TestGenerateHtml:
    def test_generate_html_creates_valid_file(self, tmp_path: Path, sample_processed_movies):
        output_file = tmp_path / "output_watchlist.html"

        generate_html(
            movies=sample_processed_movies,
            output_file=output_file,
            template_dir=Path("templates"),
            template_name="watchlist.html.j2",
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")

        # Basic HTML integrity
        assert "<!DOCTYPE html>" in content
        assert "O Farol" in content
        assert "Ação Genérica" in content
        assert "Filme Sem Categoria" in content

        # Studio / A24 badge checks
        assert "A24" in content

        # Check total statistics rendered
        assert "3" in content  # 3 total movies
        assert "Terror" in content
        assert "Ação" in content
        assert "Outros" in content

    def test_empty_movies_generation(self, tmp_path: Path):
        output_file = tmp_path / "empty_watchlist.html"

        generate_html(
            movies=[],
            output_file=output_file,
            template_dir=Path("templates"),
            template_name="watchlist.html.j2",
        )

        assert output_file.exists()
        content = output_file.read_text(encoding="utf-8")
        assert "<!DOCTYPE html>" in content
