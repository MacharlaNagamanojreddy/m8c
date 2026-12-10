"""Which tools are switched off, and who may not be switched off.

A tool is off if the server's DISABLED_TOOLS lists it (only changeable on the server) or an
administrator switched it off in the Admin page (stored in the database, takes effect at once).
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import DisabledTool

# Turning these off would remove a safety control, not a capability.
ALWAYS_ON = frozenset({"request_human_approval"})


def disabled_tool_names(db: Session) -> frozenset[str]:
    stored = frozenset(db.scalars(select(DisabledTool.tool_name)))
    return (stored - ALWAYS_ON) | frozenset(get_settings().disabled_tools)
