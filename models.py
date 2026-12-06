
from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    func
)
from sqlalchemy.orm import relationship

from database import Base


#existing model, kept temporarily for CRUD verification
class Item(Base):
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, unique=True)
    description = Column(String, index=True)


# User model
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    username = Column(
        String(30),
        unique=True,
        nullable=False,
        index=True
    )

    email = Column(
        String(255),
        unique=True,
        nullable=False,
        index=True
    )

    password_hash = Column(String(255), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    #One user can have multiple reaction attempts
    reaction_attempts = relationship(
        "ReactionAttempt",
        back_populates="user",
        cascade="all, delete-orphan"
    )


#reaction attempt model
class ReactionAttempt(Base):
    __tablename__ = "reaction_attempts"

    __table_args__ = (
        CheckConstraint(
            "reaction_time_ms > 0",
            name="ck_reaction_attempts_positive_time"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    reaction_time_ms = Column(Integer, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Each attempt belongs to one user
    user = relationship(
        "User",
        back_populates="reaction_attempts"
    )
