"""Model identifiers and their required execution devices."""

SPLEETER_MODEL = "spleeter-2stems"
UVR_MODEL = "xlance-msr"
UVR_VOCALS_MODEL = "xlance-msr-vocals"
UVR_MODELS = (UVR_MODEL, UVR_VOCALS_MODEL)
SPLEETER_MODELS = (SPLEETER_MODEL,)

DEFAULT_MODEL = SPLEETER_MODEL
DEFAULT_DEVICE = "cpu"
DEVICES = ("auto", "cpu", "cuda")


def required_device(model: str) -> str | None:
    """Return the locked device for AI models that require a fixed backend."""
    if model in SPLEETER_MODELS:
        return "cpu"
    if model in UVR_MODELS:
        return "cuda"
    return None


def force_device(model: str, device: str | None = None) -> str:
    """Coerce a requested device to the model's required CPU/GPU backend."""
    if device is None:
        device = DEFAULT_DEVICE
    if device not in DEVICES:
        raise ValueError("Unsupported device.")
    required = required_device(model)
    return required or device
