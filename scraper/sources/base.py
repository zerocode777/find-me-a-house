"""Abstract base for source adapters."""
from __future__ import annotations

from abc import ABC, abstractmethod

from scraper.http_client import PoliteClient
from shared.schema import RawListing, SourceSite


class SourceAdapter(ABC):
    """One implementation per real estate site."""

    site_id: SourceSite

    def __init__(self, client: PoliteClient) -> None:
        self.client = client

    @abstractmethod
    def list_search_urls(self) -> list[str]:
        """Build the search-result URLs covering PGŽ buy listings."""

    @abstractmethod
    async def fetch_listing_urls(self, search_url: str) -> list[str]:
        """Paginate a search URL, return list of listing-detail URLs."""

    @abstractmethod
    async def fetch_listing(self, url: str) -> RawListing:
        """Fetch one listing's detail page; return parsed RawListing."""

    @abstractmethod
    def parse(self, html: str, url: str) -> RawListing:
        """Pure parse (HTML → RawListing). Tested with HTML fixtures."""
