import asyncio
from langchain_community.document_loaders import AsyncHtmlLoader
from langchain_community.utils.user_agent import get_user_agent
from typing import List



default_header_template = {
    "User-Agent": get_user_agent(),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*"
    ";q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
    "Referer": "https://www.google.com/",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
}

async def fetch_and_webpages(urls: List[str]) -> List:
    '''
    Returns: 
    [Document(
        metadata={'source': 'https://www.sample.com/','title': "Sample HTML Page",'description': 'Sample HTML Page for testing.', 'language': 'en-US'},
        page_content= 'HTML PAGE CONTENT'
        )
    ]
    Can access with test[0].page_content
    '''
    # 1. Load the HTML content using AsyncHtmlLoader
    loader = AsyncHtmlLoader(urls)
    docs = await loader.aload()
    return docs

def standard_dl(url):
    import requests

    headers = default_header_template

    # Fetch the content
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.text

def download_page(url: str):
    # result = asyncio.run(fetch_and_webpages([url]))
    # print(dir(result))
    # return result[0].page_content
    return standard_dl(url)


def alt_downloader(url):
    import requests
    
    """Fetch the HTML content from a URL."""
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
    response = requests.get(url, headers=headers)
    response.raise_for_status()
    return response.text