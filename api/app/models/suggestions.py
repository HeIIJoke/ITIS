from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from api.app.core.database import Base


class Suggestion(Base):
    __tablename__ = "suggestions"
    __table_args__ = {"schema": "public"}

    id = Column(Integer, primary_key=True, index=True)
    author_name = Column(
        String(100), nullable=False, default="Анонимно", server_default="Анонимно"
    )
    user_id = Column(
        Integer, ForeignKey("public.users.id", ondelete="SET NULL"), nullable=True
    )
    category = Column(String(50), nullable=False)
    title = Column(String(150), nullable=False)
    content = Column(Text, nullable=False)
    status = Column(
        String(30),
        nullable=False,
        default="На рассмотрении",
        server_default="На рассмотрении",
    )
    created_at = Column(DateTime, server_default=func.current_timestamp())
