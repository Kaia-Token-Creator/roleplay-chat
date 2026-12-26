CREATE TABLE IF NOT EXISTS episodes (
 id TEXT PRIMARY KEY, idol TEXT NOT NULL, group_name TEXT NOT NULL,
 concept TEXT NOT NULL, title TEXT NOT NULL, tags TEXT NOT NULL,
 created_at INTEGER NOT NULL, rights_reference TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS images (
 id TEXT PRIMARY KEY, episode_id TEXT NOT NULL REFERENCES episodes(id),
 kind TEXT NOT NULL CHECK(kind = 'concept'), position INTEGER NOT NULL CHECK(position BETWEEN 1 AND 3),
 object_key TEXT NOT NULL, thumb_key TEXT NOT NULL,
 UNIQUE(episode_id,position)
);
CREATE INDEX IF NOT EXISTS episodes_recent ON episodes(created_at DESC,id);
CREATE INDEX IF NOT EXISTS images_episode ON images(episode_id,position);
