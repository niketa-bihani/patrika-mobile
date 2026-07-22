"""
Article GraphQL documents.

The Patrika app fetches a single story through `mobileStoryById_v1(id: Int)`,
which returns a `mobileAppStory_v1`. That is the resolver the mobile app itself
uses, so it is the right target for the contract-vs-app checks. Verified against
https://patrika-be-develop.go-vip.net/graphql on 2026-07-22.

Behaviour worth knowing, all covered by the tests:
* a valid id returns every selected field populated,
* a non-existent id returns the object with `id`/`title`/`date` all null (the
  return type is non-null but its fields are nullable — no error is raised), and
* a non-integer id is rejected with a BAD_USER_INPUT GraphQL error.
"""

# Fields selected for a single story. Every field asserted in
# `schemas/article.py` must be requested here. `date` is the published DateTime;
# `title` is the headline the app renders.
ARTICLE_FIELDS = """
    id
    title
    slug
    date
    url
    excerpt
    reading_time
    post_type
    status
"""

# The id argument is `Int` (nullable), not `ID!` — the variable type matches.
SINGLE_ARTICLE = f"""
query SingleArticle($id: Int) {{
    mobileStoryById_v1(id: $id) {{
        {ARTICLE_FIELDS}
    }}
}}
"""

# The key the story sits under in `data`.
ARTICLE_DATA_KEY = "mobileStoryById_v1"

# A large id no story uses — returns an all-null story (the "not found" shape).
NONEXISTENT_ARTICLE_ID = 999999999

# A non-integer id — rejected by input validation with a GraphQL error.
INVALID_ARTICLE_ID = "not-a-number"
