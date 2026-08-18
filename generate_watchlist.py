#!/usr/bin/env python3
"""
Trakt Watchlist HTML Generator
------------------------------
Transforms Trakt.tv watchlist JSON export(s) into an elegant, responsive HTML showcase
grouped by primary genre, complete with Portuguese metadata, posters, runtime, director, 
cast, and interactive search/filtering using Jinja2 templates.

Usage:
    # Single or multiple files:
    uv run python generate_watchlist.py data/lists-watchlist-1.json data/lists-watchlist-2.json -o watchlist.html

    # Using shell glob expansion:
    uv run python generate_watchlist.py data/lists-watchlist-*.json -o watchlist.html
"""

import os
import sys
import json
import re
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Optional
from bs4 import BeautifulSoup
from jinja2 import Environment, FileSystemLoader
import typer

app = typer.Typer(
    help="Gera um HTML elegante a partir de uma ou mais exportações de watchlist do Trakt.tv.",
    add_completion=False,
    rich_markup_mode="rich"
)

DEFAULT_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0',
    'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7'
}

def clean_title(title_str):
    if not title_str:
        return ""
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

import time

def find_youtube_trailer(soup, html, title_pt, title_orig, year):
    trailers = []
    if soup:
        for a in soup.select('a.play_trailer'):
            v_id = a.get('data-id')
            v_title = a.get('data-title', '')
            if v_id and not any(t[0] == v_id for t in trailers):
                trailers.append((v_id, v_title))

    matches = re.findall(r'data-site="YouTube"\s+data-id="([a-zA-Z0-9_-]+)"(?:\s+data-title="(.*?)")?', html)
    for v_id, v_title in matches:
        if not any(t[0] == v_id for t in trailers):
            trailers.append((v_id, v_title))

    if trailers:
        # Priority 1: Dubbed trailer (DUB, dublado)
        for v_id, v_title in trailers:
            t_low = v_title.lower()
            if 'dub' in t_low or 'dublado' in t_low:
                return f"https://www.youtube.com/watch?v={v_id}"
        
        # Priority 2: Legendado / Official / Trailer
        for v_id, v_title in trailers:
            t_low = v_title.lower()
            if 'official' in t_low or 'oficial' in t_low or 'legendado' in t_low or 'trailer' in t_low:
                return f"https://www.youtube.com/watch?v={v_id}"

        return f"https://www.youtube.com/watch?v={trailers[0][0]}"

    search_q = urllib.parse.quote(f"Trailer Oficial Dublado {title_pt or title_orig} {year}".strip())
    return f"https://www.youtube.com/results?search_query={search_q}"

def fetch_from_tmdb_web(tmdb_id, title_orig="", year="N/A", retries=3):
    url = f"https://www.themoviedb.org/movie/{tmdb_id}?language=pt-BR"
    
    res = {
        'title_pt': '',
        'poster_url': '',
        'synopsis': '',
        'runtime': '',
        'primary_genre': 'Outros',
        'genres': [],
        'director': 'N/A',
        'main_actor': 'N/A',
        'trailer_url': ''
    }
    
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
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

                res['trailer_url'] = find_youtube_trailer(soup, html, res['title_pt'], title_orig, year)

                if res['title_pt'] or res['poster_url']:
                    break
        except Exception:
            if attempt < retries - 1:
                time.sleep(1 + attempt * 0.5)
            
    if not res['trailer_url']:
        search_q = urllib.parse.quote(f"Trailer Oficial Dublado {res['title_pt'] or title_orig} {year}".strip())
        res['trailer_url'] = f"https://www.youtube.com/results?search_query={search_q}"

    return res


def fetch_a24_tmdb_ids(cache_file=".a24_cache.json"):
    if os.path.exists(cache_file):
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return set(data.get('a24_ids', []))
        except Exception:
            pass

    print("🌐 Buscando catálogo oficial da produtora A24 no TMDB...")
    a24_ids = set()
    headers = DEFAULT_HEADERS
    for page in range(1, 15):
        url = f"https://www.themoviedb.org/company/41077-a24/movie?page={page}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode('utf-8')
                ids = re.findall(r'/movie/(\d+)', html)
                if not ids:
                    break
                a24_ids.update(int(i) for i in ids)
        except Exception:
            break

    try:
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump({'a24_ids': sorted(list(a24_ids))}, f, indent=2)
    except Exception:
        pass

    return a24_ids


