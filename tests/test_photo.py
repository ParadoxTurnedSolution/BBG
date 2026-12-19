"""Photos: opened like a one-frame video, selected the same way, saved as a
see-through PNG or a JPEG on a background."""

import cv2
import numpy as np
import pytest
from PIL import Image

from bbg.export import check_format, export
from bbg.project import Project
from bbg.selection import Selection
from bbg.tracking import Tracker, plan
from bbg.video.image import ImageReader, is_photo, open_media
from bbg.video.reader import VideoReader


@pytest.fixture
def photo(clip, tmp_path):
    """Frame 1 of the synthetic clip as a JPEG, with its ground-truth ball mask."""
    with VideoReader(str(clip[0])) as r:
        rgb = r.frame(0)
    path = tmp_path / "photo.jpg"
    Image.fromarray(rgb).save(path, quality=95)
    gt = cv2.imread(str(clip[1] / "ball" / "000000.png"), cv2.IMREAD_GRAYSCALE)
    return path, gt


def test_reader(photo, tmp_path):
    path, _ = photo
    assert is_photo(path) and is_photo("x.HEIC") and not is_photo("x.mp4")
    with open_media(path) as r:
        assert isinstance(r, ImageReader)
        assert r.info.n_frames == 1 and r.info.codec == "image" and r.n_frames == 1
        assert r.frame(0).shape == (r.info.height, r.info.width, 3)
        assert r.frame(0, size=(320, 180)).shape == (180, 320, 3)
        assert [i for i, _ in r.iter_frames(0, 0)] == [0] and list(r.iter_frames(1, 5)) == []
    # A phone photo taken sideways: stored landscape, EXIF says turn it.
    img = Image.new("RGB", (40, 20), (255, 0, 0))
    exif = img.getexif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise to display
    img.save(tmp_path / "turned.jpg", exif=exif)
    with ImageReader(str(tmp_path / "turned.jpg")) as r:
        assert (r.info.width, r.info.height) == (20, 40)
    with pytest.raises(ValueError):
        ImageReader(str(tmp_path / "missing.jpg"))


def test_select_and_save(photo, backend, tmp_path):
    path, gt = photo
    p = Project.create(tmp_path / "photo.bbg", path)
    p.backend = "synthetic"
    assert p.is_photo
    sel = Selection(p, backend)
    sel.find(0, "ball")
    sel.close()
    assert len(p.objects) == 1
    Tracker(p, backend).run()  # nothing, or one frame: either way, quick and harmless
    assert plan(p) == []

    out = tmp_path / "cut.png"
    rep = export(p, str(out), "png")
    assert rep.frames == 1 and not rep.warnings
    rgba = cv2.imread(str(out), cv2.IMREAD_UNCHANGED)
    assert rgba.shape[2] == 4
    a, g = rgba[..., 3] > 127, gt > 127
    assert (a & g).sum() / (a | g).sum() > 0.9  # the ball, and only the ball

    with pytest.raises(ValueError):
        check_format(p, "jpg")  # JPEG needs a background
    with pytest.raises(ValueError):
        check_format(p, "h264")
    p.background.mode = "colour"
    p.background.colour = (0, 177, 64)
    out = tmp_path / "on green.jpg"
    export(p, str(out), "jpg")
    bgr = cv2.imread(str(out))
    corner = bgr[5, 5].astype(int)
    assert abs(corner[1] - 177) < 12 and corner[2] < 20  # green where the background was


def test_iphone_heic(tmp_path):
    pillow_heif = pytest.importorskip("pillow_heif")
    img = Image.new("RGB", (64, 48), (10, 200, 30))
    pillow_heif.from_pillow(img).save(str(tmp_path / "IMG_0001.HEIC"), quality=90)
    with open_media(tmp_path / "IMG_0001.HEIC") as r:
        assert isinstance(r, ImageReader) and (r.info.width, r.info.height) == (64, 48)
        assert np.abs(r.frame(0)[20, 20].astype(int) - (10, 200, 30)).max() < 12
