"""Sonda T16 isolata per Windows x64. Richiede il driver NVIDIA, senza toolkit."""

import ctypes as ct
import json
from contextlib import ExitStack
from functools import partial
from pathlib import Path
from statistics import median
from time import perf_counter, perf_counter_ns
from unittest.mock import patch

import numpy as np

import economic_sim.simulation as engine
from economic_sim import Simulation
from economic_sim.agents import decisions, firms, households, production
from economic_sim.config import load_config
from economic_sim.publication import Publication
from scripts.t10_diagnostics import Observer

NAMES = ("consumption_budgets", "satisfaction")
PTR = ct.c_void_p


def emit(**data):
    print(json.dumps(data, allow_nan=False), flush=True)


def load_cuda(stack):
    driver = ct.WinDLL("nvcuda.dll")

    def call(name, *args):
        error = getattr(driver, name)(*args)
        if error:
            description = ct.c_char_p()
            driver.cuGetErrorString(error, ct.byref(description))
            raise RuntimeError(f"{name} ({error}): {description.value!r}")

    call("cuInit", 0)
    device, context, module = ct.c_int(), PTR(), PTR()
    call("cuDeviceGet", ct.byref(device), 0)
    call("cuDevicePrimaryCtxRetain", ct.byref(context), device)
    stack.callback(call, "cuDevicePrimaryCtxRelease_v2", device)
    call("cuCtxPushCurrent_v2", context)
    stack.callback(call, "cuCtxPopCurrent_v2", ct.byref(context))
    code = Path(__file__).with_name("households.ptx").read_bytes()
    call("cuModuleLoadData", ct.byref(module), code)
    stack.callback(call, "cuModuleUnload", module)
    return partial(prepare, call, module)


def prepare(call, module, stack, name, args):
    """Prepara puntatori e buffer riutilizzabili, esterni ai tempi ripetuti."""
    n = len(args[0])
    if name == "consumption_budgets":
        shapes = ((n, 11), (11,), (n,), (n,), (n,))
    else:
        shapes = ((n, 7), (n, 11))
    arrays = args[: len(shapes)]
    if not 0 < n <= 100_000 or len(args) != (7 if name == NAMES[0] else 2):
        raise ValueError("Dimensioni fuori dalla sonda")
    for arr, shape in zip(arrays, shapes, strict=True):
        if arr.shape != shape or arr.dtype != np.float64 or not arr.flags.c_contiguous:
            raise ValueError("Attesi array float64 contigui T16")
    output = np.empty((n, 7))
    copies = []
    for host in (output, *arrays):
        device = ct.c_uint64()
        size = ct.c_size_t(host.nbytes)
        call("cuMemAlloc_v2", ct.byref(device), size)
        stack.callback(call, "cuMemFree_v2", device)
        copies.append((device, host.ctypes.data_as(PTR), size))
    func = PTR()
    call("cuModuleGetFunction", ct.byref(func), module, name.encode("ascii"))
    params = [ct.c_uint32(n), *(d for d, _, _ in copies)]
    params.extend(ct.c_double(x) for x in args[len(shapes) :])
    # I puntatori mantengono vivi i parametri fino all'ultimo lancio.
    addresses = (PTR * len(params))(*(ct.cast(ct.pointer(p), PTR) for p in params))

    def launch():
        call("cuLaunchKernel", func, (n + 127) // 128, 1, 1, 128, 1, 1, 0, None, addresses, None)

    def resident():
        launch()
        call("cuCtxSynchronize")

    def roundtrip():
        for entry in copies[1:]:
            call("cuMemcpyHtoD_v2", *entry)
        launch()
        device, host, size = copies[0]
        call("cuMemcpyDtoH_v2", host, device, size)
        return output

    return roundtrip, resident


def check(result, expected):
    if result.shape != expected.shape or result.tobytes() != expected.tobytes():
        raise ValueError("Risultati CUDA differenti da NumPy")


def checked_cuda(bind, name, *args):
    with ExitStack() as stack:
        roundtrip, _ = bind(stack, name, args)
        result = roundtrip()
        check(result, getattr(decisions, name)(*args))
        return result


def simulate(bind=None):
    sim = Simulation.from_config(
        load_config("configs/t16-calibrated.yaml", initial_population=2000, seed=42)
    )
    view = Publication.prepare(sim)
    checksums = [view.snapshot["checksum"]]
    samples = {}

    def publish():
        nonlocal view
        view = Publication.prepare(sim, view)

    def capture(name, *args):
        if not bind and name not in samples:
            samples[name] = tuple(x.copy() if isinstance(x, np.ndarray) else x for x in args)

    observer = Observer(sim)
    with observer.stack as stack:
        for name in NAMES:
            if bind:
                replacement = partial(checked_cuda, bind, name)
                stack.enter_context(patch.object(households, name, replacement))
            observer.wrap(households, name, name, before=partial(capture, name))
        if not bind:
            for obj, name in (
                (production, "potential_output"),
                (firms, "revised_prices"),
                (engine, "consume_households"),
                (engine, "plan_investment"),
                (sim, "_commit_history"),
                (Publication, "prepare"),
            ):
                observer.wrap(obj, name, name)
        for _ in range(5):
            start = perf_counter()
            sim.step(prepare_commit=publish)
            seconds = perf_counter() - start
            checksums.append(view.snapshot["checksum"])
            if any(observer.times[sim.week][name]["calls"] != 1 for name in NAMES):
                raise ValueError("Chiamate inattese nel mese")
            if not bind:
                emit(month=sim.week, seconds=seconds, inclusive=observer.times[sim.week])
    sim.validate()
    emit(mode="cuda" if bind else "numpy", checksums=checksums, invariants=True)
    return checksums, samples


def benchmark(bind, samples, factor):
    """Scala gli input del primo mese replicando righe. Nessun altro run economico."""
    cases = {"numpy": [], "cuda_roundtrip": [], "cuda_resident": []}
    with ExitStack() as stack:
        for name, inputs in samples.items():
            args = tuple(
                np.tile(x, (factor,) + (1,) * (x.ndim - 1))
                if isinstance(x, np.ndarray) and len(x) == 2000 and factor > 1
                else x
                for x in inputs
            )
            cpu = partial(getattr(decisions, name), *args)
            roundtrip, resident = bind(stack, name, args)
            check(roundtrip(), cpu())
            cases["numpy"].append(cpu)
            cases["cuda_roundtrip"].append(roundtrip)
            cases["cuda_resident"].append(resident)
        times = {key: [] for key in cases}
        order = list(cases)
        for i in range(111):
            for key in order:
                start = perf_counter_ns()
                for fn in cases[key]:
                    fn()
                duration = perf_counter_ns() - start
                if i >= 12:
                    times[key].append(duration / 1000)
            order = order[1:] + order[:1]
        emit(rows=2000 * factor, pair_median_us={k: median(v) for k, v in times.items()})


def main():
    with ExitStack() as stack:
        bind = load_cuda(stack)
        reference, samples = simulate()
        # Alterna l'ordine per ridurre la dipendenza dalla prima serie dopo l'inattività.
        for i in range(5):
            for factor in (1, 5, 50) if i % 2 == 0 else (50, 5, 1):
                benchmark(bind, samples, factor)
        hybrid, _ = simulate(bind)
        if reference != hybrid:
            raise ValueError("Checksum differenti")
        emit(checksums_match=True)


if __name__ == "__main__":
    main()
