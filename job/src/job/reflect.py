import json
from collections import defaultdict
from typing import Literal

from pydantic import create_model

from job.claude import ask
from job.files import Briefing, Day, Thought
from job.prompts import reflect_request
from job.threads import Read, history
from job.topics import LANGUAGES, Language, Topic


def material(
    day: str, briefings: dict[Topic, Briefing], read: Read
) -> tuple[list[str], list[str], list[str], list[str]]:
    """What Claude is shown about the day: names, stories, shared articles, histories.

    Each story is named `<topic>/<number>` and listed with the articles it
    cites. The last two are what code already knows for certain: which stories
    in different topics cite the same article, and the full history of every
    story that continues from an earlier day.
    """
    names, stories, histories = [], [], []
    cited_by: dict[str, dict[Topic, str]] = defaultdict(dict)  # article id -> topic -> story
    for topic, briefing in briefings.items():
        saved = read(f"{day}/articles/{topic}.json")
        articles = {article["id"]: article for article in json.loads(saved or "[]")}
        for number, story in enumerate(briefing.stories, start=1):
            name = f"{topic}/{number}"
            names.append(name)
            sources = "\n".join(
                f"  {article['publisher']} | {article['title']} | {article['description']}"
                for article_id in story.article_ids
                if (article := articles.get(article_id))
            )
            stories.append(f"{name} | {story.headline}\n{story.summary}\n{sources}")
            for article_id in story.article_ids:
                cited_by[article_id].setdefault(topic, name)
            if story.previous:
                before = "\n".join(
                    f"  {earlier.day} | {earlier.headline}\n  {earlier.summary}"
                    for earlier in history(story.previous, read)
                )
                histories.append(f"{name} continues these earlier stories:\n{before}")
    shared = sorted({" and ".join(by.values()) for by in cited_by.values() if len(by) > 1})
    return names, stories, shared, histories


def reflect(day: str, briefings: dict[Topic, Briefing], read: Read) -> dict[Language, Day]:
    """One Claude call: the whole day's stories in; a thought per topic and story notes out."""
    names, stories, shared, histories = material(day, briefings, read)
    if not names:
        return {language: Day(status="skipped", reason="no_thoughts") for language in LANGUAGES}
    # A note can only name today's stories, and a topic note only a topic with stories, so
    # neither can ever point at something that does not exist.
    topics = [topic for topic, briefing in briefings.items() if briefing.stories]
    topic_note = create_model(
        "TopicNote", topic=(Literal[*topics], ...), en=(str, ...), es=(str, ...)
    )
    story_note = create_model(
        "StoryNote", story=(Literal[*names], ...), en=(str, ...), es=(str, ...)
    )
    answer = ask(
        reflect_request("\n\n".join(stories), "\n".join(shared), "\n\n".join(histories)),
        create_model(
            "Notes", topic_notes=(list[topic_note], ...), story_notes=(list[story_note], ...)
        ),
        label="day",
    )
    days = {}
    for language in LANGUAGES:
        # The first note given for a topic is kept.
        by_topic: dict[Topic, str] = {}
        for note in answer.topic_notes:
            by_topic.setdefault(note.topic, getattr(note, language))
        thoughts = [
            Thought(text=getattr(note, language), stories=[note.story])
            for note in answer.story_notes
        ]
        written = bool(by_topic or thoughts)
        days[language] = Day(
            status="published" if written else "skipped",
            reason=None if written else "no_thoughts",
            thoughts=thoughts,
            topic_thoughts=by_topic,
        )
    return days
