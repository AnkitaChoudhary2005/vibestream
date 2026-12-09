
import os
import hashlib
import secrets
import hmac

from pathlib import Path
from urllib.parse import parse_qs, quote
from html import escape

import psycopg
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from starlette.middleware.sessions import SessionMiddleware

from app.database import get_connection


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

app = FastAPI(
    title="VibeStream API",
    description="A music streaming and personal music library",
    version="1.0.0"
)

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv(
        "AUTH_SECRET_KEY",
        "development-only-change-this-key"
    ),
    same_site="lax",
    https_only=False
)

FRONTEND_DIR = Path("/app/frontend")

# Set PROFILE_IMAGE_URL to your own public image URL
# in the environment when you are ready.
PROFILE_IMAGE_URL = os.getenv(
    "PROFILE_IMAGE_URL",
    "/profile-avatar.svg"
)


# ==========================================
# GENERAL HELPERS
# ==========================================

def read_html(filename):
    file_path = FRONTEND_DIR / filename

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"{filename} not found"
        )

    return file_path.read_text(encoding="utf-8")


def parse_form(body):
    return parse_qs(
        body.decode("utf-8"),
        keep_blank_values=True
    )


def form_value(form, name):
    return form.get(name, [""])[0].strip()


def format_duration(seconds):
    minutes = int(seconds) // 60
    remaining_seconds = int(seconds) % 60
    return f"{minutes}:{remaining_seconds:02d}"


