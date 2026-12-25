import asyncio

from backend.app.engines.adaptive_engine import (
    get_hardware_resources
)


def memory_sample(resources):

    ram_used = max(
        0,
        resources["ram_total_gb"]
        - resources["ram_available_gb"]
    )

    vram_total = resources.get("vram_total_gb")
    vram_available = resources.get("vram_available_gb")

    vram_used = None

    if vram_total is not None and vram_available is not None:
        vram_used = max(0, vram_total - vram_available)

    return {
        "ram_used_gb": round(ram_used, 2),
        "vram_used_gb": (
            round(vram_used, 2)
            if vram_used is not None
            else None
        )
    }


async def sample_resources(stop_event, samples):

    while not stop_event.is_set():

        resources = await asyncio.to_thread(
            get_hardware_resources
        )

        samples.append(memory_sample(resources))

        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=1.0
            )

        except asyncio.TimeoutError:
            pass


def calculate_peaks(samples):

    ram_values = [
        sample["ram_used_gb"]
        for sample in samples
    ]

    vram_values = [
        sample["vram_used_gb"]
        for sample in samples
        if sample["vram_used_gb"] is not None
    ]

    return {
        "initial_ram_used_gb": (
            ram_values[0] if ram_values else None
        ),
        "peak_ram_used_gb": (
            max(ram_values) if ram_values else None
        ),
        "initial_vram_used_gb": (
            samples[0]["vram_used_gb"]
            if samples
            else None
        ),
        "peak_vram_used_gb": (
            max(vram_values) if vram_values else None
        ),
        "sample_count": len(samples)
    }