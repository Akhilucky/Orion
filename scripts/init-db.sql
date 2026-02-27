-- Obsidian Database Initialization
-- Ensures pgvector extension is available

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE obsidian TO obsidian;
