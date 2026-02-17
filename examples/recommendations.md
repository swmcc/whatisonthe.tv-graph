# Example: Building a Recommendation Engine

This example walks through using the graph to answer: **"What should I watch next?"**

## The Problem

Traditional recommendation approaches:
- **Collaborative filtering**: "Users like you also watched X" - needs lots of users
- **Content-based**: "You liked dramas, here are more dramas" - shallow

Graph-based recommendations find **hidden connections** through actors, directors, genres, and more.

## Step 1: Find Your Favourite Actors

First, identify actors you've seen across multiple shows:

```cypher
MATCH (u:User)-[:WATCHED]->(c:Content)<-[:ACTED_IN]-(p:Person)
WITH p, collect(DISTINCT c.name) as shows, count(DISTINCT c) as show_count
WHERE show_count > 1
RETURN p.name as actor, shows, show_count
ORDER BY show_count DESC
LIMIT 10
```

**Result:**
| Actor | Shows | Count |
|-------|-------|-------|
| Laurence Fishburne | The Matrix, The Matrix Reloaded, Passengers, Mission: Impossible III, Just Cause | 5 |
| Michael Shannon | Waco, Nuremberg, Death by Lightning, Premium Rush | 4 |
| Billy Bob Thornton | Landman, Love Actually, Armageddon | 3 |

## Step 2: Find Unwatched Shows with These Actors

Now find shows you **haven't** watched that feature actors you clearly like:

```cypher
MATCH (u:User)-[:WATCHED]->(watched:Content)<-[:ACTED_IN]-(p:Person)-[:ACTED_IN]->(unwatched:Content)
WHERE NOT (u)-[:WATCHED]->(unwatched)
WITH unwatched, collect(DISTINCT p.name) as familiar_actors
WHERE size(familiar_actors) >= 2
RETURN unwatched.name as recommendation,
       unwatched.year as year,
       familiar_actors[0..5] as actors_you_know,
       size(familiar_actors) as actor_overlap
ORDER BY actor_overlap DESC
LIMIT 10
```

**Result:**
| Recommendation | Year | Actors You Know | Overlap |
|----------------|------|-----------------|---------|
| Game of Thrones | 2011 | Kit Harington, Peter Dinklage, Lena Headey | 11 |
| The Sopranos | 1999 | Jamie-Lynn Sigler, Cara Buono, Annabella Sciorra | 8 |
| True Detective | 2014 | Matthew McConaughey, Fiona Shaw, Finn Bennett | 7 |
| Yellowstone | 2018 | Kevin Costner, Piper Perabo, Ian Bohen | 5 |
| Breaking Bad | 2008 | Jonathan Banks, Bryan Cranston, Aaron Paul | 3 |

## Step 3: Add Genre Weighting

Boost recommendations that match your preferred genres:

```cypher
// First, find your top genres
MATCH (u:User)-[:WATCHED]->(c:Content)-[:HAS_GENRE]->(g:Genre)
WITH g, count(DISTINCT c) as watch_count
ORDER BY watch_count DESC
LIMIT 5
WITH collect(g.name) as top_genres

// Then find recommendations with genre bonus
MATCH (u:User)-[:WATCHED]->(watched:Content)<-[:ACTED_IN]-(p:Person)-[:ACTED_IN]->(unwatched:Content)
WHERE NOT (u)-[:WATCHED]->(unwatched)
WITH unwatched, collect(DISTINCT p.name) as actors, top_genres
OPTIONAL MATCH (unwatched)-[:HAS_GENRE]->(g:Genre)
WHERE g.name IN top_genres
WITH unwatched, actors, collect(DISTINCT g.name) as matching_genres, top_genres
WHERE size(actors) >= 2
RETURN unwatched.name as recommendation,
       size(actors) as actor_score,
       matching_genres,
       size(matching_genres) as genre_score,
       size(actors) + size(matching_genres) * 2 as total_score
ORDER BY total_score DESC
LIMIT 10
```

## Step 4: The Six Degrees Query

Find unexpected connections between shows:

```cypher
// How is The Matrix connected to Stranger Things?
MATCH path = shortestPath(
    (c1:Content {name: 'The Matrix'})-[:ACTED_IN|DIRECTED*]-(c2:Content {name: 'Stranger Things'})
)
RETURN [n in nodes(path) | n.name] as connection
```

This might reveal: The Matrix → Keanu Reeves → [other show] → [actor] → Stranger Things

## Step 5: Visual Exploration

In the Neo4j browser, run this to see your recommendation network visually:

```cypher
// Show your watched content and 1-hop actor connections to unwatched
MATCH (u:User)-[:WATCHED]->(watched:Content)<-[:ACTED_IN]-(p:Person)-[:ACTED_IN]->(unwatched:Content)
WHERE NOT (u)-[:WATCHED]->(unwatched)
WITH watched, p, unwatched, rand() as r
ORDER BY r
LIMIT 50
RETURN watched, p, unwatched
```

Click on any node to expand its connections further.

## Why This Works Better in a Graph

In SQL, this recommendation query would require:
- Multiple self-joins on the credits table
- Subqueries to exclude watched content
- Aggregation with GROUP BY
- Probably a CTE or temp table

The equivalent SQL:
```sql
SELECT
    c2.name as recommendation,
    COUNT(DISTINCT cr2.person_id) as shared_actors
FROM checkins ch
JOIN content c1 ON ch.content_id = c1.id
JOIN credit cr1 ON c1.id = cr1.content_id
JOIN credit cr2 ON cr1.person_id = cr2.person_id AND cr1.content_id != cr2.content_id
JOIN content c2 ON cr2.content_id = c2.id
WHERE c2.id NOT IN (SELECT content_id FROM checkins WHERE user_id = ch.user_id)
GROUP BY c2.id, c2.name
HAVING COUNT(DISTINCT cr2.person_id) >= 2
ORDER BY shared_actors DESC
LIMIT 10;
```

The Cypher query is:
- More readable (follows the relationship pattern naturally)
- Easier to extend (add more hops, different relationship types)
- Often faster for deep traversals

## Next Steps

Try modifying these queries to:
1. Weight by how recently you watched something
2. Factor in the character/role (lead actor vs cameo)
3. Add director connections alongside actor connections
4. Penalise shows that are too similar to what you've already seen
