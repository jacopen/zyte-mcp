from fastmcp import FastMCP
import requests
from base64 import b64decode
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from enum import Enum
import logging
import os

class ExtractFrom(str, Enum):
    """Extraction source options for Zyte API."""
    HTTP_RESPONSE_BODY = "httpResponseBody"  # Faster and cheaper
    BROWSER_HTML_ONLY = "browserHtmlOnly"    # Better for JS-heavy pages
    BROWSER_HTML = "browserHtml"              # Includes visual features (default for AI extraction)


class ProductResponse(BaseModel):
    name: Optional[str] = None
    price: Optional[str] = None
    currency: Optional[str] = None
    availability: Optional[str] = None
    sku: Optional[str] = None
    brand: Optional[Dict[str, Any]] = None
    images: Optional[List[Dict[str, Any]]] = None
    description: Optional[str] = None
    url: Optional[str] = None


class ArticleResponse(BaseModel):
    """Structured article data extracted from news/blog pages."""
    headline: Optional[str] = None
    articleBody: Optional[str] = None
    articleBodyHtml: Optional[str] = None
    authors: Optional[List[Dict[str, Any]]] = None
    datePublished: Optional[str] = None
    datePublishedRaw: Optional[str] = None
    dateModified: Optional[str] = None
    dateModifiedRaw: Optional[str] = None
    inLanguage: Optional[str] = None
    mainImage: Optional[Dict[str, Any]] = None
    images: Optional[List[Dict[str, Any]]] = None
    description: Optional[str] = None
    canonicalUrl: Optional[str] = None
    url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class ArticleListItem(BaseModel):
    """Single article item in an article list."""
    headline: Optional[str] = None
    url: Optional[str] = None
    datePublished: Optional[str] = None
    authors: Optional[List[Dict[str, Any]]] = None
    mainImage: Optional[Dict[str, Any]] = None


class ArticleListResponse(BaseModel):
    """List of articles extracted from a page."""
    articles: Optional[List[ArticleListItem]] = None
    url: Optional[str] = None


class JobPostingResponse(BaseModel):
    """Structured job posting data."""
    title: Optional[str] = None
    datePosted: Optional[str] = None
    validThrough: Optional[str] = None
    description: Optional[str] = None
    descriptionHtml: Optional[str] = None
    employmentType: Optional[str] = None
    jobLocation: Optional[Dict[str, Any]] = None
    baseSalary: Optional[Dict[str, Any]] = None
    hiringOrganization: Optional[Dict[str, Any]] = None
    url: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class PageContentResponse(BaseModel):
    """Generic page content extraction - clean text from any page."""
    text: Optional[str] = None
    html: Optional[str] = None
    links: Optional[List[Dict[str, Any]]] = None
    metadata: Optional[Dict[str, Any]] = None
    url: Optional[str] = None


class HTMLResponse(BaseModel):
    html: str


class ZyteAPIResponse(BaseModel):
    product: Optional[ProductResponse] = None
    article: Optional[ArticleResponse] = None
    articleList: Optional[Dict[str, Any]] = None
    jobPosting: Optional[JobPostingResponse] = None
    pageContent: Optional[PageContentResponse] = None
    httpResponseBody: Optional[str] = None
    browserHtml: Optional[str] = None

