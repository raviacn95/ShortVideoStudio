from studio.qa.caption_seo import caption_templated


def test_stock_cta_after_the_title_fails() -> None:
    title = "How the Sensex break was reported"
    found = caption_templated(title, f"{title}. Try it free now.")
    assert found["templated"] is True


def test_hook_plus_story_passes() -> None:
    title = "How the Sensex break was reported"
    found = caption_templated(title, f"{title}\nSmall investors were stuck.\n#Sensex1992")
    assert found["templated"] is False
    assert found["duplicate"] is False
