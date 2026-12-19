"""Create a compacted copy of a solo save; never replace the input or a profile."""

import argparse
import json
import sqlite3
from pathlib import Path

from jeuxRPG.multiplayer.browser_solo import MAX_SAVE_BYTES, SoloGame


def progress_rows(connection):
    return {
        table: tuple(
            tuple(row)
            for row in connection.execute(f"SELECT * FROM {table} ORDER BY 1")
        )
        for table in ("players", "browser_characters", "browser_settings", "tutorials")
    }


def repair(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output or output.exists():
        raise ValueError(
            "Choisissez un nouveau fichier de sortie ; l’original est conservé."
        )
    raw = source.read_bytes()
    with sqlite3.connect(":memory:") as original:
        original.deserialize(raw)
        before = progress_rows(original)
    game = SoloGame(raw)
    try:
        saved = game.save()
        if progress_rows(game.db) != before:
            raise ValueError(
                "La progression a changé pendant la migration ; aucune copie écrite."
            )
        assert len(saved) <= MAX_SAVE_BYTES
        assert game.db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        count = len(game.characters()["characters"])
    finally:
        game.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(saved)
    return {
        "input_bytes": len(raw),
        "output_bytes": len(saved),
        "characters": count,
        "progress_unchanged": True,
        "output": str(output),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(repair(args.source, args.output), ensure_ascii=False))
