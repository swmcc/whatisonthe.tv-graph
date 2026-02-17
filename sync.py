"""Sync watchlog PostgreSQL data to Neo4j graph database."""

import os

import psycopg2
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()


def get_pg_connection():
    """Connect to PostgreSQL."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        user=os.getenv("POSTGRES_USER", "swm"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        dbname=os.getenv("POSTGRES_DB", "watchlog"),
    )


def get_neo4j_driver():
    """Connect to Neo4j."""
    return GraphDatabase.driver(
        os.getenv("NEO4J_URI", "bolt://localhost:7687"),
        auth=(
            os.getenv("NEO4J_USER", "neo4j"),
            os.getenv("NEO4J_PASSWORD", "watchlog123"),
        ),
    )


def clear_graph(neo4j_driver):
    """Clear all nodes and relationships."""
    with neo4j_driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
        print("Cleared existing graph data")


def sync_users(pg_conn, neo4j_driver):
    """Sync users as nodes."""
    with pg_conn.cursor() as cur:
        cur.execute("SELECT id, username, email FROM users")
        users = cur.fetchall()

    with neo4j_driver.session() as session:
        for user_id, username, email in users:
            session.run(
                """
                MERGE (u:User {id: $id})
                SET u.username = $username, u.email = $email
                """,
                id=user_id,
                username=username,
                email=email,
            )
    print(f"Synced {len(users)} users")


def sync_genres(pg_conn, neo4j_driver):
    """Sync genres as nodes."""
    with pg_conn.cursor() as cur:
        cur.execute("SELECT id, tvdb_id, name, slug FROM genre")
        genres = cur.fetchall()

    with neo4j_driver.session() as session:
        for genre_id, tvdb_id, name, slug in genres:
            session.run(
                """
                MERGE (g:Genre {id: $id})
                SET g.tvdb_id = $tvdb_id, g.name = $name, g.slug = $slug
                """,
                id=genre_id,
                tvdb_id=tvdb_id,
                name=name,
                slug=slug,
            )
    print(f"Synced {len(genres)} genres")


def sync_persons(pg_conn, neo4j_driver):
    """Sync persons as nodes."""
    with pg_conn.cursor() as cur:
        cur.execute(
            "SELECT id, tvdb_id, full_name, slug, birth_date, image_url FROM person"
        )
        persons = cur.fetchall()

    with neo4j_driver.session() as session:
        for person_id, tvdb_id, full_name, slug, birth_date, image_url in persons:
            session.run(
                """
                MERGE (p:Person {id: $id})
                SET p.tvdb_id = $tvdb_id,
                    p.name = $name,
                    p.slug = $slug,
                    p.birth_date = $birth_date,
                    p.image_url = $image_url
                """,
                id=person_id,
                tvdb_id=tvdb_id,
                name=full_name,
                slug=slug,
                birth_date=str(birth_date) if birth_date else None,
                image_url=image_url,
            )
    print(f"Synced {len(persons)} persons")


def sync_content(pg_conn, neo4j_driver):
    """Sync content (movies/series) as nodes."""
    with pg_conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, tvdb_id, name, content_type, year, slug, image_url
            FROM content
            """
        )
        content_list = cur.fetchall()

    with neo4j_driver.session() as session:
        for content_id, tvdb_id, name, content_type, year, slug, image_url in content_list:
            # Use content_type as additional label (Movie or Series)
            label = "Movie" if content_type == "movie" else "Series"
            session.run(
                f"""
                MERGE (c:Content:{label} {{id: $id}})
                SET c.tvdb_id = $tvdb_id,
                    c.name = $name,
                    c.content_type = $content_type,
                    c.year = $year,
                    c.slug = $slug,
                    c.image_url = $image_url
                """,
                id=content_id,
                tvdb_id=tvdb_id,
                name=name,
                content_type=content_type,
                year=year,
                slug=slug,
                image_url=image_url,
            )
    print(f"Synced {len(content_list)} content items")


def sync_content_genres(pg_conn, neo4j_driver):
    """Create HAS_GENRE relationships."""
    with pg_conn.cursor() as cur:
        cur.execute("SELECT content_id, genre_id FROM content_genre")
        relations = cur.fetchall()

    with neo4j_driver.session() as session:
        for content_id, genre_id in relations:
            session.run(
                """
                MATCH (c:Content {id: $content_id})
                MATCH (g:Genre {id: $genre_id})
                MERGE (c)-[:HAS_GENRE]->(g)
                """,
                content_id=content_id,
                genre_id=genre_id,
            )
    print(f"Synced {len(relations)} content-genre relationships")


def sync_seasons(pg_conn, neo4j_driver):
    """Sync seasons as nodes with relationships to content."""
    with pg_conn.cursor() as cur:
        cur.execute(
            "SELECT id, content_id, tvdb_id, season_number, name, image_url FROM season"
        )
        seasons = cur.fetchall()

    with neo4j_driver.session() as session:
        for season_id, content_id, tvdb_id, season_number, name, image_url in seasons:
            session.run(
                """
                MERGE (s:Season {id: $id})
                SET s.tvdb_id = $tvdb_id,
                    s.season_number = $season_number,
                    s.name = $name,
                    s.image_url = $image_url
                WITH s
                MATCH (c:Content {id: $content_id})
                MERGE (c)-[:HAS_SEASON]->(s)
                """,
                id=season_id,
                content_id=content_id,
                tvdb_id=tvdb_id,
                season_number=season_number,
                name=name,
                image_url=image_url,
            )
    print(f"Synced {len(seasons)} seasons")


