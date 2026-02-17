# watchlog-graph

Syncs watch history from the [whatisonthe.tv](https://github.com/swmcc/whatisonthe.tv) PostgreSQL database into a Neo4j graph database for exploration and learning.

## Prerequisites

- [uv](https://github.com/astral-sh/uv) - Python package manager
- [Docker](https://www.docker.com/) - for running Neo4j
- PostgreSQL `watchlog` database (from whatisonthe.tv)

## Setup

### 1. Install dependencies

```bash
uv sync
```

### 2. Start Neo4j

```bash
docker run -d --name neo4j \
  -p 7474:7474 -p 7687:7687 \
  -e NEO4J_AUTH=neo4j/watchlog123 \
  -v neo4j_data:/data \
  neo4j:latest
```

### 3. Configure environment

```bash
cp .env.example .env
# Edit .env if your PostgreSQL settings differ
```

### 4. Run the sync

```bash
uv run python sync.py
```

## Credentials

### Neo4j

| Setting | Value |
|---------|-------|
| Browser | http://localhost:7474 |
| Bolt URI | bolt://localhost:7687 |
| Username | `neo4j` |
| Password | `watchlog123` |

### PostgreSQL (default)

| Setting | Value |
|---------|-------|
| Host | localhost |
| Port | 5432 |
| User | swm |
| Database | watchlog |

## Examples

- **[Building a Recommendation Engine](examples/recommendations.md)** - Step-by-step guide to finding what to watch next using graph traversals

## Graph Model

```
(:User)-[:WATCHED]->(:Content:Movie|Series)
(:User)-[:WATCHED_EPISODE]->(:Episode)
(:Content)-[:HAS_SEASON]->(:Season)-[:CONTAINS]->(:Episode)
(:Content)-[:HAS_EPISODE]->(:Episode)
(:Content)-[:HAS_GENRE]->(:Genre)
(:Person)-[:ACTED_IN|DIRECTED|WROTE|PRODUCED|CREATED]->(:Content)
```

## Example Queries

Open http://localhost:7474 and try these:

```cypher
// What have I watched most?
MATCH (u:User)-[w:WATCHED]->(c:Content)
RETURN c.name, count(w) as times
ORDER BY times DESC LIMIT 10

// Actors I've seen across multiple shows
MATCH (u:User)-[:WATCHED]->(c:Content)<-[:ACTED_IN]-(p:Person)
RETURN p.name, count(DISTINCT c) as shows
ORDER BY shows DESC LIMIT 10

// Visual: A show and all its actors
MATCH (c:Content {name: 'For All Mankind'})<-[:ACTED_IN]-(p:Person)
RETURN c, p

// Find actors who appear in multiple shows I've watched
MATCH (u:User)-[:WATCHED]->(c1:Content)<-[:ACTED_IN]-(p:Person)-[:ACTED_IN]->(c2:Content)<-[:WATCHED]-(u)
WHERE c1 <> c2
RETURN p.name, collect(DISTINCT c1.name) as shows
ORDER BY size(shows) DESC LIMIT 10

// Recommend shows based on shared actors
MATCH (u:User)-[:WATCHED]->(c:Content)<-[:ACTED_IN]-(p:Person)-[:ACTED_IN]->(other:Content)
WHERE NOT (u)-[:WATCHED]->(other)
WITH other, count(DISTINCT p) as shared_actors
ORDER BY shared_actors DESC
RETURN other.name, shared_actors LIMIT 10

// Genre breakdown of what I watch
MATCH (u:User)-[:WATCHED]->(c:Content)-[:HAS_GENRE]->(g:Genre)
RETURN g.name, count(DISTINCT c) as shows
ORDER BY shows DESC
```

## Docker Commands

```bash
# Stop Neo4j
docker stop neo4j

# Start Neo4j
docker start neo4j

# View logs
docker logs neo4j

# Remove container (keeps data in volume)
docker rm neo4j

# Remove data volume (destructive)
docker volume rm neo4j_data
```
