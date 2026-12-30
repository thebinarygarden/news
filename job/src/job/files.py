"""The shape of the files news writes. The news site reads these, so they are a
contract with `web/shared/files.ts` in this repo: change both in one commit.

    <date>/articles/<topic>.json     every article collected, cited or not
    <date>/<language>/stories.json   Stories: the day's stories, each once
    <date>/<language>/day.json       Day: an observation per topic, notes on stories

The date and language are the path and are not repeated inside. English and
Spanish files hold the same stories in the same order; only the text differs.
"""

from typing import Literal

from pydantic import BaseModel

from job.topics import Topic


class Story(BaseModel):
    headline: str
    summary: str
    # Every topic the story belongs to; it is shown in each of them.
    topics: list[Topic]
    # One of the day's most important stories, whatever its topic.
    top: bool = False
    # Ids of the articles this story is drawn from, from any topic's
    # `<date>/articles/<topic>.json`.
    article_ids: list[str]
    # A story is named `<date>/<number>`, its place in its file. A story that
    # develops over several days is a thread: `thread` is the name of its first
    # story and `previous` the story before this one, None on the first day.
    thread: str
    previous: str | None = None


class Stories(BaseModel):
    """Saved every day, even with nothing to publish, so an absent file always
    means news did not run that day."""

    status: Literal["published", "skipped"]
    # Why a skipped day has no stories; None when published.
    reason: Literal["no_articles", "no_stories", "error"] | None = None
    stories: list[Story] = []
    # What the Claude calls that made this file cost, in US dollars.
    cost: float = 0


class Note(BaseModel):
    text: str
    # The number of the story it is about, in the same day's stories.
    story: int


class Day(BaseModel):
    """Written once the day's stories are saved."""

    status: Literal["published", "skipped"]
    reason: Literal["no_observations", "error"] | None = None
    # One for each topic with stories: what its stories show.
    observations: dict[Topic, str] = {}
    notes: list[Note] = []
    # What the Claude call that made this file cost, in US dollars.
    cost: float = 0
