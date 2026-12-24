from selectolax.lexbor import LexborHTMLParser

from app.results.web import read

CQ_RANKING = "https://cqranking.com/men/asp/gen/"


def cq_page(link: str) -> LexborHTMLParser:
    response = read(CQ_RANKING + link)
    response.encoding = "cp1252"  # what it is; it says iso-8859-1
    return LexborHTMLParser(response.text)
