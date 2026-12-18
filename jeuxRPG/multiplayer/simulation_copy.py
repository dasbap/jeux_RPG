def clone_simulation_tree(value):
    if isinstance(value, dict):
        return {key: clone_simulation_tree(item) for key, item in value.items()}
    if isinstance(value, list):
        return [clone_simulation_tree(item) for item in value]
    if isinstance(value, tuple):
        return tuple(clone_simulation_tree(item) for item in value)
    if isinstance(value, set):
        return {clone_simulation_tree(item) for item in value}
    if isinstance(value, frozenset):
        return frozenset(clone_simulation_tree(item) for item in value)
    return value
