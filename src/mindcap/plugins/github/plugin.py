"""The public plugin surface. Acquisition never runs during verification."""

from typing import Any

from mindcap.core.errors import InvalidSourceError
from mindcap.core.models import CaptureEnvelope
from mindcap.core.progress import CaptureProgressReporter

from .api import GitHubStrategy
from .archive import GitHubStorage, normalized_pages, source_pages
from .records import repository


class GitHubPlugin:
    source_type = "github"

    def supports(self, value: str) -> bool:
        try:
            self.canonicalize(value)
        except InvalidSourceError:
            return False
        return True

    def canonicalize(self, value: str) -> tuple[str, str]:
        name = repository(value)
        return name, f"https://github.com/{name}"

    def default_strategy(self) -> str:
        return "api"

    def strategies(self) -> tuple[str, ...]:
        return ("api",)

    def strategy(
        self, name: str, reporter: CaptureProgressReporter | None = None
    ) -> GitHubStrategy:
        if name != "api":
            raise InvalidSourceError("Select the GitHub api strategy.")
        return GitHubStrategy()

    def normalize(
        self, envelope: CaptureEnvelope, requested_identifier: str
    ) -> dict[str, Any]:
        return normalized_pages(source_pages(envelope))

    def render(self, normalized: dict[str, Any]) -> str:
        return f"Captured {len(normalized)} work history units."

    def storage(self) -> GitHubStorage:
        return GitHubStorage()
