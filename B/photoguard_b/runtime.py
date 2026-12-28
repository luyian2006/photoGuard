"""Select the same B implementation for both C and the standalone worker."""
import os
from pathlib import Path

from .service import TextService


def _linear_model():
    default = Path(__file__).resolve().parents[1] / "pretrained/linear-009.json.gz"
    return os.environ.get("PHOTOGUARD_B_LINEAR_MODEL", default)


def configured_service(*, with_strength=False):
    model = _linear_model()
    if not model or os.environ.get("PHOTOGUARD_B_CONTEXT") == "v2":
        return TextService()
    mode = os.environ.get("PHOTOGUARD_B_CONTEXT", "7")
    if mode == "7":
        from .inline import InlineService
        profile = os.getenv("PHOTOGUARD_B_PROFILE", "049D")
        if profile == "017":
            return InlineService(model)
        if profile == "035D":
            from .review035 import enhance
        elif profile in ("044D","045D","049D"):
            from .review044 import enhance
        else:
            raise ValueError("Unknown PHOTOGUARD_B_PROFILE")

        class ReviewService(InlineService):
            def detect_bgr(self, bgr, *, sensitive_only=True):
                result = super().detect_bgr(bgr, sensitive_only=sensitive_only)
                if sensitive_only:
                    original = {d["id"]:d["bbox"] for d in result["display"]["detections"]}
                    if profile == "035D":
                        result["display"] = enhance(result)
                    elif profile == "049D" and with_strength:
                        from .review044 import review_with_picks
                        from .strength049 import catalog_for
                        evidence = {}
                        reviewed, _ = review_with_picks(result, bgr, scoped=True, bounded=True,
                                                        evidence=evidence)
                        result["text_strength"] = catalog_for(result, reviewed["detections"], **evidence)
                        result["display"] = reviewed
                    elif profile == "049D":
                        result["display"] = enhance(result, bgr, scoped=True, bounded=True)
                    else:
                        result["display"] = enhance(result, bgr, ranked=profile == "045D")
                    for row in result["regions"]:
                        # 017 may have verified a narrower inline span.
                        row["_core"] = original.get(row["id"], row["bbox"])
                return result

        return ReviewService(model)
    elif mode == "6":
        from .prose import ProseService
        return ProseService(model)
    elif mode == "5":
        from .form_context import FormContextService
        return FormContextService(model)
    elif mode == "4":
        from .local_mask import LocalDisplayService
        return LocalDisplayService(model)
    elif mode == "3":
        from .fields import FieldClassifier
        return TextService(classify=FieldClassifier(model))
    elif mode == "2":
        from .forms import FormClassifier
        return TextService(classify=FormClassifier(model))
    elif mode == "1":
        from .context import ContextClassifier
        return TextService(classify=ContextClassifier(model))
    elif mode in ("", "0"):
        from .enhanced import EnhancedClassifier
        return TextService(classify=EnhancedClassifier(model))
    else:
        raise ValueError("PHOTOGUARD_B_CONTEXT must be v2 or 0 through 7")
