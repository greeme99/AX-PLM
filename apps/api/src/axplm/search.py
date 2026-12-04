from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .config import Settings, get_settings


class SearchUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class SearchHit:
    object_type: str
    object_id: str


INDEX_MAPPING = {
    "settings": {
        "analysis": {
            "tokenizer": {"axplm_nori": {"type": "nori_tokenizer", "decompound_mode": "mixed"}},
            "analyzer": {
                "axplm_korean": {
                    "type": "custom",
                    "tokenizer": "axplm_nori",
                    "filter": ["lowercase", "nori_readingform"],
                }
            },
        }
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "object_type": {"type": "keyword"},
            "object_id": {"type": "keyword"},
            "number": {
                "type": "text",
                "analyzer": "axplm_korean",
                "fields": {"keyword": {"type": "keyword"}},
            },
            "title": {"type": "text", "analyzer": "axplm_korean"},
            "classification": {"type": "keyword"},
            "site_id": {"type": "keyword"},
            "project_id": {"type": "keyword"},
            "content": {"type": "text", "analyzer": "axplm_korean"},
            "updated_at": {"type": "date"},
        },
    },
}


class OpenSearchBackend:
    def __init__(self, settings: Settings | None = None) -> None:
        configured = settings or get_settings()
        self.base_url = configured.opensearch_url.rstrip("/")
        self.index_name = configured.opensearch_index
        self.timeout = configured.opensearch_timeout_seconds
        self.username = configured.opensearch_username
        self.password = configured.opensearch_password

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        headers = {"Accept": "application/json"}
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        if self.username:
            token = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
            headers["Authorization"] = f"Basic {token}"
        request = Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise SearchUnavailable(f"OpenSearch HTTP {exc.code}: {detail}") from exc
        except (TimeoutError, URLError, OSError) as exc:
            raise SearchUnavailable(f"OpenSearch unavailable: {exc}") from exc

    def ensure_index(self) -> None:
        try:
            self._request("HEAD", f"/{self.index_name}")
        except SearchUnavailable as exc:
            if "HTTP 404" not in str(exc):
                raise
            self._request("PUT", f"/{self.index_name}", INDEX_MAPPING)

    def index_record(self, record: dict) -> None:
        self._request("PUT", f"/{self.index_name}/_doc/{record['object_id']}", record)

    def search(
        self,
        query: str,
        *,
        site_ids: set[str] | None,
        project_ids: set[str] | None,
        object_type: str | None = None,
        classification: str | None = None,
        limit: int,
    ) -> list[SearchHit]:
        filters: list[dict] = []
        if site_ids is not None:
            if not site_ids:
                return []
            filters.append({"terms": {"site_id": sorted(site_ids)}})
        if project_ids is not None:
            filters.append(
                {
                    "bool": {
                        "should": [
                            {"bool": {"must_not": {"exists": {"field": "project_id"}}}},
                            {"terms": {"project_id": sorted(project_ids)}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            )
        if object_type is not None:
            filters.append({"term": {"object_type": object_type}})
        if classification is not None:
            filters.append({"term": {"classification": classification}})
        payload = {
            "size": limit,
            "_source": ["object_type", "object_id"],
            "query": {
                "bool": {
                    "must": [
                        {
                            "multi_match": {
                                "query": query,
                                "fields": ["number^4", "title^2", "content"],
                                "type": "best_fields",
                            }
                        }
                    ],
                    "filter": filters,
                }
            },
        }
        result = self._request("POST", f"/{self.index_name}/_search", payload)
        return [
            SearchHit(hit["_source"]["object_type"], hit["_source"]["object_id"])
            for hit in result.get("hits", {}).get("hits", [])
        ]


def get_search_backend() -> OpenSearchBackend | None:
    settings = get_settings()
    return OpenSearchBackend(settings) if settings.search_enabled else None
