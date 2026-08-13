#!/usr/bin/env python3
"""
Trakt Watchlist HTML Generator
------------------------------
Transforms a Trakt.tv watchlist JSON export into an elegant, responsive HTML showcase
grouped by primary genre, complete with Portuguese metadata, posters, runtime, director, 
cast, and interactive search/filtering.

Usage:
    python3 generate_watchlist.py lists-watchlist.json -o watchlist.html
"""

import os
import sys
import json
import re
import argparse
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup

DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7'
}

def clean_title(title_str):
    if not title_str:
        return ""
    # Remove release year or suffix from og:title if present, e.g., "Movie Title (2020) — TMDB"
    title_str = re.sub(r'\s*\(\d{4}\).*$', '', title_str)
    title_str = re.sub(r'\s*&#8212;.*$', '', title_str)
    title_str = re.sub(r'\s*—.*$', '', title_str)
    return title_str.strip()

def fetch_from_tmdb_api(tmdb_id, api_key):
    url = f"https://api.themoviedb.org/3/movie/{tmdb_id}?api_key={api_key}&language=pt-BR&append_to_response=credits"
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode('utf-8'))
    
    genres = [g['name'] for g in data.get('genres', [])]
    directors = [c['name'] for c in data.get('credits', {}).get('crew', []) if c.get('job') == 'Director']
    cast = [c['name'] for c in data.get('credits', {}).get('cast', [])[:4]]
    
    poster_path = data.get('poster_path')
    poster_url = f"https://image.tmdb.org/t/p/w500{poster_path}" if poster_path else ""
    
    runtime_mins = data.get('runtime')
    runtime_str = ""
    if runtime_mins:
        hrs = runtime_mins // 60
        mins = runtime_mins % 60
        runtime_str = f"{hrs}h {mins}m" if hrs > 0 else f"{mins}m"
        
    return {
        'title_pt': data.get('title') or data.get('original_title') or "",
        'poster_url': poster_url,
        'synopsis': data.get('overview') or "",
        'runtime': runtime_str,
        'primary_genre': genres[0] if genres else "Outros",
        'genres': genres if genres else ["Outros"],
        'director': ", ".join(directors) if directors else "N/A",
        'main_actor': ", ".join(cast) if cast else "N/A"
    }

def fetch_from_tmdb_web(tmdb_id):
    url = f"https://www.themoviedb.org/movie/{tmdb_id}?language=pt-BR"
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
    
    res = {
        'title_pt': '',
        'poster_url': '',
        'synopsis': '',
        'runtime': '',
        'primary_genre': 'Outros',
        'genres': [],
        'director': 'N/A',
        'main_actor': 'N/A'
    }
    
    with urllib.request.urlopen(req, timeout=12) as response:
        html = response.read().decode('utf-8')
        soup = BeautifulSoup(html, 'html.parser')
        
        og_title = re.search(r'<meta property="og:title" content="(.*?)"', html)
        if og_title:
            res['title_pt'] = clean_title(og_title.group(1))

        og_image = re.search(r'<meta property="og:image" content="(.*?)"', html)
        if og_image:
            res['poster_url'] = og_image.group(1).strip()

        og_desc = re.search(r'<meta property="og:description" content="(.*?)"', html)
        if og_desc:
            res['synopsis'] = og_desc.group(1).strip()

        genres = [a.get_text(strip=True) for a in soup.select('span.genres a')]
        if genres:
            res['genres'] = genres
            res['primary_genre'] = genres[0]

        runtime_span = soup.select_one('span.runtime')
        if runtime_span:
            res['runtime'] = runtime_span.get_text(strip=True)

        directors = []
        profile_li = soup.select('ol.people li.profile')
        for li in profile_li:
            jobs = [p.get_text(strip=True) for p in li.select('p.character')]
            name_el = li.select_one('p a')
            if name_el and any('Director' in j or 'Diretor' in j or 'Direção' in j for j in jobs):
                directors.append(name_el.get_text(strip=True))
        if directors:
            res['director'] = ', '.join(directors)

        cast_items = soup.select('ol.people.scroller li.card')
        cast = []
        for card in cast_items[:3]:
            p_name = card.select_one('p a')
            if p_name:
                cast.append(p_name.get_text(strip=True))
        if cast:
            res['main_actor'] = ', '.join(cast)
            
    return res

