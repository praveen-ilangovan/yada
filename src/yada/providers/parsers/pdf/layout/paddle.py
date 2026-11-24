"""PP-DocLayoutV3 through PaddleOCR: the production layout model (frozen architecture, §4.2).

- **Model:** Hugging Face ``PaddlePaddle/PP-DocLayoutV3`` at a pinned revision, loaded from a
  local directory only; it is never fetched implicitly. ``download_model`` fetches it.
- **Settings:** the layout settings of PaddleX's ``PaddleOCR-VL-1.6`` pipeline, as validated
  in research ("vl"), fixed here rather than read from the installed PaddleX.
- **Runtime:** CPU, with paddlepaddle 3.3.1, paddleocr 3.7.0 and paddlex 3.7.2 (the
  ``layout`` extra: ``uv sync --extra layout``).

PaddleX reads image arrays as BGR (OpenCV order), as it did from the research's PNG files,
so RGB pages are reversed before inference: the model sees exactly the research's pixels.
"""

import importlib.metadata
import os
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np

from yada.exceptions import YadaException
from yada.providers.parsers.pdf.layout.detector import DetectedRegion, Image
from yada.providers.parsers.pdf.layout.models import LayoutModelInfo
from yada.settings import Settings

MODEL_NAME = "PP-DocLayoutV3"
REPOSITORY = "PaddlePaddle/PP-DocLayoutV3"
REVISION = "241f8bdfc77a7c7bee915a5057aaee58c235a8d3"
MODEL_FILES = ("inference.json", "inference.pdiparams", "inference.yml")

_UNION, _LARGE = "union", "large"
SETTINGS: dict[str, object] = {
    "threshold": 0.3,
    "layout_nms": True,
    "layout_unclip_ratio": [1.0, 1.0],
    # per class id: how overlapping boxes of one class are merged (PaddleOCR-VL-1.6.yaml)
    "layout_merge_bboxes_mode": {
        class_id: _LARGE if class_id in (3, 5, 6, 15, 17) else _UNION for class_id in range(25)
    },
}
_RUNTIME_PACKAGES = ("paddlepaddle", "paddleocr", "paddlex")


class LayoutUnavailableError(YadaException):
    """The layout model cannot run: its runtime (the ``layout`` extra) or its weights are missing."""


@contextmanager
def without_ccache_warning() -> Iterator[None]:
    """Silence Paddle's "No ccache found" warning, and nothing else, while the model loads.

    Paddle warns that ccache (a C++ compiler cache) is missing whenever it sets up its extension
    tooling: it concerns building Paddle extensions, which YADA never does. Only a ``UserWarning``
    from ``paddle.utils.cpp_extension.extension_utils`` starting "No ccache found" is ignored; every
    other warning is shown as usual, and the filters are restored afterwards.
    """
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"No ccache found",
            category=UserWarning,
            module=r"paddle\.utils\.cpp_extension\.extension_utils",
        )
        yield


def model_directory(settings: Settings) -> Path:
    """Where the pinned model lives: ``<data_dir>/models/PP-DocLayoutV3/<revision>``."""
    return settings.data_dir / "models" / MODEL_NAME / REVISION


def download_model(directory: Path) -> Path:
    """Fetch the pinned model revision into ``directory`` (about 132 MB) and return it."""
    # Hugging Face's Xet transport stalled indefinitely in testing; plain HTTPS downloads resume
    # after interruptions. An explicit HF_HUB_DISABLE_XET setting is respected.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    try:
        from huggingface_hub import snapshot_download
    except ImportError as error:
        raise LayoutUnavailableError("the layout runtime is not installed: uv sync --extra layout") from error
    return Path(snapshot_download(REPOSITORY, revision=REVISION, local_dir=directory, allow_patterns=list(MODEL_FILES)))


class PPDocLayoutV3:
    """The PP-DocLayoutV3 layout model, loaded once and used for every page."""

    def __init__(self, directory: Path) -> None:
        missing = [name for name in MODEL_FILES if not (directory / name).is_file()]
        if missing:
            raise LayoutUnavailableError(
                f"{MODEL_NAME} {REVISION[:8]} is not in {directory} (missing {', '.join(missing)}); "
                "fetch it with yada.providers.parsers.pdf.layout.download_model"
            )
        # PaddleX otherwise checks its model hosts over the network whenever it is imported.
        os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
        try:
            from paddleocr import LayoutDetection
        except ImportError as error:
            raise LayoutUnavailableError("the layout runtime is not installed: uv sync --extra layout") from error
        with without_ccache_warning():
            self._model = LayoutDetection(model_name=MODEL_NAME, model_dir=str(directory), device="cpu")
        self._info = LayoutModelInfo(
            name=MODEL_NAME,
            revision=REVISION,
            settings=SETTINGS,
            runtime={package: importlib.metadata.version(package) for package in _RUNTIME_PACKAGES},
        )

    @property
    def info(self) -> LayoutModelInfo:
        return self._info

    def detect(self, image: Image) -> list[DetectedRegion]:
        bgr = np.ascontiguousarray(image[:, :, ::-1])
        (result,) = list(self._model.predict(bgr, batch_size=1, **SETTINGS))
        return [_region(box) for box in result["boxes"]]


def _region(box: dict[str, Any]) -> DetectedRegion:
    x0, y0, x1, y1 = (float(value) for value in box["coordinate"])
    order = box.get("order")
    return DetectedRegion(
        class_id=int(box["cls_id"]),
        label=str(box["label"]),
        score=float(box["score"]),
        box=(x0, y0, x1, y1),
        order=None if order is None else int(order),
    )
