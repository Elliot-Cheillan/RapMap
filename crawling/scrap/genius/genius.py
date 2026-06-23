import requests
import time
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup


def detect_artist_language(genius_id, token, proxy=None):
    proxies_dict = {"http": proxy, "https": proxy} if proxy else None

    response = requests.get(
        f"https://api.genius.com/artists/{genius_id}/songs",
        headers={"Authorization": f"Bearer {token}"},
        proxies=proxies_dict,
        params={"per_page": 10, "page": 1, "sort": "popularity"},
    )

    if response.status_code == 429:
        time.sleep(60)
        return detect_artist_language(genius_id, token, proxy)

    if response.status_code != 200:
        return None

    songs = response.json()["response"]["songs"]
    if not songs:
        return None

    languages = []
    for song in songs:
        r = requests.get(
            f"https://api.genius.com/songs/{song['id']}",
            headers={"Authorization": f"Bearer {token}"},
            proxies=proxies_dict,
        )
        if r.status_code == 429:
            time.sleep(60)
            r = requests.get(
                f"https://api.genius.com/songs/{song['id']}",
                headers={"Authorization": f"Bearer {token}"},
                proxies=proxies_dict,
            )
        if r.status_code == 200:
            lang = r.json()["response"]["song"]["language"]
            if lang:
                languages.append(lang)
        time.sleep(0.2)

    if not languages:
        return "Unknown"

    fr_count = languages.count("fr")
    return "fr" if fr_count >= 2 else languages[0]


async def get_song_tags(context, path):
    url = f"https://genius.com{path}"
    page = await context.new_page()
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=20000)
        await page.wait_for_timeout(3000)
        tags = await page.evaluate(
            """
            () => Array.from(document.querySelectorAll("a[href*='/tags/']"))
                       .map(a => a.innerText.trim())
                       .filter(t => t.length > 0)
        """
        )
        return tags if tags else []
    except Exception as e:
        print(f"Erreur {path}: {e}")
        return "error"
    finally:
        await page.close()


def get_song_details(song_id, token, proxy):
    proxies = {"http": proxy, "https": proxy} if proxy else None

    response = requests.get(
        f"https://api.genius.com/songs/{song_id}",
        headers={"Authorization": f"Bearer {token}"},
        proxies=proxies,
    )

    if response.status_code == 429:
        print(f"Rate limited, waiting 60s...")
        time.sleep(60)
        return get_song_details(song_id, token, proxy)

    if response.status_code != 200:
        print(f"Error {response.status_code} for song {song_id}")
        return None

    song = response.json()["response"]["song"]

    primary_artists = song["primary_artists"]
    featured_artists = song["featured_artists"]
    producer_artists = song["producer_artists"]
    release = song.get("release_date_components")
    release_date_str = song.get("release_date")

    if release:
        release_year = release.get("year")
        release_month = release.get("month")
        release_day = release.get("day")
    elif release_date_str:
        parts = release_date_str.split("-")
        release_year = int(parts[0]) if len(parts) > 0 else None
        release_month = int(parts[1]) if len(parts) > 1 else None
        release_day = int(parts[2]) if len(parts) > 2 else None
    else:
        release_year = release_month = release_day = None

    stats = song.get("stats")
    pageviews = stats.get("pageviews") if stats else None
    image_url = song.get("song_art_image_thumbnail_url")
    path = song["path"]
    time.sleep(0.1)

    song_datas = {
        "genius_id": song["id"],
        "title": song["title"],
        "language": song["language"],
        "path": path,
        "primary_artists": [
            {"id": a["id"], "name": a["name"]} for a in primary_artists
        ],
        "featured_artists": [
            {"id": a["id"], "name": a["name"]} for a in featured_artists
        ],
        "all_artists": [
            {"id": a["id"], "name": a["name"], "image_url": a.get("image_url")}
            for a in primary_artists + featured_artists
        ],
        "producers": [
            {"id": a["id"], "name": a["name"], "image_url": a.get("image_url")}
            for a in producer_artists
        ],
        "release_year": release_year,
        "release_month": release_month,
        "release_day": release_day,
        "image_url": image_url if image_url else None,
        "pageviews": pageviews,
    }

    return song_datas


def scrap_artist(artist_id, depth, token, proxy):
    page = 1
    songs_count = 0
    feat_appearances_count = 0
    primary_artist_feats_count = 0
    unique_artists = {}
    all_song_ids = []
    first_song = False
    artist_name = None

    try:
        lang = detect_artist_language(artist_id, token, proxy)
        if lang != "fr" and lang != "Unknown":
            return None, {"id": artist_id, "status": "filtered"}, None
    except Exception as e:
        print(f"Pre-check language error for artist {artist_id}: {e}")
        return None, {"id": artist_id, "status": "error"}, None

    while True:
        response = requests.get(
            f"https://api.genius.com/artists/{artist_id}/songs",
            headers={"Authorization": f"Bearer {token}"},
            proxies={"http": proxy, "https": proxy},
            params={"per_page": 50, "page": page, "sort": "title"},
        )

        if response.status_code == 429:
            print(f"Rate limited, waiting 60s...")
            time.sleep(60)
            continue

        if response.status_code != 200:
            print(f"Error {response.status_code}, skipping artist")
            break

        songs = response.json()["response"]["songs"]

        if not songs:
            break

        for song in songs:
            featured = song["featured_artists"]
            all_artists = featured + [song["primary_artist"]]
            artist_ids = [a["id"] for a in all_artists]

            if not first_song:
                if song["primary_artist"]["id"] == artist_id:
                    artist_name = song["primary_artist"]["name"]
                    first_song = True
                if not first_song:
                    for a in featured:
                        if a["id"] == artist_id:
                            artist_name = a["name"]
                            first_song = True
                            break

            if artist_id not in artist_ids:
                continue

            songs_count += 1
            all_song_ids.append(song["id"])

            if featured:
                if song["primary_artist"]["id"] == artist_id:
                    primary_artist_feats_count += 1
                for a in featured:
                    if a["id"] == artist_id:
                        feat_appearances_count += 1

        page += 1
        time.sleep(0.1)

    if not all_song_ids:
        return None, {"id": artist_id, "status": "error"}, None

    data_artist = {
        "id": artist_id,
        "name": artist_name,
        "language": lang,
        "songs_count": songs_count,
        "total_collabs": feat_appearances_count + primary_artist_feats_count,
        "primary_artist_feats_count": primary_artist_feats_count,
        "feat_appearances_count": feat_appearances_count,
        "status": "Pass",
    }

    if primary_artist_feats_count == 0 and songs_count < 10:
        return None, {"id": artist_id, "status": "filtered"}, None

    songs_datas = []

    for song_id in all_song_ids:
        song_data = get_song_details(song_id, token, proxy)
        if song_data:
            songs_datas.append(song_data)
            for artist in song_data["all_artists"]:

                unique_artists[artist["id"]] = {
                    "id": artist["id"],
                    "name": artist["name"],
                    "depth": depth + 1,
                    "image_url": artist.get("image_url"),
                }

    if songs_count <= 5:
        return None, data_artist, None

    if depth >= 5:
        unique_artists = None

    return songs_datas, data_artist, unique_artists
