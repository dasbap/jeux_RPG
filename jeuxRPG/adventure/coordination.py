"""Verrouillage inter-processus des fichiers d'état du monde."""

import os
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def world_lock(path):
    """Verrouille le fichier associé à *path* pendant toute la durée du contexte.

    Le verrou est créé à côté du fichier ciblé avec le suffixe `.lock`.
    Le mécanisme utilise les primitives natives Windows ou POSIX et libère
    systématiquement le verrou à la sortie du contexte, y compris en cas
    d'exception.
    """
    lock_path = Path(str(path) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt

            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