def process_item(item, api_key=None):
    movie_data = item.get('movie', {})
    tmdb_id = movie_data.get('ids', {}).get('tmdb')
    imdb_id = movie_data.get('ids', {}).get('imdb')
    title_orig = movie_data.get('title', 'Sem título')
    year = movie_data.get('year', 'N/A')
    
    movie_entry = {
        'id': tmdb_id or imdb_id or title_orig,
        'tmdb_id': tmdb_id,
        'imdb_id': imdb_id,
        'title_orig': title_orig,
        'year': year,
        'title_pt': title_orig,
        'poster_url': '',
        'synopsis': 'Sinopse não disponível.',
        'runtime': 'N/A',
        'primary_genre': 'Outros',
        'genres': ['Outros'],
        'director': 'N/A',
        'main_actor': 'N/A',
        'listed_at': item.get('listed_at', '')
    }

    if tmdb_id:
        try:
            if api_key:
                meta = fetch_from_tmdb_api(tmdb_id, api_key)
            else:
                meta = fetch_from_tmdb_web(tmdb_id)
            
            if meta.get('title_pt'):
                movie_entry['title_pt'] = meta['title_pt']
            if meta.get('poster_url'):
                movie_entry['poster_url'] = meta['poster_url']
            if meta.get('synopsis'):
                movie_entry['synopsis'] = meta['synopsis']
            if meta.get('runtime'):
                movie_entry['runtime'] = meta['runtime']
            if meta.get('primary_genre'):
                movie_entry['primary_genre'] = meta['primary_genre']
            if meta.get('genres'):
                movie_entry['genres'] = meta['genres']
            if meta.get('director') and meta['director'] != 'N/A':
                movie_entry['director'] = meta['director']
            if meta.get('main_actor') and meta['main_actor'] != 'N/A':
                movie_entry['main_actor'] = meta['main_actor']
        except Exception as e:
            pass

    return movie_entry

