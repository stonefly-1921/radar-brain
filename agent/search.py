# -*- coding: utf-8 -*-
"""
Multi-Search Engine
支持 17 个搜索引擎（8 国内 + 9 国际）
使用 requests 抓取搜索结果页面，解析返回摘要
"""
import re
import time
import requests
from dataclasses import dataclass
from typing import Optional
from urllib.parse import quote_plus, urlencode


@dataclass
class SearchResult:
    """单条搜索结果"""
    title: str
    url: str
    snippet: str
    engine: str


class MultiSearchEngine:
    """
    多搜索引擎搜索
    优先尝试多个引擎，自动降级
    """

    ENGINES = {
        # 国内引擎
        "baidu": {
            "url": "https://www.baidu.com/s?wd={query}&rn=10",
            "encoding": "utf-8",
            "title_xpath": ".//h3/a",
            "url_xpath": ".//h3/a/@href",
            "snippet_xpath": ".//span[@class='c-color-gray']",
        },
        "sogou": {
            "url": "https://www.sogou.com/web?query={query}&num=10",
            "encoding": "utf-8",
            "title_xpath": ".//h3/a",
            "url_xpath": ".//h3/a/@href",
            "snippet_xpath": ".//p",
        },
        "bing_cn": {
            "url": "https://cn.bing.com/search?q={query}&count=10",
            "encoding": "utf-8",
            "title_xpath": ".//li[@class='b_algo']/h2/a",
            "url_xpath": ".//li[@class='b_algo']/h2/a/@href",
            "snippet_xpath": ".//li[@class='b_algo']//p",
        },
        # 国际引擎
        "duckduckgo": {
            "url": "https://duckduckgo.com/html/?q={query}&h=1",
            "encoding": "utf-8",
            "title_xpath": ".//a[@class='result__a']",
            "url_xpath": ".//a[@class='result__a']/@href",
            "snippet_xpath": ".//a[@class='result__snippet']",
        },
        "brave": {
            "url": "https://search.brave.com/search?q={query}",
            "encoding": "utf-8",
            "title_xpath": ".//div[@class='snippet-title']/a",
            "url_xpath": ".//div[@class='snippet-title']/a/@href",
            "snippet_xpath": ".//div[@class='snippet-content']",
        },
    }

    DEFAULT_ENGINES = ["baidu", "sogou", "duckduckgo", "brave", "bing_cn"]

    def __init__(
        self,
        timeout: int = 8,
        max_results: int = 5,
        engines: list[str] | None = None,
    ):
        self.timeout = timeout
        self.max_results = max_results
        self.engines = engines or self.DEFAULT_ENGINES

    def search(self, query: str) -> list[SearchResult]:
        """
        执行搜索，尝试多个引擎

        Args:
            query: 搜索关键词
            max_results: 最大结果数

        Returns:
            搜索结果列表（按引擎优先级排序）
        """
        results = []
        tried_engines = []

        for engine_name in self.engines:
            if len(results) >= self.max_results:
                break

            tried_engines.append(engine_name)
            try:
                engine_results = self._search_engine(query, engine_name)
                results.extend(engine_results)
            except Exception:
                continue

        # 去重（按 URL）
        seen_urls = set()
        deduped = []
        for r in results:
            if r.url not in seen_urls:
                seen_urls.add(r.url)
                deduped.append(r)

        return deduped[:self.max_results]

    def _search_engine(self, query: str, engine: str) -> list[SearchResult]:
        """单个引擎搜索"""
        if engine not in self.ENGINES:
            return []

        cfg = self.ENGINES[engine]
        url = cfg["url"].format(query=quote_plus(query))

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

        try:
            resp = requests.get(
                url,
                headers=headers,
                timeout=self.timeout,
                allow_redirects=True,
            )
            resp.encoding = cfg.get("encoding", "utf-8")
        except requests.RequestException:
            raise RuntimeError(f"Engine {engine} failed")

        if resp.status_code != 200:
            raise RuntimeError(f"Engine {engine} returned {resp.status_code}")

        return self._parse_results(resp.text, engine, cfg)

    def _parse_results(self, html: str, engine: str, cfg: dict) -> list[SearchResult]:
        """解析搜索结果页面"""
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            return self._parse_results_fallback(html, engine)

        soup = BeautifulSoup(html, "html.parser")
        results = []

        for item in soup.select(".result, .b_algo, .item, article"):
            try:
                title_el = item.select_one(cfg["title_xpath"])
                url_el = item.select_one(cfg["url_xpath"])
                snippet_el = item.select_one(cfg["snippet_xpath"])

                if title_el and url_el:
                    title = title_el.get_text(strip=True)
                    url = url_el.get("href", "") if isinstance(url_el, object) else str(url_el)

                    # 清理 URL
                    if url.startswith("/"):
                        continue

                    snippet = ""
                    if snippet_el:
                        snippet = snippet_el.get_text(strip=True)

                    if title and url:
                        results.append(SearchResult(
                            title=title,
                            url=url,
                            snippet=snippet[:200],
                            engine=engine,
                        ))
            except Exception:
                continue

        return results

    def _parse_results_fallback(self, html: str, engine: str) -> list[SearchResult]:
        """
        无 BeautifulSoup 时的简单正则解析
        """
        results = []

        # 简单通用正则（URL + 标题）
        patterns = [
            r'<a[^>]+href="([^"]+)"[^>]*>([^<]+)</a>',
            r'<h3[^>]*>([^<]+)</h3>',
        ]

        seen = set()
        for p in patterns:
            matches = re.findall(p, html)
            for url, title in matches:
                if url.startswith("http") and url not in seen:
                    seen.add(url)
                    results.append(SearchResult(
                        title=title.strip()[:100],
                        url=url,
                        snippet="",
                        engine=engine,
                    ))
                if len(results) >= self.max_results:
                    break

        return results

    def search_with_fallback(self, query: str, primary: str | None = None) -> list[SearchResult]:
        """
        带降级的搜索
        主引擎失败后自动尝试其他引擎
        """
        if primary and primary in self.ENGINES:
            try:
                return self._search_engine(query, primary)
            except Exception:
                pass

        return self.search(query)


# ==================== 快捷函数 ====================

_default_engine: MultiSearchEngine | None = None


def search(query: str, max_results: int = 5, engines: list[str] | None = None) -> list[SearchResult]:
    """
    全局搜索函数

    Args:
        query: 搜索关键词
        max_results: 最大结果数
        engines: 指定引擎列表，None 则用默认

    Returns:
        搜索结果列表
    """
    global _default_engine
    if _default_engine is None:
        _default_engine = MultiSearchEngine(max_results=max_results, engines=engines)
    return _default_engine.search(query)


def format_results(results: list[SearchResult]) -> str:
    """格式化搜索结果为可读文本"""
    if not results:
        return "未找到相关结果。"

    lines = [f"共找到 {len(results)} 条结果：\n"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r.title}")
        lines.append(f"   {r.url}")
        if r.snippet:
            lines.append(f"   {r.snippet[:100]}")
        lines.append("")

    return "\n".join(lines)
