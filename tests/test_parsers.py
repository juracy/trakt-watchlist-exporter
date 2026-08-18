import pytest
from bs4 import BeautifulSoup
from generate_watchlist import clean_title, find_youtube_trailer, get_movie_identities


class TestCleanTitle:
    @pytest.mark.parametrize(
        "raw_title, expected",
        [
            ("O Farol (2019)", "O Farol"),
            ("Parasita (2019) — The Movie Database (TMDB)", "Parasita"),
            ("Hereditário &#8212; TMDB", "Hereditário"),
            ("A Bruxa — Trailer Oficial", "A Bruxa"),
            ("Tudo em Todo o Lugar ao Mesmo Tempo", "Tudo em Todo o Lugar ao Mesmo Tempo"),
            ("   Filme com Espaços   ", "Filme com Espaços"),
            ("", ""),
            (None, ""),
        ],
    )
    def test_clean_title_variations(self, raw_title, expected):
        assert clean_title(raw_title) == expected


class TestGetMovieIdentities:
    def test_complete_movie_item(self, sample_movie_item):
        keys = get_movie_identities(sample_movie_item)
        assert "tmdb:503919" in keys
        assert "imdb:tt8333660" in keys
        assert "trakt:386765" in keys
        assert "slug:the-lighthouse-2019" in keys
        assert "title:the lighthouse_2019" in keys

    def test_partial_movie_item(self):
        item = {
            "type": "movie",
            "movie": {
                "title": "Drive My Car",
                "year": 2021,
                "ids": {"tmdb": 744275},
            },
        }
        keys = get_movie_identities(item)
        assert keys == ["tmdb:744275", "title:drive my car_2021"]

    def test_empty_or_malformed_item(self):
        assert get_movie_identities({}) == []
        assert get_movie_identities(None) == []
        assert get_movie_identities({"movie": {}}) == []
        assert get_movie_identities({"movie": {"title": ""}}) == []


class TestFindYoutubeTrailer:
    def test_dubbed_trailer_priority(self):
        html = """
        <a class="play_trailer" data-id="v111" data-title="Trailer Legendado"></a>
        <a class="play_trailer" data-id="v222" data-title="Trailer Oficial Dublado"></a>
        """
        soup = BeautifulSoup(html, "html.parser")
        trailer = find_youtube_trailer(soup, html, "Filme", "Movie", 2023)
        assert trailer == "https://www.youtube.com/watch?v=v222"

    def test_official_or_subtitled_priority(self):
        html = """
        <a class="play_trailer" data-id="v333" data-title="Behind the Scenes"></a>
        <a class="play_trailer" data-id="v444" data-title="Official Trailer"></a>
        """
        soup = BeautifulSoup(html, "html.parser")
        trailer = find_youtube_trailer(soup, html, "Filme", "Movie", 2023)
        assert trailer == "https://www.youtube.com/watch?v=v444"

    def test_first_available_trailer_fallback(self):
        html = """
        <div data-site="YouTube" data-id="v555" data-title="Teaser"></div>
        """
        soup = BeautifulSoup(html, "html.parser")
        trailer = find_youtube_trailer(soup, html, "Filme", "Movie", 2023)
        assert trailer == "https://www.youtube.com/watch?v=v555"

    def test_youtube_search_fallback_when_no_trailer(self):
        html = "<div>Nenhum trailer</div>"
        soup = BeautifulSoup(html, "html.parser")
        trailer = find_youtube_trailer(soup, html, "O Farol", "The Lighthouse", 2019)
        assert trailer == "https://www.youtube.com/results?search_query=Trailer%20Oficial%20Dublado%20O%20Farol%202019"
