import hashlib
import html as html_lib
import re
from urllib.parse import urljoin, urlparse

import httpx

from worker.job_schemas import JobListing

SOURCE_HOSTS = {
    "linkedin": {"www.linkedin.com", "linkedin.com"},
    "indeed": {"www.indeed.com", "indeed.com"},
    "fursa": {"fursa.co.tz", "www.fursa.co.tz"},
}
SOURCE_URLS = {
    "linkedin": "https://www.linkedin.com/jobs-guest/jobs/api/jobSearch",
    "indeed": "https://www.indeed.com/jobs",
    "fursa": "https://fursa.co.tz/",
}


class SourceError(RuntimeError):
    pass


def _clean(value: str) -> str:
    without_tags = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", html_lib.unescape(without_tags)).strip()


def _work_mode(text: str) -> str:
    lowered = text.lower()
    if "remote" in lowered or "work from home" in lowered:
        return "remote"
    if "on-site" in lowered or "on site" in lowered:
        return "on_site"
    return "unknown"


def _dedup_key(source: str, title: str, company: str, location: str) -> str:
    identity = f"{source} {title} {company} {location}".lower()
    identity = re.sub(r"[^a-z0-9]+", " ", identity).strip()
    return hashlib.sha256(identity.encode()).hexdigest()


def _valid_url(source: str, url: str) -> str | None:
    if url.startswith("/"):
        url = urljoin(SOURCE_URLS[source], url)
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in SOURCE_HOSTS[source]:
        return None
    return url


def _listing(
    source: str,
    *,
    title: str,
    company: str = "",
    location: str = "",
    url: str,
    description: str = "",
) -> JobListing | None:
    title = _clean(title)
    company = _clean(company)
    location = _clean(location)
    description = _clean(description)
    valid_url = _valid_url(source, url)
    if not title or valid_url is None:
        return None
    return JobListing(
        dedup_key=_dedup_key(source, title, company, location),
        source=source,
        title=title,
        company=company,
        location=location,
        work_mode=_work_mode(f"{title} {description} {location}"),
        url=valid_url,
        description=description[:6000],
    )


def parse_fursa(document: str) -> list[JobListing]:
    jobs: list[JobListing] = []
    cards = re.split(
        r'<div class="post-\d+ job_listing\b', document, flags=re.IGNORECASE
    )
    for card in cards[1:]:
        title = re.search(
            r'<h3 class="card-job-title">(.*?)</h3>', card, re.IGNORECASE | re.DOTALL
        )
        if title is None:
            continue
        url = re.search(
            r'<a href="([^"]+)"[^>]*>\s*<h3 class="card-job-title">',
            card,
            re.IGNORECASE | re.DOTALL,
        )
        company = re.search(
            r'<div class="company">.*?<h3>(.*?)</h3>', card, re.IGNORECASE | re.DOTALL
        )
        location = re.search(
            r'<div class="location">(.*?)</div>', card, re.IGNORECASE | re.DOTALL
        )
        description = re.search(
            r'<h3 class="card-job-title">.*?</h3></a>\s*<p>(.*?)</p>',
            card,
            re.IGNORECASE | re.DOTALL,
        )
        if url is None:
            continue
        listing = _listing(
            "fursa",
            title=title.group(1),
            company=company.group(1) if company else "",
            location=location.group(1) if location else "",
            url=url.group(1),
            description=description.group(1) if description else "",
        )
        if listing is not None:
            jobs.append(listing)
    return jobs


