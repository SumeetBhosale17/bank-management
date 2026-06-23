"""Transfer endpoint: move money from one account to another atomically."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/transfer", tags=["Transfer"])


@router.post(
    "",
    response_model=schemas.TransferResponse,
    summary="Transfer money between two accounts",
)
def transfer(request: schemas.TransferRequest, db: Session = Depends(get_db)):
    try:
        source, dest = crud.transfer(db, request)
        return schemas.TransferResponse(
            from_account=schemas.AccountResponse.model_validate(source),
            to_account=schemas.AccountResponse.model_validate(dest),
            amount=request.amount,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
