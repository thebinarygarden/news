"""Stories that continue across days.

Deciding that today's story is the same affair as an earlier one is a judgment,
and Claude makes it by picking from the list `open_threads` returns. Everything
else is bookkeeping done here: each story records the story before it, so a
thread is followed back through the files however long it has run. The story
files are the only record; there is no index to fall out of step.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

from job.files import Stories
from job.topics import Topic

# A thread with no story for this many days is closed: a later story on the
# same subject starts a new thread.
OPEN_DAYS = 7

Read = Callable[[str], str | None]


@dataclass
class Earlier:
    """A story from a previous day."""

    name: str  # `<date>/<number>`
    thread: str
    previous: str | None
    topics: list[Topic]
    headline: str
    summary: str

    @property
    def day(self) -> str:
        return self.name.split("/")[0]


def stories_on(day: str, read: Read) -> list[Earlier]:
    """One day's stories. English is read; Spanish holds the same stories."""
    text = read(f"{day}/en/stories.json")
    if not text:
        return []
    return [
        Earlier(
            name=f"{day}/{number}",
            thread=story.thread,
            previous=story.previous,
            topics=story.topics,
            headline=story.headline,
            summary=story.summary,
        )
        for number, story in enumerate(Stories.model_validate_json(text).stories, start=1)
    ]


def open_threads(today: date, read: Read) -> list[Earlier]:
    """The latest story of each thread seen in the last week, in any topic, newest first."""
    latest: dict[str, Earlier] = {}
    for back in range(1, OPEN_DAYS + 1):
        day = (today - timedelta(days=back)).isoformat()
        for story in stories_on(day, read):
            latest.setdefault(story.thread, story)
    return list(latest.values())


def history(name: str, read: Read) -> list[Earlier]:
    """The named story and every story before it in its thread, oldest first.

    If an earlier file is gone, the history starts after the gap.
    """
    chain: list[Earlier] = []
    while name:
        day, number = name.split("/")
        stories = stories_on(day, read)
        if int(number) > len(stories):
            break
        chain.append(stories[int(number) - 1])
        name = chain[-1].previous
    return chain[::-1]
