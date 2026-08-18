import json
import tempfile
import unittest
from pathlib import Path
from typer.testing import CliRunner

from generate_watchlist import app, get_movie_identities, load_watchlist_files


class TestWatchlistProcessing(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_get_movie_identities(self):
        item = {
            "type": "movie",
            "movie": {
                "title": "The Lighthouse",
                "year": 2019,
                "ids": {
                    "tmdb": 503919,
                    "imdb": "tt8333660",
                    "trakt": 386765,
                    "slug": "the-lighthouse-2019"
                }
            }
        }
        keys = get_movie_identities(item)
        self.assertIn("tmdb:503919", keys)
        self.assertIn("imdb:tt8333660", keys)
        self.assertIn("trakt:386765", keys)
        self.assertIn("slug:the-lighthouse-2019", keys)
        self.assertIn("title:the lighthouse_2019", keys)

    def test_load_watchlist_files_multi_and_deduplication(self):
        file1 = self.temp_path / "part1.json"
        file2 = self.temp_path / "part2.json"

        data1 = [
            {
                "type": "movie",
                "movie": {"title": "Movie 1", "year": 2020, "ids": {"tmdb": 101}}
            },
            {
                "type": "show",
                "show": {"title": "Show 1", "year": 2020, "ids": {"tmdb": 999}}
            },
            {
                "type": "movie",
                "movie": {"title": "Movie 2", "year": 2021, "ids": {"tmdb": 102}}
            }
        ]

        data2 = [
            {
                # Duplicate of Movie 2
                "type": "movie",
                "movie": {"title": "Movie 2 Duplicate", "year": 2021, "ids": {"tmdb": 102}}
            },
            {
                "type": "movie",
                "movie": {"title": "Movie 3", "year": 2022, "ids": {"tmdb": 103}}
            }
        ]

        file1.write_text(json.dumps(data1), encoding="utf-8")
        file2.write_text(json.dumps(data2), encoding="utf-8")

        movies = load_watchlist_files([file1, file2])
        self.assertEqual(len(movies), 3)
        self.assertEqual(movies[0]["movie"]["title"], "Movie 1")
        self.assertEqual(movies[1]["movie"]["title"], "Movie 2")
        self.assertEqual(movies[2]["movie"]["title"], "Movie 3")

    def test_cli_help(self):
        result = self.runner.invoke(app, ["--help"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("input_files", result.output)
        self.assertIn("--output", result.output)
        self.assertIn("--cache", result.output)

    def test_cli_nonexistent_file(self):
        result = self.runner.invoke(app, ["arquivo_fantasma_inexistente.json"])
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("does not exist", result.output)


if __name__ == "__main__":
    unittest.main()
