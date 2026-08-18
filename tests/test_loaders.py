import json
from pathlib import Path
from generate_watchlist import load_watchlist_files


class TestLoadWatchlistFiles:
    def test_load_single_file_with_mixed_types(self, tmp_path: Path, sample_watchlist_data):
        json_file = tmp_path / "watchlist.json"
        json_file.write_text(json.dumps(sample_watchlist_data), encoding="utf-8")

        movies = load_watchlist_files([json_file])
        assert len(movies) == 2
        assert movies[0]["movie"]["title"] == "The Lighthouse"
        assert movies[1]["movie"]["title"] == "Midsommar"

    def test_multi_file_deduplication(self, tmp_path: Path):
        file1 = tmp_path / "part1.json"
        file2 = tmp_path / "part2.json"

        data1 = [
            {"type": "movie", "movie": {"title": "Movie 1", "year": 2020, "ids": {"tmdb": 101}}},
            {"type": "show", "show": {"title": "Show 1", "year": 2020, "ids": {"tmdb": 999}}},
            {"type": "movie", "movie": {"title": "Movie 2", "year": 2021, "ids": {"tmdb": 102}}},
        ]
        data2 = [
            {"type": "movie", "movie": {"title": "Movie 2 Duplicate", "year": 2021, "ids": {"tmdb": 102}}},
            {"type": "movie", "movie": {"title": "Movie 3", "year": 2022, "ids": {"tmdb": 103}}},
        ]

        file1.write_text(json.dumps(data1), encoding="utf-8")
        file2.write_text(json.dumps(data2), encoding="utf-8")

        movies = load_watchlist_files([file1, file2])
        assert len(movies) == 3
        assert movies[0]["movie"]["title"] == "Movie 1"
        assert movies[1]["movie"]["title"] == "Movie 2"
        assert movies[2]["movie"]["title"] == "Movie 3"

    def test_single_dictionary_root(self, tmp_path: Path, sample_movie_item):
        single_item_file = tmp_path / "single.json"
        single_item_file.write_text(json.dumps(sample_movie_item), encoding="utf-8")

        movies = load_watchlist_files([single_item_file])
        assert len(movies) == 1
        assert movies[0]["movie"]["title"] == "The Lighthouse"

    def test_invalid_json_and_nonexistent_files(self, tmp_path: Path):
        corrupt_file = tmp_path / "corrupt.json"
        corrupt_file.write_text("{ this is not valid json }", encoding="utf-8")

        nonexistent_file = tmp_path / "does_not_exist.json"

        movies = load_watchlist_files([corrupt_file, nonexistent_file])
        assert movies == []