def get_song_rows():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                songs.id,
                songs.title,
                songs.duration,
                songs.audio_url,
                artists.name AS artist
            FROM songs
            LEFT JOIN artists
                ON songs.artist_id = artists.id
            ORDER BY songs.id DESC
        """).fetchall()


def make_song_rows(songs):
    if not songs:
        return """
        <div class="song-row">
            <span>-</span>
            <span>No songs found</span>
            <span>-</span>
            <span>-</span>
        </div>
        """

    html = ""

    for index, song in enumerate(songs, start=1):
        title = escape(str(song["title"]))
        artist = escape(str(song.get("artist") or "Unknown Artist"))
        duration = format_duration(song["duration"])

        html += f"""
        <div class="song-row">
           <span>{index}</span>

            <span>{title}</span>
            <span>{artist}</span>
            <span>{duration}</span>
        </div>
        """

    return html


# ==========================================
# PASSWORD SECURITY
# ==========================================

def hash_password(password):
    salt = secrets.token_bytes(16)

    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=16384,
        r=8,
        p=1
    )

    return f"scrypt${salt.hex()}${password_hash.hex()}"


def verify_password(password, stored_hash):
    try:
        algorithm, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != "scrypt":
            return False

        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)

        actual_hash = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=16384,
            r=8,
            p=1
        )

        return hmac.compare_digest(
            actual_hash,
            expected_hash
        )

    except (ValueError, TypeError):
        return False


# ==========================================
# AUTHENTICATION POPUP
# ==========================================

def get_auth_popup():
    return """
    <div class="auth-overlay" id="authPopup">
        <div class="auth-modal">

            <button
                class="auth-close"
                type="button"
                onclick="closeAuthPopup()"
            >&times;</button>

            <h2>Join VibeStream</h2>

            <p>
                Discover music, create playlists and
                build your personal music library.
            </p>

            <a href="/signup" class="auth-signup">
                Create Account
            </a>

            <a href="/signin" class="auth-signin">
                Sign In
            </a>

            <a
                href="#"
                class="auth-later"
                onclick="closeAuthPopup(); return false;"
            >
                Maybe later
            </a>

        </div>
    </div>

    <script>
        const popup = document.getElementById("authPopup");

        function closeAuthPopup() {
            if (popup) {
                popup.style.display = "none";
            }

            sessionStorage.setItem(
                "vibestream_auth_skipped",
                "true"
            );
        }

        if (
            popup &&
            !sessionStorage.getItem("vibestream_auth_skipped")
        ) {
            setTimeout(() => {
                popup.style.display = "flex";
            }, 5000);
        }
    </script>
    """


# ==========================================
# HOME PAGE
# ==========================================

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    html = read_html("index.html")
    songs = get_song_rows()

    username = request.session.get("username")

    if username:
        user_profile = f"""
            <span>♪</span>
            <a href="/account" class="auth-link">
                {escape(username)}
            </a>
            <a href="/logout" class="auth-link">Logout</a>
        """
    else:
        user_profile = """
            <span>♪</span>
            <a href="/account" class="auth-link">Guest User</a>
        """

    html = html.replace(
        "{{SONGS}}",
        make_song_rows(songs)
    )

    html = html.replace(
        "{{USER_PROFILE}}",
        user_profile
    )

    html = html.replace(
        "{{AUTH_POPUP}}",
        "" if username else get_auth_popup()
    )

    return HTMLResponse(content=html)


# ==========================================
# FRONTEND CSS AND IMAGE ROUTES
# ==========================================

@app.get("/style.css")
def style_css():
    return FileResponse(FRONTEND_DIR / "style.css")


@app.get("/search.css")
def search_css():
    return FileResponse(FRONTEND_DIR / "search.css")


@app.get("/library.css")
def library_css():
    return FileResponse(FRONTEND_DIR / "library.css")


@app.get("/auth.css")
def auth_css():
    return FileResponse(FRONTEND_DIR / "auth.css")


@app.get("/profile-avatar.svg")
def profile_avatar():
    return FileResponse(
        FRONTEND_DIR / "profile-avatar.svg",
        media_type="image/svg+xml"
    )


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/api/health")
def health_check():
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1")

        return {
            "status": "healthy",
            "application": "VibeStream",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )


# ==========================================
# SONG API
# ==========================================

@app.get("/api/songs")
def get_songs():
    songs = get_song_rows()

    return [
        {
            "id": song["id"],
            "title": song["title"],
            "artist": song["artist"],
            "duration": song["duration"],
            "audio_url": song["audio_url"]
        }
        for song in songs
    ]


# ==========================================
# ADD SONG
# ==========================================

@app.post("/songs/add")
async def add_song(request: Request):
    body = await request.body()
    form = parse_form(body)

    title = form_value(form, "title")
    artist = form_value(form, "artist")
    audio_url = form_value(form, "audio_url")

    try:
        duration = int(form_value(form, "duration"))
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Duration must be a valid number"
        )

    if not title or not artist or duration <= 0:
        raise HTTPException(
            status_code=400,
            detail="Please enter valid song details"
        )

    with get_connection() as conn:
        artist_row = conn.execute("""
            INSERT INTO artists (name)
            VALUES (%s)
            ON CONFLICT (name)
            DO UPDATE SET name = EXCLUDED.name
            RETURNING id
        """, (artist,)).fetchone()

        conn.execute("""
            INSERT INTO songs (
                title,
                artist_id,
                duration,
                audio_url
            )
            VALUES (%s, %s, %s, %s)
        """, (
            title,
            artist_row["id"],
            duration,
            audio_url or None
        ))

    return RedirectResponse(
        url="/",
        status_code=303
    )


# ==========================================
# SEARCH PAGE
# ==========================================

@app.get("/search", response_class=HTMLResponse)
def search_page(request: Request, q: str = ""):
    html = read_html("search.html")

    query = q.strip()
    user_id = request.session.get("user_id")

    results_html = ""
    recent_html = ""
    message_html = ""

    with get_connection() as conn:

        if query:
            conn.execute("""
                INSERT INTO search_history (
                    user_id,
                    query
                )
                VALUES (%s, %s)
            """, (user_id, query))

            results = conn.execute("""
                SELECT
                    songs.id,
                    songs.title,
                    songs.duration,
                    artists.name AS artist
                FROM songs
                LEFT JOIN artists
                    ON songs.artist_id = artists.id
                WHERE
                    songs.title ILIKE %s
                    OR artists.name ILIKE %s
                ORDER BY songs.title
            """, (
                f"%{query}%",
                f"%{query}%"
            )).fetchall()

            if results:
                results_html = make_song_rows(results)
            else:
                message_html = """
                <p class="empty-message">
                    No songs found. Try another search.
                </p>
                """

        recent_searches = conn.execute("""
            SELECT id, query
            FROM search_history
            WHERE user_id IS NOT DISTINCT FROM %s
            ORDER BY searched_at DESC
            LIMIT 10
        """, (user_id,)).fetchall()

    for item in recent_searches:
        term = str(item["query"])
        safe_term = escape(term)
        search_url = quote(term, safe="")

        recent_html += f"""
        <div class="recent-search">
            <a href="/search?q={search_url}">
                {safe_term}
            </a>

            <form
                action="/search/recent/delete/{item['id']}"
                method="POST"
            >
                <button type="submit">×</button>
            </form>
        </div>
        """

    html = html.replace("{{QUERY}}", escape(query))
    html = html.replace("{{MESSAGE}}", message_html)
    html = html.replace("{{RESULTS}}", results_html)
    html = html.replace("{{RECENT_SEARCHES}}", recent_html)

    return HTMLResponse(content=html)


# ==========================================
# DELETE ONE RECENT SEARCH
# ==========================================

@app.post("/search/recent/delete/{search_id}")
def delete_recent_search(search_id: int, request: Request):
    user_id = request.session.get("user_id")

    with get_connection() as conn:
        conn.execute("""
            DELETE FROM search_history
            WHERE id = %s
              AND user_id IS NOT DISTINCT FROM %s
        """, (search_id, user_id))

    return RedirectResponse(
        url="/search",
        status_code=303
    )


# ==========================================
# CLEAR SEARCH HISTORY
# ==========================================

@app.post("/search/recent/clear")
def clear_recent_searches(request: Request):
    user_id = request.session.get("user_id")

    with get_connection() as conn:
        conn.execute("""
            DELETE FROM search_history
            WHERE user_id IS NOT DISTINCT FROM %s
        """, (user_id,))

    return RedirectResponse(
        url="/search",
        status_code=303
    )


# ==========================================
# YOUR LIBRARY
# ==========================================

@app.get("/library", response_class=HTMLResponse)
def library_page(request: Request):
    html = read_html("library.html")

    user_id = request.session.get("user_id")

    with get_connection() as conn:

        playlists = []

        if user_id:
            playlists = conn.execute("""
                SELECT
                    playlists.id,
                    playlists.name,
                    COUNT(playlist_songs.id) AS song_count
                FROM playlists
                LEFT JOIN playlist_songs
                    ON playlists.id = playlist_songs.playlist_id
                WHERE playlists.user_id = %s
                GROUP BY playlists.id, playlists.name
                ORDER BY playlists.id DESC
            """, (user_id,)).fetchall()

        liked_songs = []

        if user_id:
            liked_songs = conn.execute("""
                SELECT
                    songs.id,
                    songs.title,
                    songs.duration,
                    artists.name AS artist
                FROM liked_songs
                JOIN songs
                    ON liked_songs.song_id = songs.id
                LEFT JOIN artists
                    ON songs.artist_id = artists.id
                WHERE liked_songs.user_id = %s
                ORDER BY liked_songs.id DESC
            """, (user_id,)).fetchall()

        recent_songs = conn.execute("""
            SELECT
                songs.id,
                songs.title,
                songs.duration,
                artists.name AS artist
            FROM songs
            LEFT JOIN artists
                ON songs.artist_id = artists.id
            ORDER BY songs.created_at DESC
            LIMIT 10
        """).fetchall()

        artists = conn.execute("""
            SELECT id, name
            FROM artists
            ORDER BY name
            LIMIT 10
        """).fetchall()

        albums = conn.execute("""
            SELECT
                albums.id,
                albums.title,
                artists.name AS artist
            FROM albums
            LEFT JOIN artists
                ON albums.artist_id = artists.id
            ORDER BY albums.id DESC
            LIMIT 10
        """).fetchall()

        playlist_html = ""

    for playlist in playlists:
        playlist_html += f"""
        <a href="/library/playlists/{playlist['id']}"
           class="library-card playlist-link">

            <div class="cover">♫</div>

            <h3>{escape(playlist['name'])}</h3>

            <p>{playlist['song_count']} songs</p>

        </a>
        """

    liked_html = make_song_rows(liked_songs)
    recent_html = make_song_rows(recent_songs)

    artist_html = ""

    for artist in artists:
        artist_html += f"""
        <div class="library-card">
            <h3>{escape(artist['name'])}</h3>
        </div>
        """

    album_html = ""

    for album in albums:
        album_html += f"""
        <div class="library-card">
            <h3>{escape(album['title'])}</h3>
            <p>{escape(album.get('artist') or 'Unknown Artist')}</p>
        </div>
        """

    html = html.replace("{{PLAYLISTS}}", playlist_html)
    html = html.replace("{{LIKED_SONGS}}", liked_html)
    html = html.replace("{{RECENT_SONGS}}", recent_html)
    html = html.replace("{{ARTISTS}}", artist_html)
    html = html.replace("{{ALBUMS}}", album_html)

    return HTMLResponse(content=html)


# ==========================================
# CREATE PLAYLIST
# ==========================================

@app.post("/library/playlists/create")
async def create_playlist(request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(
            url="/signin",
            status_code=303
        )

    body = await request.body()
    form = parse_form(body)

    playlist_name = form_value(form, "name")

    if not playlist_name:
        raise HTTPException(
            status_code=400,
            detail="Playlist name is required"
        )

    if len(playlist_name) > 150:
        raise HTTPException(
            status_code=400,
            detail="Playlist name must be 150 characters or fewer"
        )

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO playlists (user_id, name)
            VALUES (%s, %s)
        """, (user_id, playlist_name))

    return RedirectResponse(
        url="/library",
        status_code=303
    )


