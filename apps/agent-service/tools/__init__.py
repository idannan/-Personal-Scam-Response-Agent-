"""External tool adapters for the PULIH agent service."""

from .ocr_vision_tool import OCRResponse, ocr_vision_tool, prepare_image

__all__ = ["OCRResponse", "ocr_vision_tool", "prepare_image"]
