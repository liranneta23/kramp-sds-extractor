from sds_extractor.pdf_reader import is_white


def test_white_in_gray_rgb_and_cmyk():
    assert is_white((1,)) and is_white((1.0, 1.0, 1.0)) and is_white((0, 0, 0, 0)) and is_white(1)


def test_other_colors_are_not_white():
    assert not is_white((0.0, 0.0, 0.0))
    assert not is_white((1.0, 1.0, 0.5))
    assert not is_white((0, 0, 0, 1))
    assert not is_white(None)