class ZyteAPIClient:
    def __init__(self, api_key: str, timeout: int = 60):
        self.api_key = api_key
        self.base_url = "https://api.zyte.com/v1/extract"
        self.timeout = timeout
        self.session = requests.Session()

    def _make_request(self, payload: Dict[str, Any]) -> ZyteAPIResponse:
        logging.info(f"Making request to {self.base_url} for URL: {payload.get('url', 'unknown')}")
        response = self.session.post(
            self.base_url,
            auth=(self.api_key, ""),
            json=payload,
            timeout=self.timeout
        )
        logging.info(f"Response status: {response.status_code}")
        response.raise_for_status()
        return ZyteAPIResponse(**response.json())

    def _add_extract_from_option(
        self,
        payload: Dict[str, Any],
        options_key: str,
        extract_from: Optional[ExtractFrom]
    ) -> Dict[str, Any]:
        """Add extractFrom option to the appropriate options field."""
        if extract_from:
            payload[options_key] = {"extractFrom": extract_from.value}
        return payload

    def extract_product(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ProductResponse:
        payload: Dict[str, Any] = {
            "url": url,
            "product": True,
        }
        self._add_extract_from_option(payload, "productOptions", extract_from)
        response = self._make_request(payload)
        return response.product or ProductResponse()

    def extract_article(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ArticleResponse:
        payload: Dict[str, Any] = {
            "url": url,
            "article": True,
        }
        self._add_extract_from_option(payload, "articleOptions", extract_from)
        response = self._make_request(payload)
        return response.article or ArticleResponse()

    def extract_article_list(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ArticleListResponse:
        payload: Dict[str, Any] = {
            "url": url,
            "articleList": True,
        }
        self._add_extract_from_option(payload, "articleListOptions", extract_from)
        response = self._make_request(payload)
        if response.articleList:
            articles = response.articleList.get("articles", [])
            return ArticleListResponse(
                articles=[ArticleListItem(**a) for a in articles] if articles else None,
                url=response.articleList.get("url")
            )
        return ArticleListResponse()

    def extract_job_posting(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> JobPostingResponse:
        payload: Dict[str, Any] = {
            "url": url,
            "jobPosting": True,
        }
        self._add_extract_from_option(payload, "jobPostingOptions", extract_from)
        response = self._make_request(payload)
        return response.jobPosting or JobPostingResponse()

    def extract_page_content(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> PageContentResponse:
        payload: Dict[str, Any] = {
            "url": url,
            "pageContent": True,
        }
        self._add_extract_from_option(payload, "pageContentOptions", extract_from)
        response = self._make_request(payload)
        return response.pageContent or PageContentResponse()

    def extract_html(self, url: str) -> HTMLResponse:
        payload = {
            "url": url,
            "httpResponseBody": True,
        }
        response = self._make_request(payload)
        if response.httpResponseBody:
            http_response_body = b64decode(response.httpResponseBody)
            return HTMLResponse(html=http_response_body.decode("utf-8"))
        return HTMLResponse(html="")

    def extract_browser_html(self, url: str) -> HTMLResponse:
        payload = {
            "url": url,
            "browserHtml": True,
        }
        response = self._make_request(payload)
        return HTMLResponse(html=response.browserHtml or "")

mcp = FastMCP("zyte-mcp-server")
zyte_client: Optional[ZyteAPIClient] = None

def get_client() -> ZyteAPIClient:
    global zyte_client
    if zyte_client is None:
        api_key = os.getenv("ZYTE_API_KEY")
        if api_key is None:
            raise Exception("ZYTE_API_KEY environment variable is not set")
        zyte_client = ZyteAPIClient(api_key)
    return zyte_client

@mcp.tool
def extract_product(
    url: str,
    extract_from: Optional[str] = None
) -> dict:
    """
    Extracts structured product data (name, price, SKU, etc.) from a given product page URL.
    Use this when a user asks for specific details about a product.

    Args:
        url: The product page URL to extract data from.
        extract_from: Optional extraction source. Options:
            - "httpResponseBody": Faster and cheaper, uses raw HTTP response.
            - "browserHtmlOnly": Better for JavaScript-heavy pages.
            - "browserHtml": Uses browser rendering with visual features (default).
    """
    ef = ExtractFrom(extract_from) if extract_from else None
    response = get_client().extract_product(url, extract_from=ef)
    return response.model_dump()


@mcp.tool
def extract_article(
    url: str,
    extract_from: Optional[str] = None
) -> dict:
    """
    Extracts structured article data (headline, body, author, date, etc.) from news or blog pages.
    Use this for news articles, blog posts, or any single-article pages.

    Args:
        url: The article page URL to extract data from.
        extract_from: Optional extraction source. Options:
            - "httpResponseBody": Faster and cheaper, uses raw HTTP response.
            - "browserHtmlOnly": Better for JavaScript-heavy pages.
            - "browserHtml": Uses browser rendering with visual features (default).
    """
    ef = ExtractFrom(extract_from) if extract_from else None
    response = get_client().extract_article(url, extract_from=ef)
    return response.model_dump()


@mcp.tool
def extract_article_list(
    url: str,
    extract_from: Optional[str] = None
) -> dict:
    """
    Extracts a list of articles from a page (e.g., news index, blog listing, category pages).
    Returns headlines, URLs, dates, and other metadata for each article found.

    Args:
        url: The page URL containing multiple article links.
        extract_from: Optional extraction source. Options:
            - "httpResponseBody": Faster and cheaper, uses raw HTTP response.
            - "browserHtmlOnly": Better for JavaScript-heavy pages.
            - "browserHtml": Uses browser rendering with visual features (default).
    """
    ef = ExtractFrom(extract_from) if extract_from else None
    response = get_client().extract_article_list(url, extract_from=ef)
    return response.model_dump()


@mcp.tool
def extract_job_posting(
    url: str,
    extract_from: Optional[str] = None
) -> dict:
    """
    Extracts structured job posting data (title, description, salary, location, etc.)
    from job listing pages. Use this for job boards or career pages.

    Args:
        url: The job posting page URL to extract data from.
        extract_from: Optional extraction source. Options:
            - "httpResponseBody": Faster and cheaper, uses raw HTTP response.
            - "browserHtmlOnly": Better for JavaScript-heavy pages.
            - "browserHtml": Uses browser rendering with visual features (default).
    """
    ef = ExtractFrom(extract_from) if extract_from else None
    response = get_client().extract_job_posting(url, extract_from=ef)
    return response.model_dump()


@mcp.tool
def extract_page_content(
    url: str,
    extract_from: Optional[str] = None
) -> dict:
    """
    Extracts clean, structured content from any web page. Strips out navigation,
    ads, and other noise, returning just the main text content with metadata.
    Use this as a general-purpose content extractor for any page type.

    Args:
        url: The page URL to extract content from.
        extract_from: Optional extraction source. Options:
            - "httpResponseBody": Faster and cheaper, uses raw HTTP response.
            - "browserHtmlOnly": Better for JavaScript-heavy pages.
            - "browserHtml": Uses browser rendering with visual features (default).
    """
    ef = ExtractFrom(extract_from) if extract_from else None
    response = get_client().extract_page_content(url, extract_from=ef)
    return response.model_dump()


@mcp.tool
def extract_html(url: str) -> dict:
    """
    Extracts the raw static HTML content of a page from a given URL.
    Use this for simple websites or when you need the source code before JavaScript runs.
    This is faster and cheaper than browser rendering.
    """
    response = get_client().extract_html(url)
    return response.model_dump()


@mcp.tool
def extract_html_with_browser(url: str) -> dict:
    """
    Extracts the HTML content of a page after it has been fully rendered in a web browser,
    including content generated by JavaScript. Use this for dynamic, complex websites
    that rely heavily on client-side rendering.
    """
    response = get_client().extract_browser_html(url)
    return response.model_dump()

def main():
    mcp.run()

if __name__ == "__main__":
    main()
