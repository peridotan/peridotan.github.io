#!/usr/bin/env python3
"""Check all links in the portal without dependencies; never modify remote sites."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
import os
import time

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            if href:
                self.urls.append(href)

def load_urls(path):
    parser = Links()
    parser.feed(path.read_text(encoding='utf-8'))
    if not parser.urls or len(set(parser.urls)) != len(parser.urls):
        raise ValueError('No links or duplicate links')
    for url in parser.urls:
        if urlsplit(url).scheme != 'https' or not urlsplit(url).hostname:
            raise ValueError(f'Invalid HTTPS link: {url}')
    return parser.urls

def check(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent':'peridotan-portal-link-check/1.0','Accept':'text/html,*/*;q=0.8'}), timeout=15) as response:
                code = response.status
                if 200 <= code < 300 and urlsplit(response.geturl()).scheme == 'https':
                    return url, f'OK ({code})', True
                return url, f'UNVERIFIED ({code} or non-HTTPS redirect)', False
        except HTTPError as error:
            if error.code in (404,410):
                return url, f'NOT FOUND ({error.code})', False
            result = f'UNVERIFIED (HTTP {error.code})'
        except (URLError, TimeoutError, OSError) as error:
            result = f'UNVERIFIED ({type(error).__name__})'
        if attempt < 2:
            time.sleep(2 ** attempt)
    return url, result, False

def main():
    urls = load_urls(Path(__file__).resolve().parents[1] / 'index.html')
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(check, urls))
    passed = sum(ok for _,_,ok in results)
    lines = [f'## Portal link check: {passed}/{len(results)} OK', '', '| URL | Result |', '| --- | --- |']
    lines.extend(f'| {url} | {status} |' for url,status,_ in results)
    summary = '\n'.join(lines)+'\n'
    print(summary)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
            output.write(summary)
    return 0 if passed == len(results) else 1

if __name__ == '__main__':
    raise SystemExit(main())
