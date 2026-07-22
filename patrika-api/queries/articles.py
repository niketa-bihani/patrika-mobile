"""
Article GraphQL documents.

⚠️  PLACEHOLDER — the operation name, the argument (`id` vs `slug`), and the
selected fields below are a best guess at a typical shape. Replace them with the
real query from the API's GraphQL schema (or an exported .graphql document /
introspection) before the article tests can run live. The tests read
`SINGLE_ARTICLE` and `ARTICLE_FIELDS` from here, so updating this one file wires
them up — nothing in the test bodies hardcodes field names.
"""

# The fields the single-article query selects. Keep this list and the schema in
# `schemas/article.py` in step: every field asserted there must be requested here.
ARTICLE_FIELDS = """
    id
    title
    slug
    publishedAt
    author {
        name
    }
"""

# Fetch one article by id. Adjust the argument name/type to match the schema
# (commonly `id: ID!` or `slug: String!`).
SINGLE_ARTICLE = f"""
query SingleArticle($id: ID!) {{
    article(id: $id) {{
        {ARTICLE_FIELDS}
    }}
}}
"""

# A deliberately malformed variables set for negative testing: a non-existent id.
NONEXISTENT_ARTICLE_ID = "0"