def parse_linkedin(document: str) -> list[JobListing]:
    jobs: list[JobListing] = []
    titles = list(
        re.finditer(
            r'<h3 class="base-card__title">(.*?)</h3>',
            document,
            re.IGNORECASE | re.DOTALL,
        )
    )
    for index, title in enumerate(titles):
        end = titles[index + 1].start() if index + 1 < len(titles) else len(document)
        card = document[title.start() : end]
        url = re.search(r'<a href="([^"]+)"', title.group(1), re.IGNORECASE)
        company = re.search(
            r"base-card__subtitle[^>]*>(.*?)</h4>", card, re.IGNORECASE | re.DOTALL
        )
        location = re.search(
            r"job-search-card__location[^>]*>(.*?)</div>",
            card,
            re.IGNORECASE | re.DOTALL,
        )
        description = re.search(
            r"base-card__summary[^>]*>(.*?)</div>", card, re.IGNORECASE | re.DOTALL
        )
        if url is None:
            continue
        listing = _listing(
            "linkedin",
            title=title.group(1),
            company=company.group(1) if company else "",
            location=location.group(1) if location else "",
            url=url.group(1),
            description=description.group(1) if description else "",
        )
        if listing is not None:
            jobs.append(listing)
    return jobs


def parse_indeed(document: str) -> list[JobListing]:
    jobs: list[JobListing] = []
    titles = list(
        re.finditer(
            r'<h2 class="jobTitle">(.*?)</h2>', document, re.IGNORECASE | re.DOTALL
        )
    )
    for index, title in enumerate(titles):
        end = titles[index + 1].start() if index + 1 < len(titles) else len(document)
        card = document[title.start() : end]
        url = re.search(r'<a href="([^"]+)"', title.group(1), re.IGNORECASE)
        company = re.search(
            r'class="companyName"[^>]*>(.*?)</div>', card, re.IGNORECASE | re.DOTALL
        )
        location = re.search(
            r'class="location"[^>]*>(.*?)</div>', card, re.IGNORECASE | re.DOTALL
        )
        description = re.search(
            r'class="job-snapshot"[^>]*>(.*?)</div>', card, re.IGNORECASE | re.DOTALL
        )
        if url is None:
            continue
        listing = _listing(
            "indeed",
            title=title.group(1),
            company=company.group(1) if company else "",
            location=location.group(1) if location else "",
            url=url.group(1),
            description=description.group(1) if description else "",
        )
        if listing is not None:
            jobs.append(listing)
    return jobs


PARSERS = {
    "linkedin": parse_linkedin,
    "indeed": parse_indeed,
    "fursa": parse_fursa,
}


def _request(
    source: str, keywords: str, location: str
) -> tuple[str, dict[str, str | int]]:
    if source == "fursa":
        return SOURCE_URLS[source], {}
    if source == "linkedin":
        return SOURCE_URLS[source], {
            "keywords": keywords,
            "location": location or "Remote",
            "start": 0,
        }
    if source == "indeed":
        return SOURCE_URLS[source], {"q": keywords, "l": location or "Remote"}
    raise SourceError(f"unsupported source: {source}")


def _filter_fursa(
    jobs: list[JobListing], keywords: str, location: str
) -> list[JobListing]:
    terms = [term for term in keywords.lower().split() if term]
    filtered = []
    for job in jobs:
        text = f"{job.title} {job.company} {job.location} {job.description}".lower()
        if terms and not all(term in text for term in terms):
            continue
        if location and location.lower() not in {"remote", "anywhere"}:
            if location.lower() not in job.location.lower():
                continue
        filtered.append(job)
    if location.lower() == "remote":
        filtered.sort(key=lambda job: job.work_mode != "remote")
    return filtered


async def fetch_source_jobs(
    source: str, keywords: str, location: str
) -> list[JobListing]:
    if source not in PARSERS:
        raise SourceError(f"unsupported source: {source}")
    url, params = _request(source, keywords, location)
    async with httpx.AsyncClient(
        timeout=20,
        follow_redirects=False,
        headers={"User-Agent": "JobsDashboard/1.0"},
    ) as client:
        response = await client.get(url, params=params)
    if response.status_code != 200:
        raise SourceError(f"{source} returned HTTP {response.status_code}")
    if len(response.content) > 2_000_000:
        raise SourceError(f"{source} response was too large")
    jobs = PARSERS[source](response.text)
    unique = {job.dedup_key: job for job in jobs}
    jobs = list(unique.values())
    if source == "fursa":
        return _filter_fursa(jobs, keywords, location)
    return jobs