def generate_html(movies, output_file):
    # Group movies by primary genre
    genres_map = {}
    for m in movies:
        genre = m.get('primary_genre') or 'Outros'
        if genre not in genres_map:
            genres_map[genre] = []
        genres_map[genre].append(m)

    # Sort genre names alphabetically, keeping "Outros" last
    sorted_genres = sorted(genres_map.keys(), key=lambda g: ("zzzz" if g == "Outros" else g))

    total_movies = len(movies)
    total_genres = len(genres_map)

    html_template = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0">
    <title>Minha Watchlist - Trakt.tv</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg-body: #0b0f19;
            --bg-card: #151c2c;
            --bg-card-hover: #1c263c;
            --bg-header: rgba(11, 15, 25, 0.92);
            --border-color: rgba(255, 255, 255, 0.08);
            --border-hover: rgba(255, 255, 255, 0.2);
            --text-primary: #f3f4f6;
            --text-secondary: #9ca3af;
            --text-muted: #6b7280;
            --accent-color: #ef4444;
            --accent-hover: #dc2626;
            --badge-bg: rgba(239, 68, 68, 0.15);
            --badge-text: #fca5a5;
            --radius-lg: 16px;
            --radius-md: 12px;
            --radius-sm: 8px;
            --shadow-card: 0 10px 25px -5px rgba(0, 0, 0, 0.5), 0 8px 10px -6px rgba(0, 0, 0, 0.3);
        }}

        * {{
            box-sizing: border-box;
            margin: 0;
            padding: 0;
            -webkit-tap-highlight-color: transparent;
        }}

        body {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: var(--bg-body);
            color: var(--text-primary);
            line-height: 1.5;
            padding-bottom: 60px;
            min-height: 100vh;
        }}

        /* Header & Controls */
        header {{
            position: sticky;
            top: 0;
            z-index: 100;
            background: var(--bg-header);
            backdrop-filter: blur(16px);
            -webkit-backdrop-filter: blur(16px);
            border-bottom: 1px solid var(--border-color);
            padding: 16px 0;
            margin-bottom: 24px;
        }}

        .header-container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 0 20px;
            display: flex;
            flex-direction: column;
            gap: 14px;
        }}

        .top-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
        }}

        .brand-info {{
            display: flex;
            align-items: center;
            gap: 12px;
        }}

        .brand-title {{
            font-size: 1.5rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            background: linear-gradient(135deg, #ffffff 0%, #9ca3af 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}

        .stats-badge {{
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid var(--border-color);
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 0.8rem;
            font-weight: 600;
            color: var(--text-secondary);
            white-space: nowrap;
        }}

        .stats-badge span {{
            color: var(--accent-color);
            font-weight: 700;
        }}

        .controls-row {{
            display: flex;
            align-items: center;
            gap: 10px;
            width: 100%;
        }}

        .search-box {{
            position: relative;
            flex: 1;
        }}

        .search-box input {{
            width: 100%;
            padding: 10px 14px 10px 38px;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-md);
            color: var(--text-primary);
            font-size: 0.92rem;
            font-family: inherit;
            transition: all 0.2s ease;
        }}

        .search-box input:focus {{
            outline: none;
            background: rgba(255, 255, 255, 0.1);
            border-color: var(--accent-color);
            box-shadow: 0 0 0 3px rgba(239, 68, 68, 0.2);
        }}

        .search-box svg {{
            position: absolute;
            left: 12px;
            top: 50%;
            transform: translateY(-50%);
            width: 18px;
            height: 18px;
            fill: none;
            stroke: var(--text-muted);
            stroke-width: 2;
        }}

        /* View Mode Switcher */
        .view-btn-group {{
            display: flex;
            background: rgba(255, 255, 255, 0.06);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-md);
            padding: 2px;
            gap: 2px;
            flex-shrink: 0;
        }}

        .view-btn {{
            background: transparent;
            border: none;
            color: var(--text-muted);
            padding: 8px 10px;
            border-radius: var(--radius-sm);
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s ease;
        }}

        .view-btn.active {{
            background: var(--accent-color);
            color: #ffffff;
        }}

        .view-btn svg {{
            width: 18px;
            height: 18px;
            fill: currentColor;
        }}

        /* Genre Nav Pills */
        .genre-nav-wrapper {{
            max-width: 1400px;
            margin: 0 auto 24px auto;
            padding: 0 20px;
        }}

        .genre-nav {{
            display: flex;
            gap: 8px;
            overflow-x: auto;
            scrollbar-width: none;
            -ms-overflow-style: none;
            -webkit-overflow-scrolling: touch;
            padding-bottom: 4px;
        }}

        .genre-nav::-webkit-scrollbar {{
            display: none;
        }}

        .genre-pill {{
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid var(--border-color);
            color: var(--text-secondary);
            padding: 7px 16px;
            border-radius: 30px;
            font-size: 0.85rem;
            font-weight: 600;
            white-space: nowrap;
            cursor: pointer;
            text-decoration: none;
            transition: all 0.2s ease;
            flex-shrink: 0;
        }}

        .genre-pill:hover, .genre-pill.active {{
            background: var(--accent-color);
            color: #ffffff;
            border-color: var(--accent-color);
            box-shadow: 0 4px 12px rgba(239, 68, 68, 0.3);
        }}

        /* Container Main */
        main {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 0 20px;
        }}

        .genre-section {{
            margin-bottom: 40px;
        }}

        .genre-header {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 18px;
            padding-bottom: 10px;
            border-bottom: 1px solid var(--border-color);
        }}

        .genre-title {{
            font-size: 1.35rem;
            font-weight: 700;
            color: var(--text-primary);
        }}

        .genre-count {{
            background: var(--badge-bg);
            color: var(--badge-text);
            font-size: 0.75rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 10px;
        }}

        /* GRID VIEW (Default Desktop) */
        .movies-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
            gap: 20px;
        }}

        .movie-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: var(--radius-lg);
            overflow: hidden;
            display: flex;
            flex-direction: column;
            transition: transform 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease;
            box-shadow: var(--shadow-card);
        }}

        .movie-card:hover {{
            transform: translateY(-4px);
            border-color: var(--border-hover);
        }}

        .poster-wrapper {{
            position: relative;
            width: 100%;
            aspect-ratio: 2 / 3;
            background: #1e293b;
            overflow: hidden;
        }}

        .poster-img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.3s ease;
        }}

        .movie-card:hover .poster-img {{
            transform: scale(1.03);
        }}

        .poster-placeholder {{
            width: 100%;
            height: 100%;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            color: var(--text-muted);
            gap: 8px;
            padding: 20px;
            text-align: center;
        }}

        .poster-badge {{
            position: absolute;
            top: 10px;
            right: 10px;
            background: rgba(11, 15, 25, 0.85);
            backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.15);
            color: var(--text-primary);
            padding: 3px 8px;
            border-radius: 6px;
            font-size: 0.78rem;
            font-weight: 700;
        }}

        .movie-info {{
            padding: 16px;
            display: flex;
            flex-direction: column;
            flex: 1;
            gap: 10px;
        }}

        .movie-titles {{
            display: flex;
            flex-direction: column;
            gap: 3px;
        }}

        .title-pt {{
            font-size: 1.1rem;
            font-weight: 700;
            color: var(--text-primary);
            line-height: 1.3;
        }}

        .title-orig {{
            font-size: 0.82rem;
            color: var(--text-secondary);
            font-style: italic;
        }}

        .movie-meta-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            font-size: 0.75rem;
            color: var(--text-muted);
        }}

        .meta-pill {{
            background: rgba(255, 255, 255, 0.05);
            padding: 3px 7px;
            border-radius: 5px;
            display: inline-flex;
            align-items: center;
            gap: 4px;
        }}

        .synopsis {{
            font-size: 0.85rem;
            color: var(--text-secondary);
            line-height: 1.45;
            display: -webkit-box;
            -webkit-line-clamp: 3;
            -webkit-box-orient: vertical;
            overflow: hidden;
        }}

        .movie-credits {{
            margin-top: auto;
            padding-top: 10px;
            border-top: 1px solid rgba(255, 255, 255, 0.05);
            display: flex;
            flex-direction: column;
            gap: 4px;
            font-size: 0.78rem;
        }}

        .credit-item {{
            display: flex;
            gap: 6px;
            color: var(--text-secondary);
        }}

        .credit-label {{
            color: var(--text-muted);
            font-weight: 600;
            min-width: 55px;
        }}

        .credit-value {{
            color: var(--text-primary);
            font-weight: 500;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}

        /* LIST VIEW MODE */
        .list-view .movies-grid {{
            grid-template-columns: 1fr;
            gap: 14px;
        }}

        .list-view .movie-card {{
            flex-direction: row;
            align-items: stretch;
            min-height: 160px;
        }}

        .list-view .poster-wrapper {{
            width: 110px;
            min-width: 110px;
            aspect-ratio: auto;
            height: auto;
        }}

        .list-view .synopsis {{
            -webkit-line-clamp: 2;
        }}

        /* MOBILE RESPONSIVE MEDIA QUERIES */
        @media (max-width: 640px) {{
            header {{
                padding: 12px 0;
                margin-bottom: 16px;
            }}

            .header-container {{
                padding: 0 14px;
                gap: 10px;
            }}

            .brand-title {{
                font-size: 1.25rem;
            }}

            .stats-badge {{
                font-size: 0.72rem;
                padding: 3px 8px;
            }}

            .genre-nav-wrapper {{
                padding: 0 14px;
                margin-bottom: 16px;
            }}

            .genre-pill {{
                padding: 6px 12px;
                font-size: 0.8rem;
            }}

            main {{
                padding: 0 14px;
            }}

            .genre-title {{
                font-size: 1.15rem;
            }}

            /* Responsive Grid on Mobile: 2 Columns for Grid mode */
            .movies-grid {{
                grid-template-columns: repeat(2, 1fr);
                gap: 12px;
            }}

            .movie-card {{
                border-radius: var(--radius-md);
            }}

            .movie-info {{
                padding: 10px;
                gap: 6px;
            }}

            .title-pt {{
                font-size: 0.92rem;
                line-height: 1.25;
            }}

            .title-orig {{
                font-size: 0.75rem;
            }}

            .synopsis {{
                font-size: 0.78rem;
                -webkit-line-clamp: 2;
                display: -webkit-box;
            }}

            .movie-credits {{
                padding-top: 6px;
                font-size: 0.72rem;
            }}

            .credit-label {{
                min-width: 48px;
            }}

            /* List view layout on mobile */
            .list-view .movies-grid {{
                grid-template-columns: 1fr;
                gap: 10px;
            }}

            .list-view .movie-card {{
                min-height: 135px;
            }}

            .list-view .poster-wrapper {{
                width: 95px;
                min-width: 95px;
            }}

            .list-view .movie-info {{
                padding: 10px;
            }}
        }}

        @media (min-width: 641px) and (max-width: 1024px) {{
            .movies-grid {{
                grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
                gap: 16px;
            }}
        }}

        .no-results {{
            text-align: center;
            padding: 60px 20px;
            color: var(--text-muted);
            font-size: 1rem;
            display: none;
        }}
    </style>
</head>
<body class="grid-view">

    <header>
        <div class="header-container">
            <div class="top-row">
                <div class="brand-info">
                    <h1 class="brand-title">Watchlist</h1>
                    <div class="stats-badge">
                        <span>{total_movies}</span> filmes • <span>{total_genres}</span> gêneros
                    </div>
                </div>
            </div>
            <div class="controls-row">
                <div class="search-box">
                    <svg viewBox="0 0 24 24"><path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path></svg>
                    <input type="text" id="searchInput" placeholder="Buscar por título, diretor, ator..." onkeyup="filterMovies()">
                </div>
                <div class="view-btn-group">
                    <button class="view-btn active" id="btnGrid" onclick="setViewMode('grid')" title="Visualização em Grade">
                        <svg viewBox="0 0 24 24"><path d="M4 4h6v6H4V4zm10 0h6v6h-6V4zM4 14h6v6H4v-6zm10 0h6v6h-6v-6z"/></svg>
                    </button>
                    <button class="view-btn" id="btnList" onclick="setViewMode('list')" title="Visualização em Lista">
                        <svg viewBox="0 0 24 24"><path d="M4 6h16v2H4V6zm0 5h16v2H4v-2zm0 5h16v2H4v-2z"/></svg>
                    </button>
                </div>
            </div>
        </div>
    </header>

    <div class="genre-nav-wrapper">
        <nav class="genre-nav">
            <button class="genre-pill active" onclick="filterGenre('all', this)">Todos ({total_movies})</button>
"""

    for genre in sorted_genres:
        count = len(genres_map[genre])
        safe_id = re.sub(r'\W+', '-', genre.lower())
        html_template += f'            <button class="genre-pill" onclick="filterGenre(\'{safe_id}\', this)">{genre} ({count})</button>\n'

    html_template += """        </nav>
    </div>

    <main id="moviesContainer">
"""

    for genre in sorted_genres:
        g_movies = genres_map[genre]
        safe_id = re.sub(r'\W+', '-', genre.lower())

        html_template += f"""
        <section class="genre-section" data-genre-section="{safe_id}">
            <div class="genre-header">
                <h2 class="genre-title">{genre}</h2>
                <span class="genre-count">{len(g_movies)} { 'filme' if len(g_movies) == 1 else 'filmes' }</span>
            </div>
            <div class="movies-grid">
"""
        for m in g_movies:
            title_pt = m['title_pt']
            title_orig = m['title_orig']
            year = m['year']
            runtime = m['runtime']
            poster_url = m['poster_url']
            synopsis = m['synopsis']
            director = m['director']
            actor = m['main_actor']

            # Search text helper
            search_data = f"{title_pt} {title_orig} {director} {actor} {year}".lower()

            html_template += f"""
                <article class="movie-card" data-search="{search_data}">
                    <div class="poster-wrapper">
                        { f'<img src="{poster_url}" alt="Capa de {title_pt}" class="poster-img" loading="lazy" onerror="this.style.display=\'none\'; this.nextElementSibling.style.display=\'flex\';">' if poster_url else '' }
                        <div class="poster-placeholder" style="{ 'display:none;' if poster_url else 'display:flex;' }">
                            <svg width="32" height="32" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M7 4v16M17 4v16M3 8h18M3 16h18"></path></svg>
                            <span style="font-size:0.75rem;">Sem Imagem</span>
                        </div>
                        { f'<span class="poster-badge">{year}</span>' if year else '' }
                    </div>
                    <div class="movie-info">
                        <div class="movie-titles">
                            <h3 class="title-pt">{title_pt}</h3>
                            { f'<span class="title-orig">{title_orig}</span>' if title_orig and title_orig != title_pt else '' }
                        </div>
                        
                        <div class="movie-meta-pills">
                            { f'<span class="meta-pill">⏱️ {runtime}</span>' if runtime and runtime != 'N/A' else '' }
                            <span class="meta-pill">🏷️ {genre}</span>
                        </div>

                        <p class="synopsis">{synopsis}</p>

                        <div class="movie-credits">
                            <div class="credit-item">
                                <span class="credit-label">Direção:</span>
                                <span class="credit-value" title="{director}">{director}</span>
                            </div>
                            <div class="credit-item">
                                <span class="credit-label">Elenco:</span>
                                <span class="credit-value" title="{actor}">{actor}</span>
                            </div>
                        </div>
                    </div>
                </article>
"""
        html_template += """
            </div>
        </section>
"""

    html_template += """
        <div id="noResults" class="no-results">
            Nenhum filme encontrado para a sua busca.
        </div>
    </main>

    <script>
        let currentGenre = 'all';

        function setViewMode(mode) {
            const body = document.body;
            const btnGrid = document.getElementById('btnGrid');
            const btnList = document.getElementById('btnList');

            if (mode === 'list') {
                body.classList.remove('grid-view');
                body.classList.add('list-view');
                btnList.classList.add('active');
                btnGrid.classList.remove('active');
            } else {
                body.classList.remove('list-view');
                body.classList.add('grid-view');
                btnGrid.classList.add('active');
                btnList.classList.remove('active');
            }
            try {
                localStorage.setItem('watchlist_view_mode', mode);
            } catch(e) {}
        }

        // Restore view mode preference
        (function() {
            try {
                const savedMode = localStorage.getItem('watchlist_view_mode');
                if (savedMode === 'list') {
                    setViewMode('list');
                }
            } catch(e) {}
        })();

        function filterGenre(genreId, btnElement) {
            currentGenre = genreId;
            
            // Update active pill
            document.querySelectorAll('.genre-pill').forEach(btn => btn.classList.remove('active'));
            if (btnElement) {
                btnElement.classList.add('active');
                btnElement.scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
            }

            filterMovies();
        }

        function filterMovies() {
            const query = document.getElementById('searchInput').value.toLowerCase().trim();
            const sections = document.querySelectorAll('.genre-section');
            let totalVisible = 0;

            sections.forEach(section => {
                const sectionGenre = section.getAttribute('data-genre-section');
                const matchesGenre = (currentGenre === 'all' || sectionGenre === currentGenre);

                if (!matchesGenre) {
                    section.style.display = 'none';
                    return;
                }

                const cards = section.querySelectorAll('.movie-card');
                let visibleInSection = 0;

                cards.forEach(card => {
                    const searchData = card.getAttribute('data-search');
                    const matchesSearch = !query || searchData.includes(query);

                    if (matchesSearch) {
                        card.style.display = 'flex';
                        visibleInSection++;
                        totalVisible++;
                    } else {
                        card.style.display = 'none';
                    }
                });

                if (visibleInSection > 0) {
                    section.style.display = 'block';
                } else {
                    section.style.display = 'none';
                }
            });

            const noResultsEl = document.getElementById('noResults');
            if (totalVisible === 0) {
                noResultsEl.style.display = 'block';
            } else {
                noResultsEl.style.display = 'none';
            }
        }
    </script>
</body>
</html>
"""

    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_template)

    print(f"\n✅ HTML gerado com sucesso em: {os.path.abspath(output_file)}")


def main():
    parser = argparse.ArgumentParser(description="Gera um HTML elegante a partir de uma watchlist do Trakt.tv.")
    parser.add_argument("input_file", help="Caminho para o arquivo JSON da watchlist do Trakt (ex: lists-watchlist.json)")
    parser.add_argument("-o", "--output", default="watchlist.html", help="Caminho do arquivo HTML de saída (padrão: watchlist.html)")
    parser.add_argument("-c", "--cache", default=".watchlist_cache.json", help="Arquivo de cache para os metadados baixados")
    parser.add_argument("-w", "--workers", type=int, default=12, help="Número de threads simultâneas para busca na web")
    parser.add_argument("--tmdb-key", default=os.getenv("TMDB_API_KEY"), help="Chave de API do TMDB (opcional, acelera e fornece dados oficiais)")
    parser.add_argument("--no-cache", action="store_true", help="Ignora o cache existente e força novas buscas")
    
    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Erro: O arquivo '{args.input_file}' não foi encontrado.")
        sys.exit(1)

    print(f"📂 Lendo watchlist de: {args.input_file}")
    with open(args.input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Filter movies
    movie_items = [x for x in data if x.get('type') == 'movie']
    print(f"🎬 Encontrados {len(movie_items)} filmes na lista (de {len(data)} itens totais).")

    # Cache handling
    cache = {}
    if not args.no_cache and os.path.exists(args.cache):
        try:
            with open(args.cache, 'r', encoding='utf-8') as f:
                cache = json.load(f)
            print(f"⚡ Cache carregado: {len(cache)} itens em cache.")
        except Exception as e:
            print(f"Aviso: Não foi possível carregar o cache ({e}).")

    processed_movies = []
    to_fetch = []

    for item in movie_items:
        tmdb_id = str(item.get('movie', {}).get('ids', {}).get('tmdb', ''))
        imdb_id = str(item.get('movie', {}).get('ids', {}).get('imdb', ''))
        cache_key = tmdb_id or imdb_id or item.get('movie', {}).get('title')

        if cache_key and cache_key in cache:
            processed_movies.append(cache[cache_key])
        else:
            to_fetch.append((cache_key, item))

    if to_fetch:
        print(f"🌐 Buscando dados complementares para {len(to_fetch)} filmes na internet ({args.workers} threads)...")
        fetched_count = 0
        with ThreadPoolExecutor(max_workers=args.workers) as executor:
            future_to_key = {
                executor.submit(process_item, item, args.tmdb_key): key 
                for key, item in to_fetch
            }
            for future in as_completed(future_to_key):
                key = future_to_key[future]
                try:
                    res = future.result()
                    processed_movies.append(res)
                    if key:
                        cache[key] = res
                    fetched_count += 1
                    print(f"\r  Progress: {fetched_count}/{len(to_fetch)} filmes processados...", end="", flush=True)
                except Exception as e:
                    print(f"\n  Erro ao processar item: {e}")

        print("\n✨ Busca concluída!")

        # Save cache
        try:
            with open(args.cache, 'w', encoding='utf-8') as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            print(f"💾 Cache atualizado em: {args.cache}")
        except Exception as e:
            print(f"Aviso: Não foi possível salvar o cache ({e}).")
    else:
        print("⚡ Todos os filmes foram recuperados do cache instantaneamente!")

    generate_html(processed_movies, args.output)

if __name__ == "__main__":
    main()
