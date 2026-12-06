
from sqlalchemy.exc import IntegrityError

import models
from database import Base


def test_reactionlab_tables_exist():
    assert "users" in Base.metadata.tables
    assert "reaction_attempts" in Base.metadata.tables


def test_user_can_have_reaction_attempts(db_session):

    user = models.User(
        username="testuser",
        email="test@example.com",
        password_hash="test_hash"
    )

    attempt = models.ReactionAttempt(
        reaction_time_ms=245
    )

    user.reaction_attempts.append(attempt)

    db_session.add(user)
    db_session.commit()

    assert attempt.user_id == user.id
    assert len(user.reaction_attempts) == 1
    assert attempt.reaction_time_ms == 245


def test_duplicate_usernames_are_rejected(db_session):

    user1 = models.User(
        username="player1",
        email="player1@example.com",
        password_hash="hash1"
    )

    user2 = models.User(
        username="player1",
        email="player2@example.com",
        password_hash="hash2"
    )

    db_session.add(user1)
    db_session.commit()

    db_session.add(user2)

    try:
        db_session.commit()
        assert False, "Duplicate username should be rejected"
    except IntegrityError:
        db_session.rollback()


def test_reaction_time_must_be_positive(db_session):

    user = models.User(
        username="player2",
        email="player2@example.com",
        password_hash="hash"
    )

    db_session.add(user)
    db_session.commit()

    attempt = models.ReactionAttempt(
        user_id=user.id,
        reaction_time_ms=0
    )

    db_session.add(attempt)

    try:
        db_session.commit()
        assert False, "Zero reaction time should be rejected"
    except IntegrityError:
        db_session.rollback()