def process_item(item, api_key=None, a24_ids=None):
    movie_data = item.get('movie', {})
    tmdb_id = movie_data.get('ids', {}).get('tmdb')
    imdb_id = movie_data.get('ids', {}).get('imdb')
    title_orig = movie_data.get('title', 'Sem título')
    year = movie_data.get('year', 'N/A')
    
    search_q = urllib.parse.quote(f"Trailer Oficial Dublado {title_orig} {year}".strip())
    default_trailer = f"https://www.youtube.com/results?search_query={search_q}"

    is_a24 = bool(tmdb_id and a24_ids and int(tmdb_id) in a24_ids)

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
        'trailer_url': default_trailer,
        'is_a24': is_a24,
        'studio': 'A24' if is_a24 else '',
        'listed_at': item.get('listed_at', '')
    }

    if tmdb_id:
        try:
            if api_key:
                meta = fetch_from_tmdb_api(tmdb_id, api_key)
            else:
                meta = fetch_from_tmdb_web(tmdb_id, title_orig, year)
            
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
            if meta.get('trailer_url'):
                movie_entry['trailer_url'] = meta['trailer_url']
        except Exception:
            pass

    return movie_entry



def get_movie_identities(item):
    movie = item.get('movie', {}) if isinstance(item, dict) else {}
    ids = movie.get('ids', {}) if isinstance(movie, dict) else {}
    keys = []
    if ids.get('tmdb'):
        keys.append(f"tmdb:{ids['tmdb']}")
    if ids.get('imdb'):
        keys.append(f"imdb:{ids['imdb']}")
    if ids.get('trakt'):
        keys.append(f"trakt:{ids['trakt']}")
    if ids.get('slug'):
        keys.append(f"slug:{ids['slug']}")
    title = str(movie.get('title') or '').strip().lower()
    year = str(movie.get('year') or '')
    if title:
        keys.append(f"title:{title}_{year}")
    return keys


def load_watchlist_files(file_paths: list[Path]):
    all_movie_items = []
    seen_movie_keys = set()
    total_raw_items = 0

    print(f"📂 Carregando {len(file_paths)} arquivo(s) de watchlist:")
    for path in file_paths:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            print(f"  ❌ Erro ao ler '{path}': {e}")
            continue

        if isinstance(data, dict):
            data = [data]
        elif not isinstance(data, list):
            print(f"  ⚠️ Conteúdo inesperado em '{path}', ignorando.")
            continue

        total_raw_items += len(data)
        file_movie_count = 0

        for item in data:
            if not isinstance(item, dict) or item.get('type') != 'movie':
                continue
            
            file_movie_count += 1
            keys = get_movie_identities(item)
            if keys and any(k in seen_movie_keys for k in keys):
                # Duplicate movie item across files
                continue

            for k in keys:
                seen_movie_keys.add(k)

            all_movie_items.append(item)

        print(f"  - {path}: {len(data)} itens ({file_movie_count} filmes)")

    print(f"🎬 Total consolidado: {total_raw_items} itens lidos -> {len(all_movie_items)} filmes únicos a processar.")
    return all_movie_items


def generate_html(movies, output_file: Path | str, template_dir: Path | str = "templates", template_name="watchlist.html.j2"):
    genres_map = {}
    for m in movies:
        genre = m.get('primary_genre') or 'Outros'
        if genre not in genres_map:
            genres_map[genre] = []
        genres_map[genre].append(m)

    sorted_genres = sorted(genres_map.keys(), key=lambda g: ("zzzz" if g == "Outros" else g))
    a24_count = sum(1 for m in movies if m.get('is_a24'))

    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        trim_blocks=True,
        lstrip_blocks=True
    )
    env.filters['regex_replace'] = lambda s, find, replace: re.sub(find, replace, s)

    template = env.get_template(template_name)
    rendered_html = template.render(
        movies=movies,
        genres_map=genres_map,
        sorted_genres=sorted_genres,
        total_movies=len(movies),
        total_genres=len(genres_map),
        a24_count=a24_count
    )

    # Lightweight HTML minification (strip empty lines and redundant edge whitespace)
    minified_lines = [line.strip() for line in rendered_html.splitlines() if line.strip()]
    rendered_html = '\n'.join(minified_lines)

    output_path = Path(output_file)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(rendered_html)

    print(f"\n✅ HTML gerado com sucesso em: {output_path.resolve()}")


