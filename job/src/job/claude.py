import os
from dataclasses import dataclass

import anthropic
import google.auth.transport.requests
from anthropic.lib.credentials import WorkloadIdentityCredentials
from google.oauth2 import id_token
from pydantic import BaseModel, ValidationError

from job.prompts import SYSTEM_PROMPT

# The planning call can think for minutes with its stream silent, and the SDK drops a
# stream silent for 300 seconds unless a timeout is given.
TIMEOUT = 20 * 60.0


def _client() -> anthropic.Anthropic:
    """A Claude client with no stored key.

    On a developer machine the SDK uses the `ant auth login` sign-in. On Cloud
    Run the federation rule id is set, and the job trades its Google identity
    for a short-lived Claude token (Workload Identity Federation). The four ids
    are the ones the Claude Console shows for the rule; none of them is a secret.
    """
    rule = os.environ.get("ANTHROPIC_FEDERATION_RULE_ID")
    if not rule:
        return anthropic.Anthropic(timeout=TIMEOUT)

    def google_identity_token() -> str:
        request = google.auth.transport.requests.Request()
        return id_token.fetch_id_token(request, "https://api.anthropic.com")

    return anthropic.Anthropic(
        timeout=TIMEOUT,
        credentials=WorkloadIdentityCredentials(
            identity_token_provider=google_identity_token,
            federation_rule_id=rule,
            organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=os.environ["ANTHROPIC_SERVICE_ACCOUNT_ID"],
            workspace_id=os.environ["ANTHROPIC_WORKSPACE_ID"],
        ),
    )


client = _client()

# claude-opus-5-5's price per token, in US dollars, to report what a run cost.
PRICE = {"input": 4e-6, "output": 20e-6}


@dataclass
class Usage:
    label: str
    input: int
    output: int

    @property
    def cost(self) -> float:
        return sum(getattr(self, kind) * price for kind, price in PRICE.items())


# Every call's tokens in this run, in the order they finished.
spent: list[Usage] = []


# A conversation as the API takes it: alternating user and assistant messages.
Messages = list[dict]


def ask[Answer: BaseModel](request: str | Messages, answer: type[Answer], label: str) -> Answer:
    """One Claude call that must come back in the shape of `answer`.

    `request` is one user message, or a whole conversation ending in one.
    """
    messages = [{"role": "user", "content": request}] if isinstance(request, str) else request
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
    spent.append(Usage(label, usage.input_tokens, usage.output_tokens))
    print(f"[news] {label}: {usage.input_tokens} input, {usage.output_tokens} output tokens")
    return response.parsed_output
