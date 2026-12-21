from typing import Any

from env.workflows import env as workflows_env
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from utils.mistral import mistral_client

router = APIRouter()


class SearchRequest(BaseModel):
    keywords: str = Field(default="product", max_length=200)
    location: str = Field(default="remote", max_length=200)
    sources: list[str] = Field(default_factory=lambda: ["linkedin", "indeed", "fursa"])


class SearchResponse(BaseModel):
    execution_id: str
    result: dict[str, Any]


def _result_dict(result: Any) -> dict[str, Any]:
    if isinstance(result, dict):
        if len(result) == 1 and isinstance(result.get("result"), dict):
            return result["result"]
        return result
    if hasattr(result, "model_dump"):
        return _result_dict(result.model_dump(mode="json"))
    return {"value": result}


@router.post("", operation_id="start_search", response_model=SearchResponse)
async def start_search(request: SearchRequest) -> SearchResponse:
    client = mistral_client(server_url=workflows_env.workflows_base_url)
    try:
        execution = await client.workflows.execute_workflow_async(
            workflow_identifier="job-discovery",
            input=request.model_dump(mode="json"),
            wait_for_result=True,
            deployment_name=workflows_env.deployment_name,
            timeout_seconds=180,
        )
    except Exception as error:
        raise HTTPException(
            status_code=502, detail="Job search workflow failed"
        ) from error
    status = getattr(execution, "status", "COMPLETED")
    if status != "COMPLETED":
        raise HTTPException(
            status_code=502, detail=f"Job search workflow ended with status {status}"
        )
    return SearchResponse(
        execution_id=execution.execution_id,
        result=_result_dict(execution.result),
    )
