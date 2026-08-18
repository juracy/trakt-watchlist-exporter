import pytest
from typer.testing import CliRunner


@pytest.fixture
def cli_runner() -> CliRunner:
    """Fixture que fornece um Typer CliRunner para testes de CLI."""
    return CliRunner()


@pytest.fixture
def sample_movie_item() -> dict:
    """Fixture com um item de filme típico de exportação do Trakt."""
    return {
        "id": 123456,
        "listed_at": "2024-01-15T18:30:00.000Z",
        "type": "movie",
        "movie": {
            "title": "The Lighthouse",
            "year": 2019,
            "ids": {
                "trakt": 386765,
                "slug": "the-lighthouse-2019",
                "imdb": "tt8333660",
                "tmdb": 503919,
            },
        },
    }


@pytest.fixture
def sample_show_item() -> dict:
    """Fixture com um item de série de TV (usado para validar filtro de tipo)."""
    return {
        "id": 654321,
        "listed_at": "2024-01-16T10:00:00.000Z",
        "type": "show",
        "show": {
            "title": "Severance",
            "year": 2022,
            "ids": {
                "trakt": 159987,
                "slug": "severance",
                "imdb": "tt11280740",
                "tmdb": 95396,
            },
        },
    }


@pytest.fixture
def sample_watchlist_data(sample_movie_item, sample_show_item) -> list[dict]:
    """Fixture com uma lista mista de itens de watchlist."""
    movie2 = {
        "id": 789012,
        "listed_at": "2024-01-17T20:00:00.000Z",
        "type": "movie",
        "movie": {
            "title": "Midsommar",
            "year": 2019,
            "ids": {
                "trakt": 412345,
                "slug": "midsommar-2019",
                "imdb": "tt8772262",
                "tmdb": 530385,
            },
        },
    }
    return [sample_movie_item, sample_show_item, movie2]


@pytest.fixture
def sample_tmdb_api_data() -> dict:
    """Fixture com resposta simulada da API v3 do TMDB com créditos incluídos."""
    return {
        "id": 503919,
        "title": "O Farol",
        "original_title": "The Lighthouse",
        "overview": "Dois faroleiros tentam manter a sanidade vivendo em uma remota e misteriosa ilha.",
        "poster_path": "/eFZdPocbU13ZkX6Vn6WzY8V9f5k.jpg",
        "runtime": 109,
        "genres": [
            {"id": 18, "name": "Drama"},
            {"id": 27, "name": "Terror"},
            {"id": 9648, "name": "Mistério"},
        ],
        "credits": {
            "cast": [
                {"name": "Willem Dafoe", "character": "Thomas Wake"},
                {"name": "Robert Pattinson", "character": "Ephraim Winslow"},
                {"name": "Valeriia Karaman", "character": "Mermaid"},
                {"name": "Logan Hawkes", "character": "Ephraim Winslow (Real)"},
                {"name": "Extra Actor", "character": "Extra"},
            ],
            "crew": [
                {"name": "Robert Eggers", "job": "Director", "department": "Directing"},
                {"name": "Max Eggers", "job": "Screenplay", "department": "Writing"},
            ],
        },
    }


@pytest.fixture
def sample_tmdb_html() -> str:
    """Fixture com trecho de HTML simulado da página web do TMDB."""
    return """
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
        <meta property="og:title" content="O Farol (2019) &#8212; The Movie Database (TMDB)">
        <meta property="og:image" content="https://image.tmdb.org/t/p/w500/sample_poster.jpg">
        <meta property="og:description" content="Dois faroleiros isolados em uma ilha remota da Nova Inglaterra.">
    </head>
    <body>
        <span class="genres">
            <a href="/genre/18-drama/movie">Drama</a>
            <a href="/genre/27-terror/movie">Terror</a>
        </span>
        <span class="runtime">1h 49m</span>
        <ol class="people">
            <li class="profile">
                <p><a href="/person/1435216">Robert Eggers</a></p>
                <p class="character">Director, Writer</p>
            </li>
        </ol>
        <ol class="people scroller">
            <li class="card"><p><a href="/person/5293">Willem Dafoe</a></p></li>
            <li class="card"><p><a href="/person/11288">Robert Pattinson</a></p></li>
            <li class="card"><p><a href="/person/2436798">Valeriia Karaman</a></p></li>
        </ol>
        <a class="play_trailer" data-id="Hyag7lR8CnY" data-title="The Lighthouse Official Trailer">Trailer</a>
    </body>
    </html>
    """


@pytest.fixture
def sample_processed_movies() -> list[dict]:
    """Fixture com filmes processados prontos para renderização em HTML."""
    return [
        {
            "id": 503919,
            "tmdb_id": 503919,
            "imdb_id": "tt8333660",
            "title_orig": "The Lighthouse",
            "title_pt": "O Farol",
            "year": 2019,
            "poster_url": "https://image.tmdb.org/t/p/w500/sample1.jpg",
            "synopsis": "Dois homens cuidam de um farol isolado.",
            "runtime": "1h 49m",
            "primary_genre": "Terror",
            "genres": ["Terror", "Drama"],
            "director": "Robert Eggers",
            "main_actor": "Willem Dafoe, Robert Pattinson",
            "trailer_url": "https://www.youtube.com/watch?v=Hyag7lR8CnY",
            "is_a24": True,
            "studio": "A24",
            "listed_at": "2024-01-15T18:30:00.000Z",
        },
        {
            "id": 101,
            "tmdb_id": 101,
            "imdb_id": "tt101",
            "title_orig": "Generic Action",
            "title_pt": "Ação Genérica",
            "year": 2021,
            "poster_url": "https://image.tmdb.org/t/p/w500/sample2.jpg",
            "synopsis": "Muita ação e explosões.",
            "runtime": "2h 00m",
            "primary_genre": "Ação",
            "genres": ["Ação"],
            "director": "Diretor de Ação",
            "main_actor": "Ator de Ação",
            "trailer_url": "https://www.youtube.com/results?search_query=Trailer",
            "is_a24": False,
            "studio": "",
            "listed_at": "2024-01-16T18:30:00.000Z",
        },
        {
            "id": 102,
            "tmdb_id": 102,
            "imdb_id": "tt102",
            "title_orig": "Uncategorized Film",
            "title_pt": "Filme Sem Categoria",
            "year": 2022,
            "poster_url": "",
            "synopsis": "Sinopse desconhecida.",
            "runtime": "N/A",
            "primary_genre": "Outros",
            "genres": ["Outros"],
            "director": "N/A",
            "main_actor": "N/A",
            "trailer_url": "https://www.youtube.com/results?search_query=Trailer",
            "is_a24": False,
            "studio": "",
            "listed_at": "2024-01-17T18:30:00.000Z",
        },
    ]
