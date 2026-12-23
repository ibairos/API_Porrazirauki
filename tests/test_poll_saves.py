"""Saving picks replaces the old ones as a single unit.

The repositories run for real against a fake connection, so these tests pin
the order of the statements and where the commit happens. Whether the lock
serializes concurrent saves is up to MySQL and is not covered here.
"""
import pytest
from flask import g

from app import app
from app.database import transaction
from app.database.repository.questions_poll_repository import QuestionsPollRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import Rider, UserAnswer


def save_lineup():
    riders = [Rider.from_external_model({"riderId": i}) for i in (1, 2, 3)]
    RidersPollRepository().save_user_lineups("me", "tour", 7, riders, captain_id=2)


def save_answers():
    QuestionsPollRepository().save_user_answers("me", 7, "tour", [UserAnswer(i, 10 * i) for i in (1, 2, 3)])


@pytest.fixture
def connection(mocker):
    with app.app_context():
        g.db_connection = mocker.MagicMock()
        yield g.db_connection


def executed(connection):
    return connection.cursor.return_value.__enter__.return_value.execute


@pytest.mark.parametrize("save", [save_lineup, save_answers])
def test_a_save_locks_then_clears_then_inserts_and_commits_once(connection, save):
    save()

    statements = [c.args[0] for c in executed(connection).call_args_list]
    assert statements[0].endswith("FOR UPDATE")
    assert statements[1].startswith("DELETE")
    assert [s.split()[0] for s in statements[2:]] == ["INSERT"] * 3
    # Without begin() the pool may retry a failed statement elsewhere.
    assert [c[0] for c in connection.method_calls if c[0] != "cursor"] == ["begin", "commit"]


def test_only_the_chosen_rider_is_saved_as_captain(connection):
    save_lineup()

    inserts = [c.args for c in executed(connection).call_args_list if c.args[0].startswith("INSERT")]
    assert [(values[3], values[-1]) for _, values in inserts] == [(1, False), (2, True), (3, False)]


def test_only_the_outermost_transaction_begins_and_commits(connection):
    with transaction():
        with transaction():
            save_lineup()
        connection.commit.assert_not_called()

    connection.begin.assert_called_once_with()
    connection.commit.assert_called_once_with()


@pytest.mark.parametrize("save", [save_lineup, save_answers])
def test_a_save_that_fails_halfway_commits_nothing(connection, save):
    executed(connection).side_effect = [None, None, None, RuntimeError("connection lost")]

    with pytest.raises(RuntimeError):
        save()

    connection.commit.assert_not_called()
    connection.rollback.assert_called_once_with()
