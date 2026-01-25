from fastmcp import FastMCP
import requests
from base64 import b64decode
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from enum import Enum
import logging
import os
from urllib.parse import urlparse

# Configure logging
logger = logging.getLogger(__name__)

def _configure_logging() -> None:
    """Configure logging only when no handlers are already set."""
    root_logger = logging.getLogger()
    if root_logger.handlers:
        return
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


class ZyteAPIError(Exception):
    """Base exception for Zyte API errors."""
    pass


class InvalidExtractFromError(ZyteAPIError):
    """Raised when an invalid extract_from value is provided."""
    pass


class InvalidURLError(ZyteAPIError):
    """Raised when an invalid URL is provided."""
    pass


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
        if not api_key:
            raise ValueError("API key cannot be empty")
        self.api_key = api_key
        self.base_url = "https://api.zyte.com/v1/extract"
        self.timeout = timeout
        self.session = requests.Session()
        # Set default headers
        self.session.headers.update({
            "Content-Type": "application/json",
        })

    def _validate_url(self, url: str) -> None:
        """Validate URL format."""
        try:
            result = urlparse(url)
            if not all([result.scheme, result.netloc]):
                raise InvalidURLError(f"Invalid URL format: {url}")
            if result.scheme not in ("http", "https"):
                raise InvalidURLError(f"URL must use http or https scheme: {url}")
        except Exception as e:
            if isinstance(e, InvalidURLError):
                raise
            raise InvalidURLError(f"Invalid URL: {url}") from e

    def _make_request(self, payload: Dict[str, Any]) -> ZyteAPIResponse:
        url = payload.get('url', 'unknown')
        logger.info(f"Making request to {self.base_url} for URL: {url}")
        try:
            response = self.session.post(
                self.base_url,
                auth=(self.api_key, ""),
                json=payload,
                timeout=self.timeout
            )
            logger.info(f"Response status: {response.status_code}")
            response.raise_for_status()
            return ZyteAPIResponse(**response.json())
        except requests.exceptions.HTTPError as e:
            error_msg = f"HTTP error {response.status_code}"
            try:
                error_detail = response.json()
                error_msg += f": {error_detail}"
            except Exception:
                error_msg += f": {response.text[:200]}"
            logger.error(f"Request failed for URL {url}: {error_msg}")
            raise ZyteAPIError(error_msg) from e
        except requests.exceptions.RequestException as e:
            logger.error(f"Request exception for URL {url}: {str(e)}")
            raise ZyteAPIError(f"Request failed: {str(e)}") from e
        except Exception as e:
            logger.error(f"Unexpected error for URL {url}: {str(e)}")
            raise ZyteAPIError(f"Unexpected error: {str(e)}") from e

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

    def _extract_with_options(
        self,
        url: str,
        extract_type: str,
        options_key: str,
        extract_from: Optional[ExtractFrom],
        response_attr: str,
        response_model: BaseModel
    ) -> BaseModel:
        """Generic extraction method to reduce code duplication."""
        self._validate_url(url)
        payload: Dict[str, Any] = {
            "url": url,
            extract_type: True,
        }
        self._add_extract_from_option(payload, options_key, extract_from)
        response = self._make_request(payload)
        result = getattr(response, response_attr, None)
        return result or response_model()

    def extract_product(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ProductResponse:
        """Extract product data from a product page."""
        return self._extract_with_options(
            url, "product", "productOptions", extract_from, "product", ProductResponse
        )

    def extract_article(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ArticleResponse:
        """Extract article data from a news/blog page."""
        return self._extract_with_options(
            url, "article", "articleOptions", extract_from, "article", ArticleResponse
        )

    def extract_article_list(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> ArticleListResponse:
        """Extract article list from an index/listing page."""
        self._validate_url(url)
        payload: Dict[str, Any] = {
            "url": url,
            "articleList": True,
        }
        self._add_extract_from_option(payload, "articleListOptions", extract_from)
        response = self._make_request(payload)
        if response.articleList:
            articles = response.articleList.get("articles", [])
            try:
                return ArticleListResponse(
                    articles=[ArticleListItem(**a) for a in articles] if articles else None,
                    url=response.articleList.get("url")
                )
            except Exception as e:
                logger.warning(f"Error parsing article list: {e}")
                return ArticleListResponse()
        return ArticleListResponse()

    def extract_job_posting(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> JobPostingResponse:
        """Extract job posting data from a job listing page."""
        return self._extract_with_options(
            url, "jobPosting", "jobPostingOptions", extract_from, "jobPosting", JobPostingResponse
        )

    def extract_page_content(
        self,
        url: str,
        extract_from: Optional[ExtractFrom] = None
    ) -> PageContentResponse:
        """Extract clean page content from any web page."""
        return self._extract_with_options(
            url, "pageContent", "pageContentOptions", extract_from, "pageContent", PageContentResponse
        )

    def extract_html(self, url: str) -> HTMLResponse:
        """Extract raw static HTML from a page."""
        self._validate_url(url)
        payload = {
            "url": url,
            "httpResponseBody": True,
        }
        response = self._make_request(payload)
        if response.httpResponseBody:
            try:
                http_response_body = b64decode(response.httpResponseBody)
                html = http_response_body.decode("utf-8", errors="replace")
                return HTMLResponse(html=html)
            except Exception as e:
                logger.error(f"Error decoding HTML response: {e}")
                raise ZyteAPIError(f"Failed to decode HTML response: {str(e)}") from e
        return HTMLResponse(html="")

    def extract_browser_html(self, url: str) -> HTMLResponse:
        """Extract HTML after browser rendering (includes JavaScript execution)."""
        self._validate_url(url)
        payload = {
            "url": url,
            "browserHtml": True,
        }
        response = self._make_request(payload)
        return HTMLResponse(html=response.browserHtml or "")

mcp = FastMCP("zyte-mcp-server")
zyte_client: Optional[ZyteAPIClient] = None

def get_client() -> ZyteAPIClient:
    """Get or create the Zyte API client instance."""
    global zyte_client
    if zyte_client is None:
        _configure_logging()
        api_key = os.getenv("ZYTE_API_KEY")
        if not api_key:
            raise ZyteAPIError(
                "ZYTE_API_KEY environment variable is not set. "
                "Set it before starting the MCP server."
            )
        timeout_raw = os.getenv("ZYTE_TIMEOUT", "60")
        try:
            timeout = int(timeout_raw)
            if timeout <= 0:
                logger.warning(
                    "ZYTE_TIMEOUT must be positive (got %d); falling back to 60 seconds.",
                    timeout
                )
                timeout = 60
            elif timeout > 300:  # 5 minutes max
                logger.warning(
                    "ZYTE_TIMEOUT is very large (%d seconds); consider using a value <= 300.",
                    timeout
                )
        except ValueError:
            logger.warning(
                "Invalid ZYTE_TIMEOUT value '%s'; falling back to 60 seconds.",
                timeout_raw
            )
            timeout = 60
        zyte_client = ZyteAPIClient(api_key, timeout=timeout)
    return zyte_client


def _parse_extract_from(extract_from: Optional[str]) -> Optional[ExtractFrom]:
    """Parse and validate extract_from parameter."""
    if not extract_from:
        return None
    try:
        return ExtractFrom(extract_from)
    except ValueError:
        valid_options = [e.value for e in ExtractFrom]
        raise InvalidExtractFromError(
            f"Invalid extract_from value: {extract_from}. "
            f"Valid options are: {', '.join(valid_options)}"
        )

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
    try:
        ef = _parse_extract_from(extract_from)
        response = get_client().extract_product(url, extract_from=ef)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError, InvalidExtractFromError) as e:
        logger.error(f"Error in extract_product: {e}")
        raise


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
    try:
        ef = _parse_extract_from(extract_from)
        response = get_client().extract_article(url, extract_from=ef)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError, InvalidExtractFromError) as e:
        logger.error(f"Error in extract_article: {e}")
        raise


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
    try:
        ef = _parse_extract_from(extract_from)
        response = get_client().extract_article_list(url, extract_from=ef)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError, InvalidExtractFromError) as e:
        logger.error(f"Error in extract_article_list: {e}")
        raise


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
    try:
        ef = _parse_extract_from(extract_from)
        response = get_client().extract_job_posting(url, extract_from=ef)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError, InvalidExtractFromError) as e:
        logger.error(f"Error in extract_job_posting: {e}")
        raise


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
    try:
        ef = _parse_extract_from(extract_from)
        response = get_client().extract_page_content(url, extract_from=ef)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError, InvalidExtractFromError) as e:
        logger.error(f"Error in extract_page_content: {e}")
        raise


@mcp.tool
def extract_html(url: str) -> dict:
    """
    Extracts the raw static HTML content of a page from a given URL.
    Use this for simple websites or when you need the source code before JavaScript runs.
    This is faster and cheaper than browser rendering.
    """
    try:
        response = get_client().extract_html(url)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError) as e:
        logger.error(f"Error in extract_html: {e}")
        raise


@mcp.tool
def extract_html_with_browser(url: str) -> dict:
    """
    Extracts the HTML content of a page after it has been fully rendered in a web browser,
    including content generated by JavaScript. Use this for dynamic, complex websites
    that rely heavily on client-side rendering.
    """
    try:
        response = get_client().extract_browser_html(url)
        return response.model_dump()
    except (ZyteAPIError, InvalidURLError) as e:
        logger.error(f"Error in extract_html_with_browser: {e}")
        raise

def main():
    _configure_logging()
    mcp.run()

if __name__ == "__main__":
    main()
