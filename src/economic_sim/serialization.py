import hashlib
import json
from dataclasses import fields, is_dataclass
from decimal import Decimal
from enum import Enum

import numpy as np
from pydantic import BaseModel


def canonical_value(value):
    # Solo tipi esatti: Enum e scalari NumPy conservano le proprie conversioni.
    if value is None or type(value) in (str, int, float, bool):
        return value
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("Decimal non finito")
        return format(value, ".6f")
    if isinstance(value, BaseModel):
        return canonical_value(value.model_dump())
    if is_dataclass(value):
        # asdict() deep-copia ogni posting dello storico; qui serve solo una
        # conversione immutabile a JSON, svolta ricorsivamente senza copie intermedie.
        return {field.name: canonical_value(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, np.ndarray):
        return canonical_value(value.tolist())
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        keys = [str(k) for k in value]
        if len(set(keys)) != len(keys):
            raise ValueError("Collisione delle chiavi JSON")
        return {str(k): canonical_value(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [canonical_value(v) for v in value]
    return value


def encode_json(value) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_json(value) -> str:
    return encode_json(canonical_value(value))


def json_checksum(value) -> str:
    """Hash a value already projected onto JSON types."""
    return hashlib.sha256(encode_json(value).encode("utf-8")).hexdigest()


def checksum(value) -> str:
    return json_checksum(canonical_value(value))
