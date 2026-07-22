"""
Expected response shapes, consumed by `utils.validation.validate_schema`.

Aligned with `mobileStoryById_v1` and the fields selected in
`queries/articles.py`, verified live on 2026-07-22. `id` is an `ID` scalar, which
GraphQL serialises as a string. The app's contract is `title` (the headline) and
`date` (published time); those, plus `id`/`slug`, are required. The rest may be
absent on some post types (video, live blog), so they are Optional.
"""

from utils.validation import Optional

# One story, as returned under GraphQL `data.mobileStoryById_v1`.
ARTICLE = {
    "id": str,
    "title": str,
    "slug": str,
    "date": str,
    "url": Optional(str),
    "excerpt": Optional(str),
    "reading_time": Optional(str),
    "post_type": Optional(str),
    "status": Optional(str),
}

# The login endpoint's JSON — only the fields the auth manager needs are checked.
# Placeholder until the auth API is provided; the auth tests skip until then.
LOGIN_RESPONSE = {
    "accessToken": str,
    "refreshToken": str,
}
