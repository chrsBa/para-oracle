"""Records of the track validation: what the oracle proposed, and which flights happened."""

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field

Rating = Literal["recommended", "marginal", "not_recommended", "insufficient_data"]


class SiteProposal(BaseModel):
    """The oracle's rating of one candidate launch for the target date. This is what the LLM fills in."""

    site_id: str = Field(description="The launch's site_id from find_launch_sites, exactly as given")
    rating: Rating = Field(description="insufficient_data when the data you have can't tell")
    rank: int | None = Field(default=None, description="1 = the launch you would suggest first")
    window_start: time | None = Field(default=None, description="Start of the suggested flying window, Swiss local time")
    window_end: time | None = Field(default=None, description="End of the suggested flying window, Swiss local time")
    reason: str = Field(description="One or two sentences: the data the rating rests on")


class ToolProposal(BaseModel):
    """A launch find_launch_sites proposed: the deterministic layer under the LLM."""

    site_id: str
    hours_that_fit: list[str]
    """As the tool gives them: "10:00-13:00" means the hours starting 10:00 to 13:00 fit."""


class ProposalSet(BaseModel):
    """The structured answer the snapshot asks the agent for."""

    proposals: list[SiteProposal] = Field(description="The launches you would suggest, best first")
    summary: str = Field(description="Two or three sentences for the pilot")


class ProposalRun(BaseModel):
    """One logged snapshot: the question, the agent's configuration and its proposals."""

    run_id: str
    created_at: datetime
    target_date: date
    query_id: str
    query_text: str
    candidates: list[str]
    """Every launch find_launch_sites checked in this run, proposed or not: the denominator of the scores."""
    model: str
    effort: str
    prompt: str
    tool_called: bool
    """False when the agent answered without calling find_launch_sites for the target date: not scored."""
    tool_proposed: list[ToolProposal]
    proposals: list[SiteProposal]
    """The LLM layer: what the agent suggests to the pilot."""
    summary: str
    dropped_site_ids: list[str] = []
    """Ids the agent suggested without having checked them. Kept here, left out of the scoring."""


class Flight(BaseModel):
    """One logged flight, without the pilot's identity."""

    flight_id: str
    """A hash of source, pilot and takeoff time: lets re-imports replace a flight without storing who flew it."""
    source: Literal["xcontest-saved", "igc"]
    date: date
    takeoff_time: time | None = None
    """Swiss local time."""
    launch_name: str | None = None
    """The launch as the source names it (XContest's own site names)."""
    takeoff_lat: float | None = None
    takeoff_lon: float | None = None
    site_id: str | None = None
    match: Literal["alias", "name", "coordinates"] | None = None
    distance_km: float | None = None
    duration_min: float | None = None
    glider_class: str | None = None
