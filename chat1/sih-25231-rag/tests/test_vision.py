import base64
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from api.app.ingestion import vision


def test_cloud_vision_is_disabled_without_both_opt_ins(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Do not load the cloud client or read image bytes when vision is off."""
    monkeypatch.setattr(
        vision,
        "settings",
        SimpleNamespace(vision_mode="cloud", vision_allow_upload=False),
    )
    image_path = tmp_path / "diagram.png"
    image_path.write_bytes(b"image bytes")

    assert vision.describe_image(image_path) is None


def test_cloud_vision_sends_image_only_after_explicit_configuration(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Use the configured vision endpoint and close the client after captioning."""
    image_path = tmp_path / "diagram.png"
    image_bytes = b"small png fixture"
    image_path.write_bytes(image_bytes)
    captured: dict[str, Any] = {}

    class FakeOpenAI:
        """Record one completion request without network access."""

        def __init__(self, **options: Any) -> None:
            captured["client_options"] = options

        def chat_completions_create(self, **options: Any) -> Any:
            return options

        def close(self) -> None:
            captured["closed"] = True

    class FakeCompletions:
        """Expose the SDK call shape used by the vision adapter."""

        def create(self, **options: Any) -> Any:
            captured["request"] = options
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="A two-axis chart.")
                    )
                ]
            )

    class FakeClient(FakeOpenAI):
        """Provide the nested chat completion namespace."""

        def __init__(self, **options: Any) -> None:
            super().__init__(**options)
            self.chat = SimpleNamespace(completions=FakeCompletions())

    monkeypatch.setattr(
        vision,
        "settings",
        SimpleNamespace(
            vision_mode="cloud",
            vision_allow_upload=True,
            vision_max_image_bytes=1024,
            vision_api_key="test-key",
            vision_base_url="https://vision.example/v1",
            vision_model="test-vision-model",
        ),
    )
    monkeypatch.setitem(sys.modules, "openai", SimpleNamespace(OpenAI=FakeClient))

    caption = vision.describe_image(image_path)

    assert caption == "A two-axis chart."
    assert captured["client_options"]["api_key"] == "test-key"
    assert captured["client_options"]["base_url"] == "https://vision.example/v1"
    image_url = captured["request"]["messages"][1]["content"][1]["image_url"]["url"]
    assert image_url.endswith(base64.b64encode(image_bytes).decode("ascii"))
    assert captured["closed"] is True


def test_cloud_vision_rejects_images_above_configured_memory_bound(
    tmp_path: Path, monkeypatch: Any
) -> None:
    """Check the image-size bound before reading or transmitting the image."""
    monkeypatch.setattr(
        vision,
        "settings",
        SimpleNamespace(
            vision_mode="cloud",
            vision_allow_upload=True,
            vision_max_image_bytes=2,
        ),
    )
    image_path = tmp_path / "large.png"
    image_path.write_bytes(b"three bytes")

    with pytest.raises(ValueError, match="VISION_MAX_IMAGE_MB"):
        vision.describe_image(image_path)
