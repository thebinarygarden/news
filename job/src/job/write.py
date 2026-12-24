"""Writing a planned story: one Claude call per story, in English and Spanish at once."""

from pydantic import BaseModel

from job.claude import ask
from job.fetch import Article
from job.plan import Planned
from job.prompts import write_request
from job.threads import Read, history


class Text(BaseModel):
    headline: str
    summary: str


class Written(BaseModel):
    en: Text
    es: Text


def write_story(planned: Planned, articles: dict[str, Article], read: Read, label: str) -> Written:
    """One story, from its own articles and its past only, in every language."""
    past = history(planned.continues.name, read) if planned.continues else []
    return ask(
        write_request(
            planned.label,
            articles="\n\n".join(
                f"{article.publisher} | {article.title}\n{article.description}"
                for article_id in planned.article_ids
                if (article := articles.get(article_id))
            ),
            earlier="\n\n".join(
                f"{earlier.day} | {earlier.headline}\n{earlier.summary}" for earlier in past
            ),
        ),
        Written,
        label=label,
    )
