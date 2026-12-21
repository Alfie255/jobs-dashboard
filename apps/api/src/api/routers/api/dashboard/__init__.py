from fastapi import HTTPException, params
from mistralai_capabilities.apps.tokens import current_token

segment = ""


def require_caller() -> None:
    if current_token() is None:
        raise HTTPException(status_code=401, detail="Sign in through the app gateway")


dependencies: tuple[params.Depends, ...] = (params.Depends(require_caller),)
