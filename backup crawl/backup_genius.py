# theses files are backup of the first version of the crawling phase. But I wanted to test another way, without risking
# to lose all the progress so I save some files just in case.

import requests
import time
import re
import json


def detect_artist_language(genius_id, token, proxy=None):
    proxies_dict = {"http": proxy, "https": proxy} if proxy else None

    response = requests.get(
        f"https://api.genius.com/artists/{genius_id}/songs",
        headers={"Authorization": f"Bearer {token}"},
        proxies=proxies_dict,
        params={"per_page": 5, "page": 1, "sort": "popularity"},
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
    return "fr" if fr_count >= len(languages) / 2 else languages[0]


def get_song_tags(path, proxy=None):
    proxies = {"http": proxy, "https": proxy} if proxy else None

    url = f"https://genius.com{path}"
    response = requests.get(
        url,
        headers={"User-Agent": "Mozilla/5.0"},
        proxies=proxies,
        timeout=10,
    )

    if response.status_code != 200:
        return []

    match = re.search(
        r"window\.__PRELOADED_STATE__\s*=\s*JSON\.parse\('(.+?)'\);",
        response.text,
    )
    if not match:
        return []

    raw = match.group(1)
    raw = raw.replace("\\'", "'")

    try:
        state = json.loads(raw)
    except json.JSONDecodeError:
        return []

    tags_data = state.get("entities", {}).get("tags", {})
    return [tag["name"] for tag in tags_data.values()]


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
    stats = song.get("stats")
    pageviews = stats.get("pageviews") if stats else None
    image_url = song.get("song_art_image_thumbnail_url")
    path = song["path"]

    tags = get_song_tags(path, proxy)
    time.sleep(0.1)

    song_datas = {
        "genius_id": song["id"],
        "title": song["title"],
        "language": song["language"],
        "path": path,
        "tags": tags,
        "primary_artists": [
            {"id": a["id"], "name": a["name"]} for a in primary_artists
        ],
        "featured_artists": [
            {"id": a["id"], "name": a["name"]} for a in featured_artists
        ],
        "all_artists": [
            {"id": a["id"], "name": a["name"], "image_url": a["image_url"]}
            for a in primary_artists + featured_artists
        ],
        "producers": [
            {"id": a["id"], "name": a["name"], "image_url": a["image_url"]}
            for a in producer_artists
        ],
        "release_year": release["year"] if release else None,
        "release_month": release["month"] if release else None,
        "release_day": release["day"] if release else None,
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
        t1 = time.time()
        lang = detect_artist_language(artist_id, token, proxy)
        print(f"detect_language: {time.time()-t1:.1f}s")
        if lang != "fr":
            return None, {"id": artist_id, "status": "filtered"}, None
    except Exception as e:
        print(f"Pre-check language error for artist {artist_id}: {e}")
        return None, "error", None

    t2 = time.time()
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
    print(f"scraping pages: {time.time()-t2:.1f}s")

    if not all_song_ids:
        return None, "error", None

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

    t3 = time.time()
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
    print(f"song details: {time.time()-t3:.1f}s")

    if songs_count <= 5:
        return None, data_artist, None

    if depth >= 5:
        unique_artists = None

    return songs_datas, data_artist, unique_artists
