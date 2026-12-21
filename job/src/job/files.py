"""The shape of the files news writes. The news site reads these, so they are a
contract with `web/shared/files.ts` in this repo: change both in one commit.

    <date>/articles/<topic>.json     every article collected, cited or not
    <date>/<language>/<topic>.json   Briefing: one topic's stories
    <date>/<language>/day.json       Day: a thought per topic, notes on stories

The date, language and topic are the path and are not repeated inside. English
and Spanish files hold the same stories in the same order; only the text differs.
"""

from typing import Literal

from pydantic import BaseModel

from job.topics import Topic


class Story(BaseModel):
    headline: str
    summary: str
    # Ids of the articles this story is drawn from; see `<date>/articles/<topic>.json`.
    article_ids: list[str]
    # A story is named `<date>/<topic>/<number>`, its place in its file. A story that
    # develops over several days is a thread: `thread` is the name of its first
    # story and `previous` the story before this one, None on the first day.
    thread: str
    previous: str | None = None


class Briefing(BaseModel):
    """Saved for every topic of a day, even with nothing to publish, so an absent
    file always means news did not run that day."""

    status: Literal["published", "skipped"]
    # Why a skipped topic has no stories; None when published.
    reason: Literal["no_articles", "no_stories", "error"] | None = None
    stories: list[Story] = []


class Thought(BaseModel):
    text: str
    # The story it is about, as `<topic>/<number>` within the same day and
    # language. Days written before topic thoughts also hold thoughts on several
    # stories, or on none for the day as a whole.
    stories: list[str]


class Day(BaseModel):
    """Written once every topic of the day is saved."""

    status: Literal["published", "skipped"]
    reason: Literal["no_thoughts", "error"] | None = None
    thoughts: list[Thought] = []
    # One thought for each topic with stories: what its day adds up to.
    topic_thoughts: dict[Topic, str] = {}
