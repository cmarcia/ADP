"""Generic input envelope for DecomposeRetriever combining source data and query."""

from pydantic import BaseModel, ConfigDict

from adp_patterns.patterns.retriever.models import RetrievalQuery


class DecomposeRetrievalRequest[InputT](BaseModel):
    """Pairs an unindexed source payload with a forensic RetrievalQuery."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    source: InputT
    query: RetrievalQuery
