import io
import json
from unittest.mock import MagicMock
from generate_watchlist import (
    fetch_a24_tmdb_ids,
    fetch_from_tmdb_api,
    fetch_from_tmdb_web,
    process_item,
)


class TestFetchFromTmdbApi:
    def test_fetch_success(self, mocker, sample_tmdb_api_data):
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps(sample_tmdb_api_data).encode("utf-8")
        mock_response.__enter__.return_value = mock_response

        mocker.patch("urllib.request.urlopen", return_value=mock_response)

        result = fetch_from_tmdb_api(503919, "fake_api_key")

        assert result["title_pt"] == "O Farol"
        assert result["poster_url"] == "https://image.tmdb.org/t/p/w500/eFZdPocbU13ZkX6Vn6WzY8V9f5k.jpg"
        assert result["primary_genre"] == "Drama"
        assert result["genres"] == ["Drama", "Terror", "Mistério"]
        assert result["runtime"] == "1h 49m"
        assert result["director"] == "Robert Eggers"
        assert "Willem Dafoe" in result["main_actor"]

    def test_runtime_less_than_an_hour(self, mocker, sample_tmdb_api_data):
        sample_tmdb_api_data["runtime"] = 45
        mock_response = MagicMock()
        mock_response.read.return_value = json.dumps(sample_tmdb_api_data).encode("utf-8")
        mock_response.__enter__.return_value = mock_response

        mocker.patch("urllib.request.urlopen", return_value=mock_response)

        result = fetch_from_tmdb_api(503919, "fake_api_key")
        assert result["runtime"] == "45m"


class TestFetchFromTmdbWeb:
    def test_fetch_success(self, mocker, sample_tmdb_html):
        mock_response = MagicMock()
        mock_response.read.return_value = sample_tmdb_html.encode("utf-8")
        mock_response.__enter__.return_value = mock_response

        mocker.patch("urllib.request.urlopen", return_value=mock_response)

        result = fetch_from_tmdb_web(503919, title_orig="The Lighthouse", year=2019)

        assert result["title_pt"] == "O Farol"
        assert result["poster_url"] == "https://image.tmdb.org/t/p/w500/sample_poster.jpg"
        assert result["primary_genre"] == "Drama"
        assert "Terror" in result["genres"]
        assert result["runtime"] == "1h 49m"
        assert result["director"] == "Robert Eggers"
        assert "Willem Dafoe" in result["main_actor"]
        assert "Hyag7lR8CnY" in result["trailer_url"]

    def test_fetch_failure_with_fallback(self, mocker):
        mocker.patch("urllib.request.urlopen", side_effect=Exception("Network Error"))

        result = fetch_from_tmdb_web(999999, title_orig="Unknown Movie", year=2024, retries=1)

        assert result["title_pt"] == ""
        assert result["primary_genre"] == "Outros"
        assert "Trailer%20Oficial%20Dublado%20Unknown%20Movie%202024" in result["trailer_url"]


class TestFetchA24TmdbIds:
    def test_load_from_existing_cache(self, tmp_path):
        cache_file = tmp_path / "a24_cache.json"
        cache_file.write_text(json.dumps({"a24_ids": [503919, 530385]}), encoding="utf-8")

        ids = fetch_a24_tmdb_ids(cache_file=str(cache_file))
        assert ids == {503919, 530385}

    def test_fetch_from_web_and_save_cache(self, mocker, tmp_path):
        cache_file = tmp_path / "new_a24_cache.json"

        html_page_1 = '<a href="/movie/503919-the-lighthouse"></a><a href="/movie/530385-midsommar"></a>'
        html_page_2 = '<div>No more movies</div>'

        mock_resp_1 = MagicMock()
        mock_resp_1.read.return_value = html_page_1.encode("utf-8")
        mock_resp_1.__enter__.return_value = mock_resp_1

        mock_resp_2 = MagicMock()
        mock_resp_2.read.return_value = html_page_2.encode("utf-8")
        mock_resp_2.__enter__.return_value = mock_resp_2

        mocker.patch("urllib.request.urlopen", side_effect=[mock_resp_1, mock_resp_2])

        ids = fetch_a24_tmdb_ids(cache_file=str(cache_file))
        assert 503919 in ids
        assert 530385 in ids
        assert cache_file.exists()


class TestProcessItem:
    def test_process_item_with_tmdb_api(self, mocker, sample_movie_item):
        mock_meta = {
            "title_pt": "O Farol",
            "poster_url": "https://image.tmdb.org/t/p/w500/sample.jpg",
            "synopsis": "Sinopse do farol",
            "runtime": "1h 49m",
            "primary_genre": "Terror",
            "genres": ["Terror"],
            "director": "Robert Eggers",
            "main_actor": "Willem Dafoe",
            "trailer_url": "https://www.youtube.com/watch?v=123",
        }
        mocker.patch("generate_watchlist.fetch_from_tmdb_api", return_value=mock_meta)

        processed = process_item(sample_movie_item, api_key="secret", a24_ids={503919})
        assert processed["title_pt"] == "O Farol"
        assert processed["is_a24"] is True
        assert processed["studio"] == "A24"
        assert processed["director"] == "Robert Eggers"

    def test_process_item_fallback_on_exception(self, mocker, sample_movie_item):
        mocker.patch("generate_watchlist.fetch_from_tmdb_web", side_effect=Exception("Failed"))

        processed = process_item(sample_movie_item, api_key=None, a24_ids=set())
        assert processed["title_pt"] == "The Lighthouse"
        assert processed["synopsis"] == "Sinopse não disponível."
        assert processed["is_a24"] is False