@app.command()
def main(
    input_files: list[Path] = typer.Argument(
        ...,
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        help="Caminho(s) para o(s) arquivo(s) JSON da watchlist do Trakt."
    ),
    output: Path = typer.Option(
        Path("watchlist.html"),
        "--output", "-o",
        help="Caminho do arquivo HTML de saída."
    ),
    cache_file: Path = typer.Option(
        Path(".watchlist_cache.json"),
        "--cache", "-c",
        help="Arquivo de cache para os metadados baixados."
    ),
    workers: int = typer.Option(
        12,
        "--workers", "-w",
        help="Número de threads simultâneas para busca na web."
    ),
    template_dir: Path = typer.Option(
        Path("templates"),
        "--template-dir", "-t",
        help="Diretório onde ficam os templates Jinja2."
    ),
    tmdb_key: Optional[str] = typer.Option(
        None,
        "--tmdb-key",
        envvar="TMDB_API_KEY",
        help="Chave de API do TMDB (opcional, acelera e fornece dados oficiais)."
    ),
    no_cache: bool = typer.Option(
        False,
        "--no-cache",
        help="Ignora o cache existente e força novas buscas."
    ),
):
    # Fetch A24 catalog IDs
    a24_ids = fetch_a24_tmdb_ids()
    print(f"🎬 Catálogo A24 mapeado: {len(a24_ids)} filmes cadastrados na A24.")

    movie_items = load_watchlist_files(input_files)
    if not movie_items:
        print("⚠️ Nenhum filme encontrado nos arquivos informados.")
        raise typer.Exit(code=0)

    cache = {}
    cache_str = str(cache_file)
    if not no_cache and os.path.exists(cache_str):
        try:
            with open(cache_str, 'r', encoding='utf-8') as f:
                cache = json.load(f)
            print(f"⚡ Cache carregado: {len(cache)} itens em cache.")
        except Exception as e:
            print(f"Aviso: Não foi possível carregar o cache ({e}).")

    processed_movies = [None] * len(movie_items)
    to_fetch = []

    for idx, item in enumerate(movie_items):
        movie_data = item.get('movie', {}) if isinstance(item, dict) else {}
        tmdb_id = str(movie_data.get('ids', {}).get('tmdb', '')) if movie_data.get('ids', {}).get('tmdb') else ''
        imdb_id = str(movie_data.get('ids', {}).get('imdb', '')) if movie_data.get('ids', {}).get('imdb') else ''
        cache_key = tmdb_id or imdb_id or movie_data.get('title')

        cached_val = cache.get(cache_key) if cache_key else None
        if cached_val and (cached_val.get('poster_url') or cached_val.get('director') != 'N/A'):
            entry = dict(cached_val)
            if item.get('listed_at'):
                entry['listed_at'] = item.get('listed_at')
            processed_movies[idx] = entry
        else:
            to_fetch.append((idx, cache_key, item))

    if to_fetch:
        print(f"🌐 Buscando dados complementares para {len(to_fetch)} filmes na internet ({workers} threads)...")
        fetched_count = 0
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_info = {
                executor.submit(process_item, item, tmdb_key, a24_ids): (idx, key) 
                for idx, key, item in to_fetch
            }
            for future in as_completed(future_to_info):
                idx, key = future_to_info[future]
                try:
                    res = future.result()
                    processed_movies[idx] = res
                    if key and (res.get('poster_url') or res.get('director') != 'N/A'):
                        cache[key] = res
                    fetched_count += 1
                    print(f"\r  Progress: {fetched_count}/{len(to_fetch)} filmes processados...", end="", flush=True)
                except Exception as e:
                    print(f"\n  Erro ao processar item {idx}: {e}")

        print("\n✨ Busca concluída!")

        try:
            with open(cache_str, 'w', encoding='utf-8') as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
            print(f"💾 Cache atualizado em: {cache_str}")
        except Exception as e:
            print(f"Aviso: Não foi possível salvar o cache ({e}).")
    else:
        print("⚡ Todos os filmes foram recuperados do cache instantaneamente!")

    # Filter out any items that failed completely
    valid_movies = [m for m in processed_movies if m is not None]

    # Ensure is_a24 and studio flags are set for all movies
    for m in valid_movies:
        tid = m.get('tmdb_id')
        if tid and int(tid) in a24_ids:
            m['is_a24'] = True
            m['studio'] = 'A24'
        else:
            m['is_a24'] = False
            m['studio'] = m.get('studio', '')

    generate_html(valid_movies, output, template_dir=template_dir)


if __name__ == "__main__":
    app()
