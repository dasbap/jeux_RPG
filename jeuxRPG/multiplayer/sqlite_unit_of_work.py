from contextlib import contextmanager


class SQLiteUnitOfWork:
    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def transaction(self):
        nested = self.connection.in_transaction
        self.connection.execute(
            "SAVEPOINT rpg_command" if nested else "BEGIN IMMEDIATE"
        )
        try:
            yield
            self.connection.execute(
                "RELEASE SAVEPOINT rpg_command" if nested else "COMMIT"
            )
        except BaseException:
            if nested:
                self.connection.execute("ROLLBACK TO SAVEPOINT rpg_command")
                self.connection.execute("RELEASE SAVEPOINT rpg_command")
            else:
                self.connection.execute("ROLLBACK")
            raise
