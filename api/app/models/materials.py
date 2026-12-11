frofrom api.app.core.database import Base
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func


class StudyMaterial(Base):
    __tablename__ = "study_materials"
    __table_args__ = {"schema": "public"}

    id = Column(Integer, primary_key=True, index=True)
    subject_id = Column(Integer, ForeignKey("public.subjects.id", ondelete="SET NULL"), nullable=True)
    author_id = Column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=True)
    work_type = Column(String(50), nullable=False)
    file_url = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    reviewed_by = Column(Integer, ForeignKey("public.users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, server_default=func.current_timestamp())
