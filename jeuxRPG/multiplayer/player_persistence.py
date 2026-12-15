class SQLitePlayerStore:
    def __init__(self, connection):
        self.db = connection

    def count_players(self):
        return self.db.execute("SELECT COUNT(*) FROM players").fetchone()[0]

    def create_player(
        self, player_id, token_hash, scope, external_id, name, class_name, hp, damage
    ):
        self.db.execute(
            "INSERT INTO players VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (player_id, token_hash, scope, external_id, name, class_name, hp, damage),
        )

    def find_account_session(self, token_hash):
        return self.db.execute(
            "SELECT player_id FROM account_sessions WHERE token_hash=?",
            (token_hash,),
        ).fetchone()

    def find_player_by_id(self, player_id):
        return self.db.execute(
            "SELECT p.*,COALESCE(a.suspended,0) AS suspended FROM players p LEFT JOIN account_status a ON a.player_id=p.id WHERE p.id=?",
            (player_id,),
        ).fetchone()

    def find_player_by_token_hash(self, token_hash):
        return self.db.execute(
            "SELECT p.*,COALESCE(a.suspended,0) AS suspended FROM players p LEFT JOIN account_status a ON a.player_id=p.id WHERE p.token_hash=?",
            (token_hash,),
        ).fetchone()

    def find_external_player(self, scope, external_id):
        return self.db.execute(
            "SELECT id FROM players WHERE scope=? AND external_id=?",
            (scope, external_id),
        ).fetchone()

    def rotate_player_token(self, player_id, token_hash):
        self.db.execute(
            "UPDATE players SET token_hash=? WHERE id=?",
            (token_hash, player_id),
        )

    def find_account_id(self, player_id):
        return self.db.execute(
            "SELECT account_id FROM account_characters WHERE player_id=?",
            (player_id,),
        ).fetchone()

    def has_account_character(self, player_id):
        return self.find_account_id(player_id) is not None
