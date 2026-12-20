"""All ORM models are imported here so SQLAlchemy registers them on Base.metadata."""

from app.models.user import User  # noqa: F401
from app.models.competition import Competition  # noqa: F401
from app.models.teacher_competition import TeacherCompetition  # noqa: F401
from app.models.student_competition import StudentCompetition, StudentMember  # noqa: F401
from app.models.student import Student  # noqa: F401
from app.models.teacher_profile import TeacherProfile  # noqa: F401
from app.models.project import Project, ProjectCompetition  # noqa: F401
from app.models.reference_project import ReferenceProject  # noqa: F401
from app.models.recommended_competition import RecommendedCompetition  # noqa: F401
from app.models.competition_library import ChallengeTopic, CompetitionLibrary  # noqa: F401
from app.models.auto_search_run import AutoSearchRun  # noqa: F401
from app.models.setting import SystemSetting  # noqa: F401
from app.models.operation_log import OperationLog  # noqa: F401
from app.models.backup_record import BackupRecord  # noqa: F401

__all__ = [
    "User",
    "Competition",
    "TeacherCompetition",
    "StudentCompetition",
    "StudentMember",
    "Student",
    "TeacherProfile",
    "Project",
    "ProjectCompetition",
    "ReferenceProject",
    "RecommendedCompetition",
    "CompetitionLibrary",
    "ChallengeTopic",
    "AutoSearchRun",
    "SystemSetting",
    "OperationLog",
    "BackupRecord",
]
