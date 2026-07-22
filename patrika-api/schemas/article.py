"""
Expected response shapes, consumed by `utils.validation.validate_schema`.

⚠️  PLACEHOLDER shapes — align these with the real API contract. Each field
asserted here must also be selected by the matching query in `queries/`. The
`Optional(...)` wrapper marks a field that may be null or absent.
"""

from utils.validation import Optional

# One article, as returned under GraphQL `data.article`. This is also the
# contract the app depends on: the mobile home feed renders a headline (title)
# and a published time, so those are required, not optional.
ARTICLE = {
    "id": str,
    "title": str,
    "slug": Optional(str),
    "publishedAt": str,
    "author": Optional({"name": str}),
}

# The login endpoint's JSON. Only the fields the auth manager needs are asserted;
# real responses usually carry more (user profile, expiry), which is fine —
# extra keys are allowed.
LOGIN_RESPONSE = {
    "accessToken": str,
    "refreshToken": str,
}