# ==========================================
# SIGN UP PAGE
# ==========================================

@app.get("/signup", response_class=HTMLResponse)
def signup_page():
    html = read_html("signup.html")
    html = html.replace("{{ERROR}}", "")

    return HTMLResponse(content=html)


# ==========================================
# SIGN UP PROCESS
# ==========================================

@app.post("/signup", response_class=HTMLResponse)
async def signup(request: Request):
    body = await request.body()
    form = parse_form(body)

    username = form_value(form, "username")
    email = form_value(form, "email").lower()
    password = form_value(form, "password")

    error = ""

    if not username or not email or not password:
        error = "All fields are required."

    elif len(username) > 100:
        error = "Username must be 100 characters or fewer."

    elif len(email) > 255 or "@" not in email:
        error = "Please enter a valid email address."

    elif len(password) < 8:
        error = "Password must contain at least 8 characters."

    if error:
        html = read_html("signup.html")
        html = html.replace("{{ERROR}}", escape(error))

        return HTMLResponse(
            content=html,
            status_code=400
        )

    password_hash = hash_password(password)

    try:
        with get_connection() as conn:
            user = conn.execute("""
                INSERT INTO users (
                    username,
                    email,
                    password_hash
                )
                VALUES (%s, %s, %s)
                RETURNING id, username
            """, (
                username,
                email,
                password_hash
            )).fetchone()

        request.session.clear()
        request.session["user_id"] = user["id"]
        request.session["username"] = user["username"]

        return RedirectResponse(
            url="/",
            status_code=303
        )

    except psycopg.errors.UniqueViolation:
        html = read_html("signup.html")
        html = html.replace(
            "{{ERROR}}",
            "This email address is already registered."
        )

        return HTMLResponse(
            content=html,
            status_code=400
        )


