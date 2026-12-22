import math
import copy
from pathlib import Path

VERSION = "1.0"

CAPABILITIES = {
    "schema_version": VERSION,
    "component": "emerald_face_studio",
    "implementation_status": "CONTRACT_ONLY",
    "operations": {
        "restore": {
            "models": ["gfpgan_v14", "codeformer"],
            "devices": ["auto", "cpu", "cuda"],
            "precision": ["fp32"],
            "default_model": "gfpgan_v14",
            "default_device": "auto",
            "default_strength": 100,
            "codeformer_default_fidelity": 1.0,
            "runtime": "indrema",
            "requires_prompt": False
        },
        "swap": {
            "models": ["inswapper_128"],
            "devices": ["cpu"],
            "default_strength": 100,
            "runtime": "face_cpu",
            "requires_prompt": False,
            "face_policy": "single_face"
        },
        "faceid": {
            "models": ["ip_adapter_faceid_plus_v2"],
            "runtime": "indrema",
            "resolution": [512, 512],
            "requires_prompt": True,
            "faceid_weight": 0.8,
            "lora_weight": 0.6
        },
        "hybrid": {
            "models": [
                "ip_adapter_faceid_plus_v2",
                "inswapper_128"
            ],
            "runtime": "indrema_then_face_cpu",
            "resolution": [512, 512],
            "requires_prompt": True,
            "faceid_weight": 0.8,
            "lora_weight": 0.6,
            "default_strength": 100
        }
    },
    "input_formats": ["PNG", "JPEG", "WEBP"],
    "output_format": "PNG",
    "preserve_original": True,
    "execution_available": False
}

class ContractError(ValueError):

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code

def require(condition, code, message):

    if not condition:
        raise ContractError(code, message)

def capabilities():
    return copy.deepcopy(CAPABILITIES)

def fields(value, allowed):

    require(
        isinstance(value, dict),
        "INVALID_TYPE",
        "Object required"
    )

    unknown = set(value) - set(allowed)

    require(
        not unknown,
        "UNKNOWN_FIELD",
        f"Unknown fields: {sorted(unknown)}"
    )

def number(value, low, high, name):

    require(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and low <= value <= high
        and math.isfinite(value),
        "INVALID_RANGE",
        f"{name} must be between {low} and {high}"
    )

    return value

def integer(value, low, high, name):

    require(
        type(value) is int,
        "INVALID_TYPE",
        f"{name} must be integer"
    )

    return number(value, low, high, name)

def choice(value, allowed, name):

    require(
        value in allowed,
        "INVALID_OPTION",
        f"Unsupported {name}: {value}"
    )

    return value

def image_path(value, name):

    require(
        isinstance(value, str)
        and bool(value.strip()),
        "INVALID_PATH",
        f"{name} required"
    )

    path = Path(value)

    require(
        path.is_absolute(),
        "INVALID_PATH",
        f"{name} must be absolute"
    )

    require(
        path.is_file(),
        "INPUT_NOT_FOUND",
        f"{name} not found"
    )

    require(
        path.suffix.lower() in (
            ".png", ".jpg", ".jpeg", ".webp"
        ),
        "INVALID_FORMAT",
        f"{name} format unsupported"
    )

    return str(path.resolve())

def output_path(value):

    require(
        isinstance(value, str)
        and bool(value.strip()),
        "INVALID_PATH",
        "Output directory required"
    )

    path = Path(value)

    require(
        path.is_absolute(),
        "INVALID_PATH",
        "Output directory must be absolute"
    )

    require(
        not path.exists(),
        "OUTPUT_EXISTS",
        "Output directory already exists"
    )

    return str(path.resolve())

