import os
from dataclasses import dataclass

import anthropic
import google.auth.transport.requests
from anthropic.lib.credentials import WorkloadIdentityCredentials
from google.oauth2 import id_token
from pydantic import BaseModel, ValidationError

from job.prompts import SYSTEM_PROMPT


def _client() -> anthropic.Anthropic:
    """A Claude client with no stored key.

    On a developer machine the SDK uses the `ant auth login` sign-in. On Cloud
    Run the federation rule id is set, and the job trades its Google identity
    for a short-lived Claude token (Workload Identity Federation). The four ids
    are the ones the Claude Console shows for the rule; none of them is a secret.
    """
    rule = os.environ.get("ANTHROPIC_FEDERATION_RULE_ID")
    if not rule:
        return anthropic.Anthropic()

    def google_identity_token() -> str:
        request = google.auth.transport.requests.Request()
        return id_token.fetch_id_token(request, "https://api.anthropic.com")

    return anthropic.Anthropic(
        credentials=WorkloadIdentityCredentials(
            identity_token_provider=google_identity_token,
            federation_rule_id=rule,
            organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=os.environ["ANTHROPIC_SERVICE_ACCOUNT_ID"],
            workspace_id=os.environ["ANTHROPIC_WORKSPACE_ID"],
        )
    )


client = _client()


# A conversation as the API takes it: alternating user and assistant messages.
Messages = list[dict]


@dataclass
class Conversation:
    """A finished call that a follow-up continues. The follow-up must answer in the same
    shape: the shape is part of what the prompt cache keys on, so another shape
    would read the whole conversation again at full price."""

    messages: Messages
    answer: type[BaseModel]


def ask[Answer: BaseModel](
    request: str | Messages, answer: type[Answer], label: str, cache: bool = False
) -> Answer:
    """One Claude call that must come back in the shape of `answer`.

    `request` is one user message, or a whole conversation ending in one. With
    `cache`, the conversation's first message is cached (prompt caching), so a
    follow-up that starts with the same message reads it for a twentieth of the price.
    """
    messages = [{"role": "user", "content": request}] if isinstance(request, str) else request
    if cache:
        first, *rest = messages
        text = first["content"]
        block = {"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}
        messages = [{**first, "content": [block]}, *rest]
    # Streamed, because a call this long is refused unless it streams. The planning
    # call's answer lists every story with its articles after Claude's own
    # thinking, which shares the same output budget.
    with client.beta.messages.stream(
        model="claude-opus-5-5",
        max_tokens=64000,
        # If a safety classifier declines a request (news covers sensitive
        # subjects), the API reruns it on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        output_format=answer,
        system=SYSTEM_PROMPT,
        messages=messages,
    ) as stream:
        try:
            response = stream.get_final_message()
        except ValidationError as error:
            raise RuntimeError(f"{label}: the answer was cut off or malformed") from error
    if response.stop_reason == "refusal":
        category = response.stop_details.category if response.stop_details else None
        raise RuntimeError(f"refused ({category or 'no category'})")
    if response.parsed_output is None:
        raise RuntimeError(f"no parsable answer (stop reason: {response.stop_reason})")
    usage = response.usage
    cached = ""
    if usage.cache_creation_input_tokens or usage.cache_read_input_tokens:
        cached = (
            f", {usage.cache_creation_input_tokens or 0} cache write,"
            f" {usage.cache_read_input_tokens or 0} cache read"
        )
    print(
        f"[news] {label}: {usage.input_tokens} input, {usage.output_tokens} output tokens{cached}"
    )
    return response.parsed_output