# ==========================================
# SIGN IN PAGE
# ==========================================

@app.get("/signin", response_class=HTMLResponse)
def signin_page():
    html = read_html("signin.html")
    html = html.replace("{{ERROR}}", "")

    return HTMLResponse(content=html)

# ==========================================
# OPEN PLAYLIST
# ==========================================

@app.get("/library/playlists/{playlist_id}", response_class=HTMLResponse)
def view_playlist(playlist_id: int, request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(url="/signin", status_code=303)

    with get_connection() as conn:
        playlist = conn.execute("""
            SELECT id, name
            FROM playlists
            WHERE id = %s AND user_id = %s
        """, (playlist_id, user_id)).fetchone()

        if not playlist:
            raise HTTPException(status_code=404, detail="Playlist not found")

        songs = conn.execute("""
            SELECT
                songs.id,
                songs.title,
                songs.duration,
                artists.name AS artist
            FROM playlist_songs
            JOIN songs ON playlist_songs.song_id = songs.id
            LEFT JOIN artists ON songs.artist_id = artists.id
            WHERE playlist_songs.playlist_id = %s
            ORDER BY playlist_songs.added_at DESC
        """, (playlist_id,)).fetchall()

        all_songs = conn.execute("""
            SELECT
                songs.id,
                songs.title,
                artists.name AS artist
            FROM songs
            LEFT JOIN artists ON songs.artist_id = artists.id
            ORDER BY songs.title
        """).fetchall()

    playlist_name = escape(playlist["name"])

    song_html = ""

    if songs:
        for song in songs:
            song_html += f"""
            <div class="library-card">
                <h3>{escape(song['title'])}</h3>
                <p>{escape(song.get('artist') or 'Unknown Artist')}</p>
                <p>{format_duration(song['duration'])}</p>

                <form method="POST"
                      action="/library/playlists/{playlist_id}/songs/{song['id']}/remove">
                    <button type="submit">Remove song</button>
                </form>
            </div>
            """
    else:
        song_html = '<p class="library-empty">No songs in this playlist yet.</p>'

    song_options = ""

    for song in all_songs:
        song_options += f"""
        <option value="{song['id']}">
            {escape(song['title'])} - {escape(song.get('artist') or 'Unknown Artist')}
        </option>
        """

    if all_songs:
        add_form = f"""
        <form method="POST"
              action="/library/playlists/{playlist_id}/songs/add">
            <label for="song_id">Choose a song</label>
            <select name="song_id" id="song_id" required>
                {song_options}
            </select>
            <button type="submit">Add song</button>
        </form>
        """
    else:
        add_form = "<p>No songs are available to add yet.</p>"

    page = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>{playlist_name} | VibeStream</title>
        <link rel="stylesheet" href="/style.css">
        <link rel="stylesheet" href="/library.css">
    </head>
    <body>
        <div class="app-container">
            <main class="main-content">
                <section class="library-header">
                    <p class="eyebrow">YOUR PLAYLIST</p>
                    <h1>{playlist_name}</h1>
                    <p>{len(songs)} songs</p>
                    <a href="/library">Back to Your Library</a>
                </section>

                <section class="library-section">
                    <h2>Add songs</h2>
                    {add_form}
                </section>

                <section class="library-section">
                    <h2>Playlist songs</h2>
                    <div class="library-grid">
                        {song_html}
                    </div>
                </section>

                <section class="library-section">
                    <form method="POST"
                          action="/library/playlists/{playlist_id}/delete"
                          onsubmit="return confirm('Delete this playlist?');">
                        <button type="submit">Delete playlist</button>
                    </form>
                </section>
            </main>
        </div>
    </body>
    </html>
    """

    return HTMLResponse(content=page)


# ==========================================
# ADD SONG TO PLAYLIST
# ==========================================

@app.post("/library/playlists/{playlist_id}/songs/add")
async def add_song_to_playlist(playlist_id: int, request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(url="/signin", status_code=303)

    form = parse_form(await request.body())

    try:
        song_id = int(form_value(form, "song_id"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid song ID")

    with get_connection() as conn:
        playlist = conn.execute("""
            SELECT id FROM playlists
            WHERE id = %s AND user_id = %s
        """, (playlist_id, user_id)).fetchone()

        if not playlist:
            raise HTTPException(status_code=404, detail="Playlist not found")

        song = conn.execute("""
            SELECT id FROM songs WHERE id = %s
        """, (song_id,)).fetchone()

        if not song:
            raise HTTPException(status_code=404, detail="Song not found")

        conn.execute("""
            INSERT INTO playlist_songs (playlist_id, song_id)
            VALUES (%s, %s)
            ON CONFLICT (playlist_id, song_id) DO NOTHING
        """, (playlist_id, song_id))

    return RedirectResponse(
        url=f"/library/playlists/{playlist_id}",
        status_code=303
    )


# ==========================================
# REMOVE SONG FROM PLAYLIST
# ==========================================

@app.post("/library/playlists/{playlist_id}/songs/{song_id}/remove")
def remove_song_from_playlist(
    playlist_id: int,
    song_id: int,
    request: Request
):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(url="/signin", status_code=303)

    with get_connection() as conn:
        playlist = conn.execute("""
            SELECT id FROM playlists
            WHERE id = %s AND user_id = %s
        """, (playlist_id, user_id)).fetchone()

        if not playlist:
            raise HTTPException(status_code=404, detail="Playlist not found")

        conn.execute("""
            DELETE FROM playlist_songs
            WHERE playlist_id = %s AND song_id = %s
        """, (playlist_id, song_id))

    return RedirectResponse(
        url=f"/library/playlists/{playlist_id}",
        status_code=303
    )


# ==========================================
# DELETE PLAYLIST
# ==========================================

@app.post("/library/playlists/{playlist_id}/delete")
def delete_playlist(playlist_id: int, request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(url="/signin", status_code=303)

    with get_connection() as conn:
        result = conn.execute("""
            DELETE FROM playlists
            WHERE id = %s AND user_id = %s
            RETURNING id
        """, (playlist_id, user_id)).fetchone()

        if not result:
            raise HTTPException(status_code=404, detail="Playlist not found")

    return RedirectResponse(url="/library", status_code=303)


# ==========================================
# SIGN IN PROCESS
# ==========================================

@app.post("/signin", response_class=HTMLResponse)
async def signin(request: Request):
    body = await request.body()
    form = parse_form(body)

    email = form_value(form, "email").lower()
    password = form_value(form, "password")

    with get_connection() as conn:
        user = conn.execute("""
            SELECT id, username, email, password_hash
            FROM users
            WHERE email = %s
        """, (email,)).fetchone()

    if not user or not verify_password(
        password,
        user["password_hash"]
    ):
        html = read_html("signin.html")
        html = html.replace(
            "{{ERROR}}",
            "Incorrect email or password."
        )

        return HTMLResponse(
            content=html,
            status_code=401
        )

    request.session.clear()
    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]

    return RedirectResponse(
        url="/",
        status_code=303
    )


# ==========================================
# ACCOUNT SETTINGS PAGE
# ==========================================

def build_account_page(request: Request, error=""):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(
            url="/account",
            status_code=303
        )

    with get_connection() as conn:
        user = conn.execute("""
            SELECT username, email
            FROM users
            WHERE id = %s
        """, (user_id,)).fetchone()

    if not user:
        request.session.clear()
        return RedirectResponse(
            url="/account",
            status_code=303
        )

    csrf_token = request.session.get("delete_account_csrf")

    if not csrf_token:
        csrf_token = secrets.token_urlsafe(32)
        request.session["delete_account_csrf"] = csrf_token

    html = read_html("account.html")

    html = html.replace(
        "{{USERNAME}}",
        escape(user["username"])
    )

    html = html.replace(
        "{{EMAIL}}",
        escape(user["email"])
    )

    html = html.replace(
        "{{ERROR}}",
        escape(error)
    )

    html = html.replace(
        "{{CSRF_TOKEN}}",
        escape(csrf_token)
    )

    html = html.replace(
        "{{PROFILE_IMAGE_URL}}",
        escape(PROFILE_IMAGE_URL, quote=True)
    )

    return HTMLResponse(
        content=html,
        headers={"Cache-Control": "no-store"}
    )


# ==========================================
# GUEST ACCOUNT / YOUR PROFILE
# ==========================================

@app.get("/account", response_class=HTMLResponse)
def account_settings(request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        html = read_html("guest-account.html")

        return HTMLResponse(
            content=html,
            headers={"Cache-Control": "no-store"}
        )

    return build_account_page(request)


# ==========================================
# DELETE ACCOUNT
# ==========================================

@app.post("/account/delete", response_class=HTMLResponse)
async def delete_account(request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse(
            url="/signin",
            status_code=303
        )

    body = await request.body()
    form = parse_form(body)

    submitted_token = form_value(form, "csrf_token")
    session_token = request.session.get("delete_account_csrf")

    if (
        not submitted_token
        or not session_token
        or not hmac.compare_digest(
            submitted_token,
            session_token
        )
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid or expired security token. Please reload the account page."
        )

    password = form_value(form, "current_password")

    if not password:
        return build_account_page(
            request,
            "Please enter your current password."
        )

    with get_connection() as conn:
        user = conn.execute("""
            SELECT password_hash
            FROM users
            WHERE id = %s
        """, (user_id,)).fetchone()

        if not user:
            request.session.clear()

            return RedirectResponse(
                url="/signin",
                status_code=303
            )

        if not verify_password(
            password,
            user["password_hash"]
        ):
            return build_account_page(
                request,
                "Incorrect password. Your account has not been deleted."
            )

        conn.execute("""
            DELETE FROM users
            WHERE id = %s
        """, (user_id,))

    request.session.clear()

    return RedirectResponse(
        url="/",
        status_code=303
    )


# ==========================================
# LOGOUT
# ==========================================

@app.get("/logout")
def logout(request: Request):
    request.session.clear()

    return RedirectResponse(
        url="/",
        status_code=303
    )


# ==========================================
# API INFORMATION
# ==========================================

@app.get("/api")
def api_information():
    return {
        "application": "VibeStream",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/health",
        "songs": "/api/songs"
    }

