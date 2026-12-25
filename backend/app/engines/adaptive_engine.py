import subprocess
import psutil


def get_hardware_resources():

    ram = psutil.virtual_memory()

    resources = {
        "ram_total_gb": round(ram.total / 1024**3, 2),
        "ram_available_gb": round(
            ram.available / 1024**3, 2
        ),
        "ram_usage_percent": ram.percent,
        "gpu_available": False,
        "gpu_name": None,
        "vram_total_gb": None,
        "vram_available_gb": None,
        "gpu_usage_percent": None
    }

    try:

        command = [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.free,utilization.gpu",
            "--format=csv,noheader,nounits"
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=3,
            check=True,
            creationflags=getattr(
                subprocess, "CREATE_NO_WINDOW", 0
            )
        )

        line = result.stdout.strip().splitlines()[0]

        name, total, free, usage = [
            value.strip() for value in line.split(",")
        ]

        resources.update({
            "gpu_available": True,
            "gpu_name": name,
            "vram_total_gb": round(float(total) / 1024, 2),
            "vram_available_gb": round(float(free) / 1024, 2),
            "gpu_usage_percent": float(usage)
        })

    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        IndexError
    ):
        pass

    return resources


def select_execution_plan(requested_model="auto"):

    allowed_models = {
        "auto",
        "qwen2.5:1.5b",
        "qwen2.5:3b"
    }

    if requested_model not in allowed_models:
        raise ValueError("Unsupported model.")

    resources = get_hardware_resources()

    ram = resources["ram_available_gb"]
    vram = resources["vram_available_gb"] or 0

    lightweight_ready = (
        (ram >= 0.75 and vram >= 1.3)
        or ram >= 2.5
    )

    balanced_ready = (
        ram >= 2.0 and vram >= 2.8
    )

    def paused(reason):

        return {
            "status": "resource_pressure",
            "mode": "paused",
            "model": None,
            "reason": reason,
            "resources": resources
        }

    def ready(model, mode, reason):

        lightweight = model == "qwen2.5:1.5b"

        return {
            "status": "ready",
            "mode": mode,
            "model": model,
            "num_ctx": 2048,
            "num_predict": 256 if lightweight else 512,
            "keep_alive": 0 if lightweight else "30s",
            "reason": reason,
            "resources": resources
        }

    # Manual lightweight model

    if requested_model == "qwen2.5:1.5b":

        if not lightweight_ready:

            return paused(
                "Insufficient resources for Qwen 2.5 1.5B. "
                "Close unused applications and retry."
            )

        return ready(
            requested_model,
            "manual",
            "Manually selected lightweight model. "
            "Resource requirements satisfied."
        )

    # Manual balanced model

    if requested_model == "qwen2.5:3b":

        if not balanced_ready:

            return paused(
                "Insufficient resources for Qwen 2.5 3B. "
                "Select Auto or Qwen 2.5 1.5B, "
                "or free additional RAM and VRAM."
            )

        return ready(
            requested_model,
            "manual",
            "Manually selected balanced model. "
            "Resource requirements satisfied."
        )

    # Automatic resource-aware execution

    if balanced_ready:

        return ready(
            "qwen2.5:3b",
            "balanced",
            "RAM and VRAM meet balanced-mode thresholds."
        )

    if lightweight_ready:

        return ready(
            "qwen2.5:1.5b",
            "lightweight",
            "Lightweight execution selected to conserve resources."
        )

    return paused(
        "Close unused applications or release model memory."
    )

    