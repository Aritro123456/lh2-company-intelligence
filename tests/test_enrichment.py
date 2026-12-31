from app import enrichment


def test_article_matches_website(monkeypatch):
    def query(**params):
        if "list" in params:
            return {"search": [{"title": "Python"}, {"title": "Python (language)"}]}
        title = params["titles"]
        host = "python.org" if title.endswith("(language)") else "other.org"
        return {"pages": {"1": {
            "fullurl": "https://en.wikipedia.org/wiki/Python",
            "extract": title,
            "extlinks": [{"*": f"https://{host}/"}],
        }}}

    monkeypatch.setattr(enrichment, "wikipedia_query", query)
    assert enrichment.wikipedia("Python", "www.python.org")["title"] == "Python (language)"
    assert enrichment.wikipedia("Python", "unknown.org") is None
