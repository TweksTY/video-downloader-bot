import db_init as db


def _open_db(tmp_path):
    db_path = tmp_path / "test_tiktokbot.db"
    connection = db.get_connection(db_path)
    db.initialize(connection=connection)
    return connection


def test_insert_and_fetch_filename(tmp_path):
    connection = _open_db(tmp_path)
    try:
        row_id = db.insert_file("demo_video.mp4")
        assert row_id is not None
        assert db.get_filename(row_id) == "demo_video.mp4"
    finally:
        connection.close()


def test_get_filename_missing_returns_none(tmp_path):
    connection = _open_db(tmp_path)
    try:
        assert db.get_filename(999) is None
    finally:
        connection.close()


def test_insert_multiple_ids_increment(tmp_path):
    connection = _open_db(tmp_path)
    try:
        first = db.insert_file("a.mp4")
        second = db.insert_file("b.mp4")
        assert second == first + 1
        assert db.get_filename(first) == "a.mp4"
        assert db.get_filename(second) == "b.mp4"
    finally:
        connection.close()
