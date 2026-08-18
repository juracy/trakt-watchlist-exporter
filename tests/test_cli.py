import json
from pathlib import Path
from typer.testing import CliRunner
from generate_watchlist import app


class TestCli:
    def test_cli_help(self, cli_runner: CliRunner):
        result = cli_runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "input_files" in result.output.lower() or "input-files" in result.output.lower()
        assert "--output" in result.output
        assert "--cache" in result.output
        assert "--workers" in result.output
        assert "--no-cache" in result.output

    def test_cli_nonexistent_file(self, cli_runner: CliRunner):
        result = cli_runner.invoke(app, ["arquivo_fantasma_inexistente.json"])
        assert result.exit_code != 0
        assert "does not exist" in result.output.lower()

    def test_cli_empty_movie_list(self, cli_runner: CliRunner, tmp_path: Path, mocker):
        empty_file = tmp_path / "empty.json"
        empty_file.write_text(json.dumps([]), encoding="utf-8")

        mocker.patch("generate_watchlist.fetch_a24_tmdb_ids", return_value=set())

        result = cli_runner.invoke(app, [str(empty_file)])
        assert result.exit_code == 0
        assert "Nenhum filme encontrado" in result.output

    def test_cli_successful_run_with_cache(
        self, cli_runner: CliRunner, tmp_path: Path, sample_watchlist_data, mocker
    ):
        input_file = tmp_path / "watchlist.json"
        input_file.write_text(json.dumps(sample_watchlist_data), encoding="utf-8")

        cache_file = tmp_path / ".test_cache.json"
        cache_data = {
            "503919": {
                "id": 503919,
                "tmdb_id": 503919,
                "imdb_id": "tt8333660",
                "title_orig": "The Lighthouse",
                "title_pt": "O Farol",
                "year": 2019,
                "poster_url": "https://image.tmdb.org/t/p/w500/sample1.jpg",
                "synopsis": "Sinopse do farol",
                "runtime": "1h 49m",
                "primary_genre": "Terror",
                "genres": ["Terror"],
                "director": "Robert Eggers",
                "main_actor": "Willem Dafoe",
                "trailer_url": "https://www.youtube.com/watch?v=123",
                "is_a24": True,
                "studio": "A24",
            },
            "530385": {
                "id": 530385,
                "tmdb_id": 530385,
                "imdb_id": "tt8772262",
                "title_orig": "Midsommar",
                "title_pt": "Midsommar: O Mal Não Espera a Noite",
                "year": 2019,
                "poster_url": "https://image.tmdb.org/t/p/w500/sample2.jpg",
                "synopsis": "Sinopse midsommar",
                "runtime": "2h 27m",
                "primary_genre": "Terror",
                "genres": ["Terror"],
                "director": "Ari Aster",
                "main_actor": "Florence Pugh",
                "trailer_url": "https://www.youtube.com/watch?v=456",
                "is_a24": True,
                "studio": "A24",
            },
        }
        cache_file.write_text(json.dumps(cache_data), encoding="utf-8")

        output_file = tmp_path / "watchlist_output.html"

        mocker.patch("generate_watchlist.fetch_a24_tmdb_ids", return_value={503919, 530385})

        result = cli_runner.invoke(
            app,
            [
                str(input_file),
                "--output",
                str(output_file),
                "--cache",
                str(cache_file),
            ],
        )

        assert result.exit_code == 0
        assert output_file.exists()
        assert "HTML gerado com sucesso" in result.output
