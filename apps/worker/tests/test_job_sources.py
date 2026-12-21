from typing import Self

import httpx
import pytest
from worker.job_sources import (
    SourceError,
    _dedup_key,
    _filter_fursa,
    fetch_source_jobs,
    parse_fursa,
    parse_indeed,
    parse_linkedin,
)

FURSA_CARD = """
<div class="post-1 job_listing">
  <div class="company"><h3>Acme</h3><div class="location">Remote</div></div>
  <a href="https://fursa.co.tz/job/product-manager/"><h3 class="card-job-title">Product Manager</h3></a>
  <p>Remote product role with testing and documentation.</p>
</div>
"""

LINKEDIN_CARD = """
<h3 class="base-card__title"><a href="https://www.linkedin.com/jobs/view/123">Product Manager</a></h3>
<h4 class="base-card__subtitle"><a href="https://www.linkedin.com/company/acme">Acme</a></h4>
<div class="job-search-card__location">Remote</div>
<div class="base-card__summary">Product role with QA and documentation.</div>
"""

INDEED_CARD = """
<h2 class="jobTitle"><a href="/rc/clk?jk=123"><span>Product Manager</span></a></h2>
<div class="companyName">Acme</div>
<div class="location">Remote</div>
<div class="job-snapshot">Product role with QA and documentation.</div>
"""


def test_fursa_parser_reads_card_fields() -> None:
    jobs = parse_fursa(FURSA_CARD)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.title == "Product Manager"
    assert job.company == "Acme"
    assert job.location == "Remote"
    assert job.work_mode == "remote"
    assert job.url == "https://fursa.co.tz/job/product-manager/"


def test_linkedin_parser_reads_card_fields() -> None:
    jobs = parse_linkedin(LINKEDIN_CARD)

    assert len(jobs) == 1
    assert jobs[0].company == "Acme"
    assert jobs[0].location == "Remote"
    assert jobs[0].url == "https://www.linkedin.com/jobs/view/123"


def test_indeed_parser_resolves_relative_application_links() -> None:
    jobs = parse_indeed(INDEED_CARD)

    assert len(jobs) == 1
    assert jobs[0].url == "https://www.indeed.com/rc/clk?jk=123"
    assert jobs[0].company == "Acme"


def test_parser_rejects_links_outside_the_source_host() -> None:
    document = FURSA_CARD.replace(
        "https://fursa.co.tz/job/product-manager/", "https://evil.example/job"
    )

    assert parse_fursa(document) == []


def test_dedup_key_is_stable_across_formatting() -> None:
    first = _dedup_key("fursa", "Product Manager", "Acme", "Remote")
    second = _dedup_key("fursa", "product   manager", "acme", "remote")

    assert first == second


def test_fursa_filter_applies_keywords_and_location() -> None:
    product = parse_fursa(FURSA_CARD)[0]
    hr = product.model_copy(update={"title": "HR Officer", "dedup_key": "hr"})

    assert _filter_fursa([product, hr], "manager", "remote") == [product]
    assert _filter_fursa([product, hr], "manager", "Tanzania") == []


async def test_fetch_surfaces_blocked_source_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Response:
        status_code = 403
        content = b"blocked"
        text = "blocked"

    class Client:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self) -> Self:
            return self

        async def __aexit__(self, *args) -> None:
            pass

        async def get(self, *args, **kwargs) -> Response:
            return Response()

    monkeypatch.setattr(httpx, "AsyncClient", Client)

    with pytest.raises(SourceError, match="HTTP 403"):
        await fetch_source_jobs("indeed", "product", "remote")
