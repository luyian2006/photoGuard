"""Verify local PP-OCRv5 mobile models on a synthetic image."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["PADDLE_PDX_CACHE_HOME"] = str(ROOT / "models" / "paddlex")
os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"] = "True"

from PIL import Image, ImageDraw, ImageFont
from paddleocr import PaddleOCR


def main():
    models = ROOT / "models" / "paddlex" / "official_models"
    output = ROOT / "outputs" / "model_smoke"
    output.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1100, 320), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 36)
    expected = ["PhotoGuard OCR test", "Email: demo@example.com", "测试文字识别"]
    for y, text in zip((30, 110, 190), expected):
        draw.text((30, y), text, font=font, fill="black")
    image.save(output / "input.png")
    ocr = PaddleOCR(
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_detection_model_dir=str(models / "PP-OCRv5_mobile_det"),
        text_recognition_model_name="PP-OCRv5_mobile_rec",
        text_recognition_model_dir=str(models / "PP-OCRv5_mobile_rec"),
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
        device="cpu",
        enable_mkldnn=False,
    )
    results = list(ocr.predict(str(output / "input.png")))
    texts = []
    for result in results:
        result.save_to_json(str(output))
        texts.extend(result["rec_texts"])
    print("Recognized:", texts)
    assert any("demo@example.com" in text for text in texts), texts
    assert any("测试文字识别" in text for text in texts), texts
    print("LOCAL_INFERENCE_OK")


if __name__ == "__main__":
    main()
