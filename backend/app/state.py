"""Long lived application services, created at startup and rebuilt when an
admin edits the skill taxonomy."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings, get_weights
from .models import TaxonomyChange
from .services.catalog import Catalog
from .services.embeddings import create_backend
from .services.matching import MatchingEngine
from .services.skill_extractor import SkillExtractor
from .services.taxonomy import SkillTaxonomy
from .services.taxonomy_admin import load_base, replay


@dataclass
class AppState:
    settings: Settings
    taxonomy: SkillTaxonomy
    extractor: SkillExtractor
    engine: MatchingEngine
    catalog: Catalog
    taxonomy_data: dict

    def rebuild(self, data: dict, db: Session) -> None:
        """Swap in a new taxonomy and reindex every candidate and vacancy."""
        fresh = build_state(self.settings, data, embedder=self.engine.embedder)
        self.taxonomy, self.extractor, self.engine, self.catalog = fresh.taxonomy, fresh.extractor, fresh.engine, fresh.catalog
        self.taxonomy_data = data
        self.catalog.load_engine(db)


def taxonomy_data_from_db(settings: Settings, db: Session) -> dict:
    changes = [(c.op, c.payload) for c in db.scalars(select(TaxonomyChange).order_by(TaxonomyChange.id))]
    return replay(load_base(settings.skills_path), changes)


def build_state(settings: Settings, taxonomy_data: dict | None = None, embedder=None) -> AppState:
    data = taxonomy_data if taxonomy_data is not None else load_base(settings.skills_path)
    taxonomy = SkillTaxonomy(data)
    extractor = SkillExtractor(taxonomy)
    if embedder is None:
        embedder = create_backend(settings.enable_embeddings, settings.embedding_model)
    engine = MatchingEngine(taxonomy, get_weights(), embedder=embedder, max_gap=settings.max_gap_distance)
    return AppState(settings, taxonomy, extractor, engine, Catalog(taxonomy, extractor, engine), data)


def get_state(request: Request) -> AppState:
    return request.app.state.services
