"""Planning the day: which stories there are, their topics, sources and past.

One Claude call reads every article collected today, from every topic, and the
open threads of every topic. It answers with the day's stories as a plan; code
checks every name in it before anything is written.
"""

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, create_model

from job.claude import Conversation, ask
from job.fetch import Article
from job.observe import Observation, StoryNote
from job.prompts import plan_request
from job.threads import Earlier
from job.topics import TOPICS, Topic


@dataclass
class Planned:
    """A story to write, checked against what was collected and what came before."""

    label: str
    topics: list[Topic]
    top: bool
    article_ids: list[str]
    continues: Earlier | None


def _answer(earlier: list[Earlier]) -> type[BaseModel]:
    """The shape Claude must answer in.

    Topics can only be real topics, and `continues` only one of the earlier
    stories' names, so neither can point at something that does not exist. With
    no earlier stories the field is left out altogether.
    """
    fields = {
        "label": str,
        "topics": list[Literal[*TOPICS]],
        "top": bool,
        "article_ids": list[str],
    }
    if earlier:
        fields["continues"] = Literal[*(story.name for story in earlier)] | None
    story = create_model("PlannedStory", **{name: (kind, ...) for name, kind in fields.items()})
    # The observations asked for later in the same conversation share this shape, so
    # the follow-up reads the plan from the prompt cache. The plan leaves them empty.
    return create_model(
        "Plan",
        stories=(list[story], ...),
        observations=(list[Observation], ...),
        notes=(list[StoryNote], ...),
    )


# The plan reads every article of the day, so each description is cut to its start,
# which carries most of what it says. Each story is still written from the full text.
PLAN_DESCRIPTION = 300


def _shortened(description: str) -> str:
    """A description cut to PLAN_DESCRIPTION characters, at a word."""
    if len(description) <= PLAN_DESCRIPTION:
        return description
    return description[:PLAN_DESCRIPTION].rsplit(" ", 1)[0] + "…"


def plan(
    articles: dict[Topic, list[Article]], earlier: list[Earlier]
) -> tuple[list[Planned], Conversation]:
    """One Claude call: every topic's articles in, the day's stories out.

    Also returns the conversation, so the day's observations can be asked for
    in the same one, with every article still in view.
    """
    topics_of: dict[str, list[Topic]] = {}
    by_id: dict[str, Article] = {}
    for topic, found in articles.items():
        for article in found:
            topics_of.setdefault(article.id, []).append(topic)
            by_id.setdefault(article.id, article)
    request = plan_request(
        articles="\n\n".join(
            f"{article.id} | {', '.join(topics_of[article.id])} | {article.publisher} | "
            f"{article.title}\n{_shortened(article.description)}"
            for article in by_id.values()
        ),
        earlier="\n".join(
            f"{story.name} | {', '.join(story.topics)} | first reported "
            f"{story.thread.split('/')[0]} | {story.headline}"
            for story in earlier
        ),
    )
    shape = _answer(earlier)
    answer = ask(request, shape, label="plan", cache=True)
    messages = [
        {"role": "user", "content": request},
        {"role": "assistant", "content": answer.model_dump_json()},
    ]
    return check_plan(answer.stories, set(by_id), earlier), Conversation(messages, shape)


def check_plan(drafted: list, known: set[str], earlier: list[Earlier]) -> list[Planned]:
    """Turns Claude's plan into the stories to write.

    Nothing here trusts the model: an article id that was never collected is
    dropped, and so is a story left citing no article or in no topic. Each
    earlier story can be continued by one story only; a second claim starts a
    thread of its own.
    """
    by_name = {story.name: story for story in earlier}
    continued: set[str] = set()
    planned: list[Planned] = []
    for story in drafted:
        cited = list(dict.fromkeys(story.article_ids))  # no repeats, order kept
        article_ids = [article_id for article_id in cited if article_id in known]
        if unknown := [article_id for article_id in cited if article_id not in known]:
            print(f'[news] plan: dropped unknown ids {unknown} from "{story.label}"')
        topics = list(dict.fromkeys(story.topics))
        if not article_ids or not topics:
            print(f'[news] plan: dropped story with no article or topic: "{story.label}"')
            continue
        before = by_name.get(getattr(story, "continues", None))
        if before and before.name in continued:
            print(f'[news] plan: "{story.label}" is a second story for one thread')
            before = None
        if before:
            continued.add(before.name)
        planned.append(Planned(story.label, topics, story.top, article_ids, before))
    return planned
