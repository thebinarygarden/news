"""The day's observations: one per topic, and notes on single stories."""

import json
from typing import Literal

from pydantic import BaseModel

from job.claude import Conversation, ask
from job.files import Day, Note, Story
from job.prompts import observe_request
from job.threads import Read, history
from job.topics import LANGUAGES, TOPICS, Language


class Observation(BaseModel):
    topic: Literal[*TOPICS]
    en: str
    es: str


class StoryNote(BaseModel):
    # The story's number in the day's list.
    story: int
    en: str
    es: str


class Observations(BaseModel):
    observations: list[Observation]
    notes: list[StoryNote]


def material(day: str, stories: list[Story], read: Read, sources: bool) -> tuple[str, str]:
    """The day's stories as Claude is shown them, and the history of every continuing one.

    `sources` adds each story's articles, for when Claude is not already holding
    them from planning the day.
    """
    articles = {}
    if sources:
        for topic in TOPICS:
            for article in json.loads(read(f"{day}/articles/{topic}.json") or "[]"):
                articles[article["id"]] = article
    listed, histories = [], []
    for number, story in enumerate(stories, start=1):
        text = f"{number} | {', '.join(story.topics)} | {story.headline}\n{story.summary}"
        if sources:
            text += "".join(
                f"\n  {article['publisher']} | {article['title']} | {article['description']}"
                for article_id in story.article_ids
                if (article := articles.get(article_id))
            )
        listed.append(text)
        if story.previous:
            before = "\n".join(
                f"  {earlier.day} | {earlier.headline}\n  {earlier.summary}"
                for earlier in history(story.previous, read)
            )
            histories.append(f"{number} continues these earlier stories:\n{before}")
    return "\n\n".join(listed), "\n\n".join(histories)


def observe(
    day: str, stories: list[Story], read: Read, conversation: Conversation | None
) -> dict[Language, Day]:
    """One Claude call: the day's stories in; an observation per topic and story notes out.

    With the planning conversation, it is asked as a follow-up there, in the
    plan's answer shape, so it reads the articles again from the prompt cache.
    """
    if not stories:
        return {language: Day(status="skipped", reason="no_observations") for language in LANGUAGES}
    listed, histories = material(day, stories, read, sources=conversation is None)
    request = observe_request(listed, histories)
    if conversation:
        answer = ask(
            [*conversation.messages, {"role": "user", "content": request}],
            conversation.answer,
            label="day",
            cache=True,
        )
    else:
        answer = ask(request, Observations, label="day")
    # An observation can only name a topic with stories, and a note only a story of
    # today; anything else Claude names is dropped.
    topics = {topic for story in stories for topic in story.topics}
    observations = [given for given in answer.observations if given.topic in topics]
    notes = [given for given in answer.notes if 1 <= given.story <= len(stories)]
    if dropped := len(answer.observations) + len(answer.notes) - len(observations) - len(notes):
        print(f"[news] day: dropped {dropped} observations or notes naming nothing real")
    days = {}
    for language in LANGUAGES:
        # The first observation given for a topic is kept.
        by_topic = {}
        for given in observations:
            by_topic.setdefault(given.topic, getattr(given, language))
        written_notes = [Note(text=getattr(given, language), story=given.story) for given in notes]
        written = bool(by_topic or written_notes)
        days[language] = Day(
            status="published" if written else "skipped",
            reason=None if written else "no_observations",
            observations=by_topic,
            notes=written_notes,
        )
    return days
