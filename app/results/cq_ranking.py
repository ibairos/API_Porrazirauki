from selectolax.lexbor import LexborHTMLParser

from app.results.web import read

CQ_RANKING = "https://cqranking.com/men/asp/gen/"


def cq_page(link: str, form: dict = None) -> LexborHTMLParser:
    response = read(CQ_RANKING + link, form=form)
    response.encoding = "cp1252"  # what it is; it says iso-8859-1
    return LexborHTMLParser(response.text)
