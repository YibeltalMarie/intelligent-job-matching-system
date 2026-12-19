from __future__ import annotations

from fastapi import APIRouter, Depends

from ..schemas import ExtractRequest
from ..security import require_signed_in
from ..state import AppState, get_state
from .serializers import skill_ref

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(state: AppState = Depends(get_state)):
    return {"status": "ok", "semantic_backend": state.engine.semantic_backend}


@router.get("/skills", tags=["skills"], dependencies=[Depends(require_signed_in)])
def skills(state: AppState = Depends(get_state)):
    """Skill names for pickers. Any signed in role may read them."""
    return [{"id": s.id, "name": s.name, "category": s.category} for s in state.taxonomy.skills.values()]


@router.post("/skills/extract", tags=["skills"], dependencies=[Depends(require_signed_in)])
def extract(payload: ExtractRequest, state: AppState = Depends(get_state)):
    """Skills found in a text, used to suggest skills for a job description."""
    result = state.extractor.extract(payload.text)
    return {
        "skills": [skill_ref(state.taxonomy, s) for s in result.skills],
        "corrections": result.corrections,
        "years_experience": result.years_experience,
    }
