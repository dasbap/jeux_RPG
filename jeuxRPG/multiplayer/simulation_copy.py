import types
from dataclasses import fields, is_dataclass
from enum import Enum


def _is_atomic(value):
    return (
        value is None
        or type(value) in (str, bytes, int, float, bool, complex)
        or isinstance(
            value,
            (
                Enum,
                type,
                types.FunctionType,
                types.BuiltinFunctionType,
                types.MethodType,
                types.BuiltinMethodType,
            ),
        )
    )


def _clone_mapping(value, memo):
    cloned = {}
    memo[id(value)] = cloned
    for key, nested in value.items():
        cloned[_clone(key, memo)] = _clone(nested, memo)
    return cloned


def _clone_list(value, memo):
    cloned = []
    memo[id(value)] = cloned
    cloned.extend(_clone(nested, memo) for nested in value)
    return cloned


def _clone_set(value, memo):
    cloned = set()
    memo[id(value)] = cloned
    cloned.update(_clone(nested, memo) for nested in value)
    return cloned


def _clone_immutable_container(value, memo):
    identity = id(value)
    if isinstance(value, tuple):
        cloned = tuple(_clone(nested, memo) for nested in value)
    else:
        cloned = frozenset(_clone(nested, memo) for nested in value)
    if identity in memo:
        return memo[identity]
    memo[identity] = cloned
    return cloned


def _clone_dataclass(value, memo):
    cloned = object.__new__(type(value))
    memo[id(value)] = cloned
    for field in fields(value):
        object.__setattr__(cloned, field.name, _clone(getattr(value, field.name), memo))
    return cloned


def _clone_object(value, memo):
    attributes = getattr(value, "__dict__", None)
    slots = []
    for cls in type(value).__mro__:
        declared = cls.__dict__.get("__slots__", ())
        if isinstance(declared, str):
            declared = (declared,)
        slots.extend(declared)
    if attributes is None and not slots:
        return value
    cloned = object.__new__(type(value))
    memo[id(value)] = cloned
    if attributes is not None:
        cloned.__dict__.update(attributes)
        for name, nested in attributes.items():
            setattr(cloned, name, _clone(nested, memo))
    for name in slots:
        if name not in ("__dict__", "__weakref__") and hasattr(value, name):
            object.__setattr__(cloned, name, _clone(getattr(value, name), memo))
    return cloned


def _clone(value, memo):
    value_type = type(value)
    if value_type is dict:
        identity = id(value)
        if identity in memo:
            return memo[identity]
        return _clone_mapping(value, memo)
    if value_type is list:
        identity = id(value)
        if identity in memo:
            return memo[identity]
        return _clone_list(value, memo)
    if value_type is set:
        identity = id(value)
        if identity in memo:
            return memo[identity]
        return _clone_set(value, memo)
    if value_type is tuple or value_type is frozenset:
        identity = id(value)
        if identity in memo:
            return memo[identity]
        return _clone_immutable_container(value, memo)
    if _is_atomic(value):
        return value
    identity = id(value)
    if identity in memo:
        return memo[identity]
    if isinstance(value, dict):
        return _clone_mapping(value, memo)
    if isinstance(value, list):
        return _clone_list(value, memo)
    if isinstance(value, set):
        return _clone_set(value, memo)
    if isinstance(value, (tuple, frozenset)):
        return _clone_immutable_container(value, memo)
    if is_dataclass(value):
        parameters = getattr(type(value), "__dataclass_params__", None)
        if parameters and parameters.frozen:
            return value
        return _clone_dataclass(value, memo)
    return _clone_object(value, memo)


def clone_simulation_tree(value):
    return _clone(value, {})
