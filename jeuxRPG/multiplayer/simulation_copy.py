import types
from dataclasses import fields, is_dataclass
from enum import Enum


def _clone(value, memo):
    if value is None or type(value) in (str, bytes, int, float, bool, complex):
        return value
    if isinstance(
        value,
        (
            Enum,
            type,
            types.FunctionType,
            types.BuiltinFunctionType,
            types.MethodType,
            types.BuiltinMethodType,
        ),
    ):
        return value
    identity = id(value)
    if identity in memo:
        return memo[identity]
    if isinstance(value, dict):
        cloned = {}
        memo[identity] = cloned
        for key, nested in value.items():
            cloned[_clone(key, memo)] = _clone(nested, memo)
        return cloned
    if isinstance(value, list):
        cloned = []
        memo[identity] = cloned
        cloned.extend(_clone(nested, memo) for nested in value)
        return cloned
    if isinstance(value, set):
        cloned = set()
        memo[identity] = cloned
        cloned.update(_clone(nested, memo) for nested in value)
        return cloned
    if isinstance(value, tuple):
        cloned = tuple(_clone(nested, memo) for nested in value)
        if identity in memo:
            return memo[identity]
        memo[identity] = cloned
        return cloned
    if isinstance(value, frozenset):
        cloned = frozenset(_clone(nested, memo) for nested in value)
        if identity in memo:
            return memo[identity]
        memo[identity] = cloned
        return cloned
    parameters = getattr(type(value), "__dataclass_params__", None)
    if is_dataclass(value) and parameters and parameters.frozen:
        return value
    if is_dataclass(value):
        cloned = object.__new__(type(value))
        memo[identity] = cloned
        for field in fields(value):
            object.__setattr__(
                cloned,
                field.name,
                _clone(getattr(value, field.name), memo),
            )
        return cloned
    attributes = getattr(value, "__dict__", None)
    slots = []
    for cls in type(value).__mro__:
        declared = cls.__dict__.get("__slots__", ())
        if isinstance(declared, str):
            declared = (declared,)
        slots.extend(declared)
    if attributes is not None or slots:
        cloned = object.__new__(type(value))
        memo[identity] = cloned
        if attributes is not None:
            cloned.__dict__.update(attributes)
            for name, nested in attributes.items():
                setattr(cloned, name, _clone(nested, memo))
        for name in slots:
            if name not in ("__dict__", "__weakref__") and hasattr(value, name):
                object.__setattr__(
                    cloned,
                    name,
                    _clone(getattr(value, name), memo),
                )
        return cloned
    return value


def clone_simulation_tree(value):
    return _clone(value, {})