def sync_episodes(pg_conn, neo4j_driver):
    """Sync episodes as nodes with relationships."""
    with pg_conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, content_id, season_id, tvdb_id, name,
                   season_number, episode_number, aired, image_url
            FROM episode
            """
        )
        episodes = cur.fetchall()

    with neo4j_driver.session() as session:
        for (
            ep_id, content_id, season_id, tvdb_id, name,
            season_number, episode_number, aired, image_url
        ) in episodes:
            session.run(
                """
                MERGE (e:Episode {id: $id})
                SET e.tvdb_id = $tvdb_id,
                    e.name = $name,
                    e.season_number = $season_number,
                    e.episode_number = $episode_number,
                    e.aired = $aired,
                    e.image_url = $image_url
                WITH e
                MATCH (c:Content {id: $content_id})
                MERGE (c)-[:HAS_EPISODE]->(e)
                WITH e
                MATCH (s:Season {id: $season_id})
                MERGE (s)-[:CONTAINS]->(e)
                """,
                id=ep_id,
                content_id=content_id,
                season_id=season_id,
                tvdb_id=tvdb_id,
                name=name,
                season_number=season_number,
                episode_number=episode_number,
                aired=str(aired) if aired else None,
                image_url=image_url,
            )
    print(f"Synced {len(episodes)} episodes")


def sync_credits(pg_conn, neo4j_driver):
    """Sync credits as relationships between persons and content."""
    with pg_conn.cursor() as cur:
        cur.execute(
            """
            SELECT person_id, content_id, role_type, character_name, sort_order
            FROM credit
            """
        )
        credits = cur.fetchall()

    with neo4j_driver.session() as session:
        for person_id, content_id, role_type, character_name, sort_order in credits:
            # Map role_type to relationship type
            rel_type = {
                "actor": "ACTED_IN",
                "director": "DIRECTED",
                "writer": "WROTE",
                "producer": "PRODUCED",
                "creator": "CREATED",
            }.get(role_type, "WORKED_ON")

            session.run(
                f"""
                MATCH (p:Person {{id: $person_id}})
                MATCH (c:Content {{id: $content_id}})
                MERGE (p)-[r:{rel_type}]->(c)
                SET r.character = $character_name, r.sort_order = $sort_order
                """,
                person_id=person_id,
                content_id=content_id,
                character_name=character_name,
                sort_order=sort_order,
            )
    print(f"Synced {len(credits)} credits")


def sync_checkins(pg_conn, neo4j_driver):
    """Sync checkins as WATCHED relationships."""
    with pg_conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, user_id, content_id, episode_id, watched_at,
                   location, watched_with, notes
            FROM checkins
            """
        )
        checkins = cur.fetchall()

    with neo4j_driver.session() as session:
        for (
            checkin_id, user_id, content_id, episode_id, watched_at,
            location, watched_with, notes
        ) in checkins:
            # Create relationship to content
            session.run(
                """
                MATCH (u:User {id: $user_id})
                MATCH (c:Content {id: $content_id})
                CREATE (u)-[w:WATCHED {
                    checkin_id: $checkin_id,
                    watched_at: $watched_at,
                    location: $location,
                    watched_with: $watched_with,
                    notes: $notes
                }]->(c)
                """,
                checkin_id=checkin_id,
                user_id=user_id,
                content_id=content_id,
                watched_at=str(watched_at) if watched_at else None,
                location=location,
                watched_with=watched_with,
                notes=notes,
            )

            # If episode, also create relationship to episode
            if episode_id:
                session.run(
                    """
                    MATCH (u:User {id: $user_id})
                    MATCH (e:Episode {id: $episode_id})
                    CREATE (u)-[w:WATCHED_EPISODE {
                        checkin_id: $checkin_id,
                        watched_at: $watched_at,
                        location: $location,
                        watched_with: $watched_with,
                        notes: $notes
                    }]->(e)
                    """,
                    checkin_id=checkin_id,
                    user_id=user_id,
                    episode_id=episode_id,
                    watched_at=str(watched_at) if watched_at else None,
                    location=location,
                    watched_with=watched_with,
                    notes=notes,
                )
    print(f"Synced {len(checkins)} checkins")


def main():
    """Run the sync."""
    print("Connecting to databases...")
    pg_conn = get_pg_connection()
    neo4j_driver = get_neo4j_driver()

    try:
        print("\nStarting sync...\n")
        clear_graph(neo4j_driver)

        # Sync nodes first
        sync_users(pg_conn, neo4j_driver)
        sync_genres(pg_conn, neo4j_driver)
        sync_persons(pg_conn, neo4j_driver)
        sync_content(pg_conn, neo4j_driver)
        sync_seasons(pg_conn, neo4j_driver)
        sync_episodes(pg_conn, neo4j_driver)

        # Then relationships
        sync_content_genres(pg_conn, neo4j_driver)
        sync_credits(pg_conn, neo4j_driver)
        sync_checkins(pg_conn, neo4j_driver)

        print("\nSync complete!")
    finally:
        pg_conn.close()
        neo4j_driver.close()


if __name__ == "__main__":
    main()
