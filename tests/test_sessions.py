"""When a session is renewed and when it's thrown away. The dates themselves are compared by MySQL."""
import pytest

from app.database.repository import auth_repository
from app.database.repository.auth_repository import SESSION_DAYS, AuthRepository


@pytest.fixture
def connection(mocker):
    return mocker.patch.object(auth_repository, "DBAdapter").return_value.connection


@pytest.fixture
def cursor(connection):
    return connection.cursor.return_value.__enter__.return_value


def statements(cursor):
    return [call.args[0].split()[0] for call in cursor.execute.call_args_list]


@pytest.mark.parametrize("session, uid, expected", [
    (None, None, ["SELECT"]),
    ({"uid": "me", "renew": 0}, "me", ["SELECT"]),            # already renewed today: no write
    ({"uid": "me", "renew": 1}, "me", ["SELECT", "UPDATE"]),
])
def test_a_visit_renews_the_session_at_most_once_a_day(connection, cursor, session, uid, expected):
    cursor.fetchone.return_value = session

    assert AuthRepository().get_uid("token") == uid

    assert statements(cursor) == expected
    assert connection.commit.called == ("UPDATE" in expected)


def test_only_sessions_used_lately_are_looked_for(cursor):
    cursor.fetchone.return_value = None

    AuthRepository().get_uid("token")

    sql, params = cursor.execute.call_args.args
    assert "last_used > NOW() - INTERVAL %s DAY" in sql
    assert params == ("token", 90)


def test_signing_in_throws_away_the_sessions_that_ended(cursor):
    AuthRepository().set_auth_token("me", "token")

    deletes = [call.args for call in cursor.execute.call_args_list if call.args[0].startswith("DELETE")]
    assert deletes == [("DELETE FROM user_tokens WHERE last_used <= NOW() - INTERVAL %s DAY", (SESSION_DAYS,))]
