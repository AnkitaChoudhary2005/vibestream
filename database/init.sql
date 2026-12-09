
-- ==========================================
-- VIBESTREAM - FRESH DATABASE SCHEMA
-- PostgreSQL 16
-- ==========================================

CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE artists (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(150) UNIQUE NOT NULL,
    bio TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE albums (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    artist_id BIGINT REFERENCES artists(id) ON DELETE SET NULL,
    cover_image TEXT,
    release_date DATE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE songs (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    artist_id BIGINT REFERENCES artists(id) ON DELETE SET NULL,
    album_id BIGINT REFERENCES albums(id) ON DELETE SET NULL,
    duration INTEGER NOT NULL CHECK (duration > 0),
    audio_url TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE playlists (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE playlist_songs (
    id BIGSERIAL PRIMARY KEY,
    playlist_id BIGINT NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
    song_id BIGINT NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
    added_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (playlist_id, song_id)
);

CREATE TABLE liked_songs (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    song_id BIGINT NOT NULL REFERENCES songs(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, song_id)
);

CREATE TABLE search_history (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    query TEXT NOT NULL,
    searched_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- INDEXES
-- ==========================================

CREATE INDEX idx_songs_title ON songs(title);
CREATE INDEX idx_songs_artist ON songs(artist_id);
CREATE INDEX idx_playlists_user ON playlists(user_id);
CREATE INDEX idx_liked_songs_user ON liked_songs(user_id);
CREATE INDEX idx_search_history_user ON search_history(user_id);
CREATE INDEX idx_search_history_date ON search_history(searched_at DESC);

-- ==========================================
-- DEMO ARTISTS
-- ==========================================

INSERT INTO artists (name, bio) VALUES
('VibeStream Artist', 'Demo music artist'),
('Dream Sounds', 'Relaxing music artist'),
('Night Beats', 'Electronic music artist');

-- ==========================================
-- DEMO SONGS
-- ==========================================

INSERT INTO songs (title, artist_id, duration)
SELECT seed.title, artists.id, seed.duration
FROM (
    VALUES
        ('Midnight Dreams', 'VibeStream Artist', 210),
        ('Summer Vibes', 'Dream Sounds', 185),
        ('Chill Nights', 'Night Beats', 240),
        ('Lost In Music', 'VibeStream Artist', 195),
        ('Ocean Waves', 'Dream Sounds', 220)
) AS seed(title, artist_name, duration)
JOIN artists ON artists.name = seed.artist_name;

