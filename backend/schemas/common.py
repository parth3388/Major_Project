from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator

from backend.core.security import as_utc

# SQLite hands back naive datetimes; always serialise as explicit UTC ("...Z").
UTCDatetime = Annotated[datetime, AfterValidator(as_utc)]