def validate(request):

    fields(request, (
        "schema_version",
        "operation",
        "inputs",
        "settings",
        "output_dir"
    ))

    require(
        request.get("schema_version") == VERSION,
        "INVALID_VERSION",
        "Unsupported schema version"
    )

    operation = choice(
        request.get("operation"),
        tuple(CAPABILITIES["operations"]),
        "operation"
    )

    inputs = request.get("inputs", {})
    settings = request.get("settings", {})

    result = {
        "schema_version": VERSION,
        "operation": operation,
        "inputs": {},
        "settings": {},
        "output_dir": output_path(
            request.get("output_dir")
        )
    }

    normalized = result["settings"]

    if operation == "restore":

        fields(inputs, ("image",))

        fields(settings, (
            "model",
            "device",
            "strength",
            "fidelity",
            "precision"
        ))

        result["inputs"]["image"] = image_path(
            inputs.get("image"), "image"
        )

        model = choice(
            settings.get("model", "gfpgan_v14"),
            ("gfpgan_v14", "codeformer"),
            "restoration model"
        )

        normalized.update({
            "model": model,
            "device": choice(
                settings.get("device", "auto"),
                ("auto", "cpu", "cuda"),
                "device"
            ),
            "strength": number(
                settings.get("strength", 100),
                0, 100, "strength"
            ),
            "precision": choice(
                settings.get("precision", "fp32"),
                ("fp32",),
                "precision"
            )
        })

        if model == "codeformer":
            normalized["fidelity"] = number(
                settings.get("fidelity", 1.0),
                0, 1, "fidelity"
            )
        else:
            require(
                "fidelity" not in settings,
                "INCOMPATIBLE_SETTING",
                "Fidelity is CodeFormer-only"
            )

    elif operation == "swap":

        fields(inputs, ("source", "target"))

        fields(settings, (
            "model", "device", "strength"
        ))

        for name in ("source", "target"):
            result["inputs"][name] = image_path(
                inputs.get(name), name
            )

        normalized.update({
            "model": choice(
                settings.get("model", "inswapper_128"),
                ("inswapper_128",),
                "swap model"
            ),
            "device": choice(
                settings.get("device", "cpu"),
                ("cpu",),
                "device"
            ),
            "strength": number(
                settings.get("strength", 100),
                0, 100, "strength"
            )
        })

    else:

        fields(inputs, ("reference",))

        allowed = [
            "prompt", "negative_prompt",
            "width", "height", "seed",
            "steps", "cfg", "sampler",
            "faceid_weight", "lora_weight"
        ]

        if operation == "hybrid":
            allowed.append("strength")

        fields(settings, allowed)

        result["inputs"]["reference"] = image_path(
            inputs.get("reference"),
            "reference"
        )

        prompt = settings.get("prompt")

        require(
            isinstance(prompt, str)
            and bool(prompt.strip()),
            "PROMPT_REQUIRED",
            "Non-empty prompt required"
        )

        negative = settings.get(
            "negative_prompt", ""
        )

        require(
            isinstance(negative, str),
            "INVALID_TYPE",
            "Negative prompt must be string"
        )

        width = integer(
            settings.get("width", 512),
            512, 512, "width"
        )

        height = integer(
            settings.get("height", 512),
            512, 512, "height"
        )

        normalized.update({
            "prompt": prompt.strip(),
            "negative_prompt": negative,
            "width": width,
            "height": height,
            "seed": integer(
                settings.get("seed", 42),
                0, 4294967295, "seed"
            ),
            "steps": integer(
                settings.get("steps", 24),
                24, 24, "steps"
            ),
            "cfg": number(
                settings.get("cfg", 5.5),
                5.5, 5.5, "cfg"
            ),
            "sampler": choice(
                settings.get("sampler", "Euler"),
                ("Euler",),
                "sampler"
            ),
            "faceid_weight": number(
                settings.get("faceid_weight", 0.8),
                0.8, 0.8, "faceid_weight"
            ),
            "lora_weight": number(
                settings.get("lora_weight", 0.6),
                0.6, 0.6, "lora_weight"
            )
        })

        if operation == "hybrid":
            normalized["strength"] = number(
                settings.get("strength", 100),
                0, 100, "strength"
            )

    return result

def validate_response(request):

    try:
        normalized = validate(request)

        return {
            "schema_version": VERSION,
            "status": "VALIDATED",
            "operation": normalized["operation"],
            "request": normalized,
            "execution_performed": False,
            "outputs": [],
            "error": None
        }

    except ContractError as exc:

        return {
            "schema_version": VERSION,
            "status": "REJECTED",
            "execution_performed": False,
            "outputs": [],
            "error": {
                "code": exc.code,
                "message": str(exc)
            }
        }
